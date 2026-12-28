"""P.4 step 4: nmas-deploy moves the host only to a commit CI passed.

Driven through `main()` against a real bare "origin" and a clone, with the
GitHub API, the restart and the health check injected. HEAD is asserted
UNMOVED on every refusal: a refusal that had already fast-forwarded would be
the defect it exists to prevent.
"""

import importlib.machinery
import importlib.util
import json
import os
import re
import stat
import subprocess
import textwrap

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CI_YML = textwrap.dedent("""\
    name: ci
    on:
      push:
        paths-ignore: ["docs/**", "**/*.md"]
    jobs: {}
    """)


def _script():
    path = os.path.join(ROOT, "scripts", "nmas-deploy")
    loader = importlib.machinery.SourceFileLoader("nmas_deploy", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def _git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True,
                          check=True, env=env).stdout.strip()


def _commit(repo, files, message):
    for rel, text in files.items():
        path = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def world(tmp_path):
    """origin (bare) <- dev (pushes) ; host (the deployed clone)."""
    origin, dev, host = (str(tmp_path / n) for n in ("origin.git", "dev", "host"))
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
    subprocess.run(["git", "clone", "-q", origin, dev], check=True, capture_output=True)
    _git(dev, "checkout", "-q", "-b", "main")
    base = _commit(dev, {".github/workflows/ci.yml": CI_YML, "app.py": "v = 1\n"}, "base")
    _git(dev, "push", "-q", "origin", "main")
    subprocess.run(["git", "clone", "-q", "-b", "main", origin, host], check=True, capture_output=True)
    _git(host, "remote", "set-url", "origin", "github-nmas:owner/repo.git")
    _git(host, "config", "remote.origin.pushurl", origin)
    os.makedirs(os.path.join(host, "data"))

    class W:
        pass
    w = W()
    w.origin, w.dev, w.host, w.base = origin, dev, host, base

    def advance(files, message="change"):
        sha = _commit(dev, files, message)
        _git(dev, "push", "-q", "origin", "main")
        return sha
    w.advance = advance
    return w


def _fetch_from_real_origin(world):
    """The host's origin URL is a GitHub-shaped alias (for the slug); fetch
    through the real bare repository the test built."""
    _git(world.host, "config", "remote.origin.url", world.origin)


def _run(world, runs_by_sha, passed=(), offline=False, suite_rc=0, health="fresh",
         reachable=True, restart_fails=False, ready=(True, "test: sudo authorised"),
         wait=False, host_check=None, operations=None, to=None, setup=None, units=None,
         store=None, override=None, readiness=None, seen=None, jobs=None, extra=(),
         smoke=None, windows=None):
    """*units*: ``(restart_unit, unit_of)`` for the checkout's other units (C1404); by default
    none is installed here, as on a host without the ZTP responder.

    *readiness* (C2514): ``readiness(n, now)`` gives the fields /health adds (``ready``,
    ``warming``, ``not_ready``) at its n-th answer since the restart, *now* the fake clock;
    None answers with none of them, as a version from before C2465 does. *seen* collects the
    module, the fake clock and how many readiness answers were given."""
    mod = _script()
    if setup:
        setup(mod)              # e.g. the venv's paths in a temporary folder (section 8.4)
    calls = []

    def get(path):
        calls.append(path)
        if not reachable:
            return 0, None, "URLError: timed out"
        if "/jobs" in path:
            # A run's jobs (C2753: the container harness jobs a local green needs).
            return 200, {"jobs": list(jobs or [])}, ""
        if "head_sha=" in path:
            sha = path.split("head_sha=")[1].split("&")[0]
            # A SHA listed as `passed` answers its own query with a passing
            # run: the gate asks about each ancestor by SHA (2026-09-28).
            runs = runs_by_sha.get(sha, _run_entry(sha) if sha in passed else [])
            # A function of how many times CI was asked: a run that MOVES
            # while --wait follows it.
            runs = runs(sum(1 for c in calls if "head_sha=" in c)) if callable(runs) else runs
            return 200, {"workflow_runs": runs}, ""
        return 200, {"workflow_runs": [{"head_sha": s, "path": ".github/workflows/ci.yml",
                                        "status": "completed", "conclusion": "success"}
                                       for s in passed]}, ""

    # slug_of reads the URL; the fetch needs the real path. Give git both.
    real_remote = mod.git

    def git(repo, *args, check=True):
        if args[:2] == ("remote", "get-url"):
            return "github-nmas:owner/repo.git"
        return real_remote(repo, *args, check=check)
    mod.git = git
    _fetch_from_real_origin(world)

    class Out:
        returncode = suite_rc
        stdout = "3942 passed" if suite_rc == 0 else "1 failed, 3941 passed"

    now = [1_800_000_000.0]
    def clock():
        now[0] += 0.25
        return now[0]
    def sleep(seconds):
        now[0] += seconds
    restarted = []

    def restart():
        if restart_fails:
            raise subprocess.CalledProcessError(1, "systemctl", stderr="Unit not found")
        restarted.append(now[0])

    def unit():
        """systemd: MainPID 100 before the restart, 200 after, unless the
        restart never happened (`unchanged_pid`)."""
        pid = 200 if (restarted and health != "unchanged_pid") else 100
        return {"MainPID": pid, "start": "Sat 2026-09-26 20:14:42.123456 UTC"}

    def fake_health():
        """What /health answers. `fresh`: the target, from the new pid, with
        an app start time 0.9 s BEFORE the restart was issued (the /proc bias
        the operator measured: identity must not depend on it). `stale`: the
        OLD commit. `foreign_pid`: answered by a process that is not the
        service's MainPID. `missing`: no /health."""
        running = _git(world.host, "rev-parse", "HEAD")
        early = mod.iso_ms((restarted[-1] if restarted else now[0]) - 0.9)
        if health == "missing":
            return 404, None
        if health == "stale":
            return 200, {"commit": world.base, "started_at": early, "pid": unit()["MainPID"]}
        if health == "foreign_pid":
            return 200, {"commit": running, "started_at": early, "pid": 999}
        body = {"commit": running, "started_at": early, "pid": unit()["MainPID"]}
        if readiness is not None and restarted:
            answers[0] += 1
            body.update(readiness(answers[0], now[0]))
        return 200, body
    answers = [0]
    if seen is not None:
        seen.update(mod=mod, now=now, answers=answers)

    code = mod.main(["--repo", world.host] + (["--offline"] if offline else [])
                    + (["--wait"] if wait else []) + (["--to", to] if to else [])
                    + (["--override-ci-red", override] if override is not None else [])
                    + list(extra),
                    get=get, run=lambda *a, **k: Out(), restart=restart,
                    health=fake_health, clock=clock, sleep=sleep, unit=unit,
                    ready=lambda: ready, host_check=host_check or (lambda repo: None),
                    operations=operations or (lambda: ("clear", [])),
                    restart_unit=(units or (None, None))[0] or (lambda u: pytest.fail(u)),
                    unit_of=(units or (None, None))[1] or (lambda u: {"MainPID": 0, "start": "",
                                                                      "load": "not-found"}),
                    store=store, smoke=smoke if smoke is not None else _green_smoke,
                    windows=windows or (lambda repo, now: ("", "")))
    return code, restarted, calls


#: The smoke check a deploy runs after a `--wait` deploy (C4075), green, and what it was asked:
#: the real check (`scripts/nmas-post-deploy-check`) reads a running app this harness has not.
SMOKED = []


def _green_smoke(repo, target, local_account_off=False):
    SMOKED.append({"target": target, "local_account_off": local_account_off})
    return True, "SMOKE OK"


def _record(world):
    """The deploy record's rows (data/deploy_audit.jsonl), as the fast lane's tests read them."""
    with open(os.path.join(world.host, "data", "deploy_audit.jsonl"), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _run_entry(sha, conclusion="success", status="completed"):
    return [{"head_sha": sha, "path": ".github/workflows/ci.yml", "status": status,
             "conclusion": conclusion, "created_at": "2026-09-26T00:00:00Z",
             "html_url": f"https://github.com/owner/repo/actions/runs/{sha[:6]}"}]


def _head(world):
    return _git(world.host, "rev-parse", "HEAD")


class TestARollbackTakesItsTwinsVerdict:
    """C1669 (the operator, 2026-10-25): a rollback is a revert whose TREE is that of a commit
    this checkout was deployed at, and whose CI passed. It takes that verdict, named with both
    shas, instead of waiting for its own CI; the equality is the trees' hashes, read by the
    tool. A twin never deployed here, a twin CI did not pass, and a target whose own CI FAILED
    each take nothing."""

    @staticmethod
    def _revert(world, sha):
        _git(world.dev, "revert", "--no-edit", sha)
        _git(world.dev, "push", "-q", "origin", "main")
        return _git(world.dev, "rev-parse", "HEAD")

    @staticmethod
    def _tree(world, sha):
        return _git(world.dev, "rev-parse", f"{sha}^{{tree}}")

    def test_a_revert_to_a_deployed_tree_deploys_now_on_its_twins_verdict(self, world, capsys):
        bad = world.advance({"docs/a.md": "a docs-only change\n"}, "bad")
        code, _, _ = _run(world, {bad: _run_entry(bad)})
        assert code == 0 and _head(world) == bad, "floor: bad is deployed"
        rev = self._revert(world, bad)
        assert self._tree(world, rev) == self._tree(world, world.base), "floor: the tree is base's"
        code, _, _ = _run(world, {rev: _run_entry(rev, conclusion=None, status="in_progress"),
                                  world.base: _run_entry(world.base)})
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == rev, out
        assert "CI's verdict REUSED" in out and world.base[:10] in out and rev[:10] in out
        assert "own CI: pending" in out

    def test_a_new_tree_waits_for_its_own_ci_whatever_was_deployed_before(self, world, capsys):
        """An ordinary new commit (a tree no deploy here had) is never deployed on an earlier
        commit's pass, however many this checkout ran."""
        bad = world.advance({"docs/a.md": "x\n"}, "bad")
        _run(world, {bad: _run_entry(bad)})
        new = world.advance({"app.py": "v = 3\n"}, "a new change")
        code, _, _ = _run(world, {new: _run_entry(new, conclusion=None, status="in_progress"),
                                  bad: _run_entry(bad), world.base: _run_entry(world.base)})
        out = capsys.readouterr().out
        assert code == 7 and _head(world) == bad and "REUSED" not in out, out

    def test_a_twin_this_checkout_never_ran_lends_nothing(self, world, capsys):
        """t1's tree comes back, but the host was never AT t1: its CI pass says nothing about
        what this host ran."""
        t1 = world.advance({"docs/a.md": "one\n"}, "t1")
        t2 = world.advance({"docs/a.md": "two\n"}, "t2")
        rev = self._revert(world, t2)
        assert self._tree(world, rev) == self._tree(world, t1), "floor: the tree is t1's"
        code, _, _ = _run(world, {rev: _run_entry(rev, conclusion=None, status="in_progress"),
                                  t1: _run_entry(t1), t2: _run_entry(t2)})
        assert code == 7 and _head(world) == world.base, capsys.readouterr().out

    def test_a_twin_ci_did_not_pass_lends_nothing(self, world, capsys):
        bad = world.advance({"docs/a.md": "x\n"}, "bad")
        _run(world, {bad: _run_entry(bad)})
        rev = self._revert(world, bad)
        code, _, _ = _run(world, {rev: _run_entry(rev, conclusion=None, status="in_progress"),
                                  world.base: _run_entry(world.base, conclusion="failure")})
        assert code == 7 and _head(world) == bad, capsys.readouterr().out

    def test_a_target_whose_own_ci_failed_is_refused_whatever_its_twin_says(self, world,
                                                                             capsys):
        bad = world.advance({"docs/a.md": "x\n"}, "bad")
        _run(world, {bad: _run_entry(bad)})
        rev = self._revert(world, bad)
        code, _, _ = _run(world, {rev: _run_entry(rev, conclusion="failure"),
                                  world.base: _run_entry(world.base)})
        out = capsys.readouterr().out
        assert code == 1 and _head(world) == bad and "REUSED" not in out, out


class TestTheGate:
    def test_a_passing_run_deploys(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {sha: _run_entry(sha)})
        assert code == 0 and _head(world) == sha and restarted

    def test_a_failed_run_refuses_and_names_it(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {sha: _run_entry(sha, "failure")})
        err = capsys.readouterr().err
        assert code == 1 and _head(world) == world.base and not restarted
        assert sha[:10] in err and "failure" in err and "actions/runs" in err

    def test_a_running_run_refuses(self, world):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha, None, "in_progress")})
        assert code == 7 and _head(world) == world.base      # PENDING (C124)

    def test_wait_follows_a_running_run_and_deploys_when_it_passes(self, world, capsys):
        """--wait (the operator, 2026-09-28): 35 "still running" refusals
        across 19 waits was a retry loop. The tool follows the run instead,
        printing what it is doing, and the gate is the same gate."""
        sha = world.advance({"app.py": "v = 2\n"})
        moving = {sha: lambda asked: (_run_entry(sha) if asked >= 4
                                      else _run_entry(sha, None, "in_progress"))}
        code, restarted, calls = _run(world, moving, wait=True)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted
        assert sum(1 for c in calls if "head_sha=" in c) == 4
        assert out.count("waiting ") == 2, out
        assert "typically 13.5 to 19.5 min" in out and "of at most 2900 s" in out
        assert "waited " in out and "CI passed" in out

    def test_a_wait_deploy_runs_the_smoke_check_expecting_the_local_account_off(
            self, world, capsys):
        """C4075 (the operator, 2026-11-25: "a --wait deploy runs the smoke check with
        --expect-local-account-off and reverts the deploy if it's red"): green, it deploys
        and the check was asked of the release now running, with the flag."""
        sha = world.advance({"app.py": "v = 2\n"})
        SMOKED.clear()
        code, restarted, _calls = _run(world, {sha: _run_entry(sha)}, wait=True)
        assert code == 0 and _head(world) == sha and restarted, capsys.readouterr()
        assert SMOKED == [{"target": sha, "local_account_off": True}], SMOKED
        assert _record(world)[-1]["smoke"]["ok"] is True

    def test_a_wait_deploy_whose_smoke_is_red_is_reverted(self, world, capsys):
        """C4075: a red smoke after a `--wait` deploy puts the previous release back, as the
        fast lane's did, and says so."""
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _calls = _run(
            world, {sha: _run_entry(sha)}, wait=True,
            smoke=lambda repo, target, local_account_off=False: (
                False, "SMOKE FAILED: local account: on (setting on)"))
        err = capsys.readouterr().err
        assert code == 5 and _head(world) == world.base, err
        assert len(restarted) == 2, "restarted on the new release, then on the one put back"
        assert "the smoke check was RED, so it was reverted" in err, err
        assert _record(world)[-1]["reverted"]["to"] == world.base

    def test_wait_stops_at_the_bound_and_says_so(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {sha: _run_entry(sha, None, "in_progress")},
                                  wait=True)
        err = capsys.readouterr().err
        assert code == 7 and _head(world) == world.base and not restarted
        assert "still PENDING after waiting" in err and "the bound, 2900 s" in err

    def test_wait_ends_at_once_on_a_failure(self, world, capsys):
        """The gate is unchanged: a run that fails while followed refuses."""
        sha = world.advance({"app.py": "v = 2\n"})
        failing = {sha: lambda asked: (_run_entry(sha, "failure") if asked >= 2
                                       else _run_entry(sha, None, "in_progress"))}
        code, restarted, calls = _run(world, failing, wait=True)
        assert code == 1 and _head(world) == world.base and not restarted
        assert sum(1 for c in calls if "head_sha=" in c) == 2

    def test_without_wait_a_running_run_still_refuses_at_once(self, world):
        """The control: --wait is opt-in, and the default is unchanged."""
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, calls = _run(world, {sha: _run_entry(sha, None, "in_progress")})
        assert code == 7 and sum(1 for c in calls if "head_sha=" in c) == 1

    def test_a_cancelled_run_is_not_a_pass(self, world):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha, "cancelled")})
        assert code == 8 and _head(world) == world.base      # CANCELLED (C124)

    def test_github_unreachable_is_could_not_ask_and_refuses(self, world, capsys):
        world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {}, reachable=False)
        assert code == 2 and _head(world) == world.base and not restarted
        assert "--offline" in capsys.readouterr().err


