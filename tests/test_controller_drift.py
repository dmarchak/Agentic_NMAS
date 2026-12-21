"""A controller running other than Mercury's record reaches Needs attention (C2766's drift;
board controller-app-deploy, artboards I and J; `modules/readers/controller_drift.py` and
`attention._controller_drift`). Before, drift was judged only when a person opened the
controller on SDN › Apps, from whatever host read a deploy's preview had last recorded, and no
row said it.

- **The reader:** each controller a deploy is recorded for has its host read through the
  deploy plan's own host reads (`Sources.host_reads`), as this reader's run, never a person's,
  and judged by `post_check.drift`; a unit that is the record's render is ok, one running
  another version drifts, with since when carried while it does. IPv4 beside IPv6: the
  recorded listen address of either family renders and reads the same.
- **When it asks:** a host is asked on the first read, when a deploy records another set, when
  the SDN reader's read of the controller changes (its connection, or an app's /health), when
  its last read could not tell, and when its last read is 6 hours old; otherwise the last read
  is carried and nothing is asked.
- **A read that cannot tell** is unreadable with why, never matching, and no row.
- **Needs attention:** one WARNING row per controller that differs, naming the first line that
  differs and opening the controller on SDN › Apps; none for a controller that runs the record,
  none for a read judged against a record a deploy has since replaced, and it clears when the
  next read finds the record.
"""
import pytest

from modules import attention as A
from modules import controller_deploy_receipts as deploy_receipts
from modules import reader_job
from modules.apps import channel, deploy_op
from modules.nsot import reads
from modules.sdn import connections as C

try:    # imported so, each test fails in its own body where the reader is absent
    from modules.readers import controller_drift as CD
except ImportError:
    CD = None
from tests.test_controller_deploy import LISTEN, MANAGER, UNIT
from tests.test_controller_deploy_op import CTL, DEV, NET, REQ_A, REQ_B, receipt
from tests.test_controller_deploy_op import _receipts_here  # noqa: F401 - autouse: receipts
#   in each test's own folder (C571, C1864)


@pytest.fixture(autouse=True)
def _the_network_exists(tmp_path, monkeypatch):
    """*NET* is a network on disk in this test's own folder: the reader keys its store by the
    network's one id (`listref.network_id`, C1903), which a name no network answers to raises."""
    from modules import config

    monkeypatch.setattr(config, "LISTS_DIR", str(tmp_path / "lists"))
    (tmp_path / "lists" / config.list_slug(NET)).mkdir(parents=True)

CONN = "lab-ryu"
T0 = 1_800_000_000.0
LISTEN_6 = {"host": "2001:db8:10::50", "port": 6653}


def unit_running(request: dict) -> dict:
    """What systemd holds for a unit that is *request*'s render: its show and its cat."""
    dropin = channel.render_dropin(request, MANAGER)
    argv = dropin.splitlines()[-1][len("ExecStart="):]
    return {"show": f"User=ryu\nExecStart={{ path={MANAGER} ; argv[]={argv} ; pid=1 }}\n",
            "cat": f"# /etc/systemd/system/{UNIT}.d/mercury.conf\n{dropin}"}


class Host:
    """The deploy plan's sources with a host answering *answers* in turn, each asked counted
    with whom it was asked for and whose run it was part of."""

    def __init__(self, *answers):
        self.answers, self.asked, self.actor = list(answers), [], ""

    def for_actor(self, actor):
        self.actor = actor
        return self

    def controllers(self, network):
        return {"state": "ok", "error": "", "controllers": [
            {"name": CTL, "unit": UNIT, "dev": dict(DEV), "listen": dict(LISTEN),
             "connection": CONN}]}

    def host_reads(self, network, controller):
        self.asked.append({"actor": self.actor, "part": dict(reads._part_now() or {})})
        got = self.answers.pop(0) if self.answers else unit_running(REQ_A)
        if "state" in got:
            return dict({"show": "", "ls": "", "cat": "", "at": None}, **got)
        return dict(got, state="ok", ls="", at="2026-12-20T00:00:00Z", error="", run="r1")


