"""C3105: the top bar's search box takes the focus every time its button opens it.

C3092 measured the Acknowledge form asking a box for the focus before the box was shown, in 4
of 16 opens, and the box took none. At a phone's width the top bar's search box is its button
(board B: `.jump-btn`), and opening it shows the box by a class Alpine binds (`jumpClass`),
then asks it for the focus on Alpine's next tick (static/js/nmas_v2.js `toggleJump`). The row's
measurement, in a real browser under 640 px wide (a 560 px window: geckodriver makes none
narrower than about 500, and this Firefox ignores a pixel ratio set by preference): over 16
opens, each one shows the box and the box holds the focus, so a person types into it at once.
"""
import pytest

OPENS = 16
#: The search box, by its name: its form also holds a hidden field, which comes first. Judged
#: shown by its boxes (`getClientRects`), which hold whatever positions its form.
BOX = "document.querySelector('.topbar > .jump input[name=name]')"


def test_the_search_box_holds_the_focus_on_every_open_at_phone_width():
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A
    with browser.Served(A.app) as srv, \
            browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 560, "height": 900})
            b.go(srv.url("/v2/help/devices"))
            try:
                b.wait_for("return !!(window.Alpine && document.querySelector('.jump-btn')"
                           " && document.querySelector('.jump-btn').offsetParent)", 15)
            except AssertionError:
                seen = b.js("var x = document.querySelector('.jump-btn');"
                            " return {alpine: !!window.Alpine, button: !!x,"
                            " display: x ? getComputedStyle(x).display : null,"
                            " width: window.innerWidth, title: document.title}")
                raise AssertionError(f"the search button is not shown: {seen}")
            assert b.js("return window.innerWidth") <= 640, "not at a phone's width"
            missed = []
            for i in range(OPENS):
                b.click(".jump-btn")
                try:
                    b.wait_for(f"var box = {BOX}; return box.getClientRects().length > 0"
                               " && document.activeElement === box", 2)
                except AssertionError:
                    missed.append((i + 1, b.js(
                        f"var box = {BOX}; var a = document.activeElement;"
                        " return {shown: box.getClientRects().length > 0,"
                        " active: a ? a.tagName + ' ' + (a.name || a.className) : null}")))
                b.click(".jump-btn")          # closed again, as a person closes it
                b.wait_for(f"return {BOX}.getClientRects().length === 0", 2)
            assert not missed, f"the box did not hold the focus on opens {missed} of {OPENS}"
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
