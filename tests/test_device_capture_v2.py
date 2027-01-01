"""The device page's Capture on v2 (7.3; the mockup signed off 2026-10-02, the mockups'
"Device actions on v2" page).

On test_capture's lab: r2's REAL configuration with committed intent parsed from it, and the
host's exact break (`load-interval 30` on Gi2, OSPFv3 off). Only the device read is replaced.
Through the real routes and templates:

- the Actions menu draws Capture as the card's request, its (i) beside it; the rest open on
  today's page;
- the card starts its own read (a POST on load), then waits for the job's announcement, so
  the card that waits is the one that asked (the catch-up keys on its id);
- the preview draws what it records, what it will not do, the difference from the golden
  now and against intent, the operands (the golden now, this read, committed intent), the
  checks with the verified person, and the confirm bound to this read's hash, busy on itself;
- a device that equals its golden offers no confirm and says nothing would be recorded; a
  device another operation holds fails its check by name and offers no confirm;
- the confirm records one commit, `Source: capture`, as the verified person, through the
  same apply as `/golden/capture/apply`, and draws the result in place: the commit, who, when
  (the read timings on hover), what is still true against intent, and what next;
- a device that moved before the confirm is refused naming both captures, nothing committed;
- a write that names no list, or no read, is refused; an unknown job says so.
"""

import re
import subprocess

import pytest

from tests.test_capture import build_capture_lab
from tests.test_intent_match import _broken


@pytest.fixture
def lab(tmp_path, monkeypatch):
    cap = build_capture_lab(monkeypatch, tmp_path)
    device = {"hostname": "r2", "ip": "203.0.113.12", "device_type": "cisco_xe",
              "platform": "cisco_iosxe", "username": "nmas"}
    # The device page finds r2 in the list's inventory, as it does on a real install.
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path: [dict(device)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: str(name) == "Lab")
    return cap


def _head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def _left(lab):
    """The repository's head (`_head`) and the reads started (`capture_job`'s jobs): opening
    the card, or a job it no longer holds, starts no read and commits nothing; the read is
    the card's own start."""
    from modules.nsot import capture_job
    return _head(lab["repo"]), sorted(capture_job._jobs)


def _preview_card(lab):
    """The card as a person meets it: the menu's request, the card's own start, then the
    job's card once it has announced."""
    from modules.nsot import capture_job

    c = lab["client"]
    start = c.get("/v2/device/r2/capture?back=history").get_data(as_text=True)
    assert 'hx-trigger="load"' in start and 'hx-post="/v2/device/r2/capture/start?list=Lab"' in start
    vals = re.search(r"hx-vals='([^']*)'", start).group(1)
    assert '"list": "Lab"' in vals and '"back": "history"' in vals
    reading = c.post("/v2/device/r2/capture/start", data={"list": "Lab", "back": "history"})
    assert reading.status_code == 200, reading.get_data(as_text=True)[:400]
    html = reading.get_data(as_text=True)
    assert 'id="device-op"' in html and 'hx-trigger="nmas:capture_preview from:body"' in html
    if "Read running config" in html:
        # Still reading: THE stepper (2026-10-12), the read running, the preview waiting.
        assert "data-run-stepper" in html and 'data-step="read"' in html
        assert re.search(r'class="run-step run-step-running" data-step="read"', html), html
    job = re.search(r"/capture/job/([0-9a-f]+)", html).group(1)
    assert capture_job.wait(job, 60)
    return c.get(f"/v2/device/r2/capture/job/{job}?back=history").get_data(as_text=True)


def _confirm(lab, html, **over):
    vals = re.search(r"hx-vals='([^']*)'", html[html.index("op-confirm"):]).group(1)
    import json
    body = {**json.loads(vals), **over}
    return _through_record(lab["client"], body)


def _through_record(client, body):
    """POST the confirm, which answers at once with the card waiting on its record job
    (C3082); wait for the job and return what the job's route draws once it ended."""
    from modules.nsot import capture_job
    r = client.post("/v2/device/r2/capture/confirm", data=body)
    found = re.search(r"/capture/job/([0-9a-f]{32})", r.get_data(as_text=True))
    if r.status_code != 200 or not found:
        return r
    assert capture_job.wait(found.group(1), 60), "the record job did not end in 60 s"
    return client.get(f"/v2/device/r2/capture/job/{found.group(1)}?back=history")


