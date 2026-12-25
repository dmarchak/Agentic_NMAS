"""The UX fork's step 5, slice 5d (C4452, docs/UX_FORK.md; board availability-strip): Home's
24 h availability strip, each device a row and each hour a cell, from the ring the reachability
reader carries in its own value (`reachability.ring`), drawn by modules/home_strip.py.

Held here: the ring counts each probe in its hour, carries across cycles and drops what is older
than 24 hours; a cell is red for an hour in which the device was not answering for about a
minute or more (C4503, C92's measured outages), amber for a missed probe or a shorter drop, its
length in its words, green only when every probe answered, and empty
for an hour nobody probed; IPv6 devices beside IPv4; at a 900-device fleet the strip draws at
most `STRIP_ROWS` rows, those with a red or amber hour first, and counts the rest; Home draws
each cell as the stored value says.
"""

import re

import pytest

from modules import home_strip as HS
from modules.readers import reachability as RE
from tests.fake_clock import patch_product_clock

#: An hour's start, so each test's hours are whole.
HOUR = 1_800_000_000 // 3600 * 3600
NOW = HOUR + 1800.0
NET = "Lab"


#: An hour nobody probed, as the ring reads it.
UNPROBED = {"n": 0, "missed": 0, "down": 0}


class TestTheRing:
    def test_each_probe_is_counted_in_its_hour(self):
        r = RE.ring(None, NOW, answered=True, answering=True)
        r = RE.ring(r, NOW + 5, answered=False, answering=True)
        r = RE.ring(r, NOW + 3600, answered=False, answering=False)
        assert r["hour"] == HOUR + 3600
        assert r["cells"].split()[-2:] == ["2.1.0", "1.1.1"]
        got = RE.hours_at(r, NOW + 3600)
        assert got[-2:] == [{"n": 2, "missed": 1, "down": 0}, {"n": 1, "missed": 1, "down": 1}]
        assert got[:-2] == [UNPROBED] * (RE.RING_HOURS - 2)

    def test_hours_older_than_the_ring_are_dropped(self):
        r = None
        for h in range(30):                            # one probe an hour for 30 hours
            r = RE.ring(r, NOW + h * 3600, answered=h != 3, answering=True)
        assert len(r["cells"].split()) == RE.RING_HOURS
        assert r["cells"].split() == ["1"] * RE.RING_HOURS, "hour 3's miss is past 24 hours"

    def test_a_ring_it_cannot_read_starts_again_never_raised_on(self):
        for junk in ({"hour": "x", "cells": "1 " * 24}, {"hour": HOUR, "cells": "1 2"},
                     {"hour": HOUR, "cells": "1.a.0 " * 24}, {"hour": HOUR, "cells": "-1 " * 24},
                     {"hour": HOUR + 7200, "cells": "1 " * 24}, {"hour": HOUR}, [1, 2], "x"):
            r = RE.ring(junk, NOW, True, True)
            assert r == {"hour": HOUR, "cells": " ".join(["0"] * 23 + ["1"])}, junk

    def test_a_ring_the_reader_stopped_writing_is_drawn_empty_for_the_hours_since(self):
        r = RE.ring(None, NOW, answered=False, answering=False)
        got = RE.hours_at(r, NOW + 3 * 3600)
        assert got[-4] == {"n": 1, "missed": 1, "down": 1}
        assert got[-3:] == [UNPROBED] * 3, "never carried into an hour nobody probed"
        assert RE.hours_at(r, NOW + 30 * 3600) == [UNPROBED] * RE.RING_HOURS
        assert RE.hours_at(None, NOW) == [{}] * RE.RING_HOURS

    def test_the_reader_carries_it_across_cycles_ipv4_and_ipv6(self):
        targets = [("192.0.2.11", "edge-a", NET), ("2001:db8::12", "edge-b", NET)]
        answers = {"192.0.2.11": True, "2001:db8::12": False}

        def cycle(previous, t):
            return RE.read(probe_fn=lambda ip: (answers[ip], RE.CLAIM_TCP), targets=targets,
                           previous=previous, clock=lambda: t)["devices"]
        saved = dict(RE.STATUS)
        try:
            prev = {}
            for i in range(4):                         # the fourth probe: past the threshold
                prev = cycle(prev, NOW + 5 * i)
        finally:
            RE.STATUS.clear()
            RE.STATUS.update(saved)
        assert RE.hours_at(prev["192.0.2.11"]["hours"], NOW)[-1] == {
            "n": 4, "missed": 0, "down": 0}
        assert RE.hours_at(prev["2001:db8::12"]["hours"], NOW)[-1] == {
            "n": 4, "missed": 4, "down": 2}

    def test_who_answers_alone_triggers_an_announcement_not_the_counts(self):
        """The ring moves every probe: the reader still announces on who answers, and its
        keepalive redraws the strip within a minute (`reachability.changed`)."""
        a = {"devices": {"192.0.2.1": {"answering": True,
                                       "hours": RE.ring(None, NOW, True, True)}}}
        b = {"devices": {"192.0.2.1": {"answering": True, "hours": RE.ring(
            a["devices"]["192.0.2.1"]["hours"], NOW + 5, False, True)}}}
        assert a["devices"]["192.0.2.1"]["hours"] != b["devices"]["192.0.2.1"]["hours"]
        assert not RE.changed(a, b)
        c = {"devices": {"192.0.2.1": dict(b["devices"]["192.0.2.1"], answering=False)}}
        assert RE.changed(b, c)


