"""C529 step 5, the subnet move's plan (`modules/dhcp_subnets.py`), on the host's own Kea main
files as captured 2026-10-11 (tests/fixtures/kea/kea-dhcp4.conf and kea-dhcp6.conf, after step
2: each subnet already takes its reservations from Mercury's file).

- the subnet array moves VERBATIM into Mercury's file (comments, layout and the reservation
  includes kept), and Kea's file keeps one include in its place, nothing else changed;
- a file already moved reads as done; a "shared-networks" key, a subnet key found other than
  once, or a value that is not an array is refused by name;
- a key named inside a comment or a string is not the key.
(That Kea 2.4.1 resolves the include inside an included file was measured on the host's own
kea-dhcp4 and kea-dhcp6 -t before this was relied on: docs/OPEN_FINDINGS.md, C529.)
"""

import ipaddress
import json
import os
import re

import pytest

from modules import dhcp_subnets as S

KEA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "kea")


def _main(name):
    with open(os.path.join(KEA, name), encoding="utf-8") as fh:
        return fh.read()


def _strip(text):
    """The text as JSON: comments and include directives removed (enough to read the shape)."""
    text = re.sub(r"<\?include \"[^\"]+\"\?>", "[]", text)
    return re.sub(r"(?m)^\s*(//|#).*$", "", text)


@pytest.mark.parametrize("family, name, key, ids", [
    ("IPv4", "kea-dhcp4.conf", "subnet4", [10, 20, 255]),
    ("IPv6", "kea-dhcp6.conf", "subnet6", [10, 20, 30]),
])
def test_the_array_moves_verbatim_and_one_include_takes_its_place(family, name, key, ids):
    main = f"/etc/kea/{name}"
    text = _main(name)
    p = S.move_plan(text, main, family)
    assert p["state"] == "move" and p["refused"] == ""
    assert p["file"] == f"/etc/kea/nmas/subnets{family[-1]}.json"
    moved = p["subnets_text"].rstrip("\n")
    assert moved in text, "verbatim"
    assert moved.startswith("[") and moved.endswith("]")
    assert [s["id"] for s in json.loads(_strip(moved))] == ids
    assert moved.count("<?include") == len(ids), "every subnet's reservation include kept"
    assert p["candidate"] == text.replace(moved, f'<?include "{p["file"]}"?>')
    assert f'"{key}": <?include "{p["file"]}"?>' in p["candidate"]
    again = S.move_plan(p["candidate"], main, family)
    assert again["state"] == "done", "a file already moved is left alone"


def test_the_ipv6_file_s_comments_stay_in_kea_s_file():
    text = _main("kea-dhcp6.conf")
    p = S.move_plan(text, "/etc/kea/kea-dhcp6.conf", "IPv6")
    head = text.split('"subnet6"')[0]
    assert head.count("//") >= 10 and p["candidate"].startswith(head)


def test_shared_networks_are_refused():
    text = _main("kea-dhcp4.conf").replace('"subnet4": [', '"shared-networks": [], "subnet4": [')
    p = S.move_plan(text, "/etc/kea/kea-dhcp4.conf", "IPv4")
    assert p["state"] == "refused" and '"shared-networks"' in p["refused"]


def test_a_key_in_a_comment_or_a_string_is_not_the_key():
    text = _main("kea-dhcp4.conf")
    noisy = text.replace('"subnet4": [',
                         '// "subnet4": [ in a comment\n"comment": "\\"subnet4\\": [",\n'
                         '"subnet4": [', 1)
    p = S.move_plan(noisy, "/etc/kea/kea-dhcp4.conf", "IPv4")
    assert p["state"] == "move", p["refused"]


@pytest.mark.parametrize("change, words", [
    (lambda t: t.replace('"subnet4": [', '"subnet4": [], "x": { "subnet4": [', 1) + "}",
     "found 2 times"),
    (lambda t: t.replace('"subnet4": [', '"subnet4": { "a": [', 1), "is not an array"),
], ids=["twice", "not-an-array"])
def test_what_is_not_one_array_is_refused_by_name(change, words):
    p = S.move_plan(change(_main("kea-dhcp4.conf")), "/etc/kea/kea-dhcp4.conf", "IPv4")
    assert p["state"] == "refused" and words in p["refused"]


# --- the host step's proof: before and after, compared ----------------------------------------

