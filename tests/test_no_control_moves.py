"""No control moves when a row opens and the page begins to scroll (C3468; the operator,
2026-11-13: "no control moves when its result appears").

Measured 2026-11-13 in a real browser at 1280 px, each screen's controls pressed once from a
window the page fitted (143 presses on Needs attention, the incident page, the heal card on a
device's History tab, History, Settings › Self-healing and Logs): on every one of those
screens, an answer that made the page taller than its window grew the window's scrollbar,
which took 12 px from the layout (45 of the 143 presses): a History row's own summary became
12 px narrower and everything placed from the right moved 12 px left (the timeline's help link,
the right column of a two-column page 6 px). One cause for every screen, held here on the three
pages the suite's lab draws rows on: the frame keeps the scrollbar's place whether or not the
page scrolls (`scrollbar-gutter: stable` on the page, static/css/nmas-v2.css).

- **The case is reached:** the window is made as tall as the page, so the page does not scroll;
  rows are opened until it does (both asserted, so the test cannot pass on a page that never
  began to scroll).
- **Nothing moved sideways:** the layout is as wide after as before, and every control drawn
  before is at the same x with the same width; the opened row's own summary is where it was.
- **Each read is of a settled page** (the pattern of `tests.browser.Browser.settled_place`):
  two equal reads `PLACE_STEP_S` apart, and a page still moving at the bound fails.
"""

import time

import pytest

from tests import browser as BR
from tests.test_device_v2 import lab  # noqa: F401 - the fixture
from tests.test_history_paging import _fleet, stores  # noqa: F401 - the fixture
from tests.test_swaps_in_a_browser import READY, served  # noqa: F401

#: Every control drawn in the page's main area, and each part of the top bar, with its place
#: in the document: ``{key: [x, width]}``, the layout's width and whether the page scrolls. A
#: key is the control's tag, its words and its turn among those alike.
PLACES = r"""
function vis(e) { var r = e.getBoundingClientRect(), s = getComputedStyle(e);
  // A closed <details> keeps its content's boxes (content-visibility: hidden) without
  // drawing them: a control in one is not on the page until its row opens.
  for (var d = e.parentElement && e.parentElement.closest('details'); d;
       d = d.parentElement && d.parentElement.closest('details')) {
    var own = e.closest('summary');
    if (!d.open && !(own && own.parentElement === d)) return false;
  }
  return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; }
var seen = {}, out = {};
document.querySelectorAll('main button, main summary, main select, main input:not([type=hidden]),'
    + ' main a, header.topbar > *').forEach(function (e) {
  if (!vis(e)) return;
  var words = (e.innerText || e.value || e.getAttribute('aria-label') || e.name || '')
      .trim().replace(/\s+/g, ' ').slice(0, 50);
  var base = e.tagName.toLowerCase() + '|' + words;
  seen[base] = (seen[base] || 0) + 1;
  var r = e.getBoundingClientRect();
  out[base + '|' + seen[base]] = [Math.round((r.left + window.scrollX) * 10) / 10,
                                  Math.round(r.width * 10) / 10];
});
var d = document.documentElement;
return {places: out, layout: d.clientWidth, window: window.innerWidth,
        scrolls: d.scrollHeight > window.innerHeight, tall: d.scrollHeight,
        inner: window.innerHeight};
"""

#: Each page, and its rows' summaries (opened in turn until the page scrolls).
PAGES = (("/v2/history?since=", ".hist-tl details.tl-row > summary"),
         ("/v2/device/r3?tab=history", "#history details.tl-row > summary"),
         ("/v2/", "#attention details.att > summary"))


def _settled(b, bound=None):
    """PLACES once two reads `PLACE_STEP_S` apart agree; a page still moving at *bound* fails
    naming what differed, and returns nothing."""
    bound = BR.PLACE_SETTLE_BOUND_S * 4 if bound is None else bound
    reads = [b.js(PLACES)]
    deadline = time.monotonic() + bound
    while True:
        time.sleep(BR.PLACE_STEP_S)
        reads.append(b.js(PLACES))
        if reads[-1] == reads[-2]:
            return reads[-1]
        if time.monotonic() > deadline:
            raise AssertionError(
                f"the page did not settle within {bound} s (two equal reads {BR.PLACE_STEP_S} s "
                f"apart): layout {[r['layout'] for r in reads]}, height "
                f"{[r['tall'] for r in reads]}")


