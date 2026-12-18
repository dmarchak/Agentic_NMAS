"""SDN › Responses' loop log keeps drawing the newest run's new lines after a person picks it
(C3390's survey; the class C4134 and C3360 fixed).

Measured here, in a real browser on the real page: the run picker's answer replaces the log
(`#sdn-log`) inside the live SDN region (`#sdn`), so the page's merge (static/js/nmas_v2.js
`captureSwapped`, C2810) keeps it as content the person loaded. For an older run that is the
person's choice and stays. For the newest run, picked back after an older one, it is exactly
what the region draws itself, yet the merge kept it as it was when picked, so the loop's new
lines never appeared. Drawn for the newest run the log is the region's own part
(`data-live-part`), and the next redraw brings its new lines.

The log is written by the loop's own `say`, as tests/test_sdn_loop_log.py writes it; the
page's own announcement is fired as the relay fires it.
"""
import pytest

from modules.sdn import loop as LP
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture)
from tests.test_sdn_loop_log import T0, a_run
from tests.test_swaps_in_a_browser import READY, SETTLED, _browser_or_skip

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

#: Counts each live redraw of a region, and each answer of the picker, as it settles.
WATCH = """
window.__settled = 0; window.__picked = 0;
document.addEventListener('htmx:afterSettle', function (e) {
  var rc = e.detail && e.detail.requestConfig, ev = rc && rc.triggeringEvent;
  if (ev && String(ev.type).indexOf('nmas:') === 0) window.__settled++;
  if (rc && String(rc.path).indexOf('/v2/sdn/log') >= 0) window.__picked++;
});
return 1;
"""

PICK = """
var s = document.getElementById('sdn-log-run'); s.value = arguments[0];
window.__before = window.__picked;
s.dispatchEvent(new Event('change', {bubbles: true})); return 1;
"""

LOG = "var l = document.querySelector('#sdn-log pre.sdn-log'); return l ? l.textContent : '';"


def _redraw(b):
    b.js("window.__before = window.__settled; htmx.trigger(document.body, 'nmas:sdn'); return 1")
    b.wait_for(f"return window.__settled > window.__before && {SETTLED}", 15)


def test_the_newest_run_picked_back_draws_its_new_lines_an_older_run_stays(networks):  # noqa: F811,E501
    browser = _browser_or_skip()
    import app as A

    first = a_run(t0=T0, passes=2)
    second = a_run(t0=T0 + 600, passes=2)
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(srv.url("/v2/sdn/responses?list=Default"))
            b.wait_for(READY, 15)
            b.js(WATCH)
            assert "pass 001: nothing new" in b.js(LOG)
            # An older run picked: the person's view, kept across a redraw.
            b.js(PICK, first)
            b.wait_for(f"return window.__picked > window.__before && {SETTLED}", 15)
            assert f"as job {first}" in b.js(LOG)
            LP.say("Default", "read", "pass 900: a line while the older run is read",
                   now=T0 + 700)
            _redraw(b)
            kept = b.js(LOG)
            assert f"as job {first}" in kept and "pass 900" not in kept, kept[:300]
            # The newest run picked back: the region's own part, its new line drawn.
            b.js(PICK, second)
            b.wait_for(f"return window.__picked > window.__before && {SETTLED}", 15)
            assert "pass 900" in b.js(LOG)
            LP.say("Default", "read", "pass 901: a line after the newest run was picked",
                   now=T0 + 710)
            _redraw(b)
            drawn = b.js(LOG)
            paused = b.js("return document.body.textContent.indexOf('Paused while') >= 0")
            assert "pass 901" in drawn, (drawn[:300], {"paused": paused})
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
