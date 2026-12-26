"""C1043: the NetBox page's info icon is whole at phone width.

(The operator's walk W2, 2026-10-17, step 16, screenshot 10: the (i) beside the page's title was
clipped at phone width.) A real browser draws /v2/netbox in a frame of each width and reads the
icon's box against the screen and against every ancestor that clips what overflows it.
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
MEASURE = (IN_FRAME + "var i=d.querySelector('.page-title h1 .info-link'), r=i.getBoundingClientRect(),"
           " cut=[];"
           "for (var e=i.parentElement; e && e !== d.documentElement; e=e.parentElement) {"
           " var s=w.getComputedStyle(e), b=e.getBoundingClientRect();"
           " if ((s.overflowX !== 'visible' || s.overflowY !== 'visible' || s.clipPath !== 'none')"
           "  && (r.left < b.left - 0.5 || r.right > b.right + 0.5 || r.top < b.top - 0.5 ||"
           "      r.bottom > b.bottom + 0.5))"
           "  cut.push((e.className || e.tagName) + ' ' + s.overflowX + '/' + s.overflowY); }"
           "return {inner: w.innerWidth, box: [Math.round(r.left), Math.round(r.top),"
           " Math.round(r.right), Math.round(r.bottom)], w: r.width, h: r.height, cut: cut};")


@pytest.fixture
def framed(monkeypatch):
    """The strict policy's `frame-ancestors 'none'` relaxed to 'self' for the measuring frame
    alone, as tests/test_v2_layout_in_a_browser.py does (a window is no narrower than 500 CSS
    px, so each width is a same-origin frame)."""
    from modules import csp
    assert "frame-ancestors 'none'" in csp.STRICT_POLICY
    monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
        "frame-ancestors 'none'", "frame-ancestors 'self'"))


@pytest.mark.parametrize("width", [320, 360, 390, 430])
def test_in_a_browser_the_title_s_info_icon_is_whole(framed, served, width):
    srv, b = served
    b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
    b.go(srv.url("/v2/netbox"))
    b.wait_for("return !!window.Alpine && !!document.querySelector('.page-title h1')", 15)
    b.js(FRAME, width)
    b.wait_for(IN_FRAME + "return !!(d.querySelector && d.querySelector('.page-title h1 .info-link')"
               " && w.Alpine)", 15)
    got = b.js(MEASURE)
    assert got["inner"] == width, got
    assert got["w"] >= 12 and got["h"] >= 12, ("the icon is not drawn whole", got)
    assert got["box"][0] >= 0 and got["box"][2] <= width, ("the icon is off the screen", got)
    assert not got["cut"], ("an ancestor clips the icon", got)
