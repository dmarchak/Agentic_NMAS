"""A switch that left its SDN controller reaches Needs attention (C2766; `modules/attention.py`
`sdn_switches_source`, `modules/sdn_switches_page.py` `missing`, and the SDN reader's ``gone``):
SDN › Switches drew it "Configured, not connected", and nothing told a person who was not
looking.

The reader's own half runs the real reader over Ryu's captured answers with one switch taken out
of the list; the judging half runs on the lab's committed NSOT export (tests/test_sdn_switches_v2.py's
`tab`), the reader's stored value written here.

- The reader keeps each switch a connection no longer lists, with the first read that missed it
  and the last that held it, through a controller that stops answering, until it is listed again.
- A switch NetBox marks that its controller no longer lists is one WARNING row per network,
  naming it, its controller and when it was last listed, opening SDN › Switches; so is one
  Mercury configured that never came to a controller.
- No row for a switch away for less than the measured time one takes to come back, one in a
  planned restart (both counted as waiting), one never configured and never listed, or where no
  controller answers.
- With one of two controllers not answering, only what the answering one no longer lists counts.
- A committed export that cannot be read is a row, never silence.
"""
import json

import pytest

from modules import attention as A
from modules import sdn_switches_page as SP
from modules.apps import post_check
from modules.nsot import export as X
from tests.sdn_fakes import Response
from tests.test_openflow_vendor import DPIDS, LIST, net, netmiko_fake  # noqa: F401 - fixtures
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_switches_v2 import _record, tab  # noqa: F401 - the fixture

SW = "arista-sw1"
AT = "2026-11-10T03:00:00Z"
LEFT = "2026-11-10T02:30:00Z"


# ── The reader keeps what left ──────────────────────────────────────────────────────────────

def test_the_reader_keeps_a_switch_no_longer_listed_until_it_is_listed_again(
        networks, monkeypatch):  # noqa: F811
    from modules.readers import sdn_controllers as SDN
    from tests.test_sdn_v2 import T0, Captured, Down, make_lab, store_read, value

    class Without(Captured):
        """The same controller, its first switch gone from its list."""

        def request(self, method, url, **kwargs):
            got = super().request(method, url, **kwargs)
            if url.endswith("/stats/switches"):
                return Response(200, json.dumps(json.loads(b"".join(got._chunks))[1:]))
            return got

    lab = make_lab(networks, monkeypatch)
    store_read(clock=lambda: T0 + 10)
    (c,) = value()["controllers"]
    first, *rest = [s["dpid"] for s in c["switches"]]
    assert c["gone"] == [], c["gone"]
    lab["sessions"]["session"] = Without()
    for later in (40, 70):
        store_read(clock=lambda: T0 + later)
        (c,) = value()["controllers"]
        assert [s["dpid"] for s in c["switches"]] == rest
        (g,) = c["gone"]
        assert (g["dpid"], g["since"], g["last_listed"]) == (
            first, SDN._iso(T0 + 40), SDN._iso(T0 + 10)), (later, g)
    lab["sessions"]["session"] = Down()
    store_read(clock=lambda: T0 + 100)
    (c,) = value()["controllers"]
    assert c["state"] == "not_answering" and [x["dpid"] for x in c["gone"]] == [first]
    lab["sessions"]["session"] = Captured()
    store_read(clock=lambda: T0 + 130)
    (c,) = value()["controllers"]
    assert c["gone"] == [] and first in [s["dpid"] for s in c["switches"]]


# ── Which switches count ────────────────────────────────────────────────────────────────────

def _stored(monkeypatch, *controllers, at=AT):
    monkeypatch.setattr("modules.sdn_page.stored", lambda network: {
        "state": "ok", "value_at": at, "failed": "", "value": {"controllers": list(controllers)}})


def _controller(name="ryu", listed=(), gone=(), state="connected"):
    return {"name": name, "state": state, "switches": [{"dpid": d} for d in listed],
            "gone": [{"dpid": d, "since": since, "last_listed": "2026-11-10T02:29:30Z"}
                     for d, since in gone]}


def _known(tab):  # noqa: F811
    """The lab's export gives no datapath id, so the switch is known by its last
    configuration's; one that was rolled back, so only its leaving can count."""
    _record(SW, "rolled_back", tab["sha"], dpid_hex=f"{DPIDS[SW]:016x}")


def _rows():
    return A.sdn_switches_source(found={LIST: SP.missing(LIST)})["rows"]


