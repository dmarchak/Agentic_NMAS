"""A controller app failing its /health reaches Needs attention and SDN › Apps (C2766; the SDN
reader's `_deployed` and `_app_health`, `post_check.read_health`, `Wired._stored_health` and
`attention._apps_failing`). Before, nothing read an app's /health outside a deploy or its
preview, so an app that stopped serving its switches after its post-check passed was not said
anywhere: SDN › Apps' "/health failing" chip read an empty dict.

- **The reader's half:** each app Mercury's record runs on a controller is read by its
  manifest's REST prefix through the connection's driver, GETs only, with the read's time and,
  for one not healthy, since when, carried across reads until it is healthy again; an app whose
  version is not registered is unreadable, naming why, and nothing is sent for it. With no
  deploy recorded nothing but the receipts file is read, and the registry is read once per
  deployed set, never on every read. A controller on a connection that cannot be chosen is said.
- **The page's half:** SDN › Apps' controller read carries the stored /health, so the app's row
  is drawn "/health failing".
- **Needs attention's half:** one DANGER row per network naming each app failing (an answer
  whose own ok is false, or no answer) for longer than the post-check's bound, its controller
  and what its /health said, opening the app on SDN › Apps; none while a deploy's bound runs,
  none for an unreadable read or a healthy app, none for a controller not answering (its own
  row), and it clears when the next read finds the app healthy.
- **A restart inside its planned window waits:** a controller not answering while a planned
  restart window covers a host answering on its connection (a deploy declares it on the host)
  is no row, named under What was checked; past the window it is a row again, its since kept;
  another host's window, or a connection whose hosts are not known, hides nothing; a record
  that cannot be read counts nothing as waiting, said; an app failing inside the window waits
  too.
"""
import pytest

from modules import attention as A
from modules import controller_deploy_receipts as deploy_receipts
from modules.apps import deploy_op, post_check
from modules.readers import sdn_controllers as R
from modules.sdn import connections as C
from tests.test_controller_deploy_op import CTL, NET, REQ_A, FakeSources, receipt
from tests.test_controller_deploy_op import _receipts_here  # noqa: F401 - autouse: receipts
#   in each test's own folder (C571, C1864)
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

CONN = "lab-ryu"
T0 = 1_800_000_000.0
HEALTHY = {"ok": True, "app": "of_versions", "problems": []}
WAITING = {"ok": False, "app": "of_versions", "problems": ["no switch is served"]}


class Driver:
    """A connection's driver answering each prefix's /health from *answers* in turn."""

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def app_health(self, prefix):
        self.asked.append(prefix)
        got = self.answers.pop(0) if self.answers else {"state": post_check.NO_ANSWER,
                                                        "error": "no answer in 5 s"}
        if isinstance(got, dict) and "state" in got:
            return dict(got, path=prefix + "/health")
        return {"state": post_check.ANSWERED, "answer": got, "path": prefix + "/health",
                "elapsed_s": 0.01}


class Counting(FakeSources):
    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        self.registry_reads = 0

    def registered(self, network):
        self.registry_reads += 1
        return super().registered(network)


@pytest.fixture
def deployed(tmp_path, monkeypatch):
    """NET with one connection and Mercury's record running of_versions 1.0.0 on CTL."""
    src = Counting(tmp_path)
    monkeypatch.setattr(deploy_op, "SOURCES", src)
    monkeypatch.setattr(C, "connections", lambda network: {
        "state": "ok", "connections": [{"name": CONN}]})
    getattr(R, "_PREFIXES", {}).clear()
    deploy_receipts.write(NET, receipt("deployed", REQ_A))
    yield src
    getattr(R, "_PREFIXES", {}).clear()


def _iso(t):
    return R._iso(t)


# ── The reader's half ─────────────────────────────────────────────────────────────────────────

