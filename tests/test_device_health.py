"""The UX fork's step 7, slices 7a to 7c (C4452, docs/UX_FORK.md; board device-header): a
device's page as a hub. Its Overview leads with three health tiles (modules/device_health.py),
each from a value the background already holds; its header carries the two everyday actions as
buttons beside More (templates/v2/_actions_menu.html); its bar is five tabs named for the job,
Logs a view under Activity and Neighbours and Ask under Overview; and Ask the device is a
command bar at the foot of every view.

Held here: Reachable draws the reachability reader's word and the device's 24 cells as the
stored ring says (IPv4 and IPv6); Config says the Intent check's answer now before the last
measurement's and names the measurement's when they differ (C3714); Neighbours counts what the
adjacencies reader holds; a value not read names what is missing, never a zero or a green; the
Overview draws each tile once, its Reachable and Intent state rows gone, asking no device; and,
pressed in a real browser: a tile opens its view in place, the tiles redraw when the adjacencies
reader announces, More holds the rest of the actions, Activity's two views link each other and
their pushed addresses open under Activity, and the bar's Run answers in the card with nothing
sent for a write.
"""

import re

import pytest

from modules import device_health as DH
from modules.readers import reachability as RE
from tests.test_device_v2 import _get, _store, _unstore
from tests.test_device_v2 import lab  # noqa: F401 (the device page's lab)
from tests.test_home_strip import NOW, _hours
from tests.fake_clock import patch_product_clock

ANSWER_OK = {"state": "ok", "text": "Reachable", "since": "2026-12-01T00:00:00Z",
             "checked_at": "2026-12-04T03:00:00Z", "last_result": "answered"}


@pytest.fixture
def reach(monkeypatch):
    state = {"devices": None}

    def cached(reader, list_name=""):
        assert reader == "reachability"
        if state["devices"] is None:
            return None, None, "the reader has not stored a value yet"
        return {"devices": state["devices"]}, "2026-12-04T03:00:00Z", ""
    monkeypatch.setattr("modules.device_page._cached", cached)
    return state


def _tile(tiles, key):
    return next(t for t in tiles if t["key"] == key)


class TestReachable:
    @pytest.mark.parametrize("ip", ["192.0.2.21", "2001:db8::21"])
    def test_its_cells_are_the_stored_ring(self, reach, ip):
        hours = _hours(h0="ok", h3="missed", h7="down")
        reach["devices"] = {ip: {"address": ip, "hostname": "edge-a", "answering": True,
                                 "hours": hours}}
        t = _tile(DH.tiles({"hostname": "edge-a", "ip": ip}, ANSWER_OK, {}, [], {}, NOW),
                  "reachable")
        assert t["level"] == "" and t["since"] == ANSWER_OK["since"]
        assert [c["state"] for c in t["cells"]] == [RE.cell(b) for b in RE.hours_at(hours, NOW)]
        assert t["worst"] == "down" and len(t["cells"]) == RE.RING_HOURS

    def test_not_answering_is_danger_and_planned_is_amber(self, reach):
        dev = {"hostname": "edge-a", "ip": "192.0.2.21"}
        down = dict(ANSWER_OK, state="danger", text="Not reachable")
        assert _tile(DH.tiles(dev, down, {}, [], {}, NOW), "reachable")["level"] == "danger"
        planned = dict(ANSWER_OK, state="planned", text="Reloading (planned)")
        assert _tile(DH.tiles(dev, planned, {}, [], {}, NOW), "reachable")["level"] == "warning"

    def test_not_probed_names_why_and_draws_no_cell(self, reach):
        answer = {"state": "unknown", "text": "not probed yet",
                  "why": "the reader has not stored a value yet"}
        t = _tile(DH.tiles({"hostname": "edge-a", "ip": "192.0.2.21"}, answer, {}, [], {}, NOW),
                  "reachable")
        assert t["level"] == "unread" and t["cells"] == []
        assert t["why"] == "the reader has not stored a value yet"


