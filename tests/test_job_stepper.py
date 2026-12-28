"""The stepper on every job-backed v2 card (C370; the operator's first real rotate on v2,
2026-10-03: only "The rotation runs as a job…" while it ran; NSOT_GUI_BRIEF 10a's stepper,
signed off 2026-10-02).

- The steps are the CODE's: every name `rotate_op.STEPS` groups is a step `credential_rotation`
  notes as it runs (`_rotate`'s and `_revert`'s `_step`, `_persist`'s `_stage`, `rotate_op.run`'s "persisting"),
  and every step those note is in a group or a named detour, read from the source by parsing.
- `device_ops.note` keeps the trail of steps with their times and announces
  `device_progress` when a device is held, and nothing when none is.
- `device_actions.stepper` turns a trail into done (with its time), running (since when, what it
  waits on, the last thing done) and waiting, including a detour and the end.
- Every job-backed card in the templates (a card that waits on a `*_job_card` route) is in
  `device_actions.JOB_STEPPERS`, declaring its steps or why it draws none, and a declared
  card's running state draws THE stepper (`run_stepper`, since 2026-10-12); rotate's running card, through the real route
  with a real hold, draws the stepper with the current step, its waits and its time.
"""

import ast
import os
import re

import pytest

from modules import device_actions as DA
from modules import run_stepper as RS
from modules.nsot import credential_rotation as cr
from modules.nsot import device_ops
from modules.nsot import rotate_op as RO

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "templates", "v2")