def _tool():
    import importlib.machinery
    import importlib.util
    path = os.path.join(os.path.dirname(KEA), "..", "..", "scripts", "nmas-kea-subnet-files")
    loader = importlib.machinery.SourceFileLoader("nmas_kea_subnet_files", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def _snapshot():
    """A snapshot from the lab's own Kea answers (tests/fixtures/kea/), as the tool takes one."""
    def load(name):
        with open(os.path.join(KEA, name), encoding="utf-8") as fh:
            return json.load(fh)

    class FakeKea:
        def command(self, cmd, services):
            svc = services[0]
            name = {"config-get": f"{svc}-config-get.json",
                    "lease4-get-all": "dhcp4-lease4-get-all.json",
                    "lease6-get-all": "dhcp6-lease6-get-all.json"}[cmd]
            return {"ok": True, "result": load(name)}
    return _tool().snapshot(FakeKea())


def test_a_snapshot_holds_both_families_leases_and_configuration():
    snap = _snapshot()
    assert set(snap) == {"IPv4", "IPv6"}
    assert snap["IPv4"]["leases"] and snap["IPv6"]["leases"]
    assert "hash" not in snap["IPv4"]["config"] and snap["IPv4"]["config"]["subnet4"]


def test_equal_snapshots_compare_equal_and_any_move_is_named():
    tool = _tool()
    before = _snapshot()
    assert tool.compare(before, json.loads(json.dumps(before))) == []
    after = json.loads(json.dumps(before))
    after["IPv4"]["leases"].pop()
    after["IPv6"]["config"]["valid-lifetime"] = 1
    moved = tool.compare(before, after)
    assert any("IPv4: 1 leases before and not after" in m for m in moved), moved
    assert any("IPv6: Kea's configuration key 'valid-lifetime' differs" in m for m in moved)


def test_the_update_page_s_check_reads_done_only_when_both_families_moved(tmp_path, monkeypatch):
    from modules import host_steps
    files = {}
    for family, name in (("IPv4", "kea-dhcp4.conf"), ("IPv6", "kea-dhcp6.conf")):
        files[family] = tmp_path / name
        files[family].write_text(_main(name))
    monkeypatch.setattr("modules.dhcp_reservations.main_config",
                        lambda list_name, family: str(files[family]))
    got = host_steps.check_kea_subnet_files()
    assert got["state"] == "not_done" and "IPv4" in got["detail"] and "IPv6" in got["detail"]
    for family in files:
        p = S.move_plan(files[family].read_text(), str(files[family]), family)
        files[family].write_text(p["candidate"])
    assert host_steps.check_kea_subnet_files()["state"] == "done"


# --- board C: a subnet changed (C529 step 3) -------------------------------------------------

class SubnetKea:
    """Kea as captured, its subnets read from Mercury's subnet file at `config-reload` (and at
    start), each subnet's reservations from the file it includes."""

    def __init__(self, files, reloads=True):
        def load(name):
            with open(os.path.join(KEA, name), encoding="utf-8") as fh:
                return json.load(fh)
        self.base = {"dhcp4": load("dhcp4-config-get.json"),
                     "dhcp6": load("dhcp6-config-get.json")}
        self.leases = {"dhcp4": load("dhcp4-lease4-get-all.json"),
                       "dhcp6": load("dhcp6-lease6-get-all.json")}
        self.files, self.reloads, self.sent = files, reloads, []
        self.deletes = True
        self.loaded = {svc: self._read(svc) for svc in self.base}

    def is_configured(self):
        return True

    def _read(self, svc):
        with open(self.files[svc], encoding="utf-8") as fh:
            subs = S.load(fh.read())
        for s in subs:
            r = s.get("reservations")
            if isinstance(r, str) and r.startswith("@@kea-include:"):
                with open(r[len("@@kea-include:"):-2], encoding="utf-8") as fh:
                    s["reservations"] = json.load(fh)
        return subs

    def command(self, cmd, service=None, arguments=None):
        svc = service if isinstance(service, str) else (service or ["dhcp4"])[0]
        self.sent.append((cmd, svc))
        if cmd in ("lease4-del", "lease6-del"):
            held = self.leases[svc][0]["arguments"]["leases"]
            hit = [x for x in held if x["ip-address"] == arguments["ip-address"]]
            if self.deletes:
                held[:] = [x for x in held if x not in hit]
            return {"ok": True, "result": [{"result": 0 if hit else 3}]}
        if cmd == "config-get":
            doc = json.loads(json.dumps(self.base[svc]))
            root = doc[0]["arguments"]["Dhcp4" if svc == "dhcp4" else "Dhcp6"]
            root["subnet4" if svc == "dhcp4" else "subnet6"] = json.loads(
                json.dumps(self.loaded[svc]))
            return {"ok": True, "result": doc}
        if cmd.endswith("-get-all"):
            return {"ok": True, "result": self.leases[svc]}
        if cmd == "config-reload":
            if self.reloads:
                self.loaded[svc] = self._read(svc)
            return {"ok": True, "result": [{"result": 0}]}
        return {"ok": False, "error": f"unexpected {cmd}"}


@pytest.fixture
def moved(tmp_path, monkeypatch):
    """Kea's folder after the subnet move: the captured main files, their subnets in Mercury's
    files (reservation includes pointed at empty files beside them), the main files including
    them."""
    from modules import dhcp_reservations as D
    (tmp_path / "nmas").mkdir()
    mains, files = {}, {}
    for family, svc, name in (("IPv4", "dhcp4", "kea-dhcp4.conf"),
                              ("IPv6", "dhcp6", "kea-dhcp6.conf")):
        main = str(tmp_path / name)
        text = _main(name).replace("/etc/kea/nmas/", str(tmp_path / "nmas") + "/")
        for path in re.findall(r'<\?include "([^"]+)"\?>', text):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("[]\n")
        p = S.move_plan(text, main, family)
        with open(p["file"], "w", encoding="utf-8") as fh:
            fh.write(p["subnets_text"])
        with open(main, "w", encoding="utf-8") as fh:
            fh.write(p["candidate"])
        mains[family], files[svc] = main, p["file"]
    monkeypatch.setattr(D, "main_config", lambda list_name, family: mains[family])
    monkeypatch.setattr("modules.readers.dhcp._ztp_ids", lambda config: [255])
    return {"mains": mains, "files": files, "kea": SubnetKea(files)}


class TestBoardBAfterTheMove:
    """C701 (found 2026-10-12 doing sitting 2 step 1 on the host): after the subnet move, board
    B's plan looked for each subnet's reservation include in Kea's own file, found none, and
    refused every reservation, naming a host step that had run. It now asks the shape the files
    have (`reservation_files`)."""

    def test_a_reservation_plans_after_the_move(self, moved):
        from modules import dhcp_reservations as D
        for family, subnet, key, ident, address in (
                ("IPv4", "10", "hw-address", "aa:c1:ab:99:f6:e2", "10.10.10.100"),
                ("IPv6", "10", "duid", "00:03:00:01:aa:c1:ab:99:f6:e2", "2001:db8:10::107")):
            p = D.plan("Lab", {"op": "add", "family": family, "subnet": subnet, "key": key,
                               "identity": ident, "address": address, "hostname": "h1"},
                       kea=moved["kea"])
            assert p["refused"] == "" and p["ok"], (family, p["refused"])

    def test_a_moved_subnet_without_its_include_names_mercury_s_file(self, moved):
        from modules import dhcp_reservations as D
        path = moved["files"]["dhcp4"]
        subs = S.load(open(path, encoding="utf-8").read())
        for s in subs:
            if s.get("id") == 10:
                s.pop("reservations", None)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(subs, indent=2))
        p = D.plan("Lab", {"op": "add", "family": "IPv4", "subnet": "10", "key": "hw-address",
                           "identity": "aa:c1:ab:99:f6:e2", "address": "10.10.10.100",
                           "hostname": "h1"}, kea=moved["kea"])
        assert f"Kea's configuration ({path}) does not take subnet 10's reservations" \
            in p["refused"]
        assert "c529-step2-reservation-files.sh" in p["refused"]


def _reached(config_path: str, seen=None) -> str:
    """The text Kea would read from *config_path*, every include followed (two levels deep is
    the most the files have): what a `kea-dhcp -t` of it checks."""
    with open(config_path, encoding="utf-8") as fh:
        text = fh.read()
    for path in re.findall(r'<\?include "([^"]+)"\?>', text):
        text = text.replace(f'<?include "{path}"?>', _reached(path))
    return text


class TestKeasCheckReachesTheCandidateAfterTheMove:
    """C701: after the move Kea's file includes Mercury's subnet file, which names each subnet's
    reservation file. The check before a reservation write substituted the candidate into Kea's
    file only, a no-op once the include had moved, so `kea -t` checked the LIVE files and a
    broken candidate passed. Board B's apply and onboarding's ZTP writer both use it."""

    def _check(self, moved, family, sid, candidate):
        from modules import dhcp_reservations as D
        from modules.nsot import ztp
        main = moved["mains"][family]
        with open(main, encoding="utf-8") as fh:
            main_text = fh.read()
        seen = {}

        def run(cfg):
            seen["text"] = _reached(cfg)
            return True, ""
        got = ztp._config_test(main_text, D.fragment(main, family, sid), candidate, run)
        return got, seen.get("text", "")

    def test_the_candidate_is_what_kea_checks(self, moved):
        marker = '[{"hw-address": "aa:c1:ab:99:f6:e2", "ip-address": "10.10.10.100"}]'
        got, text = self._check(moved, "IPv4", 10, marker + "\n")
        assert got == (True, "") and marker in text
        got, text = self._check(moved, "IPv6", 10, '[{"duid": "00:03"}]\n')
        assert '[{"duid": "00:03"}]' in text

    def test_onboarding_s_ztp_fragment_is_found_in_mercury_s_file(self, moved):
        from modules import dhcp_reservations as D
        from modules.nsot import ztp
        main = moved["mains"]["IPv4"]
        with open(main, encoding="utf-8") as fh:
            main_text = fh.read()
        frag = D.fragment(main, "IPv4", 255)
        assert f'<?include "{frag}"?>' not in main_text, "the floor: the include moved"
        assert ztp._includer(main, main_text, frag) == moved["files"]["dhcp4"]
        assert ztp._includer(main, main_text, frag + ".elsewhere") == ""

    def test_a_fragment_nothing_includes_is_refused_never_the_live_files(self, moved):
        from modules.nsot import ztp
        main = moved["mains"]["IPv4"]
        with open(main, encoding="utf-8") as fh:
            main_text = fh.read()
        ran = []
        got = ztp._config_test(main_text, os.path.join(os.path.dirname(main), "nmas", "x.json"),
                               "[]\n", lambda cfg: ran.append(cfg) or (True, ""))
        assert got[0] is False and "no file Kea's configuration includes names" in got[1]
        assert ran == []


class TestStepTwoSCheckAfterTheMove:
    """C529 step 2's Update-page check asked after step 5 moved the subnets out of Kea's file
    (the host, 2026-10-11 19:49 UTC): it read Kea's file for `"id": N,` lines, found none, and
    said not done. A check must stay true after a later step: it now reads the shape the files
    have, Mercury's subnet file once the move is done."""

    def test_done_on_the_captured_files_moved_verbatim(self, moved):
        from modules import host_steps
        got = host_steps.check_kea_reservation_files(kea=moved["kea"])
        assert got["state"] == "done", got

    def test_done_after_a_board_c_write_rewrote_mercury_s_file(self, moved):
        from modules import host_steps
        for path in moved["files"].values():
            with open(path, encoding="utf-8") as fh:
                subs = S.load(fh.read())
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(S.dump(list(reversed([dict(reversed(list(s.items()))) for s in subs]))))
        assert host_steps.check_kea_reservation_files(kea=moved["kea"])["state"] == "done"

    def test_a_subnet_without_its_include_is_named(self, moved):
        from modules import host_steps
        path = moved["files"]["dhcp6"]
        with open(path, encoding="utf-8") as fh:
            subs = S.load(fh.read())
        for s in subs:
            if s["id"] == 30:
                s["reservations"] = []
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(S.dump(subs))
        got = host_steps.check_kea_reservation_files(kea=moved["kea"])
        assert got == {"state": "not_done",
                       "detail": "still without Mercury's file: IPv6 subnet 30"}

    def test_a_subnet_kea_runs_that_mercury_s_file_lacks_is_refused_by_name(self, moved):
        from modules import host_steps
        path = moved["files"]["dhcp4"]
        with open(path, encoding="utf-8") as fh:
            subs = S.load(fh.read())
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(S.dump([s for s in subs if s["id"] != 20]))
        got = host_steps.check_kea_reservation_files(kea=moved["kea"])
        assert got["state"] == "not_done"
        assert "IPv4: subnet 20, which Kea runs, is not in" in got["detail"], got


