"""Activity's bars (the UX fork's step 12b, C4452; board activity-days,
docs/boards/activity-days.html), on History's real repository (tests/test_history_v2's `repo`,
built by the real save path):
- the reader counts THE timeline's rows by hour over 14 days, every kind, device and person, a
  row's failure by the one rule that draws its badge red (`history_sources.failed`); a count
  cut short, or a store unreadable, is held as such;
- the page adds the hours into the viewer's days, oldest first, today last, and draws a bar per
  day with its words, each opening the list at the end of its day with the filters kept;
- with nothing held the bars say they have not been counted yet; a network not counted, or
  held as an error, says so, never as empty bars.
"""

import datetime as dt
import re
from zoneinfo import ZoneInfo

import pytest

from modules import history_sources as HS
from modules.readers import activity_days as AD
from tests.test_golden_repo import lab  # noqa: F401  (the fixture)
from tests.test_history_v2 import _ref, client, repo  # noqa: F401  (the fixtures)

NOW = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc).timestamp()
DENVER = ZoneInfo("America/Denver")


@pytest.fixture(autouse=True)
def _ids(monkeypatch):
    """The networks these tests name (Lab, Gone) are not registered here: each one's id is
    its lower case, `listref.network_id`'s rule for a plain name."""
    monkeypatch.setattr("modules.nsot.listref.network_id", lambda name: str(name).lower())


def _at(text):
    return dt.datetime.fromisoformat(text).timestamp()


def _ev(at, kind, outcome="", marks=None):
    return {"at": dt.datetime.fromtimestamp(_at(at), dt.timezone.utc).isoformat(), "kind": kind,
            "outcome": outcome, "marks": marks or []}


class TestTheCount:
    def test_each_hour_counts_its_rows_and_the_ones_that_went_wrong(self):
        h = {"events": [_ev("2026-12-05T05:10:00+00:00", "receipt", "deployed"),
                        _ev("2026-12-05T05:50:00+00:00", "receipt", "rolled_back"),
                        _ev("2026-12-04T22:00:00+00:00", "restart", "crash"),
                        _ev("2026-12-04T22:30:00+00:00", "persist", marks=["stopped"]),
                        _ev("2026-12-04T23:00:00+00:00", "golden"),
                        _ev("2026-12-06T01:00:00+00:00", "golden")],   # after now: not held
             "more": False, "unreached": [], "errors": []}
        got = AD.count(h, NOW)
        five = str(int(_at("2026-12-05T05:00:00+00:00")))
        ten = str(int(_at("2026-12-04T22:00:00+00:00")))
        eleven = str(int(_at("2026-12-04T23:00:00+00:00")))
        assert got["hours"] == {five: [2, 1], ten: [2, 2], eleven: [1, 0]}
        assert got["complete"] is True and got["errors"] == []

    def test_a_cut_read_or_an_unreached_store_is_not_complete(self):
        assert AD.count({"events": [], "more": True}, NOW)["complete"] is False
        assert AD.count({"events": [], "unreached": ["the restarts record"]},
                        NOW)["complete"] is False
        got = AD.count({"events": [], "errors": ["The receipts could not be read"]}, NOW)
        assert got["errors"] == ["The receipts could not be read"]

    def test_the_rule_is_the_rows_own(self):
        """A row's badge is red by `history_sources.failed`, the template's one call
        (`row_failed`): a deployed receipt is not, a rolled-back one is."""
        assert not HS.failed({"kind": "receipt", "outcome": "deployed"})
        assert HS.failed({"kind": "receipt", "outcome": "rolled_back"})
        assert HS.failed({"kind": "heal", "outcome": "interrupted"})
        assert not HS.failed({"kind": "golden"})


class TestTheRead:
    def test_the_reader_counts_the_timelines_rows_over_14_days(self, repo, monkeypatch):
        monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _ref(repo))
        monkeypatch.setattr("modules.device.load_saved_devices",
                            lambda *a, **k: [{"hostname": "r2"}, {"hostname": "s4"}])
        got = AD.read(lists=["Lab"])
        held = got["lists"]["lab"]
        assert "error" not in held and held["complete"] is True, held
        # The same rows History draws over its own 14 days, by a second path: the page's rows.
        rows = HS.timeline(_ref(repo), since_days="14", limit=HS.MAX_LIMIT,
                           members=["r2", "s4"])["events"]
        assert sum(n for n, _b in held["hours"].values()) == len(rows) >= 3
        assert got["days"] == 14

    def test_a_network_that_cannot_be_counted_is_its_error(self, monkeypatch):
        def broken(name):
            raise OSError("no such repository")
        monkeypatch.setattr("modules.nsot.listref.resolve", broken)
        got = AD.read(lists=["Gone"])
        assert got["lists"]["gone"] == {"error": "OSError: no such repository"}