class TestNoRunFound:
    """Exit 2, never a pass: the old Jenkins ci_gate's shape, refused."""

    def test_no_run_and_code_changed_is_refused(self, world, capsys):
        world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {}, passed=[world.base])
        assert code == 2 and _head(world) == world.base
        assert "app.py" in capsys.readouterr().err

    def test_no_run_and_no_passing_ancestor_is_refused(self, world):
        world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {}, passed=[])
        assert code == 2 and _head(world) == world.base

    def test_a_docs_only_push_passes_on_its_ancestors_run(self, world, capsys):
        sha = world.advance({"docs/NOTE.md": "x\n", "README.md": "y\n"})
        code, _, _ = _run(world, {}, passed=[world.base])
        assert code == 0 and _head(world) == sha
        assert "paths-ignore" in capsys.readouterr().out


class TestAPushJustMadeWaitsForItsRun:
    """C1721: `--wait` run seconds after a push refused "no CI run for ..." because GitHub had
    not registered the run yet (2026-10-25). It now asks again for a bounded time, about 2.5x
    the measured registration delay, before a missing run is refused."""

    @staticmethod
    def _late(sha, appears, passes):
        """GitHub's runs for *sha*: none before the *appears*-th question, running before the
        *passes*-th, then passed."""
        def runs(n):
            if n < appears:
                return []
            return _run_entry(sha) if n >= passes else _run_entry(sha, conclusion=None,
                                                                  status="in_progress")
        return runs

    def test_a_run_registered_after_the_first_question_is_followed_to_its_pass(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {sha: self._late(sha, appears=4, passes=6)},
                                  passed=[world.base], wait=True)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted, out
        assert f"for GitHub to register a run for {sha[:10]}" in out
        assert 10 <= _record(world)[-1]["waited_for_run_s"] <= 11   # one poll, the clock's steps

    def test_without_wait_a_missing_run_is_refused_at_once(self, world):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, calls = _run(world, {sha: self._late(sha, appears=4, passes=4)},
                              passed=[world.base])
        assert code == 2 and _head(world) == world.base
        assert "waited_for_run_s" not in _record(world)[-1]

    def test_a_run_never_registered_is_refused_at_the_bound_saying_how_long(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, calls = _run(world, {}, passed=[world.base], wait=True)
        err = capsys.readouterr().err
        assert code == 2 and _head(world) == world.base
        waited = _record(world)[-1]["waited_for_run_s"]
        assert 30 <= waited <= 31, waited                  # three polls, the clock's steps
        assert (f"GitHub registered no run for {sha[:10]} in {waited} s of waiting (the bound, "
                "30 s,") in err, err
        assert err.rstrip().endswith("was it pushed? Refused.") and ".." not in err, err
        own = [c for c in calls if f"head_sha={sha}" in c]
        assert len(own) == 1 + 1 + 3, own     # the verdict, then one question a poll

    def test_github_unreachable_is_not_waited_for(self, world, capsys):
        world.advance({"app.py": "v = 2\n"})
        code, _, calls = _run(world, {}, passed=[world.base], wait=True, reachable=False)
        assert code == 2 and _head(world) == world.base
        assert "register a run" not in capsys.readouterr().out
        assert "waited_for_run_s" not in _record(world)[-1]

    def test_the_bound_is_about_two_and_a_half_times_the_measured_delay(self):
        mod = _script()
        assert 2.2 <= mod.REGISTER_BOUND_S / 12 <= 2.8, mod.REGISTER_BOUND_S
        assert mod.REGISTER_BOUND_S // mod.REGISTER_POLL_S <= 3, "three more calls at most"


class TestTheWalkAsksEachAncestor:
    """The operator's finding, 2026-09-28: 4ec7ffb (docs only) on 6991b32
    (#148 passed) was refused with "no passing ancestor within 100 commits".
    The old walk tested ancestors against ONE filtered listing of passing
    runs, and that message described a search it never made. Each ancestor
    is now asked about by SHA, named with what was found, and the walk stops
    at the first commit that HAS runs."""

    def test_the_operators_shape_deploys_and_names_what_it_asked(self, world, capsys):
        """green, docs, green, docs: the target's parent passed."""
        world.advance({"app.py": "v = 2\n"}, "e986e66: green")
        world.advance({"docs/NOTE.md": "x\n"}, "6fc7b59: docs")
        green = world.advance({"app.py": "v = 3\n"}, "6991b32: green")
        sha = world.advance({"docs/OPEN.md": "y\n"}, "4ec7ffb: docs")
        code, _, calls = _run(world, {}, passed=[green, world.base])
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert f"Asked: {sha[:10]}: no run; {green[:10]}: run #? passed." in out
        assert not any("status=success" in c for c in calls), "the filtered listing is not asked"

    def test_two_docs_only_commits_in_a_row_deploy(self, world, capsys):
        green = world.advance({"app.py": "v = 2\n"}, "green")
        d1 = world.advance({"docs/A.md": "a\n"}, "docs 1")
        d2 = world.advance({"docs/B.md": "b\n"}, "docs 2")
        code, _, _ = _run(world, {}, passed=[green])
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == d2, out
        assert f"{d2[:10]}: no run; {d1[:10]}: no run; {green[:10]}: run #? passed" in out

    def test_a_failed_code_commit_stops_the_walk_before_an_older_pass(self, world, capsys):
        """The dangerous direction: never walk past a failure to an older pass."""
        world.advance({"app.py": "v = 2\n"}, "green")
        bad = world.advance({"app.py": "v = 666\n"}, "failing code")
        world.advance({"docs/X.md": "x\n"}, "docs on top")
        code, _, calls = _run(world, {bad: _run_entry(bad, "failure")},
                              passed=[world.base])
        err = capsys.readouterr().err
        # A definite FAILURE, never "could not ask" (the operator, 2026-10-01: #241
        # failed, and the docs-only commit on top read could_not_ask).
        assert code == 1 and _head(world) == world.base
        assert err.startswith("FAILED:") or "FAILED:" in err
        assert f"the nearest ancestor with one, {bad[:10]}, failed: run #? concluded failure" in err
        assert not any(world.base in c for c in calls), "it never asked past the failure"

    def test_a_cancelled_commit_is_no_verdict_and_the_walk_goes_on(self, world, capsys):
        """A cancelled run is "no verdict, keep walking", never "could not ask".
        A CODE commit passed over that way still refuses, on its change."""
        bad = world.advance({"app.py": "v = 2\n"}, "superseded")
        world.advance({"docs/X.md": "x\n"}, "docs")
        code, _, _ = _run(world, {bad: _run_entry(bad, "cancelled")}, passed=[world.base])
        err = capsys.readouterr().err
        assert code == 2 and "cancelled (no verdict: keep walking)" in err
        assert "changes more than ignored paths" in err

    def test_two_cancelled_then_a_failure_is_the_failure(self, world, capsys):
        """The operator's exact case: 5e394aa (docs) on b14b470 (#241 failed) on
        6a5689f and cf4bfda (cancelled). The walk meets the failure first."""
        c1 = world.advance({"app.py": "v = 2\n"}, "cancelled one")
        c2 = world.advance({"app.py": "v = 3\n"}, "cancelled two")
        bad = world.advance({"app.py": "v = 4\n"}, "failed")
        world.advance({"docs/X.md": "x\n"}, "docs")
        code, _, _ = _run(world, {c1: _run_entry(c1, "cancelled"), c2: _run_entry(c2, "cancelled"),
                                  bad: _run_entry(bad, "failure")}, passed=[world.base])
        err = capsys.readouterr().err
        assert code == 1 and f"{bad[:10]}, failed" in err

    def test_a_cancelled_docs_commit_walks_on_to_a_pass(self, world, capsys):
        """A docs commit whose own run was cancelled is no verdict: the walk
        reaches the pass beneath, and the docs-only change deploys."""
        d1 = world.advance({"docs/A.md": "a\n"}, "docs, run cancelled")
        world.advance({"docs/B.md": "b\n"}, "docs on top")
        code, _, _ = _run(world, {d1: _run_entry(d1, "cancelled")}, passed=[world.base])
        assert code == 0, capsys.readouterr().err

    def test_a_running_code_commit_is_pending_so_wait_can_follow_it(self, world, capsys):
        running = world.advance({"app.py": "v = 2\n"}, "still running")
        world.advance({"docs/X.md": "x\n"}, "docs")
        code, _, _ = _run(world, {running: _run_entry(running, None, "in_progress")})
        assert code == 7 and "is still running" in capsys.readouterr().err

    @staticmethod
    def _numbered(sha, *spec):
        return [dict(_run_entry(sha, c, s)[0], run_number=n, run_attempt=1, id=36367580000 + n,
                     html_url=f"https://github.com/owner/repo/actions/runs/{n}")
                for n, c, s in spec]

    def test_a_pass_beside_main_s_own_live_run_deploys_naming_both(self, world, capsys):
        """C3395 (2026-11-12): the branch's run passed the exact sha and main's own run, started by
        the fast-forward, was still running; the deploy waited 803 s, then refused at its bound
        once. The completed pass deploys, naming the live run and what a red from it means."""
        sha = world.advance({"app.py": "v = 2\n"}, "passed on its branch")
        code, _, _ = _run(world, {sha: self._numbered(sha, (1655, "success", "completed"),
                                                      (1659, None, "in_progress"))})
        said = capsys.readouterr()
        words = said.out + said.err
        assert code == 0, words
        assert "run #1655" in words and "#1659" in words and "CI disagrees" in words

    def test_a_failure_after_the_pass_refuses_though_a_run_is_live(self, world, capsys):
        """The dangerous direction holds beside a live run: the latest completed run failed."""
        sha = world.advance({"app.py": "v = 2\n"}, "passed, then failed")
        code, _, _ = _run(world, {sha: self._numbered(sha, (10, "success", "completed"),
                                                      (11, "failure", "completed"),
                                                      (12, None, "in_progress"))})
        assert code != 0, capsys.readouterr().err

    def test_a_code_commit_with_no_run_is_passed_over_and_its_change_refuses(self, world, capsys):
        """No run is only expected for ignored paths: the diff from the pass
        names the code change the walk passed over."""
        world.advance({"app.py": "v = 2\n"}, "code, no run")
        world.advance({"docs/X.md": "x\n"}, "docs")
        code, _, _ = _run(world, {}, passed=[world.base])
        err = capsys.readouterr().err
        assert code == 2 and "app.py" in err and "Asked:" in err

    def test_past_the_bound_it_refuses_naming_every_commit_it_asked(self, world, capsys):
        mod = _script()
        for n in range(mod.WALK_BOUND + 1):
            world.advance({f"docs/N{n}.md": "x\n"}, f"docs {n}")
        code, _, calls = _run(world, {}, passed=[world.base])
        err = capsys.readouterr().err
        asked = sum(1 for c in calls if "head_sha=" in c)
        assert code == 2 and asked == mod.WALK_BOUND + 1
        assert f"none of the {mod.WALK_BOUND + 1} commit(s) asked about has one" in err
        assert err.count(": no run") == mod.WALK_BOUND + 1

    def test_the_bound_comes_from_the_measured_streak(self):
        assert _script().WALK_BOUND == 10       # 2.5x the longest streak, 4 (2026-09-28)


class TestNothingChanged:
    """The operator's finding, 2026-09-28: an empty commit (41a4149, the
    corrected message for 17e9c7d) changes no file, so GitHub starts no run,
    and the gate refused it saying it "changes more than ignored paths: []".
    The empty case had fallen out of a rule written for the non-empty one."""

    def _empty_commit(self, world, message="corrected message"):
        _git(world.dev, "commit", "-q", "--allow-empty", "-m", message)
        _git(world.dev, "push", "-q", "origin", "main")
        return _git(world.dev, "rev-parse", "HEAD")

    def test_an_empty_commit_on_a_green_one_deploys_by_tree_identity(self, world, capsys):
        green = world.advance({"app.py": "v = 2\n"}, "green")
        sha = self._empty_commit(world)
        code, _, _ = _run(world, {}, passed=[green])
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "tree is IDENTICAL" in out and green[:10] in out

    def test_an_empty_commit_on_a_commit_ci_never_saw_is_refused(self, world, capsys):
        """The dangerous direction: an unchanged tree proves nothing unless
        the tree it matches is one CI PASSED."""
        world.advance({"app.py": "v = 2\n"}, "never verified")
        self._empty_commit(world)
        code, _, _ = _run(world, {}, passed=[world.base])
        assert code == 2 and _head(world) == world.base
        assert "app.py" in capsys.readouterr().err

    def test_a_revert_to_a_green_tree_is_the_same_code_and_deploys(self, world):
        """Tree identity, not an empty diff of one commit: a change and its
        revert leave the green tree, which is what CI verified."""
        green = world.advance({"app.py": "v = 2\n"}, "green")
        world.advance({"app.py": "v = 3\n"}, "change")
        sha = world.advance({"app.py": "v = 2\n"}, "revert")
        code, _, _ = _run(world, {}, passed=[green])
        assert code == 0 and _head(world) == sha

    def test_the_gate_decides_the_empty_case_before_the_ignore_rule(self):
        src = open(os.path.join(ROOT, "scripts", "nmas-deploy")).read()
        gate = src[src.index("# No run for the target."):]
        assert gate.index("^{{tree}}") < gate.index("only_ignored(changed")


class TestTheIgnoreRuleComesFromAGreenCommit:
    """The operator's question, 2026-09-26: whose paths-ignore decides a
    no-run push? Read at the target, a commit that widens it to '**' produces
    no run and would be called expected."""

    WIDE = CI_YML.replace('["docs/**", "**/*.md"]', '["**"]')

    def test_a_commit_widening_paths_ignore_is_refused(self, world, capsys):
        world.advance({".github/workflows/ci.yml": self.WIDE, "app.py": "v = 2\n"})
        code, _, _ = _run(world, {}, passed=[world.base])
        assert code == 2 and _head(world) == world.base
        assert "app.py" in capsys.readouterr().err

    def test_a_workflow_change_is_never_ignorable(self, world):
        """Even when the GREEN commit's own patterns would ignore it."""
        yml_ignored = CI_YML.replace('["docs/**", "**/*.md"]', '["docs/**", "**/*.md", "**/*.yml"]')
        green = world.advance({".github/workflows/ci.yml": yml_ignored}, "green, ignores yml")
        world.advance({".github/workflows/ci.yml": yml_ignored + "# edited\n"}, "workflow edit")
        code, _, _ = _run(world, {}, passed=[green])
        assert code == 2

    def test_with_no_filter_at_the_green_commit_a_docs_commit_needs_its_own_run(self, world):
        """C1287 (2026-10-18): ci.yml filters no path, so every push has a run of its own. A
        commit with none, whose green ancestor filters nothing, is refused even when it
        changes only docs; with its own passing run it deploys."""
        unfiltered = CI_YML.replace('    paths-ignore: ["docs/**", "**/*.md"]\n', "")
        assert "paths-ignore" not in unfiltered
        green = world.advance({".github/workflows/ci.yml": unfiltered}, "green, no filter")
        sha = world.advance({"docs/x.md": "y\n"}, "docs only")
        code, _, _ = _run(world, {}, passed=[green])
        assert code == 2 and _head(world) == world.base
        code, _, _ = _run(world, {}, passed=[sha, green])
        assert code == 0 and _head(world) == sha

    def test_the_floor_a_docs_change_still_passes(self, world):
        yml_ignored = CI_YML.replace('["docs/**", "**/*.md"]', '["docs/**", "**/*.md", "**/*.yml"]')
        green = world.advance({".github/workflows/ci.yml": yml_ignored}, "green")
        sha = world.advance({"docs/x.md": "y\n", "config.yml": "a: 1\n"}, "docs and a yml")
        code, _, _ = _run(world, {}, passed=[green])
        assert code == 0 and _head(world) == sha


class TestOffline:
    def test_a_failing_suite_here_refuses(self, world, capsys):
        world.advance({"app.py": "v = 2\n"})
        code, _, calls = _run(world, {}, offline=True, suite_rc=1)
        assert code == 3 and _head(world) == world.base and calls == []

    def test_the_suite_runs_in_a_checkout_of_the_target(self, world):
        """A tree with no .git failed /health's test on every commit, so
        --offline could never pass (2026-09-26). The suite must see what a
        deploy runs: a git checkout whose HEAD is the target."""
        sha = world.advance({"app.py": "v = 2\n"})
        _fetch_from_real_origin(world)
        _git(world.host, "fetch", "-q", "origin")
        seen = {}

        def spy(argv, cwd=None, **_kw):
            seen["cwd"] = cwd
            seen["head"] = subprocess.run(["git", "-C", cwd, "rev-parse", "HEAD"],
                                          capture_output=True, text=True).stdout.strip()
            seen["app"] = open(os.path.join(cwd, "app.py")).read()

            class Out:
                returncode, stdout = 0, "1 passed"
            return Out()
        code, _ = _script().offline_verdict(world.host, sha, run=spy)
        assert code == 0
        assert seen["head"] == sha, "the suite ran in something that is not a checkout of the target"
        assert seen["app"] == "v = 2\n"
        assert os.path.realpath(seen["cwd"]) != os.path.realpath(world.host)
        assert _head(world) == world.base, "testing the target must not move the host"

    def test_it_runs_the_targets_own_runner_and_reports_its_network_line(self, world):
        """C46: through scripts/nmas-test when the target has it, allowed to
        run unconfined on a machine that cannot confine, and SAYING which."""
        sha = world.advance({"app.py": "v = 2\n", "scripts/nmas-test": "#!/bin/sh\n"})
        _fetch_from_real_origin(world)
        _git(world.host, "fetch", "-q", "origin")
        seen = {}

        def spy(argv, cwd=None, **_kw):
            seen["argv"] = argv

            class Out:
                returncode = 0
                stdout = ("nmas-test: network: NOT CONFINED: no network namespace here (x)\n"
                          "3986 passed")
            return Out()
        code, message = _script().offline_verdict(world.host, sha, run=spy)
        assert code == 0
        assert seen["argv"][0].endswith(os.path.join("scripts", "nmas-test"))
        assert "--allow-unconfined" in seen["argv"]
        assert "network: NOT CONFINED" in message and "3986 passed" in message

    def test_a_target_without_the_runner_is_reported_unconfined(self, world):
        sha = world.advance({"app.py": "v = 2\n"})
        _fetch_from_real_origin(world)
        _git(world.host, "fetch", "-q", "origin")

        def spy(argv, cwd=None, **_kw):
            class Out:
                returncode, stdout = 1, "1 failed"
            return Out()
        code, message = _script().offline_verdict(world.host, sha, run=spy)
        assert code == 3
        assert "NOT CONFINED (the target has no scripts/nmas-test)" in message

    def test_a_timeout_names_what_was_running(self, world):
        """nmas-test's bound firing is not "1 failed": the report of what each
        process was running is on stderr, and the verdict carries it."""
        sha = world.advance({"app.py": "v = 2\n", "scripts/nmas-test": "#!/bin/sh\n"})
        _fetch_from_real_origin(world)
        _git(world.host, "fetch", "-q", "origin")

        def spy(argv, cwd=None, **_kw):
            class Out:
                returncode = 124
                stdout = "nmas-test: network: CONFINED (x)\n...."
                stderr = ("nmas-test: TIMED OUT after 300 s (NMAS_TEST_TIMEOUT). Running when "
                          "it stopped:\n  gw3: tests/test_x.py::test_hangs (started 290 s "
                          "before the report)\n--- stacks of gw3 at the SIGTERM ---\n")
            return Out()
        code, message = _script().offline_verdict(world.host, sha, run=spy)
        assert code == 3
        assert "TIMED OUT" in message and "gw3: tests/test_x.py::test_hangs" in message
        assert "FAILED" not in message

    def test_it_says_what_it_will_cost_before_it_runs(self, world, capsys):
        """C45: the forecast is printed BEFORE the suite runs, from this
        machine's own last --offline row, never a constant."""
        with open(os.path.join(world.host, "data", "deploy_audit.jsonl"), "w") as fh:
            fh.write(json.dumps({"gate": "ci", "started_at": "2026-09-26T20:00:00.000Z",
                                 "ended_at": "2026-09-26T20:00:01.000Z"}) + "\n")
            fh.write(json.dumps({"gate": "offline", "started_at": "2026-09-26T21:15:55.343Z",
                                 "ended_at": "2026-09-26T21:21:41.376Z"}) + "\n")
        sha = world.advance({"app.py": "v = 2\n"})
        _fetch_from_real_origin(world)
        _git(world.host, "fetch", "-q", "origin")
        order = []

        def spy(argv, cwd=None, **_kw):
            order.append(("suite", capsys.readouterr().out))

            class Out:
                returncode, stdout = 0, "1 passed"
            return Out()
        _script().offline_verdict(world.host, sha, run=spy)
        (what, printed), = order
        assert "running the FULL suite here" in printed, "not said before the run"
        assert "took 5m46s" in printed and "2026-09-26T21:15:55.343Z" in printed

    def test_with_no_earlier_run_it_says_so_rather_than_guessing(self, world):
        assert "No earlier --offline run is recorded here." in _script().offline_forecast(world.host)

    def test_a_passing_suite_here_deploys_without_asking_github(self, world):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, calls = _run(world, {}, offline=True, suite_rc=0)
        assert code == 0 and _head(world) == sha and calls == []


class TestLocalState:
    def test_local_edits_refuse_before_anything(self, world):
        world.advance({"app.py": "v = 2\n"})
        with open(os.path.join(world.host, "app.py"), "w") as fh:
            fh.write("edited\n")
        code, _, calls = _run(world, {})
        assert code == 4 and calls == []

    def test_a_diverged_host_is_not_forced(self, world):
        _commit(world.host, {"local.txt": "x\n"}, "local commit")
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)})
        assert code == 4


