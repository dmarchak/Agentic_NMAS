"""The device page's two ways out of a rollback, on v2 (7.3; the device-actions canvas, board
11, signed off 2026-10-03): Revert intent (the change was WRONG) and Retry the rolled-back
change (it was RIGHT, with a stated reason).

On test_intent_ops' lab (r2's REAL config as its golden, full intent seeded from it, then two
intent edits: A, a description on GigabitEthernet2; B, an NTP server), with a rollback block
recorded against A's change and the classifier's answer fixed (its own tests drive the real
one). The previews are `intent_ops.revert_entry`/`retry_entry` and the applies
`revert_apply`/`retry_apply`, the ones today's `/templatize/*` routes use:

- the menu offers both only while a block stands, and otherwise says why on each row;
- the revert card: the commit a rollback undid chosen by default and marked, the document after
  it, what it will not do (nothing is sent), the confirm bound to the sha and hash;
- the revert confirm commits as the person in the list the card CARRIES; a block that still
  stands is said, with its ways on; a block measured gone is cleared; intent that moved since
  the preview commits nothing;
- the retry card: the blocked program, no confirm until a reason in the shape of one; the
  confirm lifts the block and records the person and the reason as said;
- a confirm naming no list or carrying no hash is refused; a card held by another operation
  re-reads itself when the device is free;
- in a real browser, each from the menu to its result in place, the page never reloaded.
"""

import html as html_mod
import json
import re

import pytest

from tests.conftest import TEST_PERSON
from tests.test_intent_ops import FAILED, HOST, _git, _note, classify, lab  # noqa: F401


@pytest.fixture
def page(classify, monkeypatch):  # noqa: F811
    """The lab served as the v2 device page reads it: r2 in the list 'Lab'."""
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    device = dict(classify["device"], username="admin")
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(device)])
    from modules import config
    for mod in ("modules.inventory", "modules.inventory.source_config"):
        monkeypatch.setattr(mod + ".get_list_data_dir", config.get_list_data_dir)
    return classify


@pytest.fixture
def blocked(page):
    _note(page, "blocking")
    return page


def _get(lab, url):
    r = lab["client"].get(url)
    return r, r.get_data(as_text=True)


def _vals(card):
    m = re.search(r"hx-vals='([^']*)'", card[card.index("op-confirm"):])
    return json.loads(html_mod.unescape(m.group(1)))


def _kept(lab):
    """The intent repository's head, r2's rollback block and the retry log: a card drawn is a
    preview, and commits, lifts and logs nothing."""
    from modules.nsot import hostvars
    return (_git(lab["repo"], "rev-parse", "HEAD"), hostvars.rolled_back_note(lab["repo"], HOST),
            hostvars.retry_log(lab["repo"]))


def _menu(lab):
    _r, body = _get(lab, "/v2/device/r2")
    return body[body.index('role="menu"'):body.index('class="tabs"')]