def _fit(b):
    """The window made as tall as the page, so the page does not scroll."""
    for _ in range(4):
        got = _settled(b)
        if not got["scrolls"]:
            return got
        rect = b._call("GET", f"/session/{b.session}/window/rect")
        b._call("POST", f"/session/{b.session}/window/rect",
                {"width": rect["width"], "height": rect["height"] + got["tall"] - got["inner"] + 24})
    raise AssertionError(f"the window could not be made to fit the page: {got['tall']} px tall "
                         f"in {got['inner']} px")


def _moved(before, after) -> list:
    """Each control drawn before whose x or width differs after, by more than half a pixel."""
    out = []
    for key, (x, w) in before["places"].items():
        if key in after["places"]:
            ax, aw = after["places"][key]
            if abs(ax - x) > 0.5 or abs(aw - w) > 0.5:
                out.append((key, [x, w], [ax, aw]))
    return out


@pytest.mark.parametrize("path,rows", PAGES)
def test_a_row_that_opens_moves_nothing_sideways_when_the_page_begins_to_scroll(
        served, stores, path, rows):  # noqa: F811
    srv, b = served
    stores(c=_fleet(12))
    b.go(srv.url(path))
    b.wait_for(f"return {READY[len('return '):]} && "
               f"document.querySelectorAll(arguments[0]).length >= 3", 20, rows)
    before = _fit(b)
    assert not before["scrolls"] and len(before["places"]) >= 12, (path, before["tall"])
    top = ("var r = document.querySelectorAll(arguments[0])[0].getBoundingClientRect();"
           "return Math.round((r.top + window.scrollY) * 10) / 10")
    first_top, opened = b.js(top, rows), 0
    for i in range(int(b.js("return document.querySelectorAll(arguments[0]).length", rows))):
        b.js("var s = document.querySelectorAll(arguments[0])[arguments[1]];"
             "s.scrollIntoView({block: 'nearest'}); s.click(); return 1", rows, i)
        opened += 1
        after = _settled(b)
        if after["scrolls"]:
            break
    assert opened and after["scrolls"], \
        (path, "no row made the page scroll: the case was not reached", opened, after["tall"])
    assert after["window"] == before["window"] == 1280, (path, before["window"], after["window"])
    assert after["layout"] == before["layout"], \
        (path, f"the layout was {before['layout']} px wide and is {after['layout']} px once "
               f"the page scrolls: a scrollbar took its place from the page")
    moved = _moved(before, after)
    assert not moved, (path, f"{len(moved)} of {len(before['places'])} controls moved sideways",
                       moved[:4])
    assert len(set(before["places"]) & set(after["places"])) >= 12, \
        (path, "the controls drawn before are not the ones read after")
    assert b.js(top, rows) == first_top, (path, "the first opened row's own summary moved")


#: Each tab of the device page's strip: ``[x, width]`` and whether it is the chosen one.
TABS = r"""
return Array.prototype.map.call(document.querySelectorAll('.tabs[role=tablist] > .tab'),
  function (t) { var r = t.getBoundingClientRect();
    return [t.textContent.trim(), Math.round(r.left * 10) / 10, Math.round(r.width * 10) / 10,
            t.classList.contains('on')]; });
"""


def test_choosing_another_tab_moves_no_tab(served, stores):  # noqa: F811
    """C3484: the chosen tab is marked without a change of width, so choosing another moves no
    tab of the strip (a heavier weight on the chosen one moved them 0.6 to 3.3 px)."""
    srv, b = served
    stores(c=_fleet(12))
    b.go(srv.url("/v2/device/r3?tab=overview"))
    b.wait_for(f"return {READY[len('return '):]} && "
               "document.querySelectorAll('.tabs[role=tablist] > a.tab').length >= 3", 20)
    before = b.js(TABS)
    chosen = [t[0] for t in before if t[3]]
    other = next(t[0] for t in before if not t[3])
    assert len(before) >= 3 and len(chosen) == 1, before
    b.js("var want = arguments[0];"
         "Array.prototype.find.call(document.querySelectorAll('.tabs[role=tablist] > a.tab'),"
         " function (t) { return t.textContent.trim() === want; }).click(); return 1", other)
    b.wait_for("var t = document.querySelector('.tabs[role=tablist] > .tab.on');"
               "return !!t && t.textContent.trim() === arguments[0]", 20, other)
    _settled(b)
    after = b.js(TABS)
    assert [t[0] for t in after if t[3]] == [other], after
    moved = [(a[0], a[1:3], z[1:3]) for a, z in zip(before, after)
             if abs(a[1] - z[1]) > 0.25 or abs(a[2] - z[2]) > 0.25]
    assert not moved, f"choosing {other} over {chosen[0]} moved {moved}"


