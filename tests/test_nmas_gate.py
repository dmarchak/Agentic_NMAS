"""`scripts/nmas-gate`, the commit gate as one program (the operator, 2026-10-02: five rules
about the gate lived only in CLAUDE.md and memory, each behind a past incident). Driven in
REAL temporary repositories, with the suite's command replaced (NMAS_GATE_SUITE) by one that
prints a chosen result:

- a passing run commits, with "@SUITE@" in the message replaced by the run's own last line
  (never a count written before the run, 71ed99e);
- a failure, an error, a non-zero exit, a last line that does not say what passed, and a run
  that never happened each refuse with NOTHING committed, naming the step and keeping the
  output (d0ce454, 195fdbe);
- a result file left by an EARLIER run is removed before this run, so a run that did not
  happen cannot pass on it (e986e66);
- a message whose first line is not this commit's refuses before the suite (df17b55, 17e9c7d);
- a secret staged refuses at the stage guard, before the suite;
- the browser tests are their own step with the same verdict.
"""

import json
import os
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, "scripts", "nmas-gate")
#: A systemd user manager's unit, as a cgroup path names it: built in parts, so no source line
#: reads as an email address to the publication scan.
AT_USER = "user" + "@" + "1000.service"
ENV = dict(os.environ, GIT_AUTHOR_NAME="T", GIT_AUTHOR_EMAIL="t@example.com",
           GIT_COMMITTER_NAME="T", GIT_COMMITTER_EMAIL="t@example.com",
           # Each gate run here is a stand-in inside the real gate's suite: its full-suite lock
           # is its own (the real one is held by the gate running this test, 2026-10-19).
           NMAS_FULL_LOCK=os.path.join(tempfile.gettempdir(),
                                       f"nmas-gate-test-full-{os.getpid()}.lock"),
           # CI #1704 (2026-11-13): the stand-ins start no suite, so their gates read no memory;
           # they read this machine's when one was misjudged a suite, and waited 30 s a turn for
           # it on CI's loaded runner, never here. So every gate here reads a MemAvailable under
           # every floor (this laptop's /proc/meminfo, its MemAvailable edited to 1 GiB, under
           # scripts/nmas-workers GATE_FLOOR's 9.4) and no build's beside lock: a stand-in
           # misjudged so waits on every machine. A test of the memory rule plants its own
           # reading (TestTheAdaptiveWaves._gate_at).
           NMAS_MEMINFO=os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures",
                                     "meminfo", "under_every_floor"),
           NMAS_BESIDE_LOCK=os.path.join(tempfile.gettempdir(),
                                         f"nmas-gate-test-beside-{os.getpid()}.lock"))
