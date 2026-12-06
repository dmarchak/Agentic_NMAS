"""The Restore intent harness (scripts/nmas-restore-run; docs/RESTORE_OR_KEEP_DESIGN.md item 2,
C4469): lab tooling that calls THE module's preview and run on one lab device before the
screen exists. Its tests hold what the harness decides (its refusals, the window declared
before the run, the run called with the confirmed fingerprint and the harness's actor kind),
never the run's own behaviour, which tests/test_restore_run.py holds.
"""

import calendar
import importlib.util
import os
import types
from importlib.machinery import SourceFileLoader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "scripts", "nmas-restore-run")
#: A Sunday afternoon in December, far from the backup window (02:30 Denver, 09:30 UTC).
NOON = calendar.timegm((2026, 12, 6, 19, 0, 0))
#: Inside it: 03:00 Denver under MST.
BACKUP = calendar.timegm((2026, 12, 7, 10, 0, 0))


def _load():
    loader = SourceFileLoader("restorerun", PATH)
    spec = importlib.util.spec_from_file_location("restorerun", PATH, loader=loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


_MODULE = []


class _Harness:
    """The harness, loaded on its first use in a test's body, never at collection or in a
    fixture: where the script is absent each test fails in its own body (red-green reads a
    test red only so). Reads and sets go to the loaded module (monkeypatch's too)."""

    def __getattr__(self, name):
        if not _MODULE:
            _MODULE.append(_load())
        return getattr(_MODULE[0], name)

    def __setattr__(self, name, value):
        setattr(_MODULE[0] if _MODULE else self._loaded(), name, value)

    def _loaded(self):
        _MODULE.append(_load())
        return _MODULE[0]


H = _Harness()


def _args(**kw):
    base = dict(list_name="Lab", device="s1", apply=False, confirm="", actor="", out="")
    base.update(kw)
    return types.SimpleNamespace(**base)


class TestTheRefusals:
    def test_a_device_never_probed_is_refused(self):
        why = H.refusal(_args(device="s3"), NOON)
        assert why.startswith("REFUSED") and "s3" in why

    def test_apply_needs_the_fingerprint_the_actor_and_the_folder(self):
        why = H.refusal(_args(apply=True, actor="a", out="/x"), NOON)
        assert "--confirm" in why and "--actor" in why

    def test_a_run_overlapping_the_backup_window_is_refused(self):
        why = H.refusal(_args(apply=True, confirm="0" * 16, actor="a", out="/x"), BACKUP)
        assert "backup window" in why

    def test_a_run_starting_before_the_window_but_overlapping_it_is_refused(self):
        """Its whole planned length counts: 09:25 UTC is five minutes before the window
        (MST), and the run is longer."""
        before = calendar.timegm((2026, 12, 7, 9, 25, 0))
        assert H.refusal(_args(), before) == ""
        why = H.refusal(_args(apply=True, confirm="0" * 16, actor="a", out="/x"), before)
        assert "backup window" in why

    def test_a_preview_or_a_run_outside_it_passes(self):
        assert H.refusal(_args(), NOON) == ""
        assert H.refusal(_args(apply=True, confirm="0" * 16, actor="a", out="/x"), NOON) == ""

    def test_the_window_covers_the_timer_its_settle_and_watch(self):
        from modules.heal.bounce import SETTLE_BOUND_S, WATCH_PAST_S
        from modules.nsot.restore_intent import TIMER_MINUTES
        assert H.run_seconds() > TIMER_MINUTES * 60 + SETTLE_BOUND_S + WATCH_PAST_S


class TestTheRun:
    def _main(self, monkeypatch, tmp_path, window):
        calls = []
        monkeypatch.setattr(H, "CLOCK", lambda: NOON)
        monkeypatch.setattr(H, "declare_window",
                            lambda args, now: calls.append(("window", now)) or window)

        def apply(list_name, host, confirmed, actor, **kw):
            calls.append(("apply", list_name, host, confirmed, actor, kw))
            return {"ok": True, "result": "restored", "words": "s1 is at intent",
                    "receipt": {"id": "r1", "written": True}, "golden": {}, "files": []}

        monkeypatch.setattr("modules.nsot.restore_intent.apply", apply)
        code = H.main(["--list", "Lab", "--device", "s1", "--apply", "--confirm", "f" * 16,
                       "--actor", "the agent", "--out", str(tmp_path)])
        return code, calls

    def test_the_window_is_declared_before_the_run_with_the_confirmed_fingerprint(
            self, monkeypatch, tmp_path):
        code, calls = self._main(monkeypatch, tmp_path, {"ok": True})
        assert code == 0
        assert [c[0] for c in calls] == ["window", "apply"]
        assert calls[1][1:5] == ("Lab", "s1", "f" * 16, "the agent")
        # No verified person pressed it: the receipt says the harness's kind.
        assert calls[1][5] == {"actor_kind": "service"}
        assert len(list(tmp_path.iterdir())) == 1

    def test_a_window_not_recorded_runs_nothing(self, monkeypatch, tmp_path):
        code, calls = self._main(monkeypatch, tmp_path, {"ok": False, "error": "disk full"})
        assert code == 1 and [c[0] for c in calls] == ["window"]
