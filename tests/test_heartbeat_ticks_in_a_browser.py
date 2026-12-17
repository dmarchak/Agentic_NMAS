"""C1581: the heartbeat page's write carries exactly the boxes a person sees ticked.

A write meant for one device carried three, and a reload drew a box ticked that the page had
not ticked (the browser restored it). In a real browser, on tests/test_heartbeat_remeasure.py's
`lab` (s3's real arrivals; s9 needs a window, s3 does not): the confirm names the devices the
press will carry and follows each tick; a reload draws only the page's own ticks; and the press
writes exactly the ticked devices, by Mercury's own record of the write.
"""
import pytest

from tests.test_heartbeat_remeasure import _held, lab  # noqa: F401  (the fixture)

#: The page draws the heartbeat-plan reader's held plan (C3166): the real reader runs first.
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

WRITES = "return document.querySelector('#hb-writes').textContent"


def test_the_press_carries_exactly_the_ticks_drawn_and_a_reload_restores_none(lab):  # noqa: F811
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A
    _held()
    with browser.Served(A.app) as srv, browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(srv.url("/v2/monitoring/heartbeat"))
        b.wait_for("return !!window.Alpine && !!document.querySelector('#hb-writes')"
                   " && document.querySelector('#hb-writes').textContent.length > 0", 15)
        assert b.js(WRITES) == "Writes the new window of s9, and no other."
        b.click("#hb-pick-s3")
        b.wait_for(WRITES + " === 'Writes the new windows of s3 and s9, and no other.'", 5)
        b.click("#hb-pick-s9")
        b.wait_for(WRITES + " === 'Writes the new window of s3, and no other.'", 5)
        b.click("#hb-pick-s3")
        b.wait_for(WRITES + " === 'Nothing is ticked: nothing will be written.'", 5)

        # A reload draws the page's own ticks, never the ones the browser remembers.
        b.click("#hb-pick-s3")
        b.wait_for(WRITES + " === 'Writes the new window of s3, and no other.'", 5)
        b.js("window.__before_reload = 1; location.reload(); return 1")
        b.wait_for("return !window.__before_reload && !!window.Alpine"
                   " && document.readyState === 'complete'"
                   " && !!document.querySelector('#hb-writes')"
                   " && document.querySelector('#hb-writes').textContent.length > 0", 15)
        ticks = b.js("return [document.querySelector('#hb-pick-s3').checked,"
                     " document.querySelector('#hb-pick-s9').checked]")
        assert ticks == [False, True], f"after a reload, s3 and s9 ticked: {ticks}"
        assert b.js(WRITES) == "Writes the new window of s9, and no other."

        # The press: s3 ticked as well, and the write carries those two and no other.
        b.click("#hb-pick-s3")
        b.wait_for(WRITES + " === 'Writes the new windows of s3 and s9, and no other.'", 5)
        b.click("#hb-confirm")
        b.wait_for("return !!document.querySelector('#hb-pending')", 15)
    got = lab["HW"].last_written()
    assert got.get("picked") == ["s3", "s9"], got
