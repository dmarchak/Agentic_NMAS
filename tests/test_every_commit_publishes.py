"""C223: every commit in a list's repository publishes, by construction.

Abandon committed through `git(repo, ..., "commit", ...)` directly and never
reached the post-commit push hook, so its commit stayed on the host while
onboarding's commit, one step earlier on the same list and remote, went out
(the operator's R10 demo, 2026-09-29: `7a72258` local, `cf4d96d` on GitHub).
The sweep found the same bypass at four more sites: the rename commit, both
migration commits and the list repository's first commit (`config_git`).

So pushing is a property of committing: `repo.commit()` commits and hands the
commit to the hooks. What is held here:

- no call in the program or its scripts names ``"commit"`` to git except the
  one inside `repo.commit()` (an AST scan, with a floor, and a subprocess
  argument list counts too);
- a caller that commits with ``publish_now=False`` (because it tags between
  committing and pushing) calls `repo.publish()` itself, except `init_repo`,
  whose two commits are carried by the write path that called it (declared);
- nothing outside `repo.publish()` calls `run_post_commit`;
- abandon, driven for real, hands its commit to the hooks.
"""

import ast
import os
import subprocess

import pytest

from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: The one function allowed to name "commit" to git.
CHOKEPOINT = ("modules/nsot/repo.py", "commit")
#: Callers that commit with publish_now=False and are NOT required to publish,
#: with the reason.
DEFERS_WITHOUT_PUBLISHING = {
    ("modules/nsot/repo.py", "_init_repo_locked"): (
        "its first commit and its .gitignore top-up run on a write path, whose own commit "
        "follows and pushes the branch, carrying them, or at a network's creation (C931), "
        "when the network has no remote to push to and its first push carries them"),
}
#: Commits in ANOTHER repository than a list's NSoT repository (the one the push hook serves),
#: with the reason. Each must still be found by the scan (no ghosts).
OTHER_REPOSITORY = {
    ("scripts/nmas-gate", "commit_judged_by_parent"): (
        "the developer's commit gate commits in the APPLICATION's own repository, never a "
        "list's (in its snapshot worktree since 2026-10-25, moving the branch by compare and "
        "swap; judged by the parent commit's hooks since 2026-11-03, C2365), and pushes it "
        "itself with --push"),
    ("scripts/nmas-rollback", "main"): (
        "a rollback commits a revert in the APPLICATION's own repository, never a list's "
        "(C1669), and pushes it itself with --push"),
}


def _program_files():
    out = []
    for top in ("modules", "routes", "scripts"):
        for path in tracked(top):
            if "__pycache__" in path:
                continue
            f = os.path.basename(path)
            if f.endswith(".py"):
                out.append(path)
            elif top == "scripts" and "." not in f:
                with open(path, "rb") as fh:
                    if b"python" in fh.readline():
                        out.append(path)
    out.append(os.path.join(ROOT, "app.py"))
    return out


def _parse(path):
    """*path*'s tree: the process's one parse of it (tests/source_index.py, C3594), read only."""
    from tests import source_index

    return source_index.tree(path)


def _functions(tree):
    """(qualified name, node) for every function, nested ones included."""
    out = []

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{prefix}{child.name}"
                out.append((name, child))
                walk(child, name + ".")
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{prefix}{child.name}.")
    walk(tree, "")
    return out


def _enclosing(tree, node):
    best = ""
    for name, fn in _functions(tree):
        if fn.lineno <= node.lineno <= (fn.end_lineno or fn.lineno):
            best = name          # nested functions come later, so the innermost wins
    return best