class TestConfig:
    def test_the_check_now_before_the_measurement_and_the_measurement_named(self, reach):
        records = {"intent_state": {"state": "intent_moved",
                                    "words": "intent changed since measured"}}
        checks = [{"name": "Intent", "state": "ok", "text": "matches its committed intent"}]
        t = _tile(DH.tiles({}, {}, records, checks, {}, NOW), "config")
        assert (t["state"], t["text"], t["now"]) == ("at_intent", "runs its intent", True)
        assert t["measured"] == "intent changed since measured"
        assert t["why"] == "matches its committed intent" and t["level"] == ""

    def test_a_departure_counts_its_lines(self, reach):
        checks = [{"name": "Intent", "state": "warn", "text": "departs",
                   "on_device": ["ntp server 192.0.2.1", "ntp server 2001:db8::1"],
                   "in_intent": ["logging host 192.0.2.5"]}]
        t = _tile(DH.tiles({}, {}, {"intent_state": {"state": "departs", "words": "differs"}},
                           checks, {}, NOW), "config")
        assert (t["level"], t["lines"], t["measured"]) == ("warning", 3, "")

    def test_with_no_check_it_is_the_measurement_and_unknown_is_never_a_pass(self, reach):
        t = _tile(DH.tiles({}, {}, {"intent_state": {"state": "no_intent", "words": "no intent"}},
                           [], {}, NOW), "config")
        # The measurement's own words, as the Devices list draws them.
        assert (t["text"], t["now"], t["level"]) == ("no intent", False, "")
        t = _tile(DH.tiles({}, {}, {"intent_state": {
            "state": "unknown", "words": "unknown: the history could not be read"}}, [], {}, NOW),
            "config")
        assert t["level"] == "unread" and t["text"] == "unknown: the history could not be read"


class TestNeighbours:
    def test_held_counts_and_those_not_up(self, reach):
        nb = {"configured": True, "protocols": [{"words": "OSPF"}, {"words": "BGP"}],
              "counts": {"up": 3, "down": 1, "not_seen": 1, "unexpected": 2},
              "held": {"state": "held", "at": "2026-12-04T03:00:00Z"}}
        t = _tile(DH.tiles({}, {}, {}, [], nb, NOW), "neighbours")
        assert (t["up"], t["bad"], t["level"]) == (3, 2, "warning")
        assert t["protocols"] == ["OSPF", "BGP"]

    def test_not_read_unconfigured_and_none_expected(self, reach):
        t = _tile(DH.tiles({}, {}, {}, [], {"held": {"state": "reading",
                                                    "why": "r3's neighbours have not been read yet"}},
                           NOW), "neighbours")
        assert t["level"] == "unread" and t["why"] == "r3's neighbours have not been read yet"
        held = {"state": "held", "at": "2026-12-04T03:00:00Z"}
        t = _tile(DH.tiles({}, {}, {}, [], {"configured": False, "held": held}, NOW), "neighbours")
        assert t["state"] == "unconfigured" and t["level"] == "unread"
        t = _tile(DH.tiles({}, {}, {}, [], {"configured": True, "protocols": [], "held": held},
                           NOW), "neighbours")
        assert (t["state"], t["level"]) == ("none", "")

    def test_a_tile_that_cannot_be_built_says_so(self, reach):
        t = _tile(DH.tiles({}, {}, {}, [], {"held": "not a dict"}, NOW), "neighbours")
        assert t["state"] == "unreadable" and t["why"] == "could not be built (AttributeError)"


def _adjacencies(up, down):
    _store("adjacencies", {"configured": True, "views": {"Lab:r3": {
        "protocols": [{"proto": "ospf", "words": "OSPF", "rows": []}],
        "counts": {"up": up, "down": down, "not_seen": 0, "unexpected": 0}}}})
    from modules import device_page
    device_page._VALUES_CACHE.clear()


def _asked(monkeypatch):
    """Every device session the page opens, recorded: a page draws from held values only."""
    asked = []
    for where in ("modules.connection.with_temp_connection", "modules.connection.open_ssh"):
        monkeypatch.setattr(where, lambda *a, _w=where, **k: asked.append(_w))
    return asked


@pytest.fixture
def page(lab, monkeypatch):  # noqa: F811
    """The device page's lab, r3 at 10.255.1.13, with a ring and an adjacencies view stored."""
    hours = _hours(h0="ok", h1="ok", h2="missed")
    _store("reachability", {"devices": {"10.255.1.13": {
        "answering": True, "since": "2026-09-30T08:00:00Z", "checked_at": "2026-09-30T10:00:00Z",
        "last_result": "answered", "list": "Lab", "hostname": "r3", "hours": hours}}})
    _adjacencies(2, 1)
    patch_product_clock(monkeypatch, now=lambda: NOW)
    yield {"lab": lab, "hours": hours}
    _unstore("adjacencies")