def test_the_reading_card_draws_the_one_stepper():
    """2026-10-12: Capture's read on THE stepper, its declared steps (`CAPTURE_STEPS`): the read
    running for the job's time, the preview and the record waiting."""
    from types import SimpleNamespace

    from flask import render_template

    import app as A
    from modules import device_actions

    card = device_actions.capture_card(SimpleNamespace(name="Lab"), "r2", "j" * 32,
                                       {"state": "running", "elapsed_s": 7})
    with A.app.test_request_context():
        html = render_template("v2/_capture.html", c=dict(card, back="history"))
    assert "data-run-stepper" in html
    steps = re.findall(r'class="run-step run-step-(\w+)" data-step="(\w+)"', html)
    assert steps == [("running", "read"), ("waiting", "preview"), ("waiting", "record")], steps
    assert ">7 s<" in html
    # C3126: the column says each step in two to four words, and it is the label drawn.
    for _key, words in device_actions.CAPTURE_STEPS:
        assert 2 <= len(words.split()) <= 4, words
        assert words in html, words


class TestTheMenu:
    def test_capture_runs_here_and_the_others_open_on_today_s_page(self, lab):
        kept = _left(lab)
        html = lab["client"].get("/v2/device/r2").get_data(as_text=True)
        # Premise corrected (the UX fork's step 7a, board device-header): Save running config
        # is a button beside More, with its How does this work?, and the menu holds the rest.
        bar = html[html.index('class="page-buttons"'):html.index('class="menu-wrap"')]
        row = bar[bar.index('data-op="capture"') - 200:]
        assert 'hx-get="/v2/device/r2/capture?back=overview&amp;list=Lab"' in row and 'hx-target="#tab-body"' in row
        # The button pressed (C2364): it opens the card, which starts its read, back to overview.
        start = lab["client"].get("/v2/device/r2/capture?back=overview&list=Lab")
        assert start.status_code == 200
        start = start.get_data(as_text=True)
        assert 'hx-post="/v2/device/r2/capture/start?list=Lab"' in start
        assert '"back": "overview"' in start
        assert _left(lab) == kept, "the page and the card's opening start no read"
        # Its help is in words (the layout rule: a control outside any card or menu). Premise
        # corrected (C4738, the operator's "One per card"): the two buttons share one link,
        # after them, naming both their pages.
        link = bar[bar.index('class="how-link'):]
        assert 'data-manual="deploy,capture"' in link and "<span>How does this work?</span>" in link
        assert bar.count('class="how-link') == 1
        menu = html[html.index('role="menu"'):html.index('class="tabs"')]
        # The menu holds items only (the operator, 2026-11-11): its general explanation is
        # the manual's Actions section, opened by the (i) beside the menu.
        assert "Every action runs here." not in menu and "today's device page" not in menu
        labels = re.findall(r'role="menuitem"[^>]*>([^<]+)</a>', menu)
        # In board device-more's groups (C3717): what it runs, undo, startup and sign-in,
        # restart, check; Retire at the foot.
        assert labels == ["Start intent from saved config…", "Restore from…",
                          "Remove lines…", "Run a privileged command…", "Revert intent…",
                          "Rotate credential…", "Persist",
                          "Reload…", "Declare a planned restart…", "Check drift now…", "Diagnose…",
                          "Declare a fault drill…", "Retire…"], labels

    def test_without_script_the_row_opens_the_page_with_the_card(self, lab):
        kept = _left(lab)
        html = lab["client"].get("/v2/device/r2?op=capture").get_data(as_text=True)
        assert _left(lab) == kept, "the page with the card open starts no read"
        body = html[html.index('id="tab-body"'):]
        assert 'id="device-op"' in body and 'hx-post="/v2/device/r2/capture/start?list=Lab"' in body


class TestInProgressListsACapture:
    def test_a_capture_left_is_listed_and_its_device_page_reopens_the_preview(self, lab):
        """C3601: a capture preview the device's page started held the device only while it
        read, so once the person left the page its preview was reachable by its job id alone.
        The job is now that page's card (`device=`, `card="capture"`): In progress lists it,
        and the device's page draws its preview, reopened, until the person has opened it."""
        import re as _re
        from modules.nsot import capture_job
        c = lab["client"]
        reading = c.post("/v2/device/r2/capture/start", data={"list": "Lab", "back": "history"})
        assert reading.status_code == 200
        job = _re.search(r"/capture/job/([0-9a-f]+)", reading.get_data(as_text=True)).group(1)
        assert capture_job.wait(job, 60)
        listed = [r for r in capture_job.card_jobs() if r["job"] == job]
        assert listed and listed[0]["device"] == "r2" and listed[0]["card"] == "capture", \
            capture_job.card_jobs()
        page = c.get("/v2/device/r2?list=Lab").get_data(as_text=True)
        assert '<h2 id="op-title">Save r2\'s running config</h2>' in page, page[:600]
        assert "while you were elsewhere" in page, "the card says it was reopened"
        assert "<h3>The difference</h3>" in page, "the preview itself, not a reading card"
        # Opened once, it is no longer the page's news: the page draws its tab as usual.
        again = c.get("/v2/device/r2?list=Lab").get_data(as_text=True)
        assert '<h2 id="op-title">Save r2\'s running config</h2>' not in again


