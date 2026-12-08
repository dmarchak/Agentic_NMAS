"""Monitoring › Logs (the UX fork's step 10c, board monitoring-logs, self-signed under the Phase
7 mode on the interface proposal the operator approved 2026-12-03: "Monitoring: Mercury's own
charts first, Grafana a tab, logs and queries in one place").

The live tail under Monitoring's heading and tabs, Logs current, drawn as before from the
logs-tail reader's held 15-minute window (modules/logs_tail_page.py), with two additions read
from that same window: each minute's lines by severity (`minutes`), a bar a link to its
minute's lines (`min`); and a repeat folded across the window, wherever its copies fall
(`device_logs.line_runs(across=True)`). Fed by the tail tests' reads of real lines of the lab's
Loki (tests/test_logs_tail.py).
"""

import calendar
import copy
import re
import time
from html import unescape

import pytest

from modules import device_logs, logs_tail_page as LT
from tests.test_logs_tail import _drawn, _own_store, _read, web  # noqa: F401 (fixtures)


def _wrote_nothing(tmp_path):
    """The page is a read: the network's folder holds nothing it wrote."""
    return list((tmp_path / "lab").iterdir()) == []


def _ts(iso):
    return calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ"))


def _page(web, query=""):
    r = web["client"].get(f"/v2/logs?list=Lab{query}")
    assert r.status_code == 200, r.status_code
    return r, unescape(r.get_data(as_text=True))


def _tail(web, query=""):
    return unescape(web["client"].get(f"/v2/logs/tail?list=Lab{query}").get_data(as_text=True))


def _bars(html):
    """``[(minute, its title)]`` of the drawn minutes, in order."""
    return re.findall(r'data-lt-minute="([^"]+)"><title>([^<]*)</title>', html)


class TestTheMinutes:
    def test_each_minute_counts_its_lines_by_severity(self):
        end = 1_760_000_000 // 60 * 60
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(end + 30))
        lines = [{"ts": end + 5, "sev": 3}, {"ts": end + 59, "sev": 4},
                 {"ts": end - 60, "sev": 6}, {"ts": end - 61, "sev": None},
                 {"ts": end - 900, "sev": 2}]
        got = LT.minutes(lines, at, 900)
        assert len(got) == 15 and got[-1]["at"] == time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                  time.gmtime(end))
        assert [m["at"] for m in got] == sorted(m["at"] for m in got)
        assert {k: got[-1][k] for k in ("error", "warning", "other", "n")} == \
            {"error": 1, "warning": 1, "other": 0, "n": 2}
        assert got[-2]["other"] == 1 and got[-3]["other"] == 1
        # A line older than the window's first minute is not drawn in any minute.
        assert sum(m["n"] for m in got) == 4

    def test_nothing_read_draws_no_minutes(self):
        assert LT.minutes([{"ts": 5, "sev": 3}], "", 900) == []

    def test_the_page_draws_every_minute_of_the_window_with_its_count(self, web, tmp_path):
        v = _read()
        bars = _bars(_tail(web))
        assert len(bars) == 15
        for minute, title in bars:
            n = sum(1 for l in v["lines"] if 0 <= l["ts"] - _ts(minute) < 60)
            assert re.search(rf": {n} lines?, ", title), (minute, title, n)
        assert sum(int(re.search(r": (\d+) line", t).group(1)) for _m, t in bars) == \
            sum(1 for l in v["lines"] if l["ts"] >= _ts(bars[0][0]))
        assert _wrote_nothing(tmp_path)

    def test_a_minute_pressed_shows_its_lines_and_says_so(self, web, tmp_path):
        v = _read()
        busy = max(_bars(_tail(web)), key=lambda b: int(re.search(r": (\d+) line", b[1])[1]))
        minute = busy[0]
        want = sum(1 for l in v["lines"] if 0 <= l["ts"] - _ts(minute) < 60)
        html = _tail(web, f"&min={minute}")
        assert want and _drawn(html) == min(want, LT.SHOWN)
        assert "Showing the minute from" in html and "Every minute</a>" in html
        assert f'class="lt-bar on" data-lt-minute="{minute}"' in html
        assert re.search(r'Clear filters</a>', html)
        assert _wrote_nothing(tmp_path)

    def test_a_minute_that_is_not_a_time_is_left_out(self, web, tmp_path):
        assert LT.ask({"min": "yesterday"})["min"] == ""
        html = _tail(web, "&min=yesterday")
        assert "Showing the minute" not in html and _drawn(html) == min(len(_read()["lines"]),
                                                                        LT.SHOWN)
        assert _wrote_nothing(tmp_path)


