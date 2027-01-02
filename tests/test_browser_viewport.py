"""A phone's page is drawn at the phone's width from its start (C4741).

Firefox will not make a window narrower than 500 px: asked for 390, the window and the page's
`innerWidth` are 500 (measured 2027-01-02 on the laptop's Firefox 156, at a pixel density of 1
and 2 alike). The board shots held a phone's page to 390 by setting the root's `maxWidth` after
it loaded, so whatever the page laid out on load (Monitoring's tab strip scrolled to its lit
tab) was placed for 500 and shot at 390: the Heartbeat tab was cut at the right edge where a
real phone has it whole. `tests/browser.Browser(viewport=(w, h))` sets the page's viewport
through WebDriver BiDi at the session's start, so the page loads at the phone's width.

Here, in a real Firefox: the page loads at 390 with the window still at Firefox's 500, a
window resize leaves it there, a second navigation keeps it, a full-page shot is 390 CSS pixels
wide at the session's pixel density, and a page that places something on load places it for
390 (a strip scrolled to its last item on load shows that item whole). Two sessions at once
each get their own viewport (each its own BiDi port; geckodriver's default, 9222, is shared).
"""
import base64
import struct

import pytest

from tests import browser

PHONE = (390, 1000)

#: A strip wider than the page, scrolled as it is parsed to its last item, as Monitoring's tab
#: strip scrolls to its lit tab on load: whether the last item ends inside the page says where
#: the strip was laid out. Written into a blank page (`document.write`) as the page's parse.
STRIP = (
    "<meta name=viewport content='width=device-width'>"
    "<style>body{margin:0}#s{display:flex;overflow-x:auto;white-space:nowrap}"
    "#s a{flex:0 0 auto;padding:0 18px;font:16px monospace}</style>"
    "<div id=s>" + "".join(f"<a>tab{n}</a>" for n in range(12)) + "</div>"
    "<script>var s=document.getElementById('s'), l=s.lastElementChild;"
    "s.scrollLeft=l.offsetLeft+l.offsetWidth-s.clientWidth;</script>")


def _png_width(png_b64: str) -> int:
    raw = base64.b64decode(png_b64)
    return struct.unpack(">II", raw[16:24])[0]


@pytest.fixture
def firefox():
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])


def test_a_phone_page_loads_at_the_phones_width(firefox):
    with browser.Browser(prefs={"layout.css.devPixelsPerPx": "2.0"}, viewport=PHONE) as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 390, "height": 1000})
        b.go("about:blank")
        b.js("document.open(); document.write(arguments[0]); document.close(); return 1", STRIP)
        got = b.js("return [innerWidth, document.documentElement.clientWidth, outerWidth, "
                   "devicePixelRatio]")
        assert got[:2] == [390, 390], got
        assert got[2] >= 500, f"the premise: the window stays at Firefox's minimum ({got})"
        last = b.js("var s=document.getElementById('s'), r=s.lastElementChild"
                    ".getBoundingClientRect(); return [r.left, r.right, s.clientWidth]")
        assert 0 <= last[0] and last[1] <= last[2] + 0.5 and last[2] == 390, (
            f"the strip was laid out for another width: its last item at {last[:2]} in a "
            f"strip {last[2]} wide")
        shot = b._call("GET", f"/session/{b.session}/moz/screenshot/full")
        assert _png_width(shot) == 390 * got[3], (_png_width(shot), got[3])
        b.go("data:text/html,<p>again</p>")
        assert b.js("return innerWidth") == 390, "a second navigation keeps the viewport"


def test_without_a_viewport_the_window_is_what_firefox_allows(firefox):
    """The control beside it: no viewport, the same window asked for, and the page is 500."""
    with browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 390, "height": 1000})
        b.go("data:text/html,<p>x</p>")
        assert b.js("return innerWidth") >= 500
        assert not b.bidi_url and b.bidi_port is None, "BiDi is asked for only with a viewport"


def test_two_sessions_at_once_each_hold_their_own_viewport(firefox):
    """The second starts while the first is open and holds its BiDi port: on one shared port
    the second's commands reach the first's Firefox (its handshake refused, or 404 for a
    session that Firefox does not hold)."""
    with browser.Browser(viewport=(360, 900)) as first:
        with browser.Browser(viewport=(412, 900)) as second:
            assert first.bidi_port != second.bidi_port
            for b in (first, second):
                b.go("data:text/html,<p>x</p>")
            assert [first.js("return innerWidth"), second.js("return innerWidth")] == [360, 412]