def test_each_deployed_app_is_read_by_its_manifests_prefix_and_the_registry_once(deployed):
    got = R._deployed(NET)
    assert got == {"apps": {CONN: {CTL: {"of_versions": "/of_versions"}}},
                   "hosts": {CONN: [CTL]}, "error": ""}, got
    R._deployed(NET)
    assert deployed.registry_reads == 1, "the registry is read once per deployed set"
    drv = Driver(HEALTHY)
    apps = R._app_health(drv, got["apps"][CONN], {}, _iso(T0))
    assert drv.asked == ["/of_versions"]
    assert apps[CTL]["of_versions"]["ok"] is True
    assert apps[CTL]["of_versions"]["at"] == _iso(T0)
    assert "since" not in apps[CTL]["of_versions"]


def test_no_deploy_recorded_reads_nothing_but_the_receipts(tmp_path, monkeypatch):
    src = Counting(tmp_path)
    monkeypatch.setattr(deploy_op, "SOURCES", src)
    asked = []
    monkeypatch.setattr(src, "controllers", lambda network: asked.append(network))
    assert R._deployed(NET) == {"apps": {}, "hosts": {}, "error": ""}
    assert asked == [] and src.registry_reads == 0


def test_a_connection_that_cannot_be_chosen_is_said(deployed, monkeypatch):
    monkeypatch.setattr(C, "connections", lambda network: {
        "state": "ok", "connections": [{"name": "a"}, {"name": "b"}]})
    got = R._deployed(NET)
    assert got["apps"] == {}
    assert f"{CTL}'s apps: {NET} has 2 controller connections (a, b)" in got["error"], got


def test_an_unhealthy_app_keeps_since_when_until_it_is_healthy_again(deployed):
    apps = R._deployed(NET)["apps"][CONN]
    first = R._app_health(Driver(WAITING), apps, {}, _iso(T0))
    h = first[CTL]["of_versions"]
    assert (h["ok"], h["state"], h["since"]) == (False, post_check.ANSWERED, _iso(T0))
    assert h["error"] == "no switch is served"
    later = R._app_health(Driver({"state": post_check.NO_ANSWER, "error": "refused"}), apps,
                          first, _iso(T0 + 30))
    assert later[CTL]["of_versions"]["since"] == _iso(T0), "carried while it is not healthy"
    back = R._app_health(Driver(HEALTHY), apps, later, _iso(T0 + 60))
    assert back[CTL]["of_versions"]["ok"] and "since" not in back[CTL]["of_versions"]
    again = R._app_health(Driver(WAITING), apps, back, _iso(T0 + 90))
    assert again[CTL]["of_versions"]["since"] == _iso(T0 + 90), "a new failing starts again"


def test_an_app_whose_version_is_not_registered_is_unreadable_and_nothing_is_sent(deployed):
    drv = Driver(HEALTHY)
    got = R._app_health(drv, {CTL: {"of_versions": "/of_versions", "gone_app": None}}, {},
                        _iso(T0))
    assert drv.asked == ["/of_versions"], "nothing sent for the unregistered app"
    h = got[CTL]["gone_app"]
    assert (h["ok"], h["state"]) == (False, post_check.UNREADABLE)
    assert "gone_app's version is not registered" in h["error"]


def test_the_post_checks_observe_and_the_reader_read_health_by_one_function(monkeypatch):
    seen = []
    real = post_check.read_health
    monkeypatch.setattr(post_check, "read_health",
                        lambda drv, apps: seen.append(dict(apps)) or real(drv, apps))
    from modules.apps import sources as S

    w = S.Wired()
    monkeypatch.setattr(w, "_driver", lambda network, controller: (Driver(HEALTHY), CONN, ""))
    monkeypatch.setattr(Driver, "switches", lambda self: {"ok": True, "switches": []},
                        raising=False)
    monkeypatch.setattr(Driver, "links", lambda self: {"ok": True, "links": []}, raising=False)
    got = w.observe(NET, {"name": CTL}, apps={"of_versions": "/of_versions"})
    R._app_health(Driver(HEALTHY), {CTL: {"of_versions": "/of_versions"}}, {}, _iso(T0))
    assert seen == [{"of_versions": "/of_versions"}] * 2
    assert got["health"]["of_versions"]["ok"] is True