class TestOnTheOverview:
    def test_three_tiles_once_each_as_its_stored_value_says_asking_no_device(
            self, page, monkeypatch):
        asked = _asked(monkeypatch)
        _r, html = _get(page["lab"], "/v2/device/r3")
        assert html.count("data-device-health") == 1
        assert "<dt>Reachable</dt>" not in html and "<dt>Intent state</dt>" not in html
        assert "<dt>Committed intent</dt>" in html, "the rest of Around this device stays"
        tiles = html[html.index("data-device-health"):]
        keys = re.findall(r'data-tile="(\w+)" data-level="(\w+)"', tiles)
        # r3 has a saved config and no committed intent: said, never coloured.
        assert keys == [("reachable", "ok"), ("config", "ok"), ("neighbours", "warning")], keys
        config = tiles[tiles.index('data-tile="config"'):tiles.index('data-tile="neighbours"')]
        assert re.search(r'class="home-tile-value"[^>]*>no intent<', config), config
        reach = tiles[tiles.index('data-tile="reachable"'):tiles.index('data-tile="config"')]
        drawn = re.findall(r'class="strip-cell strip-(\w+)"', reach)
        assert drawn == [RE.cell(b) or "none" for b in RE.hours_at(page["hours"], NOW)]
        assert 'data-worst="missed"' in reach and 'title="last probe answered"' in reach
        assert re.search(r'<a class="home-tile" href="/v2/device/r3\?tab=monitoring[^"]*"\s+'
                         r'data-tile="reachable"', tiles), tiles[:600]
        assert "2 up · 1 not up" in tiles[tiles.index('data-tile="neighbours"'):]
        assert asked == [], "the tiles draw what the background holds; no device is asked"


# ------------------------------------------------ pressed in a real browser, where Firefox runs

@pytest.fixture(scope="module")
def live_browser():
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        yield browser, srv, b


@pytest.fixture
def served(lab, live_browser, monkeypatch):  # noqa: F811
    browser, srv, b = live_browser
    _adjacencies(2, 1)
    asked = _asked(monkeypatch)
    b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
    b.go(srv.url("/v2/device/r3"))
    b.wait_for("return !!window.Alpine && window.NMAS && NMAS.live().state === 'connected'", 15)
    yield {"b": b, "srv": srv, "lab": lab, "asked": asked}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()
        _unstore("adjacencies")


#: htmx binds a swapped-in control during its settle: click only once nothing is swapping,
#: settling or requesting (tests/test_device_capture_v2.py's measurement).
SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"
ON = ("return Array.from(document.querySelectorAll('.tabs:not(.subtabs) > a.tab.on'))"
      ".map(a => a.textContent)")


