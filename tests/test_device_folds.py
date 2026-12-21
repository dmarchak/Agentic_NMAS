"""A device's Performance checks held by the device-folds reader (C3166): the tab asks Grafana
nothing as it draws, and draws the checks the reader holds, with when they were read.

The checks themselves (the device variable's listing, `device_page.device_variable_state`, and
the panels that do not apply, `device_page.fold_panels`) are tests/test_device_v2.py's,
tests/test_telemetry_fold.py's and tests/test_empty_panel_words.py's; here, that the reader
asks them for every device through the one code path (`device_page.fold_parts`), that a load
reads what it holds, and that nothing held is said, never drawn as "no fold".
"""

import re

import pytest

from tests.test_device_v2 import _get, _unstore, hold_checks, lab  # noqa: F401 (the fixture)


def _asked(fake) -> int:
    return len(fake.queries) + len(fake.gets)


class TestTheTab:
    def test_a_load_asks_grafana_nothing_and_draws_the_held_checks(self, lab):  # noqa: F811
        """r9 is not among the values the device variable lists (the lab's Grafana lists r1
        and r3): the reader's check says so, and the tab draws its warning from what it holds,
        asking Grafana nothing."""
        before = _asked(lab["fake"])
        r, html = _get(lab, "/v2/device/r9/monitoring")
        assert r.status_code == 200
        assert _asked(lab["fake"]) == before, (lab["fake"].queries[-3:], lab["fake"].gets[-3:])
        assert "Prometheus holds no series for r9" in html
        assert 'data-checks="unread"' not in html

    def test_nothing_held_draws_every_panel_and_says_so(self, lab):  # noqa: F811
        """Before the reader's first read: no variable warning and no fold, every panel drawn
        and the line saying the checks are not read yet, never "nothing folds"; Grafana is
        not asked for them."""
        _unstore("device-folds")
        before = _asked(lab["fake"])
        _r, html = _get(lab, "/v2/device/r9/monitoring")
        assert _asked(lab["fake"]) == before
        assert "Prometheus holds no series for r9" not in html
        assert re.search(r'<p class="limits" data-checks="unread">Which panels apply to r9 is '
                         r"not checked yet: the device-folds reader has not read r9 yet\. Every "
                         r"panel is drawn\.</p>", html), html[html.find("limits"):][:400]
        assert "data-folded" not in html

    def test_a_held_fold_is_drawn_with_when_it_was_checked(self, lab):  # noqa: F811
        """A panel the reader holds as not applying to r3 is folded under the one line, whose
        hover says when the checks were made; the panel leaves the grid."""
        from modules import device_page
        from modules.nsot import listref
        from tests.test_device_v2 import FILTERING_FIXTURE, _store
        dev = {"hostname": "r3", "ip": "10.255.1.13"}
        drawn = device_page.monitoring(dev, "Lab", held={"parts": None, "at": "",
                                                         "why": "not read"})["drawn"]
        panel = drawn[0]
        fold = {"id": panel["id"], "title": panel.get("title") or "", "short": "not streamed",
                "kind": "no_source", "detail": "d", "basis": "b",
                "words": "r3 doesn't stream model-driven telemetry.", "hover": ""}
        _store("device-folds", {"networks": {listref.network_id("Lab"): {
            "devices": {"r3": {"parts": {FILTERING_FIXTURE: {
                "variable_state": {"state": "listed"}, "folds": [fold],
                "streams": [False, "r3 doesn't stream"]}},
                "at": "2026-12-21T07:00:00Z", "error": ""}},
            "at": "2026-12-21T07:00:00Z", "error": ""}}})
        before = _asked(lab["fake"])
        _r, html = _get(lab, "/v2/device/r3/monitoring")
        assert _asked(lab["fake"]) == before, "the held fold is drawn, never asked again"
        assert re.search(r'<summary title="Checked against Grafana 2026-12-21T07:00:00Z">',
                         html), html[html.find("folded-panels"):][:300]
        assert f'data-folded="{panel["id"]}"' in html

    def test_the_checks_move_when_the_reader_reads_again(self, lab):  # noqa: F811
        """Grafana's variable comes to list r9: the tab draws the held warning until the reader
        reads again, then none."""
        from modules import device_page
        from modules.nsot import listref
        lab["fake"].label_values = ["r1", "r3", "r9"]
        before = _asked(lab["fake"])
        _r, html = _get(lab, "/v2/device/r9/monitoring")
        assert _asked(lab["fake"]) == before, "a load asks Grafana nothing"
        assert "Prometheus holds no series for r9" in html, "the held check, until read again"
        hold_checks()
        assert _asked(lab["fake"]) > before, "the reader asked Grafana again"
        (got,) = device_page.held_checks(listref.resolve("Lab"), {"hostname": "r9"})[
            "parts"].values()
        assert got["variable_state"]["state"] == "listed", got["variable_state"]
        _r, html = _get(lab, "/v2/device/r9/monitoring")
        assert "Prometheus holds no series for r9" not in html