class TestThePreview:
    def test_it_draws_every_part_the_mockup_drew(self, lab):
        lab["running"]["r2"] = _broken(lab["captured"])
        html = _preview_card(lab)
        assert "Save r2's running config" in html
        assert "<span class=\"mono\">Source: capture</span>, as you" in html
        # The read timings on hover (the faked read records no connect phase).
        assert re.search(r'<time class="stamp" datetime="[^"]+" title="[^"]+ · read in [0-9.]+ s', html)
        # C915: "Read" stands outside the stamp, whose words the age ticker rewrites
        # (nmas_v2.js, `time[data-age]`), so the sentence keeps it as the read ages.
        assert re.search(r'\(Persist is what saves to its startup configuration\)\. Read '
                         r'<time class="stamp" [^>]*data-age="[^"]+">just now</time>', html), \
            html[html.find("Persist is what"):][:400]
        assert "Nothing is sent to r2." in html and "No fleet snapshot is taken" in html
        assert "still differs from its committed intent" in html
        diff = html[html.index("The difference"):html.index("<h3>Details</h3>")]
        assert '<span class="op-add">+ load-interval 30</span>' in diff
        assert "Against committed intent, r2 differs" in diff
        ops = html[html.index(">Acts on<"):html.index(">Checks<")]
        assert re.search(r"Saved config now</dt><dd class=\"mono\">[0-9a-f]{7,}", ops)
        assert re.search(r"This read</dt><dd class=\"mono\">capture [0-9a-f]+", ops)
        assert re.search(r"host_vars/r2.yml at [0-9a-f]{7,}", ops)
        checks = html[html.index("Checks"):html.index("op-ft")]
        # Board E2a: the person is named by display name, the part before the "@".
        assert "You are a verified person: test-person</span>" in checks
        assert "badge-danger" not in checks
        assert "device read" in checks
        foot = html[html.index("op-ft"):]
        h = re.search(r"This read</dt><dd class=\"mono\">capture ([0-9a-f]+)", ops).group(1)
        assert f"Bound to capture {h}" in foot
        assert 'class="op-idle">Record r2' in foot and 'class="op-busy">Reading r2 again' in foot
        assert 'hx-disabled-elt="this"' in foot and f'"hash": "{h}"' in foot
        assert 'hx-get="/v2/device/r2/history?list=Lab"' in html, "Cancel puts back the tab it replaced"
        # Cancel pressed (C2364): its request answers with the History tab it puts back.
        tab = lab["client"].get("/v2/device/r2/history?list=Lab")
        assert tab.status_code == 200 and 'id="history"' in tab.get_data(as_text=True)

    def test_a_device_equal_to_its_golden_offers_no_confirm(self, lab):
        html = _preview_card(lab)
        assert "None: r2's running configuration equals its saved config" in html
        assert "op-confirm" not in html
        assert "Nothing to confirm: r2 matches its saved config" in html

    def test_a_viewer_who_may_not_confirm_fails_the_check_and_gets_no_confirm(self, lab,
                                                                              monkeypatch):
        """The read is started by the person; the card is then drawn for a viewer the
        access proxy did not verify (a tab left open after the session ended)."""
        from modules import identity

        lab["running"]["r2"] = _broken(lab["captured"])
        real = identity.identify
        state = {"anon": False}
        monkeypatch.setattr(identity, "identify", lambda r: identity.Identity(
            peer="198.51.100.7") if state["anon"] else real(r))
        from modules.nsot import capture_job
        c = lab["client"]
        html = c.post("/v2/device/r2/capture/start", data={"list": "Lab"}).get_data(as_text=True)
        job = re.search(r"/capture/job/([0-9a-f]+)", html).group(1)
        assert capture_job.wait(job, 60)
        state["anon"] = True
        html = c.get(f"/v2/device/r2/capture/job/{job}").get_data(as_text=True)
        checks = html[html.index("Checks"):]
        assert "badge-danger" in checks and "<strong>You are a verified person</strong>" in checks
        assert "op-confirm" not in html and "Not available:" in html

    def test_a_held_device_fails_its_check_by_name(self, lab):
        from modules.nsot import device_ops

        lab["running"]["r2"] = _broken(lab["captured"])
        device_ops.acquire("Lab", "r2", "deploy", "alex@example.invalid")
        try:
            html = _preview_card(lab)
        finally:
            device_ops.release("Lab", "r2")
        checks = html[html.index("Checks"):]
        assert "badge-danger" in checks and "alex@example.invalid" in checks
        assert "op-confirm" not in html and "Not available:" in html and "Nothing is queued" in html