def _intent():
    import yaml
    from modules.readers.dhcp import facts_from
    with open(os.path.join(os.path.dirname(KEA), "committed", "s1.yml"), encoding="utf-8") as fh:
        return facts_from({"s1": yaml.safe_load(fh)})


EDIT = {"op": "edit", "family": "IPv4", "id": "10", "pool": "10.10.10.101 - 10.10.10.149"}


class TestTheSubnetPlan:
    def test_a_pool_change_names_the_lease_it_strands_and_how_long_it_keeps_it(self, moved):
        p = S.plan("Lab", EDIT, kea=moved["kea"], intent=_intent())
        assert p["ok"], p["refused"]
        assert ("+", 'pools: [{"pool": "10.10.10.101 - 10.10.10.149"}]') in p["change"]
        stranded = [n for n in p["leases"] if n.startswith("10.10.10.100 ")]
        assert stranded and "keeps it until its lease ends 2027-10-" in stranded[0]
        # C3290: the instant, which the preview draws in the viewer's zone (`times`).
        assert re.search(r"until its lease ends 2027-10-\d\dT\d\d:\d\d:\d\dZ ", stranded[0]), \
            stranded[0]
        assert "Kea answers its renewals with silence: measured on Kea 2.4.1" in stranded[0]
        assert not any(n.startswith("10.10.10.102") for n in p["leases"]), "inside the pool"
        assert ("pass", "the gateway equals intent's VRRP address (10.10.10.1)") in p["checks"]

    def test_a_lifetime_has_kea_compute_both_timers_and_says_who_it_applies_to(self, moved):
        """E19 (the operator, 2026-10-13: "T1/T2 at 50%/80%"): Kea computes renew and rebind
        from each lease's own lifetime, so a reserved client's longer class lifetime renews at
        its own half, never at the pool's."""
        p = S.plan("Lab", dict(EDIT, pool="", valid="4 h"), kea=moved["kea"])
        assert ("+", "valid-lifetime: 14400") in p["change"]
        assert ("+", "calculate-tee-times: true") in p["change"]
        assert ("+", "t1-percent: 0.5") in p["change"] and ("+", "t2-percent: 0.8") in p["change"]
        assert not [c for c in p["change"] if c[0] == "+" and "-timer" in c[1]], p["change"]
        assert any("applies to leases granted or renewed after" in n for n in p["leases"])

    def test_a_lifetime_removes_the_subnet_s_fixed_timers(self, moved):
        """A subnet written with fixed timers (as Mercury wrote them before E19) loses them, or
        they would beat the computed ones."""
        path = moved["files"]["dhcp4"]
        subnets = S.load(open(path, encoding="utf-8").read())
        for s in subnets:
            s.update({"renew-timer": 15768000, "rebind-timer": 27594000})
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(S.dump(subnets))
        p = S.plan("Lab", dict(EDIT, pool="", valid="4 h"), kea=SubnetKea(moved["files"]))
        assert ("-", "renew-timer: 15768000") in p["change"], p["change"]
        assert ("-", "rebind-timer: 27594000") in p["change"], p["change"]

    def test_a_gateway_other_than_intent_s_is_said(self, moved):
        p = S.plan("Lab", dict(EDIT, pool="", gateway="10.10.10.254"), kea=moved["kea"],
                        intent=_intent())
        assert ("warn", "the gateway 10.10.10.254 is not intent's VRRP address (10.10.10.1)") \
            in p["checks"]

    @pytest.mark.parametrize("values, words", [
        (dict(EDIT, pool="10.10.20.1 - 10.10.20.9"), "does not lie inside 10.10.10.0/24"),
        (dict(EDIT, pool="10.10.10.9 - 10.10.10.1"), "ends before it starts"),
        (dict(EDIT, id="255"), "subnet 255 is ZTP's"),
        (dict(EDIT, pool="", gateway="10.10.20.1"), "is not in 10.10.10.0/24"),
        (dict(EDIT, pool="", dns="dns.example"), "is not an address"),
        (dict(EDIT, pool="10.10.10.100 - 10.10.10.200"), "nothing would change"),
        (dict(EDIT, pool="", valid="soon"), "is not a time"),
    ], ids=["outside", "backwards", "ztp", "gateway-outside", "dns-name", "no-change", "time"])
    def test_what_it_cannot_do_is_refused_by_name(self, moved, values, words):
        p = S.plan("Lab", values, kea=moved["kea"])
        assert not p["ok"] and words in p["refused"], p["refused"]

    def test_before_the_move_it_is_refused_naming_the_step(self, moved):
        os.remove(moved["files"]["dhcp4"])
        p = S.plan("Lab", EDIT, kea=moved["kea"])
        assert not p["ok"] and "c529-step5-subnet-files.sh" in p["refused"]


class TestAPoolSaysWhatItIsFor:
    """C709 (the operator, 2026-10-12: "DHCP pools should have a name or description field of
    some kind to identify what that pool is for"). Board C revised: a description per pool,
    kept with it in Kea's `user-context`, set on Add and Edit."""

    def test_a_new_range_carries_its_description(self, moved):
        p = S.plan("Lab", dict(EDIT, pool_note="lab hosts, VLAN 10"), kea=moved["kea"])
        assert p["ok"], p["refused"]
        assert ("+", 'pools: [{"pool": "10.10.10.101 - 10.10.10.149", "user-context": '
                     '{"description": "lab hosts, VLAN 10"}}]') in p["change"], p["change"]

    def test_the_description_alone_is_a_change(self, moved):
        p = S.plan("Lab", dict(EDIT, pool="", pool_note="lab hosts, VLAN 10"), kea=moved["kea"])
        assert p["ok"], p["refused"]
        assert any(sign == "+" and '"description": "lab hosts, VLAN 10"' in text
                   for sign, text in p["change"]), p["change"]

    def test_a_request_without_the_field_keeps_the_description_an_empty_one_removes_it(
            self, moved):
        got = S.apply_edit("Lab", dict(EDIT, pool_note="lab hosts, VLAN 10"),
                           S.plan("Lab", dict(EDIT, pool_note="lab hosts, VLAN 10"),
                                  kea=moved["kea"])["hash"],
                           actor="p@example.invalid", reason="describe the pool",
                           kea=moved["kea"], run_test=_ok_test,
                           record=lambda l, plan, **k: {"ok": True, "commit": "abc1234"})
        assert got["ok"], got["error"]
        kept = S.plan("Lab", dict(EDIT, pool="10.10.10.110 - 10.10.10.149"), kea=moved["kea"])
        assert any('"description": "lab hosts, VLAN 10"' in t for s_, t in kept["change"]
                   if s_ == "+"), kept["change"]
        cleared = S.plan("Lab", dict(EDIT, pool="", pool_note=""), kea=moved["kea"])
        assert cleared["ok"] and any(s_ == "-" and "description" in t
                                     for s_, t in cleared["change"]), cleared["change"]
        assert not any(s_ == "+" and "description" in t for s_, t in cleared["change"])

    @pytest.mark.parametrize("note, words", [
        ("x" * 81, "at most 80"),
        ("lab\x07hosts", "does not print"),
    ], ids=["long", "control"])
    def test_a_description_it_cannot_keep_is_refused_by_name(self, moved, note, words):
        p = S.plan("Lab", dict(EDIT, pool_note=note), kea=moved["kea"])
        assert not p["ok"] and words in p["refused"], p["refused"]


def _ok_test(path):
    return True, "ok"