class TestTheDays:
    def test_hours_add_into_the_viewers_days_oldest_first(self):
        five = str(int(_at("2026-12-05T05:00:00+00:00")))   # Dec 4, 22:00 in Denver
        old = str(int(_at("2026-11-20T12:00:00+00:00")))    # before the first day
        value = {"lists": {"lab": {"hours": {five: [3, 1], old: [9, 9]}, "complete": True,
                                   "errors": []}}}
        denver = AD.days(value, "Lab", DENVER, now=NOW)
        assert [b["day"] for b in denver["bars"]][0] == "2026-11-22"
        assert denver["bars"][-1]["day"] == "2026-12-05" and len(denver["bars"]) == 14
        assert next(b for b in denver["bars"] if b["day"] == "2026-12-04") == \
            {"day": "2026-12-04", "records": 3, "failed": 1}
        assert sum(b["records"] for b in denver["bars"]) == 3 and denver["top"] == 3
        utc = AD.days(value, "Lab", dt.timezone.utc, now=NOW)
        assert next(b for b in utc["bars"] if b["day"] == "2026-12-05")["records"] == 3

    def test_a_network_not_counted_or_held_as_an_error_says_so(self):
        assert AD.days({"lists": {}}, "Lab", DENVER, now=NOW)["error"] == \
            "this network was not in the last count"
        assert AD.days(None, "Lab", DENVER, now=NOW)["bars"] == []
        got = AD.days({"lists": {"lab": {"error": "OSError: x"}}}, "Lab", DENVER, now=NOW)
        assert got["error"] == "OSError: x" and got["bars"] == []


def _held(monkeypatch, value):
    """*value* held as the reader's; returns the timeline reads the page then makes, each its
    keyword arguments, so a test can hold that the page never counts by itself."""
    def cached(reader, list_name=""):
        if reader == AD.NAME and value is not None:
            return value, "2026-12-05T11:58:00Z", ""
        return None, None, "the reader has not stored a value yet"
    monkeypatch.setattr("modules.device_page._cached", cached)
    reads, real = [], HS.timeline

    def timeline(ref, **kw):
        reads.append(kw)
        return real(ref, **kw)
    monkeypatch.setattr(HS, "timeline", timeline)
    return reads


def _never_counted(reads):
    """The page read its list (the newest page) and never the reader's 14-day count."""
    return reads and not [r for r in reads if r.get("limit") == HS.MAX_LIMIT
                          or r.get("since_days") == str(AD.DAYS)]


def _bars(html):
    return re.findall(r'<a class="act-bar( on)?" role="listitem" data-day="([^"]+)" '
                      r'href="([^"]+)" title="([^"]+)"', html)