class TestTheNoChangeWindows:
    """C1681: the installation's no-change windows hold a deploy as they hold Update
    (`update_op.WINDOW_GATE`), read by the setting's own tool and judged by
    `change_windows`; a --revert is never held, as Update's Return is not. A read that fails
    holds nothing and is said: a deploy is how a broken service is repaired."""

    HELD = "the daily no-change window 2027-01-15T08:30:00Z to 2027-01-15T10:30:00Z (a backup)"

    def test_a_deploy_inside_a_window_is_refused_naming_it_and_nothing_moves(self, world,
                                                                             capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, calls = _run(world, {sha: _run_entry(sha)},
                                      windows=lambda repo, now: (self.HELD, ""))
        err = capsys.readouterr().err
        assert code == 4 and _head(world) == world.base and not restarted and calls == []
        assert self.HELD in err and "no-change windows" in err and "nothing moved" in err
        assert _record(world)[-1]["no_change_window"] == self.HELD

    def test_outside_every_window_it_deploys_and_records_none(self, world):
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {sha: _run_entry(sha)})
        assert code == 0 and _head(world) == sha and restarted
        assert _record(world)[-1]["no_change_window"] == "none"

    def test_windows_that_cannot_be_read_hold_nothing_and_it_says_so(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {sha: _run_entry(sha)},
                                  windows=lambda repo, now: ("", "the tool exited 1"))
        assert code == 0 and _head(world) == sha and restarted
        assert "no-change windows could not be read (the tool exited 1)" in (
            capsys.readouterr().err)
        assert _record(world)[-1]["no_change_window"] == "not read: the tool exited 1"

    def test_a_revert_is_never_held(self, world, capsys):
        target = world.advance({"app.py": "v = 2\n"})
        assert _run(world, {target: _run_entry(target)})[0] == 0
        asked = []
        code, restarted, _ = _run(world, {}, extra=("--revert",),
                                  windows=lambda repo, now: asked.append(now) or (self.HELD, ""))
        assert code == 0, capsys.readouterr()
        assert _head(world) == world.base and restarted and asked == []