# C2457: a gate's run from the base carries a marker; a base that predates the launcher never
# takes it out, so a test run inside that gate inherits it, and each gate a test starts would
# run as "already the base" (C2457's first gate, 2026-11-04: three ratchet tests). The tests'
# gates never inherit it.
ENV.pop("NMAS_GATE_FROM_BASE", None)


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env=ENV, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    (r / "docs").mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(r))
    (r / "docs" / "a.md").write_text("one\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "base")
    (r / "docs" / "a.md").write_text("two\n")
    return r


def _suite(lines, rc=0):
    """A shell command printing *lines* and exiting *rc*, standing in for the suite."""
    body = "; ".join(f"echo {line!r}" for line in lines)
    return f"{body}; exit {rc}"


def _stage(repo, extra=()):
    """What the person does before the gate, which stages nothing itself (C2457): the named
    paths with --only, else every change."""
    only = list(extra[extra.index("--only") + 1:]) if "--only" in extra else []
    only = [p for p in only if not p.startswith("--")]
    if only:
        _git(repo, "add", "-A", "--", *[p for p in only if not p.startswith("../")])
    else:
        _git(repo, "add", "-A")


def _gate(repo, tmp_path, *, subject="Docs: two", expect="Docs:", suite=None, browser=None,
          extra=(), ratchet=None, stage=True):
    if stage:
        _stage(repo, extra)
    msg = tmp_path / "msg.txt"
    msg.write_text(f"{subject}\n\nThe suite: @SUITE@\n")
    env = dict(ENV, NMAS_GATE_SUITE=suite or _suite(["....", "12 passed, 1 skipped in 3.10s"]),
               NMAS_GATE_RATCHET=ratchet or _suite(["Tests that assert nothing: 0"]))
    if browser is not None:
        env["NMAS_GATE_BROWSER"] = browser
    return subprocess.run([sys.executable, GATE, "--repo", str(repo), "--message", str(msg),
                           "--expect", expect, *extra], capture_output=True, text=True, env=env)


def _commits(repo):
    return int(_git(repo, "rev-list", "--count", "HEAD"))


class TestAPassingRunCommits:
    def test_it_commits_with_the_runs_own_result_line(self, repo, tmp_path):
        r = _gate(repo, tmp_path)
        assert r.returncode == 0, r.stdout + r.stderr
        assert _commits(repo) == 2
        body = _git(repo, "log", "-1", "--format=%B")
        assert body.startswith("Docs: two")
        assert "The suite: 12 passed, 1 skipped in 3.10s" in body and "@SUITE@" not in body
        # C2457 (the operator, 2026-11-04): the gate judges the index as staged and stages
        # nothing itself, so step 1 says so, where it once said `git add -A`.
        assert "1. the staged tree, as staged (the gate stages nothing, C2457)" in r.stdout
        assert "7. commit" in r.stdout

    def test_the_suite_runs_in_a_snapshot_and_the_working_tree_stays_free(self, repo, tmp_path):
        """The operator, 2026-10-25: the gate never locks the working tree. The suite runs in
        a snapshot of the staged tree; an edit made in the checkout DURING the run is not in
        the commit and is left as it was, uncommitted."""
        where = tmp_path / "where"
        r = _gate(repo, tmp_path, suite=(f"pwd > {where}; echo three > {repo / 'docs' / 'a.md'}; "
                                         + _suite(["12 passed in 1.00s"])))
        assert r.returncode == 0, r.stdout + r.stderr
        ran_in = where.read_text().strip()
        assert ran_in != str(repo) and "nmas-gate-snapshot-" in ran_in, ran_in
        assert _git(repo, "show", "HEAD:docs/a.md") == "two"           # the staged tree
        assert (repo / "docs" / "a.md").read_text() == "three\n"       # the edit, kept
        assert _git(repo, "status", "--porcelain") == "M docs/a.md"
        assert "2b. the snapshot" in r.stdout
        assert not os.path.exists(ran_in), "the snapshot was not removed"
        assert _git(repo, "worktree", "list").count("\n") == 0         # only the checkout

    def test_the_committed_tree_is_the_tested_one(self, repo, tmp_path):
        tree = None
        r = _gate(repo, tmp_path, suite=f"git write-tree > {tmp_path / 'tested'}; "
                                        + _suite(["12 passed in 1.00s"]))
        assert r.returncode == 0, r.stdout + r.stderr
        tree = (tmp_path / "tested").read_text().strip()
        assert _git(repo, "rev-parse", "HEAD^{tree}") == tree

    def test_a_hook_that_changes_the_commit_refuses_and_moves_nothing(self, repo, tmp_path):
        """A committed tree other than the tested one is refused: the branch does not move. The
        hook that changes it is the parent commit's own `scripts/hooks/pre-commit`, the hooks
        the gate's commit runs since C2365 (never `.git/hooks`, nor the working tree's)."""
        hooks = repo / "scripts" / "hooks"
        hooks.mkdir(parents=True)
        hook = hooks / "pre-commit"
        hook.write_text("#!/bin/sh\necho extra > extra.txt && git add extra.txt\n")
        hook.chmod(0o755)
        _git(repo, "add", "scripts/hooks/pre-commit")
        _git(repo, "commit", "-q", "--no-verify", "-m", "a hook that changes the commit")
        before = _git(repo, "rev-parse", "HEAD")
        r = _gate(repo, tmp_path)
        assert r.returncode == 1 and "REFUSED at the commit" in r.stdout, r.stdout + r.stderr
        assert "is not the tested tree" in r.stdout
        assert _git(repo, "rev-parse", "HEAD") == before
        assert _git(repo, "worktree", "list").count("\n") == 0

    def test_a_branch_that_moved_during_the_run_refuses_and_keeps_it(self, repo, tmp_path):
        """Compare and swap: a commit put on the branch while the suite ran is kept, and the
        gate's commit is not put over it."""
        other = (f"git -C {repo} -c user.name=T -c user.email=t@example.com commit -q "
                 "--allow-empty -m other; ")
        r = _gate(repo, tmp_path, suite=other + _suite(["12 passed in 1.00s"]))
        assert r.returncode == 1 and "REFUSED at the branch" in r.stdout, r.stdout + r.stderr
        assert "moved during the run" in r.stdout
        assert _git(repo, "log", "-1", "--format=%s") == "other"
        assert _git(repo, "worktree", "list").count("\n") == 0

    def test_the_browser_tests_are_a_step_of_their_own(self, repo, tmp_path):
        r = _gate(repo, tmp_path, extra=("--browser",),
                  browser=_suite(["207 passed in 100.18s (0:01:40)"]))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "browser tests: 207 passed" in _git(repo, "log", "-1", "--format=%B")


class TestTheSnapshotNeverSurvives:
    """The operator, 2026-10-25: the snapshot holds `.env`, so it is owner-only (0700) and is
    removed on every exit: a pass, a refusal, an interrupt or a termination; one a killed gate
    left behind is removed by the next gate, and one a running gate owns is never touched."""

    @pytest.fixture(autouse=True)
    def _own_temp(self, tmp_path, monkeypatch):
        """C2389 (2026-11-03): these tests plant and count snapshot folders, so they and their
        gates use a temporary folder of their own; in the shared one, another worker's gate
        made or removed a snapshot between the counts (3 of 4 runs at -n 2 failed)."""
        own = tmp_path / "tmp"
        own.mkdir()
        monkeypatch.setitem(ENV, "TMPDIR", str(own))
        monkeypatch.setattr(tempfile, "tempdir", str(own))

    @staticmethod
    def _snapshots():
        tmp = tempfile.gettempdir()
        return {n for n in os.listdir(tmp) if n.startswith("nmas-gate-snapshot-")
                and os.stat(os.path.join(tmp, n)).st_uid == os.getuid()}

    def _mode_and_folder(self, tmp_path):
        """A stand-in suite that records its snapshot's folder and that folder's mode."""
        return (f'p=$(dirname "$PWD"); echo "$p" > {tmp_path / "folder"}; '
                f'stat -c %a "$p" > {tmp_path / "mode"}; ')

    def test_owner_only_and_removed_after_a_pass(self, repo, tmp_path):
        r = _gate(repo, tmp_path, suite=self._mode_and_folder(tmp_path)
                                        + _suite(["12 passed in 1.00s"]))
        assert r.returncode == 0, r.stdout + r.stderr
        assert (tmp_path / "mode").read_text().strip() == "700"
        assert not os.path.exists((tmp_path / "folder").read_text().strip())

    def test_removed_after_a_refused_suite(self, repo, tmp_path):
        r = _gate(repo, tmp_path, suite=self._mode_and_folder(tmp_path)
                                        + _suite(["1 failed in 1s"], rc=1))
        assert r.returncode == 1 and "REFUSED at the suite" in r.stdout
        assert not os.path.exists((tmp_path / "folder").read_text().strip())

    @pytest.mark.parametrize("sig", ["INT", "TERM", "HUP"])
    def test_removed_after_an_interrupt_or_a_termination(self, repo, tmp_path, sig):
        """The suite signals the gate itself mid-run (Ctrl-C is SIGINT; a closed terminal,
        SIGHUP; a stop, SIGTERM), then waits to be killed with it."""
        suite = (self._mode_and_folder(tmp_path)
                 + f"kill -{sig} $PPID; sleep 30; " + _suite(["12 passed in 1.00s"]))
        r = _gate(repo, tmp_path, suite=suite)
        assert r.returncode != 0 and _commits(repo) == 1, r.stdout + r.stderr
        assert not os.path.exists((tmp_path / "folder").read_text().strip()), sig

    def test_a_snapshot_a_killed_gate_left_is_removed_and_a_live_one_kept(self, repo, tmp_path):
        """A folder whose gate is gone (here an owner that is not running) is removed by the
        next gate; one whose owner runs (this test's own process) is left alone."""
        tmp = tempfile.gettempdir()
        dead = tempfile.mkdtemp(prefix="nmas-gate-snapshot-", dir=tmp)
        live = tempfile.mkdtemp(prefix="nmas-gate-snapshot-", dir=tmp)
        try:
            with open(os.path.join(dead, "owner.pid"), "w") as fh:
                fh.write("999999999")
            with open(os.path.join(live, "owner.pid"), "w") as fh:
                fh.write(str(os.getpid()))
            r = _gate(repo, tmp_path)
            assert r.returncode == 0, r.stdout + r.stderr
            assert not os.path.exists(dead) and f"left behind: {dead}" in r.stdout
            assert os.path.exists(live)
        finally:
            import shutil
            shutil.rmtree(dead, ignore_errors=True)
            shutil.rmtree(live, ignore_errors=True)

    def test_an_ownerless_snapshot_is_kept_while_young_and_removed_once_old(self, repo,
                                                                          tmp_path):
        """2026-10-25: the first real snapshot run lost its snapshot mid-suite to a cleanup that
        judged a folder with no owner file (an earlier gate's) stale. Ownerless, it is kept
        while younger than the bound, and removed once older."""
        tmp = tempfile.gettempdir()
        young = tempfile.mkdtemp(prefix="nmas-gate-snapshot-", dir=tmp)
        old = tempfile.mkdtemp(prefix="nmas-gate-snapshot-", dir=tmp)
        try:
            os.utime(old, (1, 1))
            r = _gate(repo, tmp_path)
            assert r.returncode == 0, r.stdout + r.stderr
            assert os.path.exists(young) and not os.path.exists(old)
        finally:
            import shutil
            shutil.rmtree(young, ignore_errors=True)
            shutil.rmtree(old, ignore_errors=True)

    def test_no_snapshot_of_these_runs_survives(self, repo, tmp_path):
        """The floor for every test above: a pass and a refusal leave no folder of theirs."""
        before = self._snapshots()
        _gate(repo, tmp_path)
        _gate(repo, tmp_path, suite=_suite(["1 failed in 1s"], rc=1))
        assert self._snapshots() - before == set()


class TestEveryWayAStepFails:
    @pytest.mark.parametrize("suite,why", [
        (_suite(["FAILED tests/test_x.py::test_y - assert 1 == 2",
                 "1 failed, 11 passed in 3.1s"], rc=1), "exited 1"),
        (_suite(["ERROR tests/test_x.py - ImportError", "11 passed, 1 error in 3.1s"]),
         "a failure or error is reported"),
        (_suite(["11 passed in 3.1s"], rc=2), "exited 2"),
        (_suite(["Killed"]), "does not say what passed"),
        ("exit 0", "does not say what passed"),
    ], ids=["failed", "error_with_rc0", "nonzero_exit", "no_verdict_line", "no_output"])
    def test_a_run_that_did_not_pass_commits_nothing_and_keeps_its_output(self, repo, tmp_path,
                                                                          suite, why):
        r = _gate(repo, tmp_path, suite=suite)
        assert r.returncode == 1 and "REFUSED at the suite" in r.stdout and why in r.stdout
        assert _commits(repo) == 1
        assert "nmas-gate-suite.out" in r.stdout          # where the whole output is kept

    def test_an_earlier_runs_result_is_never_read(self, repo, tmp_path):
        """e986e66: the run was skipped and the gate read the PREVIOUS run's pass."""
        gitdir = _git(repo, "rev-parse", "--absolute-git-dir")
        with open(os.path.join(gitdir, "nmas-gate-suite.out"), "w") as fh:
            fh.write("5330 passed in 60.0s\n")
        # A run that exits 0 and writes nothing of its own: only the earlier file could pass it.
        # (A non-zero exit would be refused on the status and test nothing about the file.)
        r = _gate(repo, tmp_path, suite="true")
        assert r.returncode == 1 and "REFUSED at the suite" in r.stdout
        assert "5330 passed" not in r.stdout and _commits(repo) == 1

    def test_a_message_that_is_not_this_commits_refuses_before_the_suite(self, repo, tmp_path):
        # The stand-in marks an ABSOLUTE path: the suite runs in the gate's snapshot, not in
        # the checkout, so a relative mark would never be where this looks.
        r = _gate(repo, tmp_path, subject="Plan: an older commit's subject", expect="Docs:",
                  suite=f"touch {tmp_path / 'ran'}; " + _suite(["1 passed in 0.1s"]))
        assert r.returncode == 1 and "REFUSED at the message" in r.stdout
        assert not (tmp_path / "ran").exists() and _commits(repo) == 1

    def test_a_failed_browser_run_refuses(self, repo, tmp_path):
        r = _gate(repo, tmp_path, extra=("--browser",),
                  browser=_suite(["1 failed, 206 passed in 99s"], rc=1))
        assert r.returncode == 1 and "REFUSED at the browser tests" in r.stdout
        assert _commits(repo) == 1

    def test_a_staged_secret_refuses_before_the_suite(self, repo, tmp_path):
        # Built by concatenation, so this file holds no key block the guard would refuse.
        (repo / "docs" / "server.key").write_text("-----BEGIN " + "PRIVATE KEY-----\nx\n")
        r = _gate(repo, tmp_path, suite=f"touch {tmp_path / 'ran'}; "
                                        + _suite(["1 passed in 0.1s"]))
        assert r.returncode == 1 and "REFUSED at the stage guard" in r.stdout
        assert not (tmp_path / "ran").exists() and _commits(repo) == 1

    def test_an_empty_expect_is_refused(self, repo, tmp_path):
        r = _gate(repo, tmp_path, expect=" ")
        assert r.returncode == 2 and _commits(repo) == 1


class TestASleepIsNotATestFailure:
    """C2410 (the operator, 2026-11-04): a run that spanned a suspend is "interrupted by sleep",
    never a test failure. The gate compares CLOCK_BOOTTIME with CLOCK_MONOTONIC across the run;
    here a file stands in for their gap (NMAS_GATE_CLOCK_GAP), and the stand-in suite moves it
    as a suspend would."""

    def _run(self, repo, tmp_path, slept, suite_lines, rc):
        gap = tmp_path / "gap"
        gap.write_text("6308.5\n")
        suite = f"echo {6308.5 + slept} > {gap}; " + _suite(suite_lines, rc=rc)
        old = os.environ.get("NMAS_GATE_CLOCK_GAP")
        ENV["NMAS_GATE_CLOCK_GAP"] = str(gap)
        try:
            return _gate(repo, tmp_path, suite=suite)
        finally:
            if old is None:
                ENV.pop("NMAS_GATE_CLOCK_GAP", None)
            else:
                ENV["NMAS_GATE_CLOCK_GAP"] = old

    FAILED = (["[gw1] node down: Not properly terminated", "worker 'gw1' crashed while running "
               "'tests/test_x.py::test_y'", "1 failed, 11 passed in 2501.0s"], 1)

    def test_a_failure_in_a_run_that_slept_is_interrupted_not_refused(self, repo, tmp_path):
        r = self._run(repo, tmp_path, 2497, *self.FAILED)
        assert r.returncode == 75, r.stdout + r.stderr
        assert "INTERRUPTED BY SLEEP at the suite: the machine slept 2497 s" in r.stdout
        assert "not a test failure and no verdict: run the gate again" in r.stdout
        assert "worker" in r.stdout or "exited 1" in r.stdout, "what the step said is kept"
        assert "REFUSED" not in r.stdout and _commits(repo) == 1

    def test_the_same_failure_awake_is_refused(self, repo, tmp_path):
        r = self._run(repo, tmp_path, 0, *self.FAILED)
        assert r.returncode == 1 and "REFUSED at the suite" in r.stdout
        assert "SLEEP" not in r.stdout and _commits(repo) == 1

    def test_a_gap_under_a_second_is_awake(self, repo, tmp_path):
        r = self._run(repo, tmp_path, 0.4, *self.FAILED)
        assert r.returncode == 1 and "REFUSED at the suite" in r.stdout

    def test_a_run_that_slept_and_passed_commits_and_says_it_slept(self, repo, tmp_path):
        r = self._run(repo, tmp_path, 61, ["....", "12 passed in 3.10s"], 0)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "the machine slept 61 s during this run, and every step passed" in r.stdout
        assert _commits(repo) == 2

    def test_the_real_clocks_awake_measure_no_sleep(self):
        """The gap read from the kernel's two clocks, with no stand-in: awake, it moves far
        less than the threshold (6 microseconds in 3 s, measured 2026-11-04)."""
        import importlib.machinery
        import importlib.util
        import time

        if not hasattr(time, "CLOCK_BOOTTIME"):
            pytest.fail("CLOCK_BOOTTIME is Linux's; the gate runs on Linux")
        saved = os.environ.pop("NMAS_GATE_CLOCK_GAP", None)
        try:
            loader = importlib.machinery.SourceFileLoader("nmas_gate_clock", GATE)
            gate = importlib.util.module_from_spec(importlib.util.spec_from_loader(
                "nmas_gate_clock", loader))
            loader.exec_module(gate)
            start = gate.clock_gap()
            time.sleep(0.2)
            got = gate.slept(start=start)
        finally:
            if saved is not None:
                os.environ["NMAS_GATE_CLOCK_GAP"] = saved
        assert got is not None and 0 <= got < gate.SLEPT_AT_LEAST / 100, got
        assert gate.slept(start=10.0, now=70.5) == 60.5
        gate.GAP_AT_START = None                    # a machine with no boot clock
        assert gate.slept(now=1.0) is None, "no boot clock: cannot tell, never 0"


class TestTheCoverageRatchet:
    """C808 (the operator's decision, 2026-10-15): the gate ran the suite with coverage but not
    the ratchet, so it passed and CI's coverage job failed after the push. Step 4b runs CI's
    ratchet over the four shards' measurement; measured to add under 30 s (docs/TESTING.md,
    "Where it runs")."""

    FAILED = _suite(["Combined 4 files", "Tests that assert nothing: 0", "",
                     "THE RATCHET:",
                     "  modules/x.py: uncovered functions rose from 1 (2 of 3 covered) to "
                     "2 (2 of 4 covered)"], rc=1)

    def test_a_ratchet_failure_refuses_naming_the_module_and_both_figures(self, repo, tmp_path):
        r = _gate(repo, tmp_path, ratchet=self.FAILED)
        assert r.returncode == 1 and "REFUSED at the coverage ratchet" in r.stdout
        assert ("modules/x.py: uncovered functions rose from 1 (2 of 3 covered) to "
                "2 (2 of 4 covered)") in r.stdout
        assert "nmas-gate-ratchet.out" in r.stdout and _commits(repo) == 1

    def test_a_ratchet_that_fails_before_judging_refuses_with_its_last_line(self, repo,
                                                                            tmp_path):
        r = _gate(repo, tmp_path, ratchet=_suite(["No data to combine"], rc=1))
        assert r.returncode == 1 and "REFUSED at the coverage ratchet" in r.stdout
        assert "before judging" in r.stdout and "No data to combine" in r.stdout
        assert _commits(repo) == 1

    def test_a_holding_ratchet_commits(self, repo, tmp_path):
        r = _gate(repo, tmp_path)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "4b. the coverage ratchet holds" in r.stdout and _commits(repo) == 2

    def test_it_runs_only_after_the_suite_passed(self, repo, tmp_path):
        r = _gate(repo, tmp_path, suite=_suite(["1 failed, 11 passed in 3.1s"], rc=1),
                  ratchet="touch ratchet-ran; " + _suite(["ok"]))
        assert r.returncode == 1 and "REFUSED at the suite" in r.stdout
        assert not (repo / "ratchet-ran").exists()

    def test_an_earlier_runs_measurement_is_never_read(self, repo, tmp_path):
        """Step 3's rule for the measurement: a shard that wrote nothing cannot be judged on
        an earlier run's data file."""
        gitdir = _git(repo, "rev-parse", "--absolute-git-dir")
        stale = os.path.join(gitdir, "nmas-gate-coverage", ".coverage.a")
        os.makedirs(os.path.dirname(stale))
        open(stale, "w").close()
        r = _gate(repo, tmp_path, ratchet=f"test ! -e {stale} && echo fresh")
        assert r.returncode == 0, r.stdout + r.stderr

    def test_the_ratchet_is_cis_coverage_job(self):
        """The default command is CI's: the four shards combined, then the report with --check
        over the tier records (ci.yml's coverage job, read from the workflow)."""
        import yaml
        gate = _gate_module()
        doc = yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows", "ci.yml"),
                                  encoding="utf-8"))
        steps = doc["jobs"]["coverage"]["steps"]
        combine = next(s["run"] for s in steps if s.get("name") == "Combine them")
        report = " ".join(next(s["run"] for s in steps
                               if s.get("name") == "The report and the ratchet").split())
        assert "coverage combine --keep --data-file=.coverage" in combine
        assert "coverage combine --keep --data-file={cov}/.coverage {files}" in gate.RATCHET
        assert "scripts/nmas-coverage report --data .coverage --tiers tiers" in report
        assert "--check" in report.split()
        assert ("scripts/nmas-coverage report --data {cov}/.coverage --tiers {cov}/tiers --check"
                in gate.RATCHET)
        shard = gate.SUITE.format(py="P", shard="a", cov="D", n=4, bound=740, req="''")
        assert "COVERAGE_FILE=D/.coverage.a" in shard and "NMAS_TEST_TIERS=D/tiers" in shard


