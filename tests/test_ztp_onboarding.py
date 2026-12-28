"""P.6 step 3: `ztp` in the plan, in phase 1, and on the paths it shares
with `dhcp` (re-render and lease discovery).

`ztp` is `dhcp` plus two things the tool does itself: it writes the
reservation (the `reserve` step, last among the fallible) and it serves the
config (the responder). Everything the plan must know about the write is
found at plan time, where the review screen promises nothing has been
created yet. Documentation addresses (RFC 5737) throughout.
"""

import os

import pytest

from modules.nsot import onboard
from modules.nsot.onboard import ZTP_STEPS, build_plan, run_onboarding

#: C1522: its tests write reader stores, or wake readers that do; each test keeps them
#: in its own folder.
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

MAC = "aa:bb:cc:00:02:50"
ADDR = "192.0.2.50"
SERVER = "192.0.2.10"


@pytest.fixture(autouse=True)
def _syslog_host(monkeypatch):
    """P.1: onboarding refuses while `syslog_host` is unset. Only that key is
    supplied; every other setting is read exactly as before (the same fixture
    as test_onboard_dhcp_source.py)."""
    import modules.settings_schema as ss
    real = ss.get_setting
    monkeypatch.setattr(ss, "get_setting", lambda k, *a, **kw: (
        "192.0.2.10" if k == "syslog_host" else real(k, *a, **kw)))


def _ok_check(mac, address, kea=None, list_name=""):
    return {"ok": True, "reasons": [], "server": SERVER, "subnet_id": 255,
            "dns": {"state": "silent", "measured_at": 1000.0}}


def _plan(tmp_path, monkeypatch, check=_ok_check, **kw):
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
    monkeypatch.setattr("modules.nsot.onboard._name_in_manifest", lambda *a: (False, True))
    monkeypatch.setattr("modules.nsot.onboard._name_in_netbox", lambda *a: (False, True))
    base = dict(hostname="bp-ztp-a", platform="cisco_iosxe", list_name="probe",
                secret="Secret123", manager_interface="Gi2", mgmt_interface="Gi1",
                address_source="ztp", mgmt_mac=MAC, mgmt_ip=ADDR, ztp_check=check,
                role="router", domain="rcn.lab")
    base.update(kw)
    return build_plan(**base)


class TestThePlan:
    def test_a_clean_ztp_plan_is_onboardable(self, tmp_path, monkeypatch):
        """The floor: without it every refusal below is satisfied by a plan
        that refuses everything."""
        plan = _plan(tmp_path, monkeypatch)
        assert plan.onboardable, plan.blocking_reasons
        assert plan.reservation_state == "to_write"
        assert plan.ztp_server == SERVER and plan.ztp_subnet_id == 255

    def test_the_typed_address_is_the_reservation_never_a_static_one(self, tmp_path, monkeypatch):
        plan = _plan(tmp_path, monkeypatch)
        assert plan.mgmt_ip == "" and plan.reservation_address == ADDR
        assert " ip address dhcp" in plan.bootstrap_config
        assert ADDR not in plan.bootstrap_config

    def test_the_claim_says_the_tool_writes_it_and_where_the_config_comes_from(self, tmp_path, monkeypatch):
        claim = _plan(tmp_path, monkeypatch).address_claim
        assert "WRITES Kea reservation" in claim and f"{MAC} → {ADDR}" in claim
        assert f"bp-ztp-a.cfg by TFTP from {SERVER}" in claim and "(D4)" in claim

    def test_every_reason_the_write_would_refuse_blocks_the_plan(self, tmp_path, monkeypatch):
        reasons = ["D4: routers reaches a reservation in subnet 255",
                   f"{ADDR} is leased to aa:bb:cc:00:09:98 right now"]
        plan = _plan(tmp_path, monkeypatch,
                     check=lambda m, a, kea=None, list_name="": {"ok": False, "reasons": reasons,
                                                   "server": "", "subnet_id": None, "dns": {}})
        assert not plan.onboardable
        for r in reasons:
            assert r in plan.blocking_reasons
        assert "cannot be yet" in plan.address_claim

    @pytest.mark.parametrize("missing,said", [("mgmt_mac", "no MAC address"),
                                              ("mgmt_ip", "no address to reserve")])
    def test_the_mac_and_the_address_are_both_required(self, tmp_path, monkeypatch, missing, said):
        plan = _plan(tmp_path, monkeypatch, **{missing: ""})
        assert any(said in r for r in plan.blocking_reasons), plan.blocking_reasons

    def test_a_check_that_raised_has_not_passed(self, tmp_path, monkeypatch):
        def boom(m, a, kea=None, list_name=""):
            raise OSError("Kea unreachable")
        plan = _plan(tmp_path, monkeypatch, check=boom)
        assert not plan.onboardable
        assert any("could not run" in r for r in plan.blocking_reasons)

    def test_an_unknown_source_is_refused(self, tmp_path, monkeypatch):
        plan = _plan(tmp_path, monkeypatch, address_source="bootp")
        # C1592: out-of-band ZTP's static source is the fourth.
        assert any("not one of static, dhcp, ztp or ztp_console" in r
                   for r in plan.blocking_reasons)

    def test_an_interface_is_still_chosen_never_defaulted(self, tmp_path, monkeypatch):
        plan = _plan(tmp_path, monkeypatch, manager_interface="")
        assert any("no interface chosen" in r for r in plan.blocking_reasons)


