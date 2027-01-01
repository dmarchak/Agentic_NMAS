"""The v2 pages as a person sees them, in a real browser (Firefox, where one runs; skipped naming
why elsewhere). The operator, 2026-10-02, after 4fe12ea was deployed:

1. History's Baseline column ran past the table's right edge: a whole decision ("denied: r2
   departs …") in a no-wrap badge. The sweep's screenshots missed it because the test lab's
   commits carried no baseline decision, so the column was empty: a fixture that could not
   reach the case. Here every one-line row is drawn with long, realistic text and every cell
   must end inside its row.
2. The "How does this work?" link beside a baseline's Re-apply opened a BLANK panel. The route
   answered with the section, but the Baselines card carries `hx-select` for its own refresh
   and htmx passed it down to every link inside, so the link selected `#hist-baselines` out
   of the manual's answer and swapped in nothing. The manual's checks resolved each link's
   page and section on the server, and the one real click was on the Update page. Here EVERY
   info and how link on every v2 page, every row opened, is clicked, and the panel must fill
   with that link's own section without leaving the page.
3. On a phone the top bar ran past the screen. geckodriver will not make a window narrower
   than 500 CSS px, so the bar is measured in a same-origin frame of each width; the strict
   policy's `frame-ancestors 'none'` is relaxed to `'self'` for this test alone, which
   changes nothing about the layout.
"""

import os
import urllib.error

import pytest

from tests import browser
from tests.registered_networks import register
from tests.test_profile_apply import lab  # noqa: F401 (the fixture)

R2 = {"hostname": "r2", "ip": "203.0.113.12", "device_type": "cisco_xe",
      "platform": "cisco_iosxe", "role": "router"}
R6 = {"hostname": "r6", "ip": "203.0.113.16", "device_type": "cisco_xe",
      "platform": "cisco_iosxe", "role": "router"}
DENIED = ("denied: r2 departs from its committed intent (+1 -1: load-interval 30 on "
          "GigabitEthernet2, added by hand)")[:88]
LONG_NOTE = ("the redeploy was planned on 2026-10-01 from 15:20 to 17:10 UTC; the tool could "
             "not record a window until 30c2fd4 shipped, so this is recorded late")


def _timeline(ref, f, members):
    """The History page's timeline (C369) at its widest: a denied decision's long words, a
    Save All naming nine devices, a long person, a known-wrong record."""
    nine = ["r1", "r2", "r3", "r4", "r6", "s1", "s2", "s3", "s4"]
    return {"events": [
        {"at": "2026-10-02T08:00:00Z", "kind": "decision", "what": f"Fleet snapshot {DENIED} (save_all)",
         "devices": [], "devices_words": "fleet", "marks": [], "outcome": "denied",
         "who": "a-person-with-a-long-name@example.com",
         "who_short": "a-person-with-a-long-name@example.com",
         "detail": "golden: 9 device(s) via save_all, the whole fleet read at once after the lab "
                   "redeploy, every capture compared with its intent",
         "sha": "abc0def" + "0" * 33, "record": [("Baseline", DENIED)]},
        {"at": "2026-10-02T07:59:00Z", "kind": "golden", "what": "Saved config recorded (save_all)",
         "devices": nine, "devices_words": "9 devices", "marks": ["record known wrong"],
         "exception": LONG_NOTE, "outcome": "",
         "who": "a-person-with-a-long-name@example.com (host login, not verified)",
         "who_short": "a-person-with-a-long-name@example.com", "detail": "golden: 9 device(s)",
         "sha": "abc1def" + "0" * 33, "record": [], "verified": "host-shell"}],
        "errors": [], "cut": [], "limit": 50, "total": 2, "people": [], "counts": {},
        # 7.5's identity line at its widest: every kind of identity counted (52 commits).
        "identity": {"commits": 52, "verified": 41, "unverified": 11,
                     "others": [("host login", 8), ("not verified", 2),
                                ("before verification was recorded", 1)]}}


def _history(ref, dev, limit=None, kinds=None, before=None):
    return {"events": [
        {"at": "2026-10-01T16:58:00Z", "kind": "restart", "what": "Restarted as planned",
         "devices": ["r2"], "devices_words": "r2",
         "marks": ["corrected", "acknowledged", "crash file"],
         "who": "a-person-with-a-long-name@example.com (host login, not a verified identity)",
         "who_short": "a-person-with-a-long-name@example.com", "correction": LONG_NOTE,
         "detail": "reason: Reload Command; planned: lab redeploy", "sha": "",
         "outcome": "planned"}], "errors": [], "cut": [], "limit": 50, "total": 1}


BASELINES = {"state": "ok", "doc": {"last_good": {"value_at": "2026-10-02T09:00:00Z", "value": {
    "lists": {"Lab": {"count": 2, "usable": 1, "baselines": [
        {"tag": "baseline/20261001T165800Z", "created": "2026-10-01T16:58:00Z", "withdrawn": False,
         "decision": "denied", "decision_detail": DENIED, "usable": False, "stale": ["r1", "s1"]},
        {"tag": "baseline/20260926T080000Z", "created": "2026-09-26T08:00:00Z", "withdrawn": False,
         "decision": "earned", "usable": True, "stale": []}]}}}}}}


@pytest.fixture
def served(reader_stores_in_tmp, lab, monkeypatch, tmp_path):  # noqa: F811
    # The readers' stores are the test's own FIRST (C3166's Coverage read below lands there):
    # a lab that seeds a reader's value (tests/test_device_v2's) then seeds it there and
    # removes it from there, never the session's.
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    # BASELINES' network: the reader's value is read by the network's id (C1944). Registered
    # only where the lab has not: a lab that keeps its own registry (tests/test_device_v2's,
    # whose file a test adds a network to) keeps it.
    from modules.nsot import listref
    if not listref.exists("Lab"):
        register(monkeypatch, tmp_path, "Lab")
    from modules import csp, device_page, reader_job
    from routes import v2
    rows = [dict(R2), dict(R6)]
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(r) for r in rows])
    monkeypatch.setattr(device_page, "history", _history)
    monkeypatch.setattr(v2, "_history_timeline", _timeline)
    real = reader_job.read_cached
    # An installable update, so the top bar is measured carrying its "Update available"
    # (the widest the bar gets in ordinary use).
    from routes import health
    monkeypatch.setattr(health, "_COMMIT", "a" * 40)
    monkeypatch.setattr("modules.update_op.outcome", lambda: {"value": {}})
    # Its times are NOW's: behind for longer than attention.BEHIND_TOO_LONG_S (20 h) turns the
    # quiet pill into a Needs attention row, and fixed dates made this test pass until
    # 2026-10-03T04:00Z and fail everywhere after (CI #333's runs, measured 2026-10-03).
    import time as _time
    def _iso(ago_s):
        return _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(_time.time() - ago_s))
    pushed = {"state": "ok", "doc": {"stale_after_seconds": 750, "last_good": {
        "value_at": _iso(60), "value": {
            "running": "a" * 40, "tip": "b" * 40, "state": "behind", "behind": 3,
            "branch": "main", "behind_since": _iso(3600),
            # The reader writes the basis with every behind_since (`app_pushed`).
            "behind_since_basis": "first seen by this reader, which asks every 60 s",
            "ci": {"tip": "b" * 40, "state": "verified"},
            # The reader's shape since C436: the target is the newest commit CI passed.
            "verdicts": {"b" * 40: {"tip": "b" * 40, "state": "verified"}},
            "target": "b" * 40}}}}
    stored = {"baseline-usability": BASELINES, "app-pushed": pushed}
    monkeypatch.setattr(reader_job, "read_cached",
                        lambda name: stored[name] if name in stored else real(name))
    # Coverage draws the coverage reader's held grid (C3166): its one read of the lab.
    from tests import coverage_held
    coverage_held.read(monkeypatch, "Lab")
    # C4683: r2's Monitoring tab opens its collector sessions, which read THIS host's kernel
    # tables (`ss`) and journal (`journalctl`), each bounded at 5 s; under a gate's load they
    # took 11.9 s and a page measured here waited past its 10 s. The lab's host answers as
    # an idle one does: no session on the receivers' ports, and no journal entries.
    from modules.heal import diagnose_stream as DS
    monkeypatch.setattr(DS, "run_ss_ports", lambda ports: ("", ""))
    journal = DS.collector_journal
    monkeypatch.setattr(DS, "collector_journal", lambda unit, since, **kw: journal(
        unit, since, run=lambda argv: (0, "-- No entries --\n", ""), **kw))
    # For the frame the top bar is measured in, and nothing else (the module docstring).
    monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
        "frame-ancestors 'none'", "frame-ancestors 'self'"))
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            yield srv, b
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


PAGES = ["/v2/", "/v2/devices", "/v2/netbox", "/v2/device/r2", "/v2/device/r2?tab=intent",
         "/v2/device/r2?tab=intent&edit=1",
         "/v2/device/r2?tab=history", "/v2/device/r2?tab=monitoring", "/v2/device/r2?tab=logs",
         "/v2/device/r2?tab=netbox", "/v2/device/r2?tab=neighbours", "/v2/history",
         "/v2/history?tab=baselines", "/v2/monitoring",
         "/v2/monitoring/coverage", "/v2/help/about", "/v2/update", "/v2/settings",
         "/v2/settings/installation", "/v2/help/records-database",
         "/v2/help/installation-settings",
         "/v2/settings/installation?tab=diagnostics",
         "/v2/settings/installation?tab=access", "/v2/settings/installation?tab=platforms",
         "/v2/settings/installation?tab=console",
         "/v2/templates", "/v2/templates?bring=_common.j2", "/v2/monitoring/profile",
         "/v2/monitoring/profile?propose=1", "/v2/device/r2?tab=ask",
         "/v2/device/r2?tab=ask&command=show%20ip%20route", "/v2/show-commands", "/v2/dhcp",
         "/v2/topology",  # C4457: the Map, walked here once it drew for this world
         "/v2/attention/cleared"]  # C1319: Recently cleared, its How does this work? clicked

LINKS = "a.info-link, a.how-link"


class TestEveryHelpLinkRenders:
    def test_every_info_and_how_link_fills_the_panel_with_its_own_section(self, served):
        srv, b = served
        clicked, failed = [], []
        for page in PAGES:
            b.go(srv.url(page))
            b.wait_for("return !!(window.Alpine && document.querySelector('#help-panel-body'))")
            b.wait_for("return !document.querySelector('.htmx-request')", 10)
            # Every row opened, but not the top bar's menus: each is a popover a person opens
            # one at a time, and the AI spend panel (C1843), opened with the rest, lay over the
            # page's own links. Its link is clicked by the next test.
            n = b.js("document.querySelectorAll('details').forEach(function(d){"
                     "if (!d.closest('.topbar')) d.open=true});"
                     f"var l=document.querySelectorAll({LINKS!r});"
                     "l.forEach(function(a,i){a.setAttribute('data-sweep', i)}); return l.length")
            for i in range(n):
                want = b.js(f"var a=document.querySelector('[data-sweep=\"{i}\"]');"
                            "if (!a || !a.offsetParent) return null;"
                            "document.querySelector('#help-panel-body').innerHTML='';"
                            "a.scrollIntoView({block: 'center'}); return a.getAttribute('data-manual')")
                if want is None:
                    continue                      # not drawn on this page's state
                try:
                    b.click(f'[data-sweep="{i}"]')
                except urllib.error.HTTPError as e:     # WebDriver's refusal: a person could not either
                    failed.append(f"{page}: {want}: not clickable: {e.read()[:200]!r}")
                    continue
                slug, _h, section = want.partition("#")
                href = f"/v2/help/{slug}" + (f"#{section}" if section else "")
                # C4738 ("One per card"): a card's one link names every page its operations
                # have, and its panel lists them, each with its first sentence and its page
                # (an entry `page#section` opens onto that section).
                pages = want.split(",")
                if len(pages) > 1:
                    check = ("var p=document.querySelector('#help-panel-body');"
                             f"var want={pages!r};"
                             "return !!p && p.innerText.trim().length > 60 && want.every("
                             "function(s){var li=p.querySelector('li[data-manual=\"'+s+'\"]');"
                             "var o=li && li.querySelector('a');"
                             "return o && o.getAttribute('href') === '/v2/help/'+s})")
                else:
                    check = ("var p=document.querySelector('#help-panel-body');"
                             "var o=p && p.querySelector('.help-panel-page a');"
                             f"return o && o.getAttribute('href') === {href!r}"
                             " && p.innerText.trim().length > 60")
                try:
                    b.wait_for(check, 6)
                except AssertionError:
                    failed.append(f"{page}: {want}")
                assert b.js("return location.pathname + location.search") == page, page
                clicked.append(f"{page}: {want}")
                b.click('.help-panel-head button[aria-label="Close the help"]')   # as a person would
                b.wait_for("var h = document.querySelector('.help-panel'); return !h || h.getClientRects().length === 0", 3)
        assert not failed, "help links whose panel stayed empty or showed another section:\n" + \
            "\n".join(failed)
        assert len(clicked) >= 30, clicked          # the measured count is the floor's basis
        assert any("restore" in c and "baselines" in c for c in clicked), \
            "the link this test was written for was not reached"

    def test_the_top_bar_menus_links_fill_the_panel(self, served):
        """The top bar's popovers, each opened as a person opens it (by its summary) and its
        info and how links clicked: the AI spend panel's How does this work? (C1843) opens the
        manual's What AI is spending in the side panel, the page unmoved."""
        srv, b = served
        page = "/v2/devices"
        b.go(srv.url(page))
        b.wait_for("return !!(window.Alpine && document.querySelector('#nmas-ai .ai-chip"
                   "[data-state]'))", 10)
        b.click("#nmas-ai")
        b.wait_for("return !!document.querySelector('#nmas-ai-panel .ai-head')", 10)
        links = b.js(f"var l=document.querySelectorAll('.topbar details[open] ' + "
                     f"{LINKS.replace(', ', ', .topbar details[open] ')!r});"
                     "l.forEach(function(a,i){a.setAttribute('data-top', i)});"
                     "return Array.from(l).map(function(a){return a.getAttribute('data-manual')})")
        # C4738 ("One per card"): the spend panel's one link is a list naming What AI is
        # spending (its section) among the panel's operations; a list opens the panel listing
        # each, each with Open onto its page or section.
        assert any("getting-started#ai-spend" in (w or "").split(",") for w in links), links
        for i, want in enumerate(links):
            b.js("document.querySelector('#help-panel-body').innerHTML=''; return 1")
            # C2160, measured in CI #1385 (2026-11-03): the marked link was gone and the popover
            # closed, nothing in flight: the spend panel is re-read while open (`nmas-ai-open`,
            # `nmas:ai_spend`), which replaces its links. So each link is found at its click,
            # by its manual slug, the popover opened again first if it has closed.
            b.js("var d=document.querySelector('#ai-spend');"
                 "if (d && !d.open) document.querySelector('#nmas-ai').click(); return 1")
            b.wait_for("return !!document.querySelector('#nmas-ai-panel .ai-head')", 10)
            b.wait_for(f"var l=document.querySelectorAll('.topbar details[open] ' + "
                       f"{LINKS.replace(', ', ', .topbar details[open] ')!r});"
                       f"var a=Array.from(l).find(function(x){{return x.getAttribute("
                       f"'data-manual') === {want!r}}});"
                       f"if (!a) return false; a.setAttribute('data-top', {i}); return true", 10)
            b.click(f'[data-top="{i}"]')
            slug, _h, section = want.partition("#")
            href = f"/v2/help/{slug}" + (f"#{section}" if section else "")
            pages = want.split(",")
            check = ("var p=document.querySelector('#help-panel-body');"
                     "var o=p && p.querySelector('.help-panel-page a');"
                     f"return o && o.getAttribute('href') === {href!r}"
                     " && p.innerText.trim().length > 60")
            if len(pages) > 1:
                check = ("var p=document.querySelector('#help-panel-body');"
                         f"var want={pages!r};"
                         "return !!p && p.innerText.trim().length > 60 && want.every("
                         "function(s){var li=p.querySelector('li[data-manual=\"'+s+'\"]');"
                         "var o=li && li.querySelector('a');"
                         "return o && o.getAttribute('href') === '/v2/help/'+s})")
            try:
                b.wait_for(check, 6)
            except AssertionError as exc:
                # C2160 (flaked twice in CI, never on the laptop): what the panel then held, so
                # the next failure says whether the fetch never went, was slow, or drew another.
                state = b.js("var p=document.querySelector('#help-panel-body'), "
                             "o=p && p.querySelector('.help-panel-page a'), "
                             "h=document.querySelector('.help-panel');"
                             "return {text: p ? p.innerText.trim().length : -1, "
                             "href: o ? o.getAttribute('href') : null, "
                             "open: !!(h && h.getClientRects().length), popover: !!document.querySelector("
                             "'.topbar details[open]'), link: !!document.querySelector("
                             f"'[data-top=\"{i}\"]'), busy: document.querySelectorAll("
                             "'.htmx-request').length}")
                raise AssertionError(f"{want}: {exc}; the panel then: {state}") from exc
            assert b.js("return location.pathname + location.search") == page


