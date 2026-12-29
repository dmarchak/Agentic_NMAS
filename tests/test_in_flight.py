"""C99: an operation that is RUNNING says so, since when, and what it waits on.

A restore ran for fifty seconds with nothing on screen, the operator read the
silence as "staged", started a deploy of the same device, and one silent
screen produced a second change on a live device. The standing rule: every
process tells the person what happened or what to do next.

One read of C98's lock (every holder, the CLIs included) and the receipts (so a reload does
not lose a result), drawn on every v2 page as the In progress chip (today's panel, fixed above
every modal, until it left with today's index at 7.8, P7-27); and a gate in every preview that
names a holder BEFORE the confirm.
"""

from tests.test_capture import run_capture_preview
import json
import os
import time

import pytest

from modules.nsot import device_ops as D
from tests.fake_clock import patch_clock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(autouse=True)
def no_hold_survives_a_test():
    yield
    with D._mu:
        stale = list(D._held.items())
        D._held.clear()
    for _key, mine in stale:
        try:
            os.close(mine["fd"])
        except (OSError, KeyError, TypeError):
            pass


class TestTheLockSaysWhatRuns:
    def test_a_held_device_is_listed_with_its_step_in_words(self):
        with D.hold("lab", "r2", "restore", "ops@example.com"):
            D.note("verify")
            rows = D.in_flight("lab")
        assert [r["device"] for r in rows] == ["r2"]
        row = rows[0]
        assert row["words"] == "restored" and row["actor"] == "ops@example.com"
        assert row["step"] == "verify" and "90 s" in row["step_words"]
        assert row["stalled"] is False and row["held_for_s"] >= 0
        assert row["text"].startswith("r2 is being restored by ops@example.com")

    def test_nothing_held_is_an_empty_list_and_creates_nothing(self):
        from modules import config

        folder = os.path.join(config.DATA_DIR, "device_ops", "nothing-here")
        assert D.in_flight("nothing-here") == []
        assert not os.path.exists(folder)

    def test_an_unknown_step_is_shown_as_it_is(self):
        with D.hold("lab", "r3", "rotate", "ops@example.com"):
            D.note("live_user_line_read")
            assert D.in_flight("lab")[0]["step_words"] == "live_user_line_read"

    def test_a_stall_is_said(self):
        with D.hold("lab", "r4", "deploy", "ops@example.com"):
            D.note("deploy")
            later = time.time() + D.STALL_AFTER_SECONDS + 5
            assert D.in_flight("lab", now=later)[0]["stalled"] is True


