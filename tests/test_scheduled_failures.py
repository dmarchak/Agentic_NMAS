"""`scripts/nmas-scheduled-failures` (the operator, 2026-11-05; C2552: a red weekly mutation run
went unflagged for ten days). A failed scheduled job is listed; one the register does not name
is printed as a ready row, or written with --write after the newest open row; a dispatched run
and a success are never failures. Its sources are faked (no API, no host)."""
import datetime
import importlib.machinery
import importlib.util
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def sf(tmp_path, monkeypatch):
    path = os.path.join(ROOT, "scripts", "nmas-scheduled-failures")
    loader = importlib.machinery.SourceFileLoader("nmas_scheduled_failures", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    reg = tmp_path / "OPEN_FINDINGS.md"
    reg.write_text("## C. Tooling\n\n| # | Finding | Kind | Where recorded |\n|---|---|---|---|\n"
                   "| C10 | **an old row** | **[C: x]** | x |\n"
                   "| C12 | **the newest row** | **[C: x]** | x |\n\n## Closed\n\n"
                   "| C99 | **closed** | 2026-01-01 | fixed |\n")
    monkeypatch.setattr(mod, "REGISTER", str(reg))
    return mod, reg


def _run(n, event, conclusion, day="2026-11-01"):
    return {"id": 42000 + n, "run_number": n, "event": event, "status": "completed",
            "conclusion": conclusion, "created_at": f"{day}T18:39:24Z",
            "html_url": f"https://example.invalid/<account>/runs/{n}"}


#: The moment every test runs at: the day after the fresh runs' 2026-11-04, so a fresh scheduled
#: run is within each workflow's window and only the case a test names is wrong.
NOW = datetime.datetime(2026, 11, 5, 12, 0, tzinfo=datetime.timezone.utc)


def _runs(table):
    """The listing a test names, and for a workflow it does not name a fresh scheduled success
    (within its window at `NOW`), so only what the test is about fails."""
    fresh = {"mutation-nightly.yml": [_run(90, "schedule", "success", "2026-11-04")],
             "coverage-nightly.yml": [_run(50, "schedule", "success", "2026-11-04")]}
    return lambda wf: table[wf] if wf in table else fresh.get(wf, [])


OK_HOST = "Result=success\nExecMainExitTimestamp=Wed 2026-11-04 09:00:00 UTC\n"


class TestWhatCountsAsAFailure:
    def test_the_newest_scheduled_run_failing_is_one(self, sf):
        mod, _ = sf
        got = mod.workflow_failures(_runs({"mutation-nightly.yml": [
            _run(67, "schedule", "failure"), _run(68, "schedule", "failure"),
            _run(70, "workflow_dispatch", "failure")]}))
        assert [f["key"] for f in got] == ["mutation-nightly #68"]

    def test_a_scheduled_success_and_dispatches_are_not(self, sf):
        mod, _ = sf
        got = mod.workflow_failures(_runs({"coverage-nightly.yml": [
            _run(40, "schedule", "failure"), _run(41, "schedule", "success"),
            _run(42, "workflow_dispatch", "failure")]}))
        assert got == []

    def test_a_host_unit_that_did_not_end_in_success(self, sf):
        mod, _ = sf
        texts = {"nmas-netbox-backup": "Result=exit-code\n"
                                       "ExecMainExitTimestamp=Wed 2026-11-04 09:00:00 UTC\n"}
        got = mod.host_failures(lambda unit: texts.get(unit, OK_HOST))
        assert [f["key"] for f in got] == ["nmas-netbox-backup failed 2026-11-04"]


class TestRaisedOrNot:
    def test_an_unraised_failure_is_printed_as_a_ready_row_exit_3(self, sf, capsys):
        mod, reg = sf
        before = reg.read_text()
        code = mod.main(["--no-host"], get_runs=_runs({"mutation-nightly.yml": [
            _run(68, "schedule", "failure")]}), today="2026-11-05", now=NOW)
        out = capsys.readouterr().out
        assert code == 3 and reg.read_text() == before
        assert "| C100 | **A scheduled job failed:" in out  # above every id, closed ones included and "(mutation-nightly #68)" in out

    def test_write_inserts_it_after_the_newest_open_row_exit_1(self, sf, capsys):
        mod, reg = sf
        code = mod.main(["--no-host", "--write"], get_runs=_runs({"mutation-nightly.yml": [
            _run(68, "schedule", "failure")]}), today="2026-11-05", now=NOW)
        lines = reg.read_text().splitlines()
        assert code == 1
        at = next(i for i, ln in enumerate(lines) if ln.startswith("| C12 "))
        assert lines[at + 1].startswith("| C100 | **A scheduled job failed:")
        assert "now raised as C100" in capsys.readouterr().out

    def test_the_row_names_the_run_by_its_id_never_its_url(self, sf, capsys):
        """C2896: the register is published, and a run's URL names the account."""
        mod, reg = sf
        mod.main(["--no-host", "--write"], get_runs=_runs({"mutation-nightly.yml": [
            _run(68, "schedule", "failure")]}), today="2026-11-05", now=NOW)
        written = next(ln for ln in reg.read_text().splitlines() if ln.startswith("| C100 "))
        assert "Actions run 42068" in written
        assert "http" not in written and "<account>" not in written

    def test_a_raised_failure_is_said_and_not_written_again(self, sf, capsys):
        mod, reg = sf
        reg.write_text(reg.read_text().replace("**the newest row**",
                                               "**mutation-nightly #68 failed**"))
        before = reg.read_text()
        code = mod.main(["--no-host", "--write"], get_runs=_runs({"mutation-nightly.yml": [
            _run(68, "schedule", "failure")]}), today="2026-11-05", now=NOW)
        assert code == 1 and reg.read_text() == before
        assert "each raised in the register" in capsys.readouterr().out

    def test_nothing_failing_exit_0(self, sf, capsys):
        mod, _ = sf
        assert mod.main([], get_runs=_runs({}), show=lambda u: OK_HOST, now=NOW) == 0
        assert "none failing" in capsys.readouterr().out

    def test_a_source_that_cannot_be_asked_exit_2_never_a_pass(self, sf, capsys):
        mod, _ = sf

        def boom(wf):
            raise RuntimeError("the API could not be asked")
        assert mod.main(["--no-host"], get_runs=boom) == 2
        assert "could not be asked" in capsys.readouterr().err


def _wf(file, cron, period_seconds):
    """A workflow as the scheduled-jobs reader lists it (`scheduled_workflows`)."""
    return {"file": file, "name": file, "cron": cron, "period_seconds": period_seconds}


DAILY = [_wf("mutation-nightly.yml", "47 3 * * *", 86400),
         _wf("coverage-nightly.yml", "47 3 * * *", 86400)]
REAL_SHAPE = [_wf("mutation-nightly.yml", "0 14 * * 0", 7 * 86400),
              _wf("coverage-nightly.yml", "47 3 * * *", 86400)]


class TestTheScheduleRan:
    """The report's line (the operator, 2026-11-28): each scheduled workflow ran on its schedule
    within its period and 2 hours (26 hours for a daily one), yes or no, and that run's result;
    a schedule gone silent is raised as a failure, so it shows the next morning. Each period is
    the scheduled-jobs reader's, read from the workflow files."""

    def test_the_checkouts_own_files_give_a_week_and_a_day(self, sf):
        mod, _ = sf
        lines, _silent = mod.ran_lines(_runs({}), NOW)
        assert any(ln.startswith("mutation-nightly ran on its schedule in the last 170 hours "
                                 "(weekly") for ln in lines)
        assert any(ln.startswith("coverage-nightly ran on its schedule in the last 26 hours "
                                 "(daily") for ln in lines)

    def test_a_daily_run_within_26_hours_is_yes_with_its_result(self, sf):
        mod, _ = sf
        now = datetime.datetime(2026, 11, 5, 20, 0, tzinfo=datetime.timezone.utc)
        lines, silent = mod.ran_lines(_runs({"coverage-nightly.yml": [
            _run(51, "schedule", "failure", "2026-11-04")]}), now, workflows=REAL_SHAPE)
        cov = next(ln for ln in lines if ln.startswith("coverage-nightly"))
        assert "in the last 26 hours" in cov and ": yes, #51" in cov and "failure" in cov
        assert silent == []

    def test_a_daily_run_older_than_26_hours_is_no_and_raised(self, sf):
        mod, _ = sf
        now = datetime.datetime(2026, 11, 5, 21, 0, tzinfo=datetime.timezone.utc)
        lines, silent = mod.ran_lines(_runs({"coverage-nightly.yml": [
            _run(51, "schedule", "success", "2026-11-04")]}), now, workflows=REAL_SHAPE)
        cov = next(ln for ln in lines if ln.startswith("coverage-nightly"))
        assert ": NO, #51" in cov
        assert [s["key"] for s in silent] == ["coverage-nightly silent since #51"]

    def test_a_dispatched_run_is_not_the_schedule_running(self, sf):
        mod, _ = sf
        _lines, silent = mod.ran_lines(_runs({"coverage-nightly.yml": [
            _run(52, "workflow_dispatch", "success", "2026-11-05")]}), NOW, workflows=DAILY)
        assert "coverage-nightly silent since none listed" in [s["key"] for s in silent]

    def test_a_weekly_schedule_is_judged_against_its_week(self, sf):
        mod, _ = sf
        now = datetime.datetime(2026, 11, 7, 12, 0, tzinfo=datetime.timezone.utc)
        lines, silent = mod.ran_lines(_runs({
            "mutation-nightly.yml": [_run(121, "schedule", "failure", "2026-11-01")],
            "coverage-nightly.yml": [_run(51, "schedule", "success", "2026-11-07")]}), now,
            workflows=REAL_SHAPE)
        mut = next(ln for ln in lines if ln.startswith("mutation-nightly"))
        assert "in the last 170 hours (weekly" in mut and ": yes, #121" in mut
        assert silent == []

    def test_the_same_run_a_day_too_old_on_a_daily_schedule_is_no(self, sf):
        mod, _ = sf
        now = datetime.datetime(2026, 11, 7, 12, 0, tzinfo=datetime.timezone.utc)
        _lines, silent = mod.ran_lines(_runs({
            "mutation-nightly.yml": [_run(121, "schedule", "failure", "2026-11-01")]}), now,
            workflows=DAILY)
        assert "mutation-nightly silent since #121" in [s["key"] for s in silent]

    def test_a_file_that_schedules_nothing_is_no(self, sf):
        mod, _ = sf
        lines, silent = mod.ran_lines(_runs({}), NOW, workflows=[])
        assert len(lines) == 2
        assert all(": NO, its file schedules nothing" in ln for ln in lines)
        assert len(silent) == 2

    def test_the_report_prints_both_lines_and_a_silent_one_counts_as_failing(self, sf,
                                                                                  capsys):
        mod, _ = sf
        later = datetime.datetime(2026, 11, 20, 12, 0, tzinfo=datetime.timezone.utc)
        code = mod.main(["--no-host"], get_runs=_runs({}), today="2026-11-20", now=later)
        out = capsys.readouterr().out
        assert "mutation-nightly ran on its schedule in the last" in out
        assert "coverage-nightly ran on its schedule in the last 26 hours" in out
        assert "FAILED coverage-nightly silent since #50" in out and code == 3
