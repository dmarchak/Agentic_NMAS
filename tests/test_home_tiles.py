"""The UX fork's step 5, slice 5b (C4452, docs/UX_FORK.md; board home-tiles): Home's four health
tiles, each from a value the background already holds (modules/home_tiles.py).

Held here: each tile from a planted value, IPv6 addresses beside IPv4 in the reachability
reader's value; a device under a planned operation counted as planned, never down (Devices'
own status, `device_list.status_of`); each source not read says so and never draws a zero;
the Changes tile's 24 hours and its rollbacks; Home reads the receipts once for its Recent
changes and its Changes tile, and draws the tiles above Needs attention, each linking to the
page that explains it.
"""

import re
import sys
import time

import pytest

from modules import home_tiles as HT

NOW = 1_800_000_000.0
NET = "Lab"


def _reach(*rows, at=NOW - 20):
    """The reachability reader's held value: devices keyed by address, as it stores them."""
    devices = {r[0]: {"address": r[0], "hostname": r[1], "list": r[2], "answering": r[3],
                      "since": NOW - 600} for r in rows}
    return devices, at


@pytest.fixture
def reach(monkeypatch):
    state = {"value": None, "at": None, "why": "the reader has not stored a value yet"}

    def cached(reader, list_name=""):
        assert reader == "reachability"
        if state["value"] is None:
            return None, None, state["why"]
        return {"devices": state["value"]}, state["at"], ""
    monkeypatch.setattr("modules.device_page._cached", cached)
    monkeypatch.setattr("modules.planned_state.read",
                        lambda list_name, now=None: {"holds": {}, "windows": [], "error": ""})
    return state


class TestDevicesUp:
    def test_it_counts_the_networks_devices_that_answer_ipv4_and_ipv6(self, reach):
        reach["value"], reach["at"] = _reach(
            ("192.0.2.1", "edge-a", NET, True), ("2001:db8::2", "edge-b", NET, True),
            ("192.0.2.3", "edge-c", NET, False), ("2001:db8::9", "core-z", "Other", False))
        t = HT.devices_up(NET, NOW)
        assert (t["value"], t["total"], t["level"]) == (2, 3, "danger")
        assert t["sub"] == "1 not answering: edge-c"
        assert t["at"] == time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 20))

    def test_all_answering_is_neutral(self, reach):
        reach["value"], reach["at"] = _reach(("192.0.2.1", "edge-a", NET, True),
                                             ("2001:db8::2", "edge-b", NET, True))
        t = HT.devices_up(NET, NOW)
        assert (t["value"], t["total"], t["level"], t["sub"]) == (2, 2, "", "")

    def test_a_device_under_a_planned_operation_is_planned_never_down(self, reach, monkeypatch):
        reach["value"], reach["at"] = _reach(("192.0.2.1", "edge-a", NET, True),
                                             ("2001:db8::2", "edge-b", NET, False))
        monkeypatch.setattr("modules.planned_state.state", lambda ctx, host, lst, row, now=None: (
            {"level": "plan", "short": "Restarting as planned", "title": "", "link": host}
            if host == "edge-b" else None))
        t = HT.devices_up(NET, NOW)
        assert (t["value"], t["total"], t["level"], t["sub"]) == (1, 2, "", "1 planned")

    def test_not_probed_yet_is_said_never_zero(self, reach):
        t = HT.devices_up(NET, NOW)
        assert t["unread"] and t["value"] == "not probed yet" and t["total"] is None
        assert t["sub"] == "the reader has not stored a value yet"

    def test_a_value_holding_none_of_the_network_says_so(self, reach):
        reach["value"], reach["at"] = _reach(("192.0.2.1", "core-z", "Other", True))
        t = HT.devices_up(NET, NOW)
        assert t["unread"] and t["total"] is None and NET in t["sub"]


class _Checker:
    def __init__(self, st):
        self.st = st

    def status(self, list_name=""):
        if isinstance(self.st, Exception):
            raise self.st
        return self.st


class TestConfigInSync:
    @pytest.fixture
    def drift(self, monkeypatch):
        box = {"st": {}}
        monkeypatch.setattr("modules.drift_check.get_checker", lambda: _Checker(box["st"]))
        return box

    def test_in_sync_is_checked_less_drifted_of_the_inventory(self, drift):
        drift["st"] = {"last_ts": NOW - 240, "last_run": {
            "ok": True, "inventory": 9, "checked": 7,
            "drifted_devices": [{"hostname": "edge-b"}]}}
        t = HT.config_in_sync(NET)
        assert (t["value"], t["total"], t["level"]) == (6, 9, "warning")
        assert t["sub"] == "1 drifted · 2 not checked"

    def test_none_drifted_is_neutral(self, drift):
        drift["st"] = {"last_ts": NOW, "last_run": {"ok": True, "inventory": 4, "checked": 4,
                                                    "drifted_devices": []}}
        t = HT.config_in_sync(NET)
        assert (t["value"], t["total"], t["level"], t["sub"]) == (4, 4, "", "")

    @pytest.mark.parametrize("st, value", [
        ({}, "no drift check yet"),
        ({"last_run": {"ok": False, "summary": "the inventory could not be read"},
          "last_ts": NOW}, "last check failed"),
        ({"unreadable": "it is not JSON"}, "not read"),
        (RuntimeError("the state file is locked"), "not read"),
    ])
    def test_a_record_not_read_says_so_never_zero(self, drift, st, value):
        drift["st"] = st
        t = HT.config_in_sync(NET)
        assert t["unread"] and t["value"] == value and t["total"] is None