class _Steps:
    def __init__(self, fail=""):
        self.order, self.fail = [], fail

    def step(self, name):
        def run(plan):
            self.order.append(name)
            if name == self.fail:
                raise RuntimeError(f"{name} failed for the test")
            return "sha" if name == "commit" else None
        return run

    def kwargs(self, with_reserve=True):
        kw = {n: self.step(k) for n, k in (("bind_credentials", "credentials"),
                                           ("commit", "commit"), ("render", "render"))}
        if with_reserve:
            kw["reserve"] = self.step("reserve")
        return kw


class TestPhaseOne:
    def test_the_order_is_credentials_commit_reserve_render(self, tmp_path, monkeypatch):
        steps = _Steps()
        out = run_onboarding(_plan(tmp_path, monkeypatch), **steps.kwargs())
        assert out["ok"], out
        assert tuple(steps.order) == ZTP_STEPS == ("credentials", "commit", "reserve", "render")

    def test_the_reservation_is_last_among_the_fallible(self):
        assert ZTP_STEPS[ZTP_STEPS.index("reserve") + 1:] == ("render",)
        assert ZTP_STEPS.index("reserve") > ZTP_STEPS.index("commit")

    def test_a_failed_reservation_leaves_a_pending_device_and_offers_cleanup(self, tmp_path, monkeypatch):
        steps = _Steps(fail="reserve")
        out = run_onboarding(_plan(tmp_path, monkeypatch), **steps.kwargs())
        assert not out["ok"] and out["failed_at"] == "reserve"
        assert out["cleanup_offered"] is True
        assert "committed and pending" in out["reason"] and "was NOT written" in out["reason"]
        assert "render" not in steps.order

    def test_a_ztp_run_without_a_reservation_step_cannot_complete(self, tmp_path, monkeypatch):
        steps = _Steps()
        out = run_onboarding(_plan(tmp_path, monkeypatch), **steps.kwargs(with_reserve=False))
        assert not out["ok"] and out["failed_at"] == "reserve"

    def test_other_sources_never_call_it(self, tmp_path, monkeypatch):
        steps = _Steps()
        plan = _plan(tmp_path, monkeypatch, address_source="static", mgmt_ip="192.0.2.60",
                     mgmt_mask="255.255.255.0", mgmt_mac="")
        assert plan.onboardable, plan.blocking_reasons
        out = run_onboarding(plan, **steps.kwargs())
        assert out["ok"] and "reserve" not in steps.order

    def test_real_steps_carries_it(self):
        assert "reserve" in onboard.real_steps("/repo", actor="x")


class TestTheReserveStep:
    def _plan(self):
        class P:
            mgmt_mac, reservation_address, hostname = MAC, ADDR, "bp-ztp-a"
            list_name = "probe"
        return P()

    def test_it_writes_the_entry_with_the_server_found_at_write_time(self):
        seen = {}

        def write(adds, kea=None, list_name="", actor="", message=""):
            seen.update(adds=adds, list_name=list_name, actor=actor)
            return {"ok": True, "outcomes": {MAC: {"outcome": "written", "detail": ""}}}
        onboard.reserve_step(self._plan(), check=_ok_check, write=write, actor="op@example.com")
        # For the plan's network, as the person (C1243: the writer records in its Kea owner's).
        assert (seen["list_name"], seen["actor"]) == ("probe", "op@example.com")
        entry = seen["adds"][0]
        assert entry["hw-address"] == MAC and entry["ip-address"] == ADDR
        assert {o["name"]: o["data"] for o in entry["option-data"]} == {
            "tftp-server-name": SERVER, "boot-file-name": "bp-ztp-a.cfg"}

    def test_d4_is_checked_again_at_write_time(self):
        written = []
        bad = lambda m, a, kea=None, list_name="": {
            "ok": False, "reasons": ["D4: routers at subnet 255"], "server": SERVER}
        with pytest.raises(RuntimeError, match="D4: routers"):
            onboard.reserve_step(self._plan(), check=bad, write=lambda *a, **k: written.append(1))
        assert written == [], "a write after a failed check"

    def test_a_refused_write_raises_with_the_writers_reason(self):
        write = lambda adds, kea=None, **_record: {"ok": False, "outcomes": {
            MAC: {"outcome": "refused", "detail": f"{ADDR} is leased to someone"}}}
        with pytest.raises(RuntimeError, match="is leased to someone"):
            onboard.reserve_step(self._plan(), check=_ok_check, write=write)