class TestTheMenu:
    def test_no_block_offers_neither_and_says_why_on_each(self, page):
        """Revert undoes any recent intent commit, so it needs no block (C2739): it is how a
        change whose save is held is rolled back."""
        kept = _kept(page)
        menu = _menu(page)
        assert "/v2/device/r2/retry" not in menu
        row = menu[menu.index("Retry rolled-back change…") - 300:][:500]
        assert 'aria-disabled="true"' in row
        assert "no rollback block stands on r2: nothing to retry" in row
        assert 'hx-get="/v2/device/r2/revert?back=overview&amp;list=Lab"' in menu
        _r, card = _get(page, "/v2/device/r2/revert?back=overview&list=Lab")
        assert "Revert a change to r2" in card and _vals(card)["sha"] == page["b"][:12], \
            "with no block the newest intent commit is chosen"
        assert _kept(page) == kept, "drawing the menu or the card changed intent or the record"

    def test_a_standing_block_offers_both_here_and_without_script(self, blocked):
        kept = _kept(blocked)
        menu = _menu(blocked)
        assert 'hx-get="/v2/device/r2/revert?back=overview&amp;list=Lab"' in menu
        assert 'hx-get="/v2/device/r2/retry?back=overview&amp;list=Lab"' in menu
        assert 'href="/v2/device/r2?tab=overview&amp;op=revert&amp;list=Lab"' in menu
        # Both rows pressed (C2364): each opens its own card in place.
        r, card = _get(blocked, "/v2/device/r2/retry?back=overview&list=Lab")
        assert r.status_code == 200 and "Retry the blocked change on r2" in card
        r, card = _get(blocked, "/v2/device/r2/revert?back=overview&list=Lab")
        assert r.status_code == 200 and 'id="device-op"' in card
        assert "Retry the blocked change on r2" not in card
        _r, body = _get(blocked, "/v2/device/r2?op=retry")
        body = body[body.index('id="tab-body"'):]
        assert 'id="device-op"' in body and "Retry the blocked change on r2" in body
        assert _kept(blocked) == kept, "drawing the menu or a card changed intent or the record"

    def test_an_unreadable_record_is_said_never_no_block(self, page):
        import os
        from modules.nsot import hostvars
        path = os.path.join(page["repo"], hostvars.ROLLED_BACK_REL)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('{"r2": {"at": ')                                  # torn
        menu = _menu(page)
        assert "the rollback record could not be read" in menu
        assert "no rollback block stands" not in menu
        # A retry confirmed anyway: refused, and the torn record left as it was.
        out = page["client"].post("/v2/device/r2/retry/confirm", data={
            "list": "Lab", "hash": "0" * 16,
            "reason": "the link was down for maintenance"}).get_data(as_text=True)
        assert "op-ok" not in out, out[:600]
        with open(path, encoding="utf-8") as fh:
            assert fh.read() == '{"r2": {"at": ', "a write landed on the torn record"