class TestOpenIncidents:
    def test_it_counts_the_open_and_those_needing_a_person(self, monkeypatch):
        monkeypatch.setattr("modules.incidents_list.held_shared", lambda network: {
            "held_at": NOW - 5, "unreadable": [], "rows": [
                {"resolved": False, "state": "needs_person"},
                {"resolved": False, "state": "open"},
                {"resolved": True, "state": "fixed"}]})
        t = HT.open_incidents(NET)
        assert (t["value"], t["level"], t["sub"]) == (2, "danger", "1 needs a person")

    def test_none_open_is_neutral(self, monkeypatch):
        monkeypatch.setattr("modules.incidents_list.held_shared", lambda network: {
            "held_at": NOW, "unreadable": [], "rows": [{"resolved": True, "state": "fixed"}]})
        t = HT.open_incidents(NET)
        assert (t["value"], t["level"], t["sub"]) == (0, "", "none open")

    def test_a_store_not_read_is_said_beside_the_count(self, monkeypatch):
        monkeypatch.setattr("modules.incidents_list.held_shared", lambda network: {
            "held_at": NOW, "unreadable": ["the heal step log cannot be read"],
            "rows": [{"resolved": False, "state": "open"}]})
        t = HT.open_incidents(NET)
        assert t["value"] == 1 and "a store could not be read" in t["sub"]

    def test_incidents_not_read_say_so(self, monkeypatch):
        def boom(network):
            raise OSError("the incidents file is gone")
        monkeypatch.setattr("modules.incidents_list.held_shared", boom)
        t = HT.open_incidents(NET)
        assert t["unread"] and t["value"] == "not read"


def _iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


class TestChanges:
    def test_the_last_24_hours_and_their_rollbacks(self):
        rows = [{"at": _iso(NOW - 60), "rollback": {"performed": True}},
                {"at": _iso(NOW - 3600), "rollback": {"performed": False}},
                {"at": _iso(NOW - 7200), "command_plan": {"outcome": "rolled_back"}},
                {"at": _iso(NOW - 2 * 86400), "rollback": {"performed": True}}]
        t = HT.changes({"state": "ok", "rows": rows}, NOW)
        assert (t["value"], t["sub"], t["level"]) == (3, "2 rolled back", "")

    def test_none_recorded(self):
        t = HT.changes({"state": "absent", "rows": []}, NOW)
        assert (t["value"], t["sub"]) == (0, "none recorded")

    def test_receipts_not_read_say_so_never_zero(self):
        t = HT.changes({"state": "unreadable", "rows": [], "error": "a line will not parse"}, NOW)
        assert t["unread"] and t["value"] == "not read"


class TestOnHome:
    def test_home_reads_the_receipts_once_and_draws_the_tiles_above_needs_attention(
            self, reach, monkeypatch):
        import app as A
        reach["value"], reach["at"] = _reach(("192.0.2.1", "edge-a", "Default", False))
        reads = []
        real = __import__("modules.nsot.receipts", fromlist=["read"]).read

        def counted(list_name, device="", limit=50):
            # Home's own reads (routes/v2.py); Needs attention's sources, drawn below the
            # tiles, read the receipts for their own rows and are not Home's to share.
            if sys._getframe(1).f_globals.get("__name__") == "routes.v2":
                reads.append(limit)
            return real(list_name, device=device, limit=limit)
        monkeypatch.setattr("modules.nsot.receipts.read", counted)
        html = A.app.test_client().get("/v2/").get_data(as_text=True)
        assert html.index('id="home-tiles"') < html.index("Needs attention</h1>")
        tiles = re.findall(r'data-tile="(\w+)"', html)
        assert tiles == ["devices", "config", "incidents", "changes"]
        assert re.search(r'class="home-tile home-tile-danger"\s+href="/v2/devices\?list=Default"'
                         r' data-tile="devices"', html)
        assert "1 not answering: edge-a" in html
        # One read of the receipts for Recent changes and the Changes tile both.
        assert reads == [10 ** 6], reads
        # The fragment the tiles re-read when a reading they show moves: one read too.
        reach["value"] = None
        html = A.app.test_client().get("/v2/home-tiles").get_data(as_text=True)
        assert html.lstrip().startswith('<section id="home-tiles"')
        trigger = re.search(r'hx-trigger="([^"]+)"', html).group(1)
        assert {k.split()[0] for k in trigger.split(", ")} == {
            "nmas:reachability", "nmas:drift", "nmas:attention", "nmas:deploy_job",
            "nmas:rolled_back"}
        assert "not probed yet" in html and "1 not answering" not in html
        assert reads == [10 ** 6, 10 ** 6], reads