class TestTheWindowsRead:
    """`no_change_window` itself: the setting's tool's answer judged by the checkout's
    `change_windows`, each failure an error and never a window."""

    @staticmethod
    def _ran(stdout="", rc=0, raises=None):
        def run(argv, **kw):
            if raises:
                raise raises
            assert argv[1:] == [os.path.join(ROOT, "scripts", "nmas-no-change-windows"), "show"]
            assert kw["timeout"] == _script().WINDOWS_BOUND_S
            return subprocess.CompletedProcess(argv, rc, stdout=stdout, stderr="boom")
        return run

    WINDOWS = json.dumps([{"start": "08:30", "end": "10:30", "reason": "a backup"}])

    def _at(self, hh):
        """*hh* o'clock UTC on 2027-01-15."""
        day = 1_800_000_000.0 - 1_800_000_000.0 % 86400
        return day + hh * 3600

    def test_inside_a_window_set_it_names_the_window(self):
        held, err = _script().no_change_window(ROOT, self._at(9), run=self._ran(self.WINDOWS))
        assert err == "" and "the daily no-change window" in held and "(a backup)" in held

    def test_outside_it_holds_nothing(self):
        assert _script().no_change_window(ROOT, self._at(12),
                                          run=self._ran(self.WINDOWS)) == ("", "")

    def test_none_set_holds_nothing(self):
        assert _script().no_change_window(ROOT, self._at(9), run=self._ran("[]\n")) == ("", "")

    @pytest.mark.parametrize("ran, says", [
        (dict(rc=1), "exited 1: boom"),
        (dict(stdout="not json"), "printed no list of windows"),
        (dict(stdout="{}"), "printed no list of windows"),
        (dict(raises=subprocess.TimeoutExpired("python", 0.5)), "did not answer within 0.5 s"),
        (dict(raises=FileNotFoundError("no python")), "could not run (FileNotFoundError"),
    ])
    def test_a_read_that_fails_is_an_error_never_a_window(self, ran, says):
        held, err = _script().no_change_window(ROOT, self._at(9), run=self._ran(**ran))
        assert held == "" and says in err

    def test_a_malformed_window_holds_nothing(self):
        bad = json.dumps([{"start": "8:30", "end": "10:30"}])
        assert _script().no_change_window(ROOT, self._at(9), run=self._ran(bad)) == ("", "")


class TestDeployExactlyACommit:
    """`--to SHA` (C436): an older commit CI passed, while the tip's CI still runs, lands
    exactly, never past it; one not on origin/main is refused before anything moves."""

    def test_an_older_passed_commit_lands_exactly_while_the_tip_runs(self, world):
        older = world.advance({"app.py": "v = 2\n"})
        tip = world.advance({"app.py": "v = 3\n"})
        code, restarted, _ = _run(world, {older: _run_entry(older),
                                          tip: _run_entry(tip, None, "in_progress")}, to=older)
        assert code == 0 and restarted and _head(world) == older

    def test_without_to_the_pending_tip_is_still_refused(self, world):
        world.advance({"app.py": "v = 2\n"})
        tip = world.advance({"app.py": "v = 3\n"})
        code, _, _ = _run(world, {tip: _run_entry(tip, None, "in_progress")})
        assert code == 7 and _head(world) == world.base

    def test_a_commit_not_on_main_is_refused_and_nothing_moves(self, world):
        stray = _commit(world.host, {"local.txt": "x\n"}, "never pushed")
        _git(world.host, "reset", "-q", "--hard", world.base)
        world.advance({"app.py": "v = 2\n"})
        code, restarted, calls = _run(world, {}, to=stray)
        assert code == 4 and not restarted and _head(world) == world.base and calls == []


class TestAfterTheRestart:
    """A 200 from a process that never restarted used to pass (the operator's
    finding, 2026-09-26). Success now means /health reports the TARGET commit
    from a process that started AFTER the restart was issued."""

    def test_a_moved_deploy_says_so_and_names_the_running_process(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)})
        out = capsys.readouterr().out
        assert code == 0
        assert (f"deployed {world.base[:10]} -> {sha[:10]}, restarted: pid 100 -> 200, "
                f"running {sha[:10]} since") in out

    def test_already_there_is_not_called_deployed(self, world, capsys):
        code, _, _ = _run(world, {world.base: _run_entry(world.base)})
        out = capsys.readouterr().out
        assert code == 0 and f"already at {world.base[:10]}, restarted" in out
        assert "deployed" not in out.split("already at")[1]

    def test_the_old_commit_still_running_is_not_success(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, health="stale")
        err = capsys.readouterr().err
        assert code == 5 and "NOT confirmed running" in err and world.base[:10] in err

    def test_a_start_time_before_the_restart_still_passes_on_identity(self, world):
        """The operator's case: the app's reported start reads up to a second
        early (measured 0.66 s), and a real restart must not false-fail. The
        `fresh` fake reports 0.9 s BEFORE the restart was issued."""
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)})
        assert code == 0

    def test_an_unchanged_main_pid_is_not_a_restart(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, health="unchanged_pid")
        err = capsys.readouterr().err
        assert code == 5 and "unchanged from 100" in err

    def test_an_answer_from_another_pid_is_not_the_service(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, health="foreign_pid")
        err = capsys.readouterr().err
        assert code == 5 and "pid 999, not the service's new MainPID 200" in err

    def test_no_health_route_is_not_success(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, health="missing")
        assert code == 5 and "/health answered 404" in capsys.readouterr().err

    def test_a_failed_restart_says_not_restarted(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, restart_fails=True)
        err = capsys.readouterr().err
        assert code == 5 and "NOT restarted" in err and "Unit not found" in err


def _warming(step="ai-calls", until=None, failed_at=None,
             error="OSError: the record of AI calls could not be read"):
    """/health's readiness fields (C2465's contract) at its n-th answer: ready from answer
    *until* on, the step failed from answer *failed_at* on, and otherwise the step running."""
    def fields(n, _now):
        if until is not None and n >= until:
            return {"ready": True, "not_ready": "",
                    "warming": [{"step": step, "state": "done", "error": ""}]}
        if failed_at is not None and n >= failed_at:
            return {"ready": False, "not_ready": f"the warm-up step {step} failed: {error}",
                    "warming": [{"step": step, "state": "failed", "error": error}]}
        return {"ready": False, "not_ready": f"warming: {step} running",
                "warming": [{"step": step, "state": "running", "error": ""}]}
    return fields


def _no_rollback(calls):
    """A `setup` recording every git command the deploy runs (before `_run` wraps it)."""
    def setup(mod):
        real = mod.git

        def git(repo, *args, check=True):
            calls.append(args)
            return real(repo, *args, check=check)
        mod.git = git
    return setup