class TestTheFilterBarIsOneHeight:
    def test_show_is_as_tall_as_the_fields_beside_it(self, served):
        """History's filter bar (the operator, 2026-10-05: "the Show button is taller than the
        filter fields beside it"): every control in it stands the same height, their bottoms
        aligned. Since C4459 the bar applies at once and has no Show button; its fields and
        Kind's menu are what stand side by side."""
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        srv, b = served
        b.go(srv.url("/v2/history"))
        b.wait_for("return document.querySelector('form.dev-filters[data-apply-at-once] select')"
                   " && !document.querySelector('form.dev-filters .btn')", 10)
        got = b.js(
            "var f=document.querySelector('form.dev-filters'), out=[];"
            "f.querySelectorAll('select, .hist-kinds-sum, input[type=search], input[type=date], .btn').forEach("
            "function(e){var r=e.getBoundingClientRect();"
            "out.push([e.tagName + '.' + (e.className||''), Math.round(r.height), Math.round(r.bottom)]);});"
            "return out;")
        heights = {h for _n, h, _b in got}
        bottoms = {bt for _n, _h, bt in got}
        assert len(got) >= 5, got                    # with Jump to (15.14 part B)
        assert len(heights) == 1, f"the bar's controls differ in height: {got}"
        assert max(bottoms) - min(bottoms) <= 1, f"their bottoms do not align: {got}"
        assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'

    def test_c1046_kind_is_drawn_like_the_fields_beside_it(self, served):
        """C1046 (the operator, W2, 2026-10-17, screenshot 30): History's Kind (a menu, its
        summary standing in a field's place) was drawn unlike the selects beside it. Every
        field of the bar draws one border, corner, ground, ink and type."""
        srv, b = served
        b.go(srv.url("/v2/history"))
        b.wait_for("return document.querySelector('form.dev-filters .hist-kinds-sum')", 10)
        got = b.js(
            "var f=document.querySelector('form.dev-filters'), out={};"
            "f.querySelectorAll('select, .hist-kinds-sum, input[type=date]').forEach(function(e){"
            "var s=getComputedStyle(e);"
            "out[(e.name||e.className)]=[s.borderTopColor, s.borderTopWidth, s.borderTopStyle,"
            " s.borderTopLeftRadius, s.backgroundColor, s.color, s.fontSize, s.fontFamily];});"
            "return out;")
        assert len(got) >= 4 and "hist-kinds-sum" in got, got
        looks = {tuple(v) for v in got.values()}
        assert len(looks) == 1, f"the bar's fields are drawn differently: {got}"
        # Pressed, Kind opens its menu and its field keeps the look the others have.
        b.click("form.dev-filters .hist-kinds-sum")
        opened = b.js(
            "var k=document.querySelector('form.dev-filters .hist-kinds-sum'),"
            " s=getComputedStyle(k), d=k.closest('details');"
            "return [!!(d && d.open), [s.borderTopColor, s.borderTopWidth, s.borderTopStyle,"
            " s.borderTopLeftRadius, s.backgroundColor, s.color, s.fontSize, s.fontFamily]];")
        assert opened[0], "pressed, Kind opens its menu"
        assert tuple(opened[1]) in looks, f"open, Kind is drawn unlike the fields: {opened}"


class TestTheTopBarClipsNothing:
    @pytest.mark.parametrize("network", ["Default", "Lab"])
    def test_c4283_no_text_in_the_bar_is_cut_at_1366(self, served, network):
        """C4283 (the Templates shot at 1366 px, 2026-11-26): with the network named "Default"
        the bar cut "Integrations not probed yet" to "…yei" and the person's name to
        "test-pers…". Every text the bar draws at 1366 px is whole, whatever the network's
        name (fields left out: a field's own text scrolls inside it)."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1366, "height": 1000})
        b.go(srv.url(f"/v2/templates?list={network}"))
        # A boolean, never the element: the AI chip is redrawn live, and an element returned
        # to WebDriver after its redraw is a stale reference (CI #2948, C4668).
        b.wait_for("return !!(document.querySelector('.topbar .net-label') && "
                   "document.querySelector('#nmas-ai .ai-chip'))", 10)
        cut = (
            "var out=[], seen=0; document.querySelectorAll('.topbar *').forEach(function(e){"
            "if (!e.getClientRects().length || /^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName))"
            " return; if (!e.textContent.trim()) return; seen++;"
            "var s=getComputedStyle(e);"
            "if (s.overflow === 'visible' && s.overflowX === 'visible') return;"
            "if (e.scrollWidth > e.clientWidth + 1) out.push((e.className || e.tagName) + ': '"
            " + e.textContent.trim().slice(0, 60) + ' (' + e.scrollWidth + ' > '"
            " + e.clientWidth + ')');}); return {cut: out, seen: seen,"
            " net: document.querySelector('.topbar .net-pick summary').textContent.trim(),"
            " open: document.querySelector('.topbar .net-pick').open};")
        got = b.js(cut)
        assert network in got["net"], got
        assert got["seen"] >= 5, got                                        # the floor
        assert got["cut"] == [], f"the bar cuts its own text at 1366 px: {got['cut']}"
        # Pressed, the network picker opens its list of networks, and still nothing is cut.
        b.click(".topbar .net-pick summary")
        b.wait_for("return !document.querySelector('#net-pick-list .menu-note') || "
                   "!/Reading the networks/.test(document.querySelector('#net-pick-list')"
                   ".textContent)", 10)
        got = b.js(cut)
        assert got["open"], got
        assert got["cut"] == [], f"open, the picker cuts its own text: {got['cut']}"


class TestTheTemplatesTableStacksAtPhoneWidth:
    def test_c1060_each_template_is_a_block_its_words_whole(self, served):
        """C1060 (the operator, W2, 2026-10-17, step 41): at phone width the Templates table
        broke its words mid-word. Below 700 px each template is a block, each cell under its
        column's name, the table fitting its card, and no word of a cell but the template's
        path (one long token) is broken across lines."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 488, "height": 900})
        b.go(srv.url("/v2/templates?list=Lab"))
        # The network has no library yet: Seed the library…, confirmed, draws its table.
        b.wait_for("return !!document.querySelector(\"#tpl-table a[data-op='edit-template']\")",
                   10)
        b.click("#tpl-table a[data-op='edit-template']")
        b.wait_for("return !!document.querySelector('#tpl-card .op-confirm')", 10)
        b.click("#tpl-card .op-confirm")
        b.wait_for("return !!document.querySelector('.tpl-table tbody tr')", 15)
        got = b.js(
            "var t=document.querySelector('.tpl-table'), w=t.closest('.card'),"
            " rows=t.querySelectorAll('tbody tr'), broken=[];"
            "t.querySelectorAll('tbody td[data-l]:not(.mono)').forEach(function(td){"
            " var walk=document.createTreeWalker(td, NodeFilter.SHOW_TEXT), n;"
            " while ((n=walk.nextNode())) { n.textContent.split(/(\\s+)/).reduce(function(at, part){"
            "  if (part.trim()) { var r=document.createRange(); r.setStart(n, at);"
            "   r.setEnd(n, at + part.length); if (r.getClientRects().length > 1)"
            "   broken.push(td.getAttribute('data-l') + ': ' + part); }"
            "  return at + part.length; }, 0); } });"
            "return {inner: window.innerWidth, rows: rows.length, broken: broken,"
            " blocks: Array.prototype.filter.call(rows, function(r){"
            "  return getComputedStyle(r).display === 'block'; }).length,"
            " labelled: t.querySelectorAll('tbody td[data-l=Platform]').length,"
            " scroll: w.scrollWidth, client: w.clientWidth};")
        assert got["inner"] < 700 and got["rows"] >= 1, got
        assert got["blocks"] == got["rows"] == got["labelled"], got
        assert got["scroll"] <= got["client"] + 1, got
        assert got["broken"] == [], f"words broken across lines: {got['broken']}"


class TestTheChosenTabIsInView:
    def test_c4682_a_strip_wider_than_the_phone_scrolls_to_its_chosen_tab(self, served):
        """C4682 (seen in C1999's shots, 2026-12-28): at 390 px SDN's six tabs are wider than
        the screen, and the strip drew from its first tab, so Responses, the tab open, was
        out of view. Controllers open, Responses pressed: the strip is wider than its box (the
        case is reached), and the chosen tab ends inside the strip's box, the page itself not
        scrolled to show it."""
        srv, b = served
        # The phone's width as the top bar's tests draw it: the page in a 390 px frame (a
        # browser window has a minimum width wider than a phone).
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(srv.url("/v2/sdn?list=Lab"))
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.href; document.documentElement.appendChild(f);")
        ready = ("var d=document.getElementById('phone').contentDocument;"
                 "return d && d.readyState === 'complete' && !!d.querySelector('.sdn-tabs .tab.on')")
        b.wait_for(ready + " && d.querySelector('.sdn-tabs .tab.on').textContent.trim() =="
                   " 'Controllers'", 15)
        b.js("document.getElementById('phone').contentDocument"
             ".querySelector('.sdn-tabs a[href*=\"/responses\"]').click(); return 1")
        b.wait_for(ready + " && d.querySelector('.sdn-tabs .tab.on').textContent.trim() =="
                   " 'Responses'", 15)
        got = b.js(
            "var w=document.getElementById('phone').contentWindow, d=w.document,"
            " s=d.querySelector('.sdn-tabs'), t=s.querySelector('.tab.on'),"
            " a=s.getBoundingClientRect(), r=t.getBoundingClientRect();"
            "return {tab: t.textContent.trim(), scroll: s.scrollWidth, client: s.clientWidth,"
            " left: r.left - a.left, right: a.right - r.right, pageX: w.scrollX};")
        assert got["tab"] == "Responses", got
        assert got["scroll"] > got["client"], f"the strip fits at 390 px, so nothing is tested: {got}"
        assert got["left"] >= -1 and got["right"] >= -1, f"the chosen tab is out of view: {got}"
        assert got["pageX"] == 0, got


