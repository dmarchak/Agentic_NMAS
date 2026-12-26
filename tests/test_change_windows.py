"""C1317 (the operator, 2026-10-18): no-change windows are the installation's setting, none by
default, and nothing in the product names one.

- the setting's default is none, and with none set no instant is held;
- a configured window is ``[start, end)`` in UTC; one that starts after its end wraps past
  midnight; a start equal to its end holds nothing and says so;
- the schema refuses any shape but ``{start, end, reason}`` as HH:MM, through the one write
  path; an entry put in the file by hand that is not that shape holds nothing and is logged;
- Credentials › Profiles names each window set, and nothing when none is;
- no product module, route or template names the lab's window (the value the constant held),
  by a scan with a floor and a planted case.

The rotation's own use of a window (refused, stopped, the timer idle) is
tests/test_scheduled_rotation.py's "no-change windows" section.
"""

import calendar
import os
import re
import time

import pytest

from modules import change_windows as CW

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _at(hhmm: str) -> float:
    return calendar.timegm(time.strptime(f"2026-10-12T{hhmm}Z", "%Y-%m-%dT%H:%M:%SZ"))


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.config.USER_SETTINGS_FILE", str(tmp_path / "user_settings.json"))
    return tmp_path


def _set(*windows):
    from modules.settings_schema import write_settings
    return write_settings({"no_change_windows": list(windows)})


class TestNoneByDefault:
    def test_the_default_is_none(self, data):
        from modules.settings_schema import DEFAULTS, get_setting
        assert DEFAULTS["no_change_windows"] == [] and get_setting("no_change_windows") == []
        assert CW.windows() == []

    @pytest.mark.parametrize("at", ["00:00:00", "08:30:00", "08:45:00", "12:00:00", "23:59:59"])
    def test_with_none_set_no_instant_is_held(self, data, at):
        assert CW.holding(_at(at)) is None


class TestAConfiguredWindow:
    @pytest.mark.parametrize("at,held", [("21:59:59", False), ("22:00:00", True),
                                         ("22:59:59", True), ("23:00:00", False)])
    def test_start_inclusive_end_exclusive(self, data, at, held):
        assert _set({"start": "22:00", "end": "23:00", "reason": "a freeze"})["ok"]
        assert (CW.holding(_at(at)) is not None) is held

    @pytest.mark.parametrize("at,held", [("22:59:59", False), ("23:30:00", True),
                                         ("00:00:00", True), ("00:59:59", True),
                                         ("01:00:00", False)])
    def test_a_start_after_its_end_wraps_past_midnight(self, data, at, held):
        assert _set({"start": "23:30", "end": "01:00"})["ok"]
        assert (CW.holding(_at(at)) is not None) is held

    def test_a_start_equal_to_its_end_holds_nothing_and_says_so(self, data):
        assert _set({"start": "05:00", "end": "05:00"})["ok"]
        assert CW.holding(_at("05:00:00")) is None
        assert "which holds nothing" in CW.words(CW.windows()[0])

    def test_the_first_window_covering_now_is_named(self, data):
        assert _set({"start": "01:00", "end": "02:00", "reason": "one"},
                    {"start": "10:00", "end": "11:00", "reason": "two"})["ok"]
        got = CW.holding(_at("10:15:00"))
        assert got == {"start": "10:00", "end": "11:00", "reason": "two"}
        # By its span's instants, which a screen draws in its viewer's zone (C3290).
        assert CW.words(got, _at("10:15:00")) == ("the daily no-change window "
                                                  "2026-10-12T10:00:00Z to 2026-10-12T11:00:00Z "
                                                  "(two)")
        assert CW.words({"start": "10:00", "end": "11:00", "reason": ""}, _at("10:15:00")) == \
            "the daily no-change window 2026-10-12T10:00:00Z to 2026-10-12T11:00:00Z"

    def test_its_words_name_the_span_holding_now_or_the_next(self, data):
        """A window past midnight, asked after midnight, is the span that began the day
        before; asked after it ended, the next one (C3290: its instants, not its HH:MM)."""
        w = {"start": "22:00", "end": "02:00", "reason": ""}
        assert CW.occurrence(w, _at("01:00:00")) == (_at("00:00:00") - 7200,
                                                     _at("02:00:00"))
        assert CW.occurrence(w, _at("03:00:00")) == (_at("22:00:00"), _at("22:00:00") + 14400)
        assert CW.words(w, _at("03:00:00")) == ("the daily no-change window "
                                                "2026-10-12T22:00:00Z to 2026-10-13T02:00:00Z")