class TestItWaitsForReady:
    """C2514 (the operator, 2026-11-05: "Approved: C2514, deploy and Update wait for ready
    (100 s); a timeout or failed step reports FAILED with a critical row and offers rollback,
    no automatic rollback"): once the target is confirmed running, /health must say `ready`
    within READY_BOUND_S, or the deploy is FAILED (exit 11), and nothing is put back."""

    def test_a_release_that_turns_ready_is_deployed_once_it_says_so(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        seen = {}
        code, restarted, _ = _run(world, {sha: _run_entry(sha)}, readiness=_warming(until=4),
                                  seen=seen)
        out = capsys.readouterr().out
        assert code == 0 and len(restarted) == 1
        assert "readiness: ready after" in out
        assert seen["answers"][0] == 4                  # it asked until the answer said ready
        row = _audit_rows(world)[-1]
        assert row["exit"] == 0 and row["ready"]["state"] == "ready"

    def test_a_failed_step_is_failed_not_ready_naming_the_step_and_its_error(self, world,
                                                                               capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        seen = {}
        code, restarted, _ = _run(world, {sha: _run_entry(sha)},
                                  readiness=_warming(failed_at=2), seen=seen)
        err = capsys.readouterr().err
        assert code == 11 == seen["mod"].NOT_READY
        assert err.startswith("FAILED, NOT READY: ")
        assert ("the warm-up step ai-calls failed: OSError: the record of AI calls could not "
                "be read") in err
        assert "NOT rolled back" in err and world.base[:10] in err      # the rollback offered
        assert seen["answers"][0] == 2                  # a failed step ends the wait at once
        row = _audit_rows(world)[-1]
        assert row["exit"] == 11 and row["to"] == sha
        assert (row["ready"]["state"], row["ready"]["step"]) == ("failed", "ai-calls")
        assert row["ready"]["error"].startswith("OSError")

    def test_still_warming_at_the_bound_is_failed_naming_the_step(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, readiness=_warming("needs-attention"))
        err = capsys.readouterr().err
        assert code == 11
        assert "needs-attention still warming after 100 s (warming: needs-attention running)" in err
        ready = _audit_rows(world)[-1]["ready"]
        assert ready["state"] == "warming" and ready["bound_s"] == 100
        assert 100 <= ready["seconds"] < 110            # it waited the bound, and no longer

    def test_a_health_with_no_ready_key_is_said_and_not_waited_for(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, readiness=None)
        out = capsys.readouterr().out
        assert code == 0
        assert "has no `ready` (it predates the warm-up, C2465): readiness not waited for" in out
        assert _audit_rows(world)[-1]["ready"]["state"] == "absent"

    @pytest.mark.parametrize("readiness", [_warming(failed_at=1), _warming()],
                             ids=["failed-step", "still-warming"])
    def test_not_ready_is_never_rolled_back(self, world, readiness):
        """Nothing put back: the checkout stays at the target, one restart, and no git
        command after the move (a reset, a merge back) runs."""
        sha = world.advance({"app.py": "v = 2\n"})
        calls = []
        code, restarted, _ = _run(world, {sha: _run_entry(sha)}, readiness=readiness,
                                  setup=_no_rollback(calls))
        assert code == 11 and len(restarted) == 1
        assert _head(world) == sha
        moved = [i for i, a in enumerate(calls) if a[:2] == ("merge", "--ff-only")]
        assert len(moved) == 1
        after = [a for a in calls[moved[0] + 1:] if a[0] in ("reset", "merge", "checkout")]
        assert after == []

    def test_the_bound_is_measured_and_its_own_exit_code(self):
        mod = _script()
        src = open(os.path.join(ROOT, "scripts", "nmas-deploy"), encoding="utf-8").read()
        assert mod.READY_BOUND_S == 100 and "about 2.5x that" in src and "40.8 s" in src
        codes = [mod.OK, mod.CI_REFUSED, mod.COULD_NOT_ASK, mod.OFFLINE_FAILED,
                 mod.LOCAL_REFUSED, mod.UNHEALTHY, mod.CANNOT_RESTART, mod.CI_PENDING,
                 mod.CI_CANCELLED, mod.LOCKED, mod.BUSY, mod.NOT_READY]
        assert len(set(codes)) == len(codes) and mod.NOT_READY == 11
        assert re.search(r"^ 11  FAILED, NOT READY", mod.__doc__, re.M)


class TestTheRecord:
    def test_every_run_is_one_row_and_owner_only(self, world):
        sha = world.advance({"app.py": "v = 2\n"})
        _run(world, {sha: _run_entry(sha, "failure")})
        _run(world, {sha: _run_entry(sha)})
        path = os.path.join(world.host, "data", "deploy_audit.jsonl")
        rows = [json.loads(l) for l in open(path)]
        assert [r["exit"] for r in rows] == [1, 0]
        assert rows[0]["to"] == sha and rows[0]["gate"] == "ci" and rows[0]["user"]
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        ok = rows[1]
        # run start and end separately, to the millisecond, and what RAN
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", ok["started_at"])
        assert ok["started_at"] < ok["restart_issued_at"] <= ok["ended_at"]
        assert ok["pid_before"] == 100 and ok["pid_after"] == 200 == ok["running_pid"]
        assert ok["running_commit"] == sha and ok["systemd_start"].endswith(".123456 UTC")


class TestIgnoredPaths:
    @pytest.mark.parametrize("path,ignored", [
        ("README.md", True), ("docs/NSOT_PLAN.md", True), ("docs/a/b/c.txt", True),
        ("app.py", False), ("modules/x.md.py", False), ("scripts/nmas-deploy", False)])
    def test_the_workflow_globs(self, path, ignored):
        assert _script().only_ignored([path], ["docs/**", "**/*.md"]) is ignored

    def test_nothing_changed_is_not_only_ignored(self):
        assert _script().only_ignored([], ["docs/**"]) is False

    def test_the_patterns_are_read_from_the_workflow_not_copied(self):
        src = open(os.path.join(ROOT, "scripts", "nmas-deploy")).read()
        assert "ignored_patterns(repo, base)" in src   # the GREEN base the walk found
        assert "ignored_patterns(repo, target)" not in src
        assert '"docs/**"' not in src


class TestTheHealthRoute:
    @pytest.mark.real_identity
    def test_it_reports_the_loaded_commit_and_process_start_ungated(self):
        import app as A
        body = A.app.test_client().get("/health").get_json()
        head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        assert body["commit"] == head and body["ok"] is True
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", body["started_at"])
        assert body["pid"] == os.getpid()


class TestTheRunnerVersionMatchesCI:
    """C45: --offline runs in parallel only with the pytest-xdist the target
    pins, the version CI runs; anything else is serial and says why."""

    @staticmethod
    def _tree(tmp_path, pin="3.8.0"):
        (tmp_path / "requirements-test.txt").write_text(f"pytest-xdist=={pin}\nexecnet==2.1.2\n")
        return str(tmp_path)

    def _with(self, monkeypatch, version):
        import importlib.metadata as md

        def fake(name):
            if name != "pytest-xdist" or version is None:
                raise md.PackageNotFoundError(name)
            return version
        monkeypatch.setattr(md, "version", fake)

    def test_the_pinned_version_runs_in_parallel(self, tmp_path, monkeypatch):
        self._with(monkeypatch, "3.8.0")
        ok, how = _script().parallel_available(self._tree(tmp_path))
        assert ok and "in parallel" in how and "3.8.0" in how

    def test_another_version_runs_serially_naming_both(self, tmp_path, monkeypatch):
        self._with(monkeypatch, "3.4.0")
        ok, how = _script().parallel_available(self._tree(tmp_path))
        assert not ok and "3.4.0" in how and "3.8.0" in how and how.startswith("serially")

    def test_not_installed_runs_serially(self, tmp_path, monkeypatch):
        self._with(monkeypatch, None)
        ok, how = _script().parallel_available(self._tree(tmp_path))
        assert not ok and "not installed" in how


def test_a_refusal_ends_in_one_full_stop(world):
    sha = world.advance({"app.py": "v = 2\n", "scripts/nmas-test": "#!/bin/sh\n"})
    _fetch_from_real_origin(world)
    _git(world.host, "fetch", "-q", "origin")

    def spy(argv, cwd=None, **_kw):
        class Out:
            returncode = 1
            stdout = "nmas-test: network: NOT CONFINED: no namespace (x). Processes CAN reach.\n1 failed"
        return Out()
    _, message = _script().offline_verdict(world.host, sha, run=spy)
    assert ".." not in message and message.endswith(". Refused."), message


class TestItDoesNotStartWhatItCannotFinish:
    """The operator, 2026-09-27: over SSH with no terminal, nmas-deploy moved
    the checkout to 413f90b and then failed at sudo's password prompt, so the
    service ran 912e3f1 against the new checkout, and the exit code told
    nobody. It now refuses BEFORE the checkout moves, and a failure after the
    move leads with one line saying what the state is and what to run."""

    def test_no_restart_possible_means_the_checkout_does_not_move(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        before = _head(world)
        code, restarted, _ = _run(world, {sha: _run_entry(sha)},
                                  ready=(False, "sudo needs a password and there is no terminal"))
        err = capsys.readouterr().err
        assert code == 6 and restarted == []
        assert _head(world) == before, "the checkout moved though it could not restart"
        assert err.startswith("NOT DEPLOYED") and "was NOT moved" in err

    def test_a_failed_restart_leads_with_the_mixed_version(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, restart_fails=True, health="stale")
        first = capsys.readouterr().err.splitlines()[0]
        assert code == 5
        assert first.startswith(f"MIXED VERSION: checkout at {sha[:10]}, service running "
                                f"{world.base[:10]}")
        assert "sudo systemctl restart flask-app.service" in first

    def test_the_control_a_restart_that_worked_names_no_mixed_version(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)})
        out = capsys.readouterr()
        assert code == 0 and "MIXED" not in out.out + out.err


class TestCanRestart:
    def _runner(self, results):
        calls = []

        def run(cmd, **kw):
            calls.append(cmd)
            return type("R", (), {"returncode": results.get(tuple(cmd[:2]), 1)})()
        return run, calls

    def test_cached_sudo_passes_without_asking(self):
        mod = _script()
        run, calls = self._runner({("sudo", "-n"): 0})
        assert mod.can_restart(run=run, isatty=lambda: False)[0] is True
        assert calls == [["sudo", "-n", "true"]]

    def test_no_terminal_and_no_cache_refuses_and_says_why(self):
        mod = _script()
        run, calls = self._runner({})
        ok, why = mod.can_restart(run=run, isatty=lambda: False)
        assert ok is False and "no terminal" in why
        assert ["sudo", "-v"] not in calls, "it must not prompt with no terminal"

    def test_a_terminal_asks_for_the_password_before_anything_moves(self):
        mod = _script()
        run, calls = self._runner({("sudo", "-v"): 0})
        assert mod.can_restart(run=run, isatty=lambda: True)[0] is True
        assert calls[-1] == ["sudo", "-v"]



def _runs(*spec):
    """(run_number, conclusion, status) -> run dicts, all created in ONE
    second, as d7efb9d's #92 and #93 were."""
    return [{"run_number": n, "run_attempt": 1, "id": 36367580000 + n,
             "status": status, "conclusion": c, "created_at": "2026-09-28T01:51:33Z",
             "path": ".github/workflows/ci.yml",
             "html_url": f"https://github.com/owner/repo/actions/runs/{n}"}
            for n, c, status in spec]


class TestTheVerdictIsOfTheSetOfRuns:
    """C124: the gate read a CANCELLED run as the verdict for a commit that
    PASSED, because both runs were created in the same second and `max` by
    `created_at` took the first in the API's list. It caused the operator's
    first bypass of the gate (C44)."""

    def test_d7efb9d_exactly_a_cancelled_run_beside_a_pass_is_a_pass(self):
        mod = _script()
        state, run, _ = mod.verdict_of_runs(_runs((92, "cancelled", "completed"),
                                                  (93, "success", "completed")))
        assert state == "PASSED" and run["run_number"] == 93

    def test_a_later_re_run_that_failed_refuses_the_dangerous_direction(self):
        """The same selection that refused a good commit would ACCEPT one
        whose later re-run failed after an earlier pass. List order must not
        decide: the failure is listed LAST and FIRST in turn."""
        mod = _script()
        for order in ((1, 2), (2, 1)):
            runs = _runs((10, "success", "completed"), (11, "failure", "completed"))
            runs = [runs[i - 1] for i in order]
            state, run, _ = mod.verdict_of_runs(runs)
            assert state == "FAILED" and run["run_number"] == 11, order

    def test_a_later_pass_after_a_failure_passes(self):
        mod = _script()
        state, _run, _ = mod.verdict_of_runs(_runs((10, "failure", "completed"),
                                                   (11, "success", "completed")))
        assert state == "PASSED"

    def test_a_run_in_progress_is_pending_whatever_an_earlier_one_said(self):
        mod = _script()
        state, _run, _ = mod.verdict_of_runs(_runs((10, "success", "completed"),
                                                   (11, None, "in_progress")))
        assert state == "PENDING"

    def test_the_deploy_takes_a_completed_pass_beside_a_live_run_and_nothing_else(self):
        """C3395: `passed_beside_live`, the deploy's own reading; `verdict_of_runs` above, which
        the CI-agreement reader shares, still says PENDING for the same runs."""
        mod = _script()
        got = mod.passed_beside_live(_runs((10, "success", "completed"), (11, None, "in_progress")))
        assert got and got["run_number"] == 10
        assert mod.passed_beside_live(_runs((10, "success", "completed"),
                                            (11, "cancelled", "completed"),
                                            (12, None, "queued")))["run_number"] == 10
        assert mod.passed_beside_live(_runs((10, "success", "completed"),
                                            (11, "failure", "completed"),
                                            (12, None, "in_progress"))) is None
        assert mod.passed_beside_live(_runs((10, None, "in_progress"))) is None
        assert mod.passed_beside_live(_runs((10, "success", "completed"))) is None

    def test_only_cancelled_runs_are_cancelled_not_failed(self):
        mod = _script()
        state, _run, _ = mod.verdict_of_runs(_runs((10, "cancelled", "completed"),
                                                   (11, "cancelled", "completed")))
        assert state == "CANCELLED"

    def test_through_the_gate_the_exact_host_case_deploys(self, world):
        sha = _git(world.origin, "rev-parse", "HEAD")
        code, _, _ = _run(world, {sha: [dict(r, head_sha=sha) for r in
                                        _runs((92, "cancelled", "completed"),
                                              (93, "success", "completed"))]})
        assert code == 0 and _head(world) == sha

    def test_the_three_refusals_say_different_things(self):
        mod = _script()

        def say(*spec):
            runs = [dict(r, head_sha="a" * 40) for r in _runs(*spec)]
            return mod.ci_verdict("/nonexistent", "a" * 40,
                                  get=lambda path: (200, {"workflow_runs": runs}, ""))
        original = mod.git
        mod.git = lambda repo, *a, check=True: "github-nmas:owner/repo.git"
        try:
            failed = say((1, "failure", "completed"))
            pending = say((1, None, "queued"))
            cancelled = say((1, "cancelled", "completed"))
        finally:
            mod.git = original
        assert failed[0] == 1 and failed[1].startswith("FAILED") and "Do not deploy" in failed[1]
        assert pending[0] == 7 and pending[1].startswith("PENDING") and "Wait" in pending[1]
        assert cancelled[0] == 8 and cancelled[1].startswith("CANCELLED")
        assert "newer commit" in cancelled[1]


FAILING_CHECK = (2, "updater: cannot_run: the updater CANNOT RUN: runuser: gone. It began when "
                    "this release started running\n\nRe-install the updater's root-owned copies "
                    "from this release, on the host, in this checkout as the service user:\n"
                    "    cd /srv/checkout\n    sudo systemctl daemon-reload")


class TestTheHostStepsAreSaidLast:
    """The operator, 2026-09-30: 08dbee5 needed the updater re-installed, the
    terminal deploy said nothing, and the updater stayed broken until job
    health caught it. Every deploy now ends with each `Host-Step:` of the
    commits it deployed, checked where it can be, and the updater's own check."""

    def _last_block(self, capsys):
        out = capsys.readouterr().out
        return out[out.rindex("\n\n") + 2:] if "\n\n" in out else ""

    def test_each_step_is_printed_last_and_an_uncheckable_one_says_so(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"},
                            "change\n\nHost-Step: install python3-foo on the host")
        code, _, _ = _run(world, {sha: _run_entry(sha)})
        block = self._last_block(capsys)
        assert code == 0 and block.startswith("HOST STEPS in the commits just deployed (1)")
        assert f"1. {sha[:10]} (BEFORE the update): install python3-foo on the host" in block
        assert "Not checkable from here: confirm it is done by hand." in block

    def test_an_updater_step_still_needed_prints_the_check_and_its_commands(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"}, "change\n\nHost-Step: re-install the "
                                                   "updater's root-owned copies from this release")
        code, _, _ = _run(world, {sha: _run_entry(sha)}, host_check=lambda repo: FAILING_CHECK)
        block = self._last_block(capsys)
        assert code == 0 and "STILL NEEDED. The updater's check says:" in block
        assert block.rstrip().endswith("sudo systemctl daemon-reload")

    def test_an_updater_step_done_says_done(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"}, "change\n\nHost-Step: re-install the updater")
        _run(world, {sha: _run_entry(sha)}, host_check=lambda repo: (0, "updater: ok"))
        assert "Done: nmas-update-check reads ok." in self._last_block(capsys)

    def test_an_earlier_releases_step_is_caught_on_a_later_deploy(self, world, capsys):
        """The operator's af8630a: deployed after 08dbee5 with its step undone."""
        sha = world.advance({"app.py": "v = 2\n"})
        _run(world, {sha: _run_entry(sha)}, host_check=lambda repo: FAILING_CHECK)
        block = self._last_block(capsys)
        assert block.startswith("HOST STEP OUTSTANDING from an earlier release")
        assert "CANNOT RUN" in block

    def test_nothing_to_say_says_nothing(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        _run(world, {sha: _run_entry(sha)}, host_check=lambda repo: (0, "updater: ok"))
        assert "HOST STEP" not in capsys.readouterr().out

    def test_a_refusal_before_anything_moved_lists_no_steps(self, world, capsys):
        sha = world.advance({"app.py": "v = 2\n"}, "change\n\nHost-Step: install python3-foo")
        code, _, _ = _run(world, {sha: _run_entry(sha, "failure")},
                          host_check=lambda repo: FAILING_CHECK)
        assert code == 1 and "HOST STEP" not in capsys.readouterr().out

    def test_the_updater_check_asks_only_where_an_updater_is_installed(self, tmp_path):
        mod = _script()
        mod.INSTALLED_UPDATER = str(tmp_path / "absent")
        assert mod.updater_check(str(tmp_path), run=lambda *a, **k: 1 / 0) is None


class TestTheApiAllowance:
    """C678: the host's address may ask GitHub 60 times an hour unauthenticated, and three
    deploys inside an hour at a 20 s poll spent it all (measured 2026-10-11)."""

    def test_a_typical_run_costs_few_enough_calls_for_several_deploys_an_hour(self):
        mod = _script()
        typical_s = 1170                           # push to green, #1662, measured 2026-11-12
        per_deploy = -(-typical_s // mod.WAIT_POLL_S) + 1
        assert 60 // per_deploy >= 5, (mod.WAIT_POLL_S, per_deploy)

    def test_the_bound_is_about_two_and_a_half_times_the_measured_run(self):
        """C3395: push to green measured 13.5 to 19.5 minutes (#1659, #1662: 1170 s) and the
        slowest job at most 18.1 minutes over runs #1646 to #1665 (2026-11-12; C679's 454 s of
        2026-10-11 before it); the bound is about 2.5x, and the words say the same."""
        mod = _script()
        assert 2.2 <= mod.WAIT_BOUND_S / 1170 <= 2.8, mod.WAIT_BOUND_S
        assert mod.WAIT_BOUND_S > 18.1 * 60 * 1.5, "a slow job alone must fit with room"
        assert "measured 2026-11-12" in mod.MEASURED_TYPICAL

    def test_a_rate_limited_answer_says_when_the_allowance_comes_back(self, monkeypatch):
        import email.message
        import urllib.error
        mod = _script()
        headers = email.message.Message()
        headers["X-RateLimit-Limit"] = "60"
        headers["X-RateLimit-Remaining"] = "0"
        headers["X-RateLimit-Reset"] = "1791745012"         # 2026-10-11T18:56:52Z

        def refuse(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 403, "rate limit exceeded", headers, None)
        monkeypatch.setattr(mod.urllib.request, "urlopen", refuse)
        status, body, reason = mod.github_get("/repos/o/r/actions/runs")
        assert status == 403 and body is None
        assert reason == ("rate-limited: GitHub allows this address 60 calls an hour "
                          "unauthenticated, all spent; the allowance resets at 18:56:52 UTC, "
                          "deploy again after it")


class TestHoldsTheServiceCannotRead:
    """C991 (the operator's decision, 2026-10-16), through the REAL reader of
    `/health/operations` and the real deploy, only `urlopen` faked: a service that ANSWERS
    that it cannot read the device holds (C988's 500, carrying ``holds: "unreadable"``) is
    refused as held is, naming its reason; any other answer that is not a verdict (a 500
    without the field, an older version's 404) and a service that does not answer still
    continue, as designed, now printing the body's reason, not only the code."""

    REASON = "the device holds could not be read: /srv/nmas/holds/lab: Permission denied"
    URL = "http://127.0.0.1:5000/health/operations"

    def _answer(self, monkeypatch, status, body):
        import email.message
        import io
        import urllib.error
        import urllib.request

        def fake(req, timeout=None):
            assert req.full_url == self.URL, req.full_url    # only the operations route
            if status is None:
                raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            raise urllib.error.HTTPError(req.full_url, status, "error", email.message.Message(),
                                         io.BytesIO(raw))
        monkeypatch.setattr(urllib.request, "urlopen", fake)
        monkeypatch.setenv("NMAS_OPERATIONS_URL", self.URL)

    def _deploy(self, world, monkeypatch, status, body):
        self._answer(monkeypatch, status, body)
        sha = world.advance({"app.py": "v = 2\n"})
        mods = []
        code, restarted, _ = _run(world, {sha: _run_entry(sha)}, setup=mods.append,
                                  operations=lambda: mods[0]._operations())
        return sha, code, restarted

    def test_an_answer_that_the_holds_cannot_be_read_refuses_naming_it(self, world, monkeypatch,
                                                                       capsys):
        _, code, restarted = self._deploy(world, monkeypatch, 500,
                                          {"ok": False, "holds": "unreadable",
                                           "error": self.REASON})
        err = capsys.readouterr().err
        assert code == 10 and _head(world) == world.base and not restarted
        assert err.startswith("NOT DEPLOYED: flask-app.service answered that it cannot read "
                              "the device holds"), err
        assert self.REASON in err and "holds 'unreadable'" in err
        assert f"The checkout was NOT moved: still at {world.base[:10]}." in err
        with open(os.path.join(world.host, "data", "deploy_audit.jsonl")) as fh:
            row = json.loads(fh.read().splitlines()[-1])
        assert row["exit"] == 10 and row["operations_state"] == "unreadable"
        assert self.REASON in row["operations_error"]

    def test_a_500_without_the_field_continues_and_prints_its_reason(self, world, monkeypatch,
                                                                     capsys):
        sha, code, restarted = self._deploy(world, monkeypatch, 500,
                                            {"ok": False, "error": "a fault elsewhere"})
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted
        assert ("Could not ask the service which operations hold a device "
                "(/health/operations answered 500: a fault elsewhere); continuing") in out

    def test_an_older_versions_404_continues_saying_it_predates_the_route(self, world,
                                                                         monkeypatch, capsys):
        sha, code, restarted = self._deploy(world, monkeypatch, 404,
                                            b"<!doctype html><title>404 Not Found</title>")
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted
        assert ("(/health/operations answered 404: the running version predates it); "
                "continuing") in out

    def test_a_service_not_answering_continues(self, world, monkeypatch, capsys):
        sha, code, restarted = self._deploy(world, monkeypatch, None, None)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted
        assert "(the service is not answering (" in out and "continuing" in out


# ---------------------------------------------------------------------------
# Workstream 0 (docs/LOCAL_CI.md): the local CI runner's verdict, beside GitHub's
# ---------------------------------------------------------------------------

def _local_store(tmp_path):
    """A store laid out as the host step makes it, owned by this test's user (root on the
    host): the store's owner is part of the store, so nothing here needs root."""
    root = tmp_path / "local-ci"
    (root / "verdicts").mkdir(parents=True)
    os.chmod(root, 0o755)
    os.chmod(root / "verdicts", 0o755)
    return {"path": str(root), "owner": os.getuid()}


def _local_record(store, world, sha, state, tree=None, duration=600.0, ended="2026-11-03T10:00:00Z",
                  failed=None, **extra):
    """A record as scripts/nmas-local-ci writes it (tests/test_local_ci.py holds the two to one
    shape through the runner's own writer); *extra* fields added as given."""
    rec = {"schema": 1, "kind": "push", "sha": sha,
           "tree": tree or _git(world.dev, "rev-parse", f"{sha}^{{tree}}"),
           "state": state, "started_at": "2026-11-03T09:50:00Z", "ended_at": ended,
           "duration_s": duration,
           "runner": {"sha256": "ab" * 32, "installed_from": "cd" * 20},
           "jobs": [{"name": "test (a)", "result": "failure" if state == "failed" else "success",
                     "steps": [{"name": "Tests (R1, R4), confined to loopback, measured by tier",
                                "result": "failure" if state == "failed" else "success",
                                "duration_s": 500.0}]}],
           "failed": failed or ([{"job": "test (a)", "step": "Tests (R1, R4), confined to "
                                  "loopback, measured by tier", "result": "failure",
                                  "log": "/var/lib/nmas-local-ci/runs/x/test-a/12.log"}]
                                if state == "failed" else [])}
    rec.update(extra)
    path = os.path.join(store["path"], "verdicts", f"{sha}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    os.chmod(path, 0o644)
    return path


def _audit_rows(world):
    with open(os.path.join(world.host, "data", "deploy_audit.jsonl"), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


class TestTheLocalRunnersVerdict:
    """Workstream 0 (the operator, 2026-11-03: "the safe-deploy script and the in-app updater
    accept a green verdict from either the local runner or GitHub, and say which"; "deploys
    don't wait for it"). Each case is driven through `main()` against real repositories."""

    @staticmethod
    def _pending(sha):
        return _run_entry(sha, conclusion=None, status="in_progress")

    def test_a_local_green_deploys_while_github_still_runs_and_says_so(self, world, tmp_path,
                                                                       capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "passed")
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=store)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted, out
        assert f"LOCAL CI passed for {sha[:10]}" in out and "GitHub's own run: run #" in out
        assert _audit_rows(world)[-1]["ci_source"] == "local"

    def test_a_local_green_deploys_when_github_cannot_be_asked(self, world, tmp_path, capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "passed")
        code, _, _ = _run(world, {}, reachable=False, store=store)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "LOCAL CI passed" in out and "could not ask GitHub (URLError" in out

    def test_a_github_green_deploys_with_no_local_record_and_says_so(self, world, tmp_path,
                                                                     capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, store=store)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert f"CI passed for {sha[:10]}" in out and "LOCAL CI passed" not in out
        assert f"The local runner: no record for {sha[:10]}" in out
        assert _audit_rows(world)[-1]["ci_source"] == "github"

    def test_neither_green_is_not_deployed(self, world, tmp_path, capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=store)
        assert code == 7 and _head(world) == world.base and not restarted
        assert "The local runner: no record" in capsys.readouterr().err

    def test_a_local_red_refuses_a_github_green_naming_the_step(self, world, tmp_path, capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "failed")
        code, restarted, calls = _run(world, {sha: _run_entry(sha)}, store=store)
        err = capsys.readouterr().err
        assert code == 1 and _head(world) == world.base and not restarted, err
        assert "the local CI runner failed it" in err
        assert "step 'Tests (R1, R4), confined to loopback, measured by tier' in test (a)" in err
        assert calls == [], "a local red is final: GitHub is not asked"

    def test_a_local_no_verdict_never_refuses_and_github_decides_saying_why(self, world,
                                                                            tmp_path, capsys):
        """C2503 (the operator, 2026-11-04): a failure in a job's setup steps is "no verdict,
        run again", never red. The runner records it `error` with the job and step; the gate
        reads it as no verdict: GitHub's green deploys, saying the local reason, and GitHub's
        pending waits, never refused on the local record."""
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        why = ("NO VERDICT: infrastructure failure in test (b)'s step "
               "Run actions/setup-python@v5: run again")
        _local_record(store, world, sha, "error", reason=why,
                      infrastructure={"job": "test (b)", "step": "Run actions/setup-python@v5"})
        code, restarted, _ = _run(world, {sha: _run_entry(sha)}, store=store)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted, out
        assert f"The local runner: error: {why}" in out
        assert _audit_rows(world)[-1]["ci_source"] == "github"
        sha2 = world.advance({"app.py": "v = 3\n"})
        _local_record(store, world, sha2, "error", reason=why)
        code, _, _ = _run(world, {sha2: self._pending(sha2)}, store=store)
        assert code == 7 and _head(world) == sha, "GitHub pending and no local verdict: waits"
        assert "refused" not in capsys.readouterr().err.lower()

    def test_a_local_green_with_github_red_is_refused_naming_both(self, world, tmp_path, capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "passed")
        code, restarted, _ = _run(world, {sha: _run_entry(sha, conclusion="failure")},
                                  store=store)
        err = capsys.readouterr().err
        assert code == 1 and _head(world) == world.base and not restarted, err
        assert "the two CI runners DISAGREE" in err and "the local runner passed it" in err
        assert "GitHub's CI failed it (run #" in err

    def test_the_harness_job_and_paths_are_ci_ymls_and_the_harnesss_own(self):
        """HARNESS_JOB names ci.yml's harness job, and every Mercury module the harness's
        checks import lies under HARNESS_PATHS (a floor: at least one import found)."""
        import ast

        import yaml
        mod = _script()
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, ".github", "workflows", "ci.yml"), encoding="utf-8") as fh:
            job = yaml.safe_load(fh)["jobs"]["harness"]
        assert job["name"].startswith(mod.HARNESS_JOB), job["name"]
        steps = [s for s in job["steps"] if "nmas-harness" in str(s.get("run", ""))]
        assert steps and all("!env.ACT" in s.get("if", "") and
                             s.get("env", {}).get("NMAS_ACT_NOT_GATING") for s in steps), steps
        imported = set()
        folder = os.path.join(root, "tests", "containers")
        for name in sorted(os.listdir(folder)):
            if name.endswith(".py"):
                with open(os.path.join(folder, name), encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                            "modules."):
                        imported.add(node.module.replace(".", "/"))
        assert imported, "no Mercury import found in tests/containers/"
        outside = sorted(m for m in imported
                         if not any(m.startswith(p.rstrip("/")) for p in mod.HARNESS_PATHS))
        assert not outside, outside

    @staticmethod
    def _harness(conclusion="success", status="completed"):
        return [{"name": f"container harness (Ryu on the controller's Python {v})",
                 "status": status, "conclusion": conclusion} for v in ("3.5", "3.9")]

    @pytest.mark.parametrize("path", ["modules/sdn/loop.py", "modules/apps/channel.py",
                                      "deploy/controller/mercury-ryu-apply",
                                      "lab/lab9/apps/x.py", "scripts/nmas-harness"])
    def test_a_local_green_alone_never_deploys_a_harness_path_change(
            self, world, tmp_path, capsys, path):
        # C2753, the operator's condition (2026-11-08): "A local-runner verdict alone never
        # makes deployable a commit that touches the harness's paths ... such a commit needs
        # GitHub's harness job green." GitHub still running: PENDING, nothing deployed.
        store = _local_store(tmp_path)
        sha = world.advance({path: "v = 2\n"})
        _local_record(store, world, sha, "passed")
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=store,
                                  jobs=self._harness(conclusion=None, status="in_progress"))
        both = capsys.readouterr()
        assert code != 0 and _head(world) == world.base and not restarted, both
        words = both.out + both.err
        assert "the local runner passed" in words and path in words, words
        assert "GitHub's harness jobs must be green, and they are pending" in words, words

    def test_a_local_green_with_github_harness_green_deploys_and_says_so(self, world, tmp_path,
                                                                        capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"modules/sdn/loop.py": "v = 2\n"})
        _local_record(store, world, sha, "passed")
        code, _, _ = _run(world, {sha: self._pending(sha)}, store=store, jobs=self._harness())
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "GitHub's harness: run #" in out and "2 harness job(s) succeeded" in out, out

    def test_a_local_green_with_a_failed_harness_job_is_refused_naming_it(self, world, tmp_path,
                                                                         capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"modules/apps/gate.py": "v = 2\n"})
        _local_record(store, world, sha, "passed")
        jobs = self._harness()
        jobs[0]["conclusion"] = "failure"
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=store, jobs=jobs)
        err = capsys.readouterr().err
        assert code == 1 and _head(world) == world.base and not restarted, err
        assert "they are failed" in err and "Python 3.5) did not succeed" in err, err

    def test_a_local_green_outside_the_harness_paths_needs_no_harness(self, world, tmp_path,
                                                                     capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"modules/sdn_page.py": "v = 2\n"})
        _local_record(store, world, sha, "passed")
        code, _, _ = _run(world, {sha: self._pending(sha)}, store=store, jobs=[])
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "harness" not in out, out

    @pytest.mark.parametrize("local, github", [("passed", "failure"), ("failed", "success")])
    def test_the_operators_override_deploys_on_the_green_and_is_recorded(
            self, world, tmp_path, capsys, local, github):
        """The operator, 2026-11-03: "My override, with a reason, is recorded on the deploy"."""
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, local)
        reason = "the GitHub runner image lost its Firefox"
        code, _, _ = _run(world, {sha: _run_entry(sha, conclusion=github)}, store=store,
                          override=reason)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "OVERRIDDEN: the two CI runners DISAGREE" in out and reason in out
        row = _audit_rows(world)[-1]
        assert row["ci_source"] == "override"
        assert row["override"]["reason"] == reason and row["override"]["by"] == row["user"]
        assert "OVERRIDDEN" in row["override"]["verdict"]

    def test_an_override_never_deploys_a_red_with_no_green(self, world, tmp_path, capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "failed")
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=store,
                                  override="deploy it anyway please")
        err = capsys.readouterr().err
        assert code == 1 and _head(world) == world.base and not restarted, err
        assert "Not overridden: GitHub has not passed it either" in err

    def test_an_override_without_a_reason_is_refused_before_anything(self, world, tmp_path,
                                                                     capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        code, restarted, calls = _run(world, {sha: _run_entry(sha)}, store=store,
                                      override="ok")
        assert code == 4 and _head(world) == world.base and not restarted and calls == []
        assert "needs a reason of at least 3 words" in capsys.readouterr().err

    def test_a_missing_github_verdict_is_never_waited_for_on_a_local_green(self, world,
                                                                           tmp_path, capsys):
        """"Never wait for a missing GitHub verdict": no run at all on GitHub yet."""
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "passed")
        code, _, calls = _run(world, {}, store=store, wait=True)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "GitHub's own run: no run yet" in out
        assert sum("head_sha=" in c for c in calls) == 1, calls

    def test_a_local_run_in_progress_is_pending_even_when_github_cannot_be_asked(
            self, world, tmp_path, capsys):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "running")
        code, _, _ = _run(world, {}, reachable=False, store=store)
        err = capsys.readouterr().err
        assert code == 7 and _head(world) == world.base, err
        assert "PENDING: the local runner is running" in err

    @pytest.mark.parametrize("spoil", ["group-writable record", "another owner",
                                       "writable store", "another tree", "not json",
                                       "another sha", "a link"])
    def test_a_record_that_cannot_be_trusted_or_read_is_never_green(self, world, tmp_path,
                                                                    capsys, spoil):
        store = _local_store(tmp_path)
        sha = world.advance({"app.py": "v = 2\n"})
        path = _local_record(store, world, sha, "passed",
                             tree=("0" * 40 if spoil == "another tree" else None))
        if spoil == "group-writable record":
            os.chmod(path, 0o664)
        elif spoil == "another owner":
            store = dict(store, owner=os.getuid() + 1)
        elif spoil == "writable store":
            os.chmod(store["path"], 0o777)
        elif spoil == "not json":
            with open(path, "w") as fh:
                fh.write('{"schema": 1, "state": "passed"')
        elif spoil == "another sha":
            rec = json.load(open(path))
            rec["sha"] = "f" * 40
            with open(path, "w") as fh:
                json.dump(rec, fh)
        elif spoil == "a link":
            real = path + ".real"
            os.rename(path, real)
            os.symlink(real, path)
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=store)
        err = capsys.readouterr().err
        assert code == 7 and _head(world) == world.base and not restarted, err
        assert "LOCAL CI passed" not in err
        want = {"group-writable record": "writable by others", "another owner": "owned by uid",
                "writable store": "writable by others", "another tree": "not this commit's",
                "not json": "could not be read", "another sha": "could not be read",
                "a link": "could not be read"}[spoil]
        assert want in err, err

    def test_an_offline_rollback_takes_its_twins_local_verdict(self, world, tmp_path, capsys):
        store = _local_store(tmp_path)
        bad = world.advance({"docs/a.md": "x\n"}, "bad")
        assert _run(world, {bad: _run_entry(bad)}, store=store)[0] == 0, "floor: bad deployed"
        _git(world.dev, "revert", "--no-edit", bad)
        _git(world.dev, "push", "-q", "origin", "main")
        rev = _git(world.dev, "rev-parse", "HEAD")
        capsys.readouterr()
        # rev's tree is base's, and the host's checkout was at base (its clone started there),
        # so base is a twin this host ran; its local verdict is the one GitHub cannot replace.
        _local_record(store, world, world.base, "passed")
        code, _, _ = _run(world, {}, reachable=False, store=store)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == rev, out
        assert "LOCAL CI's verdict REUSED" in out and world.base[:10] in out

    def test_no_store_on_the_host_says_nothing_of_a_local_runner(self, world, tmp_path, capsys):
        store = {"path": str(tmp_path / "absent"), "owner": os.getuid()}
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, store=store)
        out = capsys.readouterr().out
        assert code == 0 and "local runner" not in out, out