def _call_name(call):
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def direct_git_commits(tree):
    """Nodes that name "commit" to git: a git()/_git()/git_raw() call with a
    "commit" argument, or a list/tuple holding both "git" and "commit"."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _call_name(node) in ("git", "_git", "git_raw"):
            if any(isinstance(a, ast.Constant) and a.value == "commit" for a in node.args):
                found.append(node)
        elif isinstance(node, (ast.List, ast.Tuple)):
            consts = {e.value for e in node.elts if isinstance(e, ast.Constant)}
            if {"git", "commit"} <= consts:
                found.append(node)
    return found


def deferred_commits(tree):
    """commit(..., publish_now=False) calls."""
    return [n for n in ast.walk(tree)
            if isinstance(n, ast.Call) and _call_name(n) in ("commit", "_commit")
            and any(k.arg == "publish_now" and isinstance(k.value, ast.Constant)
                    and k.value.value is False for k in n.keywords)]


def _calls_in(fn, names):
    return any(isinstance(n, ast.Call) and _call_name(n) in names for n in ast.walk(fn))


def _rel(path):
    return os.path.relpath(path, ROOT)


@pytest.fixture(scope="module")
def program():
    trees = {_rel(p): _parse(p) for p in _program_files()}
    assert len(trees) >= 200 and "modules/nsot/repo.py" in trees
    return trees


class TestOneCommit:
    def test_nothing_but_the_chokepoint_names_commit_to_git(self, program):
        sites = [(p, _enclosing(t, n), n.lineno)
                 for p, t in program.items() for n in direct_git_commits(t)]
        # The floor: the scan must see the one it allows, or it sees nothing.
        assert [(p, f) for p, f, _ in sites if (p, f) == CHOKEPOINT], \
            "the scan did not find the chokepoint's own git commit: it is blind"
        stray = [f"{p}:{line} in {f or '<module>'}" for p, f, line in sites
                 if (p, f) != CHOKEPOINT and (p, f) not in OTHER_REPOSITORY]
        found = {(p, f) for p, f, _ in sites}
        assert set(OTHER_REPOSITORY) <= found, ("a declared other-repository commit the scan no "
                                                f"longer sees: {set(OTHER_REPOSITORY) - found}")
        assert not stray, ("a commit outside repo.commit() never reaches the push hook "
                           "(C223): " + "; ".join(stray))

    def test_a_deferred_commit_is_published_by_its_caller(self, program):
        seen, missing = [], []
        for p, tree in program.items():
            fns = dict(_functions(tree))
            for call in deferred_commits(tree):
                where = _enclosing(tree, call)
                seen.append((p, where))
                if (p, where) in DEFERS_WITHOUT_PUBLISHING:
                    continue
                if not _calls_in(fns[where], ("publish",)):
                    missing.append(f"{p}:{call.lineno} in {where}")
        # Floor: save_golden (twice), _commit_paths and _init_repo_locked (twice) defer.
        assert len(seen) >= 5, seen
        assert not missing, "a commit deferred and never published: " + "; ".join(missing)

    def test_the_declared_exemptions_exist(self, program):
        present = {(p, _enclosing(t, c)) for p, t in program.items()
                   for c in deferred_commits(t)}
        assert set(DEFERS_WITHOUT_PUBLISHING) <= present, "a ghost exemption"

    def test_only_publish_calls_the_hooks(self, program):
        callers = [f"{p}:{n.lineno} in {_enclosing(t, n)}"
                   for p, t in program.items() for n in ast.walk(t)
                   if isinstance(n, ast.Call) and _call_name(n) == "run_post_commit"
                   and not (p == "modules/nsot/repo.py" and _enclosing(t, n) == "publish")]
        assert not callers, "the hooks are reached around repo.publish(): " + "; ".join(callers)


class TestTheScanCanFail:
    def test_a_planted_direct_commit_is_found(self):
        tree = ast.parse("def f(repo):\n    _repo.git(repo, '-c', 'a=b', 'commit', '-m', 'x')\n")
        assert len(direct_git_commits(tree)) == 1

    def test_a_planted_subprocess_commit_is_found(self):
        tree = ast.parse("import subprocess\nsubprocess.run(['git', '-C', r, 'commit', '-m', m])\n")
        assert len(direct_git_commits(tree)) == 1

    def test_a_read_is_not_a_commit(self):
        tree = ast.parse("git(repo, 'rev-parse', '--verify', 'HEAD^{commit}')\n")
        assert direct_git_commits(tree) == []

    def test_a_planted_deferred_commit_without_publish_is_found(self):
        tree = ast.parse("def f(repo):\n    commit(repo, 'm', publish_now=False)\n")
        (call,) = deferred_commits(tree)
        fn = dict(_functions(tree))["f"]
        assert not _calls_in(fn, ("publish",))


@pytest.fixture
def repo_dir(tmp_path, monkeypatch):
    from modules.nsot import repo as _repo

    list_dir = tmp_path / "probe"
    path = str(list_dir / "config_repo")
    os.makedirs(os.path.join(path, "host_vars"), exist_ok=True)
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda n: str(list_dir))
    monkeypatch.setattr("modules.device._load_device_lists_config",
                        lambda: {"lists": {"Probe": "probe"}})
    monkeypatch.setattr("modules.credentials._FILE", str(tmp_path / "creds.json"))
    fired = []
    monkeypatch.setattr("modules.nsot.hooks.run_post_commit", fired.append)
    _repo.init_repo(path)
    return path, fired


class TestItPublishesForReal:
    def test_commit_hands_its_sha_and_list_to_the_hooks(self, repo_dir):
        from modules.nsot import repo as _repo

        path, fired = repo_dir
        with open(os.path.join(path, "host_vars", "x.yml"), "w") as fh:
            fh.write("hostname: x\n")
        with _repo.repo_lock(path):
            _repo.git(path, "add", "host_vars/x.yml")
            rc, sha, _ = _repo.commit(path, "x\n\nSource: test\nActor: t\n", source="test")
        head = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        assert rc == 0 and sha == head
        assert [(c["list_name"], c["sha"]) for c in fired] == [("Probe", head)], \
            "the list is resolved from the repository when the caller names none"

    def test_init_repo_commits_without_publishing(self, repo_dir):
        path, fired = repo_dir
        assert fired == [], "init_repo's commits are carried by the caller's"

    def test_a_failed_commit_publishes_nothing(self, repo_dir):
        from modules.nsot import repo as _repo

        path, fired = repo_dir
        with _repo.repo_lock(path):
            rc, sha, _ = _repo.commit(path, "nothing staged")
        assert rc != 0 and sha == "" and fired == []

    def test_abandon_hands_its_commit_to_the_hooks(self, repo_dir):
        """The operator's R10 case, through the real abandon."""
        from tests.test_onboard_abandon import _onboard
        from modules.nsot.onboard import abandon_onboarding

        path, fired = repo_dir
        _onboard(path)
        before = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"],
                                capture_output=True, text=True).stdout.strip()
        fired.clear()
        out = abandon_onboarding(path, "bp1", "Probe", actor="t",
                                 remove_netbox=lambda l, h, dry_run=False, **k:
                                 {"ok": True, "deleted": [], "skipped": []})
        # Every commit abandon made, oldest first: the intent's removal and, since C1468,
        # the identity's release (its manifest write, committed as its own last step).
        made = subprocess.run(["git", "-C", path, "log", "--reverse", "--format=%H %s",
                               f"{before}..HEAD"],
                              capture_output=True, text=True).stdout.strip().splitlines()
        assert [m.split(" ", 1)[1] for m in made] == [
            "abandon: bp1 - onboarding withdrawn", "abandon: bp1 - identity released"], (out, made)
        assert [(c["list_name"], c["sha"]) for c in fired] == [
            ("Probe", m.split()[0]) for m in made]


