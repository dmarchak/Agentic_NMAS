"""C3547: "How does this work?" inside a modal, pressed in a real browser.

A modal is opened by `showModal()`, so the page behind it is inert, and the help panel is part
of that page: static/js/nmas_v2.js's `modalClicked` closes the modal on a press of its how-link,
before htmx and Alpine open the panel beside the page. No test pressed one.

On History, kind Self-healing, holding a real dry-run decision (tests/test_heal_mark_and_held.py's
`dry_run`, the setup tests/test_board_shots.py's `test_heal_mark` shoots): the row opened,
Wrong… pressed and a reason typed in its modal, then the modal's how-link pressed as a person
presses it. The modal closes, the help panel is visible holding the mark's own manual section,
the reason typed is still in the closed modal for when it opens again, the page has not moved,
and the panel's Close closes it (the panel is usable, not under an inert page).
"""
import pytest

WHY = "the route was a planned change"
#: Whether the panel `p` is drawn: it is `position: fixed`, so its `offsetParent` is null
#: whether shown or not, and only its computed display and its boxes say.
SHOWN = "!!p && getComputedStyle(p).display !== 'none' && p.getClientRects().length > 0"


def test_a_modal_s_how_link_closes_the_modal_and_opens_a_usable_help_panel(tmp_path, monkeypatch):
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from tests.test_heal_mark_and_held import dry_run
    from tests.test_heal_policy import confirm, mark
    from tests.test_sdn_connections import make_networks
    make_networks(tmp_path, monkeypatch)
    mark("Default")
    confirm("Default", heal_mode="dry_run")
    for target, value in (("modules.restarts.explained_by", lambda d, n, now, **kw: None),
                          ("modules.nsot.device_ops.holder", lambda n, d: None),
                          ("modules.change_windows.holding", lambda now=None, given=None: None),
                          ("modules.heal.detect.wake", lambda: None),
                          ("modules.history_sources._mine", lambda ctx, device: True)):
        monkeypatch.setattr(target, value)
    d = dry_run()
    card = f"#heal-mark-{d['id']}"
    dialog = f"{card} dialog.modal"
    how = f"{dialog} .how-link"
    page = "/v2/history?kind=heal&since="

    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(srv.url(page))
            b.wait_for("return !!(window.Alpine && document.querySelector('#help-panel-body'))",
                       15)
            b.js("document.querySelector('details.tl-row[data-kind=heal]').open = true; return 1")
            b.wait_for(f"return !!document.querySelector('{card} button.heal-mark-wrong')", 15)
            b.js(f"document.querySelector('{card} button.heal-mark-wrong')"
                 ".scrollIntoView({block: 'center'}); return 1")
            b.click(f"{card} button.heal-mark-wrong")
            b.wait_for(f"return document.querySelector('{dialog}').open", 10)
            b.js(f"document.querySelector('{card} input[name=why]').value = {WHY!r}; return 1")
            assert b.js(f"return !!document.querySelector('{how}')"), "the modal draws no how-link"
            want = b.js(f"return document.querySelector('{how}').getAttribute('data-manual')")
            b.click(how)
            b.wait_for(f"return !document.querySelector('{dialog}').open", 5)
            slug, _h, section = want.partition("#")
            href = f"/v2/help/{slug}" + (f"#{section}" if section else "")
            try:
                b.wait_for(f"var p = document.querySelector('.help-panel'); return {SHOWN}"
                           " && (function () {"
                           " var body = document.querySelector('#help-panel-body');"
                           " var o = body && body.querySelector('.help-panel-page a');"
                           f" return !!o && o.getAttribute('href') === {href!r}"
                           " && body.innerText.trim().length > 60; })()", 10)
            except AssertionError:
                seen = b.js("var p = document.querySelector('.help-panel');"
                            " var body = document.querySelector('#help-panel-body');"
                            " var o = body && body.querySelector('.help-panel-page a');"
                            f" return {{shown: {SHOWN},"
                            " href: o ? o.getAttribute('href') : null,"
                            " chars: body ? body.innerText.trim().length : -1}")
                raise AssertionError(f"the help panel after the press, wanting {href}: {seen}")
            assert b.js("return location.pathname + location.search") == page, \
                "the how-link navigated away from the page"
            kept = b.js(f"return document.querySelector('{card} input[name=why]').value")
            assert kept == WHY, f"the reason typed was lost when the modal closed: {kept!r}"
            # Usable: the panel takes a person's press (nothing inert over it), and closes.
            b.click('.help-panel-head button[aria-label="Close the help"]')
            b.wait_for(f"var p = document.querySelector('.help-panel'); return !({SHOWN})", 5)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