@pytest.fixture
def lab(monkeypatch):
    monkeypatch.setattr(C, "connections", lambda network: {
        "state": "ok", "connections": [{"name": CONN}]})
    sdn = {"state": "answering", "apps": {}}
    real = reader_job.read_cached_for

    def cached(name, network):
        if name != "sdn-controllers":
            return real(name, network)
        return {"state": "ok", "doc": {"last_good": {"value": {"controllers": [
            dict({"name": CONN}, state=sdn["state"], apps={CTL: sdn["apps"]})]}}}}
    monkeypatch.setattr(reader_job, "read_cached_for", cached)
    deploy_receipts.write(NET, receipt("deployed", REQ_A))
    return sdn


def _read(host, monkeypatch, previous, at):
    monkeypatch.setattr(deploy_op, "SOURCES", host)
    return CD.read(previous=previous, clock=lambda: at, networks=lambda: [NET])


def _entry(value):
    return value["networks"][NET]["controllers"][CTL]


# ── The reader ────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("listen", [LISTEN, LISTEN_6], ids=["IPv4", "IPv6"])
def test_a_unit_that_is_the_records_render_runs_the_record(lab, monkeypatch, listen):
    request = dict(REQ_A, listen=listen)
    deploy_receipts.write(NET, receipt("deployed", request))
    host = Host(unit_running(request))
    got = _entry(_read(host, monkeypatch, {}, T0))
    assert got["state"] == "ok" and got["rows"] == [] and got["since"] is None, got
    assert got["request"] == CD.request_mark(request)
    assert got["asked"] == "not read yet" and got["at"] == CD._iso(T0)


def test_a_unit_running_another_version_drifts_naming_both_sides(lab, monkeypatch):
    host = Host(unit_running(REQ_B))
    got = _entry(_read(host, monkeypatch, {}, T0))
    assert got["state"] == "drift", got
    assert ("the controller runs of_versions 1.1.0; Mercury's record says 1.0.0; Preview the "
            "redeploy") in got["rows"]
    assert got["since"] == CD._iso(T0)


def test_the_read_is_the_readers_own_run_never_a_persons(lab, monkeypatch):
    host = Host()
    _read(host, monkeypatch, {}, T0)
    assert host.asked == [{"actor": CD.ACTOR, "part": {
        "kind": "controller drift read", "id": f"{NET}:{CTL}:{int(T0)}",
        "step": "the host's reads", "record": "the controller-drift reader's store"}}]


def test_the_host_is_asked_only_when_something_could_have_changed_it(lab, monkeypatch):
    host = Host(unit_running(REQ_B), unit_running(REQ_B), unit_running(REQ_B),
                unit_running(REQ_B), unit_running(REQ_B))
    first = _read(host, monkeypatch, {}, T0)
    assert len(host.asked) == 1
    same = _read(host, monkeypatch, first, T0 + CD.INTERVAL_SECONDS)
    assert len(host.asked) == 1, "nothing changed: carried, nothing asked"
    assert _entry(same) == _entry(first)

    lab["apps"] = {"of_versions": {"ok": False, "state": "no answer"}}
    moved = _read(host, monkeypatch, same, T0 + 2 * CD.INTERVAL_SECONDS)
    assert len(host.asked) == 2 and _entry(moved)["asked"] == (
        "the SDN reader's read of it changed")

    deploy_receipts.write(NET, receipt("deployed", REQ_B, before={"request": REQ_A}))
    after = _read(host, monkeypatch, moved, T0 + 3 * CD.INTERVAL_SECONDS)
    assert len(host.asked) == 3 and _entry(after)["asked"] == (
        "a deploy recorded another set since its last read")
    assert _entry(after)["state"] == "ok", "the deploy made what it runs the record"

    quiet = _read(host, monkeypatch, after, T0 + 3 * CD.INTERVAL_SECONDS + CD.FLOOR_SECONDS - 1)
    assert len(host.asked) == 3
    floor = _read(host, monkeypatch, quiet, T0 + 3 * CD.INTERVAL_SECONDS + CD.FLOOR_SECONDS)
    assert len(host.asked) == 4 and _entry(floor)["asked"] == "its last read is 6 h old"