class TestTheSharedPaths:
    def test_a_ztp_device_re_renders_like_a_dhcp_one(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars, repo as _repo

        list_dir = tmp_path / "probe"
        repo = str(list_dir / "config_repo")
        os.makedirs(os.path.join(repo, "host_vars"), exist_ok=True)
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda _n: str(list_dir))
        monkeypatch.setattr("modules.secrets_store.KEY_FILE", str(tmp_path / "key.key"))
        _repo.init_repo(repo)
        hostvars.write_committed(repo, {"hostname": "bp-ztp-a", "bootstrap": {
            "source": "ztp", "interface": "GigabitEthernet2", "mac": MAC,
            "domain": "rcn.lab", "platform": "cisco_iosxe", "address": "", "mask": ""}})
        from tests.intent_fixture import commit_intent; commit_intent(repo)  # read from HEAD (C104)
        onboard.stage_bootstrap_credential(repo, "bp-ztp-a", "Secret123")
        out = onboard.bootstrap_artifact(repo, "bp-ztp-a")
        assert out["ok"], out["reason"]
        assert " ip address dhcp" in out["config"]

    def test_verify_discovers_the_lease_for_a_ztp_device(self, tmp_path, monkeypatch):
        from modules.integrations.kea import KeaIntegration
        from modules.nsot import manifest as _m, repo as _repo
        from modules.nsot.repo import adopt_identity

        list_dir = tmp_path / "probe"
        repo = str(list_dir / "config_repo")
        os.makedirs(os.path.join(repo, "host_vars"), exist_ok=True)
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda _n: str(list_dir))
        monkeypatch.setattr("modules.secrets_store.KEY_FILE", str(tmp_path / "key.key"))
        _repo.init_repo(repo)
        identity = adopt_identity(hostname="bp-ztp-a", mgmt_ip="")
        _m.upsert_device(repo, identity, "bp-ztp-a", platform="cisco_iosxe", pending=True,
                         address_source="ztp", mgmt_mac=MAC, reserved_address=ADDR)
        kea = KeaIntegration()
        body = [{"result": 0, "arguments": {"leases": [
            {"ip-address": ADDR, "hw-address": MAC, "state": 0, "expire": 9e9}]}}]
        kea.command = lambda c, service=None: (
            {"ok": False, "error": "unsupported"} if "by-hw" in c else {"ok": True, "result": body})
        reached = {}
        out = onboard.verify_device(repo, "bp-ztp-a", "probe",
                                    online=lambda ip: bool(ip),
                                    reach=lambda ip, *a, **k: reached.setdefault("ip", ip) and "bp-ztp-a#",
                                    interface="GigabitEthernet2", kea=kea)
        assert reached.get("ip") == ADDR, out


# ── step 4: the pending row reports ZTP states from their own sources ──────

class _ProgressKea:
    def __init__(self, reservation="reserved", reserved_to=ADDR, lease="found"):
        self.res, self.to, self.lease = reservation, reserved_to, lease

    def reservation_for(self, mac):
        return {"state": self.res, "address": self.to if self.res == "reserved" else "",
                "error": "down" if self.res == "unknown" else ""}

    def lease_for(self, mac):
        return {"state": self.lease, "address": ADDR if self.lease == "found" else "",
                "error": "down" if self.lease == "unknown" else ""}


ENTRY = {"name": "bp-ztp-a", "mgmt_mac": MAC, "reserved_address": ADDR,
         "address_source": "ztp"}
SERVED = {"actor": f"ztp:{ADDR}", "what": "bootstrap_config", "target": "bp-ztp-a",
          "at": "2026-09-27T02:00:00Z", "peer": ADDR, "sha256": "ab" * 32}
REFUSED = {"actor": f"ztp:{ADDR}", "what": "bootstrap_config_refused", "target": "bp-ztp-a",
           "at": "2026-09-27T01:59:00Z", "peer": ADDR, "detail": "asked for 'network-confg'"}