@pytest.mark.parametrize("bucket, want", [
    ({"n": 720, "missed": 0, "down": 0}, "ok"),
    ({"n": 720, "missed": 2, "down": 0}, "missed"),
    # C4503: a drop shorter than about a minute (C92: a real outage runs past 60 s) is amber.
    ({"n": 720, "missed": 9, "down": 7}, "missed"),
    ({"n": 720, "missed": 3, "down": 1}, "missed"),
    ({"n": 720, "missed": 13, "down": 11}, "missed"),
    ({"n": 720, "missed": 14, "down": 12}, "down"),
    ({"n": 0, "missed": 0, "down": 0}, ""),
    (None, ""),
])
def test_each_cell_s_state(bucket, want):
    assert RE.cell(bucket) == want


def test_a_cell_s_words_say_how_long_the_device_was_not_answering():
    """C4503: a red hour says its length; an amber hour with a short drop says the drop and
    that the device answered again, so a six-second drop never reads as an outage."""
    assert HS._cell_words("down", {"n": 720, "missed": 30, "down": 27}) == (
        "not answering for 27 of 720 probes (about 2 min)")
    assert HS._cell_words("missed", {"n": 720, "missed": 3, "down": 1}) == (
        "missed 3 of 720 probes; not answering for 1 of them (about 5 s), then answering again")
    assert HS._cell_words("missed", {"n": 720, "missed": 1, "down": 0}) == (
        "missed 1 of 720 probes, never past its miss threshold")


def _dev(ip, host, hours, lst=NET):
    return {"address": ip, "hostname": host, "list": lst, "answering": True, "hours": hours}


def _hours(**cells):
    """``h<ago>=state`` as the reader's ring: *ago* hours before the current one; an hour not
    named was not probed."""
    shape = {"ok": "720", "missed": "720.1.0", "down": "720.30.27"}
    tokens = ["0"] * RE.RING_HOURS
    for k, v in cells.items():
        tokens[RE.RING_HOURS - 1 - int(k[1:])] = shape[v]
    return {"hour": HOUR, "cells": " ".join(tokens)}


@pytest.fixture
def held(monkeypatch):
    state = {"devices": None, "reads": []}

    def cached(reader, list_name=""):
        assert reader == "reachability"
        state["reads"].append(reader)
        if state["devices"] is None:
            return None, None, "the reader has not stored a value yet"
        return ({"devices": state["devices"], "paths": state.get("paths") or {}},
                "2026-12-04T03:00:00Z", "")
    monkeypatch.setattr("modules.device_page._cached", cached)
    monkeypatch.setattr("modules.planned_state.read",
                        lambda list_name, now=None: {"holds": {}, "windows": [], "error": ""})
    return state


