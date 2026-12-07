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

from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)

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


class TestThePreview:
    def test_the_preview_prints_the_module_s_own_answer(self, lab, monkeypatch,  # noqa: F811
                                                        capsys):
        """The preview prints `restore_intent.plan`'s real answer (r2's real configuration and
        committed intent, the device faked as tests/test_restore_intent.py fakes it): every
        check, the difference's counts and masked lines, the steps, the fingerprint; a first
        host run raised on the difference's counts (2026-12-06)."""
        from modules.nsot import restore_intent as RI
        from tests.test_restore_run import _with
        from tests.test_restore_intent import (ARCHIVE_ON, BRIEF_XE, FS_XE, PING, SERVER,
                                               _device)

        class Conn:
            def send_command(self, cmd, **kw):
                return {"show running-config": _with(lab["captured"], "ip host gone 192.0.2.99"),
                        "show file systems": FS_XE, "show archive": ARCHIVE_ON,
                        "show ip interface brief": BRIEF_XE, f"ping {SERVER}": PING}[cmd]

        monkeypatch.setattr("modules.connection.with_temp_connection",
                            lambda dev, func: func(Conn()))
        monkeypatch.setattr("modules.commands._usable_prompt", lambda conn: None)
        monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [_device(lab)])
        monkeypatch.setattr("modules.nsot.features.dhcp.ztp_server", lambda: SERVER)
        j = RI.plan("Lab", "r2")
        assert j["ok"], j
        monkeypatch.setattr(RI, "plan", lambda ln, host: j)
        assert H.main(["--list", "Lab", "--device", "r2"]) == 0
        out = capsys.readouterr().out
        assert f"fingerprint {j['fingerprint']}" in out
        assert all(g["name"] in out for g in j["gates"])
        assert f"{j['difference']['removes']} line(s) removed" in out
        assert all(s in out for s in j["steps"])
        assert f"--apply --confirm {j['fingerprint']}" in out

    def test_the_preview_names_what_the_file_keeps(self, capsys):
        """C4478: what the file keeps as the device holds it is named, as the page's What
        changes names it (the switch's preview after C4478 grew 27 lines and named none)."""
        j = {"ok": True, "host": "s1", "platform": "ios", "list": "Lab", "fingerprint": "f" * 16,
             "file_name": "flash:mercury-intent-ffff.cfg", "timed": True, "gates": [], "steps": ["read"], "difference": {
                 "state": "pass", "removes": 0, "adds": 0, "reordered": 0,
                 "printed_left_out": 0, "file_lines": 9, "lines": [],
                 "kept": ["banner exec", "banner login"]}}
        H.show_preview(j)
        assert "Kept as s1 holds them: banner exec, banner login" in capsys.readouterr().out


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