class TestTheConfirmCarriesWhatThePreviewHashed:
    """C1121 (found 2026-10-17 writing W4): board C's confirm form carried `op`, `family`,
    `id`, `prefix`, `pool`, the options and the lease times, and never `pool_note`, so a
    description typed on Add or Edit was in the preview's hash and not in the confirm's, and
    every such confirm was refused ("what the preview showed has changed"). The confirm is
    rendered from the real template, its hidden fields posted back as the browser posts them."""

    def _confirm(self, moved, values):
        import html

        import flask

        import app as A
        p = S.plan("Lab", values, kea=moved["kea"])
        assert p["ok"], p["refused"]
        sop = {"state": "preview", "ask": S.ask(values), "plan": p, "run": None, "said": ""}

        class G(dict):
            list = "Lab"

            @staticmethod
            def qs(extra):
                return "?tab=sub"
        with A.app.test_request_context("/v2/dhcp?list=Lab"):
            page = flask.render_template("v2/_dhcp_subnet.html", sop=sop, g=G(),
                                         may={"may": True}, gate=lambda _k: "")
        form = re.search(r'<form class="op-ft".*?</form>', page, re.S).group(0)
        posted = {k: html.unescape(v) for k, v in
                  re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', form)}
        return S.apply_edit("Lab", dict(posted, reason="describe the pool"), posted["hash"],
                            actor="p@example.invalid", reason="describe the pool",
                            kea=moved["kea"], run_test=_ok_test,
                            record=lambda l, plan, **k: {"ok": True, "commit": "abc1234"}), posted

    def test_a_description_typed_on_edit_is_confirmed(self, moved):
        got, posted = self._confirm(moved, dict(EDIT, pool_note="lab hosts, VLAN 10"))
        assert posted.get("pool_note") == "lab hosts, VLAN 10", posted
        assert got["ok"], got["error"]

    def test_a_description_cleared_is_confirmed(self, moved):
        got, posted = self._confirm(moved, dict(EDIT, pool_note=""))
        assert posted.get("pool_note") == "", posted
        assert got["ok"], got["error"]

    def test_the_control_a_request_without_the_field_carries_none(self, moved):
        got, posted = self._confirm(moved, dict(EDIT))
        assert "pool_note" not in posted, "an untouched description is kept, never cleared"
        assert got["ok"], got["error"]


class TestTheSubnetApply:
    def _apply(self, moved, h=None, **kw):
        p = S.plan("Lab", EDIT, kea=moved["kea"])
        recorded = []
        got = S.apply_edit("Lab", EDIT, h or p["hash"], actor="p@example.invalid",
                           reason="narrow the pool", kea=moved["kea"], run_test=_ok_test,
                           record=lambda l, plan, **k: recorded.append(plan) or
                           {"ok": True, "commit": "abc1234"}, **kw)
        return got, recorded

    def test_it_writes_reloads_reads_back_and_records(self, moved):
        got, recorded = self._apply(moved)
        assert got["ok"], got["error"]
        assert "holds subnet 10 as written" in got["read_back"] and recorded
        assert got["at"] == "record", "the step reached, for the one stepper"
        text = open(moved["files"]["dhcp4"], encoding="utf-8").read()
        assert "10.10.10.101 - 10.10.10.149" in text
        assert text.count("<?include") == 3, "every subnet's reservation file still included"
        assert ("config-reload", "dhcp4") in moved["kea"].sent

    def test_a_moved_preview_writes_nothing(self, moved):
        before = open(moved["files"]["dhcp4"], encoding="utf-8").read()
        got, recorded = self._apply(moved, h="0" * 64)
        assert not got["ok"] and "Preview again" in got["error"] and not recorded
        assert open(moved["files"]["dhcp4"], encoding="utf-8").read() == before

    def test_a_read_back_that_disagrees_puts_the_file_back(self, moved):
        before = open(moved["files"]["dhcp4"], encoding="utf-8").read()
        moved["kea"].reloads = False
        got, recorded = self._apply(moved)
        assert not got["ok"] and "subnet 10 did not change" in got["error"]
        assert "previous subnet file restored" in got["rolled_back"] and not recorded
        assert got["at"] == "read_back", "the step it stopped at, for the one stepper"
        assert open(moved["files"]["dhcp4"], encoding="utf-8").read() == before

    def test_a_change_needs_a_reason(self, moved):
        got = S.apply_edit("Lab", EDIT, "x", actor="p", reason=" ", kea=moved["kea"])
        assert not got["ok"] and "a reason is recorded" in got["error"]


def _vlan30():
    """s1's intent with VLAN 30 given an IPv4 SVI and VRRP group, as a new VLAN would be."""
    import yaml
    from modules.readers.dhcp import facts_from
    with open(os.path.join(os.path.dirname(KEA), "committed", "s1.yml"), encoding="utf-8") as fh:
        hv = yaml.safe_load(fh)
    for i in hv["interfaces"]:
        if i.get("name") == "Vlan30":
            i["ipv4"] = "10.10.30.2 255.255.255.0"
            i["helper_addresses"] = ["10.255.0.10"]
            i["vrrp_groups"].append({"family": "ipv4", "group": "30",
                                     "settings": ["address 10.10.30.1 primary"]})
    return facts_from({"s1": hv})


ADD = {"op": "add", "family": "IPv4", "prefix": "10.10.30.0/24",
       "pool": "10.10.30.100 - 10.10.30.199"}


class TestAddAndRemove:
    def test_an_add_takes_its_id_relay_and_gateway_from_intent(self, moved):
        p = S.plan("Lab", ADD, kea=moved["kea"], intent=_vlan30())
        assert p["ok"], p["refused"]
        assert p["id"] == 30 and p["after"]["relay"] == {"ip-addresses": ["10.10.30.2"]}
        assert {"name": "routers", "data": "10.10.30.1", "space": "dhcp4"} in \
            p["after"]["option-data"]
        assert ("pass", "relayed to 10.255.0.10 by s1 Vlan30 (intent)") in p["checks"]
        assert ("pass", "the gateway equals intent's VRRP address (10.10.30.1)") in p["checks"]

    def test_an_add_writes_a_fresh_reservations_file_and_kea_holds_the_new_subnet(self, moved):
        p = S.plan("Lab", ADD, kea=moved["kea"], intent=_vlan30())
        got = S.apply_edit("Lab", ADD, p["hash"], actor="p", reason="VLAN 30 servers",
                           kea=moved["kea"], run_test=_ok_test, intent=_vlan30(),
                           record=lambda l, plan, **k: {"ok": True, "commit": "abc"})
        assert got["ok"], got["error"]
        assert "holds the new subnet 30" in got["read_back"] and got["outcome"] == "added"
        fresh = os.path.join(os.path.dirname(moved["files"]["dhcp4"]), "reservations-30.json")
        assert open(fresh, encoding="utf-8").read() == "[]\n"
        assert [s["id"] for s in moved["kea"].loaded["dhcp4"]] == [10, 20, 255, 30]

    def test_an_add_whose_record_raises_or_whose_undo_fails_says_what_kea_may_hold(self, moved):
        """Never an answer lost to a full disk, nor "not added" while Kea may run it (C4581)."""
        from modules import dhcp_reservations as D

        def full(*a, **k):
            raise OSError("planted: no space left")
        p = S.plan("Lab", ADD, kea=moved["kea"], intent=_vlan30())
        kwargs = dict(actor="p", reason="r", run_test=_ok_test, intent=_vlan30())
        moved["kea"].reloads, real, seen = False, moved["kea"].command, []

        def command(cmd, service=None):
            seen.append(cmd)
            if cmd == "config-reload" and seen.count(cmd) == 2:
                return {"ok": False, "error": "planted"}
            return real(cmd, service)
        moved["kea"].command = command
        got = S.apply_edit("Lab", ADD, p["hash"], kea=moved["kea"], record=full, **kwargs)
        assert got["unrestored"] is True and D.kea_unsure(got), got
        moved["kea"].command, moved["kea"].reloads = real, True
        got = S.apply_edit("Lab", ADD, p["hash"], kea=moved["kea"], record=full, **kwargs)
        assert not got["ok"] and got["outcome"] == "added", got
        assert "no space left" in got["error"] and not D.kea_unsure(got)

    @pytest.mark.parametrize("values, words", [
        (dict(ADD, prefix="10.10.10.0/25"), "overlaps Kea's subnet 10"),
        (dict(ADD, prefix="10.10.30.5/24"), "has host bits set"),
        (dict(ADD, family="IPv6"), "is not an IPv6 prefix"),
        (dict(ADD, pool=""), "needs its pool"),
    ], ids=["overlap", "host-bits", "family", "no-pool"])
    def test_an_add_it_cannot_make_is_refused_by_name(self, moved, values, words):
        p = S.plan("Lab", values, kea=moved["kea"], intent=_vlan30())
        assert not p["ok"] and words in p["refused"], p["refused"]

    def test_an_add_no_interface_reaches_is_said(self, moved):
        p = S.plan("Lab", ADD, kea=moved["kea"], intent={})
        assert any(state == "warn" and "no interface in intent is on this prefix" in text
                   for state, text in p["checks"])

    def test_a_removal_with_leases_needs_their_acknowledgement(self, moved, monkeypatch):
        monkeypatch.setattr("modules.dhcp_leases.record",
                            lambda *a, **k: {"ok": True, "commit": "def"})
        rm = {"op": "remove", "family": "IPv4", "id": "10"}
        p = S.plan("Lab", rm, kea=moved["kea"])
        assert p["ok"] and p["ack"] is True
        assert p["leases"][0].startswith("2 leases released from Kea: 10.10.10.100 (IPv4, MAC ")
        assert "Each client goes on using its address until its own lease timer ends" in \
            p["leases"][1]
        assert "stay in the repository's history" in p["survives"][0]
        kwargs = dict(actor="p", reason="VLAN 10 retired", kea=moved["kea"], run_test=_ok_test,
                      record=lambda l, plan, **k: {"ok": True, "commit": "abc"})
        refused = S.apply_edit("Lab", rm, p["hash"], **kwargs)
        assert not refused["ok"] and "was not acknowledged" in refused["error"]
        got = S.apply_edit("Lab", dict(rm, ack="1"), p["hash"], **kwargs)
        assert got["ok"], got["error"]
        assert [s["id"] for s in moved["kea"].loaded["dhcp4"]] == [20, 255]
        assert len(got["released"]) == 2

    @pytest.mark.parametrize("held", [0, 1], ids=["empty", "holding-one"])
    def test_c1405_a_removed_subnet_s_own_empty_reservations_file_goes_with_it(
            self, moved, held):
        """C1405: a removed subnet's own reservations file stayed on disk, included by nothing,
        for the next subnet given its id to find. Empty, it is deleted with the subnet, the
        preview saying so; holding a reservation, it stays, said with its count."""
        kwargs = dict(actor="p", reason="VLAN 30 servers", kea=moved["kea"], run_test=_ok_test,
                      record=lambda l, plan, **k: {"ok": True, "commit": "abc"})
        p = S.plan("Lab", ADD, kea=moved["kea"], intent=_vlan30())
        assert S.apply_edit("Lab", ADD, p["hash"], intent=_vlan30(), **kwargs)["ok"]
        own = os.path.join(os.path.dirname(moved["files"]["dhcp4"]), "reservations-30.json")
        if held:
            with open(own, "w", encoding="utf-8") as fh:
                fh.write('[{"hw-address": "02:00:00:00:00:30", "ip-address": "10.10.30.50"}]\n')
        rm = {"op": "remove", "family": "IPv4", "id": "30", "ack": "1"}
        p = S.plan("Lab", rm, kea=moved["kea"])
        assert p["ok"], p["refused"]
        said = (f"Mercury's reservations file for it ({own}) holds no reservation and is "
                "deleted with it." if not held else
                f"Mercury's reservations file for it ({own}) stays on disk with its 1 "
                "reservation(s), included by nothing.")
        assert said in p["survives"][0], p["survives"]
        got = S.apply_edit("Lab", rm, p["hash"], **kwargs)
        assert got["ok"], got["error"]
        assert [s["id"] for s in moved["kea"].loaded["dhcp4"]] == [10, 20, 255]
        assert os.path.exists(own) is bool(held)
        assert got.get("fragment_removed", "") == ("" if held else own)

    def _remove(self, moved, monkeypatch, family="IPv4", record_ok=True):
        """Subnet 10 (or IPv6's 30) removed, its leases' record kept here."""
        from modules import dhcp_leases as L

        kept = []
        monkeypatch.setattr(L, "record", lambda name, outcomes, **kw: kept.append(
            ([o["lease"]["address"] for o in outcomes if o["outcome"] == "released"], kw))
            or {"ok": True, "commit": "def"})
        rm = {"op": "remove", "family": family, "id": "10" if family == "IPv4" else "30",
              "ack": "1"}
        p = S.plan("Lab", rm, kea=moved["kea"])
        got = S.apply_edit("Lab", rm, p["hash"], actor="p", reason="retired", kea=moved["kea"],
                           run_test=_ok_test, record=lambda l, plan, **k: {
                               "ok": record_ok, "commit": "abc", "error": "planted"})
        return p, got, kept

    @pytest.mark.parametrize("family", ["IPv4", "IPv6"])
    def test_a_removal_releases_every_lease_it_named_and_no_other(
            self, moved, monkeypatch, family):
        """C1600: a removed subnet's leases stayed in Kea, a host on its address. Each is gone
        after the subnet is, read back and recorded; every other subnet's stays."""
        kea, svc = moved["kea"], "dhcp4" if family == "IPv4" else "dhcp6"
        sid = 10 if family == "IPv4" else 30
        before = [dict(x) for x in kea.leases[svc][0]["arguments"]["leases"]]
        p, got, kept = self._remove(moved, monkeypatch, family)
        assert got["ok"], got["error"]
        left = kea.leases[svc][0]["arguments"]["leases"]
        gone = [x["ip-address"] for x in before if x["subnet-id"] == sid]
        assert gone and left == [x for x in before if x["subnet-id"] != sid]
        (addresses, how), = kept
        assert sorted(addresses) == sorted(gone) == sorted(h["address"] for h in p["held"])
        assert (how["actor"], how["reason"], how["source"]) == ("p", "retired",
                                                                "DHCP › Subnets")
        order = [c for c, _s in kea.sent]
        assert order.index("config-reload") < min(
            i for i, c in enumerate(order) if c.endswith("-del")), "a lease before its subnet"

    def test_a_lease_kea_keeps_is_said_and_the_subnet_stays_removed(self, moved, monkeypatch):
        from modules import dhcp_page
        moved["kea"].deletes = False
        _p, got, _kept = self._remove(moved, monkeypatch)
        assert not got["ok"] and (got["at"], got["outcome"], got["commit"]) == (
            "leases", "removed", "abc")
        assert "its leases were not all released" in got["error"]
        assert "Kea still holds the lease" in got["error"]
        assert [s["id"] for s in moved["kea"].loaded["dhcp4"]] == [20, 255]
        assert dhcp_page.write_said(got).startswith("The subnet is removed and recorded")
        (card,) = dhcp_page.write_run(got, dhcp_page.REMOVAL_STEPS)["rows"]
        assert [s["state"] for s in card["steps"]] == ["done"] * 5 + ["failed"]

    def test_a_record_that_fails_leaves_no_lease_behind(self, moved, monkeypatch):
        _p, got, kept = self._remove(moved, monkeypatch, record_ok=False)
        assert not got["ok"] and got["at"] == "record" and "planted" in got["error"]
        assert "its leases were released" in got["error"] and len(kept[0][0]) == 2

    def test_a_client_that_joined_since_the_preview_is_not_released_unseen(self, moved):
        rm = {"op": "remove", "family": "IPv4", "id": "10", "ack": "1"}
        p = S.plan("Lab", rm, kea=moved["kea"])
        held = moved["kea"].leases["dhcp4"][0]["arguments"]["leases"]
        held.append(dict(held[0], **{"ip-address": "10.10.10.150", "subnet-id": 10,
                                     "hw-address": "02:00:00:00:00:07"}))
        got = S.apply_edit("Lab", rm, p["hash"], actor="p", reason="r", kea=moved["kea"],
                           run_test=_ok_test)
        assert "what the preview showed has changed" in got["error"]
        assert [s["id"] for s in moved["kea"].loaded["dhcp4"]] == [10, 20, 255]
        held[-1:] = [dict(held[0], cltt=held[0]["cltt"] + 60)]          # a renewal moves nothing
        held.pop(0)
        assert S.plan("Lab", rm, kea=moved["kea"])["hash"] == p["hash"]

    def test_a_large_subnet_names_twenty_and_counts_the_rest(self, moved):
        held = moved["kea"].leases["dhcp4"][0]["arguments"]["leases"]
        held += [dict(held[0], **{"ip-address": f"10.10.10.{n}", "subnet-id": 10})
                 for n in range(150, 200)]
        p = S.plan("Lab", {"op": "remove", "family": "IPv4", "id": "10"}, kea=moved["kea"])
        assert len(p["held"]) == 52 and p["leases"][0].endswith("; and 32 more")
        assert p["leases"][0].count("(IPv4, MAC ") == 20

    def test_zt_p_s_subnet_is_never_removed_here(self, moved):
        p = S.plan("Lab", {"op": "remove", "family": "IPv4", "id": "255"}, kea=moved["kea"])
        assert not p["ok"] and "ZTP's: onboarding's, never removed here" in p["refused"]

    def test_the_read_back_expects_what_the_operation_does(self):
        before = {"subnet4": [{"id": 10}, {"id": 20}]}
        assert S._moved(before, {"subnet4": [{"id": 10}, {"id": 20}, {"id": 30}]}, "IPv4", 30,
                        "add") == []
        assert S._moved(before, {"subnet4": [{"id": 20}]}, "IPv4", 10, "remove") == []
        assert S._moved(before, before, "IPv4", 10, "remove") == \
            ["the subnets are [10, 20] after; expected [20]"]

    def test_an_ipv6_lease_s_empty_hostname_is_no_name(self, moved):
        """Kea stores an absent IPv6 FQDN as "." (every IPv6 lease in the lab's capture): the
        removal names the client by its MAC or DUID, never "."."""
        p = S.plan("Lab", {"op": "remove", "family": "IPv6", "id": "30"}, kea=moved["kea"])
        assert p["ok"], p["refused"]
        assert "(.)" not in p["leases"][0]
        assert p["leases"][0] == ("1 lease released from Kea: 2001:db8:30::103 (IPv6, DUID "
                                  "00:03:00:01:aa:c1:ab:12:c6:03)")


ADD6 = {"op": "add", "family": "IPv6", "prefix": "2001:db8:40::/64",
        "pool": "2001:db8:40::100 - 2001:db8:40::1ff"}
SVC = {"IPv4": "dhcp4", "IPv6": "dhcp6"}


def _captured_subnets(family):
    """Kea's subnets for *family* read straight from the capture, not through the module."""
    with open(os.path.join(KEA, f"{SVC[family]}-config-get.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    root = doc[0]["arguments"]["Dhcp4" if family == "IPv4" else "Dhcp6"]
    return [(s["id"], s["subnet"]) for s in root["subnet4" if family == "IPv4" else "subnet6"]]


class TestTheOverlapScanChecksEverySubnet:
    """C2551 step 3b (mutation-nightly #68, `_plan_add`'s overlap scan, D1 and D2): an add is
    refused when its prefix overlaps ANY of Kea's subnets in the family, each named with its
    id and prefix; a Kea entry the scan cannot read is passed over, never the end of the scan;
    a Kea subnet written with host bits still counts. IPv4 and IPv6 alike."""

    @staticmethod
    def _inside(subnet):
        return str(next(ipaddress.ip_network(subnet).subnets(prefixlen_diff=1)))

    @pytest.mark.parametrize("family", ["IPv4", "IPv6"])
    def test_kills_dhcp_subnets__plan_add_mutmut_61_to_64_every_subnet_is_checked_and_named(
            self, moved, family):
        """Every captured subnet is still found overlapping after an entry with no subnet and
        one with words for a subnet are put first: `continue` passes them over, where `break`
        would end the scan before any real subnet (mutant 64); each refusal names the subnet
        it overlaps (mutants 61 to 63)."""
        moved["kea"].loaded[SVC[family]][:0] = [{"id": 7, "subnet": "not-a-prefix"}, {"id": 8}]
        captured = _captured_subnets(family)
        assert len(captured) >= 3
        for sid, subnet in captured:
            p = S.plan("Lab", {"op": "add", "family": family, "prefix": self._inside(subnet),
                               "pool": ""}, kea=moved["kea"], intent={})
            assert not p["ok"], subnet
            assert f"overlaps Kea's subnet {sid} ({subnet})" in p["refused"], p["refused"]

    @pytest.mark.parametrize("family, subnet, add", [
        ("IPv4", "10.10.40.1/24", "10.10.40.0/25"),
        ("IPv6", "2001:db8:40::1/64", "2001:db8:40::/80"),
    ], ids=["IPv4", "IPv6"])
    def test_kills_dhcp_subnets__plan_add_mutmut_48_and_56_a_kea_subnet_with_host_bits_counts(
            self, moved, family, subnet, add):
        """A Kea subnet written with host bits set is read loosely (`strict=False`) and still
        refuses an add inside it; read strictly it would raise and be passed over (mutants 48
        and 56)."""
        moved["kea"].loaded[SVC[family]].append({"id": 9, "subnet": subnet})
        p = S.plan("Lab", {"op": "add", "family": family, "prefix": add, "pool": ""},
                   kea=moved["kea"], intent={})
        assert not p["ok"] and f"overlaps Kea's subnet 9 ({subnet})" in p["refused"], \
            p["refused"]

    @pytest.mark.parametrize("values, prefix", [
        (ADD, "10.10.30.0/24"),
        (dict(ADD6, prefix=" 2001:DB8:40:0::/64 "), "2001:db8:40::/64"),
    ], ids=["IPv4", "IPv6"])
    def test_kills_dhcp_subnets__plan_add_mutmut_38_to_40_the_plan_names_its_prefix(
            self, moved, values, prefix):
        """The plan carries the prefix as parsed (stripped, IPv6 compressed and lower case),
        the words the confirm button and the result heading draw (mutants 38, 39 and 40)."""
        p = S.plan("Lab", values, kea=moved["kea"], intent=_vlan30())
        assert p["ok"], p["refused"]
        assert p["prefix"] == prefix and p["title"] == f"Add {prefix}"

    def test_kills_dhcp_subnets__plan_add_mutmut_2_the_plan_reads_the_named_list(
            self, moved, monkeypatch):
        """The add reads the Kea folder of the list it was asked about, at every read (mutant
        2 passed no list to the first)."""
        from modules import dhcp_reservations as D
        mains, seen = moved["mains"], []
        monkeypatch.setattr(D, "main_config",
                            lambda list_name, family: seen.append(list_name) or mains[family])
        p = S.plan("Lab", ADD, kea=moved["kea"], intent=_vlan30())
        assert p["ok"], p["refused"]
        assert seen and set(seen) == {"Lab"}, seen

    def test_an_ipv6_add_takes_the_next_id_and_says_no_relay_reaches_it(self, moved):
        """An IPv6 add beside the captured subnets: no overlap, the id one more than the
        highest in use, no relay in intent said, and no IPv4 gateway compared."""
        p = S.plan("Lab", ADD6, kea=moved["kea"], intent={})
        assert p["ok"], p["refused"]
        top = max(sid for sid, _ in _captured_subnets("IPv6"))
        assert p["id"] == top + 1 and p["after"]["subnet"] == "2001:db8:40::/64"
        assert (f"no Kea subnet overlaps 2001:db8:40::/64; Kea id {top + 1} (one more than "
                "the highest in use)") in [t for _, t in p["checks"]]
        assert not any("gateway" in t for _, t in p["checks"])
        assert any(st == "warn" and "no interface in intent is on this prefix" in t
                   for st, t in p["checks"])


EDIT6 = {"op": "edit", "family": "IPv6", "id": "10",
         "pool": "2001:db8:10::101 - 2001:db8:10::149"}


class TestEveryPathServesIPv6:
    """IPv6 parity for board C (CLAUDE.md, the IPv6 rule; C2551's order, the operator,
    2026-11-05: "IPv6 cases for every dhcp_subnets path"): the edit's pool, lifetimes, DNS
    option and refusals, the apply, an add applied, and ZTP's IPv4-only refusal, each on the
    captured IPv6 subnets beside the IPv4 tests above."""

    def test_a_pool_change_plans_on_an_ipv6_subnet(self, moved):
        p = S.plan("Lab", EDIT6, kea=moved["kea"])
        assert p["ok"], p["refused"]
        assert any(sign == "+" and "2001:db8:10::101" in text and "2001:db8:10::149" in text
                   for sign, text in p["change"]), p["change"]

    def test_an_ipv6_subnet_takes_a_valid_and_a_preferred_lifetime(self, moved):
        p = S.plan("Lab", dict(EDIT6, pool="", valid="4 h", preferred="2 h"), kea=moved["kea"])
        assert p["ok"], p["refused"]
        assert ("+", "valid-lifetime: 14400") in p["change"], p["change"]
        assert ("+", "preferred-lifetime: 7200") in p["change"], p["change"]

    def test_an_ipv6_dns_server_is_its_own_option(self, moved):
        """The form's DNS field becomes DHCPv6's `dns-servers` option in the dhcp6 space, its
        value exactly the address typed (the captured subnet already carries one, so the
        option is read from the plan's result, never found in the change's words)."""
        p = S.plan("Lab", dict(EDIT6, pool="", dns="2001:db8::53"), kea=moved["kea"])
        assert p["ok"], p["refused"]
        assert {"name": "dns-servers", "data": "2001:db8::53", "space": "dhcp6"} in \
            p["after"]["option-data"], p["after"].get("option-data")

    @pytest.mark.parametrize("values, words", [
        (dict(EDIT6, pool="2001:db8:20::1 - 2001:db8:20::9"),
         "does not lie inside 2001:db8:10::/64"),
        (dict(EDIT6, pool="10.10.10.1 - 10.10.10.9"), "does not lie inside 2001:db8:10::/64"),
        (dict(EDIT6, pool="2001:db8:10::9 - 2001:db8:10::1"), "ends before it starts"),
        (dict(EDIT6, pool="", dns="dns.example"), "is not an address"),
        (dict(EDIT6, pool="", valid="1 h", preferred="2 h"),
         "the preferred lifetime is longer than the valid one"),
        (dict(ADD6, ztp="1", pool=""), "ZTP reserves and serves IPv4 (DHCPv4) addresses only"),
    ], ids=["outside", "ipv4-pool", "backwards", "dns-name", "preferred-longer", "ztp"])
    def test_what_it_cannot_do_on_ipv6_is_refused_by_name(self, moved, values, words):
        p = S.plan("Lab", values, kea=moved["kea"])
        assert not p["ok"] and words in p["refused"], p["refused"]

    def test_an_ipv6_edit_writes_reloads_dhcp6_and_reads_back(self, moved):
        p = S.plan("Lab", EDIT6, kea=moved["kea"])
        got = S.apply_edit("Lab", EDIT6, p["hash"], actor="p@example.invalid",
                           reason="narrow the pool", kea=moved["kea"], run_test=_ok_test,
                           record=lambda l, plan, **k: {"ok": True, "commit": "abc1234"})
        assert got["ok"], got["error"]
        assert "holds subnet 10 as written" in got["read_back"]
        assert ("config-reload", "dhcp6") in moved["kea"].sent
        assert ("config-reload", "dhcp4") not in moved["kea"].sent
        assert "2001:db8:10::149" in open(moved["files"]["dhcp6"], encoding="utf-8").read()

    def test_an_ipv6_add_applied_is_held_by_kea(self, moved):
        p = S.plan("Lab", ADD6, kea=moved["kea"], intent={})
        assert p["ok"], p["refused"]
        got = S.apply_edit("Lab", ADD6, p["hash"], actor="p", reason="a new IPv6 segment",
                           kea=moved["kea"], run_test=_ok_test, intent={},
                           record=lambda l, plan, **k: {"ok": True, "commit": "abc"})
        assert got["ok"], got["error"]
        assert got["outcome"] == "added"
        held = [s for s in moved["kea"].loaded["dhcp6"] if s["id"] == p["id"]]
        assert held and held[0]["subnet"] == "2001:db8:40::/64"


class TestPoolSpanReadsWhatKeaWrites:
    """IP validation where Mercury's IPAM really meets it (Lab 7's "IP validation"): a Kea pool,
    as `config-get` and the conf files write one, read into its first and last address. The
    forms are Kea's (the capture's `a-b`; `a - b`; the prefix form config-get reports for an
    aligned range, measured 2026-10-11), IPv4 and IPv6; anything else is refused, never guessed."""

    def _captured_pools(self, family):
        name = "dhcp4-config-get.json" if family == 4 else "dhcp6-config-get.json"
        with open(os.path.join(KEA, name), encoding="utf-8") as fh:
            doc = json.load(fh)
        args = (doc[0] if isinstance(doc, list) else doc)["arguments"]
        key = ("Dhcp4", "subnet4") if family == 4 else ("Dhcp6", "subnet6")
        return [p["pool"] for s in args[key[0]][key[1]] for p in s.get("pools") or []]

    def test_every_captured_pool_reads_as_its_first_and_last(self):
        import ipaddress
        pools = self._captured_pools(4) + self._captured_pools(6)
        assert len(pools) >= 5, "the population: the lab's v4 and v6 pools"
        for text in pools:
            first, last = S.pool_span(text)
            assert (str(first), str(last)) == tuple(x.strip() for x in text.split("-"))
            assert first.version == last.version and first <= last

    @pytest.mark.parametrize("text, first, last", [
        ("192.0.2.100 - 192.0.2.200", "192.0.2.100", "192.0.2.200"),
        ("192.0.2.192/28", "192.0.2.192", "192.0.2.207"),
        ("2001:db8:20::100-2001:db8:20::200", "2001:db8:20::100", "2001:db8:20::200"),
        ("2001:db8:30::/120", "2001:db8:30::", "2001:db8:30::ff"),
    ])
    def test_each_form_kea_writes(self, text, first, last):
        assert tuple(map(str, S.pool_span(text))) == (first, last)

    def test_a_prefix_written_with_host_bits_reads_as_its_network(self):
        """A hand-typed prefix need not be aligned: 192.0.2.193/28 is the pool .192 to .207, as
        Kea's own aligned form is, never a refusal (the serial mutation pass, 2026-10-14:
        reading prefixes strictly survived)."""
        assert tuple(map(str, S.pool_span("192.0.2.193/28"))) == ("192.0.2.192", "192.0.2.207")

    def test_a_subnets_bad_pool_is_skipped_and_the_rest_still_read(self):
        """One pool that does not read (or has no `pool` at all) costs only itself: the pools
        after it are still read (the serial mutation pass, 2026-10-14: `break` for `continue`
        survived)."""
        subnet = {"pools": [{"pool": "not a pool"}, {"option-data": []},
                            {"pool": "192.0.2.100 - 192.0.2.200"}]}
        assert [tuple(map(str, s)) for s in S._pools_of(subnet)] == [
            ("192.0.2.100", "192.0.2.200")]

    @pytest.mark.parametrize("text", ["", "192.0.2.300-192.0.2.301", "192.0.2.1",
                                      "not a pool", "192.0.2.1-192.0.2.2-192.0.2.3",
                                      "2001:db8::zz-2001:db8::ff"])
    def test_anything_else_is_refused_by_name(self, text):
        with pytest.raises(ValueError):
            S.pool_span(text)


# --- an add's plan in full (mutation-nightly #121's `_plan_add` survivors, C4353) ------------

def _vlan40(helpers=("10.255.0.10",), helpers6=("2001:DB8:255::10",), second=False):
    """s1's committed intent with a new VLAN 40: its Vlan30 interface copied as Vlan40, given
    an IPv4 SVI with its VRRP address, an IPv6 address, and their relay targets (*second*: a
    second switch with the same SVI, one address up)."""
    import copy

    import yaml
    from modules.readers.dhcp import facts_from
    with open(os.path.join(os.path.dirname(KEA), "committed", "s1.yml"), encoding="utf-8") as fh:
        hv = yaml.safe_load(fh)
    v30 = next(i for i in hv["interfaces"] if i.get("name") == "Vlan30")

    def svi(n):
        i = copy.deepcopy(v30)
        i.update(name="Vlan40", ipv4=f"10.10.40.{n} 255.255.255.0",
                 helper_addresses=list(helpers), ipv6=[f"2001:DB8:40::{n}/64"],
                 dhcpv6_relay=list(helpers6),
                 vrrp_groups=[{"family": "ipv4", "group": "40",
                               "settings": ["address 10.10.40.1 primary"]}])
        return i
    hosts = {"s1": dict(hv, interfaces=hv["interfaces"] + [svi(2)])}
    if second:
        hosts["s2"] = dict(hv, interfaces=hv["interfaces"] + [svi(3)])
    return facts_from(hosts)


ADD40 = {"IPv4": {"op": "add", "family": "IPv4", "prefix": "10.10.40.0/24",
                  "pool": "10.10.40.100 - 10.10.40.199"},
         "IPv6": {"op": "add", "family": "IPv6", "prefix": "2001:db8:40::/64",
                  "pool": "2001:db8:40::100 - 2001:db8:40::1ff"}}
FAMILIES = pytest.mark.parametrize("family", ["IPv4", "IPv6"])


class TestAnAddsPlanInFull:
    """What an add's plan says, IPv4 and IPv6 alike: the interfaces intent has on the prefix
    (read under the key intent writes, an IPv6 prefix in lower case), the next id past every
    id Kea or Mercury's file holds, the gateway the person gave, the subject and change the
    confirm shows, and every check and lease line in the words the page draws
    (mutation-nightly #121's `_plan_add` survivors, C4353)."""

    def _plan(self, moved, family, intent=None, **over):
        return S.plan("Lab", dict(ADD40[family], **over), kea=moved["kea"],
                      intent=_vlan40() if intent is None else intent)

    @FAMILIES
    def test_the_interfaces_intent_has_on_the_prefix_give_its_id_and_relay(self, moved,
                                                                            family):
        """Mutant 87: an IPv6 prefix looked up upper-cased finds none of intent's
        interfaces."""
        p = self._plan(moved, family)
        assert p["ok"], p["refused"]
        assert p["id"] == 40
        assert p["after"]["relay"] == {"ip-addresses": [
            "10.10.40.2" if family == "IPv4" else "2001:db8:40::2"]}

    @pytest.mark.parametrize("family, kept, top", [
        ("IPv4", "kea", 300), ("IPv6", "kea", 300), ("IPv4", "file", 255), ("IPv6", "file", 30),
    ], ids=["IPv4-kea-only", "IPv6-kea-only", "IPv4-file-only", "IPv6-file-only"])
    def test_the_next_id_is_past_every_id_either_kea_or_mercurys_file_holds(
            self, moved, family, kept, top):
        """Mutants 93 to 102: an id Kea runs that Mercury's file lacks, and one Mercury's file
        holds that Kea has not loaded, are each in use."""
        loaded = moved["kea"].loaded[SVC[family]]
        if kept == "kea":
            loaded.append({"id": 300, "subnet": "192.0.2.0/24" if family == "IPv4"
                           else "2001:db8:ff::/64"})
        else:
            loaded[:] = [x for x in loaded if x["id"] != top]
        p = self._plan(moved, family, intent={})
        assert p["ok"], p["refused"]
        assert p["id"] == top + 1

    @FAMILIES
    def test_the_first_subnet_of_a_family_is_id_one(self, moved, family):
        """Mutant 133: with no subnet anywhere, the new one is subnet 1."""
        with open(moved["files"][SVC[family]], "w", encoding="utf-8") as fh:
            fh.write("[]\n")
        moved["kea"].loaded[SVC[family]] = []
        p = self._plan(moved, family, intent={})
        assert p["ok"], p["refused"]
        assert p["id"] == 1

    @FAMILIES
    def test_a_gateway_the_person_gave_is_kept(self, moved, family):
        """Mutant 182: intent's first-hop address fills the gateway only when none was given,
        and only for IPv4 (DHCPv6 has no gateway option)."""
        over = {"gateway": "10.10.40.254"} if family == "IPv4" else {}
        p = self._plan(moved, family, **over)
        assert p["ok"], p["refused"]
        routers = [o["data"] for o in p["after"].get("option-data") or []
                   if o["name"] == "routers"]
        assert routers == (["10.10.40.254"] if family == "IPv4" else [])

    @FAMILIES
    def test_the_confirm_shows_the_subject_and_each_field_added(self, moved, family):
        """Mutants 226 to 238: the commit's subject and the change list, each field added but
        the reservations include (the new file is said once)."""
        p = self._plan(moved, family)
        prefix = ADD40[family]["prefix"]
        assert p["subject"] == f"dhcp: {family} subnet 40 ({prefix}) added"
        relay = "10.10.40.2" if family == "IPv4" else "2001:db8:40::2"
        pool = ADD40[family]["pool"]
        want = [(" ", f"subnet 40 ({prefix}), a new reservations file of Mercury's"),
                ("+", "id: 40"), ("+", f'subnet: "{prefix}"'),
                ("+", f'relay: {{"ip-addresses": ["{relay}"]}}'),
                ("+", f'pools: [{{"pool": "{pool}"}}]')]
        if family == "IPv4":
            want.append(("+", 'option-data: [{"name": "routers", "data": "10.10.40.1", '
                              '"space": "dhcp4"}]'))
        assert p.get("change") == want

    @FAMILIES
    def test_every_interface_and_relay_target_is_named(self, moved, family):
        """Mutants 241 and 275: two switches on the prefix and two relay targets, each list
        joined as a person reads it."""
        intent = _vlan40(helpers=("10.255.0.10", "10.255.0.11"),
                         helpers6=("2001:DB8:255::10", "2001:DB8:255::11"), second=True)
        p = self._plan(moved, family, intent=intent)
        to = ("10.255.0.10, 10.255.0.11" if family == "IPv4"
              else "2001:DB8:255::10, 2001:DB8:255::11")
        assert ("pass", f"relayed to {to} by s1 Vlan40, s2 Vlan40 (intent)") in p["checks"]

    @FAMILIES
    def test_an_interface_relaying_to_no_server_is_a_warning(self, moved, family):
        """Mutants 267, 270, 271 and 273."""
        p = self._plan(moved, family, intent=_vlan40(helpers=(), helpers6=()))
        assert ("warn", "s1 Vlan40 relay to no DHCP server in intent") in p["checks"]
        assert not any(t.startswith("relayed to") for _s, t in p["checks"])

    @FAMILIES
    def test_no_interface_on_the_prefix_is_said_in_whole_words(self, moved, family):
        """Mutants 252 to 256."""
        p = self._plan(moved, family, intent={})
        assert ("warn", "no interface in intent is on this prefix: no relay brings a client's "
                        "request, so Kea would answer nobody on it") in p["checks"]

    @FAMILIES
    def test_the_overlap_check_names_the_id_as_its_vlans(self, moved, family):
        """Mutants 279, 280 and 282."""
        p = self._plan(moved, family)
        assert ("pass", f"no Kea subnet overlaps {ADD40[family]['prefix']}; Kea id 40 (its "
                        "VLAN, 40)") in p["checks"]

    @FAMILIES
    def test_keas_own_check_is_pending_for_its_family(self, moved, family):
        """Mutants 302 to 315: the family's own Kea daemon checks the candidate."""
        p = self._plan(moved, family)
        daemon = "kea-dhcp4" if family == "IPv4" else "kea-dhcp6"
        assert ("pending", f"{daemon} -t on the candidate, at confirm; the live file untouched "
                           "until then") in p["checks"]

    @FAMILIES
    def test_the_leases_say_none_is_held_yet(self, moved, family):
        """Mutants 316 to 321."""
        p = self._plan(moved, family)
        assert p["leases"] == ["no lease is held in a subnet Kea does not have yet"]

    @FAMILIES
    def test_a_ztp_add_is_refused_naming_its_prefix(self, moved, family):
        """Mutant 174: the ZTP declaration is judged on the add's own prefix (with no relay in
        intent for IPv4; IPv6 is never a ZTP subnet)."""
        p = self._plan(moved, family, intent={}, ztp="1", pool="")
        prefix = ADD40[family]["prefix"]
        assert not p["ok"]
        if family == "IPv4":
            assert p["refused"].startswith(f"no device Mercury manages has an interface on "
                                           f"{prefix} in committed intent"), p["refused"]
        else:
            assert p["refused"] == (f"the subnet {prefix} is IPv6: ZTP reserves and serves IPv4 "
                                    "(DHCPv4) addresses only, so a relayed IPv6 subnet "
                                    "is never a ZTP subnet")