def test_c4664_a_busy_tab_moves_no_tab(served, stores):  # noqa: F811
    """C4664 (coverage-nightly #89): a tab whose answer is slow is busy on itself, its spinner
    after its label; the spinner takes no room in the strip, so no tab moves while it waits
    (it widened the tab 20 px and moved each tab after it). The tab's request is held in the
    page until the strip is read, so it is read while the pressed tab is busy, whatever the
    answer's timing; then it is let go and the tab is chosen."""
    srv, b = served
    stores(c=_fleet(12))
    b.go(srv.url("/v2/device/r3?tab=overview"))
    b.wait_for(f"return {READY[len('return '):]} && "
               "document.querySelectorAll('.tabs[role=tablist] > a.tab').length >= 3", 20)
    _settled(b)
    before = b.js(TABS)
    name = b.js("var send = XMLHttpRequest.prototype.send; window.__held = [];"
                "XMLHttpRequest.prototype.send = function (body) { var x = this;"
                " window.__held.push(function () { send.call(x, body); }); };"
                "var t = document.querySelector('.tabs[role=tablist] > a.tab:not(.on)');"
                "t.click(); return t.textContent.trim();")
    got = b.js("var want = arguments[0]; var t = Array.prototype.find.call("
               " document.querySelectorAll('.tabs[role=tablist] > a.tab'),"
               " function (x) { return x.textContent.trim() === want; });"
               "var s = getComputedStyle(t, '::after');"
               "return [window.__held.length, t.classList.contains('htmx-request')"
               " || t.getAttribute('aria-busy') === 'true', s.content, s.position];", name)
    during = b.js(TABS)
    held, busy, content, position = got
    assert held >= 1 and busy and content not in ("none", "normal", "") \
        and position == "absolute", (name, got)
    moved = [(a[0], a[1:3], z[1:3]) for a, z in zip(before, during)
             if abs(a[1] - z[1]) > 0.25 or abs(a[2] - z[2]) > 0.25]
    assert not moved, f"{name} busy moved {moved}"
    b.js("window.__held.forEach(function (f) { f(); }); return 1")
    b.wait_for("var t = document.querySelector('.tabs[role=tablist] > .tab.on');"
               "return !!t && t.textContent.trim() === arguments[0]", 20, name)


def test_a_line_showing_words_is_as_tall_as_one_showing_a_button(served, stores):  # noqa: F811
    """C3561: a Needs attention line whose action is words (`.att-said`) is as tall as a line
    whose action is a button (it was about 41 px against about 50)."""
    srv, b = served
    stores(c=_fleet(12))
    b.go(srv.url("/v2/"))
    b.wait_for(f"return {READY[len('return '):]} && "
               "document.querySelectorAll('#attention details.att > summary').length >= 3", 20)
    _settled(b)
    lines = b.js("return Array.prototype.map.call(document.querySelectorAll("
                 "'#attention details.att > summary.att-line'), function (s) {"
                 "  return [s.querySelector('.att-said') ? 'words' : "
                 "          (s.querySelector('.btn') ? 'button' : 'neither'),"
                 "          Math.round(s.getBoundingClientRect().height * 10) / 10]; })")
    words = [h for k, h in lines if k == "words"]
    buttons = [h for k, h in lines if k == "button"]
    assert words and buttons, ("the case is not reached: lines with words and with a button", lines)
    assert max(words + buttons) - min(words + buttons) <= 1, lines
    # Opened, a line showing words keeps its height: its row opens under it, the line unmoved.
    find = ("var s = Array.prototype.find.call(document.querySelectorAll("
            "'#attention details.att > summary.att-line'), function (x) {"
            "  return x.querySelector('.att-said'); });")
    b.js(find + "s.click();")
    opened = b.js(find + "return [s.parentNode.open, "
                         "        Math.round(s.getBoundingClientRect().height * 10) / 10];")
    assert opened[0] is True and abs(opened[1] - words[0]) <= 1, (opened, lines)