class TestThePendingRow:
    from modules.nsot import ztp as _z

    @pytest.mark.parametrize("kea,fetches,stage", [
        (_ProgressKea(reservation="not_reserved"), [], "reservation_missing"),
        (_ProgressKea(reserved_to="192.0.2.77"), [], "reservation_missing"),
        (_ProgressKea(lease="none"), [], "reserved_not_leased"),
        (_ProgressKea(), [], "leased_not_fetched"),
        (_ProgressKea(), [REFUSED], "asked_not_served"),
        (_ProgressKea(), [SERVED, REFUSED], "fetched_not_reached"),
        # C1531: a fetch recorded is never undone by a later Kea read: its lease ended as its
        # static address took over, or Kea could not be asked, and it still fetched. A
        # reservation known missing still leads (a fault of its own).
        (_ProgressKea(lease="none"), [SERVED], "fetched_not_reached"),
        (_ProgressKea(lease="unknown"), [SERVED], "fetched_not_reached"),
        (_ProgressKea(reservation="unknown"), [SERVED], "fetched_not_reached"),
        (_ProgressKea(reservation="not_reserved"), [SERVED], "reservation_missing"),
    ])
    def test_each_stage_is_derived_from_its_facts(self, kea, fetches, stage):
        from modules.nsot import ztp
        assert ztp.progress(ENTRY, kea=kea, fetches=fetches)["stage"] == stage

    def test_a_different_reserved_address_is_named(self):
        from modules.nsot import ztp
        out = ztp.progress(ENTRY, kea=_ProgressKea(reserved_to="192.0.2.77"), fetches=[])
        assert "192.0.2.77" in out["summary"]

    def test_a_refused_fetch_is_said_with_its_reason(self):
        from modules.nsot import ztp
        out = ztp.progress(ENTRY, kea=_ProgressKea(), fetches=[REFUSED])
        assert "ASKED 1 time(s)" in out["summary"] and "network-confg" in out["summary"]

    def test_the_fetch_names_its_time_and_hash(self):
        from modules.nsot import ztp
        out = ztp.progress(ENTRY, kea=_ProgressKea(), fetches=[SERVED])
        assert "2026-09-27T02:00:00Z" in out["summary"] and "abababababab" in out["summary"]

    def test_c1467_the_lease_says_when_the_device_last_asked(self):
        """Kea's last transaction with the client (its `cltt`), carried as the lease's time,
        so the stop rule counts from when the device asked; none from Kea is none here."""
        from modules.nsot import ztp

        class Asked(_ProgressKea):
            def lease_for(self, mac):
                return dict(super().lease_for(mac), cltt=1_790_000_000)

        out = ztp.progress(ENTRY, kea=Asked(), fetches=[])
        assert out["lease"]["at"] == "2026-09-21T14:13:20Z", out["lease"]
        assert ztp.progress(ENTRY, kea=_ProgressKea(), fetches=[])["lease"]["at"] == ""

    def test_another_devices_fetch_does_not_count(self):
        from modules.nsot import ztp
        other = dict(SERVED, target="bp-ztp-b")
        assert ztp.progress(ENTRY, kea=_ProgressKea(), fetches=[other])["stage"] == "leased_not_fetched"

    # C1187 (W4, 2026-10-17): the second s6, re-created at 19:27, showed the first
    # one's 19:17:38 fetch (sha ce0f3ae2debd) as its own "fetched", so Verify would
    # have run against a device holding the old credential. Only a fetch after THIS
    # onboarding's Create (its `onboarded_at`) is its own: the responder renders from
    # the credential staged at that Create, so a serve after it carries that one.
    RECREATED = dict(ENTRY, onboarded_at="2026-10-17T19:27:00Z")
    OLD = dict(SERVED, at="2026-10-17T19:17:38Z", sha256="ce0f3ae2debd" + "0" * 52)
    OLD_REFUSED = dict(REFUSED, at="2026-10-17T19:17:30Z")
    NEW = dict(SERVED, at="2026-10-17T19:36:27Z", sha256="f08b7c39893a" + "0" * 52)

    def test_a_fetch_before_this_onboardings_create_does_not_count(self):
        from modules.nsot import ztp
        out = ztp.progress(self.RECREATED, kea=_ProgressKea(), fetches=[self.OLD,
                                                                         self.OLD_REFUSED])
        assert out["stage"] == "leased_not_fetched", out
        assert out["fetch"] == {"state": "none"} and "ce0f3ae2debd" not in out["summary"]

    def test_a_fetch_after_create_still_counts(self):
        """The control: the same device's fetch after its Create is its own."""
        from modules.nsot import ztp
        out = ztp.progress(self.RECREATED, kea=_ProgressKea(), fetches=[self.NEW, self.OLD])
        assert out["stage"] == "fetched_not_reached", out
        assert out["fetch"]["count"] == 1 and "f08b7c39893a" in out["summary"], out
        assert "ce0f3ae2debd" not in out["summary"]

    @pytest.mark.parametrize("kea", [_ProgressKea(reservation="unknown"), _ProgressKea(lease="unknown")])
    def test_kea_that_cannot_be_asked_is_unknown_not_a_stage(self, kea):
        from modules.nsot import ztp
        out = ztp.progress(ENTRY, kea=kea, fetches=[])
        assert out["stage"] == "unknown" and "could not be asked" in out["summary"]


def _pending_page(monkeypatch, tmp_path, row):
    """A pending device's page on v2, for one manifest *row*."""
    import types

    import app as nmas

    ref = types.SimpleNamespace(name="probe", repo_dir=str(tmp_path))
    row = dict(row, identity="uid:" + row["name"], credential_findable=True)
    monkeypatch.setattr("modules.device_page.find_pending",
                        lambda name, ref=None, _r=(ref, row): _r)
    r = nmas.app.test_client().get("/v2/device/" + row["name"])
    assert r.status_code == 200, r.status_code
    return r.get_data(as_text=True)


def _read_by_the_reader(monkeypatch, row, progress):
    """*row*'s progress as the onboarding-progress reader reads it (*progress* standing in for
    Kea and the responder's rows, a probe that gets no answer), held as its store holds it:
    the page draws that read (C3166), never asking Kea on a request."""
    from modules.readers import onboarding_progress as OP

    value = OP.read(pop=[("probe", dict(row))], progress=progress,
                    probe=lambda address: (False, "answered neither ICMP nor TCP 22"))
    key = OP.key("probe", row["name"])
    monkeypatch.setattr(OP, "stored", lambda list_name, name: (
        (dict(value["devices"][key], read_at=value["read_at"]), "")
        if OP.key(list_name, name) == key else (None, "no read")))