class TestTheDeviceMenuIsOnThePhone:
    def test_c4731_the_more_menu_opens_inside_the_phone(self, served):
        """C4731 (seen in C3717's shot at 390, 2026-12-31): the device's More menu is anchored
        to its button's right edge, and at phone width the button sits at the left, so the
        menu ran off the screen's left, its items cut. In a 390 px frame, More pressed: the
        menu is drawn (the case is reached), and its box lies inside the frame on both sides."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(srv.url("/v2/device/r2?list=Lab"))
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='800'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.href; document.documentElement.appendChild(f);")
        more = ("document.getElementById('phone').contentDocument"
                ".querySelector('.page-buttons + .menu-wrap')")
        b.wait_for("var d=document.getElementById('phone').contentDocument;"
                   "return d && d.readyState === 'complete' && !!d.querySelector("
                   "'.page-buttons + .menu-wrap button[aria-haspopup=menu]') && !!window.Alpine", 15)
        b.js(more + ".querySelector('button[aria-haspopup=menu]').click(); return 1")
        b.wait_for("return getComputedStyle(" + more + ".querySelector('.menu')).display != 'none'", 10)
        got = b.js(
            "var w=document.getElementById('phone').contentWindow, m=w.document.querySelector("
            "'.page-buttons + .menu-wrap .menu').getBoundingClientRect();"
            "return {left: m.left, right: m.right, width: m.width, frame: w.innerWidth};")
        assert got["width"] > 200, f"the menu is not drawn, so nothing is tested: {got}"
        assert got["left"] >= 0 and got["right"] <= got["frame"], f"the menu runs off the phone: {got}"


class TestTheMoreMenuIsGrouped:
    GROUPS = [
        ("Change what it runs", ["Start intent from saved config…", "Restore from…",
                                 "Remove lines…", "Run a privileged command…"]),
        ("Undo a change", ["Revert intent…", "Retry rolled-back change…"]),
        ("Startup and sign-in", ["Rotate credential…", "Persist", "Accept new host key…"]),
        ("Restart it", ["Reload…", "Declare a planned restart…", "Verify again…"]),
        ("Check and test it", ["Check drift now…", "Diagnose…", "Declare a fault drill…"]),
    ]

    def test_c3717_more_opens_on_five_groups_each_item_saying_when(self, served):
        """C3717 (board device-more; the operator's Part C review, 2026-11-14: "Capture,
        Persist and Check drift side by side and nothing saying which to use when"). More
        pressed at 1280: the open menu shows five headings in the board's order, each over its
        items, with Retire alone after them; a heading is no item (no menuitem role, hidden
        from a reader, who hears it as its group's name); every offered item and Save running
        config say on hover when to use them, and the three the review named say three
        different things."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/device/r2?list=Lab"))
        more = "document.querySelector('.page-buttons + .menu-wrap')"
        b.wait_for("return !!" + more + " && !!" + more + ".querySelector("
                   "'button[aria-haspopup=menu]') && !!window.Alpine", 15)
        b.js(more + ".querySelector('button[aria-haspopup=menu]').click(); return 1")
        b.wait_for("return getComputedStyle(" + more + ".querySelector('.menu')).display != 'none'", 10)
        got = b.js(
            "var m=" + more + ".querySelector('.menu'), groups=[], tail=[], titles={};"
            "function label(a){ var c=a.cloneNode(true);"
            " c.querySelectorAll('.sr-only').forEach(function(s){ s.remove(); });"
            " return c.textContent.trim(); }"
            "m.querySelectorAll('.menu-group').forEach(function(g){"
            " var h=g.querySelector('.menu-head'), r=h.getBoundingClientRect();"
            " groups.push({head: h.textContent.trim(), shown: r.height > 0,"
            "  named: g.getAttribute('aria-labelledby') === h.id && h.getAttribute('aria-hidden') === 'true',"
            "  item: h.getAttribute('role') === 'menuitem',"
            "  items: Array.from(g.querySelectorAll('[role=menuitem]')).map(label)}); });"
            "var last=m.querySelectorAll('.menu-group'); last=last[last.length-1];"
            "for (var n=last ? last.nextElementSibling : null; n; n=n.nextElementSibling)"
            " n.querySelectorAll('[role=menuitem]').forEach(function(a){ tail.push(label(a)); });"
            "m.querySelectorAll('a[role=menuitem]').forEach(function(a){"
            " titles[label(a)] = a.getAttribute('title') || ''; });"
            "var save=document.querySelector('.page-buttons a.btn[data-op=capture]');"
            "return {groups: groups, tail: tail, titles: titles,"
            " save: save ? [save.textContent.trim(), save.getAttribute('title')] : null};")
        assert [(g["head"], g["items"]) for g in got["groups"]] == self.GROUPS, got["groups"]
        assert all(g["shown"] and g["named"] and not g["item"] for g in got["groups"]), got["groups"]
        assert got["tail"] == ["Retire…"], got["tail"]
        titles = got["titles"]
        assert len(titles) >= 10, titles
        assert all(t and not t.startswith("Not offered") for t in titles.values()), titles
        assert got["save"] and got["save"][0] == "Save running config", got["save"]
        save, persist, drift = got["save"][1], titles["Persist"], titles["Check drift now…"]
        assert "saved config" in save and "changes nothing on the device" in save
        assert "startup on the device" in persist
        assert "departed from its saved config" in drift and "Reads only" in drift
        assert len({save, persist, drift}) == 3


