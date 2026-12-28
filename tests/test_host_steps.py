"""Host steps have a KIND and are checked where the tool can check them (the
operator, 2026-09-30, after a580660: its step installed a file that exists only
AFTER the update, and the Update page demanded it be said done BEFORE; and the
ticked "Done" box never reached the request).

`Host-Step:` is done before the update and holds it; `Host-Step-After:` never
holds it and is a Needs attention row until done. `[<check>]` names the tool's
own check, so "done" is measured (a symlink's target, a service's restart)
instead of claimed.
"""
import json
import re
import subprocess
from pathlib import Path

import pytest

from tests.test_update_button import _plan_kw, _updater, _value

ROOT = Path(__file__).resolve().parent.parent
BODY = ("change\n\nHost-Step: install python3-foo\n"
        "Host-Step-After: [topology-renderer] install the renderer as a symlink and restart it\n"
        "Host-Step-After: tell the team\nHost-Step-None: a comment\n")


@pytest.fixture
def store(tmp_path, monkeypatch):
    from modules import host_steps
    monkeypatch.setattr(host_steps, "DONE", str(tmp_path / "done.jsonl"))
    return tmp_path


def _untouched():
    """What drawing Update or its preview must leave as it was: the steps recorded done or
    declined (`host_steps.DONE`, by its bytes) and test_update_button's `_left` (the update
    requests waiting, the wait in force, the app-pushed reader's record)."""
    import os

    from modules import host_steps
    from tests.test_update_button import _left
    path = host_steps.DONE
    return (open(path, "rb").read() if os.path.exists(path) else None), _left()


class TestTheTrailers:
    def test_each_kind_and_check_is_read(self):
        from modules import host_steps
        assert host_steps.parse(BODY) == [
            {"when": "before", "check": "", "step": "install python3-foo"},
            {"when": "after", "check": "topology-renderer",
             "step": "install the renderer as a symlink and restart it"},
            {"when": "after", "check": "", "step": "tell the team"}]

    def test_the_root_updater_never_sees_an_after_step(self):
        """So an AFTER step needs no re-install of the updater to work."""
        assert [s.strip() for s in _updater().HOST_STEP.findall(BODY)] == ["install python3-foo"]

    def test_the_terminal_deploy_reads_both_kinds(self):
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("nmas_deploy_hs", str(ROOT / "scripts" / "nmas-deploy"))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(mod)
        got = mod.HOST_STEP.findall(BODY)
        assert [(bool(a), c, s) for a, c, s in got] == [
            (False, "", "install python3-foo"),
            (True, "topology-renderer", "install the renderer as a symlink and restart it"),
            (True, "", "tell the team")]


class TestTheRetiredTopologyRendererCheck:
    """7.8: the renderer's removal step is done when neither its link nor its unit file is
    installed; a link left dangling (its source gone with the release) is still installed."""

    def test_both_installed_names_both(self, tmp_path):
        from modules import host_steps
        link, unit = tmp_path / "nmas-topology.py", tmp_path / "nmas-topology.service"
        link.symlink_to(tmp_path / "gone-with-the-release.py")
        unit.write_text("[Service]\n")
        got = host_steps.check_topology_renderer_gone(str(tmp_path), str(link), str(unit))
        assert got["state"] == "not_done"
        assert str(link) in got["detail"] and str(unit) in got["detail"]

    def test_the_unit_alone_left_is_not_done(self, tmp_path):
        from modules import host_steps
        link, unit = tmp_path / "nmas-topology.py", tmp_path / "nmas-topology.service"
        unit.write_text("[Service]\n")
        got = host_steps.check_topology_renderer_gone(str(tmp_path), str(link), str(unit))
        assert got["state"] == "not_done" and got["detail"].startswith(f"{unit} is still")

    def test_both_gone_is_done(self, tmp_path):
        from modules import host_steps
        got = host_steps.check_topology_renderer_gone(
            str(tmp_path), str(tmp_path / "nmas-topology.py"),
            str(tmp_path / "nmas-topology.service"))
        assert got["state"] == "done"

    def test_it_is_the_check_the_step_names(self):
        from modules import host_steps
        assert host_steps.CHECKS["topology-renderer-gone"] is \
            host_steps.check_topology_renderer_gone
        assert (ROOT / "scripts" / "host-steps" / "topology-service-removal.sh").is_file()

    def test_an_unnamed_check_is_not_checkable_and_a_raising_one_unknown(self, monkeypatch):
        from modules import host_steps
        assert host_steps.check({"check": ""})["state"] == "not_checkable"
        assert "no check named" in host_steps.check({"check": "nosuch"})["detail"]
        monkeypatch.setitem(host_steps.CHECKS, "boom", lambda root: 1 / 0)
        assert host_steps.check({"check": "boom"})["state"] == "unknown"


