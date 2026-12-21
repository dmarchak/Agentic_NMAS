"""scripts/nmas-case-expect-check: a recorded case's expectation changes only with the operator's
approval (board TI item 7, docs/TEST_INTEGRITY.md; C4610).

Driven as a subprocess against a real git repository built here (git's GIT_* variables
stripped, so nothing reaches the checkout this runs in, C2357), holding one case file under
tests/fixtures/ai_cases/ and a blind set's cases and answer key:

- **Refused without the trailer:** a case's `expect` changed, a case removed, a case file
  removed, and an answer key's line edited, each named with its file and case.
- **Free:** a case added, a case's other fields changed, the file's whitespace and key order
  changed, a line added to an answer key, and a change outside the two folders.
- **The trailer:** a proper `Approved-By` passes; one quoting fewer than three words, or naming
  anyone but `operator`, is refused (scripts/nmas-guard-check's own judgement, reused).
- **Which commit:** `--message` reads the index against HEAD; `--range` names the commit it
  refuses.
"""

import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "nmas-case-expect-check")
CASES = "tests/fixtures/ai_cases/explain/recorded.json"
BLIND = "tests/fixtures/blind_sets/explain/blind_cases.json"
KEY = "tests/fixtures/blind_sets/explain/blind_answer_key.md"
OK = 'Approved-By: operator — "Approve the case seven change"'


def _doc(cases):
    return json.dumps({"task": "explain", "cases": cases}, indent=2) + "\n"


START = {
    CASES: _doc([{"n": 1, "name": "a", "expect": {"cause": "link down"}},
                 {"n": 2, "name": "b", "expect": {"cause": "acl"}, "why": "x"}]),
    BLIND: _doc([{"n": 7, "expect": {"flag": True}}]),
    KEY: "# Key\n\n- case 7: the ACL on r4\n",
    "modules/m.py": "X = 1\n",
}


def _env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    return env


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, env=_env(),
                          capture_output=True, text=True, timeout=30).stdout.strip()


def _write(repo, files):
    for path, text in files.items():
        p = repo / path
        if text is None:
            p.unlink()
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _write(root, START)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "start")
    return root


def _staged(repo, files, message):
    """The commit being made: *files* staged, *message* as the commit-msg hook hands it."""
    _write(repo, files)
    _git(repo, "add", "-A")
    msg = repo.parent / "message.txt"
    msg.write_text(message)
    return subprocess.run([sys.executable, SCRIPT, "--repo", str(repo), "--message", str(msg)],
                          capture_output=True, text=True, env=_env(), timeout=60)


def _cases(*cases):
    return {CASES: _doc(list(cases))}


A = {"n": 1, "name": "a", "expect": {"cause": "link down"}}
B = {"n": 2, "name": "b", "expect": {"cause": "acl"}, "why": "x"}


class TestRefusedWithoutTheTrailer:
    @pytest.mark.parametrize("files, said", [
        (_cases(A, dict(B, expect={"cause": "nothing found"})),
         f"{CASES}: case n=2: expect changed"),
        (_cases(A), f"{CASES}: case n=2 removed"),
        ({CASES: None}, f"{CASES}: its 2 case(s) are gone or unreadable"),
        ({CASES: "not json"}, f"{CASES}: its 2 case(s) are gone or unreadable"),
        ({BLIND: _doc([{"n": 7, "expect": {"flag": False}}])}, f"{BLIND}: case n=7: expect changed"),
        ({KEY: "# Key\n\n- case 7: the ACL on r6\n"},
         f"{KEY}: 1 line(s) of the answer key removed or edited"),
    ])
    def test_each_change_is_refused_and_named(self, repo, files, said):
        r = _staged(repo, files, "a change\n")
        assert r.returncode == 1, r.stdout + r.stderr
        assert f"REFUSED   {said}" in r.stdout
        assert "excuse with: Approved-By: operator" in r.stderr

    def test_a_proper_approval_passes_it_and_is_said(self, repo):
        r = _staged(repo, _cases(A, dict(B, expect={"cause": "nothing found"})),
                    f"a change\n\n{OK}\n")
        assert r.returncode == 0, r.stdout + r.stderr
        assert f"approved  {CASES}: case n=2: expect changed" in r.stdout

    @pytest.mark.parametrize("trailer", [
        'Approved-By: operator — "yes"',
        'Approved-By: someone — "Approve the case seven change"',
    ])
    def test_an_improper_approval_is_refused(self, repo, trailer):
        r = _staged(repo, _cases(A), f"a change\n\n{trailer}\n")
        assert r.returncode == 1
        assert f"REFUSED   {CASES}: case n=2 removed" in r.stdout


class TestFree:
    @pytest.mark.parametrize("files", [
        _cases(A, B, {"n": 3, "expect": {"cause": "new"}}),
        _cases(A, dict(B, why="a better reason")),
        {CASES: json.dumps({"cases": [dict(reversed(list(A.items()))), B], "task": "explain"})},
        {KEY: "# Key\n\n- case 7: the ACL on r4\n- case 8: added\n"},
        {"modules/m.py": "X = 2\n"},
    ])
    def test_a_change_that_keeps_every_expectation_passes(self, repo, files):
        r = _staged(repo, files, "a change\n")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "no recorded expectation changed: passes" in r.stdout


class TestWhichCommit:
    def test_a_range_names_the_commit_it_refuses(self, repo):
        _write(repo, _cases(A))
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "drop case 2")
        sha = _git(repo, "rev-parse", "HEAD")[:12]
        r = subprocess.run([sys.executable, SCRIPT, "--repo", str(repo), "--range", "HEAD~1..HEAD"],
                           capture_output=True, text=True, env=_env(), timeout=60)
        assert r.returncode == 1
        assert f"REFUSED: {sha} {CASES}: case n=2 removed" in r.stderr

    def test_the_index_is_read_not_the_working_tree(self, repo):
        _write(repo, _cases(A))
        msg = repo.parent / "message.txt"
        msg.write_text("nothing staged\n")
        r = subprocess.run([sys.executable, SCRIPT, "--repo", str(repo), "--message", str(msg)],
                           capture_output=True, text=True, env=_env(), timeout=60)
        assert r.returncode == 0, r.stdout + r.stderr