class TestTheRoute:
    @pytest.fixture
    def client(self, monkeypatch, tmp_path):
        import app as A

        patch_clock(monkeypatch, "modules.in_flight", now=lambda: 2_000_000_000.0)
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")
        monkeypatch.setattr("modules.nsot.receipts.path_for",
                            lambda ln: str(tmp_path / "receipts.jsonl"))
        return A.app.test_client(), tmp_path / "receipts.jsonl"

    def test_running_and_recently_finished(self, client):
        c, receipts = client
        stamp = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
        with open(receipts, "w") as fh:
            for dev, t in (("r1", 2_000_000_000 - 7200), ("r2", 2_000_000_000 - 60)):
                fh.write(json.dumps({"device": dev, "action": "restore", "outcome": "deployed",
                                     "at": stamp(t), "actor": "ops@example.com"}) + "\n")
        with D.hold("lab", "s1", "deploy", "ops@example.com"):
            d = c.get("/operations/in_flight").get_json()
        assert d["ok"] and [r["device"] for r in d["running"]] == ["s1"]
        assert [r["device"] for r in d["recent"]] == ["r2"], "only the last 30 min"
        assert d["recent_state"] == "ok" and "not_recorded" in d
        # C1234: the words name where a capture's record is now, never the removed Git tab.
        assert d["not_recorded"].endswith("its record, in the network's History.")
        assert "Git tab" not in d["not_recorded"]

    def test_c4533_a_retired_devices_result_is_not_listed_under_a_new_device_of_its_name(
            self, client, monkeypatch):
        """C4533: r2 retired 5 minutes ago and a new r2 onboarded since: the retired one's
        restore (10 minutes ago) is not the new device's, so it is left out (History keeps
        it); the new r2's own deploy (1 minute ago) and another device's result stay."""
        c, receipts = client
        now = 2_000_000_000
        stamp = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
        with open(receipts, "w") as fh:
            for dev, action, t in (("r2", "restore", now - 600), ("r1", "deploy", now - 500),
                                   ("r2", "deploy", now - 60)):
                fh.write(json.dumps({"device": dev, "action": action, "outcome": "deployed",
                                     "at": stamp(t), "actor": "ops@example.com"}) + "\n")
        asked = []

        def cut(list_name):
            asked.append(list_name)
            return {"r2": {"name": "r2", "sha": "a" * 40, "at": stamp(now - 300),
                           "epoch": now - 300}}

        monkeypatch.setattr("modules.nsot.retire.retirements", cut)
        d = c.get("/operations/in_flight").get_json()
        assert [(r["device"], r["action"]) for r in d["recent"]] == [
            ("r2", "deploy"), ("r1", "deploy")]
        assert asked == ["lab"]

    def test_c4533_nothing_recent_reads_no_retirement(self, client, monkeypatch):
        """The chip's usual answer, nothing finished in 30 minutes (a receipt from two hours
        ago), reads no history."""
        c, receipts = client
        with open(receipts, "w") as fh:
            fh.write(json.dumps({"device": "r2", "action": "deploy", "outcome": "deployed",
                                 "at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                     time.gmtime(2_000_000_000 - 7200)),
                                 "actor": "ops@example.com"}) + "\n")
        asked = []
        monkeypatch.setattr("modules.nsot.retire.retirements",
                            lambda ln: asked.append(ln) or {})
        d = c.get("/operations/in_flight").get_json()
        assert d["recent"] == [] and d["recent_state"] == "ok"
        assert asked == [], "no retirement read for an empty list"

    def test_a_failed_read_is_an_error_not_an_empty_list(self, client, monkeypatch):
        c, _r = client
        monkeypatch.setattr(D, "in_flight", lambda *a, **k: 1 / 0)
        r = c.get("/operations/in_flight")
        assert r.status_code == 500 and r.get_json()["ok"] is False


# TestTheShippedPanel and TestTheWiring: today's in-flight panel (`static/js/nmas_in_flight.js`,
# above Bootstrap's modals on today's base page) and the applies of today's scripts that marked
# it busy left with today's index at 7.8 (2026-10-17, P7-27). Every v2 page carries the In
# progress chip (TestTheChip below: nothing drawn when nothing runs or waits, a running
# operation's row and step, a finished one's outcome until opened, a failed read unknown and
# never nothing), and a v2 control is busy on itself until its answer
# (tests/test_v2_busy_on_itself.py).


class TestThePreviewNamesTheHolder:
    def test_a_held_device_fails_its_gate_and_cannot_be_confirmed(self, monkeypatch, tmp_path):
        from tests.test_capture import build_capture_lab

        lab = build_capture_lab(monkeypatch, tmp_path)
        with D.hold("Lab", "r2", "restore", "someone@example.com"):
            d = run_capture_preview(lab["client"], {"devices": ["r2"]}).get_json()
        # Selectability is in the `what` part; per-device gates in `targets`.
        target = d["preview"]["what"]["targets"][0]
        gates = {g["name"]: g for g in d["preview"]["targets"][0]["gates"]}
        busy = gates["no other operation holds this device"]
        assert busy["state"] == "fail" and "someone@example.com" in busy["detail"]
        assert target["selectable"] is False

    def test_a_free_device_says_it_is_checked_at_apply(self, monkeypatch, tmp_path):
        from tests.test_capture import build_capture_lab

        lab = build_capture_lab(monkeypatch, tmp_path)
        d = run_capture_preview(lab["client"], {"devices": ["r2"]}).get_json()
        target = d["preview"]["what"]["targets"][0]
        gates = {g["name"]: g for g in d["preview"]["targets"][0]["gates"]}
        assert gates["no other operation holds this device"]["state"] == "at_apply"
        assert target["selectable"] is True