class TestThePage:
    def test_a_bar_per_day_each_opening_the_list_at_its_day(self, client, monkeypatch):
        now = dt.datetime.now(dt.timezone.utc)
        hour = str(int(now.timestamp() // 3600 * 3600))
        reads = _held(monkeypatch, {"lists": {"lab": {"hours": {hour: [4, 1]},
                                                      "complete": True, "errors": []}}})
        html = client.get("/v2/history?since=&device=r2").get_data(as_text=True)
        assert "<h1>Activity " in html and "<title>Activity · " in html
        bars = _bars(html)
        assert len(bars) == 14, bars
        today = bars[-1]
        assert today[3].endswith(": 4 records, 1 went wrong"), today
        assert "on=" + today[1] in today[2] and "device=r2" in today[2], today
        assert '<span class="act-day">Today</span>' in html
        assert re.search(r'data-act-total>4 records, 1 went wrong<', html)
        assert html.count('class="act-bad"') == 1 and "counted <time" in html
        # Pressed: the list starts at the end of that day, and that bar is marked.
        marked = client.get(f"/v2/history?since=&on={today[1]}").get_data(as_text=True)
        on = [b for b in _bars(marked) if b[0]]
        assert [b[1] for b in on] == [today[1]] and 'aria-current="date"' in marked
        assert f"on or before {today[1]}" in marked
        assert _never_counted(reads), reads

    def test_a_cut_count_says_at_least(self, client, monkeypatch):
        reads = _held(monkeypatch, {"lists": {"lab": {"hours": {}, "complete": False,
                                                      "errors": ["The receipts could not be "
                                                                 "read"]}}})
        html = client.get("/v2/history?since=").get_data(as_text=True)
        assert "data-act-total>at least 0 records<" in html
        assert "each bar is at least its height" in html
        assert "The receipts could not be read: the bars below lack it" in html
        assert _never_counted(reads), reads

    @pytest.mark.parametrize("value, words", [
        (None, "The last 14 days have not been read yet"),
        ({"lists": {}}, "The last 14 days could not be counted: this network was not in the "
                        "last count."),
    ])
    def test_nothing_held_is_said_never_drawn_as_empty_bars(self, client, monkeypatch, value,
                                                             words):
        reads = _held(monkeypatch, value)
        html = client.get("/v2/history?since=").get_data(as_text=True)
        assert words in html and not _bars(html)
        assert _never_counted(reads), "nothing held: the page still never counts by itself"


class TestTheRowsBadge:
    def test_a_row_gone_wrong_is_red_by_the_same_rule_the_bars_count(self):
        """The row's kind badge calls the one rule (`row_failed`, `history_sources.failed`):
        a rolled-back receipt and a stopped persist are red, a deployed receipt is not, so a
        day's red foot and its red rows never disagree."""
        import app as A

        rows = {"rolled": HS._event(NOW, "receipt", "Deploy · 4 lines", ["r6"],
                                    outcome="rolled_back"),
                "stopped": HS._event(NOW, "persist", "Save running config", ["r2"],
                                     marks=["stopped"]),
                "deployed": HS._event(NOW, "receipt", "Deploy · 2 lines", ["r2"],
                                      outcome="deployed")}
        drawn = {}
        with A.app.test_request_context("/v2/history"):
            macro = A.app.jinja_env.get_template("v2/_timeline.html").module.timeline_row
            for name, e in rows.items():
                e.update(id=name, who_short="", devices_words=", ".join(e["devices"]))
                html = str(macro(e))
                drawn[name] = re.search(r'class="hist-kind"><span class="badge badge-(\w+)"',
                                        html).group(1)
        assert {n: HS.failed(e) for n, e in rows.items()} == \
            {"rolled": True, "stopped": True, "deployed": False}
        assert drawn == {"rolled": "danger", "stopped": "danger", "deployed": "ok"}, drawn


class TestAnUpdateRow:
    def test_c901_an_update_that_worked_is_never_red_and_one_that_failed_is(self):
        """C901 (the operator's walk W1): the "update" badge was red on a successful update,
        the sitting's only red row, because an update's success is recorded as "updated" and
        only "confirmed", "done" and "ok" counted. Each outcome the updater and the Update
        page's wait record, judged by the one rule the badge and the bars share."""
        from modules import update_op

        worked = ("updated", "running", "waiting", "requested", "stopped", "superseded",
                  "not_on_main")
        went_wrong = ("updated_partly", "rolled_back", "rollback_failed", "not_ready",
                      "failed", "refused", "gave_up", "ci_failed")
        assert set(worked + went_wrong) >= set(update_op.OUTCOME_WORDS), \
            "an outcome the updater records is judged by neither list"
        assert {o: HS.failed({"kind": "update", "outcome": o}) for o in worked + went_wrong} \
            == {**{o: False for o in worked}, **{o: True for o in went_wrong}}

    def test_c901_a_kind_is_drawn_in_words_never_its_slug(self):
        """C901 (W1): the Kind badge read "show_comman", a slug cut by the column; a kind the
        table names draws its words, and one it does not draws its slug as words."""
        import app as A

        drawn = {}
        with A.app.test_request_context("/v2/history"):
            macro = A.app.jinja_env.get_template("v2/_timeline.html").module.timeline_row
            for kind in ("show_commands", "host_step", "receipt"):
                e = HS._event(NOW, kind, "a row", ["r2"], outcome="deployed")
                e.update(id=kind, who_short="", devices_words="r2")
                drawn[kind] = re.search(r'class="hist-kind"><span class="badge badge-\w+"[^>]*>'
                                        r'([^<]*)<', str(macro(e))).group(1).strip()
        assert drawn == {"show_commands": "show commands", "host_step": "host step",
                         "receipt": "receipt"}, drawn