class TestTheStrip:
    def test_a_device_with_a_missed_or_down_hour_is_a_row_each_hour_a_cell_ipv4_and_ipv6(
            self, held):
        """C4456: a row is a device with a red or amber hour; one every hour of which answered
        is counted under the rows, not drawn (twelve quiet rows put Home's inbox below the
        first screen)."""
        held["devices"] = {
            "192.0.2.1": _dev("192.0.2.1", "edge-a", _hours(h0="ok", h1="ok")),
            "192.0.2.3": _dev("192.0.2.3", "edge-c", _hours(h0="ok", h2="missed")),
            "2001:db8::2": _dev("2001:db8::2", "edge-b", _hours(h0="ok", h5="down", h6="missed")),
            "2001:db8::9": _dev("2001:db8::9", "core-z", _hours(h0="down"), lst="Other"),
        }
        s = HS.strip(NET, NOW)
        assert s["state"] == "ok" and s["total"] == 3 and s["more"] == 1 and s["more_bad"] == 0
        assert [r["host"] for r in s["rows"]] == ["edge-b", "edge-c"], "the worst first"
        assert s["rows"][1]["address"] == "192.0.2.3" and s["rows"][1]["worst"] == "missed"
        b = s["rows"][0]
        assert b["address"] == "2001:db8::2" and b["worst"] == "down"
        states = [c["state"] for c in b["cells"]]
        assert len(states) == RE.RING_HOURS
        assert (states[-1], states[-6], states[-7], states[-8]) == ("ok", "down", "missed", "")
        assert b["cells"][-6]["ago"] == 5 and "not answering for 27 of 720" in b["cells"][-6]["words"]
        assert b["cells"][0]["words"] == "not probed", "never green for an hour nobody probed"

    def test_a_large_fleet_draws_its_bad_rows_at_most_twelve_and_counts_the_rest(self, held):
        held["devices"] = {f"2001:db8::{i:x}": _dev(f"2001:db8::{i:x}", f"edge-{i:03d}",
                                _hours(h0="down") if i in (500, 700) else
                                _hours(h3="missed") if i in (10, 20, 899) else _hours(h0="ok"))
                           for i in range(900)}
        s = HS.strip(NET, NOW)
        assert s["total"] == 900 and [r["host"] for r in s["rows"]] == [
            "edge-500", "edge-700", "edge-010", "edge-020", "edge-899"]
        assert s["more"] == 895 and s["more_bad"] == 0
        # Past the cap, the bad rows not drawn are counted as such.
        held["devices"] = {f"2001:db8::{i:x}": _dev(f"2001:db8::{i:x}", f"edge-{i:03d}",
                                _hours(h3="missed") if i < 20 else _hours(h0="ok"))
                           for i in range(900)}
        s = HS.strip(NET, NOW)
        assert len(s["rows"]) == HS.STRIP_ROWS and s["rows"][0]["host"] == "edge-000"
        assert s["more"] == 900 - HS.STRIP_ROWS and s["more_bad"] == 20 - HS.STRIP_ROWS

    def test_not_read_says_why(self, held):
        s = HS.strip(NET, NOW)
        assert s["state"] == "unread" and s["why"] == "the reader has not stored a value yet"