class TestAnUnselectableTargetSaysWhy:
    """The C70 re-run: a deploy tried mid-restore made r2's checkbox
    unclickable with nothing on or near it. The refusal was at the panel and
    the interaction at the checkbox, and a greyed control with no reason is
    what P.3's own rule rejects."""

    def test_the_held_device_row_names_the_holder(self, monkeypatch, tmp_path):
        from tests.test_capture import build_capture_lab

        lab = build_capture_lab(monkeypatch, tmp_path)
        with D.hold("Lab", "r2", "restore", "someone@example.com"):
            d = run_capture_preview(lab["client"], {"devices": ["r2"]}).get_json()
        target = d["preview"]["what"]["targets"][0]
        assert target["selectable"] is False
        assert "someone@example.com" in target["why_not"], target["why_not"]
        # Today's renderer drew it beside a disabled box until it left at 7.8 (P7-27); v2's
        # Capture card names the holder in its failing check and offers no confirm
        # (tests/test_device_capture_v2.py, `test_a_held_device_fails_its_check_by_name`).

    def test_a_selectable_one_draws_no_reason(self, monkeypatch, tmp_path):
        from tests.test_capture import build_capture_lab

        lab = build_capture_lab(monkeypatch, tmp_path)
        d = run_capture_preview(lab["client"], {"devices": ["r2"]}).get_json()
        assert d["preview"]["what"]["targets"][0]["why_not"] == ""

    def test_the_builder_refuses_one_that_says_nothing(self):
        from modules import preview_confirm as P

        silent = {"name": "r9", "state": "blocked", "selectable": False,
                  "program": {"lines": [], "none": "nothing"},
                  "operands": [{"name": "x", "value": "y"}],
                  "gates": [P.gate("device read", "pass", "")]}
        with pytest.raises(P.PreviewIncomplete, match="nothing says why"):
            P.build(action="t", summary="s", targets=[silent], what_not=[],
                    nothing_left_out="n", confirm={"statement": "c"})


# ---------------------------------------------------------------------------
# v2 (C537): the top bar's In progress chip, a device page reopening its card, C217's one row
# and C540's words. Boards A, B and C (canvas v66), counted as signed off 2026-10-16.
# ---------------------------------------------------------------------------

from tests.test_device_rotate_v2 import _confirm, _preview, rot  # noqa: E402,F401
from tests.test_persist_screen import lab  # noqa: E402,F401

HX = {"HX-Request": "true"}


class TestOneOperationOneRow:
    """C217: a rotation on r2 drew its hold's row ("now: persisting", true) AND its job's own
    ("starting … may be stuck", false, the job registry never moving its step)."""

    JOB = {"job": "j1", "list": "Lab", "device": "r2", "card": "rotate", "state": "running"}
    OP = {"id": "j1", "device": "rotating r2", "operation": "credential rotation",
          "words": "credential rotation", "actor": "ops@example.com", "step_words": "starting",
          "stalled": True}

    def test_a_device_job_holding_its_device_is_its_hold_s_row(self):
        from modules import in_flight as F
        hold = {"device": "r2", "list": "Lab", "operation": "rotate", "words": "rotated",
                "step_words": "persisting", "stalled": False}
        rows = F.merge([hold], [dict(self.OP)], [dict(self.JOB)])
        assert len(rows) == 1, rows
        assert rows[0]["step_words"] == "persisting" and rows[0]["job"] == "j1"
        assert rows[0]["stalled"] is False

    def test_one_not_holding_yet_is_its_device_s_row_in_words_and_never_stuck(self):
        from modules import in_flight as F
        (row,) = F.merge([], [dict(self.OP)], [dict(self.JOB)])
        assert (row["device"], row["list"], row["words"]) == ("r2", "Lab", "rotated")
        assert row["stalled"] is False and row["text"].startswith("r2 is being rotated by")

    def test_an_operation_on_no_device_is_kept_as_it_is(self):
        from modules import in_flight as F
        op = dict(self.OP, id="other")
        assert F.merge([], [op], [dict(self.JOB)]) == [op]