def _gate_module():
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("nmas_gate", GATE)
    spec = importlib.util.spec_from_loader("nmas_gate", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def _ci_suite_args():
    """CI's own test command, read from the workflow: every argument after nmas-test, its
    environment, and its worker count."""
    import re
    text = open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8").read()
    step = text[text.index("scripts/nmas-test", text.index("name: Tests")):]
    cmd = " ".join(step[:step.index("\n\n")].split())
    # The job's shard of the files is compared on its own (test_each_job_is_a_gate_command).
    cmd = re.sub(r"\$\(python scripts/nmas-shards \$\{\{ matrix\.shard \}\}\)", "", cmd)
    cmd = cmd.replace("${{ matrix.shard }}", "{shard}")
    env = text[text.index("name: Tests"):text.index("scripts/nmas-test", text.index("name: Tests"))]
    return cmd.split()[1:], dict(re.findall(r"(\w+): \"?([\w.]+)\"?", env.split("env:")[1]))


#: What CI passes and the gate deliberately does not. Since C773 (2026-10-14) a push measures by
#: tier with sys.monitoring and no per-test argument (the per-test measurement is the nightly
#: coverage run's), so nothing: the gate runs CI's command argument for argument.
CI_ONLY_ARGS = ()
#: CI's own bound (2.5x ITS measured step, 1470 s; the gate's stays 740 s, derived for its own
#: run), and the coverage job's two inputs whose VALUES are paths of CI's workspace: the gate
#: sets both in its own folder (test_the_ratchet_is_cis_coverage_job). Since C808 the gate
#: measures by tier as CI does (NMAS_COVERAGE_TIERS=1) and runs the ratchet (step 4b).
CI_ONLY_ENV = ("COVERAGE_FILE", "NMAS_TEST_TIERS", "NMAS_TEST_TIMEOUT")


def test_the_default_suite_is_cis_command():
    """The gate's suite is CI's, read from the workflow itself (it pinned "-n 2" as CI's while
    CI ran `-n auto`, 2026-10-03): every argument CI passes, in CI's environment, with CI's
    runner's worker count for `auto`. Only the coverage REPORT differs (a terminal table), and
    the per-test measurement CI alone takes (CI_ONLY_ARGS, CI_ONLY_ENV)."""
    gate = _gate_module()
    args, env = _ci_suite_args()
    assert len(args) >= 8 and env, (args, env)
    assert set(CI_ONLY_ARGS) <= set(args), "the exemption names what CI really passes"
    suite = gate.SUITE.split()
    for a in args:
        if a == "auto":
            # CI's runner's count, as a CEILING: each shard's workers come from the memory
            # available when the gate runs (the operator, 2026-10-19; tests/test_nmas_workers.py),
            # never more than CI's CI_WORKERS, whatever the memory.
            assert suite[suite.index("-n") + 1] == "{n}"
            assert gate.suite_workers(10 ** 15)[0] == gate.CI_WORKERS
            assert gate.suite_workers(0)[0] == 1
        elif a.startswith("--cov-report"):
            assert any(s.startswith("--cov-report") for s in suite)
        elif a.startswith("--junitxml="):
            # Its value is a path of CI's workspace (C1637): the gate writes the same file,
            # per shard, in its own folder, as it does COVERAGE_FILE.
            assert a == "--junitxml=junit-{shard}.xml", a
            assert "--junitxml={cov}/junit-{shard}.xml" in suite, gate.SUITE
        elif a not in CI_ONLY_ARGS:
            assert a in suite, (a, gate.SUITE)
    for k, v in env.items():
        if k == "NMAS_REQUIRE_BROWSER":
            # Per shard in both (C2412): CI's expression, the gate's `browser_required`.
            assert v == "${{ startsWith(matrix.shard, 'browser') && '1' || '' }}", v
            assert f"{k}={{req}}" in gate.SUITE, gate.SUITE
            assert all(gate.browser_required(s) == ("1" if s.startswith("browser") else "''")
                       for s in gate.SHARDS)
        elif k not in CI_ONLY_ENV:
            assert f"{k}={v}" in gate.SUITE, (k, v)


def test_each_job_is_a_gate_command():
    """CI runs the suite as a matrix of jobs, each its shard (`scripts/nmas-shards`); the gate
    runs the SAME shards, each with the same selector, at once (2026-10-03, C349's parity)."""
    import yaml
    gate = _gate_module()
    doc = yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows", "ci.yml"),
                              encoding="utf-8"))
    job = doc["jobs"]["test"]
    # The matrix is the scope job's (the operator, 2026-10-25): the gate's five for any change
    # outside docs/, the gate's doc job for a docs-only one, read from nmas-shards, the one rule.
    assert job["needs"] == "scope"
    assert job["strategy"]["matrix"]["shard"] == "${{ fromJSON(needs.scope.outputs.shards) }}"
    shards = _shards_module()
    assert tuple(shards.matrix(["modules/redact.py", "docs/a.md"])) == gate.SHARDS
    assert tuple(shards.matrix(None)) == gate.SHARDS, "an unreadable range runs everything"
    assert shards.matrix(["docs/a.md", "docs/OPEN_FINDINGS.md"]) == [gate.DOC_SHARD]
    assert job["strategy"].get("fail-fast") is False, "every job reports, a failure or not"
    tests = next(s for s in job["steps"] if str(s.get("name", "")).startswith("Tests"))
    assert "$(python scripts/nmas-shards ${{ matrix.shard }})" in tests["run"]
    assert "scripts/nmas-shards {shard})" in gate.SUITE
    for s in gate.SHARDS:
        assert gate.SUITE.format(py="P", shard=s, cov="D", n=4, bound=740, req=gate.browser_required(s)).endswith(
            f"$(P scripts/nmas-shards {s})")
    once = [s for s in job["steps"]
            if s.get("if") == "matrix.shard == 'a' || matrix.shard == 'docs'"]
    # + 2026-11-03: board TI item 2's guard check and item 3's bypass scan, each over the
    # pushed range once (a docs-only push can change a guard or add a bypass).
    assert {s["name"][:20] for s in once} == {"No removed definitio", "Every host-installed",
                                              "Every weakened test ", "Every changed guard ",
                                              "Every bypass a commi", "Every premise correc"}
    cov = doc["jobs"]["coverage"]
    assert cov["needs"] == ["scope", "test"]
    assert cov["if"] == "${{ !cancelled() && needs.scope.outputs.docs_only != 'true' }}"


