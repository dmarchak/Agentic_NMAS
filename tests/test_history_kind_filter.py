"""History's Kind filter, one click away, applied before the newest-N cut (the operator's walk,
2026-10-18, B: r2's last golden, 6 days old, sat behind daily Save All rows; the device's
History tab showed the newest 30 of 162, and the golden was reached only by scrolling the fleet
History page).

On test_device_v2's lab (a real repository: r3's golden committed by `save_golden`, Source:
capture), with 55 Save All measurements of r3 committed AFTER it as Save All writes them (an
empty commit naming r3 in `Devices-Measured:`), so the golden is older than both page sizes
(50 each since 15.14 part B; the tab's was 30):

- without a filter neither the tab nor the page draws the golden in its first page (the defect's
  precondition);
- under `kind=golden` both draw it, and only goldens: the filter is applied by the reader before
  its newest-N cut, so a golden older than the newest page is still found;
- the filter is in the address (a GET parameter): the tab's live redraw, its link to the History
  page and its Show more keep it, and the page's network (`list=`) rides on every choice;
- the control is drawn on both, one link per choice, the chosen one pressed;
- a kind the reader does not know is IGNORED and said by name ("Not applied: the kind filter
  'bogus' is not a kind History records"), every kind drawn.
"""

import re
import time

import pytest

from tests.test_device_v2 import _get, _text, lab  # noqa: F401 (the fixture)

MEASURED = 55            # more than the History page's 50 and the tab's (50; 30 before 15.14 B)
GOLDEN = "Saved config recorded (capture)"


def _git_date(offset):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + offset))


@pytest.fixture
def saves(lab, monkeypatch):  # noqa: F811
    """r3's golden (the lab's), then MEASURED Save All measurements of r3, each a minute
    later than the last, committed as Save All commits a save that found r3 unchanged."""
    from modules.nsot import repo as R
    for i in range(MEASURED):
        monkeypatch.setenv("GIT_COMMITTER_DATE", _git_date(60 * (i + 1)))
        rc, out, err = R.git(lab["repo"], "commit", "-q", "--allow-empty", "-m",
                             "golden: no configuration changed; decision recorded (1 device(s) "
                             "measured via save_all)\n\nSource: save_all\n"
                             "Actor: operator@example.com\nDevices-Measured: r3")
        assert rc == 0, err or out
    monkeypatch.delenv("GIT_COMMITTER_DATE")
    return lab


def _asked(monkeypatch):
    """The kinds each timeline read was asked for, the real reader still answering: the
    filter is the reader's, applied before its newest-N cut, never a page's after it."""
    from modules import history_sources as HS
    real, asked = HS.timeline, []

    def timeline(*a, **k):
        asked.append(list(k.get("kinds") or []))
        return real(*a, **k)
    monkeypatch.setattr(HS, "timeline", timeline)
    return asked


def _whats(html):
    """Each timeline row's What, in order (a row's own `hist-what`, never the identity line)."""
    return re.findall(r'<span class="hist-what"><strong>([^<]+)</strong>', html)


class TestTheReader:
    def test_the_golden_filter_is_applied_before_the_cut(self, saves):
        from modules import history_sources as HS
        from modules.nsot import listref
        ref = listref.resolve("Lab")
        cut = HS.timeline(ref, device="r3", limit=30)
        assert cut["total"] > 30 and not [e for e in cut["events"] if e["kind"] == "golden"]
        got = HS.timeline(ref, device="r3", kinds=["golden"], limit=30)
        assert [e["what"] for e in got["events"]] == [GOLDEN], got["events"][:3]

    def test_each_one_click_choice_is_a_kind_the_reader_filters_by(self):
        from modules import history_sources as HS
        assert [k for k, _w in HS.QUICK_KINDS][0] == "golden"
        for key, words in HS.QUICK_KINDS:
            assert HS.KIND_FILTERS[key] and words
        assert HS.KIND_FILTERS["golden"] == ("golden",)

    def test_an_unknown_kind_is_ignored_and_named(self):
        from modules import history_sources as HS
        assert HS.kind_filter(["golden", "bogus", "golden", "receipts"]) == (
            ["golden", "receipts"],
            "the kind filter 'bogus' is not a kind History records")
        assert HS.kind_filter([]) == ([], "")