def _utc(stamp: str) -> float:
    return calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ"))


class TestAWindowInItsZone:
    """C2614: a window kept in local time (a backup scheduled in a hypervisor's zone) names its
    IANA zone and holds the same local span in both seasons, where a UTC window moves an hour
    against it twice a year."""

    W = {"start": "02:30", "end": "03:30", "reason": "a backup", "zone": "America/Denver"}

    @pytest.mark.parametrize("at,held", [
        ("2026-07-15T08:29:59Z", False), ("2026-07-15T08:30:00Z", True),    # MDT, UTC-6
        ("2026-07-15T09:29:59Z", True), ("2026-07-15T09:30:00Z", False),
        ("2026-12-15T08:45:00Z", False), ("2026-12-15T09:30:00Z", True),    # MST, UTC-7
        ("2026-12-15T10:29:59Z", True), ("2026-12-15T10:30:00Z", False)])
    def test_it_holds_its_local_span_in_both_seasons(self, data, at, held):
        assert _set(self.W)["ok"]
        assert CW.windows() == [self.W]
        assert (CW.holding(_utc(at)) is not None) is held

    @pytest.mark.parametrize("at,span", [
        ("2026-07-15T08:45:00Z", ("2026-07-15T08:30:00Z", "2026-07-15T09:30:00Z")),
        ("2026-12-15T07:00:00Z", ("2026-12-15T09:30:00Z", "2026-12-15T10:30:00Z"))])
    def test_its_span_is_the_local_one_holding_now_or_the_next(self, data, at, span):
        assert CW.occurrence(self.W, _utc(at)) == (_utc(span[0]), _utc(span[1]))
        assert CW.words(self.W, _utc(at)) == (f"the daily no-change window {span[0]} to "
                                              f"{span[1]} (a backup)")

    def test_a_wrapping_window_crosses_the_local_midnight(self, data):
        w = {"start": "23:00", "end": "01:00", "reason": "", "zone": "Europe/Paris"}   # CET
        assert CW.covers(w, _utc("2026-12-15T23:30:00Z"))       # 00:30 local
        assert not CW.covers(w, _utc("2026-12-16T00:00:00Z"))   # 01:00 local
        assert CW.occurrence(w, _utc("2026-12-15T23:30:00Z")) == (
            _utc("2026-12-15T22:00:00Z"), _utc("2026-12-16T00:00:00Z"))

    def test_a_zone_this_host_cannot_load_holds_nothing_and_is_logged(self, data):
        import json
        import logging
        with open(data / "user_settings.json", "w", encoding="utf-8") as fh:
            json.dump({"no_change_windows": [dict(self.W, zone="Mars/Olympus_Mons")]}, fh)
        said = []
        heard = logging.Handler()
        heard.emit = lambda record: said.append(record.getMessage())
        logging.getLogger(CW.__name__).addHandler(heard)
        try:
            assert CW.windows() == []
        finally:
            logging.getLogger(CW.__name__).removeHandler(heard)
        assert any("holds nothing" in s for s in said), said

    def test_a_window_without_a_zone_is_utc_as_before(self, data):
        w = {"start": "08:30", "end": "09:30", "reason": ""}
        assert _set(w)["ok"] and CW.windows() == [w]
        assert CW.covers(w, _utc("2026-12-15T08:45:00Z"))
        assert "zone" not in CW.windows()[0]