class TestTheBeforeGate:
    def _s(self, state, sha="c" * 40):
        return {"sha": sha, "step": "do it", "check_state": state, "check_detail": "found X"}

    def test_a_step_checked_done_needs_no_tick(self):
        from modules.update_op import step_gate
        assert step_gate([self._s("done")], []) == ("", ["c" * 40])

    def test_a_step_checked_not_done_refuses_whatever_was_ticked(self):
        from modules.update_op import step_gate
        bad, ack = step_gate([self._s("not_done")], ["c" * 40])
        assert "not done yet, as checked" in bad and "found X" in bad and ack == []

    def test_an_unchecked_step_needs_its_tick_and_says_so(self):
        from modules.update_op import step_gate
        bad, _ = step_gate([self._s("not_checkable")], [])
        assert "has not been ticked as done" in bad
        assert step_gate([self._s("not_checkable")], ["c" * 40]) == ("", ["c" * 40])

    def test_the_preview_draws_each_kind(self, store, monkeypatch):
        import app as A
        from modules import host_steps, update_op
        monkeypatch.setitem(host_steps.CHECKS, "ok-check", lambda root: {"state": "done", "detail": "read fine"})
        v = _value(commits=[{"sha": s * 40, "subject": s, "author": "t", "at": "2026-09-30T10:00:00Z"}
                            for s in "bcde"],
                   host_steps=[{"sha": "c" * 40, "step": "checked one", "check": "ok-check", "when": "before"},
                               {"sha": "d" * 40, "step": "ticked one", "check": "", "when": "before"}],
                   after_steps=[{"sha": "e" * 40, "step": "after one", "check": "", "when": "after"}])
        real = update_op.plan
        monkeypatch.setattr(update_op, "plan", lambda **kw: real(**_plan_kw(value=v)))
        kept = _untouched()
        html = A.app.test_client().get("/v2/update/panel").get_data(as_text=True)
        assert _untouched() == kept, "drawing the preview recorded a step or requested an update"
        assert "Before the update" in html and "After the update" in html
        assert 'data-host-step="d' in html and 'data-host-step="c' not in html
        assert "checked: read fine" in html and "never hold the update back" in html


def _log(*commits):
    return "".join(f"{sha}\x1f{body}\x1e" for sha, body in commits)