def _noted(path: str, functions: dict) -> set:
    """Every constant step name the named functions pass to their step recorder."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in functions:
            recorder = functions[node.name]
            for call in ast.walk(node):
                if (isinstance(call, ast.Call) and isinstance(call.func, (ast.Name, ast.Attribute))
                        and getattr(call.func, "id", getattr(call.func, "attr", "")) == recorder
                        and call.args):
                    arg = call.args[0]
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        names.add(arg.value)
                    elif isinstance(arg, ast.Name) and arg.id == "VERIFY":
                        names.add(cr.VERIFY)
    return names


def _code_names() -> set:
    rotation = os.path.join(ROOT, "modules", "nsot", "credential_rotation.py")
    op = os.path.join(ROOT, "modules", "nsot", "rotate_op.py")
    return (_noted(rotation, {"_rotate": "_step", "_revert": "_step", "_persist": "_stage"})
            | _noted(op, {"run": "note"}))


class TestTheStepsAreTheCodes:
    def test_every_grouped_name_is_noted_by_the_code_and_every_noted_name_is_grouped(self):
        code = _code_names()
        # The floor: 17 since C663 took the lab's five boot-file stages out of the persist.
        assert len(code) >= 15, sorted(code)
        grouped = {n for s in RO.STEPS for n in s[3]} | set(RO.DETOURS)
        assert grouped - code == set(), "a step the code never notes"
        assert code - grouped == set(), "a step the code notes that the stepper cannot place"

    def test_the_operators_six_in_order(self):
        assert [s[0] for s in RO.STEPS] == ["read_account", "stage", "send", "fresh_login",
                                            "record", "persist"]
        assert all(len(s[2]) > 20 for s in RO.STEPS), "each says what it waits on"
        assert set(RO.DETOURS.values()) <= {s[0] for s in RO.STEPS}


class TestTheTrailAndItsAnnouncement:
    def test_a_held_device_keeps_the_trail_and_announces_each_step(self, monkeypatch):
        from modules import invalidation
        said = []
        monkeypatch.setattr(invalidation, "announce", lambda keys, who, ok: said.append(
            (tuple(keys), who)))
        device_ops.acquire("Lab", "r2", "rotate", "person@example.invalid")
        try:
            device_ops.note("preflight")
            device_ops.note("confirmation")
            trail = device_ops.holder("Lab", "r2")["progress"]["trail"]
        finally:
            device_ops.release("Lab", "r2")
        assert [t[0] for t in trail] == ["started", "preflight", "confirmation"]
        assert trail[0][1] <= trail[1][1] <= trail[2][1]
        assert said.count((("device_progress",), "device-ops")) == 2

    def test_nothing_held_announces_nothing(self, monkeypatch):
        from modules import invalidation
        said = []
        monkeypatch.setattr(invalidation, "announce", lambda *a: said.append(a))
        device_ops.note("preflight")
        assert said == []


def _trail(*steps, t0=1000.0):
    return {"trail": [["started", t0]] + [[n, t] for n, t in steps]}


class TestTheStepper:
    def test_nothing_noted_yet_runs_the_first_step(self):
        rows = DA.stepper(RO.STEPS, _trail(), now=1003.0)
        assert [r["state"] for r in rows] == ["running"] + ["waiting"] * 5
        assert rows[0]["took_s"] == 3 and "account line" in rows[0]["waits"]

    def test_mid_send_the_two_before_are_done_with_their_times(self):
        rows = DA.stepper(RO.STEPS, _trail(("preflight", 1002), ("confirmation", 1004),
                                           ("generate", 1005), ("stage", 1005.5),
                                           ("invalidate_redaction_cache", 1006),
                                           ("original_session", 1010)), now=1012.0)
        assert [r["state"] for r in rows] == ["done", "done", "running", "waiting",
                                              "waiting", "waiting"]
        assert [rows[0]["took_s"], rows[1]["took_s"]] == [4, 2]
        assert rows[2]["took_s"] == 6 and rows[2]["last"] == "original_session"
        assert rows[2]["since"] == "1970-01-01T00:16:46Z"

    def test_the_persist_chain_names_its_stage(self):
        # Since C663 the persist is one stage, the device's save, noted when it ends: before it,
        # the step is running on "persisting"; once it is noted, the step is done.
        rows = DA.stepper(RO.STEPS, _trail(("commit", 1030), ("persisting", 1031)), now=1050.0)
        assert rows[5]["state"] == "running" and rows[5]["last"] == "persisting"
        assert [r["state"] for r in rows[:5]] == ["done"] * 5
        rows = DA.stepper(RO.STEPS, _trail(("commit", 1030), ("persisting", 1031),
                                           ("device_startup_config", 1040)), now=1050.0)
        assert rows[5]["state"] == "done"

    def test_a_revert_is_drawn_on_the_fresh_login(self):
        rows = DA.stepper(RO.STEPS, _trail(("push", 1010), (cr.VERIFY, 1020),
                                           ("revert", 1025)), detours=RO.DETOURS, now=1026.0)
        assert rows[3]["state"] == "running" and rows[3]["last"] == "revert"

    def test_the_deploy_steps_are_the_pipelines_stages_noted_as_they_start(self):
        from modules import pipeline
        assert [s[0] for s in pipeline.STEPS] == pipeline.STAGE_NAMES
        assert all(len(s[1]) >= 4 and all(len(w) > 15 for w in (
            s[2].values() if isinstance(s[2], dict) else [s[2]])) for s in pipeline.STEPS)
        assert DA.JOB_STEPPERS["deploy"][3] == "starts"
        rows = DA.stepper(pipeline.STEPS, _trail(("netbox_query", 1001), ("template_render", 1002),
                                                 ("ci_gate", 1003), ("pre_snapshot", 1004),
                                                 ("config_diff", 1009), ("deploy", 1010),
                                                 ("post_snapshot", 1014), ("verify", 1020)),
                          now=1050.0, starts=True)
        # Verify running; save_startup (C501), save_golden and audit_log waiting.
        assert [r["state"] for r in rows] == ["done"] * 7 + ["running"] + ["waiting"] * 3
        assert rows[7]["took_s"] == 30 and "settle window" in rows[7]["waits"]
        assert rows[3]["took_s"] == 5, "read before ran from its start to the compare's"

    def test_a_batch_device_s_first_step_starts_at_its_turn_not_the_batch_s_start(self):
        """C887 (W1's s1 "NetBox record 104 s"; step 6's IP SLA send, r3's 176 s, 2026-10-21):
        a batch holds every device from its start and notes each "waiting its turn", so the
        trail opens long before the device's first step. That wait is its own figure, never
        the first step's: here 78 s waited, then NetBox record 2 s, as r2's would read."""
        from modules import pipeline
        from modules.nsot import device_ops
        trail = _trail((device_ops.WAITING, 1000), ("netbox_query", 1078),
                       ("template_render", 1080), ("ci_gate", 1081), ("pre_snapshot", 1082))
        rows = DA.stepper(pipeline.STEPS, trail, now=1090.0, starts=True)
        assert [r["took_s"] for r in rows[:3]] == [2, 1, 1], rows[:3]
        assert rows[3]["state"] == "running" and rows[3]["took_s"] == 8
        assert DA.waited_for_turn(pipeline.STEPS, trail["trail"]) == 78
        # Nothing waited: a single device's deploy, its first step noted as its hold began.
        alone = _trail(("netbox_query", 1000), ("template_render", 1003))
        assert DA.waited_for_turn(pipeline.STEPS, alone["trail"]) == 0
        assert DA.stepper(pipeline.STEPS, alone, now=1004.0, starts=True)[0]["took_s"] == 3

    def test_the_batch_card_says_the_wait_apart(self):
        from modules import deploy_job
        from modules.nsot import device_ops
        done = {"took_s": 5.2, "trail": _trail((device_ops.WAITING, 1000),
                                               ("netbox_query", 1078))["trail"]}
        assert deploy_job._took(done) == "5.2 s, after 78 s waiting its turn"
        assert deploy_job._took({"took_s": 3, "trail": []}) == "3 s"

    def test_a_step_noted_as_it_starts_is_never_its_own_last_done(self):
        """C741: an operation noting each step as it BEGINS (the deploy, `starts`) notes the
        running step itself; the card said "Verify ... (last done: verify)"."""
        from modules import pipeline
        from modules import run_stepper as RS
        rows = DA.stepper(pipeline.STEPS, _trail(("netbox_query", 1001), ("template_render", 1002),
                                                 ("ci_gate", 1003), ("pre_snapshot", 1004),
                                                 ("config_diff", 1009), ("deploy", 1010),
                                                 ("post_snapshot", 1014), ("verify", 1020)),
                          now=1050.0, starts=True)
        assert rows[7]["state"] == "running" and rows[7]["last"] == ""
        note = RS.from_stepper(rows)[7]["note"]
        assert note.startswith("waits on ") and "last done" not in note
        # Noted as it ENDS (a rotation), the finished part is said, in words.
        rows = DA.stepper(RO.STEPS, _trail(("preflight", 1002), ("confirmation", 1004),
                                           ("generate", 1005), ("stage", 1005.5),
                                           ("invalidate_redaction_cache", 1006),
                                           ("original_session", 1010)), now=1012.0)
        assert RS.from_stepper(rows)[2]["note"].endswith("(last done: original session)")

    def test_a_quick_verify_says_it_reads_back_never_settle_windows(self):
        """The operator, 2026-10-08: the words match the verify chosen. A program of management
        lines only is QUICK, noted `verify_quick` by the pipeline (one classifier,
        `verify_scope.classify`), and the running step says what it does."""
        from modules import pipeline
        rows = DA.stepper(pipeline.STEPS, _trail(("netbox_query", 1001), ("template_render", 1002),
                                                 ("ci_gate", 1003), ("pre_snapshot", 1004),
                                                 ("config_diff", 1009), ("deploy", 1010),
                                                 ("post_snapshot", 1014), ("verify_quick", 1020)),
                          now=1050.0, starts=True)
        assert rows[7]["state"] == "running" and rows[7]["key"] == "verify"
        assert "read back" in rows[7]["waits"] and "settle window is waited" in rows[7]["waits"]
        assert "BGP" not in rows[7]["waits"]

    def test_the_pipeline_notes_the_verify_its_programs_get(self):
        from types import SimpleNamespace as NS

        from modules import pipeline
        quick = NS(rendered_commands={"192.0.2.12": ["ip ssh source-interface Loopback0",
                                                     "ip tftp source-interface Loopback0"]})
        full = NS(rendered_commands={"192.0.2.12": ["router ospf 1", " network 192.0.2.0 0.0.0.255 area 0"]})
        assert pipeline._verify_note(quick) == "verify_quick"
        assert pipeline._verify_note(full) == "verify"
        assert "read back" in pipeline.stage_doing("verify_quick")
        assert "settle window" in pipeline.stage_doing("verify")

    def test_the_last_stage_done_leaves_nothing_running(self):
        rows = DA.stepper(RO.STEPS, _trail(("commit", 1030), ("device_startup_config", 1080)),
                          now=1081.0)
        assert [r["state"] for r in rows] == ["done"] * 6


def _job_cards() -> dict:
    """{op: template text} for every card waiting on a job-card route: the device page's
    `device_v2.<op>_job_card`, or an operation blueprint's own `<op>_v2.job_card` (Adopt's).
    Premise corrected (C3601's adopt slice, 94443c71): a page that only loads the card (the
    Devices page's Adopt placeholder) names the route too, so every template naming it is
    kept, in a sorted order, the card's own among them; one kept by `os.listdir`'s order alone
    was the page or the card by the folder's order."""
    out = {}
    for name in sorted(os.listdir(TEMPLATES)):
        text = open(os.path.join(TEMPLATES, name), encoding="utf-8").read()
        for dev, own in re.findall(r"url_for\('(?:device_v2\.(\w+)_job_card|(\w+)_v2\.job_card)'",
                                   text):
            out[dev or own] = out.get(dev or own, "") + text
    return out


class TestEveryJobCard:
    def test_every_job_card_declares_its_steps_or_why_it_draws_none(self):
        cards = _job_cards()
        assert {"capture", "rotate"} <= set(cards), sorted(cards)
        assert set(cards) == set(DA.JOB_STEPPERS)
        for op, ref in DA.JOB_STEPPERS.items():
            if isinstance(ref, str):
                assert len(ref.split()) >= 8, (op, "a reason, said")
                continue
            import importlib
            mod = importlib.import_module(ref[0])
            assert getattr(mod, ref[1]), op
            assert "run_stepper(" in cards[op], f"{op}'s running card draws no stepper"

    def test_rotates_running_card_draws_the_stepper_from_the_hold(self, rot, monkeypatch):  # noqa: F811
        from modules.nsot import capture_job
        monkeypatch.setattr(capture_job, "get", lambda job: {"state": "running", "elapsed_s": 4})
        device_ops.acquire("Lab", "r2", "rotate", "person@example.invalid")
        try:
            for n in ("preflight", "confirmation", "generate", "stage",
                      "invalidate_redaction_cache", "original_session"):
                device_ops.note(n)
            from tests.test_invalidation_map import _wrote
            kept = _wrote()
            html = rot["client"].get("/v2/device/r2/rotate/job/x").get_data(as_text=True)
            assert _wrote() == kept, "drawing the job's card wrote the store or started a job"
        finally:
            device_ops.release("Lab", "r2")
        # THE stepper (2026-10-12; tests/test_one_stepper.py), drawn as rotate's stages
        # (C3163): the stage it is on, its steps one level down.
        assert "data-run-stepper" in html
        stage = re.search(r'<li class="run-stage run-stage-running" data-stage="([\w-]+)"[^>]*'
                          r'aria-current="step"[^>]*>(.*?)</li>\s*<li class="run-stage ',
                          html, re.S)
        assert stage and stage.group(1) == "rotating", html[:3000]
        assert 'data-run-since="' in stage.group(2), "its time, kept current by the page"
        current = re.search(r'<li class="run-step run-step-running" data-step="(\w+)"[^>]*>'
                            r'(.*?)</li>', stage.group(2), re.S)
        assert current and current.group(1) == "send"
        assert "waits on a held session to the device" in current.group(2)
        # C741: the finished part in words, never its code name.
        assert "last done: original session" in current.group(2)
        assert "original_session" not in current.group(2)
        assert html.count("run-step run-step-done") == 2
        assert 'nmas:device_progress from:body' in html

    def test_every_declared_stage_table_holds_each_of_its_steps_once(self):
        """C3163: an operation that declares its stages (`device_actions.job_stages`) puts
        each of its declared steps under exactly one stage and names no step it lacks, so a
        step added later is never drawn under a stage that does not fit it unseen."""
        import importlib
        staged = 0
        for op, ref in DA.JOB_STEPPERS.items():
            declared = DA.job_stages(op)
            if not declared:
                continue
            staged += 1
            steps = [s[0] for s in getattr(importlib.import_module(ref[0]), ref[1])]
            self._each_once(op, declared, steps)
        assert staged >= 6, ("reload, rotate, deploy, restore, restore intent and adopt declare "
                             "their stages")

    @staticmethod
    def _each_once(op, declared, steps):
        under = [k for _key, _name, keys in declared for k in keys]
        assert sorted(under) == sorted(steps), (op, under, steps)
        assert len({key for key, _n, _k in declared}) == len(declared), op

    def test_a_page_s_own_run_and_a_result_declare_theirs_too(self):
        """C3163: a console survey, a kick-start, a console onboarding, the controller app
        deploy, Retire, Verify and Mercury's own update: each step of each under exactly one stage, in at most five."""
        import importlib

        from modules import update_op
        from modules.nsot import onboard, retire
        seen = []
        for op, (mod, _stages, steps) in DA.PAGE_STAGES.items():
            names = [s[0] for s in getattr(importlib.import_module(mod), steps)]
            self._each_once(op, DA.job_stages(op), names)
            seen.append((op, DA.job_stages(op)))
        self._each_once("retire", retire.STAGES, retire.STEPS)
        self._each_once("verify", onboard.PHASE_TWO_STAGES, onboard.PHASE_TWO_STEPS)
        self._each_once("update", update_op.STAGES, [k for k, _w in update_op.STEPS])
        seen += [("retire", retire.STAGES), ("verify", onboard.PHASE_TWO_STAGES),
                 ("update", update_op.STAGES)]
        assert [op for op, _s in seen] == ["console_survey", "console_kickstart",
                                           "console_onboard", "controller_deploy", "retire",
                                           "verify", "update"]
        assert all(3 <= len(s) <= RS.STAGES_FROM for _op, s in seen)

    def test_a_running_step_s_own_words_survive_a_second_pass(self):
        """A page that hands its template rows already in the card's shape (a console run's)
        keeps what its running step waits on: `one_run` passes them through again."""
        once = RS.from_stepper([{"key": "wake", "words": "Wake", "state": "running",
                                 "waits": "one carriage return", "since": "", "last": ""}])
        assert once[0]["note"] == "waits on one carriage return"
        assert RS.from_stepper(once)[0]["note"] == "waits on one carriage return"


class TestARunOverManyDevicesDrawsStages:
    """C3163's rest: a batch apply's, a rollout's and the scheduled rotation's rows drew each
    device's eleven steps across; each row is its operation's stages, its steps one level
    down."""

    NOTED = (("netbox_query", 1001), ("template_render", 1002), ("ci_gate", 1003),
             ("pre_snapshot", 1004), ("config_diff", 1009), ("deploy", 1010),
             ("post_snapshot", 1014), ("verify", 1020))

    def _row(self, outcome="", now=1050.0, noted=NOTED):
        from modules import pipeline
        steps = RS.from_stepper(DA.stepper(pipeline.STEPS, _trail(*noted), now=now, starts=True))
        if outcome:
            steps = RS.finished(steps, outcome, partial_at="verify")
        row = RS.row("edge1", {"": "running"}.get(outcome, outcome), steps)
        (out,) = RS.card([row], label="Applying", declared=pipeline.STAGES)["rows"]
        return out

    def test_a_running_row_is_five_stages_and_names_the_step_it_is_at(self):
        row = self._row()
        assert [(s["words"], s["state"], s["took_s"]) for s in row["steps"]][:3] == [
            ("Planned", "done", 3), ("Checked", "done", 6), ("Sending", "done", 4)], row["steps"]
        at, last = row["steps"][3:]
        assert (at["words"], at["state"]) == ("Verifying", "running")
        # From where the stage began (the read after, 1014), never its running step's start.
        assert (at["since"], at["took_s"]) == ("1970-01-01T00:16:54Z", 36)
        assert at["note"].startswith("Verify: waits on each protocol's settle window")
        assert (last["words"], last["state"], last["took_s"]) == ("Done", "waiting", None)
        assert len(row["every"]) == 11, "its own steps, one level down"

    @pytest.mark.parametrize("outcome,states", [
        ("done", ["done"] * 5),
        ("partial", ["done", "done", "done", "partial", "done"]),
        ("failed", ["done", "done", "done", "failed", "not_reached"])])
    def test_an_ended_row_is_never_greener_than_its_steps(self, outcome, states):
        row = self._row(outcome)
        assert [s["state"] for s in row["steps"]] == states
        said = [s["note"] for s in row["steps"] if s["state"] in ("partial", "failed")]
        # The step it stopped at; what that step was waiting on is not why it stopped.
        assert said == ([] if outcome == "done" else ["Verify"]), said
        assert not [s for s in row["every"] if "waits on" in s["note"]], row["every"]

    def test_a_short_run_and_an_undeclared_one_keep_their_steps(self):
        from modules import pipeline
        five = [RS.step(f"s{i}", f"Step {i}", "waiting") for i in range(5)]
        (row,) = RS.card([RS.row("edge1", "waiting", five)], label="x",
                         declared=pipeline.STAGES)["rows"]
        assert row["steps"] == five and "every" not in row
        (row,) = RS.card([RS.row("edge1", "waiting", five * 2)], label="x")["rows"]
        assert row["steps"] == five * 2 and "every" not in row

    def test_the_row_draws_its_stages_and_its_steps_under_them(self):
        import app as A
        from modules import pipeline
        rows = [RS.row(n, "running", RS.from_stepper(DA.stepper(
            pipeline.STEPS, _trail(*self.NOTED), now=1050.0, starts=True)))
            for n in ("edge1", "edge2")]
        card = RS.card(rows, label="Applying 2 devices", key="apply-j", declared=pipeline.STAGES)
        with A.app.test_request_context("/"):
            html = A.app.jinja_env.from_string(
                '{% from "v2/_run_stepper.html" import run_stepper %}{{ run_stepper(c) }}'
            ).render(c=card)
        across, under = html.split('<details class="run-every"', 1)
        assert re.findall(r'class="run-step run-step-(\w+)" data-step="(\w+)"', across) == [
            ("done", "planned"), ("done", "checked"), ("done", "sending"),
            ("running", "verifying"), ("waiting", "done")]
        assert 'data-keep="apply-j-every-edge1"' in under
        assert '<strong>Read before</strong> (<span class="run-state">done</span>)' in under
        assert html.count('data-step="verify"') == 2, "once a device, one level down"



from tests.test_device_rotate_v2 import rot  # noqa: E402,F401 (the fixture, and its lab)
from tests.test_persist_screen import lab  # noqa: E402,F401


class TestAStageBeginsWhenItsFirstStepDid:
    """C4597 (CI run 2815): a finished stage's start was rebuilt from the next step's
    whole-second stamp less its rounded duration, so a step begun in a second's last moments
    was drawn a second late. The stepper records each finished step's own start, from the
    trail, and the stage time reads it."""

    def test_a_step_begun_late_in_a_second_keeps_its_second(self):
        steps = (("one", "One", "", ("a",)), ("two", "Two", "", ("b",)),
                 ("three", "Three", "", ("c",)))
        rows = DA.stepper(steps, {"trail": [["a", 1_797_799_303.995],
                                            ["b", 1_797_799_304.0003]]},
                          now=1_797_799_310.0)
        assert [r["state"] for r in rows] == ["done", "done", "running"]
        assert rows[0]["began"] == "2026-12-20T20:41:43Z" == DA._iso(1_797_799_303.995)
        timed = RS._timed(rows, 1_797_799_310.0)
        assert RS._epoch(timed[0]["began"]) == 1_797_799_303
        assert timed[1]["at"] == rows[2]["since"]

    def test_the_card_s_own_path_keeps_the_second_too(self):
        """C4678 (CI run 3014): the card reaches `_timed` through `single` and `from_stepper`,
        which dropped each step's `began`, so the stage was rebuilt a second late again."""
        steps = (("one", "One", "", ("a",)), ("two", "Two", "", ("b",)),
                 ("three", "Three", "", ("c",)))
        rows = DA.stepper(steps, {"trail": [["a", 1_797_799_303.995],
                                            ["b", 1_797_799_304.0003]]},
                          now=1_797_799_310.0)
        assert [s.get("began") for s in RS.from_stepper(rows)][:2] == \
            [r["began"] for r in rows[:2]]
        model = RS.single(rows, "r2", "Progress", now=1_797_799_310.0)
        (row,) = model["rows"]
        assert RS._epoch(row["steps"][0]["began"]) == 1_797_799_303, row["steps"][0]

    def test_a_step_without_its_start_is_timed_back_from_the_next(self):
        rows = [{"key": "one", "words": "One", "state": "done", "took_s": 4},
                {"key": "two", "words": "Two", "state": "running",
                 "since": "2026-12-20T20:41:44Z"}]
        timed = RS._timed(rows, 1_797_799_310.0)
        assert timed[0]["began"] == "2026-12-20T20:41:40Z"
