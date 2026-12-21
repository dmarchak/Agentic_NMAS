"""scripts/nmas-register-weekly: the register's downgrades for the week's review (board TI item 6,
docs/TEST_INTEGRITY.md; C4609).

Held on a register of the test's own, committed version by version in a temporary repository:
an open A row re-sorted to B, an A row closed, a commit naming an A row "in part" (and a B row,
not listed), a row re-tagged off "Phase 8: blocks" while open (the cap's count before and after
said), and a `Guards-Existing` trailer, each listed under its commit; a B row re-sorted, an A row re-tagged
with its Phase 8 tag kept, and a commit outside the window are not.
"""

import importlib.machinery
import importlib.util
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _script():
    path = os.path.join(ROOT, "scripts", "nmas-register-weekly")
    loader = importlib.machinery.SourceFileLoader("nmas_register_weekly", path)
    spec = importlib.util.spec_from_loader("nmas_register_weekly", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def _row(rid, bucket, p8=True):
    tag = "Phase 8: blocks 1.0" if p8 else "Phase 8: after"
    return (f"| {rid} | **A finding {rid}** *[area tests; {tag}]* "
            f"| **[{bucket}: blocks something; sorted 2026-11-01]** | `x.py` |")


def _register(open_rows, closed=()):
    out = ["# Register", "", "## A. Open", "", "| # | Finding | Status | Where |", "|---|---|---|---|"]
    out += open_rows
    out += ["", "## Closed", "", "| # | Finding | Status | Reason |", "|---|---|---|---|"]
    out += [f"| {rid} | **A finding {rid}** | **[A: blocks it; sorted 2026-11-01]** done | Fixed. |"
            for rid in closed]
    return "\n".join(out) + "\n"


def _commit(repo, text, message, when):
    os.makedirs(os.path.join(repo, "docs"), exist_ok=True)
    with open(os.path.join(repo, "docs", "OPEN_FINDINGS.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com",
               GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    subprocess.run(["git", "-C", repo, "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", repo, "commit", "-q", "-m", message], check=True, env=env)
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=True).stdout.strip()


@pytest.fixture
def history(tmp_path):
    repo = str(tmp_path / "r")
    subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
    rows = {"C1": _row("C1", "A"), "C2": _row("C2", "A"), "C3": _row("C3", "A"),
            "C4": _row("C4", "B"), "C5": _row("C5", "A"), "C6": _row("C6", "B")}
    shas = {}
    shas["before"] = _commit(repo, _register(list(rows.values())), "the start",
                             "2026-12-01T12:00:00Z")
    rows["C1"] = _row("C1", "B")
    shas["down"] = _commit(repo, _register(list(rows.values())), "C1 re-sorted",
                           "2026-12-08T10:00:00Z")
    del rows["C2"]
    shas["closed"] = _commit(repo, _register(list(rows.values()), closed=["C2"]), "C2: fixed",
                             "2026-12-08T11:00:00Z")
    rows["C4"] = _row("C4", "B", p8=False)
    rows["C6"] = _row("C6", "C")
    shas["cap"] = _commit(repo, _register(list(rows.values()), closed=["C2"]),
                          "C4 re-tagged and C6 re-sorted", "2026-12-08T12:00:00Z")
    rows["C5"] = _row("C5", "A") + " "
    shas["part"] = _commit(
        repo, _register(list(rows.values()), closed=["C2"]),
        "C5 in part: half of it, C4 in part too\n\nGuards-Existing: tests/test_x.py::test_y — the premise it "
        "stands on, true before this change", "2026-12-09T09:00:00Z")
    rows["C3"] = _row("C3", "C")
    _commit(repo, _register(list(rows.values()), closed=["C2"]), "C3 re-sorted, after the window",
            "2026-12-16T09:00:00Z")
    return repo, shas


def _report(repo):
    return _script().report(repo, "2026-12-08T00:00:00Z", "2026-12-15T00:00:00Z")


def _section(lines, title):
    start = next(i for i, l in enumerate(lines) if l.startswith(f"## {title}"))
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start], [l for l in lines[start + 1:end] if l]


class TestTheWeeksMoves:
    def test_an_a_row_re_sorted_down_is_listed_under_its_commit(self, history):
        repo, shas = history
        head, lines = _section(_report(repo), "A rows re-sorted down")
        assert head == "## A rows re-sorted down: 1"
        assert lines == [f"C1 A → B  {shas['down'][:10]} C1 re-sorted"]

    def test_an_a_row_closed_is_listed(self, history):
        repo, shas = history
        head, lines = _section(_report(repo), "A rows closed:")
        assert lines == [f"C2 A → closed  {shas['closed'][:10]} C2: fixed"]

    def test_a_commit_naming_an_a_row_in_part_is_listed(self, history):
        repo, shas = history
        head, lines = _section(_report(repo), "A rows closed in part")
        assert lines == [f"C5 A, in part  {shas['part'][:10]} C5 in part: half of it, C4 in part too"]

    def test_a_row_leaving_the_cap_while_open_says_both_tags_and_both_counts(self, history):
        repo, shas = history
        head, lines = _section(_report(repo), "rows that left the Phase 8 cap")
        said = f"(cap 5 → 3)  {shas['cap'][:10]} C4 re-tagged and C6 re-sorted"
        assert lines == [
            f"C4 B, Phase 8: blocks → B, not Phase 8: blocks  {said}",
            f"C6 B, Phase 8: blocks → C, Phase 8: blocks  {said}"]

    def test_the_cap_is_counted_at_both_ends(self, history):
        repo, _shas = history
        lines = _report(repo)
        assert lines[1] == "# 4 commits changed the register; the cap 6 at the start, 3 at the end"

    def test_each_guards_existing_trailer_is_listed_with_its_test_and_reason(self, history):
        repo, shas = history
        head, lines = _section(_report(repo), "Guards-Existing")
        assert head == "## Guards-Existing: 1"
        assert lines == [f"{shas['part'][:10]} C5 in part: half of it, C4 in part too",
                         "    tests/test_x.py::test_y — the premise it stands on, true before "
                         "this change"]

    def test_a_move_outside_the_window_is_not_listed(self, history):
        repo, _shas = history
        assert not any(l.startswith("C3 ") for l in _report(repo))


class TestTheCommandLine:
    def test_a_date_that_is_not_one_is_usage(self, capsys):
        assert _script().main(["--since", "last week"]) == 2
        assert "YYYY-MM-DD" in capsys.readouterr().err

    def test_a_directory_with_no_register_is_usage(self, tmp_path, capsys):
        repo = str(tmp_path / "empty")
        subprocess.run(["git", "init", "-q", repo], check=True)
        assert _script().main(["--repo", repo]) == 2
        assert "holds no docs/OPEN_FINDINGS.md at HEAD" in capsys.readouterr().err