class TestWhatTheRunningReleaseOwes:
    def test_after_steps_owed_until_checked_or_said_done(self, store, monkeypatch):
        from modules import host_steps
        monkeypatch.setitem(host_steps.CHECKS, "topology-renderer",
                            lambda root: {"state": "not_done", "detail": "absent"})
        text = _log(("a" * 40, BODY))
        got = host_steps.owed("a" * 40, log_text=text)
        assert got["ok"] and [s["step"] for s in got["steps"]] == [
            "install the renderer as a symlink and restart it", "tell the team"]
        assert host_steps.record_done("a" * 40, "tell the team", "p@example.invalid")["ok"]
        said = host_steps.owed("a" * 40, log_text=text)["said_done"]
        assert [(d["step"], d["by"]) for d in said] == [("tell the team", "p@example.invalid")]
        monkeypatch.setitem(host_steps.CHECKS, "topology-renderer",
                            lambda root: {"state": "done", "detail": "ok"})
        got = host_steps.owed("a" * 40, log_text=text)
        assert got["steps"] == []
        # C795: a step its check reads done stays visible, with what the check read.
        (c,) = got["checked_done"]
        assert (c["step"], c["check"], c["check_state"], c["check_detail"]) == (
            "install the renderer as a symlink and restart it", "topology-renderer", "done", "ok")

    def test_the_update_page_draws_each_checked_step_with_its_answer(self, store, monkeypatch):
        """C795 (the operator, 2026-10-15): tonight's [trap-label] and [severity-label] read done
        and so appeared nowhere on the Update page."""
        import app as A
        from modules import host_steps
        from routes import health
        monkeypatch.setattr(health, "_COMMIT", "7" * 40)
        # The check's own words, from its own builder: the instant written (C3290).
        detail = host_steps._labelled({"state": "found", "at": 1792036920}, "trap",
                                      "none")["detail"]
        assert detail == "Loki's first trap arrived 2026-10-15T04:02:00Z", detail
        monkeypatch.setitem(host_steps.CHECKS, "trap-label", lambda root: {
            "state": "done", "detail": detail})
        text = _log(("7" * 40, "IBN 7\n\nHost-Step-After: [trap-label] a link flap sends the trap\n"))
        real = host_steps.owed
        monkeypatch.setattr(host_steps, "owed", lambda running, **kw: real(running, log_text=text))
        from tests.test_local_times import zone
        # A viewer outside UTC (the host's zone, none kept): on a runner in UTC the clock
        # itself says "04:02 UTC" (CI #2669), which is the viewer's zone there, not Python's.
        kept = _untouched()
        with zone("America/Denver"):
            html = A.app.test_client().get("/v2/update").get_data(as_text=True)
        assert _untouched() == kept, "drawing Update recorded a step or requested an update"
        card = html.split('id="update-checked-done"')[1].split("</section>")[0]
        assert "a link flap sends the trap" in card and "[trap-label]" in card
        # Said by the one clock, in the viewer's zone, its UTC on the hover (C3290).
        assert re.search(r'checked: Loki&#39;s first trap arrived <time class="clock" '
                         r'datetime="2026-10-15T04:02:00Z"[^>]*title="2026-10-15 04:02:00 UTC">',
                         card), card
        assert "04:02 UTC" not in card
        assert 'id="update-owed"' not in html, "a checked step is not also owed"

    def test_each_check_is_asked_once_a_read_however_many_steps_name_it(self, store,
                                                                        monkeypatch):
        """C4621: four steps naming the updater's check ran its install check (the installed
        updater loaded, systemd asked) four times every Needs attention pass."""
        from modules import host_steps
        asked = []
        monkeypatch.setitem(host_steps.CHECKS, "updater", lambda root: asked.append(
            "updater") or {"state": "not_done", "detail": "the copy differs"})
        monkeypatch.setitem(host_steps.CHECKS, "trap-label", lambda root: asked.append(
            "trap-label") or {"state": "done", "detail": "read fine"})
        text = _log(*[(c * 40, f"x\n\nHost-Step-After: [updater] re-install {c}\n")
                      for c in "abc"],
                    ("d" * 40, "x\n\nHost-Step-After: [trap-label] a link flap sends the trap\n"
                               "Host-Step-After: tell the team\n"))
        got = host_steps.owed("d" * 40, log_text=text)
        assert sorted(asked) == ["trap-label", "updater"], asked
        # The steps naming one check are drawn as one row (`grouped`), each carrying its answer.
        updater = [s for s in got["steps"] if s.get("check") == "updater"]
        assert updater and all((s["check_state"], s["check_detail"]) == (
            "not_done", "the copy differs") for s in updater), updater
        (team,) = [s for s in got["steps"] if s["step"] == "tell the team"]
        assert team["check_state"] == "not_checkable"
        (done,) = got["checked_done"]
        assert (done["step"], done["check_detail"]) == ("a link flap sends the trap", "read fine")

    def test_no_person_records_nothing_and_an_unreadable_record_is_said(self, store):
        from modules import host_steps
        assert not host_steps.record_done("a" * 40, "x", "")["ok"]
        (store / "done.jsonl").write_text("{not json\n")
        got = host_steps.owed("a" * 40, log_text=_log(("a" * 40, BODY)))
        assert not got["ok"] and "could not be read" in got["error"]

    def test_needs_attention_draws_each_owed_step_with_the_update_page(self, store, monkeypatch):
        from modules import attention
        from routes import health
        monkeypatch.setattr(health, "_COMMIT", "a" * 40)
        owed = {"ok": True, "steps": [{"sha": "a" * 40, "step": "tell the team", "id": "a:1",
                                       "check_state": "not_checkable", "check_detail": ""}]}
        (r,) = attention.host_steps_source(owed=owed)["rows"]
        assert r["level"] == "warning" and "tell the team" in r["what"]
        assert r["action"]["open"] == "app_update"
        # C917: its record in words, a step naming no check drawing none.
        assert r["operands"] == {"state": "nothing can check it"}
        named = dict(owed["steps"][0], check="updater", check_state="not_done",
                     check_detail="the unit is not installed")
        (r,) = attention.host_steps_source(owed={"ok": True, "steps": [named]})["rows"]
        assert r["operands"] == {"check": "updater", "state": "not done yet"}, r["operands"]
        bad = attention.host_steps_source(owed={"ok": False, "steps": [], "error": "git said no"})
        assert bad["state"] == "unreadable" and "git said no" in json.dumps(bad)