def _shards_module():
    import importlib.machinery
    import importlib.util
    path = os.path.join(ROOT, "scripts", "nmas-shards")
    loader = importlib.machinery.SourceFileLoader("nmas_shards_for_gate_test", path)
    spec = importlib.util.spec_from_loader("nmas_shards_for_gate_test", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class TestADocsOnlyCommit:
    """The operator, 2026-10-25: a tree whose every changed path is under docs/ runs the doc
    set alone (tests/doc_tests.py) and not the ratchet; any other path runs everything."""

    @pytest.fixture
    def ruled(self, repo):
        """The fixture's repository with the real rule (tests/doc_tests.py) committed in it."""
        (repo / "tests").mkdir()
        with open(os.path.join(ROOT, "tests", "doc_tests.py"), encoding="utf-8") as fh:
            (repo / "tests" / "doc_tests.py").write_text(fh.read())
        _git(repo, "add", "tests/doc_tests.py")
        _git(repo, "commit", "-q", "-m", "the rule")
        return repo

    def test_a_docs_only_tree_skips_the_ratchet_and_says_why(self, ruled, tmp_path):
        r = _gate(ruled, tmp_path, ratchet="echo 'ratchet ran' > " + str(tmp_path / "rat")
                                           + "; exit 1")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "4. docs only: every one of the 1 changed path(s) is under docs/" in r.stdout
        assert "4b. the coverage ratchet: not run, docs only" in r.stdout
        assert not (tmp_path / "rat").exists()

    def test_a_tree_touching_anything_else_runs_the_ratchet(self, ruled, tmp_path):
        (ruled / "tests" / "test_x.py").write_text("x = 1\n")
        r = _gate(ruled, tmp_path, ratchet="echo 'ratchet ran' > " + str(tmp_path / "rat")
                                           + "; echo 'Tests that assert nothing: 0'")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "docs only" not in r.stdout and (tmp_path / "rat").exists()


def test_the_four_jobs_run_at_once_and_each_is_judged(repo, tmp_path, monkeypatch):
    """Each job's result file is its own and is judged alone: one job failing refuses, naming
    it, whatever the others said."""
    gate = _gate_module()
    runs = {s: (f"echo '{'1 failed, ' if s == 'b' else ''}3 passed in 0.10s'",
                str(tmp_path / f"{s}.out")) for s in gate.SHARDS}
    codes = gate.run_all_to_files(runs, str(repo), dict(os.environ))
    assert set(codes) == set(gate.SHARDS)
    whys = {s: gate.verdict(path, codes[s]) for s, (_c, path) in runs.items()}
    assert gate.SHARDS == ("browser1", "browser2", "browser3", "a", "b", "c", "d", "e", "f", "g")
    assert not any(whys[s] for s in gate.SHARDS if s != "b") and whys["b"]


def test_a_browser_test_skipped_in_the_suite_refuses(repo, tmp_path):
    """CI's runner starts a browser inside the confinement; a local suite whose browser tests
    SKIPPED is not CI's run, and from ca52963 to 64d4377 that is how CI's red went unseen."""
    r = _gate(repo, tmp_path, suite=_suite([
        "SKIPPED [3] tests/test_attention_badge.py:192: no real browser here (no firefox)",
        "12 passed, 3 skipped in 3.10s"]))
    assert r.returncode == 1 and "REFUSED at the suite" in r.stdout
    assert "browser test skip" in r.stdout and _commits(repo) == 1


def test_every_browser_test_skips_in_the_words_the_gate_refuses():
    """The refusal reads one phrase; a browser test skipping in other words would pass a gate
    that never ran it. Population: every test file that asks `browser.available()`."""
    import re
    phrase = _gate_module().BROWSER_SKIPPED
    users = []
    for name in sorted(os.listdir(os.path.join(ROOT, "tests"))):
        if not name.endswith(".py"):
            continue
        text = open(os.path.join(ROOT, "tests", name), encoding="utf-8").read()
        if re.search(r"=\s*browser\.available\(\)", text):
            users.append(name)
            skips = re.findall(r"pytest\.skip\(f?\"([^\"]*)", text)
            about = [s for s in skips if re.search(r"(?i)browser|firefox|gecko", s)]
            assert about and all(s.startswith(phrase) for s in about), (name, skips)
    assert len(users) >= 7, users


class TestTheAdaptiveWaves:
    """The operator, 2026-11-12: "≥18.5 GiB free → all five shards at once (as today);
    11.7–18.5 GiB → the two waves (browser1, browser2, a; then browser3, b), each capped at
    10.7 GiB; below that → the CI path. The shards start as the gate starts them now (not
    through &)"."""

    GIB = 1024 ** 3

    def test_the_plan_follows_the_memory_free(self):
        gate = _gate_module()
        at = lambda tenths: gate.suite_plan(tenths * self.GIB // 10)  # noqa: E731
        # Ten shards (the operator, 2026-11-27): all ten at once only at 1 worker a shard, from
        # their summed 2-worker peaks (27.0 GiB) plus 2 GiB until a ten-shard peak is measured;
        # else the three waves from 11.7 GiB (it was 20.6 GiB and two waves for the five).
        three = (("f", "browser2", "b"), ("g", "a", "e"), ("d", "browser1", "browser3", "c"))
        assert at(300) == ("all", (gate.SHARDS,)) and at(290) == ("all", (gate.SHARDS,))
        assert gate.ALL_AT_ONCE_WORKERS == 1
        assert at(289) == ("waves", three) and at(185) == ("waves", three)
        assert at(117)[0] == "waves" and at(116) == ("ci-path", ()) and at(0)[0] == "ci-path"
        # The three waves are the ten shards, each once.
        assert sorted(s for w in gate.WAVES for s in w) == sorted(gate.SHARDS)
        # Each wave's measured peak (2026-11-25, each shard alone at 2 workers): about 8 to 10
        # GiB, under the cap, the largest wave's 10.07 GiB plus 1 GiB.
        peak = {"browser1": 2.21, "browser2": 2.45, "browser3": 1.94, "a": 2.30, "b": 1.93,
                "c": 2.05, "d": 3.87, "e": 1.78, "f": 4.40, "g": 4.09}
        waves = [round(sum(peak[s] for s in w), 2) for w in gate.WAVES]
        assert waves == [8.78, 8.17, 10.07], waves
        assert all(w + 1 <= gate.WAVE_CAP / self.GIB + 0.05 for w in waves), waves
        assert gate.WAVE_CAP == 111 * self.GIB // 10 and gate.WAVE_WORKERS == 2
        assert gate.wave_count(gate.WAVES) == "three" and gate.wave_count((("a",), ("b",))) == \
            "two"

    def test_each_wave_runs_at_once_and_the_next_only_after_it(self, repo, tmp_path):
        gate = _gate_module()
        t = tmp_path / "t"
        t.mkdir()
        runs = {s: (f"date +%s.%N > {t}/{s}.start; sleep 0.6; date +%s.%N > {t}/{s}.end;"
                    " echo '1 passed in 0.60s'", str(tmp_path / f"{s}.out"))
                for s in gate.SHARDS}
        codes, put_back, not_run = gate.run_in_waves(runs, gate.WAVES, str(repo), dict(os.environ))
        assert codes == {s: 0 for s in gate.SHARDS}, codes
        assert put_back == "no scope was capped" and not_run == "", (put_back, not_run)
        read = lambda s, e: float((t / f"{s}.{e}").read_text())  # noqa: E731
        assert len(gate.WAVES) == 3, gate.WAVES
        # Each wave's shards overlap (all started before any ended) ...
        for wave in gate.WAVES:
            assert max(read(s, "start") for s in wave) < min(read(s, "end") for s in wave), wave
        # ... and each starts only once every shard of the one before has ended.
        for before, after in zip(gate.WAVES, gate.WAVES[1:]):
            assert min(read(s, "start") for s in after) >= max(read(s, "end") for s in before)

    def test_a_wave_s_shards_start_as_the_gate_starts_them_ctrl_c_and_all(self, repo, tmp_path):
        """Started through `&` in a non-interactive shell, a shard ignores SIGINT, and the
        suite's Ctrl-C tests fail (the measurement's harness, 2026-11-12): a wave's shard has
        the SIGINT disposition a shard started directly has."""
        gate = _gate_module()
        probe = (f"{sys.executable} -c \"import signal; "
                 "print('SIGINT', signal.getsignal(signal.SIGINT) == signal.SIG_IGN)\"")
        direct = subprocess.run(probe, shell=True, capture_output=True, text=True).stdout
        runs = {s: (probe, str(tmp_path / f"{s}.out")) for s in gate.SHARDS}
        gate.run_in_waves(runs, gate.WAVES, str(repo), dict(os.environ))
        for s in gate.SHARDS:
            got = (tmp_path / f"{s}.out").read_text()
            assert got == direct and got.startswith("SIGINT "), (s, got, direct)

    def test_every_shard_is_in_exactly_one_wave(self):
        """The operator, 2026-11-13: "Every shard in SHARDS is in exactly one wave … by a
        test that fails if SHARDS and WAVES differ"."""
        gate = _gate_module()
        assert gate.waves_partition_shards() == "", gate.waves_partition_shards()
        named = [s for w in gate.WAVES for s in w]
        assert sorted(named) == sorted(gate.SHARDS) and len(named) == len(set(named))
        # And the check itself finds each way they differ.
        five = ("browser1", "browser2", "browser3", "a", "b")
        said = gate.waves_partition_shards((("browser1", "a"), ("browser3", "b")), five)
        assert said.endswith("in no wave: browser2"), said
        said = gate.waves_partition_shards((("browser1", "browser2", "a"), ("a", "browser3", "b")),
                                           five)
        assert "in more than one wave: a" in said, said
        said = gate.waves_partition_shards((("browser1", "browser2", "a"), ("browser3", "b"),
                                            ("c",)), five)
        assert said.endswith("in a wave but not a shard: c"), said

    def test_a_gate_whose_waves_and_shards_differ_refuses_at_its_start(self, repo, tmp_path):
        """Checked at the gate's start: nothing is staged, snapshotted or run."""
        text = open(GATE, encoding="utf-8").read()
        line = 'WAVES = (("f", "browser2", "b"), ("g", "a", "e"), ("d", "browser1", "browser3", "c"))\n'
        assert text.count(line) == 1
        bad = tmp_path / "nmas-gate"
        bad.write_text(text.replace(line, 'WAVES = (("f", "b"), ("g", "a", "e"), '
                                          '("d", "browser1", "browser3", "c"))\n'))
        msg = tmp_path / "msg.txt"
        msg.write_text("Docs: two\n")
        r = subprocess.run([sys.executable, str(bad), "--repo", str(repo), "--message",
                            str(msg), "--expect", "Docs:"], capture_output=True, text=True,
                           env=ENV, timeout=60)
        assert r.returncode == 1, r.stdout + r.stderr
        assert r.stdout.strip() == ("nmas-gate: REFUSED at the waves: the shards (SHARDS) and "
                                    "the waves (WAVES) differ: in no wave: browser2"), r.stdout
        assert _commits(repo) == 1

    def test_a_failed_wave_stops_the_next_and_the_verdict_says_so(self, repo, tmp_path):
        """The operator, 2026-11-13: "If a wave fails, the next wave doesn't start; the verdict
        says "wave 2 not run: wave 1 failed"."""
        gate = _gate_module()
        runs = {s: (f"echo '{'1 failed, ' if s == 'b' else ''}3 passed in 0.10s';"
                    f" exit {1 if s == 'b' else 0}", str(tmp_path / f"{s}.out"))
                for s in gate.SHARDS}
        codes, _w, not_run = gate.run_in_waves(runs, gate.WAVES, str(repo), dict(os.environ))
        assert set(codes) == {"f", "browser2", "b"} and codes["b"] == 1, codes
        assert not (tmp_path / "g.out").exists() and not (tmp_path / "d.out").exists()
        assert not_run == "waves 2, 3 not run: wave 1 failed (b)", not_run
        line, refusal, out = gate.suite_verdict(runs, codes, not_run)
        assert "g: not run" in line and "d: not run" in line, line
        assert refusal.startswith("job b: ") and refusal.endswith(
            "; waves 2, 3 not run: wave 1 failed (b)"), refusal
        assert out == str(tmp_path / "b.out")
        # A last wave's failure has no wave after it to name; every wave passing, no refusal.
        last = dict(runs, c=("echo '1 failed in 0.1s'; exit 1", str(tmp_path / "c.out")),
                    b=("echo '3 passed in 0.10s'", str(tmp_path / "b.out")))
        codes, _w, not_run = gate.run_in_waves(last, gate.WAVES, str(repo), dict(os.environ))
        assert not_run == "" and set(codes) == set(gate.SHARDS) and codes["c"] == 1
        assert gate.suite_verdict(last, codes, not_run)[1].startswith("job c: ")
        ok = {s: ("echo '3 passed in 0.10s'", str(tmp_path / f"{s}.out")) for s in gate.SHARDS}
        codes, _w, not_run = gate.run_in_waves(ok, gate.WAVES, str(repo), dict(os.environ))
        assert gate.suite_verdict(ok, codes, not_run)[1] == ""

    def test_the_gate_s_own_scope_is_the_one_capped(self, tmp_path):
        gate = _gate_module()
        cases = {
            "0::/user.slice/user-1000.slice/" + AT_USER + "/app.slice/"
            "nmas-gate-20261113T030000.scope\n": "nmas-gate-20261113T030000.scope",
            "0::/user.slice/user-1000.slice/session-3.scope\n": "",
            "0::/user.slice/user-1000.slice/" + AT_USER + "/app.slice/code.service\n": "",
            "": ""}
        for text, want in cases.items():
            f = tmp_path / "cgroup"
            f.write_text(text)
            assert gate.own_scope(str(f)) == want, text
        assert gate.own_scope(str(tmp_path / "absent")) == ""

    def test_the_cap_is_set_for_this_boot_and_a_refusal_is_said(self):
        gate = _gate_module()
        asked = []

        def ran(code, err=""):
            def run(argv, **kw):
                asked.append(argv)
                return subprocess.CompletedProcess(argv, code, "", err)
            return run
        assert gate.cap_scope("g.scope", gate.WAVE_CAP, run=ran(0)) == ""
        assert asked[-1] == ["systemctl", "--user", "set-property", "--runtime", "g.scope",
                             f"MemoryMax={gate.WAVE_CAP}"]
        assert gate.cap_scope("g.scope", "infinity", run=ran(1, "Unit g.scope not loaded.")) \
            == "Unit g.scope not loaded."
        assert gate.cap_scope("g.scope", 1, run=ran(4)) == "systemctl exited 4"

    def test_the_waves_start_only_once_their_cap_is_set(self):
        gate = _gate_module()
        asked = []
        cap = lambda unit, value: asked.append((unit, value)) or ""  # noqa: E731
        got = gate.cap_for_waves(scope=lambda: "g.scope", before=lambda: "19000000000", cap=cap)
        assert got == ("g.scope", "19000000000", "") and asked == [("g.scope", gate.WAVE_CAP)]
        none = gate.cap_for_waves(scope=lambda: "", before=lambda: "x", cap=cap)
        assert none[2].startswith("this gate runs in no systemd user scope"), none
        refused = gate.cap_for_waves(scope=lambda: "g.scope", before=lambda: "max",
                                     cap=lambda u, v: "Access denied")
        assert "g.scope's MemoryMax could not be set to" in refused[2], refused
        assert refused[2].endswith("Access denied"), refused

    def test_the_cap_is_put_back_after_the_last_wave(self, repo, tmp_path):
        gate = _gate_module()
        t = tmp_path / "t"
        t.mkdir()
        runs = {s: (f"sleep 0.2; date +%s.%N > {t}/{s}.end", str(tmp_path / f"{s}.out"))
                for s in gate.SHARDS}
        asked = []

        def cap(unit, value):
            import time
            asked.append((unit, value, time.time()))
            return ""
        codes, words, _n = gate.run_in_waves(runs, gate.WAVES, str(repo), dict(os.environ),
                                         "g.scope", "19000000000", cap=cap)
        assert [a[:2] for a in asked] == [("g.scope", "19000000000")], asked
        assert asked[0][2] >= max(float((t / f"{s}.end").read_text()) for s in gate.SHARDS)
        assert words == "g.scope's cap put back to 19000000000"
        _c, unknown, _n = gate.run_in_waves({}, gate.WAVES, str(repo), dict(os.environ), "g.scope",
                                        "", cap=lambda u, v: asked.append(v) or "no")
        assert asked[-1] == "infinity" and "NOT put back (no)" in unknown, unknown

    def _gate_at(self, repo, tmp_path, gib, cgroup):
        """The real gate, no suite stood in, at *gib* GiB free and in the cgroup *cgroup*
        says (planted: no test caps the scope a real gate runs in)."""
        (repo / "modules").mkdir()
        (repo / "modules" / "x.py").write_text("X = 1\n")
        # CI's three files and an interpreter holding them, so step 3 passes as it does here.
        for name, text in (("requirements.lock", "Flask==3.0.2\n"),
                           ("requirements-ci.txt", "coverage==7.16.1\n"),
                           ("requirements-test.txt", "pytest-xdist==3.8.0\n")):
            (repo / name).write_text(text)
        py = tmp_path / "python"
        py.write_text("#!/bin/sh\ncase \"$*\" in *'pip list'*) printf 'flask==3.0.2\\n"
                      "coverage==7.16.1\\npytest-xdist==3.8.0\\n';; *) exit 0;; esac\n")
        py.chmod(0o755)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "code")
        (repo / "modules" / "x.py").write_text("X = 2\n")
        _stage(repo)
        meminfo = tmp_path / "meminfo"
        meminfo.write_text(f"MemTotal: 32000000 kB\nMemAvailable: {int(gib * 1024 * 1024)} kB\n")
        (tmp_path / "cgroup").write_text(cgroup)
        msg = tmp_path / "msg.txt"
        msg.write_text("Code: one\n\nThe suite: @SUITE@\n")
        env = {k: v for k, v in ENV.items() if k not in ("NMAS_GATE_SUITE", "NMAS_GATE_CEILING")}
        env.update(NMAS_MEMINFO=str(meminfo), NMAS_GATE_RATCHET=_suite(["x"]),
                   NMAS_GATE_CGROUP=str(tmp_path / "cgroup"))
        return subprocess.run([sys.executable, GATE, "--repo", str(repo), "--message", str(msg),
                               "--expect", "Code:", "--python", str(py)], capture_output=True,
                              text=True, env=env, timeout=120)

    SESSION = "0::/user.slice/user-1000.slice/session-3.scope\n"

    def test_under_the_waves_floor_the_gate_refuses_naming_the_ci_path(self, repo, tmp_path):
        """No suite starts: the memory is read first, and the refusal names the CI path."""
        r = self._gate_at(repo, tmp_path, 8, self.SESSION)
        assert r.returncode == 1 and "REFUSED at the memory" in r.stdout, r.stdout + r.stderr
        assert "MemAvailable 8.0 GiB" in r.stdout and "the CI path" in r.stdout, r.stdout
        assert "4. workers" not in r.stdout and "4. the suite:" not in r.stdout
        assert _commits(repo) == 2

    def test_in_the_waves_band_the_gate_caps_its_scope_first(self, repo, tmp_path):
        """15 GiB free: the gate takes the waves, and with no scope of its own to cap it
        refuses before any shard starts (where it has one, the cap is set; the test above)."""
        r = self._gate_at(repo, tmp_path, 15, self.SESSION)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "REFUSED at the waves' cap: this gate runs in no systemd user scope" in r.stdout
        assert "4. workers" not in r.stdout and _commits(repo) == 2

    def test_from_the_all_at_once_floor_the_ten_start_together_at_one_worker(self, repo,
                                                                            tmp_path):
        """30 GiB free (over the 29.0 GiB all-at-once floor for ten shards, the operator,
        2026-11-27: "all ten at once only at 1 worker a shard until a ten-shard gate peak is
        measured"): no waves, no cap asked; the ten shards start at once at 1 worker each (here
        each fails at once, the stand-in repository holding no scripts/nmas-test). At 21 GiB,
        all at once for the five, the ten take the waves (the test above's band)."""
        r = self._gate_at(repo, tmp_path, 30, self.SESSION)
        assert ("4. workers, from the memory available now: 1 worker(s) per shard, all 10 "
                "shards at once") in r.stdout, r.stdout + r.stderr
        assert "waves" not in r.stdout.split("4. workers", 1)[1].split("\n", 1)[0]
        assert "waves' cap" not in r.stdout
        assert "REFUSED at the suite" in r.stdout and _commits(repo) == 2


def test_the_browser_shards_and_only_they_require_a_browser():
    """C2412: step 4 runs each browser shard with NMAS_REQUIRE_BROWSER=1, as CI's tests step
    does, so a browser that cannot start fails there; the other shards leave it empty."""
    gate = _gate_module()
    assert "NMAS_REQUIRE_BROWSER={req}" in gate.SUITE
    assert {s: gate.browser_required(s) for s in gate.SHARDS} == {
        "browser1": "1", "browser2": "1", "browser3": "1", "a": "''", "b": "''", "c": "''",
        "d": "''", "e": "''", "f": "''", "g": "''"}


def test_a_skip_the_list_does_not_declare_refuses_the_gate(repo, tmp_path):
    """C2412, step 4d: the skip check's refusal stops the commit, naming it; with only the
    suite a stand-in (the gate's own tests), the step says it did not run."""
    r = _gate(repo, tmp_path, extra=())
    assert r.returncode == 0, r.stdout
    assert "4d. every skip declared: not run, the suite is a stand-in" in r.stdout
    (repo / "docs" / "a.md").write_text("three\n")
    _stage(repo)
    msg = tmp_path / "msg.txt"
    env = dict(ENV, NMAS_GATE_SUITE=_suite(["12 passed in 1.00s"]),
               NMAS_GATE_RATCHET=_suite(["Tests that assert nothing: 0"]),
               NMAS_GATE_ROOTFILES=_suite(["3 passed in 1.00s"]),
               NMAS_GATE_SKIP_CHECK=_suite(["nmas-skip-check: 1 skip(s) in 5 file(s), "
                                            "1 undeclared for gate"], rc=1))
    msg.write_text("Docs: three\n")
    r = subprocess.run([sys.executable, GATE, "--repo", str(repo), "--message", str(msg),
                        "--expect", "Docs:"], capture_output=True, text=True, env=env)
    assert r.returncode != 0 and "the declared skips" in r.stdout
    assert "1 undeclared for gate" in r.stdout and _commits(repo) == 2


def test_the_tests_of_root_s_real_files_failing_refuse_the_gate(repo, tmp_path):
    """C2455, step 4c: the unconfined run of the `real_root_files` tests is required (a code
    change: a docs-only commit's code is its parent's, and 4c says so)."""
    (repo / "tool.py").write_text("X = 1\n")
    _git(repo, "add", "tool.py")
    _git(repo, "commit", "-q", "-m", "a tool")
    (repo / "tool.py").write_text("X = 2\n")
    _stage(repo)
    msg = tmp_path / "msg.txt"
    msg.write_text("Docs: three\n")
    env = dict(ENV, NMAS_GATE_SUITE=_suite(["12 passed in 1.00s"]),
               NMAS_GATE_RATCHET=_suite(["Tests that assert nothing: 0"]),
               NMAS_GATE_ROOTFILES=_suite(["1 failed, 2 passed in 1.00s"], rc=1),
               NMAS_GATE_SKIP_CHECK=_suite(["nmas-skip-check: 0 skip(s)"]))
    r = subprocess.run([sys.executable, GATE, "--repo", str(repo), "--message", str(msg),
                        "--expect", "Docs:"], capture_output=True, text=True, env=env)
    assert r.returncode != 0 and "the tests of root's real files" in r.stdout


class TestCIsInterpreterHoldsWhatCIInstalls:
    """C594 (CI #537, 2026-10-09): the lock gained boto3, the gate's interpreter never did, and
    CI went red on what the gate had not run. The gate compares its interpreter's packages
    with the three files CI installs before the suite, and refuses a difference by name."""

    def _world(self, tmp_path, listed):
        for name, text in (("requirements.lock", "# a lock\nboto3==1.34.46\nFlask==3.0.2\n"),
                           ("requirements-ci.txt", "coverage==7.16.1\n"),
                           ("requirements-test.txt", "pytest-xdist==3.8.0\n")):
            (tmp_path / name).write_text(text, encoding="utf-8")
        py = tmp_path / "python"
        py.write_text("#!/bin/sh\ncat <<'EOF'\n" + "\n".join(listed) + "\nEOF\n", encoding="utf-8")
        py.chmod(0o755)
        return str(py), str(tmp_path)

    def test_a_matching_interpreter_has_no_difference(self, tmp_path):
        gate = _gate_module()
        py, repo = self._world(tmp_path, ["boto3==1.34.46", "flask==3.0.2", "coverage==7.16.1",
                                          "pytest_xdist==3.8.0", "pip==24.0"])
        assert gate.interpreter_differs(py, repo) == []

    def test_a_missing_and_a_moved_package_are_each_named(self, tmp_path):
        gate = _gate_module()
        py, repo = self._world(tmp_path, ["flask==3.0.3", "coverage==7.16.1",
                                          "pytest-xdist==3.8.0"])
        assert gate.interpreter_differs(py, repo) == [
            "boto3==1.34.46 is not installed", "Flask is 3.0.3, CI installs 3.0.2"]

    def test_the_gate_refuses_before_the_suite(self, repo, tmp_path):
        """The refusal runs the real gate against a planted interpreter missing a pin."""
        (tmp_path / "py").mkdir()
        py, planted = self._world(tmp_path / "py", ["flask==3.0.2"])
        for name in ("requirements.lock", "requirements-ci.txt", "requirements-test.txt"):
            (repo / name).write_text((tmp_path / "py" / name).read_text(encoding="utf-8"),
                                     encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "CI's three files")
        (repo / "docs" / "a.md").write_text("three\n")
        _stage(repo)
        msg = tmp_path / "msg.txt"
        msg.write_text("Docs: two\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "NMAS_GATE_SUITE"}
        r = subprocess.run([sys.executable, GATE, "--message", str(msg), "--expect", "Docs:",
                            "--repo", repo, "--python", py], capture_output=True, text=True,
                           env=env, timeout=60)
        assert r.returncode != 0
        assert "REFUSED at CI's interpreter" in r.stdout + r.stderr
        assert "boto3==1.34.46 is not installed" in r.stdout + r.stderr
        assert "the suite" not in (r.stdout + r.stderr).split("REFUSED")[0].split("3. ")[-1], \
            "it refuses before any suite runs"


class TestNothingIsPushedOnARedCi:
    """C791 (2026-10-15): three commits were pushed onto CI #791's red, the run never read.
    With --push the gate first reads CI's newest verdict on main (`nmas-ci-log main-ci`,
    replaced here by NMAS_GATE_CI_LOG) and refuses on red, naming the run, before anything is
    staged; the commit fixing it forward names that run with --fixes-red."""

    @pytest.fixture
    def pushing(self, repo, tmp_path):
        origin = tmp_path / "origin.git"
        _git(tmp_path, "init", "-q", "--bare", str(origin))
        _git(repo, "remote", "add", "origin", str(origin))
        _git(repo, "push", "-q", "-u", "origin", "HEAD")
        return origin

    @staticmethod
    def _verdict(state, n=791, rc=None):
        line = ('{"state": "%s", "run": {"run_number": %d, "head_sha": "5e7c0632e", '
                '"conclusion": "failure", "html_url": "https://ci.example/%d"}}' % (state, n, n))
        return f"echo '{line}'; exit {rc if rc is not None else (0 if state == 'green' else 3)}"

    def _run(self, repo, tmp_path, ci, *extra):
        _stage(repo)
        msg = tmp_path / "msg.txt"
        msg.write_text("Docs: two\n")
        env = dict(ENV, NMAS_GATE_SUITE=_suite(["12 passed in 1.00s"]), NMAS_GATE_CI_LOG=ci,
                   NMAS_GATE_RATCHET=_suite(["Tests that assert nothing: 0"]))
        return subprocess.run([sys.executable, GATE, "--repo", str(repo), "--message", str(msg),
                               "--expect", "Docs:", "--push", *extra], capture_output=True,
                              text=True, env=env)

    def test_green_pushes(self, repo, tmp_path, pushing):
        r = self._run(repo, tmp_path, self._verdict("green", 802))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "CI on main is green: #802" in r.stdout
        assert _git(pushing, "log", "-1", "--format=%s") == "Docs: two"

    def test_red_refuses_naming_the_run_and_stages_nothing(self, repo, tmp_path, pushing):
        before = _commits(repo)
        r = self._run(repo, tmp_path, self._verdict("red"))
        out = r.stdout + r.stderr
        assert r.returncode == 1
        assert "REFUSED at CI on main: CI on main is red: #791" in out
        assert "https://ci.example/791" in out and "--fixes-red 791" in out
        assert "1. the staged tree" not in out and _commits(repo) == before
        # The person staged a.md (`_run`); the refused gate leaves the index exactly so: it
        # stages nothing and unstages nothing (C2457).
        assert _git(repo, "diff", "--cached", "--name-only") == "docs/a.md"
        assert _git(pushing, "log", "-1", "--format=%s") == "base"

    def test_the_fix_forward_names_that_very_run(self, repo, tmp_path, pushing):
        r = self._run(repo, tmp_path, self._verdict("red"), "--fixes-red", "790")
        assert r.returncode == 1 and "--fixes-red 790 names another run" in r.stdout
        r = self._run(repo, tmp_path, self._verdict("red"), "--fixes-red", "791")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "fixes it forward" in r.stdout
        assert _git(pushing, "log", "-1", "--format=%s") == "Docs: two"

    def test_an_unreadable_verdict_refuses(self, repo, tmp_path, pushing):
        r = self._run(repo, tmp_path, "echo 'nmas-ci-log: GitHub could not be asked' >&2; exit 2")
        assert r.returncode == 1
        assert "CI's verdict on main could not be read" in r.stdout
        assert "GitHub could not be asked" in r.stdout

    def test_without_push_ci_is_not_asked(self, repo, tmp_path):
        _stage(repo)
        msg = tmp_path / "msg.txt"
        msg.write_text("Docs: two\n")
        env = dict(ENV, NMAS_GATE_SUITE=_suite(["12 passed in 1.00s"]),
                   NMAS_GATE_RATCHET=_suite(["Tests that assert nothing: 0"]),
                   NMAS_GATE_CI_LOG="echo asked > " + str(tmp_path / "asked"))
        r = subprocess.run([sys.executable, GATE, "--repo", str(repo), "--message", str(msg),
                            "--expect", "Docs:"], capture_output=True, text=True, env=env)
        assert r.returncode == 0 and not (tmp_path / "asked").exists()


class TestOnlyNamedPaths:
    """`--only PATH ...` (the operator, 2026-10-26): a commit that must leave a file out names
    what it holds, never hides the file from git (skip-worktree is refused by the hook). It
    stages exactly the named paths, refuses anything else staged, and lists the commit's
    contents before the suite; without it, the list is printed too, and a modified tracked
    file the session's Edit and Write tools did not touch (the edit ledger) is named."""

    @pytest.fixture
    def two(self, repo):
        (repo / "docs" / "b.md").write_text("b one\n")
        _git(repo, "add", "docs/b.md")                    # a.md's change stays uncommitted
        _git(repo, "commit", "-q", "-m", "b")
        (repo / "docs" / "b.md").write_text("b two\n")      # a second, unrelated change
        return repo

    def test_it_commits_exactly_the_named_paths_and_lists_them(self, two, tmp_path):
        before = _commits(two)
        r = _gate(two, tmp_path, extra=("--only", "docs/a.md"))
        assert r.returncode == 0, r.stdout + r.stderr
        assert ("1. the staged tree, as staged (the gate stages nothing, C2457): 1 file(s), "
                "each under docs/a.md") in r.stdout
        assert ("nmas-gate: 1b. the commit will contain 1 file(s):\n"
                "nmas-gate:      M docs/a.md\n"
                "nmas-gate: 1c. modified and left out of this commit: docs/b.md (check none of "
                "them belongs to it)\nnmas-gate: 2. the stage guard\n") in r.stdout
        assert _commits(two) == before + 1
        assert _git(two, "show", "--name-only", "--format=", "HEAD") == "docs/a.md"
        assert _git(two, "status", "--porcelain") == "M docs/b.md", "left as it was"

    def test_anything_else_staged_is_refused_and_nothing_committed(self, two, tmp_path):
        _git(two, "add", "docs/b.md")
        before = _commits(two)
        r = _gate(two, tmp_path, extra=("--only", "docs/a.md"))
        assert r.returncode == 1
        assert "REFUSED at stage: staged and not named by --only: ['docs/b.md']" in r.stdout
        assert _commits(two) == before

    def test_a_path_outside_the_repository_is_refused(self, two, tmp_path):
        r = _gate(two, tmp_path, extra=("--only", "../elsewhere.md"))
        assert r.returncode == 1 and "names a path outside" in r.stdout

    def test_without_only_the_list_names_what_the_ledger_did_not_see(self, two, tmp_path):
        ledger = two / ".git" / "nmas-edited-paths"
        ledger.write_text("docs/a.md\n")
        r = _gate(two, tmp_path)
        assert r.returncode == 0, r.stdout + r.stderr
        assert ("nmas-gate: 1b. the commit will contain 2 file(s):\n"
                "nmas-gate:      M docs/a.md\nnmas-gate:      M docs/b.md\n") in r.stdout
        assert "not touched by this session's Edit or Write tools: docs/b.md (" in r.stdout
        assert ledger.read_text() == "", "a committed path leaves the ledger"

    def test_with_only_a_named_path_the_ledger_did_not_see_is_named(self, two, tmp_path):
        """The operator, 2026-10-26: an --only list is built from the files the work changed
        and checked against the edit ledger; a named file no Edit or Write touched is said,
        and a modified file left out of the commit is said."""
        ledger = two / ".git" / "nmas-edited-paths"
        ledger.write_text("docs/b.md\n")
        r = _gate(two, tmp_path, extra=("--only", "docs/a.md"))
        assert r.returncode == 0, r.stdout + r.stderr
        assert ("1c. named, and not touched by this session's Edit or Write tools: docs/a.md "
                "(") in r.stdout
        assert "1c. modified and left out of this commit: docs/b.md" in r.stdout
        ledger.write_text("docs/a.md\n")
        (two / "docs" / "a.md").write_text("a three\n")
        r = _gate(two, tmp_path, extra=("--only", "docs/a.md", "docs/b.md"))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "left out of this commit" not in r.stdout
        assert "named, and not touched by this session's Edit or Write tools: docs/b.md (" \
            in r.stdout

    def test_a_file_edited_again_while_the_suite_ran_keeps_its_ledger_line(self, two, tmp_path):
        """2026-10-26: three documents edited while a gate's suite ran were taken out of the
        ledger at its commit, and the next gate's 1c named them as untouched by this session.
        A committed path leaves the ledger only when the working tree still holds it as
        committed."""
        ledger = two / ".git" / "nmas-edited-paths"
        ledger.write_text("docs/a.md\ndocs/b.md\n")
        again = f"echo 'a, edited during the run' > {two / 'docs' / 'a.md'}; " \
                "echo '12 passed in 1.00s'"
        r = _gate(two, tmp_path, suite=again, extra=("--only", "docs/a.md", "docs/b.md"))
        assert r.returncode == 0, r.stdout + r.stderr
        assert _git(two, "status", "--porcelain") == "M docs/a.md", "the later edit is kept"
        assert ledger.read_text() == "docs/a.md\n", "b left as committed; a edited again"

    def test_without_a_ledger_nothing_is_named(self, two, tmp_path):
        r = _gate(two, tmp_path)
        assert r.returncode == 0 and "not touched by this session" not in r.stdout


# --- C2365: the commit is judged by the parent commit's hooks ---------------------------------

#: The parent's commit-msg hook: it refuses a message without APPROVED, through a check the
#: hook calls from the checks' own copy, as the real hook does (`$CHECKS/scripts/...`).
STRICT_HOOK = """#!/bin/sh
ROOT="$(git rev-parse --show-toplevel)"
CHECKS="${NMAS_CHECKS_ROOT:-$ROOT}"
exec sh "$CHECKS/scripts/check" "$1"
"""
STRICT_CHECK = 'grep -q APPROVED "$1" || { echo "refused by the strict check" >&2; exit 1; }\n'
LOOSE = "#!/bin/sh\nexit 0\n"


@pytest.fixture
def judged(tmp_path, monkeypatch):
    """A repository whose committed hook is strict; a snapshot worktree whose staged change
    weakens the hook and its check; and the working tree's own hooks folder weakened too (an
    installed symlink, as on the laptop), so only the parent's copy can refuse."""
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k, raising=False)
    for k, v in (("GIT_AUTHOR_NAME", "T"), ("GIT_AUTHOR_EMAIL", "t@example.com"),
                 ("GIT_COMMITTER_NAME", "T"), ("GIT_COMMITTER_EMAIL", "t@example.com")):
        monkeypatch.setenv(k, v)
    r = tmp_path / "repo"
    (r / "scripts" / "hooks").mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(r))
    (r / "scripts" / "hooks" / "commit-msg").write_text(STRICT_HOOK)
    (r / "scripts" / "hooks" / "commit-msg").chmod(0o755)
    (r / "scripts" / "check").write_text(STRICT_CHECK)
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "--no-verify", "-m", "the strict hook")
    parent = _git(r, "rev-parse", "HEAD")
    # The working tree's hook loosened and installed: before C2365, the gate ran this one.
    (r / "scripts" / "hooks" / "commit-msg").write_text(LOOSE)
    os.symlink("../../scripts/hooks/commit-msg", r / ".git" / "hooks" / "commit-msg")
    snap = tmp_path / "snap"
    _git(r, "worktree", "add", "-q", "--detach", str(snap), parent)
    (snap / "scripts" / "hooks" / "commit-msg").write_text(LOOSE)
    (snap / "scripts" / "check").write_text("exit 0\n")
    _git(snap, "add", "-A")
    return {"repo": str(r), "snap": str(snap), "parent": parent, "tmp": tmp_path}