class TestTheConfirm:
    def test_it_records_one_commit_as_the_person_and_draws_the_result(self, lab):
        lab["running"]["r2"] = _broken(lab["captured"])
        html = _preview_card(lab)
        before = _head(lab["repo"])
        r = _confirm(lab, html)
        assert r.status_code == 200
        out = r.get_data(as_text=True)
        after = _head(lab["repo"])
        assert after != before
        msg = subprocess.run(["git", "-C", lab["repo"], "log", "-1", "--format=%B"],
                             capture_output=True, text=True).stdout
        assert "Source: capture" in msg and "Actor: test-person@example.invalid" in msg
        # r2 departs from its intent: recorded, never green over that (C1273).
        assert "op-card op-warn" in out and "Saved" in out and "badge-warn" in out
        assert "Recorded; differs from intent" in out and "op-ok" not in out
        # Board E2a: who recorded it, by display name (the part before the "@").
        assert f">{after[:10]}</a>" in out and "test-person (verified)" in out
        assert "test-person@example.invalid" not in out
        assert re.search(r'title="[^"]*read again at confirm: capture [0-9a-f]+, unchanged since '
                         r'the preview; [^"]+"', out)
        still = out[out.index("Still true"):]
        assert "r2 differs" in still and "the next deploy would send intent" in still
        assert "Edit intent…</a>" in out and "on its Configuration tab's editor, which this opens" in out
        assert 'data-op="removal"' in out
        assert 'href="/v2/device/r2?tab=history&amp;list=Lab"' in out and "Open in History" in out
        assert 'hx-get="/v2/device/r2/history?list=Lab"' in out, "Close puts back the tab it replaced"
        # Close pressed (C2364): the History tab it puts back draws the capture just recorded.
        tab = lab["client"].get("/v2/device/r2/history?list=Lab")
        assert tab.status_code == 200
        assert after[:10] in tab.get_data(as_text=True)

    @pytest.mark.parametrize("comment_only", [True, False])
    def test_c1210_a_comment_only_capture_is_said_at_the_preview_on_the_commit_and_result(
            self, lab, comment_only):
        """C1210: a golden recorded for a comment-only change read as any other change. It is
        still recorded verbatim, and the preview, the commit (`Comments-Only:`) and the result
        say only comment lines differed; a real change says nothing of the kind."""
        lines = lab["captured"].splitlines()
        lines.insert(1, "! Call-home is enabled by Smart-Licensing.")
        running = "\n".join(lines) + "\n"
        lab["running"]["r2"] = running if comment_only else _broken(running)
        html = _preview_card(lab)
        said = "Only comment lines differ: a comment changes nothing on r2"
        assert (said in html) is comment_only, html[html.index("The difference"):][:800]
        out = _confirm(lab, html).get_data(as_text=True)
        msg = subprocess.run(["git", "-C", lab["repo"], "log", "-1", "--format=%B"],
                             capture_output=True, text=True).stdout
        assert "Source: capture" in msg
        assert ("Comments-Only: r2" in msg) is comment_only, msg
        assert ("Only comment lines differed from its previous saved config" in out) is comment_only
        # Recorded verbatim, the comment included.
        from modules.nsot.repo import git_raw
        rc, golden, _err = git_raw(lab["repo"], "show", "HEAD:golden/r2.cfg")
        assert rc == 0 and "! Call-home is enabled by Smart-Licensing." in golden

    def test_a_device_that_moved_is_refused_naming_both_reads(self, lab):
        lab["running"]["r2"] = _broken(lab["captured"])
        html = _preview_card(lab)
        confirmed = re.search(r'"hash": "([0-9a-f]+)"', html).group(1)
        before = _head(lab["repo"])
        # Moved by another valid change, as the device would be.
        lab["running"]["r2"] = _broken(lab["captured"]).replace("load-interval 30", "load-interval 60")
        out = _confirm(lab, html).get_data(as_text=True)
        assert _head(lab["repo"]) == before, "nothing committed"
        assert "op-card op-warn" in out and "Not recorded" in out
        current = re.search(r"the read at confirm is capture ([0-9a-f]+)", out).group(1)
        assert current != confirmed and f"you confirmed {confirmed}" in out
        assert "Preview it again" in out and "Nothing was committed" in out

    @pytest.mark.parametrize("body,code,words", [
        ({"hash": "abc"}, 400, "names no list"),
        ({"list": "Elsewhere", "hash": "abc"}, 400, "names no list"),
        ({"list": "Lab"}, 400, "no read to be bound to"),
    ])
    def test_a_write_naming_no_list_or_no_read_is_refused(self, lab, body, code, words):
        before = _head(lab["repo"])
        r = lab["client"].post("/v2/device/r2/capture/confirm", data=body)
        assert r.status_code == code and words in r.get_data(as_text=True)
        assert _head(lab["repo"]) == before

    def test_an_unknown_job_says_so(self, lab):
        kept = _left(lab)
        out = lab["client"].get("/v2/device/r2/capture/job/0123abcd").get_data(as_text=True)
        assert _left(lab) == kept, "an unknown read is said, never started again"
        assert "This server has no record of that read" in out and "Preview it again" in out