class TestTheRunningHistoryIsReadOnce:
    """C4634: a commit's history never changes, so the running release's log is asked of git
    once, and parsed once, not at every Needs attention pass."""

    @staticmethod
    def _repo(tmp_path):
        root = tmp_path / "repo"
        root.mkdir()
        git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(git[:3] + ["init", "-q"], check=True)
        subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", "before\n"], check=True)
        subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", BODY], check=True)
        sha = subprocess.run(git[:3] + ["rev-parse", "HEAD"], capture_output=True, text=True,
                             check=True).stdout.strip()
        return str(root), sha

    @staticmethod
    def _logs_asked(monkeypatch):
        real, asked = subprocess.run, []

        def counted(argv, *a, **kw):
            if "log" in argv:
                asked.append(argv[-1])
            return real(argv, *a, **kw)

        monkeypatch.setattr(subprocess, "run", counted)
        return asked

    def test_a_full_sha_s_log_is_asked_once(self, tmp_path, monkeypatch):
        from modules import host_steps
        root, sha = self._repo(tmp_path)
        asked = self._logs_asked(monkeypatch)
        first = host_steps._log(root, sha, host_steps.HISTORY)
        assert sha in first and host_steps._log(root, sha, host_steps.HISTORY) == first
        assert asked == [sha]
        # Its newest commit alone is another text, held apart (the limit is part of the key).
        one = host_steps._log(root, sha, 1)
        assert one != first and one.count("\x1e") == 1 and first.count("\x1e") == 2
        assert asked == [sha, sha]

    def test_a_ref_that_moves_or_a_failed_log_is_asked_every_time(self, tmp_path, monkeypatch):
        from modules import host_steps
        root, sha = self._repo(tmp_path)
        asked = self._logs_asked(monkeypatch)
        host_steps._log(root, "HEAD", host_steps.HISTORY)
        host_steps._log(root, "HEAD", host_steps.HISTORY)
        for _ in range(2):
            with pytest.raises(RuntimeError):
                host_steps._log(root, "f" * 40, host_steps.HISTORY)
        assert asked == ["HEAD", "HEAD", "f" * 40, "f" * 40]

    def test_what_is_owed_reads_as_from_the_text_and_each_answer_is_its_own(
            self, store, tmp_path, monkeypatch):
        from modules import host_steps
        monkeypatch.setitem(host_steps.CHECKS, "topology-renderer",
                            lambda root: {"state": "not_done", "detail": "absent"})
        root, sha = self._repo(tmp_path)
        text = host_steps._log(root, sha, host_steps.HISTORY)
        first = host_steps.owed(sha, root=root)
        assert first == host_steps.owed(sha, root=root, log_text=text)
        assert [s["step"] for s in first["steps"]] == [
            "install the renderer as a symlink and restart it", "tell the team"]
        first["steps"][0]["step"] = "planted"
        assert host_steps.owed(sha, root=root)["steps"][0]["step"] != "planted"
        assert host_steps._after_steps(text) == host_steps.steps_in(text, when="after")
        mine = host_steps._after_steps(text)
        mine[0]["step"] = "planted"
        assert host_steps._after_steps(text)[0]["step"] != "planted"


class TestSayingItIsDone:
    def test_the_route_records_only_an_owed_uncheckable_step(self, store, monkeypatch):
        import app as A
        from modules import host_steps, identity
        from routes import health
        monkeypatch.setattr(health, "_COMMIT", "a" * 40)
        monkeypatch.setattr(identity, "request_actor", lambda: "p@example.invalid")
        monkeypatch.setitem(host_steps.CHECKS, "topology-renderer",
                            lambda root: {"state": "not_done", "detail": "absent"})
        monkeypatch.setattr(host_steps, "_log", lambda root, rng, limit, run=None: _log(("a" * 40, BODY)))
        c = A.app.test_client()
        r = c.post("/update/host-step/done", data={"sha": "a" * 40, "step": "tell the team"})
        # The answer is the Update panel drawn again (C850), the step said done by its person.
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and 'id="update-said-done"' in html
        # Board E2a: who said it done, by display name (the part before the "@").
        assert "said done by p," in html and "p@example.invalid" not in html
        row = json.loads((store / "done.jsonl").read_text().splitlines()[0])
        assert row["by"] == "p@example.invalid" and row["step"] == "tell the team"
        r = c.post("/update/host-step/done", data={
            "sha": "a" * 40, "step": "install the renderer as a symlink and restart it"})
        html = r.get_data(as_text=True)
        assert r.status_code == 409 and 'id="update-step-refused"' in html
        assert "checks this step itself" in html
        r = c.post("/update/host-step/done", data={"sha": "a" * 40, "step": "invented"})
        assert r.status_code == 409 and "not one the running release owes" in r.get_data(
            as_text=True)