class TestThePendingPageDrawsZtpProgress:
    """Today's /onboard/pending carried each ZTP row's progress, and its banner drew it, until
    both left at 7.8 (2026-10-17, P7-25): the onboarding-progress reader asks it for a ZTP
    device, and the device's page on v2 draws the stage and summary that read holds (C3166;
    and test_onboard_v2's banner-facts test)."""

    def test_only_a_ztp_device_carries_progress(self, monkeypatch, tmp_path):
        asked = []
        progress = lambda row, **_k: asked.append(  # noqa: E731
            row["name"]) or {"stage": "reserved_not_leased", "summary": "reserved"}
        row = dict(ENTRY, age_seconds=10, state="in_flight", onboarded_at="2026-10-01T09:00:00Z")
        _read_by_the_reader(monkeypatch, row, progress)
        html = _pending_page(monkeypatch, tmp_path, row)
        assert "reserved not leased" in html and asked == ["bp-ztp-a"]
        static = {"name": "r7", "address_source": "static", "mgmt_ip": "192.0.2.7",
                  "age_seconds": 10, "state": "in_flight", "onboarded_at": "2026-10-01T09:00:00Z"}
        _read_by_the_reader(monkeypatch, static, progress)
        html = _pending_page(monkeypatch, tmp_path, static)
        assert asked == ["bp-ztp-a"] and "<dt>ZTP</dt>" not in html

    def test_a_progress_that_raised_is_drawn_as_unknown_with_its_reason(self, monkeypatch,
                                                                       tmp_path):
        asked = []

        def boom(row, **_k):
            asked.append(row["name"])
            raise OSError("Kea down")
        row = dict(ENTRY, age_seconds=10, state="in_flight", onboarded_at="2026-10-01T09:00:00Z")
        _read_by_the_reader(monkeypatch, row, boom)
        # The live seam the reader asks by default, recorded too: the page asks neither.
        monkeypatch.setattr("modules.nsot.ztp.progress", boom)
        html = _pending_page(monkeypatch, tmp_path, row)
        assert asked == ["bp-ztp-a"], "the page asked for the progress again as it drew"
        assert "unknown" in html and "its progress could not be read: OSError: Kea down" in html


class TestPhaseTwoIsUnchanged:
    """Step 5: a ztp device is a dhcp device on every path phase 2 touches.
    Every comparison that singles out "dhcp" alone in onboard.py is a
    PLAN-TIME branch for the dhcp source itself, and is declared here. A new
    one, anywhere else, would be a path ztp silently does not take."""

    DECLARED = {"blocking_reasons", "address_claim", "build_plan"}

    def test_every_dhcp_only_comparison_is_a_declared_plan_branch(self):
        import ast

        tree = ast.parse(open(onboard.__file__, encoding="utf-8").read())
        found = set()
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef):
                continue
            for node in ast.walk(fn):
                if (isinstance(node, ast.Compare)
                        and any(isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops)
                        and any(isinstance(c, ast.Constant) and c.value == "dhcp"
                                for c in [node.left, *node.comparators])):
                    found.add(fn.name)
        assert found, "the scan found nothing; it can no longer see a dhcp comparison"
        assert found == self.DECLARED, found


# ── step 6: abandon reverses it ─────────────────────────────────────────────

class TestAbandon:
    def _repo(self, tmp_path, monkeypatch, source="ztp"):
        from modules.nsot import manifest as _m, repo as _repo
        from modules.nsot.repo import adopt_identity

        list_dir = tmp_path / "probe"
        repo = str(list_dir / "config_repo")
        os.makedirs(os.path.join(repo, "host_vars"), exist_ok=True)
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda _n: str(list_dir))
        monkeypatch.setattr("modules.secrets_store.KEY_FILE", str(tmp_path / "key.key"))
        _repo.init_repo(repo)
        identity = adopt_identity(hostname="bp-ztp-a", mgmt_ip="")
        _m.upsert_device(repo, identity, "bp-ztp-a", platform="cisco_iosxe", pending=True,
                         address_source=source, mgmt_mac=MAC, reserved_address=ADDR)
        return repo

    def _abandon(self, repo, remover, **kw):
        return onboard.abandon_onboarding(
            repo, "bp-ztp-a", "probe", actor="op@example.com",
            remove_netbox=lambda *a, **k: {"ok": True, "deleted": [], "skipped": []},
            remove_reservation=remover, **kw)

    def test_the_reservation_goes_first_and_the_name_is_released(self, tmp_path, monkeypatch):
        repo = self._repo(tmp_path, monkeypatch)
        calls = []
        out = self._abandon(repo, lambda mac: calls.append(mac) or {
            "ok": True, "outcomes": {MAC: {"outcome": "removed", "detail": f"{MAC} -> {ADDR}"}}})
        assert calls == [MAC]
        assert [st["step"] for st in out["steps"]] == list(onboard.ZTP_ABANDON_STEPS)
        assert out["ok"] and out["released"] == "bp-ztp-a", out

    def test_an_already_absent_reservation_is_not_a_failure(self, tmp_path, monkeypatch):
        repo = self._repo(tmp_path, monkeypatch)
        out = self._abandon(repo, lambda mac: {
            "ok": True, "outcomes": {MAC: {"outcome": "absent", "detail": "no reservation"}}})
        assert out["ok"], out

    def test_a_reservation_that_remains_keeps_the_name(self, tmp_path, monkeypatch):
        from modules.nsot import manifest as _m

        repo = self._repo(tmp_path, monkeypatch)
        out = self._abandon(repo, lambda mac: {"ok": False, "error": "Kea unreachable",
                                               "outcomes": {}})
        assert not out["ok"] and not out["released"]
        assert any(r["step"] == "reservation" for r in out["remaining"])
        assert "not released" in [s for s in out["steps"] if s["step"] == "identity"][0]["detail"]
        assert _m.find_by_name(repo, "bp-ztp-a")[0], "the name was released anyway"

    def test_a_dry_run_removes_nothing(self, tmp_path, monkeypatch):
        repo = self._repo(tmp_path, monkeypatch)
        calls = []
        self._abandon(repo, lambda mac: calls.append(mac), dry_run=True)
        assert calls == []

    def test_another_source_has_no_reservation_step(self, tmp_path, monkeypatch):
        repo = self._repo(tmp_path, monkeypatch, source="dhcp")
        calls = []
        out = self._abandon(repo, lambda mac: calls.append(mac))
        assert calls == [] and "reservation" not in [st["step"] for st in out["steps"]]

    def test_a_refused_removal_keeps_the_name_and_says_why(self, tmp_path, monkeypatch):
        """Found by a control that passed: the only failure fixture had empty
        outcomes, so a mutated check crashed into the exception branch and
        stayed correct by accident. A REFUSED removal is the real case."""
        repo = self._repo(tmp_path, monkeypatch)
        out = self._abandon(repo, lambda mac: {"ok": False, "outcomes": {
            MAC: {"outcome": "refused",
                  "detail": f"{MAC} is reserved outside the fragment"}}})
        step = [s for s in out["steps"] if s["step"] == "reservation"][0]
        assert not step["ok"] and "reserved outside the fragment" in step["detail"]
        assert not out["released"]