class TestRevert:
    def test_the_rolled_back_commit_is_chosen_and_the_card_writes_nothing(self, blocked):
        head = _git(blocked["repo"], "rev-parse", "HEAD")
        r, card = _get(blocked, "/v2/device/r2/revert")
        assert r.status_code == 200 and "Revert a change to r2" in card
        chosen = re.search(r'<option value="(\w+)" selected title="([^"]*UTC)">([^<]*)</option>',
                           card)
        assert chosen.group(1) == blocked["a"][:12]
        assert "(the change a rollback undid)" in chosen.group(3)
        # The commit's time in the viewer's zone, its UTC on the hover, never git's ISO text.
        assert not re.search(r"\d{4}-\d\d-\d\dT", chosen.group(3)), chosen.group(3)
        assert "CHANGED-BY-A" in card
        assert "Nothing is sent to the device" in card
        vals = _vals(card)
        assert vals["list"] == "Lab" and vals["sha"] == blocked["a"][:12] and vals["hash"]
        assert _git(blocked["repo"], "rev-parse", "HEAD") == head, "a preview commits nothing"
        assert "default-src" in r.headers.get("Content-Security-Policy", "")

    def test_c1202_a_one_change_revert_shows_that_change_and_moves_no_key(self, blocked):
        """C1202 (the operator, W4): Revert's diff reordered YAML keys, a one-line change
        showing about 15. Every intent write saves Mercury's one formatting (C1693), so the
        committed file and the revert's document order their keys alike: reverting B (one
        NTP server) removes that server's lines and moves nothing."""
        from modules.nsot import intent_ops
        entry = intent_ops.revert_entry("Lab", "r2", blocked["b"][:12])
        assert entry["selectable"], entry.get("error")
        removed = [l[1:] for l in entry["diff"] if l.startswith("-")]
        added = [l[1:] for l in entry["diff"] if l.startswith("+")]
        assert removed and not set(removed) & set(added), entry["diff"]
        assert len(removed) + len(added) <= 3, entry["diff"]
        assert any("192.0.2.123" in l for l in removed), entry["diff"]

    def test_choosing_another_commit_plans_again(self, blocked):
        kept = _kept(blocked)
        _r, card = _get(blocked, f"/v2/device/r2/revert?sha={blocked['b'][:12]}")
        assert _kept(blocked) == kept, "planning again changed intent or the record"
        assert _vals(card)["sha"] == blocked["b"][:12]
        assert "192.0.2.123" in card

    def test_a_revert_that_leaves_the_block_says_so_and_offers_its_ways_on(self, blocked):
        _r, card = _get(blocked, f"/v2/device/r2/revert?sha={blocked['b'][:12]}")
        r = blocked["client"].post("/v2/device/r2/revert/confirm", data=_vals(card))
        out = r.get_data(as_text=True)
        assert r.status_code == 200 and "Block still stands" in out and "op-warn" in out
        assert 'data-next-acts="revert"' in out and 'data-next-acts="deploy_card"' in out
        from modules.nsot import hostvars
        assert hostvars.rolled_back_note(blocked["repo"], HOST) is not None
        msg = _git(blocked["repo"], "log", "-1", "--format=%B")
        assert f"Reverts: {blocked['b']}" in msg and f"Actor: {TEST_PERSON}" in msg
        assert "Actor-Verified: access" in msg
        assert out.count("The rollback block STANDS") == 1, "said once (C510)"
        assert "its rollback block STANDS" in out

    def test_a_revert_that_clears_the_block_is_ok_and_offers_no_way_on(self, page):
        _note(page, "no longer applies")
        _r, card = _get(page, "/v2/device/r2/revert")
        out = page["client"].post("/v2/device/r2/revert/confirm",
                                  data=_vals(card)).get_data(as_text=True)
        assert "op-ok" in out and "Block still stands" not in out
        assert "data-next-acts" not in out
        assert out.count("The rollback block is lifted") == 1, "said once (C510)"
        from modules.nsot import hostvars
        assert hostvars.rolled_back_note(page["repo"], HOST) is None
        now = hostvars.read_committed(page["repo"], HOST)
        assert now["interfaces"][1]["description"] != "CHANGED-BY-A"
        assert "192.0.2.123" in now["ntp_servers"], "B, the later commit, is kept"

    def test_a_revert_with_no_rollback_behind_it_offers_restore_intent(self, page):
        """C2739: nothing undid the change on the device, so it may still run it; the result
        offers the operation that makes it match, and the card it opens."""
        _r, card = _get(page, "/v2/device/r2/revert")
        head = _git(page["repo"], "rev-parse", "HEAD")
        out = page["client"].post("/v2/device/r2/revert/confirm",
                                  data=_vals(card)).get_data(as_text=True)
        assert _git(page["repo"], "rev-parse", "HEAD~1") == head, "one intent commit"
        assert f"Reverts: {page['b']}" in _git(page["repo"], "log", "-1", "--format=%B")
        assert "op-ok" in out and "There was no rollback block" in out
        offered = re.search(r'<button[^>]*data-next-acts="restore_intent"[^>]*>', out)
        assert offered and "if it still runs the change" in out
        url = html_mod.unescape(re.search(r'hx-get="([^"]*)"', offered.group(0)).group(1))
        r, restore = _get(page, url)
        assert r.status_code == 200 and "/v2/device/r2/restore-intent/start" in restore

    def test_a_refused_revert_offers_no_restore(self, page):
        from tests.test_intent_ops import _add_ntp, _edit
        _r, card = _get(page, "/v2/device/r2/revert")
        _edit(page["repo"], _add_ntp, "host_vars: r2 moved after the preview")
        head = _git(page["repo"], "rev-parse", "HEAD")
        out = page["client"].post("/v2/device/r2/revert/confirm",
                                  data=_vals(card)).get_data(as_text=True)
        assert _git(page["repo"], "rev-parse", "HEAD") == head, "nothing committed"
        assert "op-ok" not in out and "data-next-acts" not in out

    def test_intent_that_moved_since_the_preview_commits_nothing(self, blocked):
        from tests.test_intent_ops import _add_ntp, _edit
        _r, card = _get(blocked, "/v2/device/r2/revert")
        _edit(blocked["repo"], _add_ntp, "host_vars: r2 moved after the preview")
        head = _git(blocked["repo"], "rev-parse", "HEAD")
        out = blocked["client"].post("/v2/device/r2/revert/confirm",
                                     data=_vals(card)).get_data(as_text=True)
        assert "op-ok" not in out
        assert _git(blocked["repo"], "rev-parse", "HEAD") == head

    @pytest.mark.parametrize("drop, state", [("list", "names no list"),
                                             ("hash", "carried no commit or preview")])
    def test_a_confirm_without_its_list_or_hash_is_refused(self, blocked, drop, state):
        _r, card = _get(blocked, "/v2/device/r2/revert")
        vals = dict(_vals(card))
        vals.pop(drop)
        head = _git(blocked["repo"], "rev-parse", "HEAD")
        r = blocked["client"].post("/v2/device/r2/revert/confirm", data=vals)
        assert r.status_code == 400 and state in r.get_data(as_text=True)
        assert _git(blocked["repo"], "rev-parse", "HEAD") == head


