"""scripts/nmas_reach.py, the map `nmas-pregate --nearest` ranks by, and `nmas-coverage reach`,
which fetches it: each function's test files cut from the nightly's drill-down; what a change
touches in a module; the rank; and the fetch, from the newest run that kept a drill-down (a red
one too), keeping nothing when none can be read. `--nearest` itself: tests/test_nmas_pregate.py."""

import importlib.machinery
import importlib.util
import io
import json
import os
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name, rel):
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


class _Reach:
    """The module, loaded at its first use, so a test fails in its own body without it."""
    def __getattr__(self, name):
        return getattr(_load("nmas_reach_under_test", "scripts/nmas_reach.py"), name)


@pytest.fixture
def R():
    return _Reach()


def _report(**fns):
    return {"data": "per test", "modules": {"modules/a.py": {"function_list": [
        {"name": name, "unit_tests": [f"tests/{t}.py::T::test_x" for t in unit],
         "other_tests": [f"tests/{t}.py::test_y[1-2]" for t in other]}
        for name, (unit, other) in fns.items()]}}}


def test_each_function_keeps_the_files_of_every_test_that_ran_it(R):
    got = R.distil(_report(f=(["test_b", "test_a"], ["test_b", "test_c"]), g=([], [])),
                   "abc", "d", 1)
    names = {fn: [got["files"][i] for i in at] for fn, at in got["modules"]["modules/a.py"].items()}
    assert {k: sorted(v) for k, v in names.items()} == {
        "f": ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"], "g": []}
    with pytest.raises(ValueError, match="not per test"):
        R.distil(dict(_report(), data="by tier"), "abc", "d", 1)


def test_a_change_touches_its_defs_and_those_reading_a_value_it_changed(R):
    text = ("import os\n\nLIMIT = 3\n\n\ndef reads():\n    return LIMIT\n\n\n"
            "class C:\n    def m(self):\n        return 1\n\n\ndef other():\n    return reads()\n")
    assert R.touched(text, [(3, 3)]) == {"LIMIT", "reads"}
    assert R.touched(text, [(12, 12)]) == {"C"}
    # An import line binds no function; a caller is the map's to know, not this.
    assert R.touched(text, [(1, 1)]) == set()
    assert R.touched(text, [(7, 7)]) == {"reads"}


def test_a_function_few_files_run_counts_for_more_than_one_many_run(R):
    many = [f"test_m{i}" for i in range(9)]
    reach = R.distil(_report(**{"rare": (["test_near"], []), "C.common": (many, []),
                                "still": (["test_still"], [])}), "abc", "d", 1)
    got, unmeasured = R.nearest(reach, {"modules/a.py": {"rare", "C", "new"},
                                        "modules/gone.py": {"z"}}, 3)
    assert [t for t, _p, _n in got] == ["tests/test_near.py", "tests/test_m0.py",
                                        "tests/test_m1.py"]
    assert got[0][1:] == (1.0, 1)
    assert unmeasured == ["modules/a.py::new", "modules/gone.py::z"]


class _GitHub:
    """scripts/nmas-ci-log stood in: two nightlies, the newest with no drill-down."""

    REPO = "o/r"

    def __init__(self, kept):
        self.kept, self.asked = kept, []
        self._real = _load("nmas_ci_log_for_reach_test", "scripts/nmas-ci-log")

    def read_token(self):
        return "t"

    def _json(self, answer):
        return answer

    def unzip_into(self, data, out):
        return self._real.unzip_into(data, out)

    def get(self, path, token, timeout=30):
        self.asked.append(path)
        if "/workflows/" in path:
            return {"workflow_runs": [
                {"id": i, "run_number": i, "head_sha": f"{i}" * 40, "created_at": "2026-12-19"}
                for i in (9, 8)]}
        if path.endswith("/artifacts"):
            return {"artifacts": [{"name": "coverage-drilldown", "id": 70, "expired": False}]
                    if "/runs/8/" in path and self.kept else [{"name": "drilldown-a", "id": 1}]}
        assert path.endswith("/artifacts/70/zip"), path
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            z.writestr("coverage.json", json.dumps(_report(f=(["test_a"], []))))
        return type("A", (), {"body": data.getvalue()})


@pytest.mark.parametrize("kept", [True, False])
def test_the_newest_run_that_kept_a_drill_down_is_kept_or_nothing_is(tmp_path, monkeypatch,
                                                                     capsys, kept):
    store = tmp_path / "cache" / "reach.json"
    monkeypatch.setenv("NMAS_TEST_REACH", str(store))
    monkeypatch.syspath_prepend(os.path.join(ROOT, "scripts"))
    monkeypatch.delitem(__import__("sys").modules, "nmas_reach", raising=False)
    tool = _load("nmas_coverage_cli_under_test", "scripts/nmas-coverage")
    rc = tool._reach(None, L=_GitHub(kept))
    if kept:
        assert rc == 0
        got = json.loads(store.read_text())
        assert (got["run"], got["commit"], got["files"]) == (8, "8" * 40, ["tests/test_a.py"])
    else:
        assert rc == 2 and not store.exists()
        assert "none of the newest 2 runs" in capsys.readouterr().err