def _shrunk(text):
    """r2 with its last interface section gone: a shrink committed intent does not explain."""
    lines = text.splitlines()
    starts = [i for i, l in enumerate(lines) if l.startswith("interface ")]
    assert len(starts) >= 2, "the fixture has too few interfaces to lose one"
    i = starts[-1]
    j = next((k for k in range(i + 1, len(lines)) if not lines[k].startswith(" ")), len(lines))
    return "\n".join(lines[:i] + lines[j:]) + "\n"


class TestTheReasonForAShrink:
    """C486, cutover blocker 4: a shrink committed intent does not explain is recorded only
    with the person's reason, taken on v2's card (today's device page held the only field)."""

    def test_the_card_takes_the_reason_beside_its_confirm(self, lab):
        lab["running"]["r2"] = _shrunk(lab["captured"])
        html = _preview_card(lab)
        assert '<input id="capture-reason" name="reason"' in html
        assert 'hx-include="#capture-reason"' in html, "the confirm does not carry the reason"
        assert "not explained by committed intent" in html and "op-confirm" in html
        assert "today&#39;s device page" not in html and 'data-todays-page' not in html

    def test_c1857_the_gate_a_reason_answers_is_drawn_at_confirm_never_fail(self, lab):
        """C1857: the structure gate the reason box answers drew "fail" beside an enabled
        confirm; it is drawn as checked at confirm, and the card has no failing gate."""
        lab["running"]["r2"] = _shrunk(lab["captured"])
        html = _preview_card(lab)
        assert "op-confirm" in html
        assert 'data-gate="fail"' not in html, "a failing gate beside the enabled confirm"
        assert 'data-gate="at_apply"' in html
        assert "your reason below is checked at confirm" in html
        # Drawn waiting on the reason, offered by the page as it is typed (the browser test).
        assert re.search(r'data-op="capture" disabled data-waits="1" data-needs="reason"', html)
        assert "Record is offered once your reason is typed above." in html

    def test_without_a_reason_the_save_refuses_and_nothing_is_committed(self, lab):
        lab["running"]["r2"] = _shrunk(lab["captured"])
        html = _preview_card(lab)
        before = _head(lab["repo"])
        out = _confirm(lab, html).get_data(as_text=True)
        assert _head(lab["repo"]) == before
        assert "Not recorded" in out and "the save refused it" in out

    def test_a_reason_not_shaped_as_one_is_refused_naming_why(self, lab):
        lab["running"]["r2"] = _shrunk(lab["captured"])
        html = _preview_card(lab)
        before = _head(lab["repo"])
        r = _confirm(lab, html, reason="ok")
        out = r.get_data(as_text=True)
        assert r.status_code == 400 and _head(lab["repo"]) == before
        assert "Refused: the reason was not taken" in out and "too short to be a reason" in out

    def test_with_a_reason_it_is_recorded_on_the_commit_as_the_person_s(self, lab):
        lab["running"]["r2"] = _shrunk(lab["captured"])
        html = _preview_card(lab)
        why = "the interface was removed with its circuit last week"
        r = _confirm(lab, html, reason=why)
        out = r.get_data(as_text=True)
        assert r.status_code == 200 and "Saved" in out, out[:600]
        msg = subprocess.run(["git", "-C", lab["repo"], "log", "-1", "--format=%B"],
                             capture_output=True, text=True).stdout
        assert f"acknowledged: {why}" in msg and "Structural-Change: r2" in msg
        assert "your reason is recorded on the commit" in out and why in out