class TestInARealBrowser:
    def test_the_neighbours_tile_opens_its_view_under_overview(self, served):
        b = served["b"]
        b.wait_for(f"return {SETTLED} && !!document.querySelector('[data-tile=neighbours]')", 10)
        b.click('[data-tile="neighbours"]')
        b.wait_for(f"return !!document.querySelector('#tab-body #neighbours') && {SETTLED}", 10)
        assert b.js("return location.search") == "?tab=neighbours&list=Lab"
        assert b.js(ON) == ["Overview"]

    def test_c4707_a_row_s_header_takes_its_row_s_rule_and_top_line(self, served):
        """C4707 (C1302's shot `tab-neighbours-page-1280`): each Neighbours row drew its rule
        darker under the neighbour's name than under the rest, and the name a few pixels
        below the address (a row header styled as a column header). The Neighbours tile
        pressed: in every row the header cell's rule and alignment are its cells'."""
        b = served["b"]
        # One adjacency drawn, as the reader holds an OSPF neighbour (C706's row shape).
        _store("adjacencies", {"configured": True, "views": {"Lab:r3": {
            "protocols": [{"proto": "ospf", "words": "OSPF", "measured": True, "rows": [
                {"peer": "r1", "managed": True, "address": "192.0.2.11",
                 "via": "GigabitEthernet3", "state": "full", "words": "full"}]}],
            "counts": {"up": 1, "down": 0, "not_seen": 0, "unexpected": 0}}}})
        from modules import device_page
        device_page._VALUES_CACHE.clear()
        b.wait_for(f"return {SETTLED} && !!document.querySelector('[data-tile=neighbours]')", 10)
        b.click('[data-tile="neighbours"]')
        b.wait_for(f"return !!document.querySelector('#tab-body #neighbours') && {SETTLED}", 10)
        rows = b.js("return Array.from(document.querySelectorAll('#neighbours .nb-table tbody tr'))"
                    ".map(function (r) { var h = r.querySelector('th'), c = r.querySelector('td');"
                    " if (!h || !c) return null; var a = getComputedStyle(h),"
                    " z = getComputedStyle(c); return [a.borderBottomColor, z.borderBottomColor,"
                    " a.verticalAlign, z.verticalAlign]; })")
        rows = [r for r in rows if r]
        assert rows, "the adjacencies drew no row with a header cell"
        apart = [r for r in rows if r[0] != r[1] or r[2] != r[3]]
        assert not apart, f"a row's header is styled apart from its cells: {apart}"

    def test_c4708_a_dashboard_s_uid_never_breaks_at_a_phone_s_widths(self, served):
        """C4708 (C1302's shot `tab-monitoring-page-390-first`): at phone width the tab's line
        naming whose dashboard it draws broke the UID at its hyphen ("nmas- / device"). In a
        phone-wide frame, Performance pressed: at every width from 320 to 420 px the UID in
        that line is one piece."""
        b = served["b"]
        # The page refuses a frame (frame-ancestors 'none'), so the window itself is phone-wide.
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 390, "height": 800})
        b.go(served["srv"].url("/v2/device/r3"))
        tab = "a.tab[href*='tab=monitoring']"
        b.wait_for(f"return !!window.htmx && {SETTLED} && !!document.querySelector(\"{tab}\")", 15)
        b.click(tab)
        b.wait_for("return !!document.querySelector('#monitoring .tab-help .mono')", 15)
        # Firefox keeps a window some 490 px wide at least, so the line is held to what a
        # phone's width leaves it (the page's 16 px gutters off each side).
        pieces = {}
        for width in range(320, 421, 10):
            pieces[width] = b.js("var h=document.querySelector('#monitoring .tab-help');"
                                 f"h.style.maxWidth='{width - 32}px';"
                                 "var u=h.querySelector('.mono');"
                                 "return [u.textContent, u.getClientRects().length,"
                                 " Math.round(h.getBoundingClientRect().width)];")
        assert all(p[2] <= w - 32 for w, p in pieces.items()), pieces
        assert all(p[0] == "rcn-lab1-snmp" for p in pieces.values()), pieces
        broken = {w: p for w, p in pieces.items() if p[1] != 1}
        assert not broken, f"the UID broke over lines at: {broken}"

    def test_the_tiles_redraw_when_the_adjacencies_reader_announces(self, served):
        b = served["b"]
        b.wait_for(f"return {SETTLED} && !!document.querySelector('[data-tile=neighbours]')", 10)
        assert "2 up · 1 not up" in b.js(
            "return document.querySelector('[data-tile=neighbours]').textContent")
        _adjacencies(4, 0)
        b.js("htmx.trigger(document.body, 'nmas:adjacencies')")
        b.wait_for("var t = document.querySelector('[data-tile=neighbours]');"
                   f"return t && t.textContent.indexOf('4 up') >= 0 && {SETTLED}", 10)
        assert b.js("return document.querySelector('[data-tile=neighbours]')"
                    ".getAttribute('data-level')") == "ok"

    def test_more_holds_the_actions_the_two_buttons_do_not(self, served):
        b = served["b"]
        b.wait_for(f"return {SETTLED}", 10)
        b.click('#actions-menu button[aria-haspopup="menu"]')
        b.wait_for("var m = document.querySelector('#actions-menu .menu');"
                   "return m && getComputedStyle(m).display !== 'none'", 5)
        rows = b.js("return Array.from(document.querySelectorAll('#actions-menu .menu-item'))"
                    ".map(a => a.childNodes[0].textContent.trim())")
        buttons = b.js("return Array.from(document.querySelectorAll("
                       "'#actions-menu .page-buttons > .btn'))"
                       ".map(e => e.childNodes[0].textContent.trim())")
        assert buttons == ["Plan a deploy…", "Save running config"], buttons
        assert "Plan a deploy…" not in rows and "Save running config" not in rows, rows
        assert "Start intent from saved config…" in rows and "Reload…" in rows, rows

    def test_activity_s_views_link_each_other_and_their_address_opens_under_activity(
            self, served):
        b, srv = served["b"], served["srv"]
        b.wait_for(f"return {SETTLED}", 10)
        b.click('.tabs:not(.subtabs) > a.tab[href*="tab=history"]')
        b.wait_for(f"return !!document.querySelector('#tab-body #history') && {SETTLED}", 10)
        assert b.js(ON) == ["Activity"]
        assert b.js("return Array.from(document.querySelectorAll('.tabs:not(.subtabs) > a.tab'))"
                    ".map(a => a.textContent)") == [
            "Overview", "Configuration", "Activity", "Performance", "Inventory"]
        b.click('[data-subviews] a[href*="tab=logs"]')
        b.wait_for(f"return !!document.querySelector('#tab-body #logs') && {SETTLED}", 10)
        assert b.js("return location.search") == "?tab=logs&list=Lab"
        b.go(srv.url("/v2/device/r3?tab=logs&list=Lab"))
        b.wait_for("return !!document.querySelector('#tab-body #logs')", 10)
        assert b.js(ON) == ["Activity"]
        assert b.js("return Array.from(document.querySelectorAll('[data-subviews] a.tab'))"
                    ".map(a => a.textContent + (a.classList.contains('on') ? '*' : ''))") == [
            "Changes", "Logs*"]

    def test_the_command_bar_answers_in_the_card_and_sends_nothing_for_a_write(self, served):
        b = served["b"]
        b.wait_for(f"return {SETTLED}", 10)
        b.click('.tabs:not(.subtabs) > a.tab[href*="tab=history"]')
        b.wait_for(f"return !!document.querySelector('#tab-body #history') && {SETTLED}", 10)
        b.type("#cmd-bar-command", "reload")
        b.click("form.cmd-bar button[type=submit]")
        b.wait_for(f"return !!document.querySelector('#tab-body #ask') && {SETTLED}", 10)
        card = b.js("return document.querySelector('#tab-body #ask').textContent")
        assert "Not run:" in card and "Nothing was sent to r3" in card
        assert served["asked"] == []