def _retry_pressed_without_a_reason(blocked, reason):
    """The confirm the card withholds, posted anyway with *reason* and the hash a stated
    reason's card carries: refused, the block still stands, and no retry is logged."""
    from modules.nsot import hostvars
    _r, good = _get(blocked, "/v2/device/r2/retry?reason=the link was down for maintenance")
    out = blocked["client"].post("/v2/device/r2/retry/confirm",
                                 data=dict(_vals(good), reason=reason)).get_data(as_text=True)
    assert "op-ok" not in out, out[:600]
    assert hostvars.rolled_back_note(blocked["repo"], HOST) is not None, "the block was lifted"
    assert hostvars.retry_log(blocked["repo"]) == [], "a retry was logged"


class TestRetry:
    def test_the_blocked_program_and_no_confirm_until_a_reason(self, blocked):
        r, card = _get(blocked, "/v2/device/r2/retry")
        assert r.status_code == 200 and "Retry the blocked change on r2" in card
        for line in FAILED:
            assert html_mod.escape(line, quote=False) in card
        assert "op-confirm" not in card and "waits on your reason" in card
        _retry_pressed_without_a_reason(blocked, "")

    def test_what_it_will_not_do_never_contradicts_itself(self, blocked):
        """C508 (the operator, 2026-10-05, Part 6): the card said "this changes intent and
        the record only" and then "Intent is not changed". A retry changes the record only."""
        kept = _kept(blocked)
        _r, card = _get(blocked, "/v2/device/r2/retry")
        assert _kept(blocked) == kept, "drawing the retry card lifted or logged something"
        assert "changes the record only (the block is lifted)" in card
        assert "changes intent and the record" not in card
        assert "Intent is not changed" in card

    def test_a_reason_not_in_the_shape_of_one_says_so(self, blocked):
        _r, card = _get(blocked, "/v2/device/r2/retry?reason=ok")
        assert "op-confirm" not in card and "Not yet a reason:" in card
        _retry_pressed_without_a_reason(blocked, "ok")

    def test_a_stated_reason_lifts_the_block_and_records_the_person_and_it(self, blocked):
        why = "the link was down for maintenance"
        _r, card = _get(blocked, f"/v2/device/r2/retry?reason={why}")
        vals = _vals(card)
        assert vals["reason"] == why and vals["list"] == "Lab" and vals["hash"]
        r = blocked["client"].post("/v2/device/r2/retry/confirm", data=vals)
        out = r.get_data(as_text=True)
        assert r.status_code == 200 and "op-ok" in out and "Open in History" in out
        from modules.nsot import hostvars
        assert hostvars.rolled_back_note(blocked["repo"], HOST) is None
        assert [(e["device"], e["actor"], e["reason"]) for e in
                hostvars.retry_log(blocked["repo"])] == [(HOST, TEST_PERSON, why)]

    def test_a_block_that_changed_since_the_preview_is_refused(self, blocked):
        _r, card = _get(blocked, "/v2/device/r2/retry?reason=the link was down for maintenance")
        from modules.nsot import hostvars
        hostvars.record_rolled_back(blocked["repo"], HOST, blocked["b"],
                                    commands=FAILED + ["x"])
        out = blocked["client"].post("/v2/device/r2/retry/confirm",
                                     data=_vals(card)).get_data(as_text=True)
        assert "op-ok" not in out
        assert hostvars.rolled_back_note(blocked["repo"], HOST) is not None
        assert hostvars.retry_log(blocked["repo"]) == []

    def test_a_confirm_without_its_hash_is_refused(self, blocked):
        from modules.nsot import hostvars
        r = blocked["client"].post("/v2/device/r2/retry/confirm",
                                   data={"list": "Lab", "reason": "the link was down"})
        assert r.status_code == 400 and "carried no block" in r.get_data(as_text=True)
        # C2363: refused, and nothing authorised: the block stands and no retry is logged.
        assert hostvars.rolled_back_note(blocked["repo"], HOST) is not None
        assert hostvars.retry_log(blocked["repo"]) == []