class TestWhatNextFollowsTheDirection:
    """C486: lines the device lacks are sent by a deploy or put back by a restore; lines the
    device holds and intent does not are taken off by Mode B. Edit intent fits either way."""

    def _next(self, lab, running):
        lab["running"]["r2"] = running
        html = _preview_card(lab)
        out = _confirm(lab, html, reason="the interface was removed with its circuit").get_data(
            as_text=True)
        assert "What next" in out, out[:600]
        return out[out.index("What next"):]

    def test_a_device_lacking_intent_s_lines_is_offered_deploy_and_restore(self, lab):
        nxt = self._next(lab, _shrunk(lab["captured"]))
        assert "Deploy intent…" in nxt and "Restore from…" in nxt and "Edit intent…" in nxt
        assert "Remove lines (Mode B)…" not in nxt
        assert 'href="/v2/device/r2?tab=overview&amp;op=restore&amp;list=Lab"' in nxt

    def test_a_device_holding_extra_lines_is_offered_mode_b(self, lab):
        extra = lab["captured"].replace("\ninterface ", "\nip domain lookup source-interface "
                                        "Loopback99\ninterface ", 1)
        nxt = self._next(lab, extra)
        assert "Remove lines…" in nxt and "Edit intent…" in nxt
        assert "Deploy intent…" not in nxt and "Restore from…" not in nxt

    def test_a_reason_the_commit_does_not_carry_is_not_drawn_as_recorded(self, lab):
        """Nothing shrank here, so the reason sent is not on the commit: the card says
        nothing of it (a reason drawn as recorded where it is not is a wrong thing that
        looks right)."""
        lab["running"]["r2"] = _broken(lab["captured"])
        html = _preview_card(lab)
        out = _confirm(lab, html, reason="the interface was removed with its circuit")
        out = out.get_data(as_text=True)
        assert "Saved" in out and "your reason is recorded" not in out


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
def served(lab, live_browser):
    browser, srv, b = live_browser
    yield {"b": b, "srv": srv, "lab": lab}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()


CARD = "document.getElementById('device-op')"
class TestTheResultsColour:
    """Never green over a partial (C1273): a capture recorded at its committed intent is
    green; one recorded while the device departs from intent, or with intent not compared,
    is amber and its chip leads with that, as `preview_confirm.capture_result` calls both
    "partial"."""

    @staticmethod
    def _card(intent):
        from types import SimpleNamespace
        from modules import device_actions
        got = {"outcomes": [{"device": "r2", "outcome": "captured", "intent": intent}],
               "save": {"ok": True, "commit": "0123456789abcdef"}}
        return device_actions.capture_result_card(SimpleNamespace(name="Lab"), "r2", got,
                                                  "c0ffee", "test-person", "person")

    def test_a_capture_at_its_intent_is_green(self):
        c = self._card({"state": "match", "lines": []})
        assert (c["chip"], c["level"]) == ("Recorded", "ok")

    def test_a_capture_departing_from_intent_is_amber_and_says_so(self):
        c = self._card({"state": "differs", "lines": ["+ ip ospf 1 area 0"]})
        assert (c["chip"], c["level"]) == ("Recorded; differs from intent", "warn")

    @pytest.mark.parametrize("intent", [{}, {"state": "unknown"}])
    def test_a_capture_with_intent_not_compared_is_amber_and_says_so(self, intent):
        c = self._card(intent)
        assert (c["chip"], c["level"]) == ("Recorded; intent not compared", "warn")


#: htmx binds a swapped-in control during its settle (about 20 ms): a click before that
#: issues nothing (measured 2026-10-02: 3 of 12 cold runs clicked an unbound button). A
#: test clicks only once nothing is swapping, settling or requesting.
SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