# ── The page's half ───────────────────────────────────────────────────────────────────────────

def _stored(monkeypatch, apps, state="connected", at=None, hosts=(CTL,)):
    value = {"network": NET, "read_at": at or _iso(T0), "state": "ok", "controllers": [
        {"name": CONN, "state": state, "apps": apps, "hosts": list(hosts),
         "url": "http://192.0.2.10:8080", "failing_since": _iso(T0), "failures": 3}]}
    cached = {"state": "ok", "doc": {"last_good": {"value": value,
                                                   "value_at": at or _iso(T0)}}}
    from modules import reader_job
    monkeypatch.setattr(reader_job, "read_cached_for",
                        lambda name, network: cached if network == NET else
                        {"state": "not_configured"})
    return cached


def _failing(since, state=post_check.ANSWERED, error="no switch is served"):
    return {"ok": False, "state": state, "error": error, "path": "/of_versions/health",
            "elapsed_s": 0.01, "at": _iso(T0 + 120), "since": _iso(since)}


def test_the_apps_tab_draws_the_stored_health_failing(deployed, monkeypatch):
    from modules import sdn_apps_page
    from modules.apps import sources as S

    _stored(monkeypatch, {CTL: {"of_versions": _failing(T0)}})
    w = S.Wired()
    got = w._stored_health(NET, {"name": CTL})
    assert got["of_versions"]["error"] == "no switch is served"

    monkeypatch.setattr(deployed, "controller_read",
                        lambda network, controller: dict(
                            FakeSources.controller_read(deployed, network, controller),
                            health=w._stored_health(network, controller)))
    ctl = deployed.controllers(NET)["controllers"][0]
    card = sdn_apps_page.controller_card(NET, ctl, deployed.registered(NET), deployed)
    (row,) = [r for key, _label, rows in card["groups"] for r in rows
              if r["name"] == "of_versions" and key == "health"]
    assert row["state"] == ("/health failing", "danger"), row
    assert row["health"]["error"] == "no switch is served"
    assert (row["health"]["at"], row["health"]["since"]) == (_iso(T0 + 120), _iso(T0))


def test_c4514_the_apps_tab_carries_what_a_healthy_app_says(deployed, monkeypatch):
    """C4514: an app answering ok that says something (a switch that cannot match a field)
    has it on SDN › Apps, beside its OK."""
    from modules import sdn_apps_page
    from modules.apps import sources as S

    says = [{"key": "cannot_match", "value": '{"1": ["ipv6_dst"]}'}]
    healthy = {"ok": True, "state": post_check.ANSWERED, "error": "", "says": says,
               "path": "/of_versions/health", "elapsed_s": 0.01, "at": _iso(T0 + 120)}
    _stored(monkeypatch, {CTL: {"of_versions": healthy}})
    w = S.Wired()
    monkeypatch.setattr(deployed, "controller_read",
                        lambda network, controller: dict(
                            FakeSources.controller_read(deployed, network, controller),
                            health=w._stored_health(network, controller)))
    ctl = deployed.controllers(NET)["controllers"][0]
    card = sdn_apps_page.controller_card(NET, ctl, deployed.registered(NET), deployed)
    (row,) = [r for _key, _label, rows in card["groups"] for r in rows
              if r["name"] == "of_versions"]
    assert row["health"]["ok"] is True and row["health"]["says"] == says


# ── Needs attention's half ────────────────────────────────────────────────────────────────────

def _source(monkeypatch, apps, now, state="connected", planned=(), hosts=(CTL,)):
    _stored(monkeypatch, apps, state=state, at=_iso(now - 5), hosts=hosts)
    from modules.nsot import listref
    monkeypatch.setattr(listref, "names", lambda: [NET])
    return A.sdn_controllers_source(now=now, running=lambda n: False,
                                    planned=None if planned is None else list(planned))