class TestAskedAndNotServed:
    """M4: a ZTP device's patience is finite (AutoInstall gave up after about
    2.5 minutes and nine requests), so "it asked and we did not answer" is a
    state of its own, and it names the consequence."""

    UNATTRIBUTED = {"actor": "ztp:::ffff:192.0.2.50", "what": "bootstrap_config_refused",
                    "target": "?", "peer": "::ffff:192.0.2.50", "at": "2026-09-27T02:50:00Z",
                    "detail": "192.0.2.50 holds no reservation the tool wrote"}

    def test_a_refusal_recorded_as_unattributed_is_still_this_device(self):
        from modules.nsot import ztp
        first = dict(self.UNATTRIBUTED, at="2026-09-27T02:48:23Z")
        out = ztp.progress(ENTRY, kea=_ProgressKea(), fetches=[self.UNATTRIBUTED, first])
        assert out["stage"] == "asked_not_served", out
        assert "ASKED 2 time(s) between 2026-09-27T02:48:23Z and 2026-09-27T02:50:00Z" in out["summary"]
        assert "needs a reload" in out["summary"]

    def test_a_request_from_another_address_is_not_this_device(self):
        from modules.nsot import ztp
        other = dict(self.UNATTRIBUTED, peer="192.0.2.99", actor="ztp:192.0.2.99")
        out = ztp.progress(ENTRY, kea=_ProgressKea(), fetches=[other])
        assert out["stage"] == "leased_not_fetched"

    def test_a_serve_after_refusals_is_fetched(self):
        from modules.nsot import ztp
        out = ztp.progress(ENTRY, kea=_ProgressKea(), fetches=[SERVED, self.UNATTRIBUTED])
        assert out["stage"] == "fetched_not_reached"


class TestTheResponderRow:
    """Its own job-health row: a responder that cannot serve fails an
    onboarding rather than delaying it."""

    def _run(self, socket_props, journal, journal_ok=True):
        def run(cmd):
            if cmd[:2] == ["systemctl", "show"]:
                return (0, socket_props) if socket_props is not None else (1, "")
            if cmd[0] == "journalctl":
                return (0, journal) if journal_ok else (1, "")
            raise AssertionError(cmd)
        return run

    def _rows(self, props, journal="", journal_ok=True, fragment="/etc/kea/nmas/r.json"):
        from modules import job_health
        return job_health.ztp_responder_rows(run=self._run(props, journal, journal_ok),
                                             get=lambda k, d="": fragment)

    ACTIVE = "LoadState=loaded\nActiveState=active\nListen=[::]:69 (Datagram)\n"

    def test_nothing_while_ztp_is_not_configured(self):
        assert self._rows(self.ACTIVE, fragment="") == []

    def test_not_installed_and_socket_down(self):
        assert self._rows("LoadState=not-found\n")[0]["state"] == "not_installed"
        assert self._rows("LoadState=loaded\nActiveState=inactive\n")[0]["state"] == "socket_down"

    def test_listening_and_never_started_is_ok_and_says_so(self):
        row = self._rows(self.ACTIVE, "")[0]
        assert row["state"] == "ok" and "not started yet" in row["detail"]

    def test_a_handler_failure_since_the_last_start_is_failing(self):
        journal = ("1000.0 host nmas-ztp-responder: INFO serving ZTP bootstrap configs on ('::', 69)\n"
                   "1010.0 host nmas-ztp-responder: ERROR ztp responder: handler FAILED for 192.0.2.50\n")
        row = self._rows(self.ACTIVE, journal)[0]
        assert row["state"] == "failing" and "needs a reload" in row["detail"]

    def test_failures_before_the_last_start_do_not_count(self):
        journal = ("1000.0 host x: Exception in thread Thread-15 (handle):\n"
                   "1100.0 host x: INFO serving ZTP bootstrap configs on ('::', 69)\n")
        assert self._rows(self.ACTIVE, journal)[0]["state"] == "ok"

    def test_an_unreadable_journal_is_unknown(self):
        assert self._rows(self.ACTIVE, journal_ok=False)[0]["state"] == "unknown"


