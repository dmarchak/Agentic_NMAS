"""An open incident page's Costs line follows the network's automatic-troubleshooting switch
without a reload (C3874; the operator, 2026-11-16: r7's Costs card read "Start AI
troubleshooting automatically…: off for Default" while the strip's switch read On).

The switch's route announces `settings` and `drift` (modules/invalidation.py), and the incident
page's live region re-reads on `drift`; the AI section (`#inc-fixit`) is the region's own part
(`data-live-part`), so a redraw brings it to what the server draws. Measured here in a real
browser on the real page: the switch turned on as `background.turn_on` writes it
(tests/test_fixit_auto.py's `turn_on`, through the settings' one writer), the page's own
`drift` announcement fired as the relay fires it, and the Costs line read again.
"""
import time

from tests.test_fixit_auto import turn_on
from tests.test_fixit_section_v2 import NET, attempt, plant
from tests.test_fixit_section_v2 import web  # noqa: F401 (the fixture)
from tests.test_heal_resubscribe import lab  # noqa: F401 (the fixture `web` builds on)
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture `lab` builds on)
from tests.test_swaps_in_a_browser import SETTLED, _browser_or_skip

WATCH = """
window.__settled = 0; window.__handed = 0;
document.addEventListener('htmx:afterSettle', function (e) {
  var rc = e.detail && e.detail.requestConfig, ev = rc && rc.triggeringEvent;
  if (ev && String(ev.type).indexOf('nmas:') === 0) window.__settled++;
  if (rc && String(rc.path).indexOf('/handover') >= 0) window.__handed++;
});
return 1;
"""

AUTO = ("var p = document.querySelector('#inc-fixit .fixit-auto');"
        "return p ? [p.getAttribute('data-auto'), p.textContent.replace(/\\s+/g, ' ')] : null;")


def test_the_costs_line_reads_on_once_the_switch_is_turned_on_without_a_reload(web):  # noqa: F811
    browser = _browser_or_skip()
    import app as APP

    iid = plant()
    attempt(web)
    with browser.Served(APP.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
            b.go(srv.url(f"/v2/incident/{iid}?list={NET}"))
            b.wait_for("return !!document.querySelector('#inc-fixit .fixit-auto')", 15)
            b.js(WATCH)
            before = b.js(AUTO)
            assert before[0] == "off" and f"off for {NET}" in before[1], before
            # A press first, answered in place (Hand over, kept and sent to nobody): the
            # section is then the answer the press drew, the case the live merge must still
            # bring to the server's drawing.
            b.js("var f = document.querySelector('form[hx-post*=\"/handover\"]');"
                 "htmx.trigger(f, 'submit'); return 1")
            b.wait_for(f"return window.__handed > 0 && {SETTLED}", 15)
            assert b.js("return document.getElementById('inc-fixit').getAttribute("
                        "'data-state')") == "handed_over"
            assert b.js(AUTO)[0] == "off"
            turn_on(time.time())
            b.js("window.__before = window.__settled; htmx.trigger(document.body, 'nmas:drift');"
                 "return 1")
            b.wait_for(f"return window.__settled > window.__before && {SETTLED}", 15)
            after = b.js(AUTO)
            paused = b.js("return document.body.textContent.indexOf('Paused while') >= 0")
            assert after[0] == "on" and f"on for {NET}" in after[1], (after, {"paused": paused})
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