#: Step 7d: the layer over the page, its card, and whether the tab behind is the Overview.
LAYER = ("var l = document.getElementById('op-layer');"
         "return {open: !l.hidden, card: !!l.querySelector('#device-op'),"
         " title: (l.querySelector('#op-title') || {}).textContent || '',"
         " behind: !!document.querySelector('#tab-body [data-device-health]'),"
         " inTab: !!document.querySelector('#tab-body #device-op'),"
         " focus: document.activeElement && document.activeElement.id}")


class TestTheOperationOverThePage:
    """Step 7d (board device-op): an operation's card, asked from More, is drawn over the page,
    the tab left as it was behind it; Cancel and Escape close it; a live redraw of the tab
    neither opens nor closes it. The card is Declare a fault drill…, which reads and sends
    nothing, so nothing here reaches a device."""

    def _open_card(self, b):
        b.wait_for(f"return {SETTLED}", 10)
        b.click('#actions-menu button[aria-haspopup="menu"]')
        b.wait_for("var m = document.querySelector('#actions-menu .menu');"
                   "return m && getComputedStyle(m).display !== 'none'", 5)
        b.click('#actions-menu .menu-item[data-op="fault-drill"]')
        b.wait_for("var l = document.getElementById('op-layer');"
                   f"return !l.hidden && !!l.querySelector('#device-op') && {SETTLED}", 10)

    def test_the_card_opens_over_the_tab_and_cancel_puts_the_page_back(self, served):
        b = served["b"]
        self._open_card(b)
        at = b.js(LAYER)
        assert at["open"] and at["card"] and not at["inTab"], at
        assert at["behind"], "the Overview stays behind the card, not replaced by it"
        assert at["focus"] == "op-title" and "Declare a fault drill on r3" in at["title"], at
        assert b.js("return document.body.classList.contains('op-open')")
        b.click('#op-layer #device-op button[hx-target="#tab-body"]')
        b.wait_for(f"return document.getElementById('op-layer').hidden && {SETTLED}", 10)
        at = b.js(LAYER)
        assert not at["card"] and at["behind"] and not at["inTab"], at
        assert not b.js("return document.body.classList.contains('op-open')")
        assert served["asked"] == [], "opening and cancelling a card sends nothing"

    def test_escape_closes_it_and_more_has_the_focus_back(self, served):
        b = served["b"]
        self._open_card(b)
        b.js("document.getElementById('op-title').dispatchEvent("
             "new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
        b.wait_for("return document.getElementById('op-layer').hidden", 5)
        at = b.js(LAYER)
        assert not at["card"] and at["behind"], at
        assert b.js("return document.activeElement === "
                    "document.querySelector('#actions-menu button[aria-haspopup=\"menu\"]')")

    def test_a_card_already_in_the_tab_is_replaced_there_never_doubled_in_the_layer(
            self, served):
        """C4567: a card the page drew in the tab's place (a reopened run, C537, or the page
        asked with its ``op``) is the page's one operation card. Asked again from More, the
        new card replaces it there; opened in the layer instead, the page held two
        `#device-op`, and a press's ``hx-target="#device-op"`` answered into the hidden one
        behind the layer (measured on Capture: Record's result drawn behind the preview, which
        stayed on top as if nothing had been recorded)."""
        b = served["b"]
        b.go(served["srv"].url("/v2/device/r3?op=declare_drill"))
        b.wait_for("return !!document.querySelector('#tab-body #device-op') && "
                   f"window.NMAS && {SETTLED}", 15)
        b.click('#actions-menu button[aria-haspopup="menu"]')
        b.wait_for("var m = document.querySelector('#actions-menu .menu');"
                   "return m && getComputedStyle(m).display !== 'none'", 5)
        b.js("window.__asked = 0; document.addEventListener('htmx:afterSettle', function () "
             "{ window.__asked++; }); return 1")
        b.click('#actions-menu .menu-item[data-op="fault-drill"]')
        b.wait_for(f"return window.__asked > 0 && {SETTLED}", 10)
        cards = b.js("return [...document.querySelectorAll('[id=device-op]')].map(function (c)"
                     " { return c.closest('#op-layer') ? 'layer' : 'tab'; })")
        assert cards == ["tab"], cards
        assert "Declare a fault drill on r3" in b.js(
            "return document.querySelector('#tab-body #op-title').textContent")
        assert b.js(LAYER)["open"] is False, "the layer opened over the tab's card"
        assert served["asked"] == [], "opening the card again sends nothing"

    def test_a_live_redraw_behind_it_leaves_the_card_open(self, served):
        b = served["b"]
        self._open_card(b)
        _adjacencies(4, 0)
        b.js("htmx.trigger(document.body, 'nmas:adjacencies')")
        b.wait_for("var t = document.querySelector('#tab-body [data-tile=neighbours]');"
                   f"return t && t.textContent.indexOf('4 up') >= 0 && {SETTLED}", 10)
        at = b.js(LAYER)
        assert at["open"] and at["card"] and not at["inTab"], at


class TestTheCommandBar:
    """Step 7c without script: the bar posts as the Ask card's own Run; a refusal answers in
    the card, nothing sent."""

    def test_a_press_runs_the_card_s_read_and_a_write_is_refused_in_it(self, lab, monkeypatch):  # noqa: F811
        sent = []
        monkeypatch.setattr("modules.connection.with_temp_connection",
                            lambda dev, fn: sent.append(dev) or "")
        _r, html = _get(lab, "/v2/device/r3")
        form = re.search(r'<form class="cmd-bar"[^>]*>.*?</form>', html, re.S).group(0)
        assert 'action="/v2/device/r3/ask?list=Lab"' in form, "a full page without script"
        url = re.search(r'hx-post="([^"]+)"', form).group(1)
        fields = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', form))
        r = lab["client"].post(url, data=dict(fields, command="reload"),
                               headers={"HX-Request": "true"})
        card = r.get_data(as_text=True)
        assert r.status_code == 200 and 'id="ask"' in card
        assert "Not run:" in card and "Nothing was sent to r3" in card
        assert sent == []
