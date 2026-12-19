"""Restore intent on v2 (board restore-or-keep A, E and G; docs/RESTORE_OR_KEEP_DESIGN.md item
2, slice 3): the route, the job and the card.

- The Overview offers Restore intent… under Intent against what it runs only where the device
  departs, opening the card in place of the tab.
- The card starts its own read (a POST on load); the preview job is `restore_intent.plan` on
  test_capture's lab (r2's REAL configuration and committed intent; its reads the real
  captures test_restore_intent uses), drawing what the replace removes, the file, every step,
  the checks and a confirm bound to the fingerprint; a device at its intent offers no confirm.
- The confirm: a reason not shaped as one, or no preview, starts nothing; a confirm starts the
  run as a job on the device's card, as the verified person, with the reason, and the card
  draws the one stepper; the run's result draws its chip (green only at intent).
- The run records the stated reason with the replace line in the receipt.
"""

import contextlib
import json
import re

import pytest

from modules.nsot import restore_intent as RI
from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)
from tests.test_restore_intent import ARCHIVE_ON, BRIEF_XE, SERVER, _device, _reads


def _departs(lab):  # noqa: F811
    """r2 holding one line its intent lacks (test_restore_intent's departure)."""
    return lab["captured"].replace("hostname r2\n", "hostname r2\nip host restore-test 192.0.2.9\n")


@pytest.fixture
def reads(lab, monkeypatch):  # noqa: F811
    """The preview's reads replaced by the real captures; *running* settable per test."""
    state = {"running": _departs(lab), "archive": ARCHIVE_ON}
    monkeypatch.setattr(RI, "_device", lambda list_name, host: _device(lab))
    monkeypatch.setattr(RI, "server", lambda: (SERVER, ""))
    monkeypatch.setattr(RI, "read_device", lambda device, address="": _reads(
        lab, running=state["running"], archive=state["archive"], brief=BRIEF_XE))
    return state


def _press_start(lab, html):  # noqa: F811
    """Press the card's own read (the element posting to /start, with its hx-vals) and return
    the job it started, finished."""
    from modules.nsot import capture_job

    el = re.search(r"""hx-post="([^"]*/restore-intent/start[^"]*)"[^>]*?hx-vals='([^']*)'""",
                   html, re.S)
    assert el, html[:600]
    started = lab["client"].post(el.group(1), data=json.loads(el.group(2))) \
        .get_data(as_text=True)
    job = re.search(r"/restore-intent/job/([0-9a-f]+)", started).group(1)
    assert capture_job.wait(job, 30)
    return capture_job.get(job)


def _run(lab, monkeypatch, apply):  # noqa: F811
    """Press the confirm with the run (`apply`) replaced by *apply*, and read its card."""
    from modules.nsot import capture_job

    monkeypatch.setattr(RI, "apply", apply)
    html = lab["client"].post("/v2/device/r2/restore-intent/confirm", data={
        "list": "Lab", "back": "overview", "fingerprint": "5530ad5b72ab6bc3",
        "reason": "r2 drifted while a change was tested by hand"}).get_data(as_text=True)
    job = re.search(r"/restore-intent/job/([0-9a-f]+)", html).group(1)
    assert capture_job.wait(job, 30)
    return lab["client"].get(f"/v2/device/r2/restore-intent/job/{job}").get_data(as_text=True)


def _preview(lab):  # noqa: F811
    from modules.nsot import capture_job

    html = lab["client"].post("/v2/device/r2/restore-intent/start",
                              data={"list": "Lab", "back": "overview"}).get_data(as_text=True)
    assert 'hx-trigger="nmas:restore_intent from:body"' in html, html[:600]
    job = re.search(r"/restore-intent/job/([0-9a-f]+)", html).group(1)
    assert capture_job.wait(job, 30)
    return lab["client"].get(f"/v2/device/r2/restore-intent/job/{job}?back=overview") \
        .get_data(as_text=True)