class TestWhichRunnerASentenceNames:
    def test_each_opening_names_its_source(self):
        mod = _script()
        assert mod.verdict_source(f"{mod.LOCAL_PASSED} for abc: x") == "local"
        assert mod.verdict_source(f"{mod.LOCAL_REUSED}: x") == "local"
        assert mod.verdict_source(f"{mod.LOCAL_FAILED} for abc: x") == "local"
        assert mod.verdict_source("PENDING: the local runner is running for abc") == "local"
        assert mod.verdict_source(f"{mod.BOTH_DISAGREE} for abc") == "both"
        assert mod.verdict_source(f"{mod.OVERRIDDEN} ('why') for abc") == "override"
        assert mod.verdict_source("CI passed for abc: run #3, https://x") == "github"
        assert mod.verdict_source("CI's verdict REUSED: abc") == "github"
        assert mod.verdict_source(f"{mod.GATE_PASSED} for abc: x") == "gate"
        assert mod.verdict_source(f"{mod.GATE_REUSED} for abc: x") == "gate"


class TestTheLocalWaitBound:
    """`--wait` on a local run: about 2.5 times its last ten finished runs' median, never below
    GitHub's bound (a run measured is the bound's basis; CLAUDE.md, bounds from measurement)."""

    def test_the_median_of_the_last_ten_finished_push_runs(self, world, tmp_path):
        mod = _script()
        store = _local_store(tmp_path)
        shas = [world.advance({"app.py": f"v = {i}\n"}) for i in range(12)]
        for i, sha in enumerate(shas):
            # The two oldest are long (and fall outside the last ten); the rest take 2,000 s, so
            # 2.5 times their median is above GitHub's bound (2900 s since C3395).
            _local_record(store, world, sha, "passed" if i % 3 else "failed",
                          duration=(9_000.0 if i < 2 else 2_000.0),
                          ended=f"2026-11-03T{10 + i:02d}:00:00Z")
        assert mod.local_wait_bound(store) == 5_000

    def test_no_finished_run_or_short_runs_keep_githubs_bound(self, world, tmp_path):
        mod = _script()
        store = _local_store(tmp_path)
        assert mod.local_wait_bound(store) == mod.WAIT_BOUND_S
        sha = world.advance({"app.py": "v = 2\n"})
        _local_record(store, world, sha, "passed", duration=60.0)
        assert mod.local_wait_bound(store) == mod.WAIT_BOUND_S
        _local_record(store, world, sha, "running", duration=99_999.0)
        assert mod.local_wait_bound(store) == mod.WAIT_BOUND_S