class TestOnHome:
    def test_home_draws_each_cell_as_the_stored_value_says(self, held, monkeypatch):
        import app as A
        held["devices"] = {
            "192.0.2.1": _dev("192.0.2.1", "edge-a", _hours(h0="ok", h2="missed"), lst="Default"),
            "2001:db8::2": _dev("2001:db8::2", "edge-b", _hours(h0="down"), lst="Default")}
        patch_product_clock(monkeypatch, now=lambda: NOW)
        html = A.app.test_client().get("/v2/home-tiles").get_data(as_text=True)
        strip = html[html.index('class="home-strip"'):]
        rows = re.findall(r'<li data-device="([^"]+)" data-worst="(\w+)">.*?'
                          r'<span class="home-strip-cells">(.*?)</span>', strip, re.S)
        assert [r[0] for r in rows] == ["edge-b", "edge-a"]
        for host, worst, cells in rows:
            drawn = re.findall(r'class="strip-cell strip-(\w+)"', cells)
            stored = next(d for d in held["devices"].values() if d["hostname"] == host)["hours"]
            want = [RE.cell(b) or "none" for b in RE.hours_at(stored, NOW)]
            assert drawn == want, host
            assert worst == ("down" if "down" in want else "missed"), host
        assert 'href="/v2/device/edge-a?list=Default"' in strip
        assert "missed 1 of 720 probes" in strip and "2 h ago" in strip
        # The held value read once by the tiles and once by the strip, never once per device
        # (enterprise scale: no per-device work per request).
        assert held["reads"] == ["reachability", "reachability"], held["reads"]

    def test_a_quiet_network_s_strip_is_one_line(self, held, monkeypatch):
        """C4456: every hour of every device answered (or went unprobed) draws no row, the key
        or the axis, only the line saying so and Devices, read from the held value."""
        import app as A
        held["devices"] = {
            "192.0.2.1": _dev("192.0.2.1", "edge-a", _hours(h0="ok", h1="ok"), lst="Default"),
            "2001:db8::2": _dev("2001:db8::2", "edge-b", _hours(h0="ok"), lst="Default")}
        patch_product_clock(monkeypatch, now=lambda: NOW)
        html = A.app.test_client().get("/v2/home-tiles").get_data(as_text=True)
        # The line is the held value's: two devices read once by the tiles and once by the
        # strip, and the strip's own answer has no row.
        assert held["reads"] == ["reachability", "reachability"], held["reads"]
        got = HS.strip("Default", NOW)
        assert got["rows"] == [] and got["total"] == 2 and got["more"] == 2, got
        strip = html[html.index('class="home-strip"'):html.index("</div>", html.index(
            'class="home-strip"'))]
        assert ("The last 24 hours: every hour of each of the 2 devices answered or was not "
                "probed") in strip, strip
        assert "<li" not in strip and "home-strip-key" not in strip and "home-strip-axis" not in strip
        assert 'href="/v2/devices?list=Default"' in strip, strip


def _ring(**tokens):
    """A ring from raw tokens, ``h<ago>="n.missed.down"``; an hour not named was not probed."""
    cells = ["0"] * RE.RING_HOURS
    for k, v in tokens.items():
        cells[RE.RING_HOURS - 1 - int(k[1:])] = v
    return {"hour": HOUR, "cells": " ".join(cells)}


