"""The device page's Persist on v2 (7.3; the device-actions mockup signed off 2026-10-02).

On test_persist_screen's lab (r2 and s9, the device side faked at `onboard.persist_on_device`,
the ONE save of a startup config; the record captured), through the real routes and
templates:

- the Actions menu draws Persist as its card's request, its (i) beside it, after Rotate as the
  mockup orders them; without script the page draws the card;
- the preview card draws what persist sends (`write memory`) and then reads, what it will not
  do, its operands (driver and dialect apart, the account, the startup check's last reading,
  the plan hash), its checks naming the verified person, and the confirm bound to the plan's
  hash, busy on itself; drawing it contacts no device;
- a device with no driver recorded, a held device and a viewer who may not confirm each fail
  their check by name and get no confirm;
- the confirm saves once (pressed twice at once too, C897), holding the device, as the
  verified person, records it "via device page", and draws the result in place: persisted,
  or saved and NOT persisted (danger, with Preview it again), or refused when the plan
  moved, with nothing sent;
- a write naming no list, an unknown list, or no plan is refused with nothing sent;
- in a real browser: Actions, Persist, the confirm and Close, with no reload, and nothing past
  the screen at 390 px.
"""

import json
import re

import pytest

from tests.test_persist_screen import lab  # noqa: F401 (the fixture)


def _left(lab):  # noqa: F811
    """What drawing the menu or the persist card must leave as it was: nothing saved on the
    device (the fixture's `sent`), no persist recorded (`records`), and every file of the
    store by its bytes (test_explain_beta's `_files`)."""
    import pathlib

    from tests.test_explain_beta import _files
    return list(lab["sent"]), list(lab["records"]), _files(pathlib.Path(lab["data"]))


def _card(lab, device="r2", back="history"):  # noqa: F811
    r = lab["client"].get(f"/v2/device/{device}/persist?back={back}")
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    return r.get_data(as_text=True)


def _confirm(lab, html, device="r2", **over):  # noqa: F811
    vals = json.loads(re.search(r"hx-vals='([^']*)'", html[html.index("op-confirm"):]).group(1))
    return lab["client"].post(f"/v2/device/{device}/persist/confirm", data={**vals, **over})


class TestTheMenu:
    def test_persist_runs_here_after_rotate(self, lab):  # noqa: F811
        kept = _left(lab)
        html = lab["client"].get("/v2/device/r2").get_data(as_text=True)
        menu = html[html.index('role="menu"'):html.index('class="tabs"')]
        row = menu[menu.index('data-op="persist"') - 200:menu.index('data-op="persist"') + 1500]
        assert 'hx-get="/v2/device/r2/persist?back=overview&amp;list=Lab"' in row
        # Premise corrected (C4738, "One per card"; board how-per-card's D): the row carries
        # no (i); the menu's one link, at its foot, names persist among its pages.
        foot = menu[menu.index('class="menu-foot"'):]
        assert re.search(r'data-manual="[^"]*\bpersist\b', foot)
        assert "how-link" not in row.split('class="menu-foot"', 1)[0]
        # The row pressed (C2364): it opens the persist card in place.
        card = lab["client"].get("/v2/device/r2/persist?back=overview&list=Lab")
        assert card.status_code == 200 and 'id="device-op"' in card.get_data(as_text=True)
        # The menu holds items only (the operator, 2026-11-11): its general explanation is
        # the manual's Actions section, opened by the (i) beside the menu.
        assert "Every action runs here." not in menu
        labels = re.findall(r'role="menuitem"[^>]*>([^<]+)</a>', menu)
        assert labels.index("Rotate credential…") + 1 == labels.index("Persist")
        assert _left(lab) == kept, "drawing the menu or the persist card saved or wrote"

    def test_without_script_the_page_draws_the_card(self, lab):  # noqa: F811
        kept = _left(lab)
        html = lab["client"].get("/v2/device/r2?op=persist").get_data(as_text=True)
        body = html[html.index('id="tab-body"'):]
        assert 'id="device-op"' in body and "Persist r2" in body and "op-confirm" in body
        assert _left(lab) == kept, "drawing the page with the persist card saved or wrote"