class TestTheDeviceTab:
    def test_without_a_filter_the_golden_is_not_in_the_first_page(self, saves, monkeypatch):
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/device/r3/history")
        assert asked == [[]], asked
        assert GOLDEN not in _whats(html)
        assert re.search(r"Showing the newest 50 of \d+", _text(html))

    @pytest.mark.parametrize("url", ["/v2/device/r3/history?kind=golden",
                                     "/v2/device/r3?tab=history&kind=golden"])
    def test_under_the_golden_filter_the_golden_is_drawn(self, saves, url, monkeypatch):
        asked = _asked(monkeypatch)
        r, html = _get(saves, url)
        assert r.status_code == 200
        assert asked == [["golden"]], asked
        assert _whats(html) == [GOLDEN]

    def test_the_control_is_drawn_and_each_choice_links_its_address(self, saves, monkeypatch):
        from modules import history_sources as HS
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/device/r3?tab=history&kind=golden&list=Lab")
        assert asked == [["golden"]], asked
        group = re.search(r'<div class="seg hist-quick" role="group" aria-label="Kind">(.*?)</div>',
                          html, re.S)
        assert group, "the tab draws the Kind choices"
        links = re.findall(r'<a class="seg-btn( on)?" aria-pressed="(true|false)" href="([^"]+)">'
                           r'([^<]+)</a>', group.group(1))
        assert [w for _o, _p, _h, w in links] == ["All"] + [w for _k, w in HS.QUICK_KINDS]
        hrefs = {w: h.replace("&amp;", "&") for _o, _p, h, w in links}
        assert hrefs["All"] == "/v2/device/r3?tab=history&list=Lab"
        assert hrefs["Saved configs"] == "/v2/device/r3?tab=history&kind=golden&list=Lab"
        pressed = [w for on, p, _h, w in links if on and p == "true"]
        assert pressed == ["Saved configs"]

    def test_the_redraw_and_the_links_out_keep_the_filter(self, saves, monkeypatch):
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/device/r3/history?kind=golden&list=Lab")
        assert asked == [["golden"]], asked
        section = re.search(r'<section class="card history" id="history" hx-get="([^"]+)"', html)
        assert section.group(1).replace("&amp;", "&") == "/v2/device/r3/history?kind=golden&list=Lab"
        assert "/v2/history?device=r3&amp;since=&amp;kind=golden&amp;list=Lab" in html

    def test_a_filter_with_nothing_says_which_kind(self, lab, monkeypatch):  # noqa: F811
        asked = _asked(monkeypatch)
        _r, html = _get(lab, "/v2/device/r3/history?kind=restarts")
        assert asked == [["restarts"]], asked
        text = _text(html)
        assert "No record of the kind chosen (Restarts) for r3" in text
        assert "Nothing is recorded for r3 yet" not in text

    def test_an_unknown_kind_is_ignored_and_said_by_name(self, saves, monkeypatch):
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/device/r3/history?kind=bogus")
        assert asked == [[]], "an unknown kind reaches the reader as no filter"
        assert "Not applied: the kind filter &#39;bogus&#39; is not a kind History records" in html
        assert re.search(r"Showing the newest 50 of \d+", _text(html))   # every kind drawn