# ───────────────────────────────── the deploy bar (the operator's decision, 2026-11-11)

#: Step 4e's two passed runs, as scripts/nmas-gate records them (tests/test_nmas_gate.py
#: `test_nmas_deploy_reads_the_gates_note_as_passed_with_the_harness_run` holds the two ends).
HARNESS_STEPS = [{"number": "4e", "name": f"the container harness on Python {v}",
                  "result": f"passed in 42 s: app test run on {v}"} for v in ("3.5", "3.9")]


def _gate_note(world, sha, *, scope="full", harness=True, tree=None, base=None, raw=None,
               fields=None):
    """A gate verdict for *sha* written as scripts/nmas-gate step 9 writes it, a note under
    refs/notes/nmas-gate made in dev and pushed to origin; *fields* replace the note's own,
    and *raw* replaces the JSON text."""
    steps = [{"number": "4", "name": "the suite", "result": "a: 12 passed in 3.1s"}]
    steps += HARNESS_STEPS if harness is True else (harness or [])
    parent = subprocess.run(["git", "-C", world.dev, "rev-parse", "-q", "--verify", f"{sha}^"],
                            capture_output=True, text=True).stdout.strip()
    note = {"schema": 1, "sha": sha,
            "tree": tree or _git(world.dev, "rev-parse", f"{sha}^{{tree}}"),
            "base": base or parent or None, "state": "passed",
            "scope": scope, "steps": steps, "workers": 2, "python": "3.12.3",
            "host": "workstation", "at": "2026-11-11T20:00:00Z", "gate": "e" * 40}
    note.update(fields or {})
    path = os.path.join(world.dev, ".git", "gate-note.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(raw if raw is not None else json.dumps(note))
    _git(world.dev, "notes", "--ref=refs/notes/nmas-gate", "add", "-f", "-F", path, sha)
    _git(world.dev, "push", "-q", "origin", "refs/notes/nmas-gate")
    return note


class TestTheGatesVerdict:
    """The operator's deploy bar (2026-11-11): "a sha whose GATE passed may be pushed and
    deployed at once; GitHub CI is a second check, not a requirement." The gate's note on
    origin takes the local runner's place in the two-verdict rule; each case driven through
    `main()` against real repositories, the notes fetched from the real origin."""

    @staticmethod
    def _pending(sha):
        return _run_entry(sha, conclusion=None, status="in_progress")

    @pytest.fixture
    def nostore(self, tmp_path):
        return {"path": str(tmp_path / "no-local-runner"), "owner": os.getuid()}

    def test_a_gate_green_deploys_while_github_still_runs_and_says_so(self, world, nostore,
                                                                      capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        _gate_note(world, sha)
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=nostore)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha and restarted, out
        assert f"GATE passed for {sha[:10]}" in out and "GitHub's own run: run #" in out
        assert "on workstation in Python 3.12.3" in out
        assert _audit_rows(world)[-1]["ci_source"] == "gate"

    def test_a_gate_green_deploys_when_github_cannot_be_asked(self, world, nostore, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        _gate_note(world, sha)
        code, _, _ = _run(world, {}, reachable=False, store=nostore)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "GATE passed" in out and "could not ask GitHub (URLError" in out

    def test_a_missing_github_verdict_is_never_waited_for_on_a_gate_green(self, world, nostore,
                                                                          capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        _gate_note(world, sha)
        code, _, calls = _run(world, {}, store=nostore, wait=True)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "GitHub's own run: no run yet" in out
        assert sum("head_sha=" in c for c in calls) == 1, calls

    def test_a_gate_green_with_github_red_is_refused_naming_both(self, world, nostore, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        _gate_note(world, sha)
        code, restarted, _ = _run(world, {sha: _run_entry(sha, conclusion="failure")},
                                  store=nostore)
        err = capsys.readouterr().err
        assert code == 1 and _head(world) == world.base and not restarted, err
        assert f"{_script().BOTH_DISAGREE} for {sha[:10]}: the gate passed it" in err
        assert "GitHub's CI failed it (run #" in err

    def test_the_operators_override_deploys_a_gate_green_over_githubs_red(self, world, nostore,
                                                                          capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        _gate_note(world, sha)
        reason = "GitHub's runner image lost its Firefox"
        code, _, _ = _run(world, {sha: _run_entry(sha, conclusion="failure")}, store=nostore,
                          override=reason)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "OVERRIDDEN" in out and "the gate passed it" in out
        assert _audit_rows(world)[-1]["override"]["reason"] == reason

    def test_a_github_green_with_no_note_deploys_and_says_the_gate_has_none(self, world,
                                                                            nostore, capsys):
        other = world.advance({"app.py": "v = 2\n"})
        _gate_note(world, other)                          # origin holds notes, none for sha
        sha = world.advance({"app.py": "v = 3\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, store=nostore)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert f"CI passed for {sha[:10]}" in out
        assert f"The gate: no gate verdict for {sha[:10]}" in out
        assert _audit_rows(world)[-1]["ci_source"] == "github"

    def test_no_notes_on_origin_say_nothing_of_the_gate(self, world, nostore, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        code, _, _ = _run(world, {sha: _run_entry(sha)}, store=nostore)
        out = capsys.readouterr().out
        assert code == 0 and "The gate:" not in out and "GATE" not in out, out
        _fetch_from_real_origin(world)
        assert _script().gate_verdict(world.host, sha)["state"] == "absent"

    @pytest.mark.parametrize("spoil", ["another tree", "another sha", "not json", "schema 2",
                                       "failed", "no steps", "too large"])
    def test_a_note_that_cannot_be_read_or_is_not_this_commits_is_never_green(
            self, world, nostore, capsys, spoil):
        sha = world.advance({"app.py": "v = 2\n"})
        if spoil == "another tree":
            _gate_note(world, sha, tree="0" * 40)
        elif spoil == "another sha":
            _gate_note(world, sha, fields={"sha": "f" * 40})
        elif spoil == "not json":
            _gate_note(world, sha, raw='{"schema": 1, "state": "passed"')
        elif spoil == "schema 2":
            _gate_note(world, sha, fields={"schema": 2})
        elif spoil == "failed":
            _gate_note(world, sha, fields={"state": "failed"})
        elif spoil == "no steps":
            _gate_note(world, sha, fields={"steps": None})
        else:
            _gate_note(world, sha, fields={"padding": "x" * (1 << 16)})
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=nostore)
        err = capsys.readouterr().err
        assert code == 7 and _head(world) == world.base and not restarted, err
        assert "GATE passed" not in err
        want = {"another tree": "not this commit's", "too large": "larger than"}.get(
            spoil, "could not be read")
        assert "The gate: " in err and want in err, err

    def test_origins_notes_that_cannot_be_fetched_are_never_green(self, world, nostore, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        _gate_note(world, sha)
        mod = _script()
        code, sentence = mod.ci_verdict(world.host, sha, get=lambda p: (0, None, "offline"),
                                        store=nostore,
                                        fetch=lambda repo: ("error", "origin's notes could not "
                                                            "be fetched (timed out)"))
        assert code != mod.OK and "GATE passed" not in sentence, sentence
        assert "could not be fetched (timed out): never a pass" in sentence

    @staticmethod
    def _fetching(monkeypatch, answers):
        """`nmas-deploy`'s git, answering each notes fetch from *answers* in turn (an error's
        words, or None for a fetch that worked); returns the fetches made."""
        mod = _script()
        made = []

        def git(repo, *args, check=True):
            made.append(args)
            words = answers[min(len(made), len(answers)) - 1]
            if words:
                raise RuntimeError(f"git {' '.join(args)}: {words}")
            return ""
        monkeypatch.setattr(mod, "git", git)
        return mod, made

    LOCK = ("error: cannot lock ref 'refs/notes/nmas-gate': is at 3ce23d64 but expected "
            "be1f6694")

    def test_a_fetch_that_lost_the_lock_to_another_is_tried_again(self, monkeypatch):
        # C4612: the app's ci_agreement reader fetches the same ref into the same checkout.
        mod, made = self._fetching(monkeypatch, [self.LOCK, None])
        slept = []
        assert mod.fetch_gate_notes("/repo", sleep=slept.append) == ("fetched", "")
        assert len(made) == 2 and slept == [mod.NOTES_LOCK_WAIT_S]

    def test_a_lock_lost_every_time_is_never_a_pass_and_says_how_often(self, monkeypatch):
        mod, made = self._fetching(monkeypatch, [self.LOCK])
        slept = []
        state, words = mod.fetch_gate_notes("/repo", sleep=slept.append)
        assert state == "error" and len(made) == mod.NOTES_LOCK_TRIES == 3, (state, made)
        assert len(slept) == 2 and f"tried {mod.NOTES_LOCK_TRIES} times" in words, words
        assert "cannot lock ref" in words

    def test_c4676_the_deploys_own_fetch_lost_to_another_is_tried_again(self):
        # C4676: `_deploy`'s fetch of origin lost refs/remotes/origin/main's lock to another
        # fetch on the host (2026-12-27, b135), and the deploy ended in a traceback.
        mod, made, slept = _script(), [], []

        def run(repo, *args):
            made.append(args)
            if len(made) == 1:
                raise RuntimeError("git fetch --quiet origin: error: cannot lock ref "
                                   "'refs/remotes/origin/main': is at e66b22a8 but expected "
                                   "eb9f794c")
            return ""
        assert mod.fetch_retrying("/repo", sleep=slept.append, run=run) is None
        assert made == [("fetch", "--quiet", "origin")] * 2 and slept == [mod.NOTES_LOCK_WAIT_S]

    def test_c4676_a_deploy_whose_fetch_fails_is_refused_by_name_and_moves_nothing(
            self, world, nostore, capsys):
        sha = world.advance({"app.py": "v = 2\n"})
        before = _head(world)

        def gone(mod):
            os.rename(world.origin, world.origin + ".gone")
        code, restarted, _calls = _run(world, {sha: _run_entry(sha)}, store=nostore,
                                       setup=gone)
        out = capsys.readouterr()
        assert code == _script().COULD_NOT_ASK and not restarted, (code, out.out)
        assert "origin could not be fetched (" in out.out + out.err
        assert "nothing moved" in out.out + out.err and _head(world) == before
        assert "Traceback" not in out.err

    def test_a_fetch_that_failed_otherwise_is_not_tried_again(self, monkeypatch):
        mod, made = self._fetching(monkeypatch, ["fatal: unable to access origin: timed out"])
        slept = []
        state, words = mod.fetch_gate_notes("/repo", sleep=slept.append)
        assert state == "error" and len(made) == 1 and not slept, (state, made)
        assert "tried" not in words and "timed out" in words

    @pytest.mark.parametrize("path", ["modules/sdn/loop.py", "tests/containers/compose.yml",
                                      "scripts/nmas-harness"])
    def test_a_gate_green_that_ran_the_harness_covers_the_harness_paths(self, world, nostore,
                                                                        capsys, path):
        sha = world.advance({path: "v = 2\n"})
        _gate_note(world, sha)
        code, _, calls = _run(world, {sha: self._pending(sha)}, store=nostore, jobs=[])
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == sha, out
        assert "the harness paths changed, and the gate ran the harness" in out
        assert not any("/jobs" in c for c in calls), "GitHub's harness jobs are not asked"

    @pytest.mark.parametrize("harness", [None, [{"number": "4e", "name": "the container "
                                                 "harness on Python 3.5, 3.9",
                                                 "result": "not run, the suite is a stand-in"}]])
    def test_a_gate_green_without_a_passed_harness_needs_githubs_harness(
            self, world, nostore, capsys, harness):
        """An older gate's note (no step 4e) or one whose 4e did not run: C2753's rule as for
        the local runner, GitHub's harness jobs must be green."""
        sha = world.advance({"modules/apps/channel.py": "v = 2\n"})
        _gate_note(world, sha, harness=harness)
        jobs = TestTheLocalRunnersVerdict._harness(conclusion=None, status="in_progress")
        code, restarted, _ = _run(world, {sha: self._pending(sha)}, store=nostore, jobs=jobs)
        both = capsys.readouterr()
        words = both.out + both.err
        assert code == 7 and _head(world) == world.base and not restarted, words
        assert "the gate passed" in words and "which the gate's verdict does not show" in words
        assert "GitHub's harness jobs must be green, and they are pending" in words
        code, _, _ = _run(world, {sha: self._pending(sha)}, store=nostore,
                          jobs=TestTheLocalRunnersVerdict._harness())
        assert code == 0 and _head(world) == sha, capsys.readouterr()

    def test_a_docs_only_note_is_green_on_its_parents_full_verdict(self, world, nostore, capsys):
        code_sha = world.advance({"modules/sdn/loop.py": "v = 2\n"})
        _gate_note(world, code_sha)
        docs = world.advance({"docs/a.md": "x\n"})
        _gate_note(world, docs, scope="docs", harness=[])
        code, _, _ = _run(world, {docs: self._pending(docs)}, store=nostore, jobs=[])
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == docs, out
        assert f"docs only, its code that of {code_sha[:10]}, which the gate passed" in out
        assert "the gate ran the harness" in out, "the parent's full run covers the harness"

    @pytest.mark.parametrize("parent", ["no note", "another base"])
    def test_a_docs_only_note_without_a_full_verdict_under_it_is_not_green(
            self, world, nostore, capsys, parent):
        code_sha = world.advance({"app.py": "v = 2\n"})
        docs = world.advance({"docs/a.md": "x\n"})
        if parent == "another base":
            _gate_note(world, code_sha)
            _gate_note(world, docs, scope="docs", base=world.base)
        else:
            _gate_note(world, docs, scope="docs")
        code, restarted, _ = _run(world, {docs: self._pending(docs)}, store=nostore)
        err = capsys.readouterr().err
        assert code == 7 and _head(world) == world.base and not restarted, err
        assert f"the gate passed {docs[:10]}'s docs only" in err, err

    def test_a_rollback_takes_its_twins_gate_verdict_without_github(self, world, nostore,
                                                                    capsys):
        """`scripts/nmas-rollback` makes a new commit with an old tree and no gate run: the
        gate's verdict on the commit this checkout ran with that tree is reused (C1669)."""
        _gate_note(world, world.base)
        bad = world.advance({"app.py": "v = 9\n"}, "bad")
        assert _run(world, {bad: _run_entry(bad)}, store=nostore)[0] == 0, "floor: bad deployed"
        _git(world.dev, "revert", "--no-edit", bad)
        _git(world.dev, "push", "-q", "origin", "main")
        rev = _git(world.dev, "rev-parse", "HEAD")
        capsys.readouterr()
        code, _, _ = _run(world, {}, reachable=False, store=nostore)
        out = capsys.readouterr().out
        assert code == 0 and _head(world) == rev, out
        assert f"{_script().GATE_REUSED} for {rev[:10]}: its tree is that of " \
               f"{world.base[:10]}" in out
        assert _audit_rows(world)[-1]["ci_source"] == "gate"


class TestADocsOnlyRunJudgesItsDocsAlone:
    """C3145: a docs-only push's CI run tests the doc set alone (ci.yml's scope job, one
    `test (docs)` job), so its green is no verdict on the code under it: GitHub's path judged
    only the target's own runs, and a docs commit on a red code commit would have deployed it.
    The docs-only green now takes its parent's verdict."""

    def _verdict(self, world, runs_by_sha, docs_runs, target):
        mod = _script()
        real = mod.git

        def git(repo, *args, check=True):
            if args[:2] == ("remote", "get-url"):
                return "github-nmas:owner/repo.git"
            return real(repo, *args, check=check)
        mod.git = git
        _fetch_from_real_origin(world)
        _git(world.host, "fetch", "-q", "origin")

        def get(path):
            if "/jobs" in path:
                rid = path.split("/runs/")[1].split("/")[0]
                names = ["test (docs)"] if rid in docs_runs else ["test (a)", "test (browser1)"]
                return 200, {"jobs": [{"name": n} for n in names]}, ""
            sha = path.split("head_sha=")[1].split("&")[0]
            return 200, {"workflow_runs": runs_by_sha.get(sha, [])}, ""
        return mod, mod.github_verdict(world.host, target, get=get)

    @staticmethod
    def _runs(sha, conclusion="success"):
        return [dict(r, id=sha) for r in _run_entry(sha, conclusion)]

    def test_a_docs_only_green_on_a_red_code_commit_is_refused(self, world):
        code = world.advance({"app.py": "v = 2\n"}, "code")
        docs = world.advance({"docs/notes.md": "words\n"}, "docs")
        mod, (rc, words) = self._verdict(
            world, {code: self._runs(code, "failure"), docs: self._runs(docs)}, {docs}, docs)
        assert rc == mod.CI_REFUSED, words
        assert "docs only" in words and code[:10] in words and "FAILED" in words, words

    def test_a_docs_only_green_on_a_green_code_commit_deploys_naming_both(self, world):
        code = world.advance({"app.py": "v = 2\n"}, "code")
        docs = world.advance({"docs/notes.md": "words\n"}, "docs")
        mod, (rc, words) = self._verdict(
            world, {code: self._runs(code), docs: self._runs(docs)}, {docs}, docs)
        assert rc == mod.OK and "docs only" in words and code[:10] in words, words

    def test_a_full_run_s_green_is_its_own_verdict(self, world):
        code = world.advance({"app.py": "v = 2\n"}, "code")
        mod, (rc, words) = self._verdict(world, {code: self._runs(code)}, set(), code)
        assert rc == mod.OK and words.startswith(f"CI passed for {code[:10]}"), words