# ── M4, second attempt: fetched and applied, and SSH never came up ──────────

class TestAZtpDeviceGeneratesItsOwnSshKey:
    """vrnetlab's day-0 config was the only thing that ever generated a
    C8000v's SSH key (the reason it is not in GENERATES_SSH_KEY). A ZTP device
    has no day-0 config from vrnetlab, so M4's node applied its config, had no
    key, and refused TCP 22 in 3 ms."""

    def test_the_ztp_render_generates_a_key_after_the_hostname_and_domain(self, tmp_path, monkeypatch):
        cfg = _plan(tmp_path, monkeypatch).bootstrap_config.splitlines()
        key = [i for i, l in enumerate(cfg) if l.startswith("crypto key generate rsa modulus")]
        assert len(key) == 1, cfg
        assert cfg.index("hostname bp-ztp-a") < key[0]
        assert [i for i, l in enumerate(cfg) if l.startswith("ip domain name")][0] < key[0]
        assert "ip ssh version 2" in cfg

    def test_another_c8000v_generates_one_unless_its_environment_brings_ssh_up(
            self, tmp_path, monkeypatch):
        """The floor, since C663 step 3 keyed on the ENVIRONMENT NetBox records: an emulator
        that brings SSH up keeps its key (a second generation would replace a key the device
        is using); a device with no environment generates its own."""
        from modules.nsot import device_environment as DE
        emulated = DE.Environment(owned_lines=("ip ssh maxstartups 128",), source="test")
        monkeypatch.setattr(DE, "read", lambda h, **k: emulated)
        plan = _plan(tmp_path, monkeypatch, address_source="dhcp", mgmt_ip="",
                     ztp_check=None, kea=_NoKea())
        assert "crypto key generate" not in plan.bootstrap_config
        assert plan.environment["owns_ssh"] is True
        monkeypatch.setattr(DE, "read", lambda h, **k: DE.NONE)
        plan = _plan(tmp_path, monkeypatch, address_source="dhcp", mgmt_ip="",
                     ztp_check=None, kea=_NoKea())
        assert "crypto key generate rsa modulus 2048" in plan.bootstrap_config

    def test_the_re_render_is_byte_identical_to_the_plan(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars, repo as _repo

        plan = _plan(tmp_path, monkeypatch, manager_interface="GigabitEthernet2")
        list_dir = tmp_path / "probe"
        repo = str(list_dir / "config_repo")
        os.makedirs(os.path.join(repo, "host_vars"), exist_ok=True)
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda _n: str(list_dir))
        monkeypatch.setattr("modules.secrets_store.KEY_FILE", str(tmp_path / "key.key"))
        _repo.init_repo(repo)
        hostvars.write_committed(repo, {"hostname": "bp-ztp-a", "bootstrap": {
            "source": "ztp", "interface": "GigabitEthernet2", "mac": MAC,
            "domain": "rcn.lab", "platform": "cisco_iosxe", "address": "", "mask": ""}})
        from tests.intent_fixture import commit_intent; commit_intent(repo)  # read from HEAD (C104)
        onboard.stage_bootstrap_credential(repo, "bp-ztp-a", "Secret123")
        out = onboard.bootstrap_artifact(repo, "bp-ztp-a")
        assert out["ok"], out["reason"]
        assert out["config"] == plan.bootstrap_config


class _NoKea:
    def reservation_for(self, mac):
        return {"state": "reserved", "address": "192.0.2.40", "source": "config", "error": ""}


def test_a_phase_two_stop_is_logged_with_its_step_and_reason(tmp_path, monkeypatch, caplog):
    """M4: the reason lived only in a response body the browser overwrote,
    and the app log held the status and nothing else."""
    import logging

    from modules.nsot import repo as _repo

    repo = str(tmp_path / "config_repo")
    os.makedirs(repo)
    _repo.init_repo(repo)
    with caplog.at_level(logging.WARNING, logger="modules.nsot.onboard"):
        out = onboard.run_phase_two(repo, "bp-nobody", "probe")
    assert not out["ok"]
    assert any("phase 2 for bp-nobody stopped at verify" in r.getMessage() for r in caplog.records)