class TestThePreview:
    def test_it_draws_every_part_and_contacts_no_device(self, lab):  # noqa: F811
        html = _card(lab)
        assert lab["sent"] == [], "drawing the preview contacts no device"
        assert "Persist r2" in html
        assert '<span class="op-add">write memory (the device&#39;s own save)</span>' in html
        assert "read the startup config back" in html
        part = html[html.index("What will not happen"):html.index("<h3>Details</h3>")]
        assert "Its running configuration is not changed" in part
        assert "No credential is rotated" in part and "No saved config is committed" in part
        ops = html[html.index(">Acts on<"):html.index(">Checks<")]
        assert "cisco_xe" in ops and "cisco_iosxe" in ops and "Account" in ops
        assert "Startup config, last checked" in ops and "Plan hash" in ops
        checks = html[html.index("Checks"):html.index("op-ft")]
        # Board E2a: the person is named by display name, the part before the "@".
        assert "You are a verified person: test-person</span>" in checks
        assert "badge-danger" not in checks
        foot = html[html.index("op-ft"):]
        h = re.search(r'"hash": "([0-9a-f]+)"', foot).group(1)
        assert f"Bound to plan {h}" in foot and "AS IT IS" in foot
        assert 'class="op-idle">Save and read back r2' in foot
        assert 'class="op-busy">Saving r2 and reading it back' in foot
        assert 'hx-disabled-elt="this"' in foot and '"list": "Lab"' in foot
        assert 'hx-get="/v2/device/r2/history?list=Lab"' in html, "Cancel puts back the tab it replaced"
        # Cancel pressed (C2364): its request answers with the History tab it puts back.
        tab = lab["client"].get("/v2/device/r2/history?list=Lab")
        assert tab.status_code == 200 and 'id="history"' in tab.get_data(as_text=True)

    def test_its_bottom_line_leads_and_the_commands_wait_collapsed(self, lab):  # noqa: F811
        """C3716 (the operator's Part C review): what it does, then what startup gains or
        loses (its read), then that nothing else changes; the commands below, collapsed."""
        html = _card(lab)
        what = html[html.index("<h3>What</h3>"):html.index("What will not happen")]
        lead = what.index("Saves r2&#39;s running config to startup")
        effect = what.index('id="persist-effect"')
        nothing = what.index("Nothing else on r2 changes.")
        cmds = what.index('<details class="op-cmds" data-keep="persist-cmds-r2">')
        assert lead < effect < nothing < cmds, (lead, effect, nothing, cmds)
        assert what.index("write memory") > cmds, "the commands inside the collapsed part"
        assert "<details class=\"op-cmds\" open" not in what
        # The collapsed commands are what the confirm sends: pressed, it saves once.
        _confirm(lab, html)
        assert lab["sent"] == [{"ip": "192.0.2.12", "held": True, "type": "cisco_xe",
                                "password_ok": True}]

    def test_a_device_with_no_driver_fails_its_check(self, lab):  # noqa: F811
        html = _card(lab, device="s9")
        checks = html[html.index("Checks"):]
        assert "badge-danger" in checks and "its platform driver is recorded" in checks
        assert "op-confirm" not in html and "Not available:" in html
        # Confirmed anyway, bound to its own plan: refused, nothing sent or recorded.
        from modules.nsot import persist_op
        r = lab["client"].post("/v2/device/s9/persist/confirm", data={
            "list": "Lab", "hash": persist_op.plan("Lab", "s9")["hash"]})
        assert "op-ok" not in r.get_data(as_text=True), r.get_data(as_text=True)[:400]
        assert lab["sent"] == [] and lab["records"] == []

    def test_a_held_device_fails_its_check_by_name(self, lab):  # noqa: F811
        import threading

        from modules.nsot import device_ops, persist_op
        device_ops.acquire("Lab", "r2", "deploy", "alex@example.invalid")
        try:
            html = _card(lab)
        finally:
            device_ops.release("Lab", "r2")
        assert "alex@example.invalid" in html[html.index("Checks"):]
        assert "op-confirm" not in html and "Nothing is queued" in html
        # Confirmed anyway while another operation (another thread) holds r2, bound to its
        # plan: refused by the hold, nothing sent or recorded.
        held, done = threading.Event(), threading.Event()

        def other():
            with device_ops.hold("Lab", "r2", "deploy", "alex@example.invalid"):
                held.set()
                done.wait(10)
        t = threading.Thread(target=other)
        t.start()
        try:
            assert held.wait(10)
            out = lab["client"].post("/v2/device/r2/persist/confirm", data={
                "list": "Lab", "hash": persist_op.plan("Lab", "r2")["hash"]}) \
                .get_data(as_text=True)
        finally:
            done.set()
            t.join(10)
        assert "op-ok" not in out and "alex@example.invalid" in out, out[:600]
        assert lab["sent"] == [] and lab["records"] == []

    def test_a_viewer_who_may_not_confirm_gets_no_confirm(self, lab, monkeypatch):  # noqa: F811
        from modules import identity
        monkeypatch.setattr(identity, "identify",
                            lambda r: identity.Identity(peer="198.51.100.7"))
        html = _card(lab)
        assert "<strong>You are a verified person</strong>" in html
        assert "op-confirm" not in html
        # The confirm posted anyway by that viewer, with the plan's own hash: refused, and
        # nothing is sent to the device or recorded.
        from modules.nsot import persist_op
        r = lab["client"].post("/v2/device/r2/persist/confirm", data={
            "list": "Lab", "hash": persist_op.plan("Lab", "r2")["hash"]})
        assert r.status_code in (401, 403), (r.status_code, r.get_data(as_text=True)[:300])
        assert lab["sent"] == [] and lab["records"] == []