class TestTheReader:
    def test_each_device_is_read_through_fold_parts(self, lab):  # noqa: F811
        from modules.readers import device_folds
        asked = []

        def parts(ref, dev):
            asked.append((ref.name, dev["hostname"]))
            return {"uid-1": {"variable_state": {"state": "listed"}, "folds": [],
                              "streams": [True, "it streams"]}}
        got = device_folds.read(previous={}, population=lambda: ["Lab"], parts=parts)
        (net,) = got["networks"].values()
        assert sorted(asked) == [("Lab", "r3"), ("Lab", "r9")]
        assert set(net["devices"]) == {"r3", "r9"} and net["error"] == ""
        assert net["devices"]["r3"]["parts"]["uid-1"]["variable_state"] == {"state": "listed"}

    def test_a_failed_device_keeps_its_last_checks_with_why(self, lab):  # noqa: F811
        from modules.readers import device_folds

        def good(ref, dev):
            return {"uid-1": {"variable_state": {"state": "listed"}, "folds": [],
                              "streams": [None, ""]}}

        def bad(ref, dev):
            if dev["hostname"] == "r3":
                raise RuntimeError("Grafana answered 502")
            return good(ref, dev)
        first = device_folds.read(previous={}, population=lambda: ["Lab"], parts=good)
        second = device_folds.read(previous=first, population=lambda: ["Lab"], parts=bad)
        (net,) = second["networks"].values()
        r3 = net["devices"]["r3"]
        assert r3["parts"] == {"uid-1": {"variable_state": {"state": "listed"}, "folds": [],
                                         "streams": [None, ""]}}
        assert r3["error"] == "Grafana answered 502"
        assert net["devices"]["r9"]["error"] == ""

    def test_every_network_failing_is_the_read_failing(self, lab):  # noqa: F811
        from modules.readers import device_folds

        def broken(ref):
            raise OSError("the inventory is unreadable")
        with pytest.raises(RuntimeError, match="no network's devices could be read"):
            device_folds.read(previous={}, population=lambda: ["Lab"], devices=broken)

    def test_a_network_with_no_dashboards_read_holds_no_checks(self, lab):  # noqa: F811
        """No dashboard list stored yet: nothing is asked, and nothing is held for a device
        (the tab then says its dashboards are not read yet, its own state)."""
        from modules import device_page
        from modules.nsot import listref
        _unstore("grafana-dashboards")
        before = _asked(lab["fake"])
        got = device_page.fold_parts(listref.resolve("Lab"), {"hostname": "r3"})
        assert got == {} and _asked(lab["fake"]) == before

    def test_a_moved_check_is_announced_and_a_new_read_time_is_not(self):
        """The tab redraws on `dashboards` when a device's checks or error move, a device comes
        or goes, or a network's error moves; a read finding the same checks later is quiet."""
        from modules.readers import device_folds

        def value(parts, at="2026-12-21T07:00:00Z", error=""):
            return {"networks": {"n1": {"at": at, "error": "", "devices": {
                "r3": {"parts": parts, "at": at, "error": error}}}}}
        same = {"uid": {"folds": [], "variable_state": {"state": "listed"}}}
        assert not device_folds._moved(value(same), value(same, at="2026-12-21T07:05:00Z"))
        moved = {"uid": {"folds": [{"id": 3}], "variable_state": {"state": "listed"}}}
        assert device_folds._moved(value(same), value(moved))
        assert device_folds._moved(value(same), value(same, error="Grafana timed out"))
        assert device_folds._moved(value(same), {"networks": {"n1": {"devices": {}}}})
