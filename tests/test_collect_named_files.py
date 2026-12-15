"""C2517: a run given a list of test files collects those files alone (tests/conftest.py's
`pytest_ignore_collect`). Given its 170 file arguments, a CI shard's collection made a Module
for every file of `tests/` once per argument (146,896 of them for browser1, 16 of its 38
profiled seconds), and every xdist worker repeated it. The hook is asked with a run's
arguments as pytest hands them over (`config.args`, relative to `invocation_params.dir`); its
answers are read here for each kind of path pytest asks about. No address is read or written,
so the IPv4/IPv6 parity rule has no case here."""
import os
from pathlib import Path
from types import SimpleNamespace

from tests import conftest

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
A, B, OTHER = "tests/test_collect_named_files.py", "tests/test_suite_bound.py", "test_csp.py"


def run(*args, where=ROOT):
    """A run's config as the hook reads it."""
    return SimpleNamespace(args=list(args), invocation_params=SimpleNamespace(dir=where))


def ignored(config, path) -> bool:
    return conftest.pytest_ignore_collect(Path(path), config) is True


class TestAListOfFiles:
    def test_only_the_named_files_are_collected(self):
        config = run(A, B)
        assert not ignored(config, ROOT / A) and not ignored(config, ROOT / B)
        assert ignored(config, TESTS / OTHER)

    def test_the_folders_that_hold_them_are_walked_and_others_are_not(self):
        config = run(A, B)
        assert not ignored(config, TESTS) and not ignored(config, ROOT)
        assert ignored(config, TESTS / "fixtures")

    def test_a_package_s_init_and_a_conftest_are_never_ignored(self):
        config = run(A)
        assert not ignored(config, TESTS / "__init__.py")
        assert not ignored(config, TESTS / "conftest.py")

    def test_a_node_id_names_its_file(self):
        config = run(f"{A}::TestAListOfFiles::test_a_node_id_names_its_file", B)
        assert not ignored(config, ROOT / A) and ignored(config, TESTS / OTHER)

    def test_arguments_are_read_from_where_the_run_was_started(self):
        config = run("test_collect_named_files.py", where=TESTS)
        assert not ignored(config, ROOT / A) and ignored(config, TESTS / OTHER)

    def test_a_file_is_named_by_its_real_path(self, tmp_path):
        """A link to a named file names the file itself, as pytest's path does."""
        link = tmp_path / "linked.py"
        os.symlink(ROOT / A, link)
        config = run(str(link))
        assert not ignored(config, ROOT / A) and ignored(config, TESTS / OTHER)


class TestAnythingElseIgnoresNothing:
    def test_a_folder_among_the_arguments(self):
        config = run(A, "tests")
        assert conftest.pytest_ignore_collect(TESTS / OTHER, config) is None
        assert conftest.pytest_ignore_collect(TESTS / "fixtures", config) is None

    def test_no_arguments(self):
        assert conftest.pytest_ignore_collect(TESTS / OTHER, run()) is None

    def test_a_file_that_is_not_there(self):
        config = run(A, "tests/test_not_a_file_here.py")
        assert conftest.pytest_ignore_collect(TESTS / OTHER, config) is None

    def test_a_file_that_is_not_python(self):
        config = run(A, "tests/shard_weights.json")
        assert conftest.pytest_ignore_collect(TESTS / OTHER, config) is None