class TestTheOverview:
    @pytest.mark.parametrize("state,offered", [("warn", True), ("danger", True),
                                               ("ok", False), ("unknown", False)])
    def test_restore_is_offered_only_where_it_departs(self, lab, reads, monkeypatch,  # noqa: F811
                                                      state, offered):
        """Pressed, the action opens the card, whose read starts the preview of r2."""
        from modules import device_page
        monkeypatch.setattr(device_page, "checks", lambda ref, dev, held=None: [
            {"name": "Intent", "state": state, "unreadable": False, "text": "the words"}])
        html = lab["client"].get("/v2/device/r2/overview").get_data(as_text=True)
        sec = re.search(r'id="intent-vs-runs".*?</section>', html, re.S).group(0)
        opens = re.search(r'hx-get="(/v2/device/r2/restore-intent\?[^"]*)"', sec)
        assert bool(opens) is offered, sec
        if offered:
            assert "Restore intent…" in sec and "op=restore_intent" in sec
            card = lab["client"].get(opens.group(1).replace("&amp;", "&")).get_data(as_text=True)
            got = _press_start(lab, card)
            assert got["kind"] == "restore intent preview" and got["state"] == "done", got
            assert got["payload"]["host"] == "r2", got["payload"]

    def test_the_link_without_script_draws_the_card_in_place_of_the_tab(self, lab,  # noqa: F811
                                                                        reads):
        html = lab["client"].get("/v2/device/r2?tab=overview&op=restore_intent") \
            .get_data(as_text=True)
        assert "Restore r2 to its intent" in html
        got = _press_start(lab, html)
        assert got["kind"] == "restore intent preview" and got["payload"]["host"] == "r2", got