class TestTwoLabelledFieldsStandApart:
    def test_c4686_the_loops_every_and_run_for_are_two_words(self, served):
        """C4686 (seen in C2941's shot, 2026-12-29): SDN › Responses' loop drew "every 10
        srun for": its two labelled fields in one flex line, the space between them dropped.
        Controllers open, Responses pressed: the second label starts at least a word's space
        after the first ends."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/sdn?list=Lab"))
        b.wait_for("return !!document.querySelector('.sdn-tabs a[href*=\"/responses\"]')", 10)
        b.js("document.querySelector('.sdn-tabs a[href*=\"/responses\"]').click(); return 1")
        b.wait_for("return !!document.querySelector('.sdn-loop form label + label')", 15)
        got = b.js(
            "var l=document.querySelectorAll('.sdn-loop form label');"
            "return {first: l[0].textContent.trim(), second: l[1].textContent.trim().slice(0, 7),"
            " gap: l[1].getBoundingClientRect().left - l[0].getBoundingClientRect().right};")
        assert got["first"].startswith("every") and got["second"] == "run for", got
        assert got["gap"] >= 4, f"the two fields run together: {got}"

    def test_c4687_no_rule_s_name_is_broken_inside_a_word(self, served):
        """C4687 (seen in C2941's shot, 2026-12-29): the detection rules' first column drew
        "Unauthoris / ed flow" at 1440, a word broken across lines. Controllers open,
        Responses pressed: every word of every rule's name lies on one line."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/sdn?list=Lab"))
        b.wait_for("return !!document.querySelector('.sdn-tabs a[href*=\"/responses\"]')", 10)
        b.js("document.querySelector('.sdn-tabs a[href*=\"/responses\"]').click(); return 1")
        b.wait_for("return !!document.querySelector('.sdn-rules tbody td')", 15)
        got = b.js(
            "var cells=document.querySelectorAll('.sdn-rules tbody tr > td:first-child'),"
            " broken=[], names=[];"
            "cells.forEach(function(td){ names.push(td.textContent.trim());"
            " var walk=document.createTreeWalker(td, NodeFilter.SHOW_TEXT), n;"
            " while ((n=walk.nextNode())) { n.textContent.split(/(\\s+)/).reduce(function(at, w){"
            "  if (w.trim()) { var r=document.createRange(); r.setStart(n, at);"
            "   r.setEnd(n, at + w.length); if (r.getClientRects().length > 1) broken.push(w); }"
            "  return at + w.length; }, 0); } });"
            "return {names: names, broken: broken};")
        assert "Unauthorised flow" in got["names"], got
        assert got["broken"] == [], f"words broken across lines: {got}"


class TestADiagnosisIsInsetInItsCard:
    def test_c4684_its_when_line_is_inset_and_its_help_mark_stands_apart(self, served):
        """C4684 (seen in C2583's shot, 2026-12-29): a diagnosis's card drew its when, who and
        how many commands line against the card's left edge, where every part is inset, and
        its Run again's help mark touching Open in History (a whitespace-stripping comment
        between them). The recorded diagnosis (tests/test_heal_diagnose_v2.py `FAKE`) as its
        job's card, drawn into r2's page by htmx as Diagnose… draws it."""
        from modules.nsot import capture_job
        from tests.test_heal_diagnose_v2 import FAKE

        srv, b = served
        job = capture_job.start("Lab", "diagnosing r2", "operator@example.com",
                                lambda _j: dict(FAKE), kind="diagnosis")
        assert capture_job.wait(job, 10)
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/device/r2?list=Lab"))
        b.wait_for("return !!window.htmx && !!document.getElementById('tab-body')", 10)
        b.js(f"htmx.ajax('GET', '/v2/device/r2/diagnose/job/{job}?back=overview&list=Lab',"
             " '#tab-body'); return 1")
        b.wait_for("return !!document.querySelector('#device-op .op-sub')", 10)
        got = b.js(
            "var c=document.getElementById('device-op').getBoundingClientRect(),"
            " s=document.querySelector('#device-op .op-sub'), r=s.getBoundingClientRect(),"
            " text=document.createRange(); text.selectNodeContents(s);"
            "var t=text.getBoundingClientRect(),"
            " links=Array.from(document.querySelectorAll('#device-op a'))"
            ".filter(function(a){return a.textContent.trim()==='Open in History';}),"
            " how=links.length && links[0].previousElementSibling;"
            "return {inset: t.left - c.left, said: s.textContent.indexOf('device commands') >= 0,"
            " gap: links.length && how ? links[0].getBoundingClientRect().left"
            " - how.getBoundingClientRect().right : null};")
        assert got["said"], got
        assert got["inset"] >= 16, f"the line is against the card's edge: {got}"
        assert got["gap"] is not None and got["gap"] >= 2, f"the help mark touches the link: {got}"


class TestADiagnosisNoticeIsInsetInItsCard:
    def test_c4688_a_card_s_notice_stands_off_the_card_s_edges(self, served):
        """C4688: Diagnose…'s closing card draws its notice (a job this server no longer holds,
        a refusal, a failure) straight in the card, outside any part. A job id this server
        holds no record of, its card drawn into r2's page by htmx as Diagnose… draws it: the
        notice stands at least 12 px in from the card's left and right edges."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/device/r2?list=Lab"))
        b.wait_for("return !!window.htmx && !!document.getElementById('tab-body')", 10)
        b.js("htmx.ajax('GET', '/v2/device/r2/diagnose/job/" + "0" * 32
             + "?back=overview&list=Lab', '#tab-body'); return 1")
        b.wait_for("return !!document.querySelector('#device-op > .notice')", 10)
        got = b.js(
            "var c=document.getElementById('device-op').getBoundingClientRect(),"
            " n=document.querySelector('#device-op > .notice'), r=n.getBoundingClientRect();"
            "return {left: r.left - c.left, right: c.right - r.right,"
            " said: n.textContent.trim().slice(0, 60)};")
        assert "diagnosis job" in got["said"], got
        assert got["left"] >= 12 and got["right"] >= 12, f"the notice is on the card's edge: {got}"


class TestARefusedControlReadsAsASentence:
    def test_c4694_a_long_reason_wraps_under_its_control_s_name(self, served):
        """C4694 (seen in C2858's shots, 2026-12-29): a refused control's long reason stood as a
        centred column beside its name. In a 390 px frame, Controllers open and Apps pressed:
        Add an app as a Draft…, refused with its reason on it, wraps (the case is reached), its
        name on its first line from the button's left edge, never centred beside the reason."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(srv.url("/v2/sdn?list=Lab"))
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.href; document.documentElement.appendChild(f);")
        doc = "var d=document.getElementById('phone').contentDocument;"
        b.wait_for(doc + "return d && d.readyState === 'complete' &&"
                   " !!d.querySelector('.sdn-tabs a[href*=\"/apps\"]')", 15)
        b.js(doc + "d.querySelector('.sdn-tabs a[href*=\"/apps\"]').click(); return 1")
        b.wait_for(doc + "return !!(d && d.querySelector('button[data-refused][data-op]'))", 15)
        got = b.js(
            doc + "var btn=Array.prototype.filter.call(d.querySelectorAll('button[data-refused]'),"
            " function (e) { return /Add an app/.test(e.textContent); })[0];"
            "if (!btn) return {found: false};"
            "var walker=d.createTreeWalker(btn, NodeFilter.SHOW_TEXT), n, first=null;"
            "while ((n=walker.nextNode())) { if (n.textContent.trim() &&"
            " n.parentElement.offsetParent !== null) { first=n; break; } }"
            "var r=d.createRange(); r.selectNodeContents(first);"
            "var rects=r.getClientRects(), t=rects[0], bb=btn.getBoundingClientRect(),"
            " pad=parseFloat(getComputedStyle(btn).paddingTop);"
            "return {found: true, name: first.textContent.trim(), lines: rects.length,"
            " height: bb.height, top: t.top - bb.top - pad, left: t.left - bb.left};")
        assert got["found"], got
        assert got["height"] > 50, f"the reason fits on one line, so nothing is tested: {got}"
        assert got["name"].startswith("Add an app") and got["lines"] == 1, got
        assert got["top"] <= 4, f"the name is centred beside its reason: {got}"
        assert got["left"] <= 20, f"the name does not start at the button's left: {got}"


class TestAFieldsNameIsBesideItsField:
    def test_c4691_the_code_repository_s_fields_stand_under_one_another(self, served):
        """C4691 (seen in C2858's shot, 2026-12-29): the Code repository card drew each field
        (its name, its box and its hints, one label) as one cell of the form's two columns:
        Location 170 px wide, Branch beside it, Who may publish's choice cut. A location with a
        user part typed and Save pressed (refused, what was typed kept): each name sits left
        of its box, the boxes one under another at one left edge, each at least 300 px wide."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/settings/network/Lab?tab=network"))
        b.wait_for("return !!document.querySelector('#code-repo-card input[name=location]')", 10)
        b.js("var i=document.querySelector('#code-repo-card input[name=location]');"
             "i.value='https://someone@code.example.invalid/x.git';"
             "document.querySelector('#code-repo-card button[data-op=\"code-repository\"]')"
             ".click(); return 1")
        b.wait_for("return document.querySelector('#code-repo-card') &&"
                   " /carries a user part/.test("
                   "document.querySelector('#code-repo-card').textContent) &&"
                   " !document.querySelector('#code-repo-card [aria-busy=\"true\"]')", 15)
        got = b.js(
            "var c=document.querySelector('#code-repo-card');"
            "function box(s){var e=c.querySelector(s); return e && e.getBoundingClientRect();}"
            "var loc=box('input[name=location]'), br=box('input[name=branch]'),"
            " rev=box('select[name=review]'),"
            " name=c.querySelector('input[name=location]').closest('label')"
            ".querySelector('.set-label').getBoundingClientRect();"
            "return {typed: c.querySelector('input[name=location]').value,"
            " left: [loc.left, br.left, rev ? rev.left : loc.left],"
            " widths: [loc.width, br.width, rev ? rev.width : loc.width],"
            " below: br.top - loc.bottom, beside: loc.left - name.right};")
        assert got["typed"].startswith("https://someone@"), f"what was typed was lost: {got}"
        assert max(got["left"]) - min(got["left"]) < 1, f"the boxes do not share an edge: {got}"
        assert min(got["widths"]) >= 300, f"a field is squeezed: {got}"
        assert got["below"] > 0, f"Branch is not under Location: {got}"
        assert got["beside"] >= 8, f"the name is not beside its box: {got}"


class TestWhatAIMaySendStacksOnAPhone:
    def test_c4693_each_class_s_words_take_the_phone_s_width(self, served):
        """C4693 (seen in C2858's shot at 390, 2026-12-29): What AI may send drew its What
        column a few letters wide ("the netwo / rk model"), its words running down the page.
        In a 390 px frame, Integrations open and Network pressed in the side menu: the table
        stacks, each class's words at least 300 px wide."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(srv.url("/v2/settings/network/Lab?tab=integrations"))
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.href; document.documentElement.appendChild(f);")
        doc = "var d=document.getElementById('phone').contentDocument;"
        b.wait_for(doc + "return d && d.readyState === 'complete' &&"
                   " Array.prototype.some.call(d.querySelectorAll('.set-menu-i'),"
                   " function (a) { return a.textContent.trim() === 'Network'; })", 15)
        b.js(doc + "Array.prototype.filter.call(d.querySelectorAll('.set-menu-i'),"
             " function (a) { return a.textContent.trim() === 'Network'; })[0].click(); return 1")
        b.wait_for(doc + "return !!(d && d.querySelector('#ai-classes td[data-l=\"What\"]'))", 15)
        got = b.js(doc + "var c=d.querySelectorAll('#ai-classes td[data-l=\"What\"]');"
                   "return {n: c.length, widths: Array.prototype.map.call(c,"
                   " function (e) { return Math.round(e.getBoundingClientRect().width); }),"
                   " frame: d.documentElement.clientWidth};")
        assert got["n"] >= 2 and got["frame"] <= 400, got
        assert min(got["widths"]) >= 300, f"a class's words are squeezed: {got}"


class TestAManualPageReadsFirstOnAPhone:
    def test_c4703_the_page_pressed_comes_before_the_list_of_pages(self, served):
        """C4703 (C1302's shot `help-page-390-first`): at phone width a manual page drew the
        manual's list of some seventy pages above the page asked for, so the first screen was
        the list alone. In a 390 px frame, another page pressed in the list: its title is on
        the first screen and above the list."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(srv.url("/v2/help/installation-settings"))
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.href; document.documentElement.appendChild(f);")
        doc = "var d=document.getElementById('phone').contentDocument;"
        b.wait_for(doc + "return d && d.readyState === 'complete' &&"
                   " !!d.querySelector('a.helpnav-item[href=\"/v2/help/records-database\"]')", 15)
        b.js(doc + "d.querySelector('a.helpnav-item[href=\"/v2/help/records-database\"]')"
             ".click(); return 1")
        b.wait_for(doc + "return d && d.readyState === 'complete' && !!d.querySelector("
                   "'a.helpnav-item.on[href=\"/v2/help/records-database\"]')", 15)
        got = b.js(doc + "var t=d.querySelector('.manual-title'), n=d.querySelector('.helpnav');"
                   "return {title: Math.round(t.getBoundingClientRect().top),"
                   " list: Math.round(n.getBoundingClientRect().top),"
                   " frame: d.documentElement.clientWidth, high: d.documentElement.clientHeight};")
        assert got["frame"] <= 400, got
        assert got["title"] < got["list"], f"the list of pages comes before the page: {got}"
        assert got["title"] < got["high"], f"the page's title is not on the first screen: {got}"


class TestAGatesActionIsOneLine:
    def test_c4702_each_action_s_name_stands_on_one_line(self, served):
        """C4702 (C1302's shot `settings-installation-access-page-1280`): Settings › Access and
        identity's gates table squeezed its Action column until a word broke inside itself
        ("Approv / e", "Confir / m"). At 1280, Access and identity pressed in the side menu:
        each action's name is one line."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/settings/installation"))
        b.wait_for("return Array.prototype.some.call(document.querySelectorAll('.set-menu-i'),"
                   " function (a) { return a.textContent.trim() === 'Access and identity'; })",
                   15)
        b.js("Array.prototype.filter.call(document.querySelectorAll('.set-menu-i'),"
             " function (a) { return a.textContent.trim() === 'Access and identity'; })[0]"
             ".click(); return 1")
        b.wait_for("return document.querySelectorAll('#card-gates tbody tr').length >= 5", 15)
        lines = b.js("return Array.prototype.map.call(document.querySelectorAll("
                     "'#card-gates tbody td:first-child'), function (td) {"
                     " var r = document.createRange(); r.selectNodeContents(td);"
                     " var tops = {}; Array.prototype.forEach.call(r.getClientRects(),"
                     " function (q) { tops[Math.round(q.top)] = 1; });"
                     " return [td.textContent.trim(), Object.keys(tops).length]; })")
        assert len(lines) >= 5, lines
        assert all(n == 1 for _name, n in lines), f"an action's name broke over lines: {lines}"


class TestALongLineShapeKeepsItsApprove:
    @pytest.mark.parametrize("width", [1280, 390])
    def test_c3901_approve_stands_inside_the_card_under_the_shape(self, served, width,
                                                                 monkeypatch):
        """C3901 (the operator, 2026-11-17, approving three shapes): a waiting shape's long
        description pushed "Approve the shape" off the card to the right, and one entry drew
        as a column of one word a line at the page's edge. The shapes' one drawing
        (`_line_shapes.html`, on an incident's card and Self-healing's Fixes) keeps each
        shape's Approve inside its card, on its own line under the words, at desktop and
        phone width."""
        from modules import config
        from modules.nsot import command_policy as POL

        srv, b = served
        # The lab moves the network's folder for writers (`get_list_data_dir`, test_capture's
        # lab); the shape store is read where it is written, as in the product.
        monkeypatch.setattr(config, "list_data_path", lambda name: config.get_list_data_dir(name))
        why = ("the fix needs the interface's description set to name the far end of the link "
               "so the next person reading the configuration knows which circuit it carries, "
               "and no measured shape sets a description under an interface yet")
        assert POL.propose("Lab", "cisco_ios",
                           "interface {interface} > description {description_of_the_far_end}",
                           by="ai:fixit", why=why)["ok"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 1000})
        b.go(srv.url("/v2/fixes?list=Lab"))
        b.wait_for("return document.querySelector('#fix-shapes [data-shape] button')", 10)
        got = b.js(
            "var li=document.querySelector('#fix-shapes [data-shape]'),"
            " card=li.closest('section'), btn=li.querySelector('button'),"
            " c=card.getBoundingClientRect(), l=li.getBoundingClientRect(),"
            " t=btn.getBoundingClientRect(), words=document.createRange();"
            # The words are everything before the control: their LAST line's bottom, so Approve
            # drawn at the end of the words' last line is not "under" them.
            " words.setStart(li, 0); words.setEndBefore(li.querySelector('.op-act'));"
            " var rs=words.getClientRects(), wb=0;"
            " for (var i=0; i<rs.length; i++) if (rs[i].width) wb=Math.max(wb, rs[i].bottom);"
            "return {card: [c.left, c.right], li: [l.left, l.right], btn: [t.left, t.right,"
            " t.top], words_bottom: wb, page: [document.documentElement.scrollWidth,"
            " document.documentElement.clientWidth]};")
        (cl, cr), (ll, lr), (bl, br, bt) = got["card"], got["li"], got["btn"]
        assert cl - 1 <= bl and br <= cr + 1, f"Approve is outside its card: {got}"
        assert lr - ll >= (cr - cl) * 0.6, f"the shape's words are squeezed: {got}"
        assert bt >= got["words_bottom"] - 1, f"Approve is not under the shape: {got}"
        assert got["page"][0] <= got["page"][1], f"the page scrolls sideways: {got}"
        # Pressed, Approve's answer is drawn in place, inside the page's width.
        b.click("#fix-shapes [data-shape] button")
        b.wait_for("return !!document.querySelector('#fix-shapes .set-result')", 10)
        after = b.js("return [document.documentElement.scrollWidth,"
                     " document.documentElement.clientWidth,"
                     " document.querySelector('#fix-shapes .set-result').textContent.trim()]")
        assert after[2], after
        assert after[0] <= after[1], f"the answer scrolls the page sideways: {after}"


class TestNoOneLineRowOverflows:
    @pytest.mark.parametrize("width", [1366, 500])
    def test_every_cell_ends_inside_its_row(self, served, width):
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 1000})
        problems = []
        for page in ("/v2/history", "/v2/history?tab=baselines",
                     "/v2/device/r2?tab=history"):
            b.go(srv.url(page))
            b.wait_for("return document.querySelector('.hist-sum, .tl-sum')", 10)
            got = b.js(
                "var out=[]; document.querySelectorAll('.hist-sum, .tl-sum').forEach(function(s){"
                "var R=s.getBoundingClientRect().right;"
                # Anything DRAWN past the row: a descendant whose box runs on is not drawn there
                # when something between it and the row clips it (a cell's ellipsis).
                "function clipped(e){for (var p=e.parentElement; p && p!==s; p=p.parentElement)"
                " if (getComputedStyle(p).overflowX!=='visible') return true; return false;}"
                "s.querySelectorAll('*').forEach(function(e){if (clipped(e)) return;"
                "var r=e.getBoundingClientRect();"
                "if (r.width && r.right > R + 1) out.push((e.className||e.tagName)+' '+"
                "Math.round(r.right)+'>'+Math.round(R)+': '+(e.textContent||'').slice(0,40));});});"
                "return out;")
            problems += [f"{page} at {width}: {p}" for p in got]
        assert not problems, "\n".join(problems)
        assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'

    def test_a_long_decision_stays_one_line_with_the_whole_of_it_under_its_row(self, served):
        """The timeline's line is one line (C369): a denied decision's 80-character words run to
        the What cell's edge and no further; the whole decision opens under the row."""
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        srv, b = served
        b.go(srv.url("/v2/history"))
        b.wait_for("return document.querySelector('.hist-tl .hist-sum')", 10)
        h = b.js("var s=document.querySelector('.hist-tl .hist-sum'); return [s.getBoundingClientRect()"
                 ".height, s.querySelector('.hist-what').getBoundingClientRect().height]")
        assert h[0] < 40 and h[1] < 30, h
        assert b.js("return document.querySelectorAll('.hist-tl .hist-sum')[1]"
                    ".querySelector('.hist-dev').textContent.trim()") == "9 devices"
        assert DENIED in b.js("return document.querySelector('.hist-row .hist-detail').textContent")
        assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'

    def test_a_devices_own_history_tab_has_no_device_column_and_its_cells_line_up(self, served):
        """The operator, 2026-11-13: "no Device column on a device's own History tab". The tab
        draws When, Kind, What and Who, each cell under its heading; pressed, a row opens its
        record under the line and the line's cells stay where they were. The History page
        keeps the Device column, its cells under their headings too."""
        srv, b = served
        cells = ("var list = document.querySelector('.hist-tl');"
                 "var left = function (el) { return Math.round(el.getBoundingClientRect().left); };"
                 "var head = Array.from(list.querySelector('.hist-head').children);"
                 "var row = Array.from(list.querySelector('.hist-sum').children);"
                 "return {heads: head.map(function (c) { return c.textContent; }),"
                 " head_x: head.map(left), cells: row.map(function (c) {"
                 " return c.className.split(' ')[0]; }), cell_x: row.map(left),"
                 " what_w: Math.round(list.querySelector('.hist-what').getBoundingClientRect().width)}")
        b.go(srv.url("/v2/device/r2?tab=history"))
        b.wait_for("return document.querySelector('.hist-tl .hist-sum')", 10)
        tab = b.js(cells)
        assert tab["heads"] == ["", "When", "Kind", "What", "Who"], tab
        assert tab["cells"] == ["hist-when", "hist-kind", "hist-what", "hist-who"], tab
        # The line's marker takes the first column; each cell then sits under its heading.
        assert tab["cell_x"] == tab["head_x"][1:], tab
        # What takes the width the Device column had: the list's one flexible column, not a
        # fixed narrow one (96 px was the Device column's).
        assert tab["what_w"] > 300, tab
        assert b.js("return document.querySelector('.hist-tl .hist-row').open") is False
        b.click(".hist-tl .hist-sum")
        b.wait_for("return document.querySelector('.hist-tl .hist-row').open", 5)
        assert LONG_NOTE in b.js("return document.querySelector('.hist-row .hist-detail')"
                                 ".textContent")
        # Opened, the line's cells are still under their headings (the page grew a scrollbar,
        # which narrows the list: the last column moves with its heading, never apart).
        opened = b.js(cells)
        assert opened["cell_x"] == opened["head_x"][1:], opened
        assert opened["cell_x"][:3] == tab["cell_x"][:3], "the opened row's line did not move"
        b.go(srv.url("/v2/history"))
        b.wait_for("return document.querySelector('.hist-tl .hist-sum')", 10)
        page = b.js(cells)
        assert page["heads"] == ["", "When", "Kind", "Device", "What", "Who"], page
        assert page["cells"] == ["hist-when", "hist-kind", "hist-dev", "hist-what", "hist-who"]
        assert page["cell_x"] == page["head_x"][1:], page

    def test_a_clock_is_never_broken_across_lines_by_a_narrow_column(self, served):
        """The review, 2026-11-13: Logs at 1280 px drew its Received time as "15:19:1" over
        "8", a cell that breaks anywhere being narrower than the time. A clock is one token:
        in a cell 30 px wide that breaks anywhere it stays on one line, where the same words
        outside a clock break (the measure is shown able to see)."""
        srv, b = served
        # The stylesheet's own rule, measured on an empty document that loads it: no page's
        # data is needed to say what a clock does in a narrow cell.
        b.go("about:blank")
        b.js("var l = document.createElement('link'); l.rel = 'stylesheet'; l.id = 'css';"
             "l.href = arguments[0]; document.head.appendChild(l);"
             "document.body.appendChild(document.createElement('main')); return 1",
             srv.url("/static/css/nmas-v2.css"))
        # Loaded: the link has its sheet, and a rule other than the one measured applies
        # (`.sr-only`, which takes an element out of the flow).
        b.wait_for("return !!document.getElementById('css').sheet", 10)
        assert b.js("var s = document.createElement('span'); s.className = 'sr-only';"
                    "document.body.appendChild(s);"
                    "return getComputedStyle(s).position") == "absolute"
        lines = b.js(
            "var out = {};"
            "[['clock', 'time', 'clock'], ['plain', 'span', '']].forEach(function (k) {"
            "  var cell = document.createElement('div'), t = document.createElement(k[1]);"
            "  cell.style.width = '30px'; cell.style.overflowWrap = 'anywhere';"
            "  cell.style.fontFamily = 'monospace'; cell.style.fontSize = '12.5px';"
            "  t.className = k[2]; t.textContent = '15:19:18';"
            "  cell.appendChild(t); document.querySelector('main').appendChild(cell);"
            "  out[k[0]] = t.getClientRects().length; });"
            "return out")
        assert lines["plain"] > 1, ("the cell does break words this long", lines)
        assert lines["clock"] == 1, lines


class TestTheTopBarFits:
    @pytest.mark.parametrize("width", [320, 360, 390, 430, 500, 768, 1024, 1280])
    def test_every_item_on_the_screen_and_the_avatar_shown(self, served, width):
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(srv.url("/v2/devices"))
        b.wait_for("return !!window.Alpine", 10)
        b.js(f"var f=document.createElement('iframe'); f.id='phone'; f.width='{width}';"
             "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.href; document.documentElement.appendChild(f);")
        b.wait_for("var d=document.getElementById('phone').contentDocument;"
                   "return d && d.querySelector('.topbar #nmas-strip .strip-item')"
                   " && d.querySelector('.topbar .update-pill')", 15)
        got = b.js(
            "var w=document.getElementById('phone').contentWindow, d=w.document;"
            "var bar=d.querySelector('.topbar'), W=w.innerWidth, out=[];"
            "Array.from(bar.children).forEach(function(e){var r=e.getBoundingClientRect();"
            "if (w.getComputedStyle(e).display!=='none' && r.right > W + 0.5)"
            " out.push((e.className||e.tagName)+' ends at '+Math.round(r.right)+' of '+W);});"
            "var who=d.getElementById('nmas-who').getBoundingClientRect();"
            "var jump=d.querySelector('.jump').getBoundingClientRect();"
            "var btn=d.querySelector('.jump-btn').getBoundingClientRect();"
            "var st=d.querySelector('#nmas-status > summary').getBoundingClientRect();"
            "return {inner: W, over: out, scroll: d.documentElement.scrollWidth,"
            " who: [Math.round(who.left), Math.round(who.right), who.width],"
            " jump: Math.round(jump.width), btn: [Math.round(btn.right), btn.width],"
            " status: [Math.round(st.right), st.width]};")
        # Premise corrected (C4452, docs/UX_FORK.md step 2): Update available is a line of the
        # top bar's Status menu, so it is on the screen once that menu is opened.
        pill = b.js("var w=document.getElementById('phone').contentWindow, d=w.document;"
                    "d.getElementById('nmas-status').open = true;"
                    "var r=d.querySelector('.update-pill').getBoundingClientRect();"
                    "return [Math.round(r.left), Math.round(r.right), r.width];")
        b.js("document.getElementById('phone').contentDocument"
             ".getElementById('nmas-status').open = false; return 1")
        assert got["inner"] == width, got
        assert not got["over"], got
        assert got["who"][2] > 0 and got["who"][1] <= width, ("the avatar is not on the screen", got)
        if width <= 640:
            # Board B (C537): at phone width the box is its button, on the screen...
            assert got["jump"] == 0 and 0 < got["btn"][1] and got["btn"][0] <= width, (
                "the go-to button is not on the screen", got)
            # ...and opens the box the screen's width under the bar, its input focused.
            b.js("document.getElementById('phone').contentDocument"
                 ".querySelector('.jump-btn').click(); return 1")
            b.wait_for("var d=document.getElementById('phone').contentDocument;"
                       "return d.activeElement && d.activeElement.name === 'name'", 5)
            box = b.js("var w=document.getElementById('phone').contentWindow;"
                       "var r=w.document.querySelector('.jump').getBoundingClientRect();"
                       "return [Math.round(r.left), Math.round(r.right), r.width];")
            assert box[0] >= 0 and box[1] <= width and box[2] >= width - 60, (
                "the opened box is not the screen's width", box)
        else:
            assert got["jump"] >= 60, ("the search box gave way to nothing usable", got)
        assert got["status"][1] > 0 and got["status"][0] <= width, ("Status not shown", got)
        assert pill[2] > 0 and pill[0] >= 0 and pill[1] <= width, (
            "Update available not shown in the Status menu", pill)


    @pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1280])
    def test_the_in_progress_chip_fits_and_its_list_opens_on_the_screen(self, served, width,
                                                                        monkeypatch):
        """C537 (boards A and B): the chip at its widest (two running, one failed and one done
        at once) beside everything else the bar carries, and its list, opened, on the screen.
        The running rows are two real holds; the finished ones two kept jobs whose cards say
        how they ended."""
        from modules import device_actions
        from modules.nsot import capture_job
        from modules.nsot import device_ops as D

        srv, b = served
        monkeypatch.setattr("modules.integration_groups.network_names", lambda: ["Lab"])
        done = [{"job": j, "list": "Lab", "device": d, "card": c, "kind": c, "state": "done",
                 "actor": "ops@example.com", "started_at": 1.0e9, "finished_at": 1.0e9 + 60,
                 "opened": set()} for j, d, c in (("j1", "r6", "deploy"), ("j2", "r2", "rotate"))]
        monkeypatch.setattr(capture_job, "card_jobs", lambda now=None: done)
        monkeypatch.setattr(device_actions, "job_card", lambda ref, host, card, job: (
            {"state": "result", "level": "danger", "words": "rolled back"} if card == "deploy"
            else {"state": "result", "level": "ok", "words": "rotated and persisted"}))
        D.acquire("Lab", "r2", "rotate", "a-person-with-a-long-name@example.com")
        D.acquire("Lab", "r6", "deploy", "ops@example.com")
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
            b.go(srv.url("/v2/devices"))
            b.wait_for("return !!window.Alpine", 10)
            b.js(f"var f=document.createElement('iframe'); f.id='phone'; f.width='{width}';"
                 "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
                 "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
                 "f.src=location.href; document.documentElement.appendChild(f);")
            b.wait_for("var d=document.getElementById('phone').contentDocument;"
                       "return d && d.querySelector('.topbar .ip-chip')"
                       " && d.querySelector('.topbar .update-pill') && d.defaultView.Alpine", 15)
            b.js("document.getElementById('phone').contentDocument"
                 ".querySelector('#nmas-in-progress summary').click(); return 1")
            got = b.js(
                "var w=document.getElementById('phone').contentWindow, d=w.document;"
                "var bar=d.querySelector('.topbar'), W=w.innerWidth, out=[], widths=[];"
                "Array.from(bar.children).forEach(function(e){var r=e.getBoundingClientRect();"
                "if (w.getComputedStyle(e).display!=='none') widths.push((e.className||e.tagName)"
                "+' '+Math.round(r.width));"
                "if (w.getComputedStyle(e).display!=='none' && r.right > W + 0.5)"
                " out.push((e.className||e.tagName)+' ends at '+Math.round(r.right)+' of '+W);});"
                "out = out.length ? out.concat(widths) : out;"
                "var chip=d.querySelector('.ip-chip').getBoundingClientRect();"
                "var menu=d.querySelector('.ip-menu').getBoundingClientRect();"
                "var who=d.getElementById('nmas-who').getBoundingClientRect();"
                "return {inner: W, over: out, chip: [Math.round(chip.left), Math.round(chip.right),"
                " chip.width], menu: [Math.round(menu.left), Math.round(menu.right), menu.height],"
                " who: [Math.round(who.right), who.width],"
                " rows: d.querySelectorAll('.ip-menu .ip-row').length,"
                " label: d.querySelector('.ip-chip').getAttribute('aria-label')};")
        finally:
            D.release("Lab", "r6")
            D.release("Lab", "r2")
        assert got["inner"] == width, got
        assert got["label"] == "In progress: 2 running; 1 failed; 1 done", got
        assert not got["over"], "; ".join(got["over"])
        assert got["chip"][2] > 0 and got["chip"][1] <= width, ("the chip is off the screen", got)
        assert got["who"][1] > 0 and got["who"][0] <= width, ("the avatar is off the screen", got)
        assert got["menu"][2] > 0 and got["menu"][0] >= 0 and got["menu"][1] <= width, (
            "its list runs off the screen", got)
        assert got["rows"] == 4, got

    @pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1024, 1280])
    def test_the_ai_chip_fits_at_its_widest_and_its_panel_opens_on_the_screen(
            self, served, width, monkeypatch):
        """Boards AI1 and AI2 (C1843): the AI chip at its widest (a three-figure day with nine
        background features on and "no cap" in full; $888.88 compact) beside In progress (a
        rotation running, a deploy rolled back) and Update available, every item on the screen;
        pressed, its panel is read (the panel's own head drawn in it) and lies on the screen;
        Esc closes it."""
        from modules import device_actions
        from modules.ai import spend_view
        from modules.nsot import capture_job
        from modules.nsot import device_ops as D

        srv, b = served
        monkeypatch.setattr("modules.integration_groups.network_names", lambda: ["Lab"])
        done = [{"job": "j1", "list": "Lab", "device": "r6", "card": "deploy", "kind": "deploy",
                 "state": "done", "actor": "ops@example.com", "started_at": 1.0e9,
                 "finished_at": 1.0e9 + 60, "opened": set()}]
        monkeypatch.setattr(capture_job, "card_jobs", lambda now=None: done)
        monkeypatch.setattr(device_actions, "job_card", lambda ref, host, card, job: {
            "state": "result", "level": "danger", "words": "rolled back"})
        monkeypatch.setattr(spend_view, "chip", lambda now=None, amounts=True: {
            "state": "on", "level": "neutral", "label": "AI $888.88 today · 9 background on",
            "text": "$888.88 today · 9 background on", "short": "$888.88", "no_cap": True,
            "title": "planted: the widest chip"})
        D.acquire("Lab", "r2", "rotate", "a-person-with-a-long-name@example.com")
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
            b.go(srv.url("/v2/devices"))
            b.wait_for("return !!window.Alpine", 10)
            b.js(f"var f=document.createElement('iframe'); f.id='phone'; f.width='{width}';"
                 "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
                 "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
                 "f.src=location.href; document.documentElement.appendChild(f);")
            b.wait_for("var d=document.getElementById('phone').contentDocument;"
                       "return d && d.querySelector('.topbar .ip-chip')"
                       " && d.querySelector('.topbar .update-pill')"
                       " && d.querySelector('#nmas-ai .ai-chip[data-state=\"on\"]')"
                       " && d.defaultView.Alpine", 15)
            b.js("document.getElementById('phone').contentDocument"
                 ".querySelector('#nmas-ai').click(); return 1")
            b.wait_for("var d=document.getElementById('phone').contentDocument;"
                       "return !!d.querySelector('#nmas-ai-panel .ai-head')", 10)
            got = b.js(
                "var w=document.getElementById('phone').contentWindow, d=w.document;"
                "var bar=d.querySelector('.topbar'), W=w.innerWidth, out=[], widths=[];"
                "Array.from(bar.children).forEach(function(e){var r=e.getBoundingClientRect();"
                "if (w.getComputedStyle(e).display!=='none') widths.push((e.className||e.tagName)"
                "+' '+Math.round(r.width));"
                "if (w.getComputedStyle(e).display!=='none' && r.right > W + 0.5)"
                " out.push((e.className||e.tagName)+' ends at '+Math.round(r.right)+' of '+W);});"
                "out = out.length ? out.concat(widths) : out;"
                "var chip=d.querySelector('#nmas-ai .ai-chip').getBoundingClientRect();"
                "var menu=d.getElementById('nmas-ai-panel').getBoundingClientRect();"
                "var who=d.getElementById('nmas-who').getBoundingClientRect();"
                "var shown=function(s){var e=d.querySelector('#nmas-ai '+s);"
                " return !!e && w.getComputedStyle(e).display!=='none';};"
                "return {inner: W, over: out, chip: [Math.round(chip.left), Math.round(chip.right),"
                " chip.width], menu: [Math.round(menu.left), Math.round(menu.right), menu.height],"
                " who: [Math.round(who.right), who.width],"
                " text: shown('.ai-text'), short: shown('.ai-short'), mark: shown('.ai-chip-mark')};")
            b.js("var d=document.getElementById('phone').contentDocument;"
                 "d.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));"
                 "return 1")
            closed = b.js("return !document.getElementById('phone').contentDocument"
                          ".getElementById('ai-spend').open")
        finally:
            D.release("Lab", "r2")
        assert got["inner"] == width, got
        assert not got["over"], "; ".join(got["over"])
        assert got["chip"][2] > 0 and got["chip"][1] <= width, ("the chip is off the screen", got)
        assert got["who"][1] > 0 and got["who"][0] <= width, ("the avatar is off the screen", got)
        assert got["menu"][2] > 0 and got["menu"][0] >= 0 and got["menu"][1] <= width, (
            "the spend panel runs off the screen", got)
        # Board AI1: in full above 1100 px; the figure alone at laptop and phone width; the
        # mark alone on the narrowest phones (400 px and under).
        assert got["mark"], got
        assert (got["text"], got["short"]) == ((True, False) if width > 1100 else
                                               (False, True) if width > 400 else (False, False)), got
        assert closed, "Esc did not close the spend panel"