def _rows(monkeypatch, apps, now, state="connected", planned=()):
    got = _source(monkeypatch, apps, now, state=state, planned=planned)
    return [r for r in got["rows"] if r["kind"] == "app_failing"]


def _window(start, end, host=CTL):
    return {"devices": [host], "list": NET, "from": _iso(start), "until": _iso(end),
            "recorded_at": _iso(start)}


def test_an_app_failing_past_the_post_checks_bound_is_one_danger_row_naming_it(monkeypatch):
    hold = post_check.bound()["seconds"]
    (r,) = _rows(monkeypatch, {CTL: {"of_versions": _failing(T0)}}, T0 + hold + 1)
    assert (r["level"], r["id"], r["devices"]) == ("danger", f"sdn_controllers:{NET}:apps", [CTL])
    assert r["what"] == f"Controller app of_versions on {CTL} ({NET}) is failing its /health"
    assert "of_versions on ctl: not OK (no switch is served)" in r["cause"]
    assert r["action"]["href"] == f"/v2/sdn/apps?list={NET}&controller={CTL}&app=of_versions"
    assert r["since"] == _iso(T0)
    assert ("sdn_controllers", "app_failing") in A.CLEARS


def test_no_answer_counts_and_two_apps_are_one_row(monkeypatch):
    hold = post_check.bound()["seconds"]
    apps = {CTL: {"of_versions": _failing(T0),
                  "fabric": _failing(T0 - 60, post_check.NO_ANSWER, "404 Not Found")}}
    (r,) = _rows(monkeypatch, apps, T0 + hold + 1)
    assert r["what"] == (f"2 controller apps on {NET} are failing their /health (fabric on "
                         f"{CTL}, of_versions on {CTL})")
    assert "fabric on ctl: no answer (404 Not Found)" in r["cause"]
    assert r["since"] == _iso(T0 - 60)
    assert r["action"]["href"] == f"/v2/sdn/apps?list={NET}&controller={CTL}"


@pytest.mark.parametrize("why,apps,state", [
    ("inside the post-check's bound", {CTL: {"of_versions": _failing(T0)}}, "connected"),
    ("healthy", {CTL: {"of_versions": {"ok": True, "state": post_check.ANSWERED,
                                       "at": _iso(T0)}}}, "connected"),
    ("unreadable", {CTL: {"of_versions": _failing(T0 - 600, post_check.UNREADABLE,
                                                  "not registered")}}, "connected"),
    ("its controller not answering", {CTL: {"of_versions": _failing(T0 - 600)}},
     "not_answering"),
])
def test_no_row(monkeypatch, why, apps, state):
    assert _rows(monkeypatch, apps, T0 + 10, state=state) == [], why


def test_the_row_clears_when_the_next_read_finds_the_app_healthy(deployed, monkeypatch):
    hold = post_check.bound()["seconds"]
    apps = R._deployed(NET)["apps"][CONN]
    first = R._app_health(Driver(WAITING), apps, {}, _iso(T0))
    assert len(_rows(monkeypatch, first, T0 + hold + 1)) == 1
    back = R._app_health(Driver(HEALTHY), apps, first, _iso(T0 + hold + 30))
    assert _rows(monkeypatch, back, T0 + hold + 31) == []