class TestTheShapeIsHeld:
    @pytest.mark.parametrize("bad", [{"start": "8:30", "end": "09:10"},
                                     {"start": "24:00", "end": "01:00"},
                                     {"start": "08:60", "end": "09:10"},
                                     {"start": "08:30"},
                                     {"start": "08:30", "end": "09:10", "days": "mon"},
                                     "08:30-09:10"])
    def test_the_write_path_refuses_any_other_shape(self, data, bad):
        from modules.settings_schema import get_setting
        got = _set(bad)
        assert got["ok"] is False and "no_change_windows" in (got.get("error") or ""), got
        assert get_setting("no_change_windows") == [], "a refused write stores nothing"

    def test_one_put_in_the_file_by_hand_holds_nothing_and_is_logged(self, data, caplog):
        import json
        with open(data / "user_settings.json", "w", encoding="utf-8") as fh:
            json.dump({"no_change_windows": [{"start": "8:30", "end": "09:10"},
                                             {"start": "10:00", "end": "11:00"}]}, fh)
        assert CW.windows() == [{"start": "10:00", "end": "11:00", "reason": ""}]
        assert CW.holding(_at("08:45:00")) is None
        assert any("holds nothing" in r.getMessage() for r in caplog.records)


class TestTheProfilesPageNamesThem:
    """The page's data; the page drawing it is test_scheduled_rotation's
    `test_the_profiles_page_names_each_window_set`."""

    def test_each_window_set_is_named_and_none_when_none(self, data, monkeypatch):
        from modules.nsot import scheduled_rotation as SR
        monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: [])
        assert SR.page_view(_at("12:00:00"))["no_change_set"] == []
        assert _set({"start": "22:00", "end": "23:00", "reason": "a freeze"})["ok"]
        view = SR.page_view(_at("12:00:00"))
        assert view["no_change_set"] == ["the daily no-change window 2026-10-12T22:00:00Z to "
                                         "2026-10-12T23:00:00Z (a freeze)"]
        assert view["no_change"] == ""
        assert SR.page_view(_at("22:30:00"))["no_change"] == view["no_change_set"][0]


class TestNothingInTheProductNamesTheLabsWindow:
    """The lab's nightly backup window, the value the constant held, in the product's code
    and screens: modules, routes, templates, app.py. The lab's tooling (scripts/, lab/) and
    the docs may name it; the product reads the installation's setting."""

    LABS = re.compile(r"\b08:30\b|\b09:10\b|\(\s*\(\s*8\s*,\s*30\s*\)|BACKUP_WINDOW|"
                      r"in_backup_window")
    DIRS = ("modules", "routes", "templates")

    def _files(self, root):
        from tests import source_index
        return source_index.tracked("app.py", *self.DIRS, suffix=(".py", ".html", ".js"),
                                    root=root)

    def _hits(self, root):
        hits = []
        for path in self._files(root):
            with open(path, encoding="utf-8", errors="replace") as fh:
                hits += [f"{os.path.relpath(path, root)}:{i}" for i, line in enumerate(fh, 1)
                         if self.LABS.search(line)]
        return hits

    def test_the_population_is_the_product(self):
        assert len(self._files(ROOT)) > 300, "floor: the product's files were scanned"

    def test_none_names_it(self):
        assert self._hits(ROOT) == []

    def test_a_planted_one_is_found(self, tmp_path):
        from tests import source_index
        (tmp_path / "modules").mkdir()
        (tmp_path / "modules" / "planted.py").write_text(
            "WINDOW = ((8, 30), (9, 10))\nSAID = 'no run in 08:30 to 09:10 UTC'\n"
            "CLEAN = '18:30'\n", encoding="utf-8")
        source_index.track_all(tmp_path)
        assert self._hits(str(tmp_path)) == ["modules/planted.py:1", "modules/planted.py:2"]
