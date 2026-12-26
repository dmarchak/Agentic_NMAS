"""C918: the Devices selection bar's Actions menu stays on the screen at every width.

(Found 2026-10-16 in the 390 px board shot: when the bar wraps, Actions starts its second line at
the left, and the menu, anchored to Actions' right edge and at least 240 px wide, ran off the
screen's left edge.) At phone width the menu is now anchored to the bar, under it at its
right edge (static/css/nmas-v2.css, `.dev-bar .menu-wrap`). On test_devices_v2's inventory (r2 and r6), a real
browser draws the page in a frame of each width, ticks r6, opens Actions and reads where the
bar's second line and the menu are. A width where the bar wraps is reached (the case the
finding needs), and one where it does not keeps the menu under Actions as before.
"""

import pytest

from tests.test_devices_selection_survives import served  # noqa: F401 (the fixture)
from tests.test_devices_v2 import inv  # noqa: F401 (the fixture)
from tests.test_profile_apply import lab  # noqa: F401 (the fixture)

FRAME = ("var f=document.createElement('iframe'); f.id='phone'; f.width=String(arguments[0]);"
         "f.height='800'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
         "f.style.maxWidth='none'; f.style.border='0'; f.style.zIndex='9999';"
         "f.src=location.href; document.documentElement.appendChild(f); return 1")
IN_FRAME = ("var d=document.getElementById('phone').contentDocument;"
            "if (!d || !d.defaultView) return null; var w=d.defaultView;")
READY = (IN_FRAME + "return !!(w.htmx && w.Alpine && d.querySelector('#dev-r6') &&"
         " !d.querySelector('.htmx-swapping, .htmx-settling, .htmx-request'))")
MEASURE = (IN_FRAME + "var bar=d.querySelector('#dev-bar'), acts=bar.querySelector('.dev-bar-acts'),"
           " said=bar.firstElementChild, m=bar.querySelector('.menu'),"
           " r=m.getBoundingClientRect(), b=bar.getBoundingClientRect();"
           "return {inner: w.innerWidth, wrapped: acts.getBoundingClientRect().top >="
           " said.getBoundingClientRect().bottom, shown: w.getComputedStyle(m).display !== 'none',"
           " menu: [Math.round(r.left), Math.round(r.right)],"
           " bar: [Math.round(b.left), Math.round(b.right)]};")


@pytest.fixture
def framed(monkeypatch):
    """The strict policy's `frame-ancestors 'none'` relaxed to 'self' for the measuring frame
    alone, as tests/test_v2_layout_in_a_browser.py does (a window is no narrower than 500 CSS
    px, so each width is a same-origin frame)."""
    from modules import csp
    assert "frame-ancestors 'none'" in csp.STRICT_POLICY
    monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
        "frame-ancestors 'none'", "frame-ancestors 'self'"))


@pytest.mark.parametrize("width", [320, 390, 430, 768])
def test_in_a_browser_the_actions_menu_opens_on_the_screen(framed, served, width):
    srv, b = served
    b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
    b.go(srv.url("/v2/devices"))
    b.wait_for("return !!window.Alpine && !!document.querySelector('#dev-r6')", 15)
    b.js(FRAME, width)
    b.wait_for(READY, 15)
    b.js(IN_FRAME + "d.getElementById('dev-r6').click(); return 1")
    b.wait_for(IN_FRAME + "return /1 selected/.test(d.querySelector('#dev-bar').textContent)", 5)
    b.js(IN_FRAME + "d.querySelector('#dev-bar [aria-haspopup=menu]').click(); return 1")
    b.wait_for(IN_FRAME + "var m=d.querySelector('#dev-bar .menu');"
               " return w.getComputedStyle(m).display !== 'none'", 5)
    got = b.js(MEASURE)
    assert got["inner"] == width and got["shown"], got
    if width <= 390:
        # The case the finding needs: the bar wraps, Actions starting its second line.
        assert got["wrapped"], got
    assert got["menu"][0] >= 0 and got["menu"][1] <= width, (
        "the Actions menu runs off the screen", got)
    if width <= 640:
        # It is anchored to the bar: under it, inside it, at its right edge.
        assert got["bar"][0] <= got["menu"][0] and got["bar"][1] - 1 <= got["menu"][1] <= (
            got["bar"][1]), got
