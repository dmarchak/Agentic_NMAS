"""Incidents › Self-healing, one control panel (the UX fork's step 9c, C4452, docs/UX_FORK.md
row 9; board self-healing, docs/boards/self-healing.html): four tabs, each drawn by what already
draws it, through the real app on a temporary store of networks. No device, no network.

- **The tabs** are links (Overview, Fixes, Guards, Runs), the current one marked; Fixes is the
  Fixes page, under the same tabs, its address unchanged; an unknown tab is the Overview.
- **Overview** draws the Incidents page's own control strip and its 30 days and categories, so
  the two pages never disagree: each region is read from the Incidents page, never typed here.
- **Guards** draws the network's Self-healing panel whole (`routes/heal_v2.panel`, the builder
  its own fragment route draws), the network's own; Settings' Self-healing tab opens it here.
- **Runs** loads History's self-healing timeline in place, from History's own address.
- The sidebar places it under Incidents, with Fixes; every tab is strict, and reading every tab
  writes nothing.
"""

import os
import re

import pytest

from tests.test_incidents_list_v2 import asked, tags
from tests.test_sdn_connections import make_networks


@pytest.fixture
def networks(tmp_path, monkeypatch):
    """Default, Branch and Lab-3 under *tmp_path* (tests/test_sdn_connections.py's store), and
    the real app's client."""
    import app as A

    make_networks(tmp_path, monkeypatch)
    monkeypatch.setattr("modules.heal.retry.run_soon", lambda *a, **k: None)
    return {"client": A.app.test_client(), "dir": tmp_path}


def _get(n, path):
    r = n["client"].get(path)
    return r, r.get_data(as_text=True)


def _region(html, start, end):
    """The element opened by the first tag matching *start*, up to *end*, or None."""
    m = re.search(start + r".*?" + end, html, re.S)
    return m.group(0) if m else None


TABS = ("overview", "fixes", "guards", "runs")


class TestTheTabs:
    @pytest.mark.parametrize("tab", ["overview", "guards", "runs"])
    def test_each_tab_is_a_link_and_the_current_one_is_marked(self, networks, tab):
        r, html = _get(networks, f"/v2/self-healing?tab={tab}&list=Branch")
        assert r.status_code == 200, html
        nav = _region(html, r'<nav class="tabs" id="self-healing-tabs"', r"</nav>")
        assert nav, "no tabs"
        links = tags(nav, "data-tab")
        assert [a["data-tab"] for _t, a in links] == list(TABS)
        where = {a["data-tab"]: asked(a["href"]) for _t, a in links}
        assert where["fixes"] == ("/v2/fixes", {"list": "Branch"})
        for key in ("overview", "guards", "runs"):
            assert where[key] == ("/v2/self-healing", {"tab": key, "list": "Branch"}), where
        marked = [a["data-tab"] for _t, a in links if a.get("aria-current") == "page"]
        assert marked == [tab]
        assert re.search(r"<h1>Self-healing\b", html)

    def test_the_fixes_tab_is_the_fixes_page_under_the_same_tabs(self, networks):
        r = networks["client"].get("/v2/self-healing?tab=fixes&list=Branch")
        assert r.status_code == 302
        assert asked(r.headers["Location"]) == ("/v2/fixes", {"list": "Branch"})
        r, html = _get(networks, "/v2/fixes?list=Branch")
        assert r.status_code == 200
        nav = _region(html, r'<nav class="tabs" id="self-healing-tabs"', r"</nav>")
        assert nav, "the Fixes page draws no Self-healing tabs"
        marked = [a["data-tab"] for _t, a in tags(nav, "data-tab")
                  if a.get("aria-current") == "page"]
        assert marked == ["fixes"]
        assert 'id="fixes-live"' in html


class TestTheOverview:
    def test_it_draws_the_incidents_pages_own_strip_and_board(self, networks):
        """The Overview is the default tab (none asked, or one that is no tab), and its strip
        and board are the Incidents page's own elements, read from that page."""
        _r, inc = _get(networks, "/v2/incidents?list=Branch")
        r, html = _get(networks, "/v2/self-healing?list=Branch")
        assert r.status_code == 200 and 'data-sh-tab="overview"' in html
        _r, unknown = _get(networks, "/v2/self-healing?tab=nope&list=Branch")
        assert 'data-sh-tab="overview"' in unknown
        for start, end in ((r'<section class="ctl-strip card"', r"</section>"),
                           (r'<section class="inc-board"', r"</section>")):
            theirs = _region(inc, start, end)
            assert theirs, f"the Incidents page draws no {start}"
            assert _region(html, start, end) == theirs, start
        links = [asked(a["href"]) for _t, a in tags(html, "href")]
        assert ("/v2/incidents", {"list": "Branch"}) in links
        assert ("/v2/incidents", {"tab": "closed", "list": "Branch"}) in links