class TestTheVerifyResultStaysOnScreen:
    """v2's Verify draws its result in place on the pending device's page, from the recorded
    row (`onboard_verify_result`, the real builder here), and leaves it there. Today's
    banner's Verify, executed here until it left at 7.8 (2026-10-17, P7-25), reloaded the
    banner on no result and toasted the level; v2 draws a refusal in place, naming why."""

    @staticmethod
    def _payload(run):
        from modules.nsot.onboard import PHASE_TWO_STEPS
        from modules.preview_confirm import onboard_verify_result

        steps = run.pop("steps")
        ran = {st["step"] for st in steps}
        steps += [{"step": st, "ok": False, "detail": "did not run"}
                  for st in PHASE_TWO_STEPS if st not in ran]
        row = dict({"at": "2026-09-28T10:00:00Z", "kind": "verify", "device": "bp-ztp-a",
                    "actor": "p@example.com", "mgmt_ip": "192.0.2.50", "steps": steps}, **run)
        return dict(run, steps=steps, result=onboard_verify_result(row))

    @staticmethod
    def _run(monkeypatch, payload, status=409):
        import html as _h
        import types

        import app as nmas
        from routes import onboard as core

        who = types.SimpleNamespace(actor="p@example.com", kind="person", peer="192.0.2.5",
                                    is_identified=True)
        monkeypatch.setattr("modules.identity.require", lambda *a, **k: (who, None))
        ran = []
        monkeypatch.setattr(core, "verify_run", lambda name, data, ident: ran.append(
            (name, data.get("fingerprint"), ident.actor)) or (payload, status))
        r = nmas.app.test_client().post("/v2/onboard/bp-ztp-a/verify", data={
            "list_name": "ztp-a", "fingerprint": "a1b2c3d4e5f60718"})
        return " ".join(_h.unescape(r.get_data(as_text=True)).split()), ran

    def test_a_failure_is_left_on_screen_with_its_reason(self, monkeypatch):
        html, ran = self._run(monkeypatch, self._payload({
            "ok": False, "reason": "did not answer", "steps": [
                {"step": "verify", "ok": False, "detail": "did_not_answer"}],
            "verify": {"state": "did_not_answer", "error": "tcp/22 refused", "causes": [
                {"cause": "not booted", "why": "nothing answers", "where": "console",
                 "command": "show version"}]}}))
        assert ran == [("bp-ztp-a", "a1b2c3d4e5f60718", "p@example.com")], ran
        assert "did not answer" in html and "nothing about it has changed" in html, html[-2000:]
        assert "tcp/22 refused" in html and "not booted" in html
        assert "is onboarded" not in html

    def test_a_stop_after_verify_names_the_step_and_the_reason(self, monkeypatch):
        html, ran = self._run(monkeypatch, self._payload({
            "ok": False, "reason": "the capture timed out", "steps": [
                {"step": "verify", "ok": True, "detail": "answered"},
                {"step": "capture", "ok": False, "detail": "timeout"}],
            "verify": {"state": "answered"}}))
        assert ran == [("bp-ztp-a", "a1b2c3d4e5f60718", "p@example.com")], ran
        assert "stopped at capture" in html and "the capture timed out" in html
        assert "nothing about it has changed" not in html

    def test_a_success_is_drawn_and_left_too(self, monkeypatch):
        from modules.nsot.onboard import PHASE_TWO_STEPS

        html, ran = self._run(monkeypatch, self._payload({
            "ok": True, "golden": {"commit": "0123456789ab"},
            "steps": [{"step": st, "ok": True, "detail": ""} for st in PHASE_TWO_STEPS],
            "verify": {"state": "answered"}}), status=200)
        assert ran == [("bp-ztp-a", "a1b2c3d4e5f60718", "p@example.com")], ran
        assert "is onboarded" in html and "Open bp-ztp-a's page" in html

    def test_no_result_is_a_refusal_with_its_reason_never_a_blank(self, monkeypatch):
        html, ran = self._run(monkeypatch, {"ok": False, "error": "requires a verified person"},
                              status=403)
        assert ran == [("bp-ztp-a", "a1b2c3d4e5f60718", "p@example.com")], ran
        assert "<strong>Not verified:</strong> requires a verified person" in html


class TestAZtpRenderUsesTheStrongerCredentialForm:
    """C52: `password 0` exists because vrnetlab injects its own user line
    first and a `secret` line for the same user is refused. On a ZTP device
    nothing injects one, so the render uses `secret 0`."""

    def test_ztp_gets_secret_0(self, tmp_path, monkeypatch):
        cfg = _plan(tmp_path, monkeypatch).bootstrap_config
        assert "username admin privilege 15 secret 0 " in cfg
        assert "password 0" not in cfg

    def test_another_c8000v_takes_the_password_form_only_where_an_account_is_injected(
            self, tmp_path, monkeypatch):
        """The floor, since C663 step 3 keyed on the ENVIRONMENT NetBox records, never the
        platform: an injected account forces the password form; none, the secret form."""
        from modules.nsot import device_environment as DE
        emulated = DE.Environment(owned_lines=("username admin privilege 15 password admin",),
                                  source="test")
        monkeypatch.setattr(DE, "read", lambda h, **k: emulated)
        plan = _plan(tmp_path, monkeypatch, address_source="dhcp", mgmt_ip="",
                     ztp_check=None, kea=_NoKea())
        assert "username admin privilege 15 password 0 " in plan.bootstrap_config
        assert plan.environment["injects_user"] is True
        monkeypatch.setattr(DE, "read", lambda h, **k: DE.NONE)
        plan = _plan(tmp_path, monkeypatch, address_source="dhcp", mgmt_ip="",
                     ztp_check=None, kea=_NoKea())
        assert "username admin privilege 15 secret 0 " in plan.bootstrap_config