class TestTheFold:
    LINE = {"dev": "edge1", "mn": "%LINK-3-UPDOWN", "sev": 3,
            "text": "Interface Gi0/3, changed state to down"}

    def _lines(self):
        other = {"dev": "edge2", "mn": "%SYS-5-CONFIG_I", "sev": 5, "text": "Configured"}
        return [dict(self.LINE, ts=50, at="a50"), dict(other, ts=40, at="a40"),
                dict(self.LINE, ts=30, at="a30"), dict(other, ts=20, at="a20"),
                dict(self.LINE, ts=10, at="a10")]

    def test_every_copy_in_the_window_is_one_run_at_its_newest_place(self):
        runs = device_logs.line_runs(self._lines(), across=True)
        assert [(r["lines"][0]["at"], r["n"]) for r in runs] == [("a50", 3), ("a40", 2)]
        assert [l["at"] for l in runs[0]["lines"]] == ["a50", "a30", "a10"]
        assert sum(r["n"] for r in runs) == 5

    def test_history_s_tables_still_fold_only_beside_itself(self):
        runs = device_logs.line_runs(self._lines())
        assert [r["n"] for r in runs] == [1, 1, 1, 1, 1]

    def test_the_tail_draws_a_repeat_apart_from_itself_as_one_row(self, web, tmp_path):
        v = copy.deepcopy(_read())
        first = v["lines"][0]
        copy_at = v["lines"][3]
        v["lines"].insert(4, dict(first, ts=copy_at["ts"] - 0.5, at=copy_at["at"]))
        web["store"](v)
        html = _tail(web)
        # C3522: its row may be alike-but-for-its-numbers with lines beside it, and says so.
        assert re.search(r'<span class="lg-run-n"> ×(\d+)(?: alike \(numbers differ\))?</span>',
                         html)
        assert _drawn(html) == min(len(v["lines"]), LT.SHOWN)
        # One row per line wherever its copies fall: the planted copy, three lines from its
        # original, joins its row, so the table has fewer rows than folding neighbours gives.
        shown = v["lines"][:LT.SHOWN]
        across = len(device_logs.line_runs(shown, across=True))
        beside = len(device_logs.line_runs(shown))
        body = html[html.index("<tbody>"):html.index("</tbody>")]
        assert across < beside and body.count("<tr") == across, (body.count("<tr"), across,
                                                                 beside)
        assert "wherever the copies fall" in html
        assert _wrote_nothing(tmp_path)


class TestThePage:
    def test_it_is_monitoring_s_logs_tab(self, web, tmp_path):
        from modules import csp
        r, html = _page(web)
        assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert re.search(r"<h1>Monitoring · Lab\b", html)
        tabs = re.search(r'<nav class="tabs" aria-label="Monitoring">(.*?)</nav>', html, re.S)
        assert tabs and re.findall(r'aria-current="page">([^<]+)</a>', tabs.group(1)) == ["Logs"]
        assert re.search(r'<a class="nav-item nav-sub active" href="/v2/logs\?list=Lab"', html)
        assert _wrote_nothing(tmp_path)

    def test_the_region_redrawn_keeps_no_heading_of_its_own(self, web, tmp_path):
        html = _tail(web)
        assert "<h1" not in html and 'id="logs-tail"' in html and "Pause</a>" in html
        assert _wrote_nothing(tmp_path)

    @pytest.mark.parametrize("query", ["", "&min=2026-10-11T18:10:00Z"])
    def test_reading_it_writes_nothing(self, web, tmp_path, query):
        _page(web, query)
        assert list((tmp_path / "lab").iterdir()) == []
