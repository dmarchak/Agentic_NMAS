"""C2613: `scripts/nmas-no-change-windows` sets the installation's `no_change_windows` only
through `settings_schema.write_settings()`, and only over the value it was told to expect;
`scripts/host-steps/c2613-no-change-windows.sh` sets the one UTC value that holds the backup's
window in both seasons.

1. `show` prints the windows set, `[]` with none.
2. `set` refuses, writing nothing, when the windows set now are not the expected ones, naming
   both; when no actor is named; when the schema refuses the new windows.
3. `set` over the expected value writes it and reads it back; set again, it writes nothing.
4. The host step's OLD and NEW are in the tool's own form, so its plain compare holds, and NEW
   holds every minute the guards' backup window holds (nmas-tier2-probe's), in both seasons,
   ending at its end: 08:30 to 10:30 UTC for 02:30 to 03:30 America/Denver.
"""

import calendar
import importlib.util
import json
import os
import re
from importlib.machinery import SourceFileLoader

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "scripts", "nmas-no-change-windows")
STEP = os.path.join(ROOT, "scripts", "host-steps", "c2613-no-change-windows.sh")
PROBE = os.path.join(ROOT, "scripts", "nmas-tier2-probe")


def _load(path, name):
    loader = SourceFileLoader(name, path)
    spec = importlib.util.spec_from_file_location(name, path, loader=loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


@pytest.fixture
def tool(monkeypatch):
    from modules import settings_schema
    store = {}
    monkeypatch.setattr(settings_schema, "load_user_settings", lambda: dict(store))
    monkeypatch.setattr(settings_schema, "save_user_settings",
                        lambda s: (store.clear(), store.update(s)))
    mod = _load(TOOL, "nmas_no_change_windows")
    mod.store = store
    return mod


def _step_value(name):
    text = open(STEP, encoding="utf-8").read()
    m = re.search(r"^" + name + r"='(.*)'$", text, re.M)
    assert m, name
    return m.group(1).replace("'\"'\"'", "'")


OLD = [{"start": "08:30", "end": "09:10", "reason": "a nightly backup"}]
NEW = [{"start": "08:30", "end": "10:30", "reason": "a nightly backup, both seasons"}]


class TestTheTool:
    def test_show_prints_none_as_an_empty_list(self, tool, capsys):
        assert tool.main(["show"]) == 0
        assert capsys.readouterr().out.strip() == "[]"

    def test_a_value_other_than_the_expected_one_is_refused_naming_both(self, tool, capsys):
        tool.store["no_change_windows"] = NEW
        rc = tool.main(["set", "--expect", json.dumps([]), "--to", json.dumps(OLD),
                        "--actor", "op@example.invalid"])
        out = capsys.readouterr().out
        assert rc == 1 and "REFUSED" in out and "set now" in out and "expected []" in out, out
        assert tool.store["no_change_windows"] == NEW, "nothing written"

    def test_no_actor_is_refused(self, tool, capsys):
        rc = tool.main(["set", "--expect", "[]", "--to", json.dumps(NEW)])
        assert rc == 1 and "no --actor" in capsys.readouterr().out
        assert "no_change_windows" not in tool.store

    def test_a_window_the_schema_refuses_is_refused(self, tool, capsys):
        bad = [{"start": "8:30", "end": "10:30"}]
        rc = tool.main(["set", "--expect", "[]", "--to", json.dumps(bad),
                        "--actor", "op@example.invalid"])
        assert rc == 1 and "write_settings refused" in capsys.readouterr().out
        assert "no_change_windows" not in tool.store

    def test_the_expected_value_is_replaced_and_read_back_then_left(self, tool, capsys):
        tool.store["no_change_windows"] = OLD
        args = ["set", "--expect", json.dumps(OLD), "--to", json.dumps(NEW),
                "--actor", "op@example.invalid"]
        assert tool.main(args) == 0
        out = capsys.readouterr().out
        assert "before: " + json.dumps(OLD, sort_keys=True) in out
        assert "after: " + json.dumps(NEW, sort_keys=True) in out and "read back" in out
        assert tool.store["no_change_windows"] == NEW
        assert tool.main(args) == 0 and "already set" in capsys.readouterr().out


class TestTheHostStepsValue:
    def test_old_and_new_are_in_the_tools_own_form(self):
        for name in ("OLD", "NEW"):
            raw = _step_value(name)
            assert raw == json.dumps(json.loads(raw), sort_keys=True), name

    def test_new_holds_the_guards_window_in_both_seasons_and_ends_at_its_end(self):
        from modules import change_windows
        probe = _load(PROBE, "tier2probe_for_windows")
        (window,) = json.loads(_step_value("NEW"))
        for day in ((2026, 10, 30), (2026, 11, 6)):          # MDT, MST
            midnight = calendar.timegm(day + (0, 0, 0, 0, 0, 0))
            held = [m for m in range(24 * 60) if probe.in_backup_window(midnight + 60 * m)]
            assert held, day
            assert all(change_windows.covers(window, midnight + 60 * m) for m in held), day
        assert window == {**window, "start": "08:30", "end": "10:30"}
        assert change_windows.covers(window, calendar.timegm((2026, 11, 6, 10, 29, 0, 0, 0, 0)))
        assert not change_windows.covers(window,
                                         calendar.timegm((2026, 11, 6, 10, 30, 0, 0, 0, 0)))


# C1681: a host step holds no window of its own; it asks the installation's setting through
# `holding`, by lib.sh's `outside_no_change_windows`.
LIB = os.path.join(ROOT, "scripts", "host-steps", "lib.sh")
AT_0900 = calendar.timegm((2026, 11, 6, 9, 0, 0, 0, 0, 0))
AT_1030 = calendar.timegm((2026, 11, 6, 10, 30, 0, 0, 0, 0))


class TestHolding:
    def test_none_set_is_outside(self, tool, capsys):
        assert tool.main(["holding", "--at", str(AT_0900)]) == 0
        assert capsys.readouterr().out == "outside\n"

    def test_a_window_holding_the_instant_is_named_and_its_end_is_outside(self, tool, capsys):
        tool.store["no_change_windows"] = NEW
        assert tool.main(["holding", "--at", str(AT_0900)]) == 0
        out = capsys.readouterr().out
        assert out == ("inside the daily no-change window 2026-11-06T08:30:00Z to "
                       "2026-11-06T10:30:00Z (a nightly backup, both seasons)\n"), out
        assert tool.main(["holding", "--at", str(AT_1030)]) == 0
        assert capsys.readouterr().out == "outside\n"


def _run_lib_check(tmp_path, stub_body):
    """lib.sh's `outside_no_change_windows`, run by a step in a checkout at *tmp_path* whose
    windows tool is a stub running *stub_body*: ``(exit code, output)``."""
    import subprocess
    scripts = tmp_path / "scripts"
    (scripts / "host-steps").mkdir(parents=True)
    stub = scripts / "nmas-no-change-windows"
    stub.write_text("#!/usr/bin/env bash\n[ \"$1\" = holding ] || exit 9\n" + stub_body + "\n")
    stub.chmod(0o755)
    step = scripts / "host-steps" / "step.sh"
    step.write_text(f". '{LIB}'\nplan \"$NO_CHANGE_CHECK\"\noutside_no_change_windows\nsummary\n")
    got = subprocess.run(["bash", str(step)], capture_output=True, text=True, timeout=30,
                         stdin=subprocess.DEVNULL)
    return got.returncode, got.stdout


class TestTheHostStepsCheck:
    def test_outside_passes_beside_the_interpreters_re_run_line(self, tmp_path):
        rc, out = _run_lib_check(tmp_path, "echo 'flask-app runs /x/python: re-running' >&2\n"
                                           "echo outside")
        assert rc == 0 and "PASS  outside every no-change window" in out, out

    def test_a_window_holding_stops_the_step_naming_it(self, tmp_path):
        rc, out = _run_lib_check(tmp_path, "echo 'inside the daily no-change window "
                                           "2026-11-06T08:30:00Z to 2026-11-06T10:30:00Z'")
        assert rc == 1 and "FAIL  outside every no-change window" in out, out
        assert "inside the daily no-change window" in out, out

    def test_a_read_that_fails_is_not_outside(self, tmp_path):
        rc, out = _run_lib_check(tmp_path, "echo 'Traceback: settings unreadable' >&2; exit 1")
        assert rc == 1 and "FAIL  outside every no-change window" in out, out

    def test_no_product_file_or_host_step_decides_on_a_clock_of_its_own(self):
        """The scan that refuses a hardcoded window (C1681): a clock read deciding a fixed
        window, in the shapes every hardcoded guard has had (a host step's `echo inside` on a
        zone's or UTC's hour, a probe's `in_backup_window`), in no product file or host step.
        The lab's probes and nmas-deploy's fast lane still hold one, C1681's rest."""
        import subprocess
        own = re.compile(r"echo inside|TZ=\S+ date|date -u \+%H|in_backup_window|BACKUP_WINDOW")
        scope = ("modules", "routes", "templates", "static/js", "deploy", "app.py",
                 "scripts/host-steps")
        files = subprocess.run(["git", "-C", ROOT, "ls-files", "--", *scope], check=True,
                               capture_output=True, text=True).stdout.split()
        assert len(files) >= 500 and any(f.startswith("scripts/host-steps/") for f in files)
        assert own.search("t=$(date +%s); n=$(TZ=America/Denver date -d \"@$t\" +%H%M); "
                          "[ \"$n\" -ge 230 ] && echo inside || echo outside")   # planted
        bad = []
        for f in files:
            try:
                with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
                    if own.search(fh.read()):
                        bad.append(f)
            except (UnicodeDecodeError, OSError):
                continue
        assert not bad, bad
        steps = [f for f in files if f.startswith("scripts/host-steps/") and f.endswith(".sh")]
        callers = [f for f in steps
                   if "\noutside_no_change_windows\n" in open(os.path.join(ROOT, f),
                                                              encoding="utf-8").read()]
        assert len(callers) >= 4, callers