class TestTheGuards:
    def test_the_networks_panel_whole_a_change_drawn_on_it_and_settings_tab_opens_it(
            self, networks):
        """Guards draws the network's panel as its own fragment route does; a mode confirmed
        through the panel's own routes is drawn on the tab read again; Settings' Self-healing
        tab opens it, and Settings' other tabs no longer draw it."""
        from modules.heal import policy as H
        from tests.test_heal_tab_v2 import _preview_and_confirm

        r, html = _get(networks, "/v2/self-healing?tab=guards&list=Branch")
        assert r.status_code == 200
        _r, frag = _get(networks, "/v2/settings/network/Branch/heal/tab")
        mine = _region(html, r'<div class="heal-tab" id="heal-tab"', r'<div class="heal-cols">')
        theirs = _region(frag, r'<div class="heal-tab" id="heal-tab"', r'<div class="heal-cols">')
        assert mine and mine == theirs
        for words in ("Self-healing is each network's own: no network inherits it.",
                      "Self-healing on Branch", "Change fix kinds…",
                      "Stop self-healing everywhere"):
            assert words in html, words
        assert ">Turn off<" not in html, "off by default: nothing to turn off"
        r, _answer = _preview_and_confirm(networks, "Branch",
                                          {"part": "mode", "heal_mode": "dry_run"})
        assert r.status_code == 200 and H.current("Branch")["mode"] == "dry_run"
        r = networks["client"].get("/v2/settings/network/Branch?tab=heal")
        assert r.status_code == 302
        assert asked(r.headers["Location"]) == ("/v2/self-healing",
                                                {"tab": "guards", "list": "Branch"})
        r, again = _get(networks, "/v2/self-healing?tab=guards&list=Branch")
        assert ">Turn off<" in again
        assert H.current("Default")["mode"] != "dry_run", "Branch's own, never Default's"
        r, other = _get(networks, "/v2/settings/network/Branch?tab=network")
        assert r.status_code == 200 and 'id="heal-tab"' not in other


class TestTheRuns:
    def test_it_loads_historys_self_healing_timeline_in_place(self, networks):
        r, html = _get(networks, "/v2/self-healing?tab=runs&list=Branch")
        assert r.status_code == 200
        loads = [a for _t, a in tags(html, "hx-get") if "sh-runs" in a.get("class", "")]
        assert len(loads) == 1
        load = loads[0]
        # The Overview's 30 days (`incidents_board.board`'s window), so both tabs count one
        # period.
        from modules import incidents_board
        assert incidents_board.board([], 0)["days"] == 30
        assert asked(load["hx-get"]) == ("/v2/history", {"kind": "heal", "since": "30",
                                                         "list": "Branch"})
        assert load["hx-select"] == "#hist-timeline" and load["hx-trigger"] == "load"
        assert load["hx-disinherit"] == "*" and load["data-what"]
        r, hist = _get(networks, load["hx-get"])
        assert r.status_code == 200 and 'id="hist-timeline"' in hist


class TestThePage:
    def test_the_sidebar_places_it_under_incidents_with_fixes(self, networks):
        for path in ("/v2/self-healing?list=Branch", "/v2/fixes?list=Branch"):
            _r, html = _get(networks, path)
            subs = [(a["href"], a.get("aria-current")) for _t, a in tags(html, "class")
                    if "nav-sub" in a["class"].split()]
            assert [asked(h)[0] for h, _c in subs] == ["/v2/incidents", "/v2/self-healing"], subs
            assert [asked(h)[0] for h, c in subs if c == "page"] == ["/v2/self-healing"], path

    def test_every_tab_is_strict_and_reading_it_writes_nothing(self, networks):
        from modules import csp

        def files():
            out = {}
            for root, _dirs, names in os.walk(networks["dir"]):
                for name in names:
                    p = os.path.join(root, name)
                    out[p] = os.stat(p).st_mtime_ns
            return out

        before = files()
        # The settings and the lists' files, measured 2026-12-04 on make_networks' store.
        assert len(before) >= 2, f"the floor: {len(before)} files in the store"
        for tab in ("overview", "guards", "runs"):
            for net in ("Default", "Branch"):
                r = networks["client"].get(f"/v2/self-healing?tab={tab}&list={net}")
                assert r.status_code == 200, (tab, net)
                assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY, (tab, net)
        assert files() == before