def test_a_switch_its_controller_no_longer_lists_is_a_row_naming_it_until_listed(
        tab, monkeypatch):  # noqa: F811
    _known(tab)
    _stored(monkeypatch, _controller(gone=[(DPIDS[SW], LEFT)]))
    (r,) = _rows()
    assert (r["source"], r["kind"], r["level"]) == ("sdn_switches", "not_connected", "warning")
    assert r["what"] == f"{SW} on {LIST} is not connected to its SDN controller"
    assert "ryu last listed it at 2026-11-10T02:29:30Z" in r["cause"], r["cause"]
    assert r["since"] == LEFT and r["operands"]["switches"] == [SW]
    assert r["action"]["href"].startswith("/v2/sdn/switches?list=")
    assert r["clears"]["ways"] == ["resolves"]
    page = tab["client"].get(r["action"]["href"])
    assert page.status_code == 200 and SW in page.get_data(as_text=True)
    _stored(monkeypatch, _controller(listed=[DPIDS[SW]]))
    assert _rows() == []


def test_a_switch_mercury_configured_that_never_came_is_a_row_and_an_untouched_one_is_not(
        tab, monkeypatch):  # noqa: F811
    _stored(monkeypatch, _controller())
    assert _rows() == [], "never configured, never listed: SDN › Switches says so"
    _record(SW, "verified", tab["sha"], dpid_hex=f"{DPIDS[SW]:016x}")
    (r,) = _rows()
    assert r["operands"]["switches"] == [SW]
    assert ("configured by Mercury at 2026-11-10T02:00:00Z, and no controller has listed it "
            "since") in r["cause"], r["cause"]


@pytest.mark.parametrize("short", [True, False])
def test_a_switch_away_for_less_than_one_takes_to_come_back_waits(
        tab, monkeypatch, short):  # noqa: F811
    from modules import restarts
    _known(tab)
    away = post_check.bound()["seconds"] - 1 if short else post_check.bound()["seconds"]
    since = A._iso(restarts._epoch(AT) - away)
    _stored(monkeypatch, _controller(gone=[(DPIDS[SW], since)]))
    got = SP.missing(LIST)
    assert [r["name"] for r in got["rows"]] == ([] if short else [SW])
    assert got["waiting"] == ([SW] if short else [])
    if short:
        assert f"{SW} on {LIST}" in A.sdn_switches_source(found={LIST: got})["checked"]


def test_a_switch_in_a_planned_restart_waits(tab, monkeypatch):  # noqa: F811
    _known(tab)
    _stored(monkeypatch, _controller(gone=[(DPIDS[SW], LEFT)]))
    window = {"devices": [SW], "list": LIST, "from": LEFT, "until": "2026-11-10T03:30:00Z"}
    got = SP.missing(LIST, [window])
    assert (got["rows"], got["waiting"]) == ([], [SW])
    assert SP.missing(LIST, [dict(window, devices=["another"])])["rows"], "its own window only"


def test_a_controller_that_does_not_answer_is_never_a_row_per_switch(
        tab, monkeypatch):  # noqa: F811
    _record(SW, "verified", tab["sha"], dpid_hex=f"{DPIDS[SW]:016x}")
    _stored(monkeypatch, _controller(gone=[(DPIDS[SW], LEFT)], state="not_answering"))
    assert _rows() == []
    # Of two, one does not answer: the configured switch may be at that one, so it is not
    # judged; what the answering one no longer lists is.
    down = _controller("second", state="not_answering")
    _stored(monkeypatch, _controller(), down)
    assert _rows() == []
    _stored(monkeypatch, _controller(gone=[(DPIDS[SW], LEFT)]), down)
    assert [r["operands"]["switches"] for r in _rows()] == [[SW]]


def test_an_export_that_cannot_be_read_is_a_row_and_none_is_not(tab, monkeypatch):  # noqa: F811
    _stored(monkeypatch, _controller(gone=[(DPIDS[SW], LEFT)]))
    monkeypatch.setattr(X, "read", lambda network: {"ok": False, "error": "bad JSON"})
    (r,) = _rows()
    assert (r["kind"], r["level"]) == ("unreadable", "unknown") and "bad JSON" in r["cause"]
    monkeypatch.setattr(X, "read", lambda network: {"ok": False, "absent": True, "error": ""})
    assert _rows() == []


def test_many_switches_are_one_row_and_the_page_reads_the_source():
    """One row per network however many left (built for large fleets), and the page's own list
    of sources holds this one, moved by the SDN reader's announcement."""
    away = [{"name": f"edge{n}", "dpid": f"{n:016x}", "since": LEFT, "controller": "ryu",
             "last_listed": LEFT} for n in range(1, 41)]
    (r,) = A.sdn_switches_source(found={
        "Lab": {"rows": away, "waiting": [], "at": AT, "error": ""}})["rows"]
    assert r["what"].startswith("40 switches on Lab are not connected") and \
        r["what"].endswith("edge5 and 35 more") and "edge6" not in r["cause"]
    assert A.sdn_switches_source in A.SOURCES
    assert A.SOURCE_KEYS["sdn_switches_source"] == ("sdn",)