class TestTheConfirm:
    def test_persisted_saves_once_holding_the_device_and_draws_the_result(self, lab):  # noqa: F811
        out = _confirm(lab, _card(lab)).get_data(as_text=True)
        assert lab["sent"] == [{"ip": "192.0.2.12", "held": True, "type": "cisco_xe",
                                "password_ok": True}]
        # C2100: recorded while the device is still held by the persist.
        assert lab["records"] == [{"device": "r2", "state": "persisted",
                                   "actor": "test-person@example.invalid", "via": "device page",
                                   "held_by": "persist"}]
        assert "op-card op-ok" in out and "Persisted" in out and "r2 is persisted" in out
        assert "test-person@example.invalid" in out[out.index("Recorded"):]
        assert "hourly startup check" in out[out.index("Still true"):]
        assert "Preview it again" not in out
        assert 'hx-get="/v2/device/r2/history?list=Lab"' in out, "Close puts back the tab it replaced"
        # Close pressed (C2364): its request answers with the History tab it puts back.
        tab = lab["client"].get("/v2/device/r2/history?list=Lab")
        assert tab.status_code == 200 and 'id="history"' in tab.get_data(as_text=True)
        # The stages it reached, on THE stepper (2026-10-12), every one done.
        assert re.findall(r'class="run-step run-step-(\w+)" data-step="(\w+)"', out) == [
            ("done", "save"), ("done", "read_back"), ("done", "record")]

    def test_saved_and_not_persisted_is_danger_and_offers_another_preview(self, lab):  # noqa: F811
        lab["state"]["answer"] = {"ok": False, "state": "not_persisted",
                                  "detail": "the startup config lacks the username line"}
        out = _confirm(lab, _card(lab)).get_data(as_text=True)
        assert "op-card op-danger" in out and "Saved, NOT persisted" in out
        assert "the startup config lacks the username line" in out and "Preview it again" in out
        # Saved, and the read-back did not carry the accounts: that step failed, the record
        # not reached as a success.
        assert re.findall(r'class="run-step run-step-(\w+)" data-step="(\w+)"', out) == [
            ("done", "save"), ("failed", "read_back"), ("not_reached", "record")]
        # Sent once, and recorded as what the read-back found: not persisted, never persisted.
        assert len(lab["sent"]) == 1
        assert [r["state"] for r in lab["records"]] == ["not_persisted"], lab["records"]

    def test_a_plan_that_moved_is_refused_with_nothing_sent(self, lab):  # noqa: F811
        out = _confirm(lab, _card(lab), hash="0000000000000000").get_data(as_text=True)
        assert lab["sent"] == [] and "op-card op-warn" in out
        assert "Refused: nothing was sent" in out and "the plan changed since the preview" in out

    @pytest.mark.parametrize("body,words", [
        ({"hash": "abc"}, "names no list"),
        ({"list": "Elsewhere", "hash": "abc"}, "names no list"),
        ({"list": "Lab"}, "no plan to be bound to"),
    ])
    def test_a_write_naming_no_list_or_no_plan_is_refused(self, lab, body, words):  # noqa: F811
        r = lab["client"].post("/v2/device/r2/persist/confirm", data=body)
        assert r.status_code == 400 and words in r.get_data(as_text=True)
        assert lab["sent"] == []


# ------------------------------------------------ clicking what ships, where Firefox runs

@pytest.fixture(scope="module")
def live_browser():
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        yield browser, srv, b


@pytest.fixture
def served(lab, live_browser):  # noqa: F811
    browser, srv, b = live_browser
    yield {"b": b, "srv": srv, "lab": lab}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()


CARD = "document.getElementById('device-op')"
#: htmx binds a swapped-in control while it settles: click only once nothing settles
#: (tests/test_device_capture_v2.py measured it).
SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