def _message(tmp, text):
    p = tmp / "commit-message.txt"
    p.write_text(text)
    return str(p)


def test_a_commit_weakening_the_hook_is_refused_by_the_parent_s_hook(judged):
    gate = _gate_module()
    r = gate.commit_judged_by_parent(judged["repo"], judged["snap"], judged["parent"],
                                     _message(judged["tmp"], "Loosen the hook\n"))
    assert r.returncode != 0, r.stdout + r.stderr
    assert "refused by the strict check" in r.stderr
    assert _git(judged["snap"], "rev-parse", "HEAD") == judged["parent"], "no commit was made"


def test_with_what_the_parent_s_hook_asks_the_same_commit_is_made(judged):
    gate = _gate_module()
    r = gate.commit_judged_by_parent(judged["repo"], judged["snap"], judged["parent"],
                                     _message(judged["tmp"], "Loosen the hook\n\nAPPROVED\n"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert _git(judged["snap"], "rev-parse", "HEAD^") == judged["parent"]


class TestTheCommitRefusalIsShownWhole:
    """C2388, C2847: step 7 showed `(stderr or stdout)[:4000]`, so a refusal on stdout was
    dropped whenever stderr held anything, and one printed after a long listing was cut off."""

    LISTING = "\n".join(f"  red      tests/test_x.py::test_{i} (new): failed on the parent"
                        for i in range(120))

    def _r(self, stdout, stderr):
        import subprocess
        return subprocess.CompletedProcess(["git", "commit"], 1, stdout, stderr)

    def test_a_refusal_after_a_long_listing_is_shown_first(self, tmp_path):
        gate = _gate_module()
        refusal = "nmas-bypass-scan: REFUSED: tests/test_x.py:9 a mock of the module under test"
        said = gate.commit_refusal(self._r("", self.LISTING + "\n" + refusal), str(tmp_path))
        assert len(self.LISTING) > gate.REFUSAL_SHOWN
        assert refusal in said and said.index(refusal) < said.index("  red      tests/")

    def test_a_refusal_on_stdout_is_shown_while_stderr_holds_a_file_list(self, tmp_path):
        gate = _gate_module()
        refusal = "nmas-red-green: REFUSED: tests/test_x.py::test_y passed on the parent"
        said = gate.commit_refusal(
            self._r(refusal + "\n", "nmas-stage-guard: 3 staged file(s), 0 new:\nM  a.py\n"),
            str(tmp_path))
        assert refusal in said

    def test_both_streams_are_kept_whole_in_the_file_it_names(self, tmp_path):
        gate = _gate_module()
        said = gate.commit_refusal(self._r("OUT-LINE", self.LISTING + "\nERR-END"),
                                   str(tmp_path))
        path = tmp_path / gate.COMMIT_REFUSAL
        assert str(path) in said
        kept = path.read_text(encoding="utf-8")
        assert "OUT-LINE" in kept and "ERR-END" in kept and self.LISTING in kept


def test_the_commit_s_hooks_get_the_gate_s_browser_first_on_path(judged, monkeypatch):
    """C4381: the commit's hooks run red-green, which runs a new browser test on the parent;
    with the laptop's PATH alone its confined run found the snap Firefox, which cannot start
    there, so the test read "skipped" and the commit was refused. The commit step gives the
    hooks the gate's own Firefox first on PATH, as the suite's step does."""
    gate = _gate_module()
    # The laptop's own PATH, without the gate's browser: the pre-gate's hook run already puts
    # BROWSER_DIR first, which would hide the commit step's own omission.
    monkeypatch.setenv("PATH", os.pathsep.join(
        p for p in os.environ.get("PATH", "").split(os.pathsep)
        if not p.startswith(gate.BROWSER_DIR)))
    seen, real = [], gate.git

    def recording(*args, **kw):
        if "commit" in args:
            seen.append((kw.get("env") or {}).get("PATH", ""))
        return real(*args, **kw)
    monkeypatch.setattr(gate, "git", recording)
    gate.commit_judged_by_parent(judged["repo"], judged["snap"], judged["parent"],
                                 _message(judged["tmp"], "Loosen the hook\n\nAPPROVED\n"))
    assert seen, "the commit ran"
    assert seen[0].split(os.pathsep)[:2] == [gate.BROWSER_DIR,
                                            os.path.join(gate.BROWSER_DIR, "firefox")], seen[0]


def test_the_parent_s_worktree_is_removed_whatever_happens(judged, tmp_path, monkeypatch):
    # Its own temporary folder (C2389's shape): in the shared one, another worker's gate makes
    # its own judge folder between the commit and the count (2026-11-04, once C2457's gates ran
    # beside it).
    own = tmp_path / "own-tmp"
    own.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(own))
    gate = _gate_module()
    gate.commit_judged_by_parent(judged["repo"], judged["snap"], judged["parent"],
                                 _message(judged["tmp"], "Loosen the hook\n"))
    listed = _git(judged["repo"], "worktree", "list", "--porcelain")
    assert gate.JUDGE_PREFIX not in listed
    assert sorted(p for p in os.listdir(tempfile.gettempdir())
                  if p.startswith(gate.JUDGE_PREFIX) and
                  os.path.isdir(os.path.join(tempfile.gettempdir(), p, "tree"))) == []


def test_the_gate_s_commit_step_uses_it():
    """Step 7 commits through `commit_judged_by_parent` with the gate's start commit, never a
    plain `git commit` in the snapshot (parsed, not matched as text)."""
    import ast
    tree = ast.parse(open(GATE, encoding="utf-8").read())
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    names = {getattr(n.func, "id", None) for n in calls}
    assert "commit_judged_by_parent" in names
    plain = [n for n in calls if getattr(n.func, "id", None) == "git" and len(n.args) > 1 and
             isinstance(n.args[1], ast.Constant) and n.args[1].value == "commit"]
    assert plain == [], "a plain git commit runs the working tree's hook (C2365)"


# ── C2457: the index as staged, and the gate's own code from the base commit ─────────────────

def _quiet_env(**extra):
    env = dict(ENV, NMAS_GATE_SUITE=_suite(["12 passed in 1.00s"]),
               NMAS_GATE_RATCHET=_suite(["Tests that assert nothing: 0"]))
    env.pop("NMAS_GATE_FROM_BASE", None)
    env.update(extra)
    return env


def _run_gate(gate, repo, tmp_path, *extra, env=None):
    msg = tmp_path / "msg.txt"
    msg.write_text("Docs: two\n")
    return subprocess.run([sys.executable, str(gate), "--repo", str(repo), "--message", str(msg),
                           "--expect", "Docs:", *extra], capture_output=True, text=True,
                          env=env or _quiet_env())


class TestTheIndexAsStaged:
    """The gate judges the index exactly as staged and stages nothing itself (C2457, the
    operator, 2026-11-04): it once ran `git add -A`, which takes in every change, and with
    --only re-staged each named file whole, undoing a part staged with `git apply --cached`."""

    def test_nothing_staged_is_refused_and_nothing_staged_for_it(self, repo, tmp_path):
        r = _run_gate(GATE, repo, tmp_path)
        assert r.returncode == 1 and "REFUSED at stage: nothing is staged" in r.stdout
        assert _git(repo, "diff", "--cached", "--name-only") == "" and _commits(repo) == 1

    def test_a_named_path_not_staged_is_refused(self, repo, tmp_path):
        r = _run_gate(GATE, repo, tmp_path, "--only", "docs/a.md")
        assert r.returncode == 1
        assert "named by --only and not staged: ['docs/a.md']" in r.stdout and _commits(repo) == 1

    def test_a_part_of_a_file_is_committed_as_staged_and_the_rest_left(self, repo, tmp_path):
        """The operator's split (2026-11-04): one hunk staged with `git apply --cached`; the
        commit holds exactly it, and the file's other change stays in the working tree."""
        body = "".join(f"line {i}\n" for i in range(1, 30))
        (repo / "docs" / "a.md").write_text(body)
        _git(repo, "add", "docs/a.md")
        _git(repo, "commit", "-q", "-m", "thirty lines")
        (repo / "docs" / "a.md").write_text(body.replace("line 2\n", "line two\n")
                                            .replace("line 28\n", "line twenty-eight\n"))
        patch = _git(repo, "diff", "-U1", "--", "docs/a.md")
        first = patch.split("\n@@", 2)
        part = tmp_path / "part.patch"
        part.write_text(first[0] + "\n@@" + first[1] + "\n")
        _git(repo, "apply", "--cached", str(part))
        r = _run_gate(GATE, repo, tmp_path, "--only", "docs/a.md")
        assert r.returncode == 0, r.stdout + r.stderr
        shown = _git(repo, "show", "HEAD:docs/a.md")
        assert "line two" in shown and "line twenty-eight" not in shown
        assert "line twenty-eight" in (repo / "docs" / "a.md").read_text()


class TestTheGateRunsTheBaseCommitsCode:
    """C2457, red then green (the operator's ruling, 2026-11-04): a planted, uncommitted edit
    that loosens a check in the working tree's gate must not change another commit's verdict.
    The temporary repository commits a copy of this gate (with stand-ins for the two helpers it
    loads from its own folder); its working tree's copy is then loosened (`verdict` passes
    every run) and left unstaged, and a docs change is staged and gated with a failing suite."""

    @pytest.fixture
    def gated(self, tmp_path):
        r = tmp_path / "gated"
        (r / "docs").mkdir(parents=True)
        (r / "scripts").mkdir()
        _git(tmp_path, "init", "-q", str(r))
        (r / "docs" / "a.md").write_text("one\n")
        (r / "scripts" / "nmas-gate").write_text(open(GATE, encoding="utf-8").read())
        (r / "scripts" / "nmas-stage-guard").write_text("import sys\nsys.exit(0)\n")
        (r / "scripts" / "nmas-workers").write_text("def hold_full(who):\n    return None\n")
        _git(r, "add", "-A")
        _git(r, "commit", "-q", "-m", "base")
        (r / "docs" / "a.md").write_text("two\n")
        _git(r, "add", "docs/a.md")
        gate = r / "scripts" / "nmas-gate"
        src = gate.read_text(encoding="utf-8")
        loose = src.replace("def verdict(path, rc):\n",
                            "def verdict(path, rc):\n    return None\n\n\ndef _was(path, rc):\n", 1)
        assert loose != src
        gate.write_text(loose)
        return r

    def _failing(self, **extra):
        return _quiet_env(NMAS_GATE_SUITE=_suite(["1 failed, 11 passed in 1.00s"], rc=1), **extra)

    def test_a_loosened_working_tree_gate_does_not_change_another_commits_verdict(
            self, gated, tmp_path):
        r = _run_gate(gated / "scripts" / "nmas-gate", gated, tmp_path, env=self._failing())
        assert r.returncode == 1, r.stdout + r.stderr
        assert "0. the gate's own code is the base commit's" in r.stdout
        assert "REFUSED at the suite" in r.stdout and _commits(gated) == 1
        assert "return None" in (gated / "scripts" / "nmas-gate").read_text(), "left as it was"
        assert _git(gated, "diff", "--cached", "--name-only") == "docs/a.md"

    def test_the_control_the_loosened_gate_run_as_itself_passes_the_failing_suite(
            self, gated, tmp_path):
        """The planted edit is a real loosening: with the launcher bypassed (the marker the base
        run carries), the working tree's copy commits over a failing suite."""
        r = _run_gate(gated / "scripts" / "nmas-gate", gated, tmp_path,
                      env=self._failing(NMAS_GATE_FROM_BASE="bypassed"))
        assert r.returncode == 0, r.stdout + r.stderr
        assert _commits(gated) == 2

    def test_a_commit_changing_the_gate_s_code_gets_a_second_pass_by_its_own(self, gated, tmp_path):
        """A commit that changes the gate's own code (here its stage guard, now refusing) is
        named as such, and its own guard, run by the second pass on the commit's tree (here
        the temporary repository's working tree stands for the snapshot), refuses what the
        base's passed: a refusal, since CI runs the commit's own code (C2457)."""
        (gated / "scripts" / "nmas-stage-guard").write_text(
            "import sys\nprint('own guard: refused')\nsys.exit(1)\n")
        g = _gate_module()
        assert g.gate_code_changed(["scripts/nmas-stage-guard", "docs/a.md"]) == [
            "scripts/nmas-stage-guard"]
        refusals, flags = g.second_pass(str(gated), str(gated), str(tmp_path / "none.msg"), [],
                                        sys.executable, ["scripts/nmas-stage-guard"], False)
        assert any("the commit's own stage guard refuses what the base's passed" in x
                   and "own guard: refused" in x for x in refusals), refusals
        assert flags == []

    def test_c2396_the_commit_s_own_hooks_missing_or_passing_are_said(self, gated, tmp_path,
                                                                      monkeypatch):
        """C2396 (the operator, 2026-11-04): the gate judges by the base's hooks and runs the
        commit's own, flagging them missing; when they pass, the pass is noted, so a refusal by
        the base's at step 7 says the commit's own are weaker."""
        g = _gate_module()
        base = tmp_path / "base"
        (base / "scripts" / "hooks").mkdir(parents=True)
        (base / "scripts" / "hooks" / "commit-msg").write_text("#!/bin/sh\nexit 0\n")
        monkeypatch.setattr(g, "BASE_TREE", str(base))
        msg = tmp_path / "m.txt"
        msg.write_text("Docs: two\n")
        _r, flags = g.second_pass(str(gated), str(gated), str(msg), [], sys.executable,
                                  ["scripts/hooks/commit-msg"], False)
        assert any("commit-msg hook is MISSING where the base has one" in f for f in flags)
        _exe = gated / "scripts" / "hooks" / "commit-msg"
        _exe.parent.mkdir(parents=True, exist_ok=True)
        _exe.write_text("#!/bin/sh\nexit 0\n")
        _exe.chmod(0o755)
        _r, flags = g.second_pass(str(gated), str(gated), str(msg), [], sys.executable,
                                  ["scripts/hooks/commit-msg"], False)
        assert g.OWN_HOOKS_PASSED in flags and not any("MISSING" in f for f in flags)

    def test_the_base_run_takes_the_marker_out_of_what_it_starts(self, gated, tmp_path):
        """The base's run removes its marker from its environment, so a gate its suite starts
        (the gate's own tests) runs its own launcher again."""
        seen = tmp_path / "seen"
        r = _run_gate(gated / "scripts" / "nmas-gate", gated, tmp_path,
                      env=_quiet_env(NMAS_GATE_SUITE=f"env > {seen}; "
                                     + _suite(["12 passed in 1.00s"])))
        assert r.returncode == 0, r.stdout + r.stderr
        assert "NMAS_GATE_FROM_BASE" not in seen.read_text()


# ───────────────────────────────── the deploy bar (the operator's decision, 2026-11-11)

def _harness(tmp_path, *, fail_on=None, down_rc=0, last="harness_checks: 9 passed in 4.1s"):
    """Step 4e's two commands, standing in for the container harness (NMAS_GATE_HARNESS and
    NMAS_GATE_HARNESS_DOWN): each call logged in order to *tmp_path*/harness.log; the check on
    the Python *fail_on* fails, naming itself in its last line; down exits *down_rc*."""
    log = tmp_path / "harness.log"
    check = (f"echo 'check {{version}}' >> {log}; "
             + (f"if [ '{{version}}' = '{fail_on}' ]; then echo 'FAILED harness_checks on "
                f"{{version}}'; exit 1; fi; " if fail_on else "")
             + f"echo '{last}'")
    down = f"echo down >> {log}; echo 'down said its piece'; exit {down_rc}"
    return {"NMAS_GATE_HARNESS": check, "NMAS_GATE_HARNESS_DOWN": down}, log


class TestTheHarnessStep:
    """Step 4e (the operator, 2026-11-11: "Confirm the gate runs everything CI runs, including
    the two container-harness jobs. If not, add what's missing to the gate"): CI's harness job
    on each Python of its matrix, each check followed by down whatever happened; a failure
    refuses the gate with nothing committed, naming the run's last line."""

    def _gate(self, repo, tmp_path, env):
        _stage(repo)
        return _run_gate(GATE, repo, tmp_path, env=_quiet_env(**env))

    def test_both_pythons_run_in_turn_each_followed_by_down_and_it_commits(self, repo, tmp_path):
        env, log = _harness(tmp_path)
        r = self._gate(repo, tmp_path, env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert log.read_text().split("\n")[:-1] == ["check 3.5", "down", "check 3.9", "down"]
        assert "4e. the container harness on Python 3.5, unconfined" in r.stdout
        assert "4e. the container harness on Python 3.9, unconfined" in r.stdout
        assert _commits(repo) == 2

    def test_a_planted_harness_failure_refuses_naming_its_last_line_and_still_downs(
            self, repo, tmp_path):
        env, log = _harness(tmp_path, fail_on="3.5")
        r = self._gate(repo, tmp_path, env)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "REFUSED at the container harness on Python 3.5: it exited 1" in r.stdout
        assert "FAILED harness_checks on 3.5" in r.stdout
        assert "nmas-gate-harness-3.5.out" in r.stdout
        assert log.read_text().split("\n")[:-1] == ["check 3.5", "down"], "down, then stop"
        assert _commits(repo) == 1

    def test_the_second_python_failing_refuses_too(self, repo, tmp_path):
        env, log = _harness(tmp_path, fail_on="3.9")
        r = self._gate(repo, tmp_path, env)
        assert r.returncode == 1 and "REFUSED at the container harness on Python 3.9" in r.stdout
        assert log.read_text().split("\n")[:-1] == ["check 3.5", "down", "check 3.9", "down"]
        assert _commits(repo) == 1

    def test_a_down_that_fails_refuses(self, repo, tmp_path):
        env, _log = _harness(tmp_path, down_rc=2)
        r = self._gate(repo, tmp_path, env)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "REFUSED at the container harness's down after Python 3.5: it exited 2" in r.stdout
        assert _commits(repo) == 1

    def test_the_bound_fires_stops_the_run_by_its_group_and_refuses(self, repo, tmp_path):
        env, log = _harness(tmp_path)
        env["NMAS_GATE_HARNESS"] = f"echo started >> {log}; sleep 60 & wait"
        env["NMAS_GATE_HARNESS_BOUND"] = "1"
        import time
        began = time.monotonic()
        r = self._gate(repo, tmp_path, env)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "the bound of 1 s fired" in r.stdout and _commits(repo) == 1
        assert time.monotonic() - began < 30, "the sleep in the run's group was stopped"
        assert log.read_text().split("\n")[:-1] == ["started", "down"]

    def test_a_stand_in_suite_without_a_harness_stand_in_does_not_run_it(self, repo, tmp_path):
        r = self._gate(repo, tmp_path, {})
        assert r.returncode == 0, r.stdout + r.stderr
        assert "4e. the container harness: not run, the suite is a stand-in" in r.stdout

    def test_a_docs_only_commit_does_not_run_it(self, repo, tmp_path):
        (repo / "tests").mkdir()
        with open(os.path.join(ROOT, "tests", "doc_tests.py"), encoding="utf-8") as fh:
            (repo / "tests" / "doc_tests.py").write_text(fh.read())
        _git(repo, "add", "tests/doc_tests.py")
        _git(repo, "commit", "-q", "-m", "the rule")
        env, log = _harness(tmp_path)
        r = self._gate(repo, tmp_path, env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "4e. the container harness: not run, docs only" in r.stdout
        assert not log.exists()

    def test_the_step_is_cis_harness_job(self):
        """The gate's two commands are ci.yml's `harness` job's two steps, on its matrix's
        Pythons (a floor: the job and both steps found)."""
        import yaml
        g = _gate_module()
        with open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8") as fh:
            job = yaml.safe_load(fh)["jobs"]["harness"]
        assert tuple(job["strategy"]["matrix"]["python"]) == g.HARNESS_PYTHONS
        runs = [s["run"].strip() for s in job["steps"] if "nmas-harness" in str(s.get("run"))]
        assert runs == ["scripts/nmas-harness check --python ${{ matrix.python }}",
                        "scripts/nmas-harness down"], runs
        assert g.HARNESS.format(py="", version="${{ matrix.python }}").strip() == runs[0]
        assert g.HARNESS_DOWN.format(py="").strip() == runs[1]


def _deploy_module():
    import importlib.machinery
    import importlib.util
    path = os.path.join(ROOT, "scripts", "nmas-deploy")
    loader = importlib.machinery.SourceFileLoader("nmas_deploy_for_gate_test", path)
    spec = importlib.util.spec_from_loader("nmas_deploy_for_gate_test", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class TestTheVerdictIsRecorded:
    """Step 9 (the operator, 2026-11-11: "The gate records its verdict for the sha (a recorded
    file, like the local-runner verdicts), and nmas-deploy accepts it in place of GitHub's"):
    with --push, one JSON note on the pushed commit under refs/notes/nmas-gate, that ref pushed
    to origin; a refused gate records nothing."""

    @pytest.fixture
    def pushing(self, repo, tmp_path):
        origin = tmp_path / "origin.git"
        _git(tmp_path, "init", "-q", "--bare", str(origin))
        _git(repo, "remote", "add", "origin", str(origin))
        _git(repo, "push", "-q", "-u", "origin", "HEAD")
        return origin

    GREEN = TestNothingIsPushedOnARedCi._verdict("green", 802)

    def _push(self, repo, tmp_path, harness_env, **extra):
        _stage(repo)
        env = _quiet_env(NMAS_GATE_CI_LOG=self.GREEN, **harness_env, **extra)
        return _run_gate(GATE, repo, tmp_path, "--push", env=env)

    @staticmethod
    def _note(origin, sha):
        r = subprocess.run(["git", "--git-dir", str(origin), "notes", "--ref=refs/notes/nmas-gate",
                            "show", sha], capture_output=True, text=True, env=ENV)
        return json.loads(r.stdout) if r.returncode == 0 else None

    def test_the_pushed_commit_carries_its_verdict_on_origin(self, repo, tmp_path, pushing):
        env, _log = _harness(tmp_path)
        r = self._push(repo, tmp_path, env)
        assert r.returncode == 0, r.stdout + r.stderr
        sha = _git(repo, "rev-parse", "HEAD")
        note = self._note(pushing, sha)
        assert note is not None, r.stdout
        assert (note["schema"], note["sha"], note["state"], note["scope"]) == (1, sha, "passed",
                                                                                "full")
        assert note["tree"] == _git(repo, "rev-parse", "HEAD^{tree}")
        assert note["base"] == _git(repo, "rev-parse", "HEAD^")
        assert set(note) == {"schema", "sha", "tree", "base", "state", "scope", "steps",
                             "workers", "python", "host", "at", "gate"}
        numbers = [s["number"] for s in note["steps"]]
        assert numbers[:4] == ["1", "2", "2b", "3"] and "4" in numbers and numbers[-1] == "8"
        harness = [s for s in note["steps"] if s["number"] == "4e"]
        assert [s["name"] for s in harness] == ["the container harness on Python 3.5",
                                                "the container harness on Python 3.9"]
        assert all(s["result"].startswith("passed in ") and "harness_checks: 9 passed" in
                   s["result"] for s in harness)
        assert note["host"] == "workstation"
        import re
        assert re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", note["at"])
        assert "9. the gate's verdict" in r.stdout and "recorded and pushed" in r.stdout

    def test_nothing_personal_is_in_the_note(self, repo, tmp_path, pushing):
        home = os.path.expanduser("~")
        env, _log = _harness(tmp_path, last=f"read {home}/x and {repo}/y")
        r = self._push(repo, tmp_path, env, NMAS_GATE_HOST_LABEL="laptop.example.com")
        assert r.returncode == 0, r.stdout + r.stderr
        text = json.dumps(self._note(pushing, _git(repo, "rev-parse", "HEAD")))
        assert home not in text and str(repo) not in text
        assert "<home>/x" in text and "<checkout>/y" in text
        assert '"host": "workstation"' in text, "a name that is not a label is never written"

    def test_a_label_is_written_as_given(self, repo, tmp_path, pushing):
        env, _log = _harness(tmp_path)
        r = self._push(repo, tmp_path, env, NMAS_GATE_HOST_LABEL="gate-laptop")
        assert r.returncode == 0, r.stdout + r.stderr
        assert self._note(pushing, _git(repo, "rev-parse", "HEAD"))["host"] == "gate-laptop"

    def test_a_refused_gate_records_nothing(self, repo, tmp_path, pushing):
        env, _log = _harness(tmp_path, fail_on="3.9")
        r = self._push(repo, tmp_path, env)
        assert r.returncode == 1
        refs = _git(pushing, "for-each-ref", "refs/notes/")
        assert refs == "" and "9. the gate's verdict" not in r.stdout

    def test_without_push_nothing_is_recorded(self, repo, tmp_path, pushing):
        env, _log = _harness(tmp_path)
        _stage(repo)
        r = _run_gate(GATE, repo, tmp_path, env=_quiet_env(**env))
        assert r.returncode == 0, r.stdout + r.stderr
        assert _git(repo, "for-each-ref", "refs/notes/") == ""
        assert "9. the gate's verdict: not recorded, nothing was pushed" in r.stdout

    def test_a_note_origin_refuses_exits_3_with_the_commit_pushed_and_the_command(
            self, repo, tmp_path, pushing):
        hook = pushing / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nwhile read old new ref; do case $ref in refs/notes/*) "
                        "echo 'notes refused here' >&2; exit 1;; esac; done\nexit 0\n")
        hook.chmod(0o755)
        env, _log = _harness(tmp_path)
        r = self._push(repo, tmp_path, env)
        assert r.returncode == 3, r.stdout + r.stderr
        assert "NOTE NOT PUSHED" in r.stdout and "notes refused here" in r.stdout
        assert "git push origin refs/notes/nmas-gate" in r.stdout
        assert _git(pushing, "rev-parse", "HEAD") == _git(repo, "rev-parse", "HEAD")

    def test_a_second_commit_adds_its_note_beside_the_first(self, repo, tmp_path, pushing):
        env, _log = _harness(tmp_path)
        assert self._push(repo, tmp_path, env).returncode == 0
        first = _git(repo, "rev-parse", "HEAD")
        (repo / "docs" / "a.md").write_text("three\n")
        r = self._push(repo, tmp_path, env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert self._note(pushing, first)["sha"] == first
        assert self._note(pushing, _git(repo, "rev-parse", "HEAD"))["base"] == first

    def test_nmas_deploy_reads_the_gates_note_as_passed_with_the_harness_run(
            self, repo, tmp_path, pushing):
        """The two ends of one record: what the gate writes, nmas-deploy's `gate_verdict`
        reads as passed, its tree its commit's, and its step 4e covering the harness."""
        env, _log = _harness(tmp_path)
        assert self._push(repo, tmp_path, env).returncode == 0
        g, d = _gate_module(), _deploy_module()
        assert (g.NOTES_REF, g.NOTE_SCHEMA) == (d.GATE_NOTES_REF, d.GATE_NOTE_SCHEMA)
        host = tmp_path / "host"
        _git(tmp_path, "clone", "-q", str(pushing), str(host))
        sha = _git(repo, "rev-parse", "HEAD")
        gv = d.gate_verdict(str(host), sha)
        assert gv["state"] == "passed", gv
        assert d.gate_harness(gv)[0] is True


class TestAWorktreeLackingTheLocalFiles:
    """C3006: a gate run in a worktree outside the main checkout copied the local files
    (`SNAPSHOT_LOCAL`) from the worktree, which had none, so the publication and lab-hosts
    checks were skipped and the run was refused at its skip check after the whole suite (12
    minutes). The gate now asks first, naming each file the main checkout holds and the
    worktree lacks."""

    def test_each_file_the_main_checkout_holds_and_the_worktree_lacks_is_named(
            self, repo, tmp_path):
        g = _gate_module()
        (repo / "setup.cfg").write_text("[x]\n")
        wt = tmp_path / "elsewhere"
        _git(repo, "worktree", "add", "-q", "--detach", str(wt))
        main, lacking = g.local_files_lacking(str(wt))
        assert os.path.realpath(main) == os.path.realpath(repo) and lacking == ["setup.cfg"]
        assert g.local_files_lacking(str(repo)) == ("", []), "the main checkout lacks nothing"
        (wt / "setup.cfg").write_text("[x]\n")
        assert g.local_files_lacking(str(wt))[1] == [], "a worktree holding it lacks nothing"

    def test_the_gate_refuses_before_the_stage_guard_and_any_suite(self, repo, tmp_path):
        (repo / "setup.cfg").write_text("[x]\n")
        wt = tmp_path / "elsewhere"
        _git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
        (wt / "docs" / "a.md").write_text("three\n")
        r = _gate(wt, tmp_path)
        assert r.returncode == 1, r.stdout + r.stderr
        assert "REFUSED at the local files: this checkout" in r.stdout, r.stdout
        assert "lacks setup.cfg, which the main checkout" in r.stdout
        assert "2. the stage guard" not in r.stdout and "3. " not in r.stdout, r.stdout

    def test_nmas_worktree_links_them_and_the_gate_then_lacks_nothing(self, repo, tmp_path):
        """The other half of C3006's fix: `scripts/nmas-worktree` makes the worktree outside
        the checkout and links in each local file the main checkout holds (never a copy)."""
        import importlib.machinery
        import importlib.util
        path = os.path.join(ROOT, "scripts", "nmas-worktree")
        loader = importlib.machinery.SourceFileLoader("nmas_worktree", path)
        spec = importlib.util.spec_from_loader("nmas_worktree", loader)
        wt_mod = importlib.util.module_from_spec(spec)
        loader.exec_module(wt_mod)
        (repo / "setup.cfg").write_text("[x]\n")
        wt = tmp_path / "elsewhere"
        assert wt_mod.main([str(wt), "--detach"], repo=str(repo)) == 0
        assert os.path.islink(wt / "setup.cfg")
        assert os.path.realpath(wt / "setup.cfg") == os.path.realpath(repo / "setup.cfg")
        assert _gate_module().local_files_lacking(str(wt))[1] == []
        inside = repo / "inner"
        assert wt_mod.main([str(inside)], repo=str(repo)) == 2, "never inside the checkout"
        assert not inside.exists()