class TestInARealBrowser:
    def test_the_menu_the_preview_and_the_confirm_as_a_person_clicks_them(self, served):
        """Actions, Capture: the card reads r2 and draws the preview when the job announces
        (the card that asked is the one that waits); Record: the result in place, the page
        never reloaded, one commit made."""
        b, lab = served["b"], served["lab"]
        lab["running"]["r2"] = _broken(lab["captured"])
        before = _head(lab["repo"])
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(served["srv"].url("/v2/device/r2"))
        b.wait_for("return !!window.Alpine && window.NMAS && NMAS.live().state === 'connected'", 15)
        b.js("window.__notReloaded = 1; return 1")
        # Premise corrected (the UX fork's step 7a): Save running config is a button beside
        # More, pressed without opening a menu.
        b.click('.page-buttons a[data-op="capture"]')
        b.wait_for(f"return {CARD} && {CARD}.querySelector('.op-confirm') && {SETTLED}", 20)
        assert "+ load-interval 30" in b.js(f"return {CARD}.textContent")
        b.click("#device-op .op-confirm")
        b.wait_for(f"return {CARD} && {CARD}.className.indexOf('op-warn') >= 0 && {SETTLED}", 20)
        text = b.js(f"return {CARD}.textContent")
        assert "Saved" in text and "Still true" in text, text[:400]
        assert b.js("return window.__notReloaded") == 1
        assert _head(lab["repo"]) != before
        b.click("#device-op .op-hd-actions button")                     # Close
        b.wait_for(f"return !{CARD} && document.querySelector('#tab-body .card')", 10)

    def test_c1857_record_waits_on_its_reason_and_is_offered_as_it_is_typed(self, served):
        """C1857: a capture whose structure shrank asks for a reason, and Record was offered
        with the box empty, sent and refused. It is drawn disabled, offered once the reason
        holds text (and withdrawn if it is emptied), and pressed records that reason."""
        b, lab = served["b"], served["lab"]
        lab["running"]["r2"] = _shrunk(lab["captured"])
        before = _head(lab["repo"])
        record = "#device-op .op-act > button[data-op='capture']"
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(served["srv"].url("/v2/device/r2"))
        b.wait_for("return !!window.Alpine && window.NMAS && NMAS.live().state === 'connected'", 15)
        b.click('.page-buttons a[data-op="capture"]')
        b.wait_for(f"return {CARD} && {CARD}.querySelector('#capture-reason') && {SETTLED}", 20)
        assert b.js(f"return document.querySelector({record!r}).disabled") is True, \
            "Record offered with its reason box empty"
        why = "the interface was removed with its circuit last week"
        b.type("#capture-reason", why)
        b.wait_for(f"return !document.querySelector({record!r}).disabled", 5)
        b.js("var f = document.getElementById('capture-reason'); f.value = '';"
             " f.dispatchEvent(new Event('input', {bubbles: true})); return 1")
        b.wait_for(f"return document.querySelector({record!r}).disabled", 5)
        b.type("#capture-reason", why)
        b.wait_for(f"return !document.querySelector({record!r}).disabled && {SETTLED}", 5)
        b.click(record)
        b.wait_for(f"return {CARD} && {CARD}.textContent.indexOf('Saved') >= 0 && {SETTLED}", 20)
        assert _head(lab["repo"]) != before
        msg = subprocess.run(["git", "-C", lab["repo"], "log", "-1", "--format=%B"],
                             capture_output=True, text=True).stdout
        assert f"acknowledged: {why}" in msg, msg

    def test_at_phone_width_nothing_runs_past_the_screen(self, served, monkeypatch):
        """The preview at 390 px, in a frame that wide (geckodriver will not make a window
        narrower than about 500 px): no horizontal scroll, the confirm on the screen."""
        from modules import csp
        # For the frame the page is measured in, and nothing else (as the layout test does).
        monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
            "frame-ancestors 'none'", "frame-ancestors 'self'"))
        b, lab = served["b"], served["lab"]
        lab["running"]["r2"] = _broken(lab["captured"])
        from tests.test_invalidation_map import _wrote_in_a_browser
        files, jobs = _wrote_in_a_browser()
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(served["srv"].url("/v2/devices"))           # a page with nothing to start
        b.wait_for("return !!window.Alpine", 10)
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='800'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.origin + '/v2/device/r2?op=capture';"
             "document.documentElement.appendChild(f); return 1")
        b.wait_for("var d=document.getElementById('phone').contentDocument;"
                   "return d && d.querySelector('#device-op .op-confirm')", 20)
        got = b.js("var w=document.getElementById('phone').contentWindow, d=w.document;"
                   "var btn=d.querySelector('#device-op .op-confirm').getBoundingClientRect();"
                   "return {inner: w.innerWidth, scroll: d.documentElement.scrollWidth,"
                   " button: Math.round(btn.right)};")
        assert got["inner"] == 390, got
        assert got["scroll"] <= 390, ("the page scrolls sideways at phone width", got)
        assert got["button"] <= 390, ("the confirm runs past the screen", got)
        # Opening the preview reads the device once, as a job, holding an SSH slot (its
        # lock file stays); nothing else is written or started (measured).
        now_files, now_jobs = _wrote_in_a_browser()
        new = sorted(set(now_files) - set(files))
        changed = sorted(k for k in files if now_files.get(k) != files[k])
        assert (len(set(now_jobs) - set(jobs)), changed) == (1, []), \
            ('opening the capture preview did not start exactly its one read', now_jobs, changed)
        assert all(n.startswith("ssh_slots/") and n.endswith(".lock") for n in new), \
            ('opening the capture preview wrote more than its SSH slot', new)