class TestTheStatusMenu:
    """C4452 (docs/UX_FORK.md step 2): the top bar's Status dot takes the worst of what its
    menu draws (red while the live connection is lost, amber while an integration is down or
    self-healing is in Auto, the accent while an update waits, green when connected), and the
    menu closes on Esc, giving its summary the focus, and on a press outside it."""

    #: The dot's colour, and each token's, read in the page.
    DOT = ("var d = document; function token(n) { var p = d.createElement('span');"
           " p.style.background = 'var(--' + n + ')'; d.body.appendChild(p);"
           " var v = getComputedStyle(p).backgroundColor; p.remove(); return v; }"
           " return {dot: getComputedStyle(d.querySelector('#nmas-status .status-dot'))"
           ".backgroundColor, ok: token('ok'), accent: token('accent'), warn: token('warn'),"
           " danger: token('danger'),"
           # What the menu's sources held when the dot was read, so a failure names it.
           " menu: Array.from(d.querySelectorAll('#nmas-status .live, #nmas-status .strip,"
           " #nmas-status [id$=\"-planted\"]')).map(function (e) {"
           " return e.outerHTML.slice(0, 160); })};")
    #: The menu's four sources, each swapped for a stand-in with its tag, class and words that no
    #: script writes, the originals kept to be put back (C4455). The dot is CSS over what the
    #: menu holds (`.sysstat:has(...)`), and two scripts write the real sources on their own
    #: clocks: htmx's read of the update slot (on load, and on `nmas:app_version`) and
    #: `drawLive` (every second). Once in CI a late update read drew Update between a plant and
    #: its reading, and the dot read accent where nothing was planted to wait.
    SOURCES = ("nmas-live", "nmas-strip", "nmas-heal-auto", "nmas-update")
    DETACH = ("var d = document; window.__nmasSources = arguments[0].map(function (i) {"
              " var o = d.getElementById(i), c = d.createElement(o.tagName);"
              " c.className = o.className; c.innerHTML = o.innerHTML; c.id = i + '-planted';"
              " o.replaceWith(c);"
              " return [o, c]; }); return window.__nmasSources.length")
    RESTORE = ("window.__nmasSources.forEach(function (p) { p[1].replaceWith(p[0]); });"
               " return document.querySelectorAll('[id$=\"-planted\"]').length")
    #: Sets what the menu draws, in the stand-ins: the live state, and whether the strip warns,
    #: Auto is drawn and an update waits.
    PLANT = ("var d = document, a = arguments;"
             " d.getElementById('nmas-live-planted').setAttribute('data-live', a[0]);"
             " d.getElementById('nmas-strip-planted').innerHTML = a[1]"
             " ? '<span class=\"strip-item warn\">Integrations 1 of 2</span>'"
             " : '<span class=\"strip-item ok\">Integrations 2 of 2</span>';"
             " d.getElementById('nmas-heal-auto-planted').innerHTML = a[2]"
             " ? '<a class=\"heal-auto-chip\" href=\"#\">Self-healing: Auto</a>' : '';"
             " d.getElementById('nmas-update-planted').innerHTML = a[3]"
             " ? '<a class=\"update-pill\" href=\"#\">Update</a>' : ''; return 1")

    def test_the_dot_takes_the_worst_of_what_the_menu_draws(self, served):
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/devices"))
        b.wait_for("return !!document.querySelector('#nmas-strip .strip-item')"
                   " && document.querySelector('#nmas-update').hasAttribute('hx-get')", 15)
        assert b.js(self.DETACH, list(self.SOURCES)) == 4
        seen = {}
        for name, plant in {"ok": ("connected", False, False, False),
                            "accent": ("connected", False, False, True),
                            "warn-strip": ("connected", True, False, True),
                            "warn-auto": ("connected", False, True, True),
                            "danger": ("failed", True, True, True)}.items():
            b.js(self.PLANT, *plant)
            seen[name] = b.js(self.DOT)
        assert seen["ok"]["dot"] == seen["ok"]["ok"], seen["ok"]
        assert seen["accent"]["dot"] == seen["accent"]["accent"], seen["accent"]
        assert seen["warn-strip"]["dot"] == seen["warn-strip"]["warn"], seen["warn-strip"]
        assert seen["warn-auto"]["dot"] == seen["warn-auto"]["warn"], seen["warn-auto"]
        assert seen["danger"]["dot"] == seen["danger"]["danger"], seen["danger"]
        # Pressed, the menu shows what the dot summed up: the four lines, each with its read
        # in place, on the screen; the bar keeps the rest, in order, outside it. Read with the
        # last plant still in the stand-ins, so every line has something to show (a line whose
        # slot is empty hides: the real Self-healing slot is, with Auto off).
        b.click("#nmas-status > summary")
        shown = b.wait_for(
            "var s = document.getElementById('nmas-status'); if (!s.open) return null;"
            " function on(e) { var r = e.getBoundingClientRect();"
            " return r.width > 0 && r.height > 0 && r.left >= 0 && r.right <= innerWidth; }"
            " var lines = Array.from(s.querySelectorAll('.status-line')).filter(on);"
            " var bar = document.querySelector('header.topbar');"
            " var ids = ['nmas-in-progress', 'nmas-ai', 'nmas-assistant', 'nmas-status',"
            " 'nmas-who'];"
            " return {lines: lines.map(function (l) {"
            " return l.querySelector('.status-name').textContent.trim(); }),"
            " reads: ['nmas-live', 'nmas-strip', 'nmas-heal-auto', 'nmas-update']"
            ".map(function (i) { var e = document.getElementById(i + '-planted');"
            " return s.contains(e) && on(e); }),"
            " outside: ids.map(function (i) { var e = document.getElementById(i);"
            " return !!e && bar.contains(e) && (i === 'nmas-status' || !s.contains(e)); }),"
            " order: ids.map(function (i) { return Array.from(bar.querySelectorAll('[id]'))"
            ".indexOf(document.getElementById(i)); })};", 5)
        assert shown and shown["lines"] == ["Live updates", "Integrations", "Self-healing",
                                            "Mercury"], shown
        assert all(shown["reads"]) and all(shown["outside"]), shown
        assert shown["order"] == sorted(shown["order"]), shown
        assert b.js(self.RESTORE) == 0

    def test_your_name_opens_the_theme(self, served):
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/devices"))
        b.wait_for("return !!window.Alpine && !!document.querySelector('.you')", 10)
        b.click(".you > button")
        got = b.wait_for(
            "var m = document.querySelector('.you .theme-menu');"
            " if (!m || !m.offsetParent) return null;"
            " return Array.from(m.querySelectorAll('[role=menuitemradio]'))"
            ".map(function (r) { return r.textContent.trim(); });", 5)
        assert got and [g[:6].rstrip() for g in got] == ["System", "Light", "Dark"], got

    def test_esc_and_a_press_outside_close_it(self, served):
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/devices"))
        b.wait_for("return !!window.htmx", 10)
        b.click("#nmas-status > summary")
        opened = b.wait_for("return document.getElementById('nmas-status').open", 5)
        b.js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown',"
             " {key: 'Escape', bubbles: true})); return 1")
        after_esc = b.wait_for("var s = document.getElementById('nmas-status');"
                               " return !s.open && document.activeElement ==="
                               " s.querySelector('summary') && 'closed'", 5)
        b.click("#nmas-status > summary")
        b.wait_for("return document.getElementById('nmas-status').open", 5)
        b.js("document.getElementById('main').dispatchEvent(new MouseEvent('click',"
             " {bubbles: true})); return 1")
        after_out = b.wait_for("return !document.getElementById('nmas-status').open"
                               " && 'closed'", 5)
        assert opened and after_esc == "closed" and after_out == "closed"


