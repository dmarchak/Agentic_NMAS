"""Settings › Installation › Notifications' Email relay card keeps drawing the relay as saved
after a person opens Replace… and cancels it (C3390's survey; the class C4134 and C3360 fixed).

Measured here, in a real browser on the real page: Replace… and its Cancel answer into the
card (`#card-relay`) inside the live Notifications tab (`#notify-tab`), so the page's merge
(static/js/nmas_v2.js `captureSwapped`, C2810) kept Cancel's card as content the person
loaded, and a relay another person saved afterwards was never drawn (C2405's promise for the
tab). At rest, with nothing opened and no result in it, the card is the tab's own part
(`data-live-part`), so the next redraw brings the relay as saved; a result (Saved, Password
replaced, a test's outcome) and an opened form stay the person's, as before.

The relay is saved through the settings' one write path, as tests/test_notify_v2.py saves it;
the tab's own announcement is fired as the relay fires it.
"""
import pytest

from tests.test_sdn_connections import networks  # noqa: F401 (the fixture)
from tests.test_swaps_in_a_browser import READY, SETTLED, _browser_or_skip

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

TAB = "/v2/settings/installation?tab=notifications"

#: Counts each live redraw of a region, and each answer into the relay card, as it settles.
WATCH = """
window.__settled = 0; window.__card = 0;
document.addEventListener('htmx:afterSettle', function (e) {
  var rc = e.detail && e.detail.requestConfig, ev = rc && rc.triggeringEvent;
  if (ev && String(ev.type).indexOf('nmas:') === 0) window.__settled++;
  if (rc && /\\/relay\\/password\\/form|\\/card\\/relay$/.test(String(rc.path))) window.__card++;
});
return 1;
"""

PRESS = """
var a = document.querySelector('#card-relay a[hx-get$=' + JSON.stringify(arguments[0]) + ']');
if (!a) return 0;
window.__before = window.__card; a.click(); return 1;
"""

HOST = "var i = document.getElementById('f-relay-notify_smtp_host'); return i ? i.value : null;"


def _save_host(host):
    from modules.settings_schema import write_settings
    assert write_settings({"notify_smtp_host": host, "notify_smtp_username": "mercury",
                           "notify_smtp_from": "mercury@example.com"}, actor="t")["ok"]


def _redraw(b):
    b.js("window.__before = window.__settled; "
         "htmx.trigger(document.body, 'nmas:settings'); return 1")
    b.wait_for(f"return window.__settled > window.__before && {SETTLED}", 15)


def _press(b, ends_with):
    assert b.js(PRESS, ends_with) == 1, f"no control in the relay card asks {ends_with}"
    b.wait_for(f"return window.__card > window.__before && {SETTLED}", 15)


def test_a_relay_saved_after_replace_is_cancelled_is_drawn_without_a_reload(networks):  # noqa: F811,E501
    browser = _browser_or_skip()
    import app as A

    _save_host("smtp.example.com")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(srv.url(TAB))
            b.wait_for(READY, 15)
            b.js(WATCH)
            assert b.js(HOST) == "smtp.example.com"
            # At rest, the tab's redraw draws a relay saved elsewhere (C2405).
            _save_host("relay1.example.com")
            _redraw(b)
            assert b.js(HOST) == "relay1.example.com"
            # Replace… opened, then cancelled: the card is at rest again.
            _press(b, "/relay/password/form")
            assert b.js("return !!document.getElementById('f-relay-password')")
            _press(b, "/card/relay")
            assert not b.js("return !!document.getElementById('f-relay-password')")
            assert b.js(HOST) == "relay1.example.com"
            # Another save of the relay, then the tab's redraw: drawn in place.
            _save_host("relay2.example.com")
            _redraw(b)
            drawn = b.js(HOST)
            paused = b.js("return document.body.textContent.indexOf('Paused while') >= 0")
            assert drawn == "relay2.example.com", (drawn, {"paused": paused})
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