class TestWhenFree:
    @pytest.mark.parametrize("op, title", [("revert", "Revert a change to r2"),
                                           ("retry", "Retry the blocked change on r2")])
    def test_a_free_device_draws_the_card_again(self, blocked, op, title):
        kept = _kept(blocked)
        _r, out = _get(blocked, f"/v2/device/r2/when-free?op={op}&back=history")
        assert _kept(blocked) == kept, "the card drawn again changed intent or the record"
        assert title in out and 'id="device-op"' in out


#: The card, and htmx at rest (a swapped-in control binds while it settles).
CARD = "document.querySelector('#device-op')"
SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


def _open_from_menu(b, srv, op):
    b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
    b.go(srv.url("/v2/device/r2"))
    b.wait_for("return !!window.Alpine && window.NMAS && "
               "NMAS.live().state === 'connected' && " + SETTLED, 15)
    b.js("window.__notReloaded = 1; return 1")
    b.click('.page-actions button[aria-haspopup="menu"]')
    b.wait_for("var m = document.querySelector('.page-actions [role=menu]');"
               "return m && m.offsetParent !== null", 10)
    b.click(f'.page-actions a[role=menuitem][href*="op={op}"]')


@pytest.mark.parametrize("op", ["revert", "retry"])
def test_a_real_browser_goes_from_the_menu_to_the_result(blocked, op):
    """The path a person takes (C385: every opener clicked where it sits): Actions, the row,
    for a retry the reason typed (the card plans again and offers the confirm), the confirm,
    the result in place, the page never reloaded."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            _open_from_menu(b, srv, op)
            if op == "retry":
                b.wait_for(f"return {CARD} && {CARD}.querySelector('input[name=reason]') "
                           f"&& {SETTLED}", 15)
                b.js("var i = document.querySelector('#device-op input[name=reason]');"
                     "i.value = 'the link was down for maintenance';"
                     "i.dispatchEvent(new Event('change', {bubbles: true})); return 1")
            b.wait_for(f"return {CARD} && {CARD}.querySelector('.op-confirm') && {SETTLED}", 15)
            b.click("#device-op .op-confirm")
            b.wait_for(f"return {CARD} && /Open in History/.test({CARD}.textContent) && {SETTLED}",
                       20)
            assert b.js("return window.__notReloaded") == 1
            from modules.nsot import hostvars
            if op == "retry":
                assert [e["actor"] for e in hostvars.retry_log(blocked["repo"])] == [TEST_PERSON]
            else:
                assert "Block still stands" in b.js(f"return {CARD}.textContent")
                assert f"Reverts: {blocked['a']}" in _git(blocked["repo"], "log", "-1",
                                                          "--format=%B")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


#: A commit subject as long as a real one gets (C509: the operator's ran the chooser past the
#: card and the page).
LONG_SUBJECT = ("host_vars: r2 realign every interface description with the carrier's circuit "
                "identifiers after the October migration, and add the second NTP source the "
                "site survey asked for")


@pytest.mark.parametrize("width", [1280, 500])
def test_a_long_commit_subject_stays_inside_the_revert_card(blocked, width):
    """C509: the Revert card's "Commit to revert" chooser ends inside the card at a desktop and
    a narrow width, every control with it; the long subject is the chooser's own option."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from tests.test_intent_ops import _edit
    from tests.test_v2_layout_in_a_browser import measure_help_links, measure_layout

    _edit(blocked["repo"], lambda doc: doc.update(ntp_servers=list(
        doc.get("ntp_servers") or []) + ["192.0.2.124"]), LONG_SUBJECT)
    kept = _kept(blocked)
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 1000})
            b.go(srv.url("/v2/device/r2?op=revert"))
            b.wait_for(f"return {CARD} && {CARD}.querySelector('select[name=sha]') && {SETTLED}",
                       15)
            assert LONG_SUBJECT in b.js(f"return {CARD}.querySelector('select[name=sha]')"
                                        ".textContent")
            problems, _tables, controls = measure_layout(b, f"revert at {width}")
            problems += measure_help_links(b, f"revert at {width}")[0]
            assert not problems, "\n".join(problems)
            assert controls >= 3, controls
            assert b.js("return document.documentElement.scrollWidth <= window.innerWidth + 1"), \
                "the page scrolls sideways"
            assert _kept(blocked) == kept, "drawing the card changed intent or the record"
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