class TestTheSidebarPressed:
    """C4452 (docs/UX_FORK.md step 1): pressing a destination's page beneath it opens that
    page, which marks it the one current item, keeps the same pages beneath the same
    destination, and opens no other destination."""

    #: The sidebar as drawn now: each open destination, and its pages with the current one's.
    READ = ("var n = document.querySelector('nav.sidebar');"
            " return {open: Array.from(n.querySelectorAll('a.nav-item.open'))"
            ".map(function (a) { return a.textContent.trim(); }),"
            " subs: Array.from(n.querySelectorAll('a.nav-sub'))"
            ".map(function (a) { return a.textContent.trim(); }),"
            " current: Array.from(n.querySelectorAll('[aria-current=page]'))"
            ".map(function (a) { return a.textContent.trim(); }), path: location.pathname};")

    def test_each_page_beneath_a_destination_opens_and_is_marked(self, served):
        from tests.test_v2_pages import SUB_SIDEBAR

        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        for start, subs in SUB_SIDEBAR.items():
            b.go(srv.url(start))
            b.wait_for("return !!document.querySelector('nav.sidebar a.nav-sub')", 10)
            first = b.js(self.READ)
            assert first["subs"] == list(subs), (start, first)
            for label in subs:
                # The old page is marked, so the wait reads only the page the press opened.
                b.js("var l = arguments[0]; window.nmasOldPage = 1;"
                     " Array.from(document.querySelectorAll('nav.sidebar a.nav-sub'))"
                     ".find(function (a) { return a.textContent.trim() === l; })"
                     ".click(); return 1", label)
                b.wait_for("return !window.nmasOldPage && document.readyState === 'complete'"
                           " && !!document.querySelector('nav.sidebar')", 10)
                now = b.js(self.READ)
                assert now["current"] == [label], (start, label, now)
                assert now["subs"] == list(subs), (start, label, now)
                assert now["open"] == first["open"] and len(now["open"]) == 1, (label, now)

#: C502 (the operator, 2026-10-05: the Templates table's first column touched the card's left
#: border). Every drawn table's first cell: its text starts at least TABLE_GAP_PX inside the
#: nearest box that draws a left border (a card, an op card, the table itself). Returns one line
#: per table that does not, and the number of tables read.
TABLE_GAP_PX = 8
FIRST_COLUMN_JS = """
var out=[], n=0;
document.querySelectorAll('table').forEach(function(t){
  if (!t.offsetParent) return;
  var row=t.querySelector('tbody tr') || t.querySelector('tr'); if (!row || !row.cells[0]) return;
  var cell=row.cells[0], box=null, gap=%d;
  for (var p=t; p && p!==document.body; p=p.parentElement){
    var cs=getComputedStyle(p);
    if (parseFloat(cs.borderLeftWidth)>0 && cs.borderLeftStyle!=='none'){box=p; break;}
  }
  // Stage 5 step 6 (C draws a table with no box): a table in no bordered box is measured
  // against the page's main column, its first column never starting outside it.
  if (!box) { box=t.closest('main'); gap=0; }
  if (!box) return;
  n++;
  var edge=box.getBoundingClientRect().left + parseFloat(getComputedStyle(box).borderLeftWidth);
  var text=cell.getBoundingClientRect().left + parseFloat(getComputedStyle(cell).paddingLeft);
  if (text - edge < gap) out.push((t.className||'table')+': its first column starts '
    + Math.round(text-edge)+' px inside '+(box.className||box.tagName));
});
return [out, n];
""" % TABLE_GAP_PX

#: C509 (the operator, 2026-10-05: the Revert card's "Commit to revert" dropdown ran past the
#: card and the page on a long commit subject). Every drawn form control and button ends inside
#: the card holding it. Returns one line per control that does not, and the number read.
CONTROLS_INSIDE_JS = """
var out=[], n=0;
document.querySelectorAll('select, textarea, input:not([type=hidden]), button, .btn').forEach(function(e){
  if (!e.offsetParent) return;
  var card=e.closest('.card, .op-card'); if (!card) return;
  n++;
  var R=card.getBoundingClientRect().right, r=e.getBoundingClientRect();
  if (r.right > R + 1) out.push(e.tagName.toLowerCase()+(e.name ? '[name='+e.name+']' : '')
    +' ends at '+Math.round(r.right)+', past its card at '+Math.round(R)
    +': '+(e.textContent||e.value||'').trim().slice(0, 40));
});
return [out, n];
"""


#: C566 (the operator, 2026-10-07: board B's "What changes" ran past the table's right edge).
#: Every drawn table cell and `pre` ends inside the card holding it, or inside a scroller
#: (overflow-x auto or scroll) that itself ends inside the card: long template and config lines
#: wrap or scroll in place, never past the card. Returns one line per element that does not,
#: and the number read.
CELLS_INSIDE_JS = """
var out=[], n=0;
document.querySelectorAll('td, th, pre').forEach(function(e){
  if (!e.offsetParent) return;
  var card=e.closest('.card, .op-card'); if (!card) return;
  n++;
  // A card that scrolls its own content (`.tpl-card`) keeps a wide table inside it, in place.
  var cx=getComputedStyle(card).overflowX;
  if (cx === 'auto' || cx === 'scroll') return;
  var m=e, p=e.parentElement;
  while (p && p !== card) {
    var ox=getComputedStyle(p).overflowX;
    if (ox === 'auto' || ox === 'scroll' || ox === 'hidden') { m=p; break; }
    p=p.parentElement;
  }
  // The CONTENT's extent, not the box's: a pre's box stays inside the card while its text runs
  // past it. A scroller ends at its own edge; anything else at its left plus its scroll width.
  var R=card.getBoundingClientRect().right, r=m.getBoundingClientRect();
  var own=getComputedStyle(e).overflowX;
  var right=(m !== e || own === 'auto' || own === 'scroll') ? r.right : r.left + e.scrollWidth;
  if (right > R + 1) out.push(e.tagName.toLowerCase()+(m !== e ? ' (in its scroller)' : '')
    +' ends at '+Math.round(right)+', past its card at '+Math.round(R)
    +': '+(e.textContent||'').trim().replace(/\\s+/g, ' ').slice(0, 40));
});
return [out, n];
"""