def _unrecorded_failures(func_src: str) -> list:
    """Every `return {"ok": False, ...}` in *func_src* not preceded, in its own
    block, by a `record_push*` call: an outcome only the log would hold."""
    import ast
    import textwrap

    tree = ast.parse(textwrap.dedent(func_src))
    bad = []

    def failing(node):
        return (isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
                and any(isinstance(k, ast.Constant) and k.value == "ok"
                        and isinstance(v, ast.Constant) and v.value is False
                        for k, v in zip(node.value.keys, node.value.values))
                and not drawn_by_the_reader(node))

    def drawn_by_the_reader(node):
        # The one exit that cannot record: remote.json is UNREADABLE, so there is no record to
        # write to. The publication reader draws that state itself (`record: unreadable`,
        # danger; modules/readers/remote_publication.py), so it is not the log's alone (R18).
        return any(isinstance(n, ast.Name) and n.id == "unreadable" for n in ast.walk(node))

    def recorded(stmt):
        return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                   and n.func.attr.startswith("record_push") for n in ast.walk(stmt))

    for node in ast.walk(tree):
        for field in ("body", "orelse", "handlers", "finalbody"):
            block = getattr(node, field, None)
            if not isinstance(block, list):
                continue
            for i, stmt in enumerate(block):
                if failing(stmt) and not any(recorded(s) for s in block[:i]):
                    bad.append(f"line {stmt.lineno}")
    return bad


def test_every_push_the_hook_does_not_make_is_recorded_where_the_reader_reads():
    """The operator, 2026-10-01: four commits HELD at the publication gate for
    four hours, the reason in the log alone, so the row said "not pushed" with
    no cause. Every non-publishing exit of the push hook records itself
    (`record_push_held`, `record_push_failure`), by AST over the hook."""
    import inspect

    from modules.nsot import archive

    # The hook and the body it runs under the publish lock (R18).
    for fn in (archive.push_hook, archive._push_locked):
        src = inspect.getsource(fn)
        assert src.count('"ok": False') >= 1, f"the scan finds {fn.__name__}'s failing exits"
        assert _unrecorded_failures(src) == [], fn.__name__


def test_the_scan_finds_an_unrecorded_failure():
    planted = '''
def hook(c):
    if c:
        return {"ok": False, "error": "held"}
    R.record_push_failure("x", actor="a", reason="r")
    return {"ok": False, "error": "failed"}
'''
    assert _unrecorded_failures(planted) == ["line 4"]