def _until(check, bound_s=10.0):
    """Wait for *check()* to be true; the bound (10 s) is far past a fake rotation's
    milliseconds, and a firing bound fails naming what it waited on."""
    import time as _t
    end = _t.time() + bound_s
    while _t.time() < end:
        if check():
            return
        _t.sleep(0.01)
    raise AssertionError(f"waited {bound_s} s for {check.__doc__ or check}")


@pytest.fixture
def chip(rot, monkeypatch):  # noqa: F811
    """The rotate world (`tests/test_device_rotate_v2.rot`), its network the only one, a
    rotation that waits on a gate, and a person looking whom the test names."""
    import threading

    from modules.nsot import credential_rotation as cr
    monkeypatch.setattr("modules.integration_groups.network_names", lambda: ["Lab"])
    who = {"viewer": ""}
    monkeypatch.setattr("routes.operations.viewer_key", lambda: who["viewer"])
    gate = threading.Event()
    real = cr.rotate

    def slow(*a, **k):
        gate.wait(10)
        return real(*a, **k)
    monkeypatch.setattr(cr, "rotate", slow)
    yield dict(rot, gate=gate, who=who)
    gate.set()
    # Every rotation this test started ends here, while its fakes are still in place.
    from modules.nsot import capture_job
    for job in [r["job"] for r in capture_job.card_jobs() if r["state"] == "running"]:
        assert capture_job.wait(job, 30), f"job {job} did not end within 30 s"


def _bar(c):
    r = c["client"].get("/operations/in_flight", headers=HX)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def _start(c):
    """Confirm a rotation of r2 and return its job id once it holds r2."""
    import re as _re
    waiting = _confirm(c, _preview(c)).get_data(as_text=True)
    job = _re.search(r"/rotate/job/([0-9a-f]+)", waiting).group(1)

    def held():
        """r2 held by the rotation"""
        return D.holder("Lab", "r2") is not None
    _until(held)
    return job


def _run_out(c, job):
    """Let the rotation finish, without drawing its card anywhere."""
    from modules.nsot import capture_job
    c["gate"].set()
    assert capture_job.wait(job, 30)