#: C505 and the operator's check (2026-10-05): every DRAWN "How does this work?" sits right after
#: the control it documents (the nearest drawn element before it carries data-op naming the
#: link's page), and no control has two (a drawn help link before it is a second one). A control
#: hidden until some state (Update's Stop waiting) leaves its link beside whatever is drawn.
#: Returns one line per link that breaks it, and the number read.
HELP_BESIDE_JS = """
var out=[], n=0;
function shown(e){ return e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'; }
function name(e){ return e.tagName.toLowerCase() + (e.id ? '#'+e.id : '')
  + ' "' + (e.textContent||'').trim().replace(/\\s+/g, ' ').slice(0, 30) + '"'; }
document.querySelectorAll('a.how-link').forEach(function(a){
  if (!shown(a)) return;
  n++;
  var slug=(a.getAttribute('data-manual')||'').split(',').map(function(s){ return s.split('#')[0]; })
    .join(','), p=a.previousElementSibling;
  while (p && !shown(p)) p=p.previousElementSibling;
  var words=a.getAttribute('aria-label') || (a.textContent||'').trim();
  // Beside a HEADING (an op card's, a card's or the intent editor's head row): it documents the
  // card, not a control.
  var head=a.closest('.op-hd, .card-head, .ie-hd');
  if (!p && head && head.querySelector('h1, h2, h3')) return;
  // A list's head (`.how-head`, Needs attention's filter strip; C4738, board how-per-card's
  // C): its one link names the operations the rows below it offer, beside no one control.
  var listHead=a.closest('.how-head');
  if (!p && listHead && listHead.children.length === 1) return;
  if (!p) out.push(words+' ('+slug+'): no control is drawn before it');
  else if (p.matches('a.how-link, a.info-link')) out.push(words+' ('+slug+'): a second help '
    + 'link beside the same control, after '+((p.getAttribute('aria-label')||p.textContent||'').trim()));
  // C4738 ("One per card"): a link naming several pages documents a group of controls, and
  // the control beside it is one of them.
  else if (slug.split(',').indexOf(p.getAttribute('data-op')) < 0) out.push(words+' ('+slug+'): beside '+name(p)
    + ', which documents '+(p.getAttribute('data-op') || 'nothing'));
});
return [out, n];
"""


#: C503's rule (the operator, 2026-10-06; NSOT_GUI_BRIEF 10b): "How does this work?" in words
#: ONCE per context. A card (`.card`, `.op-card`) that draws any such link draws exactly one in
#: words (beside its heading, or its one standalone button), the rest the (i) alone; a menu's
#: rows the (i) alone; a standalone button outside any card or menu the words. Links in a card
#: nested inside another card belong to the inner one. Returns one line per context or link
#: that breaks it, and the number of contexts read.
HELP_CONTEXT_JS = """
var out=[], cards=new Map(), n=0;
function shown(e){ return e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'; }
function label(e){ var h=e.querySelector('h1, h2, h3');
  return (e.id ? '#'+e.id+' ' : '') + '"' + ((h ? h.textContent : e.className)||'').trim()
    .replace(/\\s+/g, ' ').slice(0, 40) + '"'; }
document.querySelectorAll('a.how-link').forEach(function(a){
  if (!shown(a)) return;
  var words=!a.classList.contains('compact'), slug=(a.getAttribute('data-manual')||'').split('#')[0];
  // C4714 (a decision, logged): a Needs attention row's What to do is a list of actions, read
  // as a menu is: each action with its (i) alone, and no words.
  var menu=a.closest('[role=menu], .att-action'), card=a.closest('.op-card, .card');
  if (menu && (!card || card.contains(menu))) {
    if (words) out.push('a menu row carries the words ('+slug+')');
    return;
  }
  if (!card) {
    if (!words) out.push('a standalone (i) outside any card or menu ('+slug+')');
    return;
  }
  var c=cards.get(card) || {words: 0, icons: 0}; c[words ? 'words' : 'icons']++; cards.set(card, c);
});
cards.forEach(function(c, card){
  n++;
  if (c.words === 0) out.push(label(card)+': no "How does this work?" in words, '+c.icons+' (i) alone');
  else if (c.words > 1) out.push(label(card)+': "How does this work?" in words '+c.words+' times');
});
return [out, n];
"""


#: The contexts that broke C503's rule when it was written (2026-10-06): each a lone (i) in a
#: card with no words. The eight were given their words (C522, 2026-10-16), so none is left;
#: matched on the problem's text, the list may only shrink (`test_the_known_gaps_only_shrink`).
C503_KNOWN_GAPS = ()
C503_GAPS_CEILING = 0


#: C4738 (the operator, 2027-01-01: "One per card"): every drawn control that starts an
#: operation (`data-op`) has a help link naming its page in its own card, menu or an enclosing
#: card, whether that link sits beside it (a template not yet converted) or in its card's
#: header (one converted). A link moved into another card leaves its control unnamed.
#: Returns one line per control that breaks it, and the number read.
HELP_NAMES_JS = """
var out=[], n=0;
function shown(e){ return e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'; }
// Each entry's page: `deploy`, or a list's `getting-started#ai-spend,ai-background`.
function pages(a){ return (a.getAttribute('data-manual')||'').split(',')
  .map(function(p){ return p.split('#')[0]; }); }
document.querySelectorAll('button[data-op], a[data-op], input[data-op]').forEach(function(c){
  var op=c.getAttribute('data-op');
  if (!op || !shown(c)) return;
  n++;
  // Its card, menu or an enclosing card; the page itself only for a control in none. Only a
  // DRAWN link names it: one hidden with another control (Update's, while a wait is in force)
  // names nothing.
  function names(scope){ return Array.from(scope.querySelectorAll('a.how-link, a.info-link'))
    .some(function(a){ return shown(a) && pages(a).indexOf(op) >= 0; }); }
  var box=c.closest('[role=menu], .op-card, .card'), named=box ? false : names(document.body);
  while (!named && box) {
    named=names(box);
    box=box.parentElement && box.parentElement.closest('[role=menu], .op-card, .card');
  }
  if (!named) out.push(c.tagName.toLowerCase()+' "'+(c.textContent||'').trim().replace(/\\s+/g, ' ')
    .slice(0, 30)+'" (data-op='+op+'): no help link in its card names its page');
});
return [out, n];
"""


def measure_help_links(b, page_label):
    """``(problems, links)`` for the page *b* shows, every <details> open: each drawn help link
    beside its control (C505) and the words once per context (C503), less its known gaps."""
    b.js("document.querySelectorAll('details').forEach(function(d){d.open=true}); return 1")
    got, n = b.js(HELP_BESIDE_JS)
    ctx, _contexts = b.js(HELP_CONTEXT_JS)
    ctx = [p for p in ctx if not any(g in p for g in C503_KNOWN_GAPS)]
    unnamed, _controls = b.js(HELP_NAMES_JS)
    return [f"{page_label}: {p}" for p in got + ctx + unnamed], n


def test_the_known_gaps_only_shrink():
    assert len(C503_KNOWN_GAPS) <= C503_GAPS_CEILING


SETTINGS_PAGES = [p for p in PAGES if p.startswith("/v2/settings")]

#: Each settings card grid, measured: [page, grid index, cards, gap at its right in px].
GRID_GAPS_JS = """
var out = [];
document.querySelectorAll('.set-cards').forEach(function (g, i) {
  var cards = Array.from(g.children).filter(function (c) { return c.offsetParent; });
  if (!cards.length) return;
  var right = Math.max.apply(null, cards.map(function (c) { return c.getBoundingClientRect().right; }));
  out.push([i, cards.length, Math.round(g.getBoundingClientRect().right - right)]);
});
return out;"""


def test_every_settings_grid_fills_its_width_on_a_wide_screen(served):
    """C710 (the operator, with Settings › Installation › Connections at about 2560 px: five
    cards, then a card-wide gap; "ensure all settings pages/tabs fill in empty space"). On
    every settings page and tab at 2560, each card grid's last card reaches the grid's right
    edge: no empty column. `auto-fill` kept the empty track; `auto-fit` collapses it."""
    from tests.test_invalidation_map import _wrote_in_a_browser
    kept = _wrote_in_a_browser()
    srv, b = served
    b._call("POST", f"/session/{b.session}/window/rect", {"width": 2560, "height": 1400})
    gaps, seen = [], 0
    try:
        for page in SETTINGS_PAGES:
            b.go(srv.url(page))
            b.wait_for("return !document.querySelector('.htmx-request')", 10)
            for i, cards, gap in b.js(GRID_GAPS_JS):
                seen += 1
                if gap > 2:
                    gaps.append(f"{page}: grid {i} ({cards} cards) leaves {gap} px at its right")
    finally:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
    assert seen >= 3, f"the scan found {seen} settings grids: it is not looking"
    assert gaps == [], gaps
    assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'


def test_an_operation_card_fills_the_tab_on_a_wide_screen(served):
    """C793 (the operator, 2026-10-15, a deploy to s1 at about 2546 px: "windows like this
    should stretch to fill the screen so it's not all compacted for no reason"). An operation's
    card (`.op-card`: deploy, capture, restore, reload, rotate and the rest) spans the device
    tab's width at 2560, and its stepper's twelve steps sit in one row; it was held to 860 px,
    and the deploy's steps wrapped onto three rows."""
    from tests.test_invalidation_map import _wrote_in_a_browser
    kept = _wrote_in_a_browser()
    srv, b = served
    b._call("POST", f"/session/{b.session}/window/rect", {"width": 2560, "height": 1400})
    try:
        b.go(srv.url("/v2/device/r2"))
        b.wait_for("return !!document.getElementById('tab-body')", 10)
        steps = "".join(f'<li class="run-step"><span class="run-dot"></span>'
                        f'<span class="run-words">Step {n}</span></li>' for n in range(12))
        got = b.js(
            "var t=document.getElementById('tab-body'); t.innerHTML=arguments[0];"
            "var c=t.querySelector('.op-card'), s=Array.from(t.querySelectorAll('.run-step'));"
            "return [Math.round(t.getBoundingClientRect().width),"
            " Math.round(c.getBoundingClientRect().width),"
            " new Set(s.map(function (e) { return Math.round(e.getBoundingClientRect().top); })).size]",
            '<section class="op-card" id="device-op"><div class="op-hd"><h2>Deploying to r2</h2>'
            '</div><div class="op-part"><h3>Where it is</h3><div><div class="run"><ul class="run-rows">'
            '<li class="run-row"><span class="run-name">r2</span>'
            f'<ol class="run-steps">{steps}</ol><span class="run-el">1 s</span></li></ul></div>'
            '</div></div></section>')
    finally:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
    tab, card, rows = got
    assert tab > 1600, f"the tab is {tab} px wide at 2560: the window did not widen"
    assert card >= tab - 2, f"the operation card is {card} px in a {tab} px tab"
    assert rows == 1, f"the stepper's twelve steps sit on {rows} rows"
    assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'


def test_the_context_rule_fails_each_way_on_a_planted_page(served):
    """The rule's three failures and its passes, planted in a page the browser draws: a card
    with no words, a card with words twice, a menu row with words, a standalone (i)."""
    srv, b = served
    b.go(srv.url("/v2/help/about"))
    b.wait_for("return !!window.Alpine", 10)
    w = '<a class="how-link" data-manual="deploy" href="#"><span>How does this work?</span></a>'
    i = '<a class="how-link compact" data-manual="deploy" href="#"></a>'
    b.js("var m=document.createElement('div'); m.id='planted'; m.innerHTML=arguments[0];"
         "document.querySelector('main').appendChild(m); return 1",
         f'<section class="card" id="p-none"><h2>None</h2><button>Go</button>{i}</section>'
         f'<section class="card" id="p-twice"><h2>Twice</h2>{w}<button>Go</button>{w}</section>'
         f'<section class="card" id="p-once"><h2>Once</h2>{w}<button>Go</button>{i}</section>'
         f'<div role="menu"><a role="menuitem">Row</a>{w}</div>'
         f'<p><button>Alone</button>{i}</p>')
    got, _n = b.js(HELP_CONTEXT_JS)
    planted = [p for p in got if "#p-" in p or "menu row" in p or "standalone (i)" in p]
    assert any('#p-none' in p and "no " in p for p in planted), got
    assert any('#p-twice' in p and "2 times" in p for p in planted), got
    assert not any('#p-once' in p for p in planted), got
    assert any("a menu row carries the words" in p for p in planted), got
    assert any("a standalone (i) outside any card or menu (deploy)" in p for p in planted), got


class TestEveryHelpLinkSitsBesideItsControl:
    def test_the_nearest_drawn_control_is_the_one_its_page_documents(self, served):
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1366, "height": 1000})
        problems, links = [], 0
        for page in PAGES:
            b.go(srv.url(page))
            b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 10)
            got, n = measure_help_links(b, page)
            problems += got
            links += n
        assert not problems, "\n".join(problems)
        assert links >= 5, links
        assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'

    def test_an_empty_library_s_seed_link_follows_the_rule(self, served, monkeypatch, tmp_path):
        """C657: Templates on a network with no committed template draws Seed the library… in a
        notice, outside any card, so its help link is in words. PAGES above draw the ACTIVE
        list, which exists only when an earlier test in the process made its folder; here it
        is made, in a lists folder of this test's own."""
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        from modules import config
        srv, b = served
        monkeypatch.setattr(config, "LISTS_DIR", str(tmp_path / "lists"))
        os.makedirs(config.list_data_path(config.get_current_list_name()))
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1366, "height": 1000})
        b.go(srv.url("/v2/templates"))
        b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 10)
        assert "has no committed configuration template" in b.js(
            "return document.querySelector('main').textContent")
        problems, links = measure_help_links(b, "/v2/templates (empty)")
        assert not problems, "\n".join(problems)
        assert links >= 1, links
        assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'


