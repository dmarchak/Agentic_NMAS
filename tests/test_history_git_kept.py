"""History's git reads kept while the repository does not move (C3166).

Measured on the NMAS host, 2026-12-17: Default's timeline ran 7 `git log`s a load, 0.58 s of a
1.77 s warm load, on every load and every live redraw. Each answer is now kept, keyed by the
repository's HEAD and every ref (`git show-ref --head`) and the read's own arguments
(`history_sources._git`).

On tests/test_device_v2.py's lab (r3's golden committed in Lab's repository):

- a second load with nothing moved runs no `git log`, one `show-ref`, and draws the same rows;
- a commit between loads, or a tag added with no commit, moves the key: the reads run again,
  and the new commit's row is drawn;
- a failed read is never kept, and a repository with no refs keeps nothing;
- the kept answers are bounded (`GIT_KEPT_MAX`).
"""
import subprocess

import pytest

from modules import history_sources as HS
from tests.test_device_v2 import lab  # noqa: F401 (the fixture)


@pytest.fixture
def counted(monkeypatch):
    """Every git subcommand the timeline runs, by name, and nothing kept from another test."""
    from modules.nsot import repo as R

    monkeypatch.setattr(HS, "_git_kept", {}, raising=False)
    asked = []
    real = R.git

    def git(repo, *args):
        asked.append(args[0] if args else "")
        return real(repo, *args)
    monkeypatch.setattr(R, "git", git)
    return asked


def _ref():
    from modules.nsot import listref
    return listref.resolve("Lab")


def _shas(got):
    return [e.get("sha") for e in got["events"] if e.get("sha")]


class TestKeptWhileNothingMoves:
    def test_a_second_load_runs_no_git_log_and_draws_the_same_rows(self, lab, counted):  # noqa: F811
        first = HS.timeline(_ref())
        assert counted.count("log") >= 3, counted
        assert _shas(first), "the lab's golden commit is a row"
        del counted[:]
        second = HS.timeline(_ref())
        assert counted.count("log") == 0, counted
        assert counted.count("show-ref") == 1, counted
        assert _shas(second) == _shas(first)

    def test_a_commit_between_loads_is_read_and_drawn(self, lab, counted):  # noqa: F811
        from modules.nsot.repo import GoldenItem, save_golden

        before = _shas(HS.timeline(_ref()))
        text = open(lab["repo"] + "/golden/r3.cfg", encoding="utf-8").read()
        out = save_golden("Lab", [GoldenItem("r3", text + "! a line\n", "10.255.1.13",
                                             platform="cisco_iosxe")],
                          source="capture", actor="op@example.com", baseline=False)
        assert out.get("commit"), out
        del counted[:]
        after = HS.timeline(_ref())
        assert counted.count("log") >= 3, counted
        assert _shas(after)[0].startswith(out["commit"][:7]) and _shas(after)[1:] == before

    def test_a_tag_with_no_commit_moves_the_key(self, lab, counted):  # noqa: F811
        HS.timeline(_ref())
        subprocess.run(["git", "-C", lab["repo"], "tag", "walk-tag"], check=True,
                       capture_output=True)
        del counted[:]
        HS.timeline(_ref())
        assert counted.count("log") >= 3, "a ref the rows name (%D) moved, so they are read"


class TestWhatIsNeverKept:
    def test_a_failed_read_is_read_again(self, lab, monkeypatch):  # noqa: F811
        from modules.nsot import repo as R

        monkeypatch.setattr(HS, "_git_kept", {})
        ctx = {"ref": _ref()}
        real, calls = R.git, []

        def failing(repo, *args):
            calls.append(args[0])
            return (128, "", "fatal: planted") if args[0] == "log" else real(repo, *args)
        monkeypatch.setattr(R, "git", failing)
        assert HS._git(ctx, "log", "-1")[0] == 128
        assert HS._git(ctx, "log", "-1")[0] == 128
        assert calls.count("log") == 2 and not HS._git_kept

    def test_a_repository_with_no_refs_keeps_nothing(self, lab, monkeypatch):  # noqa: F811
        monkeypatch.setattr(HS, "_git_kept", {})
        ctx = {"ref": _ref(), "refs": ""}
        assert HS._git(ctx, "log", "-1")[0] == 0
        assert not HS._git_kept

    def test_the_kept_answers_are_bounded(self, lab, monkeypatch):  # noqa: F811
        monkeypatch.setattr(HS, "_git_kept", {})
        monkeypatch.setattr(HS, "GIT_KEPT_MAX", 3)
        ctx = {"ref": _ref()}
        for n in range(1, 6):
            HS._git(ctx, "log", f"--max-count={n}")
        assert len(HS._git_kept) == 3
        assert [k[2][1] for k in HS._git_kept] == ["--max-count=3", "--max-count=4",
                                                     "--max-count=5"]