def test_since_is_kept_while_it_differs_and_ends_when_it_runs_the_record(lab, monkeypatch):
    host = Host(unit_running(REQ_B), unit_running(REQ_B), unit_running(REQ_A))
    first = _read(host, monkeypatch, {}, T0)
    again = _read(host, monkeypatch, first, T0 + CD.FLOOR_SECONDS)
    assert _entry(again)["since"] == CD._iso(T0)
    back = _read(host, monkeypatch, again, T0 + 2 * CD.FLOOR_SECONDS)
    assert _entry(back)["state"] == "ok" and _entry(back)["since"] is None


def test_a_read_that_cannot_tell_is_unreadable_and_asked_again(lab, monkeypatch):
    host = Host({"state": "unreadable", "error": "`systemctl cat` was not answered (timeout)"},
                unit_running(REQ_A))
    first = _read(host, monkeypatch, {}, T0)
    assert _entry(first)["state"] == "unreadable"
    assert _entry(first)["error"] == "`systemctl cat` was not answered (timeout)"
    again = _read(host, monkeypatch, first, T0 + CD.INTERVAL_SECONDS)
    assert len(host.asked) == 2 and _entry(again)["asked"] == "its last read could not tell"
    assert _entry(again)["state"] == "ok"


def test_a_network_with_no_deploy_recorded_asks_nothing(monkeypatch):
    host = Host()
    got = _read(host, monkeypatch, {}, T0)
    assert got["networks"][NET] == {"controllers": {}, "error": ""} and host.asked == []


# ── Needs attention ──────────────────────────────────────────────────────────────────────────

def _rows(monkeypatch, value):
    monkeypatch.setattr(reader_job, "read_cached", lambda name: {
        "state": "ok", "doc": {"last_good": {"value": value}}})
    got = A.controller_deploy_source(found={NET: deploy_receipts.read(NET)}, now=T0)
    return [r for r in got["rows"] if r["kind"] == "drift"], got


def test_a_controller_that_differs_is_one_warning_row_naming_it(lab, monkeypatch):
    value = _read(Host(unit_running(REQ_B)), monkeypatch, {}, T0)
    rows, got = _rows(monkeypatch, value)
    assert len(rows) == 1, got
    r = rows[0]
    assert r["level"] == "warning" and r["source"] == "controller_deploy"
    assert r["id"] == f"controller_deploy:{NET}:{CTL}:drift"
    assert r["what"] == (f"{CTL} differs from Mercury's record in 2 ways: the controller runs "
                         "of_versions 1.1.0; Mercury's record says 1.0.0, and more")
    assert r["cause"].endswith("What differs: the controller runs of_versions 1.1.0; "
                               f"Mercury's record says 1.0.0; {UNIT}'s drop-in is not the one "
                               "Mercury's record renders."), r["cause"]
    assert r["action"]["href"] == f"/v2/sdn/apps?list={NET}&controller={CTL}"
    assert r["devices"] == [CTL]
    assert "1 controller(s) read for drift, 1 differing" in got["checked"]


def test_no_row_for_the_record_for_a_read_a_deploy_replaced_or_one_that_cannot_tell(
        lab, monkeypatch):
    ok = _read(Host(unit_running(REQ_A)), monkeypatch, {}, T0)
    assert _rows(monkeypatch, ok)[0] == []
    differs = _read(Host(unit_running(REQ_B)), monkeypatch, {}, T0)
    deploy_receipts.write(NET, receipt("deployed", REQ_B, before={"request": REQ_A}))
    assert _rows(monkeypatch, differs)[0] == [], "judged against a record a deploy replaced"
    cannot = _read(Host({"state": "unreadable", "error": "no answer"}), monkeypatch, {}, T0)
    rows, got = _rows(monkeypatch, cannot)
    assert rows == [] and f"{CTL} on {NET} could not be read (no answer)" in got["checked"]


def test_the_row_clears_when_the_next_read_finds_the_record(lab, monkeypatch):
    host = Host(unit_running(REQ_B), unit_running(REQ_A))
    first = _read(host, monkeypatch, {}, T0)
    assert len(_rows(monkeypatch, first)[0]) == 1
    back = _read(host, monkeypatch, first, T0 + CD.FLOOR_SECONDS)
    assert _rows(monkeypatch, back)[0] == []
    assert A.CLEARS[("controller_deploy", "drift")][0] == ("resolves",)