def measure_layout(b, page_label):
    """Both measurements on the page *b* shows, every <details> open: ``(problems, tables,
    controls)``."""
    b.js("document.querySelectorAll('details').forEach(function(d){d.open=true}); return 1")
    tables, n_tables = b.js(FIRST_COLUMN_JS)
    controls, n_controls = b.js(CONTROLS_INSIDE_JS)
    cells, _n_cells = b.js(CELLS_INSIDE_JS)          # C566: every cell and pre inside its card
    return ([f"{page_label}: {p}" for p in tables + controls + cells], n_tables, n_controls)


class TestTablesAndControlsSitInsideTheirCards:
    @pytest.mark.parametrize("width", [1366, 500])
    def test_every_first_column_is_padded_and_every_control_ends_inside(self, served, width):
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 1000})
        problems, tables, controls = [], 0, 0
        for page in PAGES:
            b.go(srv.url(page))
            b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 10)
            got, t, c = measure_layout(b, f"{page} at {width}")
            problems += got
            tables += t
            controls += c
        assert not problems, "\n".join(problems)
        # Floors: the population read, so a page that drew nothing cannot pass by emptiness.
        assert tables >= 3 and controls >= 14, (tables, controls)   # measured 2026-10-06: 3, 14
        assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'


class TestCellsSitInsideTheirCards:
    """C566 (the operator, 2026-10-07): long template and config lines in a table cell or a
    `pre` wrap, or scroll inside their own scroller, and never run past the card."""

    def test_every_cell_and_pre_ends_inside_its_card(self, served):
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1366, "height": 1000})
        problems, cells = [], 0
        for page in PAGES:
            b.go(srv.url(page))
            b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 10)
            b.js("document.querySelectorAll('details').forEach(function(d){d.open=true}); "
                 "return 1")
            got, n = b.js(CELLS_INSIDE_JS)
            problems += [f"{page}: {p}" for p in got]
            cells += n
        assert not problems, "\n".join(problems)
        assert cells >= 70, cells            # a floor; measured 2026-10-07: 77
        assert _wrote_in_a_browser() == kept, 'drawing these pages in a browser wrote the store or started a job'

    def test_the_check_finds_a_planted_overflow(self, served):
        """The planted case: a `pre` with one long unbreakable line, put in a card with no
        wrapping and no scroller, is named; the same `pre` in a scroller is not."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1366, "height": 1000})
        b.go(srv.url("/v2/monitoring/coverage"))
        b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 10)
        # A card of the page's own (the top bar's AI spend panel, C1843, is a card too, closed).
        b.js("var c=document.querySelector('main .card'); var p=document.createElement('pre');"
             "p.id='planted'; p.style.whiteSpace='pre'; p.style.overflow='visible';"
             "p.textContent='x'.repeat(600); c.appendChild(p); return 1")
        got, _n = b.js(CELLS_INSIDE_JS)
        assert any("pre ends at" in g and "xxxx" in g for g in got), got
        b.js("var p=document.getElementById('planted'); var w=document.createElement('div');"
             "w.style.overflowX='auto'; p.parentNode.insertBefore(w, p); w.appendChild(p); "
             "return 1")
        got, _n = b.js(CELLS_INSIDE_JS)
        assert not any("xxxx" in g for g in got), got


#: C4251 (its wider half; C2968's form put a grid label bare beside its textarea, on the field's
#: bottom line): each drawn label sits ABOVE its control, or BESIDE it on the control's first
#: line. The pairs: every `label` whose control (`label.control`) is outside it, and every
#: `.lq-lab` with the first drawn field after it in its row. A label beside its field passes when
#: its first line's middle is inside the field's first line (the field's top to the lesser of
#: its height and 36 px, 4 px either side); above when it ends by the field's top. Found on the
#: first run: Settings › Installation › Platforms' Default driver centred on its column, below
#: its select, while a description ran under the field (`.set-form`'s align-items: center).
LABELS_PLACED_JS = """
var out=[], n=0, seen=new Set();
// A label drawn for a screen reader alone (`.sr`, a 1 px box) has no place on the screen, and
// nothing inside a closed disclosure (but its summary) is drawn: Firefox lays it out anyway.
function shown(e){
  for (var p=e.parentElement; p; p=p.parentElement)
    if (p.tagName==='DETAILS' && !p.open && !(e.closest('summary') && p.contains(e.closest('summary'))
        && e.closest('summary').parentElement===p)) return false;
  var r=e.getBoundingClientRect(); return e.offsetParent && r.width>1 && r.height>1; }
function firstLine(e){
  var g=document.createRange(); g.selectNodeContents(e);
  var rs=[].slice.call(g.getClientRects()).filter(function(r){return r.height>0 && r.width>0;});
  return rs.length ? rs[0] : e.getBoundingClientRect();
}
function fieldAfter(lab){
  if (lab.control) return lab.control;
  var row=lab.closest('.lq-row') || lab.parentElement, after=false, got=null;
  row.querySelectorAll('*').forEach(function(x){
    if (x === lab) { after=true; return; }
    if (after && !got && !lab.contains(x) && x.matches('input:not([type=hidden]), select, textarea')
        && shown(x)) got=x;
  });
  return got;
}
function words(e){ return (e.textContent||'').trim().replace(/\\s+/g,' ').slice(0,40); }
document.querySelectorAll('label, .lq-lab').forEach(function(lab){
  if (seen.has(lab) || !shown(lab)) return; seen.add(lab);
  var c=fieldAfter(lab);
  if (!c || lab.contains(c) || !shown(c)) return;
  n++;
  var l=firstLine(lab), f=c.getBoundingClientRect();
  if (lab.getBoundingClientRect().bottom <= f.top + 2) return;          // above
  var mid=(l.top+l.bottom)/2, band=Math.min(f.height, 36);
  if (mid >= f.top-4 && mid <= f.top+band+4) return;                    // beside, its first line
  out.push('the label "'+words(lab)+'" is neither above its '+c.tagName.toLowerCase()
    +' nor on its first line: its middle at '+Math.round(mid)+', the field '
    +Math.round(f.top)+' to '+Math.round(f.bottom));
});
return [out, n];
"""

LABEL_PAGES = PAGES + ["/v2/history/query/ask/metrics", "/v2/history/query/ask/logs",
                       "/v2/sdn/policies"]


class TestEveryLabelSitsAboveOrBesideItsField:
    @pytest.mark.parametrize("width", [1366, 500])
    def test_c4251_each_drawn_label_is_above_its_field_or_on_its_first_line(self, served, width):
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 1000})
        problems, pairs, lq = [], 0, 0
        for page in LABEL_PAGES:
            b.go(srv.url(page))
            b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 10)
            # Each closed disclosure opened by pressing its summary, as a person would: the
            # labels inside are drawn, and measured, only once it is open.
            b.js("document.querySelectorAll('details:not([open]) > summary')"
                 ".forEach(function(s){s.click()}); return 1")
            b.wait_for("return !document.querySelector('.htmx-request')", 10)
            got, n = b.js(LABELS_PLACED_JS)
            problems += [f"{page} at {width}: {p}" for p in got]
            pairs += n
            lq += b.js("return document.querySelectorAll('.lq-lab').length")
        assert not problems, "\n".join(problems)
        # Floors: the population read, so pages that drew no form cannot pass by emptiness, and
        # the presses counted: measured 2026-12-26 at both widths, 53 pairs and 17 `.lq-lab`;
        # 49 pairs with every disclosure left closed.
        assert pairs >= 51 and lq >= 15, (pairs, lq)

    def test_c4251_a_label_on_its_textareas_bottom_line_is_named(self, served):
        """The planted case, C2968's shape: a grid label put bare in a form beside a four-row
        textarea, inside a closed disclosure, sits on the field's bottom line once the
        disclosure is pressed open and is named; the same label made a block above the field is
        not. Closed, it is drawn nowhere and measured not at all."""
        srv, b = served
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1366, "height": 1000})
        b.go(srv.url("/v2/monitoring/coverage"))
        b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 10)
        b.js("var c=document.querySelector('main .card'); var d=document.createElement('details');"
             "d.id='planted-d'; d.innerHTML='<summary>Describe</summary><form>"
             "<label class=\"lq-lab\" for=\"planted-t\">Describe it planted</label>"
             "<textarea id=\"planted-t\" rows=\"4\"></textarea></form>'; c.appendChild(d); return 1")
        got, _n = b.js(LABELS_PLACED_JS)
        assert not any("planted" in g for g in got), got
        b.js("document.querySelector('#planted-d > summary').click(); return 1")
        got, _n = b.js(LABELS_PLACED_JS)
        assert any('"Describe it planted"' in g for g in got), got
        b.js("document.querySelector('label[for=planted-t]').style.display='block'; return 1")
        got, _n = b.js(LABELS_PLACED_JS)
        assert not any("planted" in g for g in got), got


class TestTheHeartbeatTableScrollsInItsCard:
    def test_c4726_at_phone_width_the_table_scrolls_and_the_page_fits(self, tmp_path,
                                                                        monkeypatch,
                                                                        reader_stores_in_tmp):
        """C4726 (seen in C1528's shots, 2026-12-31): at 390 px Monitoring › Heartbeat was
        wider than the screen, its table squeezing six columns into the card with words broken
        inside them ("measur ed"). In tests/test_heartbeat_remeasure.py's world, the plan held,
        in a 390 px frame: the table is drawn (the case is reached), the page is no wider than
        the frame, the table scrolls sideways inside its card, the lit Heartbeat tab lies whole
        inside its strip, and no word is broken across lines in any cell ("measur ed"); and
        the table scrolled to its end, a Write box lies inside the card and a press ticks it."""
        from modules import csp
        from tests.test_heartbeat_remeasure import _held, heartbeat_world

        ok, why = browser.available()
        if not ok:
            pytest.skip(f"no real browser here ({why})")
        heartbeat_world(monkeypatch, tmp_path)
        _held()
        # For the 390 px frame the page is measured in, and nothing else (the module docstring).
        monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
            "frame-ancestors 'none'", "frame-ancestors 'self'"))
        import app as A_
        with browser.Served(A_.app) as srv, browser.Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
            b.go(srv.url("/v2/monitoring/heartbeat"))
            b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
                 "f.height='700'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
                 "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
                 "f.src=location.href; document.documentElement.appendChild(f);")
            b.wait_for("var d=document.getElementById('phone').contentDocument;"
                       "return d && d.readyState === 'complete' && !!d.querySelector('.hb-table')"
                       " && !!window.Alpine", 15)
            got = b.js(
                "var w=document.getElementById('phone').contentWindow, d=w.document,"
                " t=d.querySelector('.hb-table'), wrap=t.closest('.table-wrap'), wide=[], broken=[];"
                "d.querySelectorAll('body *').forEach(function(e){"
                " var r=e.getBoundingClientRect(); if (r.width && r.right > 391 && !e.closest('.table-wrap'))"
                "  wide.push(e.tagName.toLowerCase() + '.' + e.className + ' ' + Math.round(r.right)); });"
                "t.querySelectorAll('th, td').forEach(function(th){"
                " th.textContent.trim().split(/\\s+/).forEach(function(word){"
                "  var walk=d.createTreeWalker(th, NodeFilter.SHOW_TEXT), n;"
                "  while ((n=walk.nextNode())) { var at=n.textContent.indexOf(word); if (at < 0) continue;"
                "   var r=d.createRange(); r.setStart(n, at); r.setEnd(n, at + word.length);"
                "   if (r.getClientRects().length > 1) broken.push(word); } }); });"
                "var lit=d.querySelector('.tabs .tab.on'), strip=lit.closest('.tabs'),"
                " lr=lit.getBoundingClientRect(), sr=strip.getBoundingClientRect();"
                "return {rows: t.querySelectorAll('tbody tr').length,"
                " lit: [Math.round(lr.left), Math.round(lr.right), Math.round(sr.left), Math.round(sr.right)],"
                " page: d.documentElement.scrollWidth, frame: w.innerWidth,"
                " wrap: wrap ? [wrap.scrollWidth, wrap.clientWidth] : null,"
                " wide: wide.slice(0, 8), broken: broken};")
            # The phone's person scrolls the table to its last column and ticks a Write box:
            # the box is inside the card once scrolled to, and the press ticks it (each read
            # after its press, in a script of its own).
            box = ("var d=document.getElementById('phone').contentWindow.document,"
                   " wrap=d.querySelector('.hb-table').closest('.table-wrap'),"
                   " box=d.querySelector('.hb-table tbody input[type=checkbox]');")
            read = (box + "if (!box) return null;"
                    "var r=box.getBoundingClientRect(), c=wrap.getBoundingClientRect();"
                    "return {inside: r.left >= c.left - 1 && r.right <= c.right + 1,"
                    " box: [Math.round(r.left), Math.round(r.right)],"
                    " card: [Math.round(c.left), Math.round(c.right)], checked: box.checked};")
            b.js(box + "wrap.scrollLeft = wrap.scrollWidth; wrap.dispatchEvent(new Event('scroll'));"
                 " return 1;")
            before = b.js(read)
            b.js(box + "box.click(); return 1;")
            after = b.js(read)
        assert before and before["inside"], f"the Write box is not reachable in its card: {before}"
        assert after["checked"] != before["checked"], (
            f"the press did not tick the Write box: {before} then {after}")
        assert got["rows"] >= 1, got
        assert got["page"] <= got["frame"] + 1, f"the page is wider than the phone: {got}"
        assert got["wrap"] and got["wrap"][0] > got["wrap"][1], f"the table does not scroll: {got}"
        assert got["broken"] == [], f"words broken inside them across lines: {got}"
        lit = got["lit"]
        assert lit[2] - 1 <= lit[0] and lit[1] <= lit[3] + 1, f"the lit tab is cut by its strip: {got}"