class TestTheChip:
    def test_nothing_running_and_nothing_waiting_draws_nothing(self, chip):
        assert "ip-chip" not in _bar(chip)
        d = chip["client"].get("/operations/in_flight").get_json()
        assert d["ok"] is True and d["running"] == [], "today's JSON is unchanged"

    def test_every_v2_page_asks_for_it_and_hears_every_change(self, chip):
        from tests.test_device_rotate_v2 import _quiet
        kept = _quiet(chip)
        page = chip["client"].get("/v2/devices").get_data(as_text=True)
        assert _quiet(chip) == kept, "drawing Devices ran or started an operation or wrote"
        slot = page[page.index('id="nmas-in-progress"') - 60:page.index('id="nmas-in-progress"') + 400]
        assert 'hx-get="/operations/in_flight"' in slot
        for key in ("in_progress", "device_holds", "device_progress"):
            assert f"nmas:{key} from:body" in slot, key
        assert "every " not in slot[slot.index("hx-trigger"):slot.index("hx-swap")], "no timer"

    def test_a_running_rotation_is_one_row_its_step_and_a_way_back_to_its_card(self, chip):
        _start(chip)
        html = _bar(chip)
        assert 'class="ip-chip ip-run"' in html and "In progress: 1 running" in html
        assert html.count('class="ip-row"') == 1, "one operation, one row (C217)"
        assert "<strong>r2</strong> · Rotate credential" in html
        # Its step in plain words, never "step i of n" (C3838, c4948c2c).
        assert "Read the account" in html and "step 1 of" not in html
        assert 'href="/v2/device/r2?list=Lab"' in html and "Open its card" in html
        # C1079: the list holds every network's operations and History one network's, so
        # its link names the network History opens on, the one History's own page names.
        from modules.nsot import listref
        opens_on = listref.active().name
        assert (f'<a href="/v2/history">{opens_on}\'s recent operations (History)</a>'
                in html), html
        assert "All recent operations" not in html
        d = chip["client"].get("/operations/in_flight?list_name=Lab").get_json()
        assert [r["device"] for r in d["running"]] == ["r2"], "today's panel: one row too"

    def test_one_finished_elsewhere_shows_its_outcome_until_it_is_opened(self, chip):
        _run_out(chip, _start(chip))
        html = _bar(chip)
        assert 'class="ip-chip ip-ok"' in html and "In progress: 1 done" in html
        assert "rotated and persisted" in html and "Open the result" in html
        page = chip["client"].get("/v2/device/r2").get_data(as_text=True)
        body = page[page.index('id="tab-body"'):]
        # Premise corrected (the operator, 2026-11-12: "no "Reopened" label"; C3122): the
        # banner says whose run it is, when it started and that it finished meanwhile.
        assert "op-card op-ok" in body and "while you were elsewhere" in body, \
            "the page opens the result"
        assert "ip-chip" not in _bar(chip), "opened: the chip lets it go"
        again = chip["client"].get("/v2/device/r2").get_data(as_text=True)
        assert "while you were elsewhere" not in again, "an opened result is not reopened"

    def test_red_wins(self, chip):
        from modules.nsot import credential_rotation as cr
        chip["rot"]["persist_state"] = cr.ROTATED_UNVERIFIED
        _run_out(chip, _start(chip))
        html = _bar(chip)
        assert 'class="ip-chip ip-danger"' in html and "1 failed" in html

    def test_opened_is_each_person_s_own(self, chip):
        _run_out(chip, _start(chip))
        chip["who"]["viewer"] = "a@example.invalid"
        chip["client"].get("/v2/device/r2")
        assert "ip-chip" not in _bar(chip)
        chip["who"]["viewer"] = "b@example.invalid"
        assert "Open the result" in _bar(chip), "someone who has not seen it still has it"

    def test_its_card_drawn_in_place_opens_it(self, chip):
        """Watching the card when the result arrives is opening it."""
        job = _start(chip)
        _run_out(chip, job)
        chip["client"].get(f"/v2/device/r2/rotate/job/{job}?back=overview")
        assert "ip-chip" not in _bar(chip)

    def test_an_unreadable_network_is_never_nothing_running(self, chip, monkeypatch):
        monkeypatch.setattr(D, "in_flight", lambda *a, **k: 1 / 0)
        html = _bar(chip)
        assert 'class="ip-chip ip-danger"' in html
        assert "Could not read what runs in Lab: ZeroDivisionError" in html

    def test_a_failed_read_is_unknown_never_nothing(self, chip, monkeypatch):
        monkeypatch.setattr("modules.in_flight.chip", lambda *a, **k: 1 / 0)
        html = _bar(chip)
        assert "Could not ask which operations are running" in html
        assert "not the same as none running" in html