class TestTheRecordIsAJob:
    """C3082: the confirm reads the device again and commits, so it runs as a job
    (`device_actions.capture_record_start`): the request answers at once with the card that
    waits for it, the record runs on the job's thread, and the result is drawn from the job's
    route, listed under In progress until the person who looks has opened it."""

    def test_the_confirm_answers_at_once_and_the_job_records(self, lab, monkeypatch):
        import threading

        from modules.nsot import capture_job
        from routes import golden

        lab["running"]["r2"] = _broken(lab["captured"])
        html = _preview_card(lab)
        before = _head(lab["repo"])
        ran, real = [], golden.apply_captures

        def seen(*a, **kw):
            ran.append(threading.current_thread() is threading.main_thread())
            return real(*a, **kw)
        monkeypatch.setattr(golden, "apply_captures", seen)
        vals = re.search(r"hx-vals='([^']*)'", html[html.index("op-confirm"):]).group(1)
        import json
        r = lab["client"].post("/v2/device/r2/capture/confirm", data=json.loads(vals))
        waiting = r.get_data(as_text=True)
        assert r.status_code == 200 and "recording it as its saved config only if" in waiting
        assert 'data-step="record"' in waiting and 'hx-trigger="nmas:capture_preview' in waiting
        job = re.search(r"/capture/job/([0-9a-f]{32})", waiting).group(1)
        assert capture_job.wait(job, 60)
        assert ran == [False], "the record ran once, on the job's thread, never the request's"
        assert _head(lab["repo"]) != before
        (row,) = [j for j in capture_job.card_jobs() if j["job"] == job]
        assert (row["device"], row["card"], row["kind"]) == ("r2", "capture", "capture record")
        out = lab["client"].get(f"/v2/device/r2/capture/job/{job}?back=history") \
            .get_data(as_text=True)
        assert "Recorded; differs from intent" in out and "test-person (verified)" in out
        assert "test-person@example.invalid" not in out
        from modules import in_flight
        (row,) = [j for j in capture_job.card_jobs() if j["job"] == job]
        assert in_flight.job_opened(row, "test-person@example.invalid"), \
            "its result drawn by the job's route is opened for the person who looked"

    def test_its_result_is_listed_until_opened_and_the_page_reopens_it(self, lab):
        from modules import in_flight
        from modules.nsot import capture_job

        lab["running"]["r2"] = _broken(lab["captured"])
        html = _preview_card(lab)
        vals = re.search(r"hx-vals='([^']*)'", html[html.index("op-confirm"):]).group(1)
        import json
        r = lab["client"].post("/v2/device/r2/capture/confirm", data=json.loads(vals))
        job = re.search(r"/capture/job/([0-9a-f]{32})", r.get_data(as_text=True)).group(1)
        assert capture_job.wait(job, 60)
        viewer = "test-person@example.invalid"
        (kept,) = [j for j in capture_job.card_jobs() if j["job"] == job]
        assert not in_flight.job_opened(kept, viewer), "finished, not opened yet"
        page = lab["client"].get("/v2/device/r2?list=Lab").get_data(as_text=True)
        assert "Recorded; differs from intent" in page, "the device's page reopens its result"
        (kept,) = [j for j in capture_job.card_jobs() if j["job"] == job]
        assert in_flight.job_opened(kept, viewer), "drawn for the person, it is opened"

    def test_a_record_that_failed_says_so_and_records_nothing(self, lab, monkeypatch):
        from modules.nsot import capture_job
        from routes import golden

        lab["running"]["r2"] = _broken(lab["captured"])
        html = _preview_card(lab)
        before = _head(lab["repo"])

        def boom(*a, **kw):
            raise RuntimeError("the repository could not be locked")
        monkeypatch.setattr(golden, "apply_captures", boom)
        out = _confirm(lab, html).get_data(as_text=True)
        assert "Not recorded" in out and "the repository could not be locked" in out, out[:600]
        assert _head(lab["repo"]) == before
