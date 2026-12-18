"""After Collect now, SDN › Flows draws the new snapshot without a reload (C4134; the operator,
2026-11-20, on the Lab 9 hardware: "After Collect now finishes, SDN › Flows does not draw the
new snapshot until the page is reloaded").

Measured here, in a real browser on the real page: Collect now's answer replaces the analyse
card (`#sdn-analyse`) inside the live SDN region (`#sdn`), so the page's merge (static/js/
nmas_v2.js `captureSwapped`, C2810) kept the card as content the person loaded, and the
region's next redraw, on the job's own announcement (`sdn`), never drew the server's new card:
the snapshot the card named stayed the old one. The card is the region's own part, answered in
place (`data-live-part`, as C3360's Run the check again), so the redraw brings it to what the
server draws then.

The data is tests/test_sdn_snapshots.py's: the recorded Ryu of the lab's fabric, collected by
the analyst's own job and kept by its own `build_snapshot` and `save_snapshot`. The job itself
is not run in the browser test: Collect now's start is a stand-in that starts nothing, and the
newer snapshot is kept as the job keeps it, then the page's own announcement is fired as the
relay fires it.
"""
import pytest

from modules.sdn import analyst as AN
from tests.test_sdn_analyst import NET, world  # noqa: F401 (the fixture)
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture)
from tests.test_sdn_snapshots import _keep
from tests.test_swaps_in_a_browser import READY, SETTLED, _browser_or_skip

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

#: Counts each live redraw of a region as it settles (tests/test_live_merge.py's WATCH).
WATCH = """
window.__settled = 0; window.__collected = 0;
document.addEventListener('htmx:afterSettle', function (e) {
  var rc = e.detail && e.detail.requestConfig, ev = rc && rc.triggeringEvent;
  if (ev && String(ev.type).indexOf('nmas:') === 0) window.__settled++;
  if (rc && String(rc.path).indexOf('/v2/sdn/analyse/collect') >= 0) window.__collected++;
});
return 1;
"""

SNAP = "var s = document.getElementById('sdn-an-snap'); return s ? s.textContent : '';"


def test_collect_now_s_new_snapshot_is_drawn_without_a_reload(world, monkeypatch):  # noqa: F811
    browser = _browser_or_skip()
    import app as A

    first = _keep(0)
    started = []
    monkeypatch.setattr(AN, "start_collection",
                        lambda network, **kw: started.append(network) or
                        {"ok": True, "error": "", "running": None})
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(srv.url(f"/v2/sdn/flows?list={NET}"))
            b.wait_for(READY, 15)
            b.js(WATCH)
            assert first["id"] in b.js(SNAP), b.js(SNAP)
            # Collect now, pressed: its answer draws the card in place.
            b.js("var f = document.querySelector('form[hx-post*=\"analyse/collect\"]');"
                 "f.querySelector('button[type=submit]').click(); return 1")
            b.wait_for(f"return window.__collected > 0 && {SETTLED}", 15)
            assert started == [NET]
            # The job keeps a newer snapshot and announces it.
            newer = _keep(1)
            assert newer["id"] != first["id"]
            b.js("window.__before = window.__settled; htmx.trigger(document.body, 'nmas:sdn');"
                 "return 1")
            b.wait_for(f"return window.__settled > window.__before && {SETTLED}", 15)
            drawn = b.js(SNAP)
            paused = b.js("return document.body.textContent.indexOf('Paused while you work') >= 0")
            assert newer["id"] in drawn, (drawn, {"paused": paused})
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
