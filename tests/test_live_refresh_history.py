"""History's Verify and Push answer survives the header's live redraw (PHASE8_PLAN 21.2 (4),
C2268): a person's own result is drawn outside the live region.

The two buttons answered beside themselves, inside `#hist-remote`, which a push's own `remote`
announcement redraws: the answer went with it. nmas_history.js `remotePost` now writes it to
`#hist-remote-answer`, beside the header, which no redraw touches. On tests/test_history_v2.py's
world (its own lab), the remote "ahead" so both buttons are drawn; in a real browser.
"""

import time

import pytest

from tests.test_history_v2 import client, lab, repo  # noqa: F401 - the fixtures

SLOT = "document.getElementById('hist-remote-answer')"


def test_history_s_verify_answer_survives_the_header_s_redraw(client, monkeypatch):  # noqa: F811
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from modules.readers import remote_publication as P
    pub = {"state": "ahead", "ahead": 1, "remote": "example/nsot", "branch": "main",
           "head": "7a72258" + "0" * 33, "remote_head": "cf4d96d" + "0" * 33,
           "oldest_sha": "7a72258", "oldest_at": time.time() - 300, "asked_at": time.time(),
           "value_at": "2026-11-02T03:00:00Z"}
    monkeypatch.setattr(P, "status_for", lambda name: pub)
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url("/v2/history"))
            b.wait_for(f"return !!window.Alpine && !!{SLOT} && "
                       "!!document.querySelector('#hist-remote [data-kind=verify] button')", 15)
            b.click("#hist-remote [data-kind=verify] button")
            b.wait_for(f"return !{SLOT}.hidden && {SLOT}.textContent.length > 0", 15)
            said = b.js(f"return {SLOT}.textContent")
            beside = b.js("return document.querySelector('#hist-remote [data-kind=verify] "
                          ".remote-said').textContent")
            # The header redrawn, as the push's own announcement does.
            b.js("htmx.trigger(document.body, 'nmas:remote'); return 1")
            b.wait_for("return !document.querySelector('.htmx-request, .htmx-settling')", 10)
            time.sleep(0.5)
            after = b.js(f"return {SLOT}.hidden ? '' : {SLOT}.textContent")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert said and after == said, (said, after)
    assert beside == "", "said once, outside the header"


def test_a_change_opened_in_the_timeline_survives_another_person_s_save(client, repo, monkeypatch):  # noqa: F811
    """C472: a row opened and its change shown, another person's save announced: the new row is
    drawn and the change being read is still there, its row still open."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from modules.nsot import repo as R
    from tests.test_history_v2 import R2
    from tests.test_swaps_in_a_browser import MARK_REDRAW, SETTLED, redrawn
    window = "document.getElementById(window.__diff)"
    rows = "return document.querySelectorAll('#hist-timeline details').length"
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url("/v2/history?kind=golden&since="))
            b.wait_for("return !!window.htmx && !!document.querySelector("
                       "'#hist-timeline [id^=\"diff-\"] button') && " + SETTLED, 15)
            b.js("var w = document.querySelector('#hist-timeline [id^=\"diff-\"]');"
                 "window.__diff = w.id; w.closest('details').open = true;"
                 "w.querySelector('button').click(); return 1")
            b.wait_for(f"return {window}.textContent.indexOf('snmp-server community') >= 0 && "
                       + SETTLED, 15)
            shown, before = b.js(f"return {window}.textContent"), b.js(rows)
            assert R.save_golden("Lab", [R.GoldenItem(
                "s4", R2.replace("hostname r2", "hostname s4\nip domain lookup"), "203.0.113.24",
                platform="cisco_ios")], source="capture", actor="another@example.invalid",
                allow_new=False)["ok"]
            b.js(MARK_REDRAW, "hist-timeline")
            b.js("document.body.dispatchEvent(new CustomEvent('nmas:history')); return 1")
            b.wait_for("return " + redrawn("hist-timeline"), 20)
            after = b.js(rows)
            kept = b.js(f"var w = {window}; return w ? [w.textContent, w.closest('details').open] : null")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert after > before, f"the other person's save is drawn: {before} rows, then {after}"
    assert kept == [shown, True], "the change being read went with the redraw (C472)"