class TestTheHistoryPage:
    def test_without_a_filter_the_golden_is_not_in_the_first_page(self, saves, monkeypatch):
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/history?since=")
        assert asked == [[]], asked
        assert "Measured, saved config unchanged (save_all)" in _whats(html)
        assert GOLDEN not in _whats(html)

    @pytest.mark.parametrize("url", ["/v2/history?since=&kind=golden",
                                     "/v2/history?since=&device=r3&kind=golden",
                                     "/v2/history/timeline?since=&kind=golden"])
    def test_under_the_golden_filter_the_golden_is_drawn(self, saves, url, monkeypatch):
        asked = _asked(monkeypatch)
        _r, html = _get(saves, url)
        assert _whats(html) == [GOLDEN]
        assert asked == [["golden"]], asked

    def test_the_control_is_drawn_and_each_choice_keeps_the_other_filters(self, saves,
                                                                            monkeypatch):
        from modules import history_sources as HS
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/history?since=30&device=r3&kind=golden&list=Lab")
        assert asked == [["golden"]], asked
        group = re.search(r'<div class="seg hist-quick" role="group" aria-label="Kind">(.*?)</div>',
                          html, re.S)
        assert group, "the page draws the Kind choices"
        links = re.findall(r'<a class="seg-btn( on)?" aria-pressed="(true|false)" href="([^"]+)">'
                           r'([^<]+)</a>', group.group(1))
        assert [w for _o, _p, _h, w in links] == ["All"] + [w for _k, w in HS.QUICK_KINDS]
        hrefs = {w: h.replace("&amp;", "&") for _o, _p, h, w in links}
        assert hrefs["All"] == "/v2/history?device=r3&since=30&list=Lab"
        assert hrefs["Saved configs"] == "/v2/history?device=r3&since=30&kind=golden&list=Lab"
        assert [w for on, p, _h, w in links if on and p == "true"] == ["Saved configs"]
        # The full menu names the one kind chosen.
        assert 'name="kind" value="golden" checked' in html

    def test_c870_each_kind_says_how_many_rows_the_range_holds_as_read(self, saves,
                                                                       monkeypatch):
        """The Kind menu draws each kind's count of the rows read: exact where every record
        feeding it was read to the range's start, "+" where one holds more than was read, and
        nothing for a kind no record was read for (C870)."""
        def n_of(html, key):
            m = re.search(r'<label data-key="kd-%s">.*?</label>' % key, html, re.S)
            assert m, key
            got = re.search(r'<span class="muted small hist-kind-n" title="([^"]*)">([^<]*)'
                            r'</span>', m.group(0))
            return (got.group(2), got.group(1)) if got else None

        from modules.nsot import repo as R
        # What the repository holds, read from git by a path that is not History's.
        rc, tags, _e = R.git(saves["repo"], "tag", "-l", "golden/*")
        goldens = len(tags.split())
        rc2, saved, _e2 = R.git(saves["repo"], "rev-list", "--count", "--grep=Source: save_all",
                                "HEAD")
        assert rc == rc2 == 0 and goldens >= 1 and int(saved) == MEASURED
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/history?since=")
        # One read, of every kind: the counts below are of what it read.
        assert asked == [[]], asked
        # r3's golden, its store read whole: exactly what the repository holds.
        assert n_of(html, "golden") == (str(goldens), f"{goldens} in the range")
        # 55 Save All measurements against a page of 50: the newest read, so a floor, never
        # more than the repository holds.
        n, title = n_of(html, "measured")
        assert n.endswith("+") and int(n[:-1]) <= int(saved), (n, title, saved)
        assert title.startswith(f"At least {n[:-1]} in the range"), title
        # Endpoint moves are read only when asked for (their record holds no other kind), so
        # no count is drawn for them, never a 0 for a record nobody read.
        assert n_of(html, "endpoints") is None
        # Asked for alone, the golden kind's record is read and counted; the others are not.
        _r, html = _get(saves, "/v2/history?since=&kind=golden")
        assert asked == [[], ["golden"]], asked
        assert n_of(html, "golden") == (str(goldens), f"{goldens} in the range")
        assert n_of(html, "measured") is None

    def test_an_unknown_kind_is_ignored_and_said_by_name(self, saves, monkeypatch):
        asked = _asked(monkeypatch)
        _r, html = _get(saves, "/v2/history?since=&kind=bogus")
        assert asked == [[]], "an unknown kind reaches the reader as no filter"
        assert "Not applied: the kind filter &#39;bogus&#39; is not a kind History records" in html
        assert "Measured, saved config unchanged (save_all)" in _whats(html)   # every kind drawn