class TestInARealBrowser:
    def test_the_menu_the_preview_and_the_confirm_as_a_person_clicks_them(self, served):
        b, lab = served["b"], served["lab"]  # noqa: F811
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(served["srv"].url("/v2/device/r2"))
        b.wait_for("return !!window.Alpine && " + SETTLED, 15)
        b.js("window.__notReloaded = 1; return 1")
        b.click('button[aria-haspopup="menu"]')
        b.wait_for("var m=document.querySelector('.page-actions [role=menu]'); "
                   "return m && m.offsetParent", 5)
        b.click('a[role="menuitem"][data-op="persist"]')
        b.wait_for(f"return {CARD} && {CARD}.querySelector('.op-confirm') && {SETTLED}", 15)
        assert lab["sent"] == []
        # C897 (W1, 2026-10-16: one Persist press wrote two "Persisted" rows 18 s apart, both
        # via the device page: two saves, not one recorded twice): pressed twice at once, the
        # confirm saves and records once, and its answer leaves no confirm to press again.
        b.js(f"var c={CARD}.querySelector('.op-confirm'); c.click(); c.click(); return 1")
        b.wait_for(f"return {CARD} && {CARD}.className.indexOf('op-ok') >= 0 && {SETTLED}", 15)
        assert "Persisted" in b.js(f"return {CARD}.textContent")
        assert b.js("return window.__notReloaded") == 1 and len(lab["sent"]) == 1
        assert len(lab["records"]) == 1, lab["records"]
        assert b.js(f"return {CARD}.querySelector('.op-confirm')") is None
        b.click("#device-op .op-hd-actions button")
        b.wait_for(f"return !{CARD} && document.querySelector('#tab-body .card')", 10)

    def test_details_folds_the_evidence_and_a_failing_check_arrives_open(self, served):
        """The fork's step 4 (C4452): what Persist acts on and its checks fold under Details,
        closed while every check passes and opened by a press; a failing check arrives open."""
        b = served["b"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(served["srv"].url("/v2/device/r2?op=persist"))
        b.wait_for(f"return {CARD} && {CARD}.querySelector('.op-confirm') && {SETTLED}", 15)
        shown = ("var d={CARD}.querySelector('details[data-op-details]'),"
                 " o={CARD}.querySelector('.op-details .op-ops');"
                 " return {{open: d.open, ops: o.checkVisibility(),"
                 " words: d.querySelector('summary').textContent.trim()}};").format(CARD=CARD)
        got = b.js(shown)
        assert got["open"] is False and got["ops"] is False, got
        assert re.fullmatch(r"\d+ checks passed( · \d+ at confirm)? · what it acts on", got["words"]), got
        b.click("#device-op details[data-op-details] > summary")
        b.wait_for(f"return {CARD}.querySelector('details[data-op-details]').open", 5)
        assert b.js(shown)["ops"] is True
        b.go(served["srv"].url("/v2/device/s9?op=persist"))
        b.wait_for(f"return {CARD} && {CARD}.querySelector('details[data-op-details]') && {SETTLED}", 15)
        got = b.js(shown)
        assert got["open"] is True and got["ops"] is True, got
        assert "failed" in got["words"], got
        failing = b.js(f"var s={CARD}.querySelector('.op-gates [data-gate=fail]');"
                       " return !!s && s.checkVisibility()")
        assert failing is True

    def test_at_phone_width_nothing_runs_past_the_screen(self, served, monkeypatch):
        from modules import csp
        # For the frame the page is measured in, and nothing else (as the layout test does).
        monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
            "frame-ancestors 'none'", "frame-ancestors 'self'"))
        b = served["b"]
        from tests.test_invalidation_map import _wrote_in_a_browser
        files, jobs = _wrote_in_a_browser()
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(served["srv"].url("/v2/devices"))
        b.wait_for("return !!window.Alpine", 10)
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='800'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.origin + '/v2/device/r2?op=persist';"
             "document.documentElement.appendChild(f); return 1")
        # The confirm is drawn at once; the read starts from the effect part's own POST on load
        # (`hx-post`, replaced once its job has started), so wait for both (C4712: CI #3054
        # counted the jobs between the two).
        b.wait_for("var d=document.getElementById('phone').contentDocument;"
                   "return d && d.querySelector('#device-op .op-confirm')"
                   " && d.querySelector('#persist-effect')"
                   " && !d.querySelector('#persist-effect[hx-post]')", 15)
        got = b.js("var w=document.getElementById('phone').contentWindow, d=w.document;"
                   "var btn=d.querySelector('#device-op .op-confirm').getBoundingClientRect();"
                   "return {inner: w.innerWidth, scroll: d.documentElement.scrollWidth,"
                   " button: Math.round(btn.right)};")
        assert got["inner"] == 390 and got["scroll"] <= 390 and got["button"] <= 390, got
        # Opening the preview reads the device once, as a job, holding an SSH slot (its
        # lock file stays); nothing else is written or started (measured).
        now_files, now_jobs = _wrote_in_a_browser()
        new = sorted(set(now_files) - set(files))
        changed = sorted(k for k in files if now_files.get(k) != files[k])
        assert (len(set(now_jobs) - set(jobs)), changed) == (1, []), \
            ('opening the persist preview did not start exactly its one read', now_jobs, changed)
        assert all(n.startswith("ssh_slots/") and n.endswith(".lock") for n in new), \
            ('opening the persist preview wrote more than its SSH slot', new)
