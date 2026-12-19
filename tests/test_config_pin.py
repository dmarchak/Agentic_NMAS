"""The config repository's pin follows the release that runs (C1602; modules/nsot/config_pin.py),
on a real config repository (tests/test_config_check.py's `lab`) and the application's own git
answered by a table of what it was asked.

- A release whose check differs moves the pin, one commit holding the pin alone, as Mercury; asked
  again it is current and commits nothing.
- A release whose check reads the same, a running commit that is not on origin/main, and a network
  with no pin commit nothing.
- A commit that is refused is said, and the next network is still asked.
- What the check reads (`CHECKED`) exists, and holds every module the check loads.
"""
import os
import subprocess
import sys

import pytest

from modules.nsot import config_pin as P
from modules.nsot import repo as R
from tests.test_config_check import LIST, ROOT, lab  # noqa: F401 (the fixture)

OLD, NEW = "a" * 40, "b" * 40
#: Loaded with the check and reading nothing of a config repository: the interpreter it runs in,
#: and Mercury's own stores, which the check runs without.
NOT_READ = {"modules/app_interpreter.py", "modules/config.py", "modules/credentials.py",
            "modules/filestore.py", "modules/secrets_store.py", "modules/settings_schema.py"}


def git_of(app):
    """The application's git: *app* ``{"published": bool, "differs": bool}``."""
    def git(verb, *args):
        if verb == "merge-base":
            assert args == ("--is-ancestor", NEW, "origin/main")
            return (0 if app.get("published", True) else 1), ""
        assert (verb, args[:4]) == ("diff", ("--quiet", OLD, NEW, "--"))
        assert args[4:] == P.CHECKED
        return (1 if app.get("differs", True) else 0), ""
    return git


@pytest.fixture
def pinned(lab):  # noqa: F811
    path = os.path.join(lab["repo"], P.PIN)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"repository=owner/name\nsha={OLD}\n")
    with R.repo_lock(lab["repo"]):
        assert R._commit_paths(LIST, [P.PIN], "the pin", ["Actor: t"], "pipeline")["ok"]
    return lab


def _log(repo):
    return R.git(repo, "log", "--format=%H")[1].split()


def test_a_release_that_checks_otherwise_moves_the_pin_in_one_commit(pinned):
    before = _log(pinned["repo"])
    (got,) = P.after_start(NEW, [LIST], git_of({}))
    assert (got["state"], got["words"]) == ("moved", f"moved from {OLD[:10]} to {NEW[:10]}")
    assert R.git_raw(pinned["repo"], "show", f"HEAD:{P.PIN}")[1] == \
        f"repository=owner/name\nsha={NEW}\n"
    assert _log(pinned["repo"])[1:] == before, "one commit"
    _rc, shown, _e = R.git(pinned["repo"], "show", "--name-only", "--format=%B", "HEAD")
    assert shown.split()[-1] == P.PIN and "Actor: Mercury" in shown
    assert "Source: pipeline" in shown
    (again,) = P.after_start(NEW, [LIST], git_of({}))
    assert again["state"] == "current" and _log(pinned["repo"])[1:] == before


@pytest.mark.parametrize("app,state", [({"differs": False}, "same"),
                                       ({"published": False}, "not_published")])
def test_what_leaves_the_pin_alone(pinned, app, state):
    before = _log(pinned["repo"])
    (got,) = P.after_start(NEW, [LIST], git_of(app))
    assert got["state"] == state and _log(pinned["repo"]) == before


def test_a_network_with_no_pin_has_no_pipeline(lab):  # noqa: F811
    before = _log(lab["repo"])
    (got,) = P.after_start(NEW, [LIST], git_of({}))
    assert got["state"] == "none" and _log(lab["repo"]) == before


def test_a_refused_commit_is_said_and_the_next_network_is_asked(pinned, monkeypatch, caplog):
    monkeypatch.setattr(R, "_commit_paths", lambda *a, **k: {"ok": False, "error": "refused: no"})
    got = P.after_start(NEW, [LIST, LIST], git_of({}))
    assert [g["state"] for g in got] == ["failed", "failed"]
    assert "the pin could not be moved" in caplog.text and "refused: no" in caplog.text


def test_a_running_commit_that_is_not_known_moves_nothing(pinned):
    assert P.after_start("", [LIST], git_of({})) == []


def test_what_the_check_reads_is_named(pinned, tmp_path):
    """Every module the check loads while it checks a real repository is under `CHECKED`, but
    the packages' own `__init__` files and `NOT_READ`."""
    assert all(os.path.exists(os.path.join(ROOT, p)) for p in P.CHECKED)
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import os, runpy, sys\n"
        f"sys.argv = ['nmas-config-check', {pinned['repo']!r}]\n"
        "try:\n"
        f"    runpy.run_path({os.path.join(ROOT, 'scripts', 'nmas-config-check')!r}, "
        "run_name='__main__')\n"
        "except SystemExit:\n    pass\n"
        f"root = {ROOT!r} + os.sep\n"
        "print('LOADED ' + ' '.join(sorted({os.path.relpath(m.__file__, root) for m in "
        "list(sys.modules.values()) if (getattr(m, '__file__', '') or '').startswith(root)})))\n")
    env = {k: v for k, v in os.environ.items() if k != "NMAS_DATA_DIR"}
    out = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True,
                         timeout=120, env=env, cwd=str(tmp_path)).stdout
    loaded = out.rsplit("LOADED ", 1)[1].split()
    assert "modules/nsot/config_check.py" in loaded and len(loaded) > 20, "floor"
    outside = [m for m in loaded if not m.startswith(tuple(P.CHECKED)) and
               not m.endswith("__init__.py") and m not in NOT_READ]
    assert " ".join(outside) == ""