class TestTheSharedPath:
    """C4503 (the operator, 2026-12-08: "the devices only missed 1 or 2 probes"): on 2026-12-07
    and 08 ten devices drew red for three 6-second drops, all ten in the same second, the path
    from Mercury to them and not each device. Held here: the reader rings, per network of two
    devices or more, the probes no device answered; each device's hour leaves them out, says
    them in its words, and the strip draws them in the path's own row; a device's Reachable
    tile and Monitoring's availability take them out the same way."""

    def test_the_reader_rings_the_probes_no_device_answered_per_network_ipv4_and_ipv6(self):
        targets = [("192.0.2.11", "edge-a", NET), ("2001:db8::12", "edge-b", NET),
                   ("192.0.2.13", "lone", "Other")]
        answers = {}
        saved = dict(RE.STATUS)
        try:
            prev, paths = {}, None
            for i, (a, b) in enumerate([(True, True), (False, False), (False, True),
                                        (False, False)]):
                answers.update({"192.0.2.11": a, "2001:db8::12": b, "192.0.2.13": False})
                got = RE.read(probe_fn=lambda ip: (answers[ip], RE.CLAIM_TCP), targets=targets,
                              previous=prev, clock=lambda t=NOW + 5 * i: t,
                              previous_paths=paths)
                prev, paths = got["devices"], got["paths"]
        finally:
            RE.STATUS.clear()
            RE.STATUS.update(saved)
        assert set(paths) == {NET}, "a network of one device cannot tell its path's drop"
        assert RE.hours_at(paths[NET], NOW)[-1] == {"n": 4, "missed": 2, "down": 0}
        # edge-a missed three in a row (past its threshold on the third); two were shared.
        assert RE.hours_at(prev["192.0.2.11"]["hours"], NOW, paths[NET])[-1] == {
            "n": 4, "missed": 1, "down": 1, "shared_missed": 2, "shared_down": 0}
        assert RE.hours_at(prev["2001:db8::12"]["hours"], NOW, paths[NET])[-1] == {
            "n": 4, "missed": 0, "down": 0, "shared_missed": 2, "shared_down": 0}
        assert RE.hours_at(prev["2001:db8::12"]["hours"], NOW)[-1] == {
            "n": 4, "missed": 2, "down": 0}, "without the path, the ring as recorded"

    @pytest.mark.parametrize("bucket, path, want", [
        # Every device the same drop: none of it the device's own.
        ({"n": 720, "missed": 7, "down": 5}, {"n": 720, "missed": 7, "down": 5},
         {"n": 720, "missed": 0, "down": 0, "shared_missed": 7, "shared_down": 5}),
        # The device's own outage, and two probes nobody answered.
        ({"n": 720, "missed": 30, "down": 27}, {"n": 720, "missed": 2, "down": 0},
         {"n": 720, "missed": 28, "down": 27, "shared_missed": 2, "shared_down": 0}),
        ({"n": 720, "missed": 1, "down": 0}, {"n": 720, "missed": 0, "down": 0},
         {"n": 720, "missed": 1, "down": 0}),
        # Added mid-hour: floored at none of its own, never below.
        ({"n": 300, "missed": 1, "down": 0}, {"n": 720, "missed": 3, "down": 0},
         {"n": 300, "missed": 0, "down": 0, "shared_missed": 1, "shared_down": 0}),
        ({}, {"n": 720, "missed": 3, "down": 0}, {}),
        ({"n": 720, "missed": 2, "down": 0}, None, {"n": 720, "missed": 2, "down": 0}),
    ])
    def test_a_device_s_own_hour_leaves_out_the_shared_probes(self, bucket, path, want):
        assert RE.own(bucket, path) == want

    def test_a_drop_every_device_shared_is_the_path_s_row_not_each_device_s(self, held):
        held["devices"] = {
            "192.0.2.1": _dev("192.0.2.1", "edge-a", _ring(h0="720", h2="720.7.5")),
            "2001:db8::2": _dev("2001:db8::2", "edge-b", _ring(h0="720", h2="720.9.5")),
            "192.0.2.3": _dev("192.0.2.3", "edge-c", _ring(h0="720", h2="720.7.5",
                                                            h5="720.30.27")),
        }
        held["paths"] = {NET: _ring(h0="720", h2="720.7.5")}
        s = HS.strip(NET, NOW)
        assert [r["host"] for r in s["rows"]] == ["edge-c", "edge-b"], (
            "edge-a's only misses were the path's")
        assert s["more"] == 1 and s["more_bad"] == 0
        c = s["rows"][0]["cells"]
        assert c[-6]["state"] == "down" and c[-3]["state"] == "ok"
        assert c[-3]["words"] == ("answered every probe but 7 of 720, and no device of this "
                                  "network answered them (the shared path's row)")
        b = s["rows"][1]["cells"][-3]
        assert b["state"] == "missed" and b["words"] == (
            "missed 2 of 720 probes, never past its miss threshold; 7 more probes went "
            "unanswered, but no device of this network answered them (the shared path's row)")
        p = s["path"]
        assert p["worst"] == "missed" and [x["state"] for x in p["cells"]][-3:] == [
            "missed", "", "ok"]
        assert p["cells"][-3]["words"] == (
            "no device answered Mercury for 7 of 720 probes (about 35 s), then they answered "
            "again: the path to them, not each device")

    def test_a_long_drop_every_device_shared_is_the_path_s_red(self, held):
        held["devices"] = {ip: _dev(ip, host, _ring(h1="720.40.38"))
                           for ip, host in (("192.0.2.1", "edge-a"), ("2001:db8::2", "edge-b"))}
        held["paths"] = {NET: _ring(h1="720.40.38")}
        s = HS.strip(NET, NOW)
        assert s["rows"] == [] and s["path"]["worst"] == "down"
        assert s["path"]["cells"][-2]["words"] == (
            "no device answered Mercury for 38 of 720 probes (about 3 min): the path to them, "
            "or every device at once")

    def test_no_path_row_when_some_device_answered_every_probe(self, held):
        held["devices"] = {"192.0.2.1": _dev("192.0.2.1", "edge-a", _ring(h0="720.1.0")),
                           "2001:db8::2": _dev("2001:db8::2", "edge-b", _ring(h0="720"))}
        held["paths"] = {NET: _ring(h0="720")}
        s = HS.strip(NET, NOW)
        assert s["path"] is None and [r["host"] for r in s["rows"]] == ["edge-a"]

    def test_home_draws_the_path_s_row_above_the_devices(self, held, monkeypatch):
        import app as A
        held["devices"] = {
            "192.0.2.1": _dev("192.0.2.1", "edge-a", _ring(h0="720", h2="720.7.5"),
                              lst="Default"),
            "2001:db8::2": _dev("2001:db8::2", "edge-b", _ring(h0="720", h2="720.7.5"),
                                lst="Default")}
        held["paths"] = {"Default": _ring(h0="720", h2="720.7.5")}
        patch_product_clock(monkeypatch, now=lambda: NOW)
        html = A.app.test_client().get("/v2/home-tiles").get_data(as_text=True)
        strip = html[html.index('class="home-strip"'):]
        strip = strip[:strip.index("</div>")]
        assert ("The last 24 hours of the shared path; no device missed a probe on its own"
                in strip), strip
        row = re.search(r'<li data-path="shared" data-worst="missed">.*?</li>', strip, re.S)
        assert row and ">Shared path</span>" in row.group(0), strip
        drawn = re.findall(r'class="strip-cell strip-(\w+)"', row.group(0))
        want = [RE.cell(b) or "none" for b in RE.hours_at(held["paths"]["Default"], NOW)]
        assert drawn == want and want[-3:] == ["missed", "none", "ok"]
        assert "no device answered Mercury for 7 of 720 probes" in row.group(0)
        devices = re.findall(r'<li data-device="([^"]+)"', strip)
        assert devices == [r["host"] for r in HS.strip("Default", NOW)["rows"]] == [], (
            "neither device's own hour missed a probe")

    @pytest.mark.parametrize("ip", ["192.0.2.21", "2001:db8::21"])
    def test_a_device_s_reachable_tile_leaves_them_out_too(self, held, ip):
        from modules import device_health as DH
        held["devices"] = {ip: _dev(ip, "edge-a", _ring(h0="720", h2="720.7.5"))}
        held["paths"] = {NET: _ring(h0="720", h2="720.7.5")}
        tiles = DH.tiles({"hostname": "edge-a", "ip": ip}, {"state": "ok"}, {}, [], {}, NOW)
        t = next(x for x in tiles if x["key"] == "reachable")
        assert t["worst"] == "ok" and t["cells"][-3]["state"] == "ok"
        assert "the shared path's row" in t["cells"][-3]["words"]

    def test_monitoring_s_availability_leaves_them_out_and_says_them(self):
        from modules import monitoring_overview as MO
        reach = {"devices": {
            "192.0.2.1": _dev("192.0.2.1", "edge-a", _ring(h0="720", h2="720.7.5")),
            "2001:db8::2": _dev("2001:db8::2", "edge-b", _ring(h0="720", h2="720.9.5"))},
            "paths": {NET: _ring(h0="720", h2="720.7.5")}}
        a = MO.availability(NET, "24h", NOW, reach)
        assert a["payload"]["series"][0]["values"][-3] == 50.0, "edge-b missed 2 of its own"
        assert a["words"].endswith(" · no device answered some probes in 1 hour: the shared "
                                   "path's, not each device's"), a["words"]
        assert "shared path" not in MO.availability(NET, "1h", NOW, reach)["words"], (
            "the hour drawn had no shared probe")