def test_the_real_reader_stores_each_apps_health_and_carries_since(networks, monkeypatch):  # noqa: F811
    """The whole reader over Ryu's captured answers: each deployed app's /health is one GET on
    its connection, kept on that connection's entry, its since carried to the next read."""
    import json

    from tests.sdn_fakes import Response
    from tests.test_sdn_v2 import BASE, T0 as V0, Captured, make_lab, store_read, value

    class WithApp(Captured):
        def request(self, method, url, **kwargs):
            if url == f"{BASE}/of_versions/health":
                self.sent.append(dict(kwargs, method=method, url=url))
                return Response(200, json.dumps(WAITING))
            return super().request(method, url, **kwargs)

    lab = make_lab(networks, monkeypatch)
    lab["sessions"]["session"] = WithApp()
    monkeypatch.setattr(R, "_deployed", lambda network: {
        "apps": {"lab-controller": {CTL: {"of_versions": "/of_versions"}}},
        "hosts": {"lab-controller": [CTL]}, "error": ""})
    store_read(clock=lambda: V0 + 10)
    store_read(clock=lambda: V0 + 40)
    (c,) = value()["controllers"]
    h = c["apps"][CTL]["of_versions"]
    assert (h["ok"], h["state"], h["since"], h["at"]) == (
        False, post_check.ANSWERED, R._iso(V0 + 10), R._iso(V0 + 40))
    sent = [s for s in lab["sessions"]["session"].sent if s["url"].endswith("/health")]
    assert [(s["method"], s["url"]) for s in sent] == [("GET", f"{BASE}/of_versions/health")] * 2
    assert value()["apps_error"] == "" and c["hosts"] == [CTL]


# ── A controller restarting inside its planned window waits ──────────────────────────────────

def test_a_controller_not_answering_inside_its_hosts_planned_window_waits(monkeypatch):
    planned = [_window(T0 - 10, T0 + 300)]
    got = _source(monkeypatch, {}, T0 + 60, state="not_answering", planned=planned)
    assert [r for r in got["rows"] if r["kind"] == "not_answering"] == []
    assert f"waiting: {CONN} on {NET} ({CTL}'s window)" in got["checked"], got["checked"]


def test_past_the_window_it_is_a_row_again_its_since_kept(monkeypatch):
    from modules import restarts

    planned = [_window(T0 - 10, T0 + 300)]
    after = T0 + 300 + restarts.PLANNED_SLACK_SECONDS + 1
    got = _source(monkeypatch, {}, after, state="not_answering", planned=planned)
    (r,) = [r for r in got["rows"] if r["kind"] == "not_answering"]
    assert (r["level"], r["since"]) == ("danger", _iso(T0))


@pytest.mark.parametrize("why,planned,hosts", [
    ("another host's window", [_window(T0 - 10, T0 + 300, host="other-host")], (CTL,)),
    ("no host recorded for the connection", [_window(T0 - 10, T0 + 300)], ()),
])
def test_a_window_that_is_not_its_hosts_hides_nothing(monkeypatch, why, planned, hosts):
    got = _source(monkeypatch, {}, T0 + 60, state="not_answering", planned=planned,
                  hosts=hosts)
    assert [r["kind"] for r in got["rows"]] == ["not_answering"], why


def test_an_unreadable_planned_record_counts_nothing_as_waiting_and_says_so(monkeypatch):
    from modules import restarts

    def unreadable():
        raise RuntimeError("the planned-restart record could not be read: bad line")
    monkeypatch.setattr(restarts, "planned_rows", unreadable)
    got = _source(monkeypatch, {}, T0 + 60, state="not_answering", planned=None)
    assert [r["kind"] for r in got["rows"]] == ["not_answering"]
    assert "the planned-restart record could not be read (RuntimeError" in got["checked"]


def test_an_app_failing_inside_its_hosts_window_waits(monkeypatch):
    hold = post_check.bound()["seconds"]
    apps = {CTL: {"of_versions": _failing(T0 - 600)}}
    assert _rows(monkeypatch, apps, T0 + hold + 1,
                 planned=[_window(T0 - 10, T0 + 300)]) == []
    assert len(_rows(monkeypatch, apps, T0 + hold + 1)) == 1


def test_the_reader_names_each_deployed_controllers_host_by_its_connection(deployed):
    assert R._deployed(NET)["hosts"] == {CONN: [CTL]}