class TestTheCard:
    def test_the_card_starts_its_own_read(self, lab, reads):  # noqa: F811
        card = lab["client"].get("/v2/device/r2/restore-intent?back=overview") \
            .get_data(as_text=True)
        assert 'hx-trigger="load"' in card
        got = _press_start(lab, card)
        assert got["kind"] == "restore intent preview" and got["state"] == "done", got
        assert got["payload"]["fingerprint"], got["payload"]

    def test_a_write_naming_no_network_is_refused(self, lab, monkeypatch):  # noqa: F811
        from modules.nsot import capture_job
        monkeypatch.setattr(capture_job, "start", lambda *a, **k: pytest.fail("started"))
        assert lab["client"].post("/v2/device/r2/restore-intent/start", data={}).status_code == 400

    def test_the_preview_draws_the_difference_the_file_the_steps_and_the_checks(
            self, lab, reads):  # noqa: F811
        card = _preview(lab)
        assert "1 line removed from r2, 0 given to it" in card, card
        assert '<span class="dl-del">- ip host restore-test 192.0.2.9</span>' in card
        assert "bootflash:mercury-intent-" in card and "<pre class=\"mono op-file\">" in card
        assert "copy running-config bootflash:mercury-before-" in card
        assert re.search(r"configure replace bootflash:mercury-intent-[0-9a-f]{16}\.cfg list "
                         r"force time 4", card)
        for name in ("Mercury may change it", "The file is whole",
                     "The management path is in the file", "No account changes",
                     "Nothing protected changes", "The file can reach it",
                     "Room on its file system", "Its own timer", "No other operation holds it"):
            assert name in card, name
        fp = re.search(r'name="fingerprint" value="([0-9a-f]{16})"', card)
        assert fp and 'name="reason"' in card and "Restore r2 to its intent</span>" in card
        assert f"Bound to restore {fp.group(1)}" in card

    def test_the_preview_names_what_the_file_keeps_from_the_device(self, lab, reads):  # noqa: F811
        """C4478: what r2 holds and intent cannot (its own trustpoint, certificate chains and
        licence line) is kept in the file and named under What changes."""
        import html as html_mod

        from modules.nsot import normalize
        names = normalize.excluded_unrenderable(lab["captured"])
        assert len(names) >= 3, f"floor: r2's own blocks: {names}"
        card = _preview(lab)
        kept = re.search(r'<p class="small muted" data-restore="kept">(.*?)</p>', card, re.S)
        assert kept and "Kept as r2 holds them, since intent cannot hold them" in kept.group(1)
        for name in names:
            assert html_mod.escape(name) in kept.group(1), name

    def test_every_line_the_replace_removes_is_drawn_past_the_check_s_twenty(
            self, lab, reads):  # noqa: F811
        """The slice 3 review's H1: the Intent check carries its first 20 lines; Restore's
        preview draws every one (CLAUDE.md, Restore's exception), folded past 20."""
        extra = "".join(f"ip host restore-test-{n} 192.0.2.{n}\n" for n in range(1, 26))
        reads["running"] = lab["captured"].replace("hostname r2\n", "hostname r2\n" + extra)
        card = _preview(lab)
        assert "25 lines removed from r2, 0 given to it" in card, card
        for n in range(1, 26):
            assert f'<span class="dl-del">- ip host restore-test-{n} 192.0.2.{n}</span>' in card, n
        assert "The 25 lines, masked" in card
        assert '<details class="drift-open" data-keep="restore-intent-lines">' in card, \
            "folded past 20"

    def test_a_difference_that_cannot_be_read_offers_no_confirm(self, lab, reads,  # noqa: F811
                                                               monkeypatch):
        """The slice 3 review's M1: what the replace changes not known is a failing check, so
        no confirm is offered and the run refuses it too."""
        from modules.nsot import intent_match
        monkeypatch.setattr(intent_match, "intent_match", lambda *a, **k: intent_match._unknown(
            "committed intent could not be rendered: KeyError 'x'"))
        card = _preview(lab)
        assert 'name="fingerprint"' not in card
        assert re.search(r"Not available: Compared with its intent \(what r2 runs could not be "
                         r"compared with its intent \(committed intent could not be rendered", card)

    def test_a_device_at_its_intent_offers_no_confirm(self, lab, reads):  # noqa: F811
        reads["running"] = lab["captured"]
        card = _preview(lab)
        assert "r2 is at its intent: there is nothing to restore." in card
        assert 'name="fingerprint"' not in card and "Not available: r2 is at its intent" in card

    def test_a_failing_check_offers_no_confirm_and_names_it(self, lab, reads,  # noqa: F811
                                                           monkeypatch):
        monkeypatch.setattr(RI, "read_device", lambda device, address="": _reads(
            lab, running=reads["running"], brief=BRIEF_XE))       # r2's own: no archive
        card = _preview(lab)
        assert 'name="fingerprint"' not in card
        assert re.search(r"Not available: Its own timer \(r2 has no archive", card), card


    def test_no_archive_offers_configure_it_and_pressing_it_draws_the_plan(self, lab,  # noqa: F811
                                                                          reads, monkeypatch):
        """C4470: a device read as keeping no archive is offered one under the refusal, by
        the one prerequisite table, outside the confirm's form; pressing Configure it… draws
        THE plan's card in its place with one allowlisted read, committing nothing."""
        from html import unescape
        from tests.test_prerequisites import _answering, _head
        from tests.test_restore_intent import ARCHIVE_OFF, FS_XE
        card = _preview(lab)
        assert 'data-prereq-state="offer"' not in card, "floor: an archive offers nothing"
        reads["archive"] = ARCHIVE_OFF
        card = _preview(lab)
        assert re.search(r"Not available: Its own timer \(r2 has no archive", card), card
        assert 'data-prereq-state="offer"' in card and "r2 has no configuration archive." in card
        assert card.index("</form>") < card.index('id="prereq-archive-r2"'), \
            "outside the confirm's form: the plan it draws carries its own"
        press = re.search(r'hx-get="([^"]*/prerequisite/archive[^"]*)"[^>]*>'
                          r'<span class="op-idle">Configure it…', card)
        assert press, card
        asked, before = [], _head(lab["repo"])
        _answering(monkeypatch, FS_XE, asked)
        html = unescape(lab["client"].get(unescape(press.group(1)),
                                          headers={"HX-Request": "true"}).get_data(as_text=True))
        assert asked == ["show file systems"], "one allowlisted read, nothing else sent"
        assert 'data-prereq-state="card"' in html and 'id="plan-card-prereq-archive-r2"' in html
        assert _head(lab["repo"]) == before, "nothing committed until Approve"

    def test_an_archive_answer_not_read_offers_nothing(self, lab, reads):  # noqa: F811
        reads["archive"] = "% Invalid input detected at '^' marker."
        card = _preview(lab)
        assert re.search(r"Not available: Its own timer \(`show archive` on r2", card), card
        assert 'data-prereq-state="offer"' not in card