class TestTheChipHearsEveryChange:
    def test_a_job_s_start_its_end_and_its_result_opened_are_announced(self, monkeypatch):
        """The chip re-reads on `in_progress`, never on a timer: a job's start and its end each
        announce it, and so does a person opening its result (their other tabs)."""
        from modules import invalidation as I
        from modules.nsot import capture_job
        heard = []
        monkeypatch.setattr(I, "_emitter", lambda event, msg: heard.append(msg))
        job = capture_job.start("Lab", "rotating r2", "a@example.invalid", lambda j: {},
                                announce_keys=("rotation",), announcer="rotation",
                                device="r2", card="rotate")
        assert capture_job.wait(job, 10)
        moved = [m for m in heard if m["keys"] == ["in_progress"]]
        assert len(moved) == 2 and {m["by"] for m in moved} == {"in-progress"}, heard
        assert capture_job.mark_opened(job, "a@example.invalid") is True
        assert capture_job.mark_opened(job, "a@example.invalid") is False, "once is news"
        assert len([m for m in heard if m["keys"] == ["in_progress"]]) == 3


    def test_c3094_a_hold_taken_with_no_job_is_announced_at_its_start(self, tmp_path,
                                                                      monkeypatch):
        """C3094: a hold taken outside a job (a capture's apply, an SDN configure) tells open
        pages at its start as at its end, so an open Actions menu greys at once."""
        from modules import config
        from modules import invalidation as I
        from modules.nsot import device_ops as D
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        heard = []
        monkeypatch.setattr(I, "_emitter", lambda event, msg: heard.append(msg))
        D.acquire("Lab", "r2", "capture", "a@example.invalid")
        try:
            held = [m for m in heard if m["keys"] == ["device_holds"]]
            assert len(held) == 1 and held[0]["by"] == "device-ops", heard
        finally:
            D.release("Lab", "r2")
        assert len([m for m in heard if m["keys"] == ["device_holds"]]) == 2, heard


class TestTheDevicePageReopens:
    def test_a_running_rotation_reopens_its_running_card_never_a_second_rotation(self, chip):
        _start(chip)
        page = chip["client"].get("/v2/device/r2?tab=history").get_data(as_text=True)
        body = page[page.index('id="tab-body"'):]
        # Premise corrected (C3122, C3162): "<name>'s run, started <time>", no "Reopened".
        assert "Rotating r2's credential" in body and "&#39;s run, started <time" in body
        assert "Reopened" not in body
        assert "/rotate/preview" not in body and "op-confirm" not in body

    def test_a_card_freed_by_a_rotation_shows_that_rotation_never_rotate_again(self, chip):
        import re as _re
        job = _start(chip)
        held = _preview(chip)                    # drawn while r2 is held by the rotation
        since = _re.search(r"since=(\d+)", held).group(1)
        _run_out(chip, job)
        free = chip["client"].get(f"/v2/device/r2/when-free?op=rotate&back=history&since={since}")
        out = free.get_data(as_text=True)
        assert "op-card op-ok" in out and "rotated and persisted" in out
        assert "/rotate/preview" not in out
        later = int(since) + 3600                # a card drawn after it ended: a fresh one
        fresh = chip["client"].get(f"/v2/device/r2/when-free?op=rotate&back=history&since={later}")
        assert 'hx-post="/v2/device/r2/rotate/preview?list=Lab"' in fresh.get_data(as_text=True)


class TestC540TheConfirmNamesWhatExists:
    def test_v2_names_the_chip_and_today_s_the_panel(self):
        from modules.preview_confirm import rotate_preview
        from tests.test_rotate_screen import _plan
        v2 = rotate_preview(_plan(), busy="", request=None, drawn_on="v2")["confirm"]["effect"]
        today = rotate_preview(_plan(), busy="", request=None)["confirm"]["effect"]
        assert "In progress chip in the top bar" in v2 and "in-flight panel" not in v2
        assert "in-flight panel" in today and "In progress chip" not in today

    def test_the_v2_card_says_it(self, chip):
        from tests.test_device_rotate_v2 import _quiet
        kept = _quiet(chip)
        html = _preview(chip)
        assert (_quiet(chip), D.holder("Lab", "r2")) == (kept, None), \
            "the preview rotated, started a job, wrote or still holds r2"
        assert "In progress chip in the top bar" in html and "in-flight panel" not in html