class TestTheBoxIsReadWhereItIsDrawn:
    def test_the_click_reads_the_boxes_from_the_preview_that_holds_them(self):
        """The confirm is an htmx post (C850): it includes the list that holds the boxes, by
        id, wherever the button sits, and each box is a field of that list."""
        import re
        html = (ROOT / "templates" / "v2" / "_update.html").read_text()
        button = re.search(r'<button\b[^>]*id="update-confirm"[^>]*>', html, re.S).group(0)
        assert 'hx-include="#update-host-steps"' in button
        preview = html[html.index('id="update-preview"'):]
        boxes = preview[:preview.index("</section>")]
        boxes = boxes[boxes.index('id="update-host-steps"'):]
        assert 'name="host_step"' in boxes[:boxes.index("</ul>")]


class TestOneStepAskedTwiceIsOneRow:
    """The operator, 2026-10-01, updating 1954ce7 -> 8bef2e1: "Still to do on the
    host" listed the SAME re-install twice, once for 4a61081 and once for
    dde8495. It is one re-install: one row naming both commits. The two
    commits' REAL trailers, read from git."""

    A, B = "4a610813d7194fc122531d6f8ad4c3129a3e8163", "dde849524de80a9f666892544bdb49dac7c022e0"

    def _text(self):
        out = subprocess.run(["git", "-C", str(ROOT), "log", "--no-walk", "--format=%H%x1f%B%x1e",
                              self.B, self.A], capture_output=True, text=True)
        if out.returncode != 0:
            pytest.skip(f"this checkout lacks the two commits: {out.stderr.strip()[:120]}")
        return out.stdout

    def test_the_updaters_re_install_is_owed_once_naming_both(self, store, monkeypatch):
        from modules import host_steps
        monkeypatch.setitem(host_steps.CHECKS, "updater",
                            lambda root: {"state": "not_done", "detail": "the copy differs"})
        steps = host_steps.owed(self.B, log_text=self._text())["steps"]
        assert len(steps) == 1, steps
        assert steps[0]["shas"] == [self.A, self.B]        # oldest first
        assert steps[0]["step"].startswith("re-install the updater's copy of scripts/nmas-deploy")

    def test_the_page_and_needs_attention_draw_one_row(self, store, monkeypatch):
        import app as A
        from modules import attention, host_steps
        from routes import health
        monkeypatch.setitem(host_steps.CHECKS, "updater",
                            lambda root: {"state": "not_done", "detail": "the copy differs"})
        text = self._text()
        monkeypatch.setattr(host_steps, "_log", lambda root, rng, limit, run=None: text)
        monkeypatch.setattr(health, "_COMMIT", self.B)
        html = A.app.test_client().get("/v2/update/panel").get_data(as_text=True)
        card = html[html.index('id="update-owed-steps"'):]
        card = card[:card.index("</ul>")]
        assert card.count("<li") == 1 and f"({self.A[:10]}, {self.B[:10]})" in card
        (r,) = attention.host_steps_source()["rows"]
        assert f"{self.A[:10]}, {self.B[:10]}" in r["what"]

    def test_saying_one_row_done_says_it_for_each_commit(self, store, monkeypatch):
        import app as A
        from modules import host_steps, identity
        from routes import health
        body = "x\n\nHost-Step-After: tell the team\n"
        text = _log(("b" * 40, body), ("a" * 40, body))
        monkeypatch.setattr(host_steps, "_log", lambda root, rng, limit, run=None: text)
        monkeypatch.setattr(health, "_COMMIT", "b" * 40)
        monkeypatch.setattr(identity, "request_actor", lambda: "p@example.invalid")
        (s,) = host_steps.owed("b" * 40)["steps"]
        r = A.app.test_client().post("/update/host-step/done",
                                     data={"sha": s["sha"], "step": "tell the team"})
        assert r.status_code == 200
        assert host_steps.owed("b" * 40)["steps"] == []
        (d,) = host_steps.owed("b" * 40)["said_done"]
        assert d["shas"] == ["a" * 40, "b" * 40]

    def test_different_steps_stay_apart(self, store):
        from modules import host_steps
        text = _log(("b" * 40, "x\n\nHost-Step-After: tell the team\n"),
                    ("a" * 40, "x\n\nHost-Step-After: tell the other team\n"))
        assert len(host_steps.owed("b" * 40, log_text=text)["steps"]) == 2
