"""History opened as it opens draws the history-newest reader's rows (C3166): the page and its
card's redraw read no timeline, the rows held equal the rows the page reads itself, a view the
person chose (a filter, another window) still reads now, and a newest read that failed is said
over the rows kept.

The timeline itself (its sources, paging and filters) is tests/test_history_v2.py's and its
neighbours'; here, that the default view is the held one, read by the same code path
(`history_sources.timeline` with the page's own defaults and devices).
"""

import json
import re

import pytest

from modules import history_sources as HS
from tests.test_device_v2 import _store, _unstore
from tests.test_golden_repo import lab  # noqa: F401  (the fixture)
from tests.test_history_v2 import _ref, _rows, client, repo  # noqa: F401  (the fixtures)

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")


class _Reader:
    """modules/readers/history_newest.py, imported when a test first asks it for a name, so
    this file collects where the reader does not exist and each test's own body fails there
    (scripts/nmas-red-green)."""

    def __getattr__(self, name):
        from modules.readers import history_newest
        return getattr(history_newest, name)


HN = _Reader()


def _hold(repo, monkeypatch):
    """The reader's read of the test's network, stored as its run stores it."""
    monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _ref(repo))
    value = HN.read(previous={}, population=lambda: ["Lab"])
    _store(HN.NAME, value, at="2026-12-21T08:00:00Z")
    return value


def _counted(monkeypatch) -> list:
    """Every timeline read from now on, its keyword arguments."""
    reads, real = [], HS.timeline

    def timeline(ref, **kw):
        reads.append(kw)
        return real(ref, **kw)
    monkeypatch.setattr(HS, "timeline", timeline)
    return reads


class TestThePage:
    def test_history_as_it_opens_reads_no_timeline_and_draws_the_held_rows(
            self, client, repo, monkeypatch):  # noqa: F811
        _hold(repo, monkeypatch)
        reads = _counted(monkeypatch)
        html = client.get("/v2/history").get_data(as_text=True)
        assert reads == [], reads
        summaries, _details = _rows(html)
        assert len(summaries) >= 3, summaries
        (count,) = re.findall(r'<p class="muted small hist-count"( title="[^"]*")?>', html)
        assert re.fullmatch(r' title="Read \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"', count), count

    def test_the_held_rows_are_the_rows_the_page_reads_itself(self, client, repo,
                                                              monkeypatch):  # noqa: F811
        """By a second path: the same page with nothing held reads the timeline now."""
        _hold(repo, monkeypatch)
        held = _rows(client.get("/v2/history").get_data(as_text=True))
        _unstore(HN.NAME)
        reads = _counted(monkeypatch)
        live = _rows(client.get("/v2/history").get_data(as_text=True))
        assert len(reads) == 1 and reads[0]["since_days"] == "7", reads
        assert held == live and len(held[0]) >= 3

    def test_the_cards_redraw_reads_no_timeline(self, client, repo, monkeypatch):  # noqa: F811
        _hold(repo, monkeypatch)
        reads = _counted(monkeypatch)
        html = client.get("/v2/history/timeline").get_data(as_text=True)
        assert reads == [] and len(_rows(html)[0]) >= 3
        assert "nmas:history_newest from:body" in html, "it redraws when the reader stores"

    @pytest.mark.parametrize("query", ["since=30", "device=r2", "kind=goldens", "since="])
    def test_a_view_the_person_chose_reads_now(self, client, repo, monkeypatch,
                                               query):  # noqa: F811
        _hold(repo, monkeypatch)
        reads = _counted(monkeypatch)
        html = client.get(f"/v2/history?{query}").get_data(as_text=True)
        assert len(reads) == 1, reads
        assert "hist-count\" title=\"Read" not in html, "a view read now is never drawn as held"

    def test_a_failed_newest_read_is_said_over_the_rows_kept(self, client, repo,
                                                            monkeypatch):  # noqa: F811
        from modules import reader_job
        value = _hold(repo, monkeypatch)
        with open(reader_job.store_path(HN.NAME), "w", encoding="utf-8") as fh:
            json.dump({"last_good": {"value": value, "value_at": "2026-12-21T08:00:00Z"},
                       "last_attempt": {"ok": False, "error": "OSError: the receipts moved"}},
                      fh)
        reads = _counted(monkeypatch)
        html = client.get("/v2/history").get_data(as_text=True)
        assert reads == [] and len(_rows(html)[0]) >= 3
        assert "the newest read failed, the history-newest reader&#39;s newest read failed: " \
               "OSError: the receipts moved" in html, html[html.find("hist-timeline"):][:600]


class TestTheReader:
    """`client` registers the test's network, as the reader reads only registered ones."""

    def test_it_reads_the_timeline_as_the_page_opens_it(self, client, repo,
                                                        monkeypatch):  # noqa: F811
        monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _ref(repo))
        monkeypatch.setattr("modules.device.load_saved_devices",
                            lambda *a, **k: [{"hostname": "s4"}, {"hostname": "r2"}])
        reads = _counted(monkeypatch)
        got = HN.read(previous={}, population=lambda: ["Lab"])
        (net,) = got["networks"].values()
        assert [(r["since_days"], r["limit"], r["members"]) for r in reads] == [
            ("7", HS.DEFAULT_LIMIT, ["r2", "s4"])]
        assert net["members"] == ["r2", "s4"] and net["error"] == ""
        assert len(net["h"]["events"]) >= 3 and json.loads(json.dumps(net["h"])) == net["h"]

    def test_every_network_failing_is_the_read_failing(self, client, repo,
                                                       monkeypatch):  # noqa: F811
        monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _ref(repo))

        def broken(ref, devices):
            raise OSError("the repository is unreadable")
        with pytest.raises(RuntimeError, match="no network's timeline could be read"):
            HN.read(previous={}, population=lambda: ["Lab"], timeline=broken)

    def test_a_moved_row_is_announced_and_a_new_read_time_is_not(self):
        def value(events, at="2026-12-21T08:00:00Z", error=""):
            return {"networks": {"n1": {"h": {"events": events, "total": len(events)},
                                        "members": ["r2"], "at": at, "error": error}}}
        rows = [{"id": "a", "at": "2026-12-21T07:00:00Z"}]
        assert not HN._moved(value(rows), value(rows, at="2026-12-21T08:05:00Z"))
        assert HN._moved(value(rows), value(rows + [{"id": "b", "at": "2026-12-21T08:01:00Z"}]))
        assert HN._moved(value(rows), value(rows, error="OSError: gone"))

    def test_it_wakes_on_the_writers_of_the_timeline_activitys_bars_count(self):
        """Activity's bars count the same timeline over 14 days (activity-days): a record that
        moves one moves the other."""
        from modules import reader_wakes
        assert reader_wakes.WOKEN_BY[HN.NAME] == reader_wakes.WOKEN_BY["activity-days"]

    @pytest.mark.parametrize("reader", [HN.NAME, "activity-days"])
    def test_it_wakes_on_every_key_a_history_source_is_announced_under(self, reader):
        """C4653: the two woke on 14 of History's 39 keys, so a setting saved, a Show commands
        run or a privileged plan reached the page History opens on, and Activity's bars, only
        at the 300 s timer, while the open page's own re-read drew the stale held rows."""
        from modules import invalidation, reader_wakes
        woken = reader_wakes.WOKEN_BY[reader]
        assert len(invalidation.history_keys()) >= 39
        assert sorted(set(woken)) == sorted(invalidation.history_keys())
        assert len(woken) == len(set(woken))