class TestC4696APageJobSaysHowItEnded:
    """C4696 (the survey of every page job's end against `in_flight.page_finished_row`): three
    page jobs ended with payloads naming no `state`, `level` or top-level `ok`, so In progress
    drew their success "failed · refused: no reason": SDN › Switches' OpenFlow preview and the
    read-only password's preview and carry. Each payload now names its own end; the real
    reader of In progress draws each at that level."""

    @staticmethod
    def _row(monkeypatch, payload, kind):
        from modules import in_flight
        from modules.nsot import capture_job
        monkeypatch.setattr(capture_job, "get",
                            lambda job: {"state": "done", "payload": payload})
        return in_flight.page_finished_row({"job": "j1", "list": "Lab", "kind": kind,
                                            "page": "/v2/sdn/switches", "finished_at": 0},
                                           "someone")

    def test_the_openflow_preview(self, monkeypatch):
        from modules import sdn_switches_page as P
        plans = {"state_card": "preview", "plans": [{"device": "sw1", "hash": "h"}],
                 "hash": "x"}
        row = self._row(monkeypatch, P.preview_ended(plans), P.PREVIEW_KIND)
        assert (row["outcome"], row["words"]) == (
            "done", "previewed: 1 switch(es), waits for your Configure"), row
        none = self._row(monkeypatch, P.preview_ended({"state_card": "nothing", "plans": []}),
                         P.PREVIEW_KIND)
        assert none["outcome"] == "done", none
        refused = self._row(monkeypatch, P.preview_ended(
            {"state_card": "refused", "error": "no switch is named"}), P.PREVIEW_KIND)
        assert (refused["outcome"], refused["words"]) == (
            "failed", "not run: no switch is named"), refused

    def test_the_read_only_password_s_preview_and_carry(self, monkeypatch):
        from modules.nsot import read_account_replace as R
        row = self._row(monkeypatch, R.preview_ended("lab-read", {"ok": True, "devices": [
            {"device": "r1"}, {"device": "r2"}]}), R.PREVIEW_KIND)
        assert (row["outcome"], row["words"]) == (
            "done", "previewed: 2 device(s), waits for your confirm"), row
        row = self._row(monkeypatch, R.preview_ended("lab-read", {"ok": False,
                                                                   "error": "no new password"}),
                        R.PREVIEW_KIND)
        assert (row["outcome"], row["words"]) == ("failed", "refused: no new password"), row
        carried = {"ok": True, "results": [{"device": "r1"}], "promoted": True}
        row = self._row(monkeypatch, dict({"result": carried}, **R.run_ended(carried)),
                        R.RUN_KIND)
        assert (row["outcome"], row["words"]) == (
            "done", "carried, the new password made current"), row
        part = {"ok": False, "results": [{"device": "r1"}], "error": "r2 refused it"}
        row = self._row(monkeypatch, R.run_ended(part), R.RUN_KIND)
        assert (row["outcome"], row["words"]) == ("partial", "stopped part way: r2 refused it")

    def test_c4709_a_heal_batch_is_drawn_as_it_ended(self, monkeypatch):
        """C4709 (raised by the same survey): the heal batch's payload was ``{"ok": True}``
        whatever the batch did, so a batch whose every device failed was drawn "done · ready to
        read". Each outcome is drawn at its own level, with the batch's own words, the job
        named "Heal batch" (it read "Heal_batch", its kind with no name of its own)."""
        from modules.heal import batch as B
        for outcome, drawn in (("fixed", "done"), ("partial", "partial"),
                               ("failed", "failed"), ("refused", "failed")):
            result = {"outcome": outcome, "words": f"the batch's words for {outcome}"}
            row = self._row(monkeypatch, B.batch_ended(result), B.KIND)
            assert (row["device"], row["outcome"], row["words"]) == (
                "Heal batch", drawn, f"{outcome}: the batch's words for {outcome}"), row