class TestTheConfirm:
    @pytest.mark.parametrize("body,words", [
        ({"list": "Lab", "fingerprint": "abc", "reason": "ok"}, "too short to be a reason"),
        ({"list": "Lab", "reason": "r2 drifted while a change was tested by hand"},
         "carried no preview"),
    ])
    def test_a_confirm_without_a_reason_or_a_preview_starts_nothing(self, lab, body,  # noqa: F811
                                                                     words, monkeypatch):
        from modules.nsot import capture_job
        monkeypatch.setattr(capture_job, "start", lambda *a, **k: pytest.fail("started"))
        r = lab["client"].post("/v2/device/r2/restore-intent/confirm", data=body)
        assert r.status_code == 400 and words in r.get_data(as_text=True)

    def test_a_confirm_starts_the_run_as_the_person_with_the_reason(self, lab,  # noqa: F811
                                                                    monkeypatch):
        from modules import identity
        from modules.nsot import capture_job
        called, person, carried = {}, object(), []

        @contextlib.contextmanager
        def carry(ident):
            carried.append(ident)
            yield

        monkeypatch.setattr(identity, "verified_identity", lambda: person)
        monkeypatch.setattr(identity, "carried", carry)

        def fake_apply(list_name, host, confirmed, actor, **kw):
            called.update(list=list_name, host=host, fp=confirmed, actor=actor,
                          reason=kw.get("reason"), carried=list(carried))
            return {"ok": True, "host": host, "result": "restored",
                    "words": "r2 is at its intent, verified on a new session",
                    "steps": [{"at": "2026-12-06T22:00:00Z", "step": "the rollback file"}],
                    "receipt": {"id": "r-1", "written": True},
                    "golden": {"ok": True, "commit": "8b1d2e4aa"}}

        monkeypatch.setattr(RI, "apply", fake_apply)
        html = lab["client"].post("/v2/device/r2/restore-intent/confirm", data={
            "list": "Lab", "back": "overview", "fingerprint": "5530ad5b72ab6bc3",
            "reason": "r2 drifted while a change was tested by hand"}).get_data(as_text=True)
        assert "Restoring r2 to its intent" in html and "Restore intent progress" in html
        # C3163: drawn as its stages, the first running, its steps one level down.
        assert re.findall(r'data-stage="([\w-]+)"', html) == ["preparing", "replacing",
                                                               "verifying"], html[:2000]
        assert 'data-step="file"' in html
        assert 'hx-trigger="nmas:restore_intent from:body, nmas:device_progress from:body"' in html
        job = re.search(r"/restore-intent/job/([0-9a-f]+)", html).group(1)
        assert capture_job.wait(job, 30)
        got = capture_job.get(job)
        assert got["card"] == "restore_intent" and got["device"] == "r2", got
        assert called["fp"] == "5530ad5b72ab6bc3" and called["list"] == "Lab"
        assert called["reason"] == "r2 drifted while a change was tested by hand"
        assert person in called["carried"], "the run runs as the verified person"
        card = lab["client"].get(f"/v2/device/r2/restore-intent/job/{job}") \
            .get_data(as_text=True)
        assert "Restored, verified at intent" in card and "op-card op-ok" in card
        assert "R2 is at its intent, verified on a new session." in card
        assert "8b1d2e4" in card and "r-1" in card

    @pytest.mark.parametrize("result,chip,level", [
        ("not restored", "Not restored", "warn"),
        ("rolled back", "Not at intent: rolled back", "warn"),
        ("NOT rolled back", "Not at intent, NOT rolled back", "danger"),
        ("unverified", "Replaced, not verified", "danger"),
    ])
    def test_a_result_short_of_intent_is_never_green(self, lab, monkeypatch, result,  # noqa: F811
                                                     chip, level):
        payload = {"ok": False, "host": "r2", "result": result, "words": "the words",
                   "steps": [], "receipt": {"id": "r-2", "written": True},
                   "kept": "bootflash:mercury-before-5530ad5b72ab6bc3.cfg"}
        card = _run(lab, monkeypatch, lambda *a, **k: payload)
        assert f"op-card op-{level}" in card and chip in card, card
        assert "bootflash:mercury-before-5530ad5b72ab6bc3.cfg" in card
        assert "Read it again" in card

    @pytest.mark.parametrize("receipt,golden", [({"written": False, "error": "disk full"},
                                                  {"ok": True, "commit": "8b1d2e4aa"}),
                                                 ({"written": True, "id": "r-3"},
                                                  {"ok": False, "commit": "", "error": "busy"})])
    def test_at_intent_with_its_record_not_whole_is_never_green(self, lab, monkeypatch,  # noqa: F811
                                                                 receipt, golden):
        """The slice 3 review's M2: never green over a partial."""
        payload = {"ok": True, "host": "r2", "result": "restored", "words": "at intent",
                   "steps": [], "receipt": receipt, "golden": golden}
        card = _run(lab, monkeypatch, lambda *a, **k: payload)
        assert "op-card op-warn" in card and "Restored, NOT recorded" in card
        assert "NOT written" in card or "NOT committed" in card

    def test_a_refusal_from_the_run_is_said_as_a_refusal(self, lab, monkeypatch):  # noqa: F811
        """The run refused before anything was sent (its own read and judge under the hold):
        drawn as the refusal, never as a result."""
        payload = RI._refused("r2", "what was confirmed (fingerprint a) is not what is there")
        card = _run(lab, monkeypatch, lambda *a, **k: payload)
        assert "Not restored: what was confirmed (fingerprint a) is not what is there" in card
        assert "op-card op-warn" in card and "Restored, verified" not in card

    def test_a_run_that_raised_never_says_nothing_was_sent(self, lab, monkeypatch):  # noqa: F811
        def raises(*a, **k):
            raise OSError("gone")

        card = _run(lab, monkeypatch, raises)
        assert "The run stopped with an error: OSError: gone" in card
        assert "Nothing was sent" not in card


class TestTheReason:
    def test_the_stated_reason_is_recorded_with_the_replace_line(self, monkeypatch):
        """The receipt's place for testimony (`authorised`): the person's reason with the line
        it is for."""
        from modules.nsot import receipts
        rows = []
        monkeypatch.setattr(receipts, "write", lambda list_name, got: rows.extend(got) or
                            {"ok": True})
        out = {"fingerprint": "5530ad5b72ab6bc3", "result": "not restored", "stage": "fetch",
               "program": ["configure replace flash0:mercury-intent-5530ad5b72ab6bc3.cfg list "
                           "force time 4"], "sent": False, "words": "",
               "verify": {"state": "", "running": ""},
               "rollback": {"performed": False, "state": "", "detail": "", "commands": []}}
        RI._record("Lab", "s1", {"hostname": "s1"}, "a person", out,
                   reason="s1 drifted while a change was tested by hand")
        (row,) = rows
        assert [(x["line"], x["reason"]) for x in row["authorised"]] == [
            (out["program"][0], "s1 drifted while a change was tested by hand")], row
        assert out["receipt"]["written"] is True
