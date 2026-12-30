"""The nightly mutation run (scripts/nmas_mutation.py, CLI scripts/nmas-mutation, workflow
.github/workflows/mutation-nightly.yml; docs/TESTING.md, "Mutation testing"), tested without
mutmut: what a night plans from a real git history and the record, how it reads mutmut's real
output (captured 2026-10-14 in tests/fixtures/mutation/), when the measurement is broken, when
the night fails, and what it leaves for the next night. mutmut itself is dev-only and never
installed here; the workflow is checked as a file."""
import calendar
import fnmatch
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time

import pytest
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures", "mutation")


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load("nmas_mutation_under_test", "scripts/nmas_mutation.py")
EQ = _load("mutation_equivalent_under_test", "tests/mutation_equivalent.py")


def _fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as fh:
        return fh.read()


PROBE = ("modules/readers/reachability.py", "probe")
TCP = ("modules/integrations/monitoring_profile.py", "tcp_accepts")
CANARY_KILLED = {f"tests.mutation_canary.x_in_process__mutmut_{n}": "killed" for n in (1, 2)}
CANARY_KILLED.update({f"tests.mutation_canary.x_in_child__mutmut_{n}": "killed" for n in (1, 2)})
# A working canary's other direction (C1651): the function no test calls, every mutant alive.
CANARY_KILLED.update({f"tests.mutation_canary.x_untested__mutmut_{n}": "survived" for n in (1, 2)})


# ── What a night plans ────────────────────────────────────────────────────────────────────────

class TestWhatChanged:
    def test_the_lines_a_real_diff_changes(self):
        """`git diff -U0` of the two Lab 7 seam commits (f40c9da6~1..1dc672ea): each hunk's
        new lines, a pure addition (`+85`, no count) as its one line."""
        assert M.changed_lines(_fixture("seams.diff")) == {
            "modules/integrations/monitoring_profile.py": {51, 52, 53, 54, 55, 56, 59},
            "modules/readers/reachability.py": {71, 72, 73, 74, 75, 77, 78, 85, 87},
        }

    def test_a_pure_deletion_still_marks_its_function(self):
        diff = ("+++ b/modules/x.py\n"
                "@@ -5,2 +4,0 @@ def f():\n")
        assert M.changed_lines(diff) == {"modules/x.py": {4}}


V1 = '''\
def changed(x):
    def helper(y):
        return y + 1
    return helper(x)


def untouched(x):
    return x


class Box:
    @property
    def size(self):
        return 1

    def fill(self, n):
        return n * 2
'''

V2 = V1.replace("return y + 1", "return y + 2").replace("return 1\n", "return 3\n") \
    .replace("return n * 2", "return n * 4")


@pytest.fixture
def history(tmp_path):
    """A real git repository: this checkout's scope, an automation module whose nested helper,
    a property and a method change, a support route that changes, and a module deleted."""
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)
    os.makedirs(tmp_path / "tests")
    shutil.copy(os.path.join(ROOT, "tests", "coverage_scope.py"), tmp_path / "tests")
    for rel, text in (("modules/net.py", V1), ("modules/gone.py", "def x():\n    return 1\n"),
                      ("routes/page.py", "def view():\n    return 1\n")):
        os.makedirs(os.path.dirname(tmp_path / rel), exist_ok=True)
        (tmp_path / rel).write_text(text)
    git("init", "-q", "-b", "main")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "one")
    (tmp_path / "modules/net.py").write_text(V2)
    (tmp_path / "routes/page.py").write_text("def view():\n    return 2\n")
    os.remove(tmp_path / "modules/gone.py")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "two")
    head = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    return str(tmp_path), head


def _record(results, text=V2, qualname="untouched", open_=()):
    return {"hash": M.function_hash(text, qualname), "results": results, "open": list(open_)}


class TestThePlan:
    def test_the_first_night_mutates_the_counted_automation_functions_head_changed(self, history):
        """Against head's parent: the function holding the changed nested helper, and the
        method; never the property (not counted), the untouched function, the support route,
        or the deleted module; each whole."""
        root, head = history
        p = M.plan({}, head, root=root)
        assert p["planned"] == [("modules/net.py", "changed"), ("modules/net.py", "Box.fill")]
        assert p["base"] == M.git("rev-parse", f"{head}~1", root=root).strip()
        assert M.patterns(p) == ["modules.net.x_changed__mutmut_*",
                                 "modules.net.xǁBoxǁfill__mutmut_*"]

    def test_a_kept_function_runs_only_what_is_left_and_its_open_survivors(self, history):
        """C769: the record's results stand while the function's text is unchanged; only its
        mutants not yet checked, and its open survivors, run again, by name."""
        root, head = history
        rec = _record({"modules.net.x_untouched__mutmut_1": "killed",
                       "modules.net.x_untouched__mutmut_2": "survived",
                       "modules.net.x_untouched__mutmut_3": "not checked"},
                      open_=["modules.net.x_untouched__mutmut_2"])
        p = M.plan({"commit": head, "functions": {"modules/net.py::untouched": rec}}, head,
                   root=root)
        assert p["planned"] == [("modules/net.py", "untouched")] and p["dropped"] == []
        assert M.patterns(p) == ["modules.net.x_untouched__mutmut_2",
                                 "modules.net.x_untouched__mutmut_3"]

    def test_a_kept_function_whose_text_changed_starts_afresh(self, history):
        root, head = history
        base = M.git("rev-parse", f"{head}~1", root=root).strip()
        rec = _record({"modules.net.x_changed__mutmut_1": "not checked"}, text=V1,
                      qualname="changed")
        p = M.plan({"commit": base, "functions": {"modules/net.py::changed": rec,
                                                  "modules/gone.py::x": rec}}, head, root=root)
        assert p["dropped"] == ["modules/net.py::changed"]
        assert p["gone"] == ["modules/gone.py::x"], "deleted, not changed: said apart (D15)"
        assert ("modules/net.py", "changed") in p["planned"] and p["kept"] == {}
        assert "modules.net.x_changed__mutmut_*" in M.patterns(p)

    def test_known_debt_at_its_listed_text_is_not_run_again(self, history):
        """The operator, 2026-10-14: an open survivor on the debt list, its function's text the
        one it was listed at, is NOT run again; only unchecked mutants are, and a function with
        none is not planned at all. The control: the same record, the debt listed at another
        text, runs the open survivor again."""
        root, head = history
        m = "modules.net.x_untouched__mutmut_"
        h = M.function_hash(V2, "untouched")
        rec = _record({m + "1": "killed", m + "2": "survived", m + "3": "not checked"},
                      open_=[m + "2"])
        debt = {"functions": {"modules.net.untouched": {
            "path": "modules/net.py", "qualname": "untouched", "hash": h,
            "survivors": [{"was": "a", "now": "b", "reason": "r"}]}}}
        state = {"commit": head, "functions": {"modules/net.py::untouched": rec}}
        p = M.plan(state, head, root=root, debt=debt)
        assert M.patterns(p) == [m + "3"], "only the unchecked mutant runs"
        done = dict(rec, results={m + "1": "killed", m + "2": "survived"})
        q = M.plan({"commit": head, "functions": {"modules/net.py::untouched": done}}, head,
                   root=root, debt=debt)
        assert q["planned"] == [] and q["debt_not_rerun"] == ["modules/net.py::untouched"]
        assert "Known debt not run again (1 function(s))" in "\n".join(M.not_rerun_lines(q))
        moved_on = {"functions": {"modules.net.untouched": dict(
            debt["functions"]["modules.net.untouched"], hash="the text it was listed at")}}
        r = M.plan({"commit": head, "functions": {"modules/net.py::untouched": done}}, head,
                   root=root, debt=moved_on)
        assert M.patterns(r) == [m + "2"], "listed at another text: run again"

    def test_a_function_a_person_names_is_mutated_whole(self, history):
        root, head = history
        p = M.plan({"commit": head}, head, root=root, also=["modules/net.py::untouched"])
        assert M.patterns(p) == ["modules.net.x_untouched__mutmut_*"]
        with pytest.raises(ValueError, match="no counted function"):
            M.plan({"commit": head}, head, root=root, also=["modules/net.py::size"])

    def test_a_first_night_begins_where_the_nightly_was_added(self, history):
        """No record yet: everything since the commit that added the nightly workflow (so the
        first night is not an empty one), else head's parent."""
        root, head = history
        wf = os.path.join(root, ".github", "workflows")
        os.makedirs(wf)
        with open(os.path.join(wf, "mutation-nightly.yml"), "w", encoding="utf-8") as fh:
            fh.write("name: mutation-nightly\n")
        for args in (("add", "-A"), ("commit", "-qm", "the nightly")):
            subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c",
                            "user.email=t@example.invalid", *args], check=True,
                           capture_output=True)
        added = M.git("rev-parse", "HEAD", root=root).strip()
        assert M.first_base(added, root) == head, "head itself added it: its parent"
        for rel, text in (("modules/net.py", "\n\ndef later(x):\n    return x\n"),
                          ("routes/page.py", "\n# a route's comment, the night after\n")):
            with open(os.path.join(root, rel), "a", encoding="utf-8") as fh:
                fh.write(text)
            for args in (("add", "-A"), ("commit", "-qm", rel)):
                subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c",
                                "user.email=t@example.invalid", *args], check=True,
                               capture_output=True)
        p = M.plan({}, "HEAD", root=root)
        assert p["base"] == added, "not head's parent: two commits came after the nightly"
        assert p["planned"] == [("modules/net.py", "later")]

    def test_the_record_names_a_commit_never_a_moving_name(self, history):
        root, head = history
        assert M.plan({"commit": head}, "HEAD", root=root)["head"] == head
        assert M.plan({}, "main", root=root)["head"] == head

    def test_nothing_changed_and_nothing_kept_is_nothing_to_mutate(self, history):
        root, head = history
        p = M.plan({"commit": head}, head, root=root)
        assert p["planned"] == []
        assert "Nothing to mutate" in M.summary(p["base"], head, [], {}, [], 120)


def _commit_all(root, message, later_by):
    """Commit everything, its committer time *later_by* seconds after now (the cap orders by
    it, and a test's commits otherwise share one second)."""
    import time
    env = dict(os.environ, GIT_COMMITTER_DATE=f"@{int(time.time()) + later_by} +0000")
    for args in (("add", "-A"), ("commit", "-qm", message)):
        subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c",
                        "user.email=t@example.invalid", *args], check=True, capture_output=True,
                       env=env)
    return M.git("rev-parse", "HEAD", root=root).strip()


class TestTheCap:
    """C834 (night #12: 97 functions, 15 of 7,707 mutants reached; night #14's copy run past its
    bound): at most a cap of functions a night, the oldest unfinished first; the rest wait in
    the record, in their place, their results kept."""

    def _three(self, root):
        """`a` entered the record two commits ago (unfinished), `b` one commit ago; `c` and
        `d` change tonight."""
        old = M.git("rev-parse", "HEAD~1", root=root).strip()
        with open(os.path.join(root, "modules", "more.py"), "w", encoding="utf-8") as fh:
            fh.write("def a(x):\n    return x\n\n\ndef b(x):\n    return x\n")
        mid = _commit_all(root, "a and b", 100)
        with open(os.path.join(root, "modules", "more.py"), "a", encoding="utf-8") as fh:
            fh.write("\n\ndef c(x):\n    return x\n\n\ndef d(x):\n    return x\n")
        head = _commit_all(root, "c and d", 200)
        src = M.git("show", f"{head}:modules/more.py", root=root)

        def rec(q, since):
            return {"hash": M.function_hash(src, q), "since": since, "open": [],
                    "results": {f"modules.more.x_{q}__mutmut_1": "not checked"}}
        return {"commit": mid, "functions": {"modules/more.py::b": rec("b", mid),
                                             "modules/more.py::a": rec("a", old)}}, head

    def test_the_oldest_unfinished_go_first_and_the_rest_wait_in_the_record(self, history):
        root, _head = history
        state, head = self._three(root)
        p = M.plan(state, head, root=root, cap=2)
        assert p["planned"] == [("modules/more.py", "a"), ("modules/more.py", "b")]
        assert list(p["deferred"]) == ["modules/more.py::c", "modules/more.py::d"]
        assert all(r["whole"] and r["since"] == head and r["results"] == {}
                   for r in p["deferred"].values())
        nxt = M.next_state(head, p["planned"], {}, [], p["hashes"], deferred=p["deferred"],
                           since=p["since"])
        assert set(nxt["functions"]) == {"modules/more.py::c", "modules/more.py::d"}
        lines = "\n".join(M.deferred_lines(p))
        assert "2 function(s) tonight" in lines and "`modules/more.py::c` (not started)" in lines

    def test_a_function_left_waiting_runs_whole_in_its_turn_and_a_kept_one_keeps_its_results(
            self, history):
        root, _head = history
        state, head = self._three(root)
        first = M.plan(state, head, root=root, cap=1)
        assert first["planned"] == [("modules/more.py", "a")]
        assert first["deferred"]["modules/more.py::b"] == state["functions"]["modules/more.py::b"]
        nxt = M.next_state(head, first["planned"],
                           {"modules.more.x_a__mutmut_1": "killed"}, [], first["hashes"],
                           deferred=first["deferred"], since=first["since"])
        second = M.plan(nxt, head, root=root, cap=2)
        assert second["planned"] == [("modules/more.py", "b"), ("modules/more.py", "c")]
        assert M.patterns(second) == ["modules.more.x_b__mutmut_1", "modules.more.x_c__mutmut_*"]
        assert second["dropped"] == [], "a waiting function is not a dropped one"
        third = M.plan(M.next_state(head, second["planned"], {}, [], second["hashes"],
                                    deferred=second["deferred"], since=second["since"]),
                       head, root=root, cap=5)
        assert third["planned"] == [("modules/more.py", "d")] and third["deferred"] == {}

    def test_a_function_a_person_names_goes_first(self, history):
        root, _head = history
        state, head = self._three(root)
        p = M.plan(state, head, root=root, cap=1, also=["modules/more.py::d"])
        assert p["planned"] == [("modules/more.py", "d")]

    def test_a_named_function_the_record_holds_unfinished_continues_not_restarts(self,
                                                                                 history):
        """A function the record holds at this very text with mutants left (a budget cut it
        short), named tonight, goes first and runs only its unchecked mutants, its results
        kept: run whole, one larger than a budget never finishes (runs #34 and #36,
        2026-10-23). A named function the record does not hold is still mutated whole."""
        root, _head = history
        state, head = self._three(root)
        state["functions"]["modules/more.py::b"]["results"] = {
            "modules.more.x_b__mutmut_1": "killed", "modules.more.x_b__mutmut_2": "not checked"}
        p = M.plan(state, head, root=root, cap=1, also=["modules/more.py::b"])
        assert p["planned"] == [("modules/more.py", "b")]
        assert p["names"]["modules/more.py::b"] == ["modules.more.x_b__mutmut_2"]
        assert M.patterns(p) == ["modules.more.x_b__mutmut_2"]
        assert p["kept"]["modules/more.py::b"]["results"]["modules.more.x_b__mutmut_1"] == \
            "killed"
        whole = M.plan(state, head, root=root, cap=1, also=["modules/more.py::d"])
        assert M.patterns(whole) == ["modules.more.x_d__mutmut_*"]

    def test_a_record_from_before_the_cap_still_loads_and_is_the_oldest(self, history):
        """Earlier nights' records hold no `since` and no `whole`: they load as they are, their
        functions first in line, their results kept."""
        root, _head = history
        state, head = self._three(root)
        for rec in state["functions"].values():
            rec.pop("since")
        state["functions"]["modules/more.py::b"]["since"] = head
        p = M.plan(state, head, root=root, cap=1)
        assert p["planned"] == [("modules/more.py", "a")]
        assert p["names"]["modules/more.py::a"] == ["modules.more.x_a__mutmut_1"]

    def test_without_a_cap_everything_is_planned(self, history):
        root, _head = history
        state, head = self._three(root)
        assert len(M.plan(state, head, root=root)["planned"]) == 4


class TestTheFunctionHash:
    def test_it_follows_the_functions_own_text(self):
        assert M.function_hash(V1, "untouched") == M.function_hash(V2, "untouched")
        assert M.function_hash(V1, "changed") != M.function_hash(V2, "changed")
        assert M.function_hash(V1, "Box.fill") != M.function_hash(V2, "Box.fill")
        assert M.function_hash(V1, "Box.size") == "", "a property is not counted"
        assert M.function_hash(None, "changed") == ""


class TestTheTestsANightRuns:
    @pytest.mark.parametrize("source, picked", [
        ("from modules.readers import reachability as RE\n", True),
        ("import modules.readers.reachability\n", True),
        ("from modules.readers.reachability import probe\n", True),
        ("from modules.readers import job_health, reachability\n", True),
        ("def test_x():\n    from modules.readers import reachability\n", True),
        ("from modules.readers import reachability_other\n", False),
        ("from modules import readers\n", False),
        ('CASES = ["from modules.readers import reachability as RE\\n"]\n', False),
    ])
    def test_a_test_file_is_run_when_its_code_imports_the_module(self, source, picked):
        """Parsed, never searched: an import written inside a test's string data selected
        test_nmas_mutation.py itself (2026-10-14)."""
        got = M.tests_for(["modules/readers/reachability.py"], {"tests/test_x.py": source})
        assert got == (["tests/test_x.py"] if picked else [])


def _drilldown(folder, functions, tiers):
    """A coverage nightly's drill-down as its artifact holds it: coverage.json in
    scripts/nmas_coverage.py's shape (`modules` → `function_list`), and tiers/ in
    tests/conftest.py's records, under the report job's names."""
    modules = {}
    for k, tests in functions.items():
        path, q = k.split("::")
        modules.setdefault(path, {"function_list": []})["function_list"].append(
            {"name": q, "line": 1, "unit_tests": [t for t in tests if "unit" in t],
             "other_tests": [t for t in tests if "unit" not in t],
             "covered_unit": True, "covered_any": True})
    os.makedirs(os.path.join(folder, "tiers"))
    with open(os.path.join(folder, "coverage.json"), "w", encoding="utf-8") as fh:
        json.dump({"modules": modules, "data": "per test"}, fh)
    with open(os.path.join(folder, "tiers", "tiers-a-tiers-gw0-7.jsonl"), "w",
              encoding="utf-8") as fh:
        fh.writelines(json.dumps({"test": t, "tier": r}) + "\n" for t, r in tiers.items())
    return folder


class TestMeasuredReach:
    """C796, C834 (the operator, 2026-10-15): "test selection by MEASURED reach: the coverage
    nightly's per-test contexts say which tests execute each function, and a mutant runs only
    those". A function changed since the drill-down's commit, or new, has no measured reach yet
    and runs its module's importing test files, as before."""

    SOURCES = {"tests/test_net.py": "from modules import net\n",
               "tests/test_net_cli.py": "import modules.net\n",
               "tests/test_other.py": "import json\n"}
    REACH = {"modules/net.py::untouched": ["tests/test_other.py::test_unit_caller[1]",
                                           "tests/test_other.py::test_unit_caller[2]",
                                           "tests/test_net.py::TestA::test_unit_one"],
             "modules/net.py::changed": ["tests/test_net.py::TestA::test_unit_one"]}
    TIERS = {"tests/test_net_cli.py::test_script": "spawns",
             "tests/test_other.py::test_unit_caller[1]": "unit",
             "tests/test_net.py::TestA::test_unit_one": "unit"}

    def test_the_drilldown_is_read_with_each_tests_tier(self, tmp_path):
        reach = M.load_reach(_drilldown(str(tmp_path / "d"), self.REACH, self.TIERS))
        assert reach["functions"]["modules/net.py::untouched"] == sorted(
            self.REACH["modules/net.py::untouched"])
        assert reach["tiers"]["tests/test_net_cli.py::test_script"] == {"tier": "spawns",
                                                                         "children": None}
        assert M.load_reach(str(tmp_path / "none")) is None

    def test_a_function_unchanged_since_the_drilldown_is_measured_one_changed_or_new_is_not(
            self, history, tmp_path):
        root, head = history
        base = M.git("rev-parse", f"{head}~1", root=root).strip()
        reach = M.load_reach(_drilldown(str(tmp_path / "d"), self.REACH, self.TIERS))
        planned = [("modules/net.py", "untouched"), ("modules/net.py", "changed"),
                   ("modules/net.py", "Box.fill")]
        hashes = {M.key(f): M.function_hash(V2, f[1]) for f in planned}
        got = M.reach_fresh(planned, hashes, reach, base, head, root=root)
        assert got["fresh"] == ["modules/net.py::untouched"]
        then, now = M.function_hash(V1, "changed"), M.function_hash(V2, "changed")
        assert got["stale"] == {"modules/net.py::changed":
                                    f"its text hash changed since {base[:9]} "
                                    f"({then[:12]} there, {now[:12]} tonight)",
                                "modules/net.py::Box.fill":
                                    f"not in the drill-down of {base[:9]} (new since)"}
        assert got["map_hashes"]["modules/net.py::untouched"] == hashes[
            "modules/net.py::untouched"], "the same text hash at the map's commit: fresh"
        for reach_, commit, why in ((None, base, "no coverage drill-down"),
                                    (reach, "", "commit is not known"),
                                    (reach, "0" * 40, "not in this history"),
                                    (dict(reach, tiers={}), base, "holds no test tiers")):
            r = M.reach_fresh(planned, hashes, reach_, commit, head, root=root)
            assert why in r["unusable"] and r["fresh"] == [] and len(r["stale"]) == 3, why

    def test_a_measured_function_runs_its_measured_tests_and_its_files_child_starters(self):
        """Measured: the tests the contexts saw execute it (by function, so a parameter id that
        moved still selects), wherever they are (a caller's test that never imports it), and
        the importing files' child-starting tests (whose children are measured tonight); never
        the rest of those files. By import: the importing files whole."""
        reach = {"functions": self.REACH,
                 "tiers": {t: {"tier": r, "children": None} for t, r in self.TIERS.items()}}
        got = M.choose_tests([("modules/net.py", "untouched")], self.SOURCES, reach,
                             fresh=["modules/net.py::untouched"])
        assert got["tests"] == ["tests/test_net.py::TestA::test_unit_one",
                                "tests/test_net_cli.py::test_script",
                                "tests/test_other.py::test_unit_caller"]
        assert got["how"] == {"modules/net.py::untouched": "measured"}
        # Stale and not refreshed: never the map, never the importing files; it waits.
        stale = M.choose_tests([("modules/net.py", "untouched")], self.SOURCES, reach, fresh=[])
        assert stale == {"tests": [], "how": {"modules/net.py::untouched": "deferred"},
                         "deferred": ["modules/net.py::untouched"]}

    def test_a_test_file_changed_since_the_drilldown_runs_whole_and_absorbs_its_ids(self):
        """Its tests are newer than the measurement (a test added to kill a survivor, C824)."""
        reach = {"functions": self.REACH,
                 "tiers": {t: {"tier": r, "children": None} for t, r in self.TIERS.items()}}
        got = M.choose_tests([("modules/net.py", "untouched")], self.SOURCES, reach,
                             fresh=["modules/net.py::untouched"],
                             changed_tests=["tests/test_net.py"])
        assert got["tests"] == ["tests/test_net.py", "tests/test_net_cli.py::test_script",
                                "tests/test_other.py::test_unit_caller"]

    def test_an_id_head_no_longer_collects_is_dropped_and_a_moved_parameter_still_selects(self):
        collected = {"tests/a.py::test_x[new-id]", "tests/a.py::T::test_y"}
        assert M.valid_ids(["tests/a.py::test_x", "tests/a.py::T::test_y", "tests/a.py::gone"],
                           collected) == (["tests/a.py::test_x", "tests/a.py::T::test_y"],
                                          ["tests/a.py::gone"])
        assert M.function_level("tests/a.py::T::test_x[a-b[c]]") == "tests/a.py::T::test_x"

    def test_the_cli_writes_the_measured_selection_and_the_summary_says_how(self, history,
                                                                           monkeypatch, tmp_path):
        """Through the real plan step: mutmut's configuration names the measured tests (not the
        importing files), the plan records why each function's tests are what they are, and
        the summary says it."""
        root, head = history
        base = M.git("rev-parse", f"{head}~1", root=root).strip()
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        monkeypatch.setattr(cli.M, "plan", lambda state, h, also=(), debt=None, cap=None: M.plan(
            state, h, root=root, also=also, debt=debt, cap=cap))
        os.makedirs(os.path.join(root, "tests"), exist_ok=True)
        for rel, text in self.SOURCES.items():
            with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
                fh.write(text)
        asked = []

        def collected(files):
            asked.append(files)
            return {"tests/test_net.py::TestA::test_unit_one", "tests/test_net_cli.py::test_script",
                    "tests/test_other.py::test_unit_caller[1]",
                    "tests/test_other.py::test_caller_of_changed"}
        monkeypatch.setattr(cli, "_collected", collected)
        refreshed = []

        scopes = []

        def refresh(stale, out_, head_, files=None):
            """Tonight's refresh, as `_refresh` returns it: `changed` reached by a caller's test
            in a file that imports nothing of net, `Box.fill` by none."""
            refreshed.append(list(stale))
            scopes.append(files)
            return {"paths": ["modules/net.py"], "exit": 0, "seconds": 9, "failed": [],
                    "rerun": [], "why": "",
                    "reach": {"functions": {"modules/net.py::changed":
                                            ["tests/test_other.py::test_caller_of_changed"],
                                            "modules/net.py::Box.fill": []},
                              "tiers": {"tests/test_net_cli.py::test_script":
                                        {"tier": "spawns", "children": 1}},
                              "complete": True}}
        monkeypatch.setattr(cli, "_refresh", refresh)
        drill = _drilldown(str(tmp_path / "d"), self.REACH, self.TIERS)
        out = tmp_path / "out"

        def selection():
            cfg = open(os.path.join(root, "setup.cfg"), encoding="utf-8").read()
            return cfg.split("pytest_add_cli_args_test_selection =\n", 1)[1]
        # The measured function alone (the record covered head; a person names it).
        state = tmp_path / "state.json"
        state.write_text(json.dumps({"commit": head}))
        assert cli.main(["plan", "--state", str(state), "--head", head, "--out", str(out),
                         "--reach", drill, "--reach-commit", base,
                         "--also", "modules/net.py::untouched"]) == 0
        assert selection() == ("    tests/test_net.py::TestA::test_unit_one\n"
                               "    tests/test_net_cli.py::test_script\n"
                               "    tests/test_other.py::test_unit_caller\n"
                               f"    {M.CANARY_TESTS}\n"), "never the importing files whole"
        assert refreshed == [], "nothing stale: no refresh"
        asked.clear()
        # The first night: the two changed since the drill-down, refreshed tonight.
        assert cli.main(["plan", "--head", head, "--out", str(out), "--reach", drill,
                         "--reach-commit", base, "--reach-run", "38706838662",
                         "--reach-date", "2026-10-15T08:36:09Z",
                         "--also", "modules/net.py::untouched"]) == 0
        assert refreshed == [["modules/net.py::Box.fill", "modules/net.py::changed"]]
        assert scopes == [["tests/test_net.py", "tests/test_net_cli.py"]], \
            "a map without the module index: the module's importers, never the whole suite (C2353)"
        assert selection() == ("    tests/test_net.py::TestA::test_unit_one\n"
                               "    tests/test_net_cli.py::test_script\n"
                               "    tests/test_other.py::test_caller_of_changed\n"
                               "    tests/test_other.py::test_unit_caller\n"
                               f"    {M.CANARY_TESTS}\n"), \
            "the refreshed reach, never net's importing files whole"
        p = json.load(open(out / "plan.json", encoding="utf-8"))
        assert p["selection"]["how"] == {"modules/net.py::untouched": "measured",
                                         "modules/net.py::changed": "refreshed",
                                         "modules/net.py::Box.fill": "refreshed"}
        assert p["selection"]["map"] == {"run": "38706838662", "commit": base,
                                         "date": "2026-10-15T08:36:09Z", "unusable": ""}
        assert asked == [["tests/test_net.py", "tests/test_net_cli.py", "tests/test_other.py"]]
        text = "\n".join(M.selection_lines(p))
        assert f"The coverage map ({base[:9]}) measured 1 of the 3" in text
        assert "the stale-map rule: refresh" in text
        assert f"- `modules/net.py::changed`: refreshed (its text hash changed since {base[:9]}" \
            in text

    def test_the_summary_names_the_tests_whose_children_were_not_measured(self):
        p = {"selection": {"how": {"m.py::f": "measured"}, "ids": 3, "files": 0,
                           "reach_commit": "a" * 40, "unusable": "", "stale": {}}}
        ran = {"spawning_tests": [SPAWN, SPAWN_2], "children_reached": {SPAWN: ["m.x_f"]},
               "children_unmeasured": [SPAWN_2], "associations_added": 4}
        text = "\n".join(M.selection_lines(p, ran))
        assert "2 test(s) start a child of ours; 1 measured" in text
        assert f"1 not measured, so added to every function as before: `{SPAWN_2}`" in text


TOY_A = "def span(lo, hi):\n    return abs(hi - lo)\n"
TOY_B = "def span(lo, hi):\n    return hi - lo + 1\n"
#: The planted mutant: one mutmut 3.8 makes of TOY_B (its operator swap; the walk of
#: 2026-10-15 made it as `x_span__mutmut_2`).
TOY_MUTANT = TOY_B.replace("hi - lo + 1", "hi + lo + 1")
CALLER_A = "def width(x):\n    return 10 - x\n"
CALLER_B = "from modules import toy\n\n\ndef width(x):\n    return toy.span(x, 10)\n"
TEST_TOY = ("from modules import toy\n\n\ndef test_never_negative():\n"
            "    assert toy.span(0, 0) >= 0\n")
#: The test that only NOW reaches span, through its caller, importing nothing of toy.
TEST_CALLER = ("from modules.toy_caller import width\n\n\ndef test_width():\n"
               "    assert width(3) == 8\n")
#: A stand-in for scripts/nmas-test in the planted repository: pytest, unconfined (the suite
#: running this is confined already), through the interpreter `_refresh` names.
SHIM = '#!/bin/sh\nexec "$PYTHON" -m pytest "$@"\n'


def _toy_git(root, *args):
    subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    *args], check=True, capture_output=True)


@pytest.fixture
def planted(tmp_path, monkeypatch):
    """The operator's planted case (2026-10-15) in a real repository: commit A, the coverage
    map's commit, holds `toy.span` reached only by test_toy; commit B changes span, makes
    `toy_caller.width` call it, and adds test_toy_caller, which reaches span only through
    width and never imports toy. Returns (root, A, B)."""
    root = str(tmp_path / "repo")
    for rel, text in (("modules/toy.py", TOY_A), ("modules/toy_caller.py", CALLER_A),
                      ("tests/test_toy.py", TEST_TOY), ("pytest.ini", "[pytest]\npythonpath = .\n")):
        os.makedirs(os.path.dirname(os.path.join(root, rel)) or root, exist_ok=True)
        with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
            fh.write(text)
    _toy_git(root, "init", "-q", "-b", "main")
    _toy_git(root, "add", "-A")
    _toy_git(root, "commit", "-qm", "A: the map's commit")
    for rel, text in (("modules/toy.py", TOY_B), ("modules/toy_caller.py", CALLER_B),
                      ("tests/test_toy_caller.py", TEST_CALLER)):
        with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
            fh.write(text)
    _toy_git(root, "add", "-A")
    _toy_git(root, "commit", "-qm", "B: after the coverage run")
    a, b = (M.git("rev-parse", r, root=root).strip() for r in ("HEAD~1", "HEAD"))
    os.makedirs(os.path.join(root, "scripts"))
    shim = os.path.join(root, "scripts", "nmas-test")
    with open(shim, "w", encoding="utf-8") as fh:
        fh.write(SHIM)
    os.chmod(shim, 0o755)
    monkeypatch.setenv("PYTEST_XDIST_AUTO_NUM_WORKERS", "2")
    return root, a, b


def _toy_sources(root):
    out = {}
    for name in sorted(os.listdir(os.path.join(root, "tests"))):
        if name.startswith("test_") and name.endswith(".py"):
            with open(os.path.join(root, "tests", name), encoding="utf-8") as fh:
                out[f"tests/{name}"] = fh.read()
    return out


def _run_against(root, source, tests):
    """pytest's exit over *tests* in the planted repository with toy.py as *source* (a mutant:
    1 is killed, 0 survived); toy.py restored after. No bytecode is read or written (C4716): a
    mutant the size of the original, written in the same second, would otherwise run the
    original's cached `.pyc`, and survive."""
    import shutil

    path = os.path.join(root, "modules", "toy.py")
    with open(path, encoding="utf-8") as fh:
        before = fh.read()
    env = {k: v for k, v in os.environ.items() if not k.startswith("COV")
           and k not in ("NMAS_COVERAGE_TIERS", "MUTANT_UNDER_TEST")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for folder, dirs, _files in os.walk(root):
        if "__pycache__" in dirs:
            shutil.rmtree(os.path.join(folder, "__pycache__"))
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(source)
        return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                               *tests], cwd=root, env=env, capture_output=True,
                              text=True).returncode
    finally:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(before)


class TestAStaleMap:
    """The operator, 2026-10-15: "A night selects tests from the coverage nightly's artifact,
    which can be older than the code it mutates." The map's run, commit and date in every
    summary; a function whose text hash differs from the map's (or that the map lacks) never
    selected by it, nor by its importing files (C842: a caller's test imports nothing of it),
    but by tonight's refresh of the map, or deferred; a survivor under a stale selection
    labelled, and never added to the debt list."""

    K = "modules/toy.py::span"

    def _map(self, tmp_path):
        """The coverage map of commit A, before the change: span reached by test_toy alone."""
        return M.load_reach(_drilldown(str(tmp_path / "map"),
                                       {self.K: ["tests/test_toy.py::test_never_negative"]},
                                       {"tests/test_toy.py::test_never_negative": "unit"}))

    def test_the_planted_case_a_test_that_only_now_reaches_it_kills_its_mutant(
            self, planted, monkeypatch, tmp_path):
        """A function changed after the coverage run, and a test that only now reaches it
        (new, through a caller): judged stale by its text hash; the night's real refresh (the
        whole suite, per test, over its module) finds the caller's test, and that selection
        kills the planted mutant, which the import selection (af2a439a's for a stale function)
        lets survive."""
        root, a, b = planted
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        f = ("modules/toy.py", "span")
        hashes = {self.K: M.function_hash(TOY_B, "span")}
        reach = self._map(tmp_path)
        fresh = M.reach_fresh([f], hashes, reach, a, b, root=root)
        assert fresh["fresh"] == [] and "its text hash changed since" in fresh["stale"][self.K]
        sources = _toy_sources(root)
        by_import = M.tests_for(["modules/toy.py"], sources)
        assert by_import == ["tests/test_toy.py"], "the caller's test imports nothing of toy"
        refresh = cli._refresh(sorted(fresh["stale"]), str(tmp_path / "out"), b)
        assert refresh["exit"] == 0 and refresh["reach"]["complete"], refresh
        assert refresh["reach"]["functions"] == {
            self.K: ["tests/test_toy.py::test_never_negative",
                     "tests/test_toy_caller.py::test_width"]}
        chosen = M.choose_tests([f], sources, reach, fresh["fresh"], fresh["changed_tests"],
                                refresh["reach"])
        assert chosen["how"] == {self.K: "refreshed"} and chosen["deferred"] == []
        assert chosen["tests"] == ["tests/test_toy.py::test_never_negative",
                                   "tests/test_toy_caller.py::test_width"]
        assert _run_against(root, TOY_B, chosen["tests"]) == 0, "the original passes"
        assert _run_against(root, TOY_MUTANT, chosen["tests"]) == 1, "the mutant is killed"
        assert _run_against(root, TOY_MUTANT, by_import) == 0, \
            "under the import selection the same mutant survives"

    def test_a_refresh_that_fails_reruns_its_failures_alone_and_says_what_it_could_not_measure(
            self, planted, monkeypatch, tmp_path):
        """A test that fails among the rest and passes alone is measured whole (complete); one
        that fails again fails at head, can kill no mutant, and is named (complete); when that
        second run cannot finish, the reach is partial ("refreshed in part": survivors
        labelled stale map); a run that ends any other way measured nothing, and its stale
        functions wait."""
        root, _a, b = planted
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        marker = os.path.join(root, "first-run")
        with open(os.path.join(root, "tests", "test_neighbours.py"), "w",
                  encoding="utf-8") as fh:
            fh.write("import os\n\n\ndef test_fails_once():\n"
                     f"    first = not os.path.exists({marker!r})\n"
                     f"    open({marker!r}, 'w').close()\n    assert not first\n")
        got = cli._refresh([self.K], str(tmp_path / "once"), b)
        assert got["exit"] == 1 and got["rerun"] == ["tests/test_neighbours.py::test_fails_once"]
        assert got["failed"] == [] and got["reach"]["complete"] is True, got
        with open(os.path.join(root, "tests", "test_neighbours.py"), "w",
                  encoding="utf-8") as fh:
            fh.write("def test_always_fails():\n    assert False\n")
        got = cli._refresh([self.K], str(tmp_path / "always"), b)
        assert got["failed"] == ["tests/test_neighbours.py::test_always_fails"]
        assert got["reach"]["complete"] is True and "failing at head" in got["why"]
        shim = os.path.join(root, "scripts", "nmas-test")
        with open(shim, "w", encoding="utf-8") as fh:
            fh.write('#!/bin/sh\ncase "$*" in *--cov-append*) exit 3;; esac\n' + SHIM[10:])
        got = cli._refresh([self.K], str(tmp_path / "rerun-broken"), b)
        assert got["reach"]["complete"] is False and "exit 3" in got["why"], got
        chosen = M.choose_tests([("modules/toy.py", "span")], _toy_sources(root),
                                self._map(tmp_path), (), (), got["reach"])
        assert chosen["how"] == {self.K: "refreshed in part"}
        with open(os.path.join(root, "scripts", "nmas-test"), "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\nexit 2\n")
        got = cli._refresh([self.K], str(tmp_path / "broken"), b)
        assert got["reach"] is None and "exit 2" in got["why"] and "no data" in got["why"]
        # C1577: a refresh that measured nothing says what broke, its own last lines.
        with open(os.path.join(root, "scripts", "nmas-test"), "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\necho 'collected 9 items'\necho\n"
                     "echo 'INTERNALERROR> KeyError: <WorkerController gw2>'\nexit 3\n")
        got = cli._refresh([self.K], str(tmp_path / "internal"), b)
        assert got["why"].endswith("; its last lines: collected 9 items | INTERNALERROR> "
                                   "KeyError: <WorkerController gw2>"), got["why"]

    def test_a_failed_refresh_s_tail_is_its_last_lines_each_cut_to_a_width(self):
        cli = _cli()
        text = "\n".join(f"line {i}" for i in range(20)) + "\n\n" + "x" * 500 + "\n"
        got = cli.refresh_tail(text)
        assert len(got) == cli.REFRESH_TAIL_LINES and got[-1] == "x" * cli.REFRESH_TAIL_WIDTH
        assert got[0] == f"line {20 - cli.REFRESH_TAIL_LINES + 1}", got
        assert cli.refresh_tail("") == [] and cli.refresh_tail(None) == []

    def test_a_refreshed_function_takes_its_importing_files_child_starters_and_only_real_ids(
            self):
        """As a map-measured function: its importing files' child-starting tests join it; a
        child-starter elsewhere does not, nor an id of the suite's own nested pytest runs
        (`test_reaches_out.py::...`, in the refresh's tier records; one broke the walk's
        collection, 2026-10-15)."""
        sources = {"tests/test_toy.py": "from modules import toy\n",
                   "tests/test_other.py": "import json\n"}
        refreshed = {"functions": {self.K: ["tests/test_toy.py::test_never_negative",
                                            "test_reaches_out.py::test_x"]},
                     "tiers": {"tests/test_toy.py::test_cli": {"tier": "spawns", "children": 1},
                               "tests/test_other.py::test_cli": {"tier": "spawns",
                                                                 "children": 1},
                               "test_reaches_out.py::test_y": {"tier": "spawns",
                                                               "children": 1}},
                     "complete": True}
        got = M.choose_tests([("modules/toy.py", "span")], sources, None, (), (), refreshed)
        assert got["tests"] == ["tests/test_toy.py::test_cli",
                                "tests/test_toy.py::test_never_negative"]

    def test_the_maps_run_commit_and_date_are_in_every_summary(self):
        info = {"run": "38706838662", "commit": "f48fdc617" + "0" * 31,
                "date": "2026-10-15T08:36:09Z", "unusable": ""}
        said = "Coverage map: the coverage nightly's run 38706838662 at f48fdc617, " \
               "2026-10-15T08:36:09Z."
        v = {"functions": {}, "new": [], "message": [], "known": [], "debt": [], "sweep": []}
        for text in (M.summary("a" * 40, "b" * 40, [], {}, [], 120, map_info=info),
                     M.summary("a" * 40, "b" * 40, [PROBE], v, [], 120, map_info=info),
                     M.summary("a" * 40, "b" * 40, [PROBE], v, [], 120, error="mutmut exited 1",
                               map_info=info)):
            assert said in text.splitlines()[2], text
        unusable = dict(info, unusable="the drill-down holds no test tiers")
        assert M.map_line(unusable) == said[:-1] + \
            "; not usable tonight: the drill-down holds no test tiers."
        assert M.map_line({"unusable": "no coverage drill-down was found"}) == \
            "Coverage map: none found (no coverage drill-down was found)."
        assert "Coverage map: none found" in M.summary("a" * 40, "b" * 40, [], {}, [], 120)

    def test_a_hash_equal_function_is_fresh_and_a_hash_changed_one_stale(self, planted,
                                                                        tmp_path):
        """By text hash at the map's commit: `width`'s file and `span`'s both changed, but a
        function whose own lines are the same there and here is fresh."""
        root, a, b = planted
        with open(os.path.join(root, "modules", "toy.py"), "a", encoding="utf-8") as fh:
            fh.write("\n\ndef later(x):\n    return x\n")
        _toy_git(root, "add", "modules/toy.py")
        _toy_git(root, "commit", "-qm", "later")
        head = M.git("rev-parse", "HEAD", root=root).strip()
        reach = M.load_reach(_drilldown(str(tmp_path / "m"), {self.K: [],
                                                              "modules/toy.py::later": []},
                                        {"tests/test_toy.py::test_never_negative": "unit"}))
        src = M.git("show", f"{head}:modules/toy.py", root=root)
        planned = [("modules/toy.py", "span"), ("modules/toy.py", "later")]
        hashes = {M.key(f): M.function_hash(src, f[1]) for f in planned}
        # A map of A: span's text hash there is TOY_A's, not tonight's.
        got = M.reach_fresh(planned, hashes, reach, a, head, root=root)
        assert got["fresh"] == [] and got["map_hashes"][self.K] == M.function_hash(TOY_A, "span")
        # A map of B: its file changed since (`later` added), span's own lines did not.
        got = M.reach_fresh(planned, hashes, reach, b, head, root=root)
        assert got["fresh"] == [self.K] and got["map_hashes"][self.K] == hashes[self.K]
        assert "text hash changed" in got["stale"]["modules/toy.py::later"], \
            "absent at B: no hash there"

    def test_a_stale_survivor_is_labelled_never_known_debt_and_refused_by_debt_add(self):
        results = {f"{PROBE_MUT}__mutmut_31": "survived", f"{PROBE_MUT}__mutmut_1": "killed"}
        shows = {f"{PROBE_MUT}__mutmut_31": _fixture("show-probe-31.txt")}
        debt = _debt(SURVIVOR_31)
        fresh = M.verdict(results, shows, [], {}, debt, {PROBE_FN: "h1"})
        assert [s["mutant"] for s in fresh["debt"]] == [f"{PROBE_MUT}__mutmut_31"]
        stale = M.verdict(results, shows, [], {}, debt, {PROBE_FN: "h1"}, stale={PROBE_FN})
        assert stale["debt"] == [] and [s.get("stale_map") for s in stale["new"]] == [True]
        assert stale["functions"][PROBE_FN]["stale_map"] == 1
        with pytest.raises(ValueError, match=f"{PROBE_MUT}__mutmut_31"):
            M.add_to_debt({"functions": {}}, stale["new"], "accepted", lambda p, q: "h")
        text = M.summary("a" * 40, "b" * 40, [PROBE], stale, [], 120)
        assert "1 of them found under a STALE MAP" in text
        assert f"`{PROBE_MUT}__mutmut_31` (STALE MAP: its tests were not measured" in text

    def test_a_night_under_a_stale_selection_is_red_labels_and_keeps_the_label(
            self, tmp_path, monkeypatch, capsys):
        """Through the real report step: probe chosen not by a measurement of its text
        tonight; its survivor on the debt list is NOT known debt there: new, labelled, the
        night red, the record keeping the label; and `debt add` from that report refuses it."""
        night = TestTheDebt()
        code, text, state = night._night(tmp_path, monkeypatch, [SURVIVOR_12, SURVIVOR_31], 2,
                                         how="by import")
        assert code == 1 and "### New open VERDICT survivors (1)" in text
        assert "Coverage map: the coverage nightly's run 38706838662 at ccccccccc" in text
        assert state["functions"][M.key(PROBE)].get("stale_map") == [f"{PROBE_MUT}__mutmut_31"]
        report = tmp_path / "out" / "report.json"
        rep = json.loads(report.read_text())
        rep["plan"]["head"] = M.git("rev-parse", "HEAD").strip()     # probe's text, for its hash
        report.write_text(json.dumps(rep))
        cli = _cli()
        assert cli.main(["debt", "add", "--from-report", str(report), "--reason", "r",
                         "--file", str(tmp_path / "debt-add.json")]) == 2
        assert f"{PROBE_MUT}__mutmut_31" in capsys.readouterr().err
        assert not (tmp_path / "debt-add.json").exists(), "nothing added"

    @pytest.mark.parametrize("rule, refresh_why", [
        ("defer", ""),
        ("refresh", "the refresh ended with exit 124 (its bound)"),
    ])
    def test_a_stale_function_not_refreshed_waits_and_is_mutated_once_a_map_holds_it(
            self, history, monkeypatch, tmp_path, rule, refresh_why):
        """(c), the fallback: deferred by the rule, or because the refresh measured nothing;
        never mutated under the stale map, carried in the record whole, named with why; the
        next night, a map holding its text tonight, it is planned and measured. The night is
        green under the `defer` rule (the record holds it by design) and RED when the refresh
        measured nothing (C1616, 2026-10-24: the measurement failed, as runs #21 and #24's
        did, which ended green)."""
        root, head = history
        base = M.git("rev-parse", f"{head}~1", root=root).strip()
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        monkeypatch.setattr(cli.M, "plan", lambda state, h, also=(), debt=None, cap=None: M.plan(
            state, h, root=root, also=also, debt=debt, cap=cap))
        monkeypatch.setattr(cli.M, "load_debt", lambda path=None: {"functions": {}})
        monkeypatch.setattr(cli, "_refresh", lambda stale, out, h, files=None: {
            "paths": M.stale_paths(stale), "exit": 124, "seconds": 1, "failed": [], "rerun": [],
            "why": refresh_why, "reach": None})
        monkeypatch.setattr(cli, "_collected", lambda files: {
            "tests/test_net.py::TestA::test_unit_one"})
        os.makedirs(os.path.join(root, "tests"), exist_ok=True)
        with open(os.path.join(root, "tests", "test_net.py"), "w", encoding="utf-8") as fh:
            fh.write("from modules import net\n")
        state, summary = tmp_path / "state.json", tmp_path / "summary.md"
        reach = {"modules/net.py::changed": ["tests/test_net.py::TestA::test_unit_one"],
                 "modules/net.py::Box.fill": ["tests/test_net.py::TestA::test_unit_one"]}
        TIERS = {"tests/test_net.py::TestA::test_unit_one": "unit"}
        old_map = _drilldown(str(tmp_path / "old"), reach, TIERS)
        assert cli.main(["plan", "--state", str(state), "--head", head, "--out",
                         str(tmp_path / "o1"), "--summary", str(summary), "--reach", old_map,
                         "--reach-commit", base, "--stale-map", rule]) == \
            (1 if rule == "refresh" else 0)
        p = json.load(open(tmp_path / "o1" / "plan.json", encoding="utf-8"))
        assert p["planned"] == [] and set(p["deferred_stale"]) == set(reach)
        text = summary.read_text()
        assert ("this run is red** (2 function(s)" in text) == (rule == "refresh"), text
        assert "Nothing mutated tonight: 2 function(s) wait in the record" in text
        assert "Stale map, not mutated tonight (2)" in text
        assert (refresh_why or "the stale-map rule is defer") in text
        rec = json.loads(state.read_text())
        assert set(rec["functions"]) == set(reach)
        assert all(r["whole"] for r in rec["functions"].values())
        # The next night: a map of head holds both at their text tonight.
        new_map = _drilldown(str(tmp_path / "new"), reach, TIERS)
        assert cli.main(["plan", "--state", str(state), "--head", head, "--out",
                         str(tmp_path / "o2"), "--reach", new_map, "--reach-commit", head,
                         "--stale-map", rule]) == 0
        p = json.load(open(tmp_path / "o2" / "plan.json", encoding="utf-8"))
        assert sorted(M.key(f) for f in p["planned"]) == sorted(reach)
        assert set(p["selection"]["how"].values()) == {"measured"}


class TestMutmutsNames:
    """mutmut 3's names, from its real `results` output: a function's mutants are
    `module.x_<name>__mutmut_<n>`, a method's `module.xǁ<Class>ǁ<name>__mutmut_<n>`."""

    def names(self):
        return list(M.parse_results(_fixture("results-2026-10-14.txt")))

    @pytest.mark.parametrize("planned, count", [
        (PROBE, 35), (TCP, 21),
        (("modules/integrations/monitoring_profile.py", "MonitoringProfileIntegration.checks"), 3),
        (("modules/readers/reachability.py", "miss_threshold"), 3),
    ])
    def test_a_pattern_selects_exactly_its_functions_mutants(self, planned, count):
        pattern = M.mutant_pattern(*planned)
        hits = [n for n in self.names() if fnmatch.fnmatchcase(n, pattern)]
        assert len(hits) == count
        assert {M.function_of(n) for n in hits} == {M.dotted(planned)}
        assert {n.rsplit("__mutmut_", 1)[0] for n in hits} == {M.mangled(*planned)}


# ── The tests a child reaches ─────────────────────────────────────────────────────────────────

SPAWN = "tests/test_a.py::test_spawn"
SPAWN_2 = "tests/test_a.py::test_two_children"
NO_CHILD = "tests/test_b.py::test_page"


class TestATestsChild:
    """C796 (2026-10-15): every child-starting test joined every planned function (45 tests,
    4,225 associations on night #12), though most children run none of them. Now each joins
    only the functions its children were MEASURED to run, and one that could not be measured
    joins every function, as before."""

    def test_the_tests_that_start_a_child_of_ours_are_those_the_spawn_guard_counted(self):
        """By the count the spawn guard keeps (`children`), never the file: a browser test whose
        app runs on a thread of its own process starts none; a record from before the count
        falls back to its tier."""
        records = {"tests/test_a.py::test_unit": {"tier": "unit", "children": 0},
                   SPAWN: {"tier": "spawns", "children": 1},
                   NO_CHILD: {"tier": "browser", "children": 0},
                   "tests/test_c.py::test_old": {"tier": "browser", "children": None},
                   "tests/test_c.py::test_old_unit": {"tier": "unit", "children": None}}
        assert M.child_starting(records) == [SPAWN, "tests/test_c.py::test_old"]

    def test_each_function_gets_its_own_tests(self):
        stats = {"tests_by_mangled_function_name": {"m.x_f": ["tests/test_a.py::test_unit",
                                                             SPAWN]}}
        assert M.add_tests_by(stats, {"m.x_f": [SPAWN, SPAWN_2], "m.x_g": []}) == 1
        assert stats["tests_by_mangled_function_name"] == {
            "m.x_f": [SPAWN, SPAWN_2, "tests/test_a.py::test_unit"], "m.x_g": []}

    FUNCTIONS = {"m.x_f": ("modules/m.py", (3, 4)), "m.x_g": ("modules/m.py", (8, 9)),
                 "tests.mutation_canary.x_in_child": ("tests/mutation_canary.py", (22,))}

    def test_a_measured_test_joins_only_the_functions_its_children_ran(self):
        measured = {SPAWN: {"files": 1, "lines": {"modules/m.py": {1, 4}}},
                    SPAWN_2: {"files": 2, "lines": {"tests/mutation_canary.py": {22}}}}
        records = {SPAWN: {"tier": "spawns", "children": 1},
                   SPAWN_2: {"tier": "spawns", "children": 2}}
        got = M.child_reach(self.FUNCTIONS, measured, records, [SPAWN, SPAWN_2])
        assert got["by_function"] == {"m.x_f": [SPAWN], "m.x_g": [],
                                      "tests.mutation_canary.x_in_child": [SPAWN_2]}
        assert got["reached"] == {SPAWN: ["m.x_f"], SPAWN_2: ["tests.mutation_canary.x_in_child"]}
        assert got["unmeasured"] == []

    @pytest.mark.parametrize("measured, records, failed, why", [
        ({SPAWN: {"files": 1, "lines": {"modules/m.py": {4}}}},
         {SPAWN: {"tier": "spawns", "children": 2}}, (), "one of its two children wrote nothing"),
        ({SPAWN: {"files": 1, "lines": {"modules/m.py": {4}}}},
         {SPAWN: {"tier": "spawns", "children": 1}}, (SPAWN,), "it failed in the measurement"),
        ({SPAWN: {"files": 1, "lines": {"modules/m.py": {4}}}}, {}, (), "the run never reached it"),
        ({}, {SPAWN: {"tier": "spawns", "children": 1}}, (), "no child wrote anything"),
    ])
    def test_a_test_that_could_not_be_measured_joins_every_function(self, measured, records,
                                                                    failed, why):
        """Never fewer tests than could kill a mutant: what is not measured is today's rule."""
        got = M.child_reach(self.FUNCTIONS, measured, records, [SPAWN], failed=set(failed))
        assert got["unmeasured"] == [SPAWN], why
        assert all(t == [SPAWN] for t in got["by_function"].values()), why

    def test_the_childrens_coverage_names_the_test_and_measures_the_planned_code_anywhere(self):
        """Each child under its test's context (the spawn guard's NODE_ENV), its own data file,
        the planned paths matched wherever the child runs them from, and the guard's
        sitecustomize, which every Python child runs, so a measured child always writes a
        context."""
        from tests.network_guard import NODE_ENV
        rc = M.child_rc(["modules/m.py", "tests/mutation_canary.py"], "/w/child-coverage")
        assert "data_file = /w/child-coverage/.coverage\n" in rc and "parallel = True\n" in rc
        assert f"context = ${{{NODE_ENV}}}\n" in rc
        assert "    */modules/m.py\n    */tests/mutation_canary.py\n    */sitecustomize.py\n" in rc
        assert M.planned_path_of("/tmp/copy/modules/m.py", ["modules/m.py"]) == "modules/m.py"
        assert M.planned_path_of("/x/modules/mm.py", ["modules/m.py"]) == ""

    def test_the_spawn_guard_measures_a_tests_children_only_when_asked(self, monkeypatch):
        """Set by the measurement run: every child a test starts carries coverage.py's
        configuration, whatever environment the test gave it; never otherwise, and never a
        child started outside a test (an xdist worker)."""
        from tests.network_guard import CHILD_COVERAGE_ENV, spawn_guard
        guard = spawn_guard()
        assert "COVERAGE_PROCESS_START" not in guard.child_env({})
        monkeypatch.setenv(CHILD_COVERAGE_ENV, "/w/child-coverage.rc")
        assert guard.child_env({"PATH": "/bin"}).get("COVERAGE_PROCESS_START") == \
            "/w/child-coverage.rc"
        monkeypatch.setattr(guard, "current", "")
        assert "COVERAGE_PROCESS_START" not in guard.child_env({})

    def test_the_canarys_child_is_measured_for_real_and_reaches_only_its_function(self, tmp_path):
        """The night's own measurement, run for real on the canary's tests: `test_in_child`'s two
        children are measured under its name and ran `in_child` alone; `test_in_process`
        started none, so it is not measured and (were it in the population) joins every
        function."""
        cli = _cli()
        functions = {}
        for path, q in (M.CANARY_IN_PROCESS, M.CANARY_IN_CHILD):
            with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
                functions[M.mangled(path, q)] = (path, M.body_lines(fh.read(), q))
        child, inproc = (f"{M.CANARY_TESTS}::test_in_child",
                         f"{M.CANARY_TESTS}::test_in_process[2-3-5]")
        got = cli._measure_children([child, inproc], [M.CANARY_FILE], functions, str(tmp_path))
        records = M.load_tier_records(str(tmp_path / "child-tiers"))
        assert records[child] == {"tier": "spawns", "children": 2}, "the spawn guard's count"
        assert records[inproc] == {"tier": "unit", "children": 0}
        assert got["reached"] == {child: ["tests.mutation_canary.x_in_child"]}
        assert got["unmeasured"] == [inproc]
        assert got["by_function"]["tests.mutation_canary.x_in_child"] == [child, inproc]
        assert got["by_function"]["tests.mutation_canary.x_in_process"] == [inproc]

    def test_only_the_statistics_run_turns_a_childs_recording_off(self):
        """Recording needs mutmut's configuration, which only the run's folder holds
        (FileNotFoundError, measured 2026-10-14): under the statistics run a child records
        nothing; under a mutant's run, and outside mutmut, its environment is left alone, so
        it runs the mutant."""
        from tests.network_guard import spawn_guard
        guard = spawn_guard()
        assert guard.child_env({"MUTANT_UNDER_TEST": "stats"})["MUTMUT_DEPENDENCY_DEPTH"] == "0"
        mutant = "modules.readers.reachability.x_probe__mutmut_31"
        assert "MUTMUT_DEPENDENCY_DEPTH" not in guard.child_env({"MUTANT_UNDER_TEST": mutant})
        assert "MUTMUT_DEPENDENCY_DEPTH" not in guard.child_env({})


# ── What a night reports ──────────────────────────────────────────────────────────────────────

class TestTheVerdict:
    def results(self):
        return M.parse_results(_fixture("results-2026-10-14.txt"))

    def test_mutmuts_results_read_in_full(self):
        statuses = list(self.results().values())
        assert len(statuses) == 62
        assert {s: statuses.count(s) for s in set(statuses)} == {
            "killed": 48, "survived": 8, "not checked": 6}

    def test_only_the_planned_functions_are_reported(self):
        """mutmut lists every mutant of a mutated FILE; the unplanned functions' are dropped."""
        got = M.only_functions(self.results(), [PROBE, TCP])
        assert len(got) == 56 and "not checked" not in got.values()

    def test_a_survivors_lines_come_from_its_real_diff(self):
        assert M.diff_lines(_fixture("show-probe-31.txt")) == (
            "with connect((ip, 22), timeout=2):", "with connect((ip, 22), ):")

    def test_a_listed_equivalent_is_known_and_any_other_survivor_is_open(self):
        """Mutant 12 is in tests/mutation_equivalent.py (matched by function and lines, never
        number); mutant 31 is not, and is the night's failure (VERDICT: no kind given); a
        mutant no test reached survives just the same, and says so; a MESSAGE survivor is
        listed apart and never fails the night."""
        results = {"modules.readers.reachability.x_probe__mutmut_12": "survived",
                   "modules.readers.reachability.x_probe__mutmut_31": "survived",
                   "modules.readers.reachability.x_probe__mutmut_40": "no tests",
                   "modules.readers.reachability.x_probe__mutmut_50": "survived",
                   "modules.readers.reachability.x_probe__mutmut_1": "killed"}
        shows = {"modules.readers.reachability.x_probe__mutmut_12": _fixture("show-probe-12.txt"),
                 "modules.readers.reachability.x_probe__mutmut_31": _fixture("show-probe-31.txt")}
        kinds = {"modules.readers.reachability.x_probe__mutmut_50": "message"}
        v = M.verdict(results, shows, EQ.EQUIVALENT, kinds)
        assert [s["mutant"].rsplit("_", 1)[1] for s in v["new"]] == ["31", "40"]
        assert [s["mutant"].rsplit("_", 1)[1] for s in v["message"]] == ["50"]
        assert [s["mutant"] for s in v["known"]] == ["modules.readers.reachability.x_probe__mutmut_12"]
        assert v["functions"]["modules.readers.reachability.probe"] == {
            "mutants": 5, "killed": 1, "survived": 4, "equivalent": 1, "verdict": 2,
            "message": 1, "other": 0, "debt": 0}
        text = M.summary("a" * 40, "b" * 40, [PROBE], v, [], 120)
        assert "| `modules.readers.reachability.probe` | 5 | 1 | 2 | 0 | 1 | 1 | 25.0% | 33.3% |" \
            in text
        assert "### New open VERDICT survivors (2)" in text and "with connect((ip, 22), ):" in text
        assert "### Open MESSAGE survivors (1): words only" in text
        assert "x_probe__mutmut_40` (no test reached it)" in text

    def test_the_same_lines_under_another_function_are_not_its_equivalent(self):
        results = {"modules.readers.other.x_probe__mutmut_12": "survived"}
        v = M.verdict(results, {"modules.readers.other.x_probe__mutmut_12":
                                _fixture("show-probe-12.txt")}, EQ.EQUIVALENT)
        assert len(v["new"]) == 1 and not v["known"]


class TestWhatAMutantChanges:
    """The operator's rule (2026-10-14): a logging call's arguments are never mutated; a
    survivor is MESSAGE when it changes only the words a person reads, VERDICT otherwise, and
    whatever the rule cannot decide is VERDICT. On real mutants of config_check._check_device
    (tests/fixtures/mutation/check_device_mutants.txt, cut verbatim from mutmut's copy)."""

    def kinds(self):
        with open(os.path.join(ROOT, "modules", "nsot", "config_check.py"),
                  encoding="utf-8") as fh:
            module = fh.read()
        return M.classify_file(_fixture("check_device_mutants.txt"), module)

    @pytest.mark.parametrize("n, kind, what", [
        (81, "logging", "log.debug's format replaced by None"),
        (18, "message", "the bootstrap note's sentence wrapped in XX"),
        (19, "message", "the bootstrap note's sentence upper-cased"),
        (16, "verdict", '"note", a level, wrapped in XX'),
        (11, "verdict", "the note's message argument dropped"),
        (374, "verdict", '"no golden: ..." wrapped: the module compares with "no golden"'),
    ])
    def test_a_real_mutant_is_classified_by_its_effect(self, n, kind, what):
        assert self.kinds()[f"x__check_device__mutmut_{n}"] == kind, what

    def test_a_logging_calls_continuation_line_is_logging(self):
        orig = 'def f(x):\n    log.warning("a %s"\n                "b", x)\n    return x\n'
        mutant = 'def g(x):\n    log.warning("a %s"\n                "b", None)\n    return x\n'
        assert M.classify(orig, mutant) == "logging"
        assert M.classify(orig, orig.replace("return x", "return None")) == "verdict"

    def test_a_word_compared_elsewhere_keeps_a_sentence_verdict_and_punctuation_does_not(self):
        orig = 'def f():\n    return add("no golden: nothing to compare")\n'
        mutant = 'def g():\n    return add("XXno golden: nothing to compareXX")\n'
        assert M.classify(orig, mutant, {":", "/"}) == "message"
        assert M.classify(orig, mutant, {"no golden"}) == "verdict"
        assert M.classify(orig, mutant.replace('"XXno golden: nothing to compareXX"', "None"),
                          set()) == "verdict", "a type change is undecided: VERDICT"

    def test_a_string_with_no_space_is_an_identifier_status_or_key_so_verdict(self):
        """Even when nothing in the module compares with it: `"render"`, a check's name."""
        orig = 'def f():\n    return add("render", "a sentence of words")\n'
        assert M.classify(orig, orig.replace('"render"', '"XXrenderXX"'), set()) == "verdict"
        assert M.classify(orig, orig.replace('"a sentence of words"',
                                             '"A SENTENCE OF WORDS"'), set()) == "message"


class TestTheMeasurementIsChecked:
    """The canary (tests/mutation_canary.py) must be killed whole, and only planned functions
    may run: otherwise no result stands, the night fails, and the record is left as it was."""

    def test_a_canary_all_killed_is_a_working_measurement(self):
        assert M.canary_error(CANARY_KILLED) == ""

    @pytest.mark.parametrize("mutant, status", [
        ("tests.mutation_canary.x_in_child__mutmut_2", "survived"),
        ("tests.mutation_canary.x_in_child__mutmut_2", "no tests"),
        ("tests.mutation_canary.x_in_process__mutmut_1", "not checked"),
    ])
    def test_a_canary_mutant_alive_is_a_broken_measurement(self, mutant, status):
        err = M.canary_error({**CANARY_KILLED, mutant: status})
        assert err.startswith("MEASUREMENT BROKEN") and f"{mutant} was {status}" in err

    def test_a_canary_function_with_no_mutant_is_a_broken_measurement(self):
        only_in_process = {m: s for m, s in CANARY_KILLED.items() if "in_process" in m}
        assert "in_child (no mutant made) was missing" in M.canary_error(only_in_process)
        assert "made no mutant" in M.canary_error({})

    def test_an_untested_canary_mutant_killed_is_a_broken_measurement(self):
        """C1651's second canary: the run must not kill what no test calls."""
        m = "tests.mutation_canary.x_untested__mutmut_2"
        err = M.canary_error({**CANARY_KILLED, m: "killed"})
        assert err.startswith("MEASUREMENT BROKEN") and f"{m} was killed" in err
        assert "kills what no test calls" in err

    def test_an_untested_canary_with_no_mutant_is_a_broken_measurement(self):
        without = {m: s for m, s in CANARY_KILLED.items() if "untested" not in m}
        assert "the canary no test calls, made no mutant" in M.canary_error(without)

    def test_an_untested_canary_reading_no_tests_is_working(self):
        no_tests = {m: ("no tests" if "untested" in m else s) for m, s in CANARY_KILLED.items()}
        assert M.canary_error(no_tests) == ""

    def test_the_untested_canary_is_called_by_no_test(self):
        """Its premise, held: no test file calls it (parsed: a call whose function is named
        `untested`, bare or as an attribute), so it is reached by no test. Floor: the same scan
        finds the canary's `in_process` called by tests/test_mutation_canary.py."""
        import ast

        from tests.source_index import tracked, tree as parsed

        def callers(name):
            out = []
            for p in tracked("tests", suffix=".py", recursive=False):
                if not os.path.basename(p).startswith("test_"):
                    continue
                tree = parsed(p)                   # one parse a process (C3594)
                for n in ast.walk(tree):
                    f = getattr(n, "func", None) if isinstance(n, ast.Call) else None
                    if (isinstance(f, ast.Name) and f.id == name) or \
                            (isinstance(f, ast.Attribute) and f.attr == name):
                        out.append(os.path.basename(p))
                        break
            return out
        assert "test_mutation_canary.py" in callers("in_process")
        assert callers("untested") == []

    def test_a_mutant_of_an_unplanned_function_that_ran_breaks_the_scope(self):
        results = {"modules.readers.reachability.x_probe__mutmut_1": "killed",
                   "modules.readers.reachability.x_miss_threshold__mutmut_1": "not checked"}
        assert M.scope_error(results, [PROBE]) == ""
        ran = {**results, "modules.readers.reachability.x_miss_threshold__mutmut_2": "killed"}
        assert M.scope_error(ran, [PROBE]).startswith("SCOPE BROKEN: 1 mutant")


class TestTheNightsOutcome:
    """mutmut exits 0 when it finished (survivors or not) and 1 when its own setup failed (its
    stats run, or the tests failing on the unmutated code: measured 2026-10-14, a loopback that
    was down); `timeout` exits 124 when the budget ran out."""

    def test_a_failed_mutmut_run_fails_the_night(self):
        out = M.outcome([PROBE, TCP], {}, 1)
        assert out["done"] == [] and out["left"] == [PROBE, TCP] and "mutmut exited 1" in out["error"]
        text = M.summary("a" * 40, "b" * 40, [PROBE, TCP], M.verdict({}, {}, []), out["left"],
                         120, out["error"])
        assert text.count("**The run failed:**") == 1 and "record is left as it was" in text

    def test_out_of_time_leaves_what_was_not_reached_or_not_finished(self):
        results = {"modules.readers.reachability.x_probe__mutmut_1": "killed",
                   "modules.readers.reachability.x_probe__mutmut_2": "not checked"}
        unreached = ("modules/readers/reachability.py", "population")
        out = M.outcome([PROBE, TCP, unreached], {**results,
                        "modules.integrations.monitoring_profile.x_tcp_accepts__mutmut_1":
                        "killed"}, 124)
        assert out["done"] == [TCP] and out["left"] == [PROBE, unreached] and not out["error"]
        text = M.summary("a" * 40, "b" * 40, [PROBE, TCP, unreached],
                         M.verdict(results, {}, []), out["left"], 120)
        assert "### Left over (2): the 120-minute budget ran out; their results so far are kept" \
            in text

    def test_a_finished_night_names_a_function_mutmut_made_nothing_of(self):
        """Done, but nothing in it was tested: said, never left to read as passed."""
        out = M.outcome([PROBE, TCP], {"modules.readers.reachability.x_probe__mutmut_1":
                                       "killed"}, 0)
        assert out["done"] == [PROBE, TCP] and out["empty"] == [TCP] and out["left"] == []
        text = M.summary("a" * 40, "b" * 40, [PROBE, TCP],
                         M.verdict({"modules.readers.reachability.x_probe__mutmut_1": "killed"},
                                   {}, []), [], 120, "", out["empty"])
        assert "made no mutant of it (1)" in text and "tcp_accepts" in text.split("made no")[1]


class TestTheRecord:
    """C769: what a night keeps for the next, so a large function is finished across nights and
    an open survivor is run again each night until it is killed or listed as equivalent."""

    def test_tonights_results_replace_what_was_kept_where_they_ran(self):
        kept = {"m.x_f__mutmut_1": "killed", "m.x_f__mutmut_2": "not checked",
                "m.x_f__mutmut_3": "survived"}
        tonight = {"m.x_f__mutmut_1": "not checked", "m.x_f__mutmut_2": "killed",
                   "m.x_f__mutmut_3": "killed"}
        assert M.merge(kept, tonight) == {"m.x_f__mutmut_1": "killed",
                                          "m.x_f__mutmut_2": "killed",
                                          "m.x_f__mutmut_3": "killed"}

    def test_it_keeps_the_unfinished_and_the_open_and_drops_the_rest(self):
        results = {"modules.readers.reachability.x_probe__mutmut_1": "killed",
                   "modules.readers.reachability.x_probe__mutmut_2": "not checked",
                   "modules.integrations.monitoring_profile.x_tcp_accepts__mutmut_1": "survived",
                   "modules.readers.reachability.x_population__mutmut_1": "killed"}
        population = ("modules/readers/reachability.py", "population")
        hashes = {M.key(PROBE): "h1", M.key(TCP): "h2", M.key(population): "h3"}
        state = M.next_state("c" * 40, [PROBE, TCP, population], results,
                             ["modules.integrations.monitoring_profile.x_tcp_accepts__mutmut_1"],
                             hashes)
        assert state["commit"] == "c" * 40
        assert set(state["functions"]) == {M.key(PROBE), M.key(TCP)}
        assert state["functions"][M.key(PROBE)] == {
            "hash": "h1", "open": [],
            "results": {"modules.readers.reachability.x_probe__mutmut_1": "killed",
                        "modules.readers.reachability.x_probe__mutmut_2": "not checked"}}
        assert state["functions"][M.key(TCP)]["open"] == [
            "modules.integrations.monitoring_profile.x_tcp_accepts__mutmut_1"]


class TestEveryNightStartsEmpty:
    def test_an_earlier_runs_copy_is_removed_before_the_night(self, tmp_path):
        """Its results would read as tonight's: a scope broken by a function that did not run,
        a canary passed on old kills (two nights walked in one copy, 2026-10-14)."""
        old = tmp_path / "mutants" / "modules"
        old.mkdir(parents=True)
        (old / "x.py.meta").write_text('{"exit_code_by_key": {"m.x_f__mutmut_1": 1}}')
        assert M.fresh_workspace(str(tmp_path)) is True
        assert not (tmp_path / "mutants").exists()
        assert M.fresh_workspace(str(tmp_path)) is False, "nothing to remove"
        cli = open(os.path.join(ROOT, "scripts", "nmas-mutation"), encoding="utf-8").read()
        run = cli[cli.index("def cmd_run"):cli.index("def cmd_report")]
        first_mutmut = run.index("_mutmut_run(")
        assert -1 < run.index("M.fresh_workspace()") < first_mutmut, "before mutmut runs"


#: Tracked top-level entries mutmut's copy leaves out, each with why no test needs it there.
NOT_COPIED = {
    ".claude": "the agent's hooks and settings: no program code or test reads them",
    ".gitignore": "git's, read by no test through the copy",
    "CLAUDE.md": "the rules' document; tests/test_claude_md.py reads it from ROOT",
    "README.md": "read by no test",
    "design": "the GUI redesign brief's mockups and their shots (ef43ef41); read by no test",
    "tools": "the unattended run's session script (4cdd5d91), run by cron; read by no test",
    "requirements-mutation.txt": "mutmut's own pins, installed before the copy exists",
}


class TestTheCopy:
    def test_every_tracked_top_level_entry_is_copied_or_says_why_not(self):
        """C1677 (2026-10-25): the AI gateway's tests read prompts/ and schemas/ beside the
        program, two top-level folders 8.0a added and ALSO_COPY did not hold, so 17 of them
        failed in mutmut's copy with no mutant active and run #62 measured the gateway
        without them. Every tracked top-level entry is copied, or named here with why."""
        import ast
        tree = ast.parse(open(os.path.join(ROOT, "scripts", "nmas-mutation"),
                              encoding="utf-8").read())
        also = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                    and any(getattr(t, "id", "") == "ALSO_COPY" for t in n.targets))
        files = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True,
                               check=True).stdout.split("\n")
        top = {f.split("/", 1)[0] for f in files if f}
        copied = {c.rstrip("/") for c in also}
        assert sorted(top - copied - set(NOT_COPIED)) == [], "copy it, or say why not"
        assert set(NOT_COPIED) <= top, "no ghost: each entry names something tracked"
        assert {"prompts", "schemas"} <= copied


class TestTheEquivalentList:
    def test_every_entry_names_a_function_both_lines_and_a_reason(self):
        assert len(EQ.EQUIVALENT) >= 20, "the population: the first pass's and the first night's"
        for e in EQ.EQUIVALENT:
            assert set(e) == {"function", "was", "now", "why"}, e
            assert e["function"].startswith("modules.") and e["was"] and e["why"], e
            assert e["was"] != e["now"], e

    def test_no_mutant_is_listed_twice(self):
        keys = [(e["function"], e["was"], e["now"]) for e in EQ.EQUIVALENT]
        assert len(keys) == len(set(keys))

    @staticmethod
    def _stale(entries) -> list:
        """The entries whose `was` line their function no longer holds (C1266), compared with
        every space removed: mutmut writes a statement continued over lines as one."""
        import ast
        import importlib.util

        def source(dotted):
            # Read from the module's file, never the live attribute: a test in the same worker
            # that wraps or replaces the function would be read in its place.
            parts = dotted.split(".")
            for i in range(len(parts) - 1, 0, -1):
                try:
                    spec = importlib.util.find_spec(".".join(parts[:i]))
                except ImportError:                    # a class or function, not a module
                    continue
                if spec is None or not spec.origin:
                    continue
                with open(spec.origin, encoding="utf-8") as fh:
                    text = fh.read()
                node = ast.parse(text)
                for attr in parts[i:]:
                    node = next((n for n in ast.iter_child_nodes(node)
                                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                   ast.ClassDef)) and n.name == attr), None)
                    if node is None:
                        raise AttributeError(f"{dotted}: no {attr}")
                return ast.get_source_segment(text, node)
            raise ImportError(dotted)

        out = []
        for e in entries:
            try:
                flat = "".join(source(e["function"]).split())
            except (ImportError, AttributeError, TypeError, OSError) as exc:
                out.append(f"{e['function']}: does not resolve ({exc})")
                continue
            if "".join(e["was"].split()) not in flat:
                out.append(f"{e['function']}: no longer holds {e['was']!r}")
        return out

    def test_c1266_every_entry_s_line_is_still_in_its_function(self):
        """C1266: a rewrite left entries naming lines that no longer exist, which match no
        mutant and still read as judged; each is refused by name (five were, 2026-12-24)."""
        assert self._stale(EQ.EQUIVALENT) == []

    def test_c1266_a_planted_stale_entry_is_found(self):
        real = EQ.EQUIVALENT[0]
        planted = [dict(real, was=real["was"] + "  # a line no function holds"),
                   dict(real, function="modules.dhcp_subnets.no_such_function")]
        got = self._stale([real] + planted)
        assert len(got) == 2, got
        assert got[0].startswith(f"{real['function']}: no longer holds"), got
        assert got[1].startswith("modules.dhcp_subnets.no_such_function: does not resolve"), got


class TestTheCanary:
    def test_it_is_planned_beside_the_night_and_its_tests_selected(self):
        """Every night mutates the canary's file beside the planned ones, and runs its tests."""
        assert M.CANARY_IN_PROCESS[0] == M.CANARY_IN_CHILD[0] == "tests/mutation_canary.py"
        assert os.path.exists(os.path.join(ROOT, M.CANARY_TESTS))
        cli = open(os.path.join(ROOT, "scripts", "nmas-mutation"), encoding="utf-8").read()
        assert "files + [M.CANARY_FILE]" in cli and "tests + [M.CANARY_TESTS]" in cli


# ── The workflow and its place: nightly, dev-only ────────────────────────────────────────────

WORKFLOW = os.path.join(ROOT, ".github", "workflows", "mutation-nightly.yml")


class TestTheWorkflow:
    def doc(self):
        with open(WORKFLOW, encoding="utf-8") as fh:
            return yaml.safe_load(fh)

    def text(self):
        with open(WORKFLOW, encoding="utf-8") as fh:
            return fh.read()

    def test_it_runs_weekly_outside_the_backup_window_and_by_hand_never_on_a_push(self):
        """The operator, 2026-10-25 (C835's condition met): WEEKLY, scheduled, as a measurement,
        outside the backup window (02:30 to 03:30 America/Denver), and by hand; never on a push
        or a pull request. A schedule can fire hours late (C772), so the `window` job refuses a
        start inside the window and the mutation job runs only when it says so."""
        doc = self.doc()
        on = doc[True]                           # YAML reads the bare key `on` as True
        assert set(on) == {"schedule", "workflow_dispatch"}
        (cron,) = [s["cron"] for s in on["schedule"]]
        minute, hour, dom, month, dow = cron.split()
        assert (dom, month) == ("*", "*") and dow.isdigit(), "once a week"
        start = int(hour) * 60 + int(minute)
        # Outside the window in BOTH seasons (C2613): 08:30 to 09:30 UTC under MDT, 09:30 to
        # 10:30 under MST.
        assert not 8 * 60 + 30 <= start < 10 * 60 + 10, cron
        assert doc["jobs"]["mutate"]["needs"] == "window"
        assert doc["jobs"]["mutate"]["if"] == "needs.window.outputs.ok == 'true'"
        guard = doc["jobs"]["window"]["steps"][0]["run"]
        assert 'TZ=America/Denver' in guard and '-ge 230' in guard and '-lt 330' in guard
        assert "ok=false" in guard

    @pytest.mark.parametrize("utc,ok", [
        ("2026-10-30T08:29:00Z", True), ("2026-10-30T08:30:00Z", False),
        ("2026-10-30T09:29:00Z", False), ("2026-10-30T09:30:00Z", True),     # MDT
        ("2026-11-06T08:30:00Z", True), ("2026-11-06T09:29:00Z", True),
        ("2026-11-06T09:30:00Z", False), ("2026-11-06T10:29:00Z", False),
        ("2026-11-06T10:30:00Z", True), ("2026-11-08T14:00:00Z", True)])     # MST
    def test_the_window_guard_refuses_exactly_inside_the_backup_window(self, utc, ok, tmp_path):
        """The guard's own shell, run with the clock replaced by a real instant, the zone
        conversion its own: 02:30 to 03:09 America/Denver refused, in both seasons (C2613)."""
        guard = self.doc()["jobs"]["window"]["steps"][0]["run"]
        at = calendar.timegm(time.strptime(utc, "%Y-%m-%dT%H:%M:%SZ"))
        assert "t=$(date +%s)" in guard
        script = guard.replace("t=$(date +%s)", f"t={at}")
        out = tmp_path / "out"
        subprocess.run(["bash", "-c", script], env=dict(os.environ, GITHUB_OUTPUT=str(out)),
                       check=True, capture_output=True)
        assert out.read_text().strip() == f"ok={'true' if ok else 'false'}"

    def test_a_runner_that_cannot_read_the_zone_mutates_nothing(self, tmp_path):
        """An unknown zone makes `date` answer in UTC silently, under a name that varies by C
        library and its zone data (this laptop's glibc prints "UTC", GitHub's ubuntu-24.04
        runner the zone's own first part, "Nowhere": CI #1487); the guard reads the zone's name,
        refuses anything but MST or MDT, and names what it read."""
        guard = self.doc()["jobs"]["window"]["steps"][0]["run"]
        noon = calendar.timegm((2026, 11, 6, 12, 0, 0, 0, 0, 0))
        script = guard.replace("t=$(date +%s)", f"t={noon}").replace(
            "TZ=America/Denver", "TZ=Nowhere/Invalid")
        out = tmp_path / "out"
        r = subprocess.run(["bash", "-c", script], env=dict(os.environ, GITHUB_OUTPUT=str(out)),
                           check=True, capture_output=True, text=True)
        assert out.read_text().strip() == "ok=false"
        m = re.search(r"reads the zone America/Denver as '([^']*)'", r.stdout)
        assert m and m.group(1) not in ("MST", "MDT"), r.stdout

    def test_a_labelled_dispatch_runs_beside_the_others_and_keeps_its_record_apart(self):
        """Lab 9, 2026-10-23 (the operator): the blocking function groups are measured in
        parallel. Unlabelled, one night at a time, its record under the nights' prefix; a label
        is its own concurrency group, and its record is saved outside that prefix, so it never
        becomes the record a night restores. A label is refused unless lowercase letters,
        digits and hyphens (it names a group and a cache key)."""
        doc = self.doc()
        assert doc["concurrency"] == {
            "group": "mutation-nightly${{ inputs.label && format('-{0}', inputs.label) || '' }}",
            "cancel-in-progress": False}
        steps = doc["jobs"]["mutate"]["steps"]
        restore = next(s for s in steps if str(s.get("uses", "")).startswith("actions/cache/restore"))
        save = next(s for s in steps if str(s.get("uses", "")).startswith("actions/cache/save"))
        # A labelled run restores its own group's record first (it continues what its budget
        # left over), then the nights'; an unlabelled one only the nights'.
        keys = restore["with"]["restore-keys"].splitlines()
        assert keys == ["${{ inputs.label && format('mutation-group-{0}-', inputs.label) || "
                        "'mutation-state-' }}", "mutation-state-"], keys
        prefix = keys[-1]
        key = save["with"]["key"]
        labelled, night = re.fullmatch(
            r"\$\{\{ inputs\.label && format\('([^']*)', inputs\.label, github\.run_id\) \|\| "
            r"format\('([^']*)', github\.run_id\) \}\}", key).groups()
        assert night.startswith(prefix) and not labelled.startswith(prefix), (labelled, night)
        plan = next(s for s in steps if s.get("id") == "plan")["run"]
        assert '*[!a-z0-9-]*) echo "the label' in plan

    def test_a_dispatchs_functions_reach_the_plan_through_the_environment(self):
        """Never `${{ inputs... }}` pasted into a script (an input is text a person typed)."""
        doc = self.doc()
        assert set(doc[True]["workflow_dispatch"]["inputs"]) == {"functions", "cap", "label",
                                                                   "stale_map"}
        plan = next(s for s in doc["jobs"]["mutate"]["steps"] if s.get("id") == "plan")
        assert plan["env"] == {"ALSO_FUNCTIONS": "${{ inputs.functions }}",
                               "CAP": "${{ inputs.cap }}",
                               "LABEL": "${{ inputs.label }}",
                               "STALE_MAP": "${{ inputs.stale_map }}",
                               "REACH_COMMIT": "${{ steps.reach.outputs.sha }}",
                               "REACH_RUN": "${{ steps.reach.outputs.id }}",
                               "REACH_DATE": "${{ steps.reach.outputs.date }}",
                               "NMAS_REQUIRE_PG": "1"}
        assert "${{" not in plan["run"] and '--also "$f"' in plan["run"]
        # The cap (Lab 9, 2026-10-22: a dispatch that runs only its named functions): digits
        # only, refused otherwise, and handed to the plan as --cap; empty keeps the default.
        assert '*[!0-9]*) echo "the cap' in plan["run"] and 'set -- "$@" --cap "$CAP"' in plan["run"]
        # The stale-map rule (C1616's cheap red run): refresh or defer, refused otherwise.
        assert 'refresh|defer) set -- "$@" --stale-map "$STALE_MAP";;' in plan["run"]
        assert "is not refresh or defer\" >&2; exit 1;;" in plan["run"]

    def test_the_plan_reads_the_newest_coverage_drilldown_from_its_run(self):
        """C796, C834: the newest successful coverage nightly's run, found through the public
        API with no token, its `coverage-drilldown` downloaded outside the checkout with the
        job's token, which reads Actions for it (tests/test_ci_workflow.py, READS_ACTIONS); a
        failed download leaves every function tested by import, never a failed night."""
        doc = self.doc()
        steps = doc["jobs"]["mutate"]["steps"]
        assert doc["jobs"]["mutate"]["permissions"] == {"contents": "read", "actions": "read"}
        reach = next(s for s in steps if s.get("id") == "reach")
        assert "coverage-nightly.yml/runs?status=success&per_page=1" in reach["run"]
        assert "token" not in reach["run"].lower() and "secrets." not in reach["run"]
        get = next(s for s in steps if s.get("name") == "Download it")
        assert get["uses"] == "actions/download-artifact@v4" and get["continue-on-error"] is True
        assert get["with"] == {"name": "coverage-drilldown",
                               "path": "${{ runner.temp }}/coverage-reach",
                               "run-id": "${{ steps.reach.outputs.id }}",
                               "github-token": "${{ github.token }}"}
        plan = next(s for s in steps if s.get("id") == "plan")
        assert '--reach "$RUNNER_TEMP/coverage-reach" --reach-commit "$REACH_COMMIT"' in plan["run"]
        # The map's run, commit and date reach the plan, for the summary every night.
        assert "date={r.get('created_at','')}" in reach["run"]
        assert '--reach-run "$REACH_RUN" --reach-date "$REACH_DATE"' in plan["run"]
        names = [s.get("name") for s in steps]
        assert names.index("Download it") < names.index("Plan the night")
        cov = os.path.join(ROOT, ".github", "workflows", "coverage-nightly.yml")
        with open(cov, encoding="utf-8") as fh:
            keep = yaml.safe_load(fh)["jobs"]["report"]["steps"][-1]
        assert keep["with"]["name"] == "coverage-drilldown"
        assert "tiers/" in keep["with"]["path"].split(), "the tiers travel with the drill-down"

    def test_its_one_setting_is_the_budget_and_it_bounds_the_run(self):
        doc = self.doc()
        assert doc["env"] == {"MUTATION_BUDGET_MINUTES": "120"}
        run = next(s["run"] for s in doc["jobs"]["mutate"]["steps"] if s.get("id") == "mutate")
        assert 'timeout "${MUTATION_BUDGET_MINUTES}m" unshare -rn' in run
        assert "ip link set lo up" in run and "scripts/nmas-mutation run --out mutation-out" in run
        # Confined as the suite is (C46): a loopback-only namespace the tests require.
        assert "NMAS_REQUIRE_NETWORK_CONFINEMENT=1" in run
        # Bytecode written: a child recompiling the mutated module cost 7.7 s per spawn.
        assert "PYTHONDONTWRITEBYTECODE" not in run

    def test_the_jobs_bound_holds_the_budget_and_the_refresh_and_the_budget_is_untouched(self):
        """The plan's refresh of a stale map runs before the budget's `timeout`, so the job's
        bound carries it on top of the budget and the 20 minutes around it; the budget itself
        is not shortened to make room."""
        doc = self.doc()
        cli = _cli()
        assert doc["env"]["MUTATION_BUDGET_MINUTES"] == "120"
        assert doc["jobs"]["mutate"]["timeout-minutes"] * 60 >= \
            120 * 60 + 20 * 60 + cli.REFRESH_TIMEOUT_S + 60
        # The bound, about 2.5 times the runner's measured whole suite per test (the coverage
        # nightly's four shards' test steps summed, 2,070 s on run #4, the largest of three).
        assert 2.3 * 2070 <= cli.REFRESH_TIMEOUT_S <= 2.7 * 2070

    def test_the_refresh_carries_the_nights_per_test_bound(self):
        """C1616: the refresh is the whole suite under the C tracer, as the coverage nightly;
        at pytest.ini's 120 s a slow setup's dump took an xdist worker down and the refresh
        ended exit 3 with no data."""
        cli = open(os.path.join(ROOT, "scripts", "nmas-mutation"), encoding="utf-8").read()
        assert '"-n", "auto", "-o", "faulthandler_timeout=450",' in cli

    def test_mutmut_runs_one_mutant_at_a_time(self):
        cli = open(os.path.join(ROOT, "scripts", "nmas-mutation"), encoding="utf-8").read()
        assert '"run", "--max-children", "1"' in cli

    def test_the_record_is_kept_after_every_night_whose_results_stand(self):
        steps = self.doc()["jobs"]["mutate"]["steps"]
        save = [s for s in steps if str(s.get("uses", "")).startswith("actions/cache/save")]
        assert len(save) == 1
        assert save[0]["if"] == "always() && hashFiles('.mutation-state/state.json') != ''"
        report = next(s for s in steps if s.get("name") == "The report")
        assert '--mutmut-exit "$MUTMUT_EXIT"' in report["run"]
        assert report["env"] == {"MUTMUT_EXIT": "${{ steps.mutate.outputs.exit }}"}

    def test_each_summary_reaches_the_jobs_log_and_the_runs_page_and_the_report_decides(self):
        """The API returns no job summary, so the night's summary is printed in the log too;
        the report step's result is the report's own exit, never the printing's."""
        steps = {s.get("name"): s for s in self.doc()["jobs"]["mutate"]["steps"]}
        plan, report = steps["Plan the night"]["run"], steps["The report"]["run"]
        assert "--summary mutation-out/summary.md" in plan
        assert "--summary mutation-out/summary.md" in report
        for run in (plan, report):
            assert "cat mutation-out/summary.md\n" in run
            assert 'cat mutation-out/summary.md >> "$GITHUB_STEP_SUMMARY"' in run
        assert report.rstrip().endswith("exit $code") and "code=$?" in report
        # C1616: a red plan ends the step red, its summary printed first, and no work runs.
        assert plan.rstrip().endswith('exit "$code"') and "code=$?" in plan
        assert plan.index("code=$?") < plan.index("cat mutation-out/summary.md\n")
        assert '[ "$code" -eq 0 ] && [ -s mutation-out/patterns.txt ]' in plan

    def test_mutmut_is_never_the_hosts_the_gates_or_a_pushs(self):
        for rel in ("requirements.txt", "requirements.lock", "requirements-ci.txt",
                    "requirements-test.txt", ".github/workflows/ci.yml", "scripts/hooks/pre-commit",
                    "scripts/nmas-gate"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                assert "mutmut" not in fh.read().lower(), rel

    def test_its_requirements_are_pinned_exactly(self):
        with open(os.path.join(ROOT, "requirements-mutation.txt"), encoding="utf-8") as fh:
            pins = [l.strip() for l in fh if l.strip() and not l.startswith("#")]
        assert "mutmut==3.8.0" in pins
        assert all("==" in p and p.count("==") == 1 for p in pins), pins


# ── The first GitHub night (2026-10-14): what it lacked, and what its summary did not say ────

CI_WORKFLOW = os.path.join(ROOT, ".github", "workflows", "ci.yml")

#: ci.yml's test-job setup the night does not repeat, each with why (anything else must have a
#: twin in the night, its `run` word for word).
NOT_FOR_THE_NIGHT = {
    "A folder for each test's tier": "the coverage measurement's; nmas-mutation run makes its own",
}
#: The variables ci.yml's tests step sets that the night does not, each with why.
NOT_THE_NIGHTS_ENV = {
    "COVERAGE_CORE": "coverage's tracer; the night measures no coverage",
    "COVERAGE_FILE": "coverage's data file",
    "NMAS_TEST_TIERS": "set by nmas-mutation run itself, for its first mutmut run",
    "NMAS_COVERAGE_TIERS": "a push's coverage measured by tier (C773); the night measures none",
    "NMAS_TEST_TIMEOUT": "nmas-test's bound; the night is bounded by its budget",
}


def setup_gaps(ci: dict, night: dict) -> list:
    """What ci.yml's tests stand on that the night lacks: each setup step of the test job (every
    step before its tests step) with no twin in the night's job (the same `run`, the same
    action), the install's commands not all in the night's install, a different interpreter,
    and each variable of the tests step not on the mutate step."""
    steps = ci["jobs"]["test"]["steps"]
    tests_at = next(i for i, s in enumerate(steps) if str(s.get("name", "")).startswith("Tests"))
    mine = night["jobs"]["mutate"]["steps"]
    runs = {s["run"] for s in mine if "run" in s}
    uses = {s["uses"] for s in mine if "uses" in s}
    install = "\n".join(s["run"] for s in mine if str(s.get("name", "")).startswith("Install"))
    gaps = []
    for s in steps[:tests_at]:
        name = s.get("name") or s.get("uses")
        if name in NOT_FOR_THE_NIGHT:
            continue
        if "uses" in s:
            if s["uses"] not in uses:
                gaps.append(f"{name}: no step uses {s['uses']}")
            want = (s.get("with") or {}).get("python-version")
            have = [(t.get("with") or {}).get("python-version") for t in mine
                    if t.get("uses") == s["uses"]]
            if want and want not in have:
                gaps.append(f"{name}: python-version {want}, the night's {have}")
        elif str(name).startswith("Install"):
            lost = [ln for ln in s["run"].splitlines() if ln.strip() and ln.strip() not in install]
            if lost:
                gaps.append(f"{name}: the night does not run {lost}")
        elif s["run"] not in runs:
            gaps.append(f"{name}: no step of the night runs it")
    mutate_env = next(s for s in mine if s.get("id") == "mutate").get("env") or {}
    for k, v in (steps[tests_at].get("env") or {}).items():
        if k == "NMAS_REQUIRE_BROWSER":
            # Per shard on CI (C2412): "1" on the browser shards. The night is not sharded, so
            # CI's expression would set nothing there; the night must require it outright.
            if str(mutate_env.get(k)) != "1":
                gaps.append(f"{k}: CI's browser shards require a browser ({v}); the mutate "
                            f"step has {mutate_env.get(k)}, where 1 is needed")
        elif k not in NOT_THE_NIGHTS_ENV and str(mutate_env.get(k)) != str(v):
            gaps.append(f"{k}={v} on ci.yml's tests step; the mutate step has {mutate_env.get(k)}")
    return gaps


class TestTheNightStandsOnCIsSetup:
    """The first GitHub night ran its tests without PostgreSQL, promtool or NMAS_REQUIRE_PG,
    which ci.yml's tests stand on: a test skipped for want of one kills no mutant (the operator,
    2026-10-14: the two workflows had drifted). Now each setup step of ci.yml's test job needs a
    twin in the night."""

    def docs(self):
        with open(CI_WORKFLOW, encoding="utf-8") as a, open(WORKFLOW, encoding="utf-8") as b:
            return yaml.safe_load(a), yaml.safe_load(b)

    def test_every_setup_step_cis_tests_stand_on_is_the_nights_too(self):
        ci, night = self.docs()
        steps = ci["jobs"]["test"]["steps"]
        assert len([s for s in steps if "run" in s]) >= 8                      # the floor
        assert setup_gaps(ci, night) == []

    def test_each_exception_names_a_step_or_variable_ci_has(self):
        ci, _night = self.docs()
        steps = ci["jobs"]["test"]["steps"]
        assert set(NOT_FOR_THE_NIGHT) <= {s.get("name") for s in steps}
        env = next(s for s in steps if str(s.get("name", "")).startswith("Tests"))["env"]
        assert set(NOT_THE_NIGHTS_ENV) <= set(env)

    def test_a_planted_setup_step_and_variable_are_found(self):
        """Controls: a step ci.yml gains, the night's PostgreSQL step lost, and the variable the
        tests require taken off the mutate step: each named."""
        ci, night = self.docs()
        tests_at = next(i for i, s in enumerate(ci["jobs"]["test"]["steps"])
                        if str(s.get("name", "")).startswith("Tests"))
        ci["jobs"]["test"]["steps"].insert(tests_at, {"name": "A new tool", "run": "install x"})
        night["jobs"]["mutate"]["steps"] = [s for s in night["jobs"]["mutate"]["steps"]
                                            if not str(s.get("name", "")).startswith("PostgreSQL")]
        next(s for s in night["jobs"]["mutate"]["steps"] if s.get("id") == "mutate")["env"] = {}
        gaps = setup_gaps(ci, night)
        assert any(g.startswith("A new tool:") for g in gaps), gaps
        assert any(g.startswith("PostgreSQL 18") for g in gaps), gaps
        assert any(g.startswith("NMAS_REQUIRE_PG=1") for g in gaps), gaps


class TestAFailedRunSaysWhy:
    """The first GitHub night's summary said only "the log above it says why" (the operator,
    2026-10-14). Its real output (tests/fixtures/mutation/night-2026-10-14-clean-run-failed.txt,
    the runner's timestamps stripped) holds the cause, and the summary now quotes it."""

    def test_the_excerpt_is_the_failing_test_and_mutmuts_refusal(self):
        got = M.failure_excerpt(_fixture("night-2026-10-14-clean-run-failed.txt"))
        assert ("FAILED tests/test_config_read.py::TestTheJudgement::"
                "test_every_real_config_is_one_configuration - assert 0 >= 9") in got
        assert "failed to collect stats. runner returned 1" in got
        assert "1 failed, 92 passed in 742.06s (0:12:22)" in got
        assert not any(l.startswith(".....") or "Running stats" in l for l in got), got
        assert len(got) <= 30

    def test_the_summary_quotes_it_and_never_points_elsewhere(self):
        cause = M.failure_excerpt(_fixture("night-2026-10-14-clean-run-failed.txt"))
        out = M.outcome([PROBE], {}, 1)
        text = M.summary("a" * 40, "b" * 40, [PROBE], M.verdict({}, {}, []), out["left"], 120,
                         out["error"], cause=cause)
        assert "What it said" in text and "```\n" in text
        assert "test_every_real_config_is_one_configuration - assert 0 >= 9" in text
        assert "log above" not in text

    def test_the_run_keeps_mutmuts_output_and_names_the_copys_checkout(self, tmp_path,
                                                                       monkeypatch):
        """Each mutmut run's output is written whole to its log as it comes, and the tests in
        mutmut's copy are told the checkout it copies (NMAS_COPY_OF)."""
        loader = importlib.machinery.SourceFileLoader(
            "nmas_mutation_cli_under_test", os.path.join(ROOT, "scripts", "nmas-mutation"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        cli = importlib.util.module_from_spec(spec)
        loader.exec_module(cli)
        seen = {}

        class FakeMutmut:
            def __init__(self, argv, cwd, env, **kw):
                seen.update(argv=argv, env=env)
                self.stdout = iter(["FAILED tests/test_x.py::test_y - assert 0\n",
                                    "failed to collect stats. runner returned 1\n"])

            def wait(self):
                return 1

        monkeypatch.setattr(cli.subprocess, "Popen", FakeMutmut)
        log = tmp_path / "mutmut-run-1.log"
        assert cli._mutmut_run(["x"], str(log), env={"KEEP": "1"}) == 1
        assert seen["env"]["NMAS_COPY_OF"] == cli.M.ROOT and seen["env"]["KEEP"] == "1"
        assert "--max-children" in seen["argv"]
        assert M.failure_excerpt(log.read_text()) == [
            "FAILED tests/test_x.py::test_y - assert 0",
            "failed to collect stats. runner returned 1"]


FENCE_SOURCE = '''import os


@decorated
def planned(x):
    return x + 1


def unplanned(a,
              b: int = 1) -> dict:  # its own comment
    return {"a": a}


async def also_unplanned():
    return 1


def one_line(): return 2


class Holder:
    def kept(self):
        return 1

    def other(self):
        return 2


class Untouched:
    def method(self):
        return 3
'''


class TestTheFence:
    """The second GitHub night (2026-10-14): two changed functions of modules/pipeline.py made
    mutmut mutate all 56 (5,030 mutants, a 50.78 MB copy) and rewrite the unplanned ones a source
    scan reads. Fenced, mutmut 3.8 made 77 mutants of the two planned, 0.24 MB, and wrote every
    other function as it is (measured with mutmut's own mutate_file_contents; mutmut is dev-only,
    so here the fence is checked as text)."""

    def test_only_what_is_not_planned_is_fenced(self):
        out = M.fence(FENCE_SOURCE, {"planned", "Holder.kept"})
        lines = out.splitlines()
        marked = [l for l in lines if l.endswith(M.FENCE)]
        assert len(marked) == 4, marked
        assert any(l.startswith("              b: int = 1) -> dict:") for l in marked), \
            "a signature over two lines: its colon's line"
        assert any(l.startswith("async def also_unplanned():") for l in marked)
        assert any(l.startswith("    def other(self):") for l in marked)
        assert any(l.startswith("class Untouched:") for l in marked)
        assert not any(l.startswith(("def planned", "class Holder", "    def kept",
                                     "def one_line")) and l.endswith(M.FENCE) for l in lines)

    def test_only_comments_are_added(self):
        out = M.fence(FENCE_SOURCE, {"planned"})
        assert len(out.splitlines()) == len(FENCE_SOURCE.splitlines())
        assert [l.replace("  " + M.FENCE, "") for l in out.splitlines()] == \
            FENCE_SOURCE.splitlines()
        import ast
        assert ast.dump(ast.parse(out)) == ast.dump(ast.parse(FENCE_SOURCE))

    def test_mutmuts_own_pragma_reading_takes_it_as_a_block(self):
        """mutmut 3.8 reads `# pragma: … no mutate <token>` from a comment and acts on `block`
        (mutmut/mutation/pragma_handling.py's _parse_pragma_token): the token after "no mutate"
        is "block", here and after a comment of the line's own."""
        line = "def f():  # its own comment  " + M.FENCE
        tail = line.partition("no mutate")[-1].strip()
        assert "# pragma:" in line and tail.lstrip(": ").split(",", 1)[0].split()[0] == "block"

    def test_the_workflow_fences(self):
        wf = open(WORKFLOW, encoding="utf-8").read()
        plan = next(s["run"] for s in yaml.safe_load(wf)["jobs"]["mutate"]["steps"]
                    if s.get("id") == "plan")
        assert " --fence " in plan.replace("\\\n", " ")

    def test_the_cli_fences_in_place_and_refuses_a_module_with_changes_of_its_own(
            self, history, monkeypatch, tmp_path):
        """Through the real CLI over a planted repository: a clean planned module is fenced;
        one with uncommitted changes is refused (exit 2) and left as it was."""
        root, head = history
        loader = importlib.machinery.SourceFileLoader(
            "nmas_mutation_cli_fence", os.path.join(ROOT, "scripts", "nmas-mutation"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        cli = importlib.util.module_from_spec(spec)
        loader.exec_module(cli)
        monkeypatch.setattr(cli.M, "ROOT", root)
        monkeypatch.setattr(cli.M, "git", lambda *a, root=root: M.git(*a, root=root))
        monkeypatch.setattr(cli.M, "plan", lambda state, h, also=(), debt=None, cap=None: M.plan(
            state, h, root=root, also=also, debt=debt, cap=cap))
        # No map: every planned function is refreshed (here, as measured reaching nothing).
        monkeypatch.setattr(cli, "_refresh", lambda stale, out, head, files=None: {
            "paths": M.stale_paths(stale), "exit": 0, "seconds": 1, "failed": [], "rerun": [],
            "why": "", "reach": {"functions": {k: [] for k in stale}, "tiers": {},
                                 "complete": True}})
        os.makedirs(os.path.join(root, "tests"), exist_ok=True)
        args = ["plan", "--head", head, "--out", str(tmp_path / "out"), "--fence"]
        net = os.path.join(root, "modules", "net.py")
        (open(net, "a", encoding="utf-8")).write("# a change of its own\n")
        before = open(net, encoding="utf-8").read()
        assert cli.main(args) == 2
        assert open(net, encoding="utf-8").read() == before, "a refused fence wrote nothing"
        subprocess.run(["git", "-C", root, "checkout", "--", "modules/net.py"], check=True)
        assert cli.main(args) == 0
        text = open(net, encoding="utf-8").read()
        assert "def untouched(x):  " + M.FENCE in text
        assert "def changed(x):\n" in text, "a planned function is left as it is"


class TestTestsThatFailInTheCopy:
    """C778's walk (2026-10-14): with the fence, the night's tests ran in mutmut's copy and 2 of
    2,725 failed there with no mutant active, each a scan of a planned module's definitions
    meeting mutmut's generated copies of its functions. They are measured each night, deselected
    for mutmut and named in the summary (tests/fixtures/mutation/copy-prepass-2026-10-14.txt is
    that run's short summary)."""

    def test_the_failing_ids_are_read_from_a_real_run(self):
        assert M.failing_tests(_fixture("copy-prepass-2026-10-14.txt")) == [
            "tests/test_other_readers_real_output.py::TestOneBgpReader::test_no_third_reader",
            "tests/test_readers_use_what_is_committed.py::TestThePopulation::"
            "test_no_function_resolving_a_golden_opens_a_file"]
        assert M.failing_tests(_fixture("night-2026-10-14-clean-run-failed.txt")) == [
            "tests/test_config_read.py::TestTheJudgement::"
            "test_every_real_config_is_one_configuration"]

    def test_an_id_with_spaces_and_a_reason_and_an_error(self):
        text = ("FAILED tests/test_a.py::test_x[a b] - AssertionError: no\n"
                "ERROR tests/test_b.py::test_y\nFAILED tests/test_a.py::test_x[a b]\n")
        assert M.failing_tests(text) == ["tests/test_a.py::test_x[a b]", "tests/test_b.py::test_y"]

    def test_a_logged_error_line_is_never_read_as_a_test(self):
        """C4481: night #124 set aside a captured log line as a failing test (pytest prints a
        log record's level first, padded): only a test file's id is one."""
        text = ("ERROR    modules.connection:connection.py:13540 Connection to 192.0.2.13 failed\n"
                "FAILED tests/test_a.py::test_x - FileNotFoundError: x\n"
                "ERROR tests/test_c.py - ImportError: y\n")
        assert M.failing_tests(text) == ["tests/test_a.py::test_x", "tests/test_c.py"]

    def test_each_is_deselected_among_mutmuts_pytest_arguments(self):
        cfg = ("[mutmut]\nsource_paths =\n    modules/x.py\npytest_add_cli_args =\n    -p\n"
               "    no:cacheprovider\npytest_add_cli_args_test_selection =\n    tests/test_x.py\n")
        out = M.with_deselected(cfg, ["tests/test_x.py::test_a", "tests/test_x.py::test_b[1 2]"])
        import configparser
        c = configparser.ConfigParser()
        c.read_string(out)
        args = [l for l in c["mutmut"]["pytest_add_cli_args"].splitlines() if l]
        assert args == ["--deselect", "tests/test_x.py::test_a", "--deselect",
                        "tests/test_x.py::test_b[1 2]", "-p", "no:cacheprovider"]
        assert c["mutmut"]["pytest_add_cli_args_test_selection"].split() == ["tests/test_x.py"]

    def test_a_copy_run_past_its_bound_is_said_not_a_crash(self, tmp_path, monkeypatch):
        """C832, night #11: the copy's run passed its bound and the harness died adding a str
        to the partial output, which CPython's TimeoutExpired carries as BYTES even with
        text=True. The bound's firing is written to copy-run.log and nothing is deselected."""
        import subprocess as sp

        cli = _cli()
        root, out = tmp_path / "root", tmp_path / "out"
        (root / "mutants").mkdir(parents=True)
        out.mkdir()
        monkeypatch.setattr(cli.M, "ROOT", str(root))

        def past_the_bound(cmd, **kw):
            raise sp.TimeoutExpired(cmd, kw.get("timeout"), output=b"....F partial \xff run\n")
        monkeypatch.setattr(cli.subprocess, "run", past_the_bound)
        try:
            got = cli._fails_in_the_copy({"tests": ["tests/test_x.py"]}, str(out))
        except TypeError as exc:
            pytest.fail(f"the bound's firing crashed the harness: {exc}")
        assert got == []
        log = (out / "copy-run.log").read_text(encoding="utf-8")
        assert log.startswith("....F partial � run\n")
        assert f"the copy's run passed its {cli.COPY_RUN_TIMEOUT_S} s bound" in log

    #: A pytest-xdist run at verbosity one cut before its summary, as a bound cuts it (a real
    #: capture of a planted file: two failures, an error at setup, two passes).
    CUT = "copy-run-cut-at-its-bound-xdist-v.txt"
    SEEN = ["test_planted.py::test_fails", "test_planted.py::test_param[a b]",
            "test_planted.py::test_errors"]

    def test_a_run_cut_before_its_summary_names_each_failure_it_saw(self):
        """C1697: the summary is printed only at the end, so a cut run's names come from the
        lines printed as each test ends; a passed test is none."""
        text = _fixture(self.CUT)
        assert "short test summary" not in text
        assert M.failing_tests(text) == []
        assert M.failing_as_run(text) == self.SEEN

    def test_a_quiet_run_s_progress_names_nothing(self):
        """The dots of a quiet run (the copy check's old form) carry no names to read."""
        assert M.failing_as_run(_fixture("copy-prepass-2026-10-14.txt")) == []

    def test_the_copy_check_past_its_bound_names_what_it_saw(self, tmp_path, monkeypatch):
        """C1697 (tier run #66): the copy check passed its bound having seen failures and named
        none. Its run now prints each test as it ends (`-v`, never cancelled by `-q`), and a run
        cut at its bound returns every failure it saw, each set aside at once."""
        import subprocess as sp

        cli = _cli()
        root, out = tmp_path / "root", tmp_path / "out"
        (root / "mutants").mkdir(parents=True)
        out.mkdir()
        monkeypatch.setattr(cli.M, "ROOT", str(root))
        asked = []

        def past_the_bound(cmd, **kw):
            asked.append(cmd)
            raise sp.TimeoutExpired(cmd, kw.get("timeout"),
                                    output=_fixture(self.CUT).encode("utf-8"))
        monkeypatch.setattr(cli.subprocess, "run", past_the_bound)
        assert cli._fails_in_the_copy({"tests": ["tests/test_x.py"]}, str(out)) == self.SEEN
        assert "-v" in asked[0] and "-q" not in asked[0]
        assert "passed its" in (out / "copy-run.log").read_text(encoding="utf-8")

    def test_c1650_the_refresh_deselects_what_the_job_s_installs_make_false(self, tmp_path,
                                                                             monkeypatch):
        """C1650: the coverage refresh runs with `--deselect` for each test the job's own
        installs make false (`FALSE_IN_THE_JOB`, each with its reason), and each id names a
        test that exists, so a renamed one cannot leave the list deselecting nothing."""
        import ast
        import subprocess as sp

        cli = _cli()
        asked = []

        def ran(cmd, **kw):
            asked.append(cmd)
            return sp.CompletedProcess(cmd, 0, stdout="", stderr="")
        monkeypatch.setattr(cli.subprocess, "run", ran)
        got = cli._refresh(["modules/x.py::f"], str(tmp_path / "out"), "HEAD",
                           files=["tests/test_x.py"])
        assert "measured nothing usable" in got["why"], "the stand-in leaves no data"
        assert M.FALSE_IN_THE_JOB, "the list holds C1650's test"
        for test_id, why in M.FALSE_IN_THE_JOB.items():
            at = asked[0].index(test_id)
            assert asked[0][at - 1] == "--deselect", asked[0]
            assert why.strip(), test_id
            path, name = test_id.split("::")
            tree = ast.parse(open(os.path.join(ROOT, path), encoding="utf-8").read())
            assert name in {n.name for n in ast.walk(tree)
                            if isinstance(n, ast.FunctionDef)}, f"{test_id} names no test"

    def test_the_copy_runs_bound_is_about_two_and_a_half_times_the_runner_s(self):
        """The bound is read against the runner's measured copy runs (299 s and 340 s, nights #9
        and #10), never a laptop's: about 2.5 times the larger."""
        cli = _cli()
        assert 2.2 * 340 <= cli.COPY_RUN_TIMEOUT_S <= 2.8 * 340

    def test_the_run_measures_the_copy_deselects_and_tries_again(self, tmp_path, monkeypatch):
        """Through the real CLI's run step with mutmut stood in: the first mutmut run fails, the
        copy's run names a test, which is deselected and recorded, and mutmut runs again (here
        failing again, so the night stops there with its own cause)."""
        import json
        loader = importlib.machinery.SourceFileLoader(
            "nmas_mutation_cli_copy", os.path.join(ROOT, "scripts", "nmas-mutation"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        cli = importlib.util.module_from_spec(spec)
        loader.exec_module(cli)
        root, out = tmp_path / "root", tmp_path / "out"
        root.mkdir()
        out.mkdir()
        (root / "setup.cfg").write_text("[mutmut]\npytest_add_cli_args =\n    -p\n"
                                        "    no:cacheprovider\n")
        (out / "plan.json").write_text(json.dumps({"tests": ["tests/test_x.py"],
                                                   "planned": []}))
        monkeypatch.setattr(cli.M, "ROOT", str(root))
        monkeypatch.setattr(cli.M, "fresh_workspace", lambda root=None: False)
        runs = []

        def fake_run(names, log, env=None):
            runs.append(names)
            with open(log, "w", encoding="utf-8") as fh:
                fh.write(f"FAILED tests/test_y.py::test_{len(runs)} - no\n")
            return 1
        monkeypatch.setattr(cli, "_mutmut_run", fake_run)
        monkeypatch.setattr(cli, "_fails_in_the_copy", lambda p, o: ["tests/test_x.py::test_scan"])

        class A:
            pass
        a = A()
        a.out = str(out)
        assert cli.cmd_run(a) == 1
        assert len(runs) == 2 and runs[0] == runs[1], "tried again, the same canary"
        assert "--deselect\n    tests/test_x.py::test_scan\n" in (root / "setup.cfg").read_text()
        record = json.loads((out / "run.json").read_text())
        assert record["not_run_fail_in_the_copy"] == ["tests/test_x.py::test_scan"]
        assert [r["log"] for r in record["runs"]] == ["mutmut-run-1.log", "mutmut-run-2.log"]
        assert record["failure"] == ["FAILED tests/test_y.py::test_2 - no"], "the retry's cause"

    #: Run #64's clean run (mutmut-run-1.log, 2026-10-25), its last lines as written, the
    #: assertion's long tail cut: the copy check had passed its bound before reaching the test.
    RUN_64_CLEAN = (
        "=========================== short test summary info ============================\n"
        "FAILED tests/test_confirm_buttons_drawn.py::TestProfileLabCards::test_its_confirm_is_"
        "drawn_from_its_real_preview[bring] - AssertionError: bring: no button labelled "
        "'Commit the shipped _common\\\\.j2' that a person can press; the buttons drawn: "
        "['Cancel']\n"
        "!!!!!!!!!!!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!!!!!!!!!!!!\n"
        "1 failed, 539 passed in 259.31s (0:04:19)\n"
        "failed to collect stats. runner returned 1\n")
    RUN_64_TEST = ("tests/test_confirm_buttons_drawn.py::TestProfileLabCards::"
                   "test_its_confirm_is_drawn_from_its_real_preview[bring]")

    def _run_step(self, tmp_path, monkeypatch, logs, copy_log):
        """The real CLI's run step, mutmut stood in by *logs* (one a run, each exit 1 but the
        last given as None, which finishes), the copy check naming nothing and leaving
        *copy_log* as copy-run.log."""
        import json
        cli = _cli()
        root, out = tmp_path / "root", tmp_path / "out"
        root.mkdir()
        out.mkdir()
        (root / "setup.cfg").write_text("[mutmut]\npytest_add_cli_args =\n    -p\n"
                                        "    no:cacheprovider\n")
        (out / "plan.json").write_text(json.dumps({"tests": ["tests/test_x.py"],
                                                   "planned": []}))
        monkeypatch.setattr(cli.M, "ROOT", str(root))
        monkeypatch.setattr(cli.M, "fresh_workspace", lambda root=None: False)
        runs = []

        def fake_run(names, log, env=None):
            text = logs[len(runs)]
            runs.append(names)
            with open(log, "w", encoding="utf-8") as fh:
                fh.write(text or "")
            return 1 if text is not None else cli.M.FINISHED

        def copy_check(p, o):
            (out / "copy-run.log").write_text(copy_log)
            return []
        monkeypatch.setattr(cli, "_mutmut_run", fake_run)
        monkeypatch.setattr(cli, "_fails_in_the_copy", copy_check)
        # Past the canary the night is not this test's: the step stops at the tiers it reads.
        monkeypatch.setattr(cli.M, "load_tier_records", lambda d: (_ for _ in ()).throw(
            RuntimeError("past the canary")))

        class A:
            pass
        a = A()
        a.out = str(out)
        try:
            code = cli.cmd_run(a)
        except RuntimeError as exc:
            assert str(exc) == "past the canary"
            code = "past the canary"
        return code, runs, root, json.loads((out / "run.json").read_text())

    def test_a_clean_run_failing_on_a_test_the_copy_check_never_reached_sets_it_aside(
            self, tmp_path, monkeypatch):
        """C1696, run #64: the copy check passed its bound before reaching a test that fails in
        mutmut's copy, and the clean run then stopped on it, so the night measured nothing. The
        test the clean run names is set aside, recorded, and the run tried again."""
        code, runs, root, record = self._run_step(
            tmp_path, monkeypatch, [self.RUN_64_CLEAN, None],
            "....\nnmas-mutation: the copy's run passed its 850 s bound\n")
        assert code == "past the canary", "the retry finished, and the night went on"
        assert len(runs) == 2 and runs[0] == runs[1]
        assert f"--deselect\n    {self.RUN_64_TEST}\n" in (root / "setup.cfg").read_text()
        assert record["not_run_fail_in_the_copy"] == [self.RUN_64_TEST]
        assert "failure" not in record, "the set-aside run's cause is not the night's"

    def test_a_clean_run_failing_after_a_copy_check_that_finished_is_the_nights_cause(
            self, tmp_path, monkeypatch):
        """A copy check that finished has named every test that fails in the copy, so a failure
        the clean run meets after it is not the copy's: it stops the night, nothing set aside."""
        code, runs, root, record = self._run_step(
            tmp_path, monkeypatch, [self.RUN_64_CLEAN, None], "....\n4087 passed in 700 s\n")
        assert code == 1 and len(runs) == 1
        assert "--deselect" not in (root / "setup.cfg").read_text()
        assert "not_run_fail_in_the_copy" not in record
        assert record["failure"][-1] == "failed to collect stats. runner returned 1"

    def test_the_clean_runs_set_asides_are_bounded(self, tmp_path, monkeypatch):
        """A night whose clean run keeps failing on a new test stops after CLEAN_RUN_SET_ASIDE
        set aside, with the last failure as its cause, never retrying for ever."""
        cli = _cli()
        n = cli.CLEAN_RUN_SET_ASIDE
        logs = [f"FAILED tests/test_y.py::test_{i} - no\nfailed to collect stats. runner "
                f"returned 1\n" for i in range(n + 3)]
        code, runs, root, record = self._run_step(
            tmp_path, monkeypatch, logs, "nmas-mutation: the copy's run passed its 850 s bound\n")
        assert code == 1 and len(runs) == n + 1
        assert record["not_run_fail_in_the_copy"] == [f"tests/test_y.py::test_{i}"
                                                      for i in range(n)]
        assert record["failure"][0] == f"FAILED tests/test_y.py::test_{n} - no"


PROBE_FN ="modules.readers.reachability.probe"          # a function's dotted name
PROBE_MUT = "modules.readers.reachability.x_probe"      # mutmut's, before `__mutmut_<n>`
SURVIVOR_12 = ("if response and response > 0:", "if response or response > 0:")
SURVIVOR_31 = ("with connect((ip, 22), timeout=2):", "with connect((ip, 22), ):")


def _cli():
    """scripts/nmas-mutation as a module."""
    loader = importlib.machinery.SourceFileLoader(
        "nmas_mutation_cli_debt", os.path.join(ROOT, "scripts", "nmas-mutation"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    cli = importlib.util.module_from_spec(spec)
    loader.exec_module(cli)
    return cli


def _debt(*survivors, fn=PROBE_FN, h="h1"):
    return {"functions": {fn: {"path": "modules/readers/reachability.py", "qualname": "probe",
                               "hash": h, "survivors": [{"was": w, "now": n, "reason": "r"}
                                                        for w, n in survivors]}}}


class TestTheDebt:
    """Known open VERDICT survivors (the operator, 2026-10-14): code that was only moved (C781)
    arrived with hundreds at once. The debt list is a committed baseline like the coverage
    ratchet's: a night is red on a survivor not on it, or when it grows; it is reported every
    night; it grows only on purpose."""

    def test_mutmuts_names_are_read_back_to_a_path_and_a_qualname(self):
        for f in (PROBE, ("modules/nsot/x.py", "Box.fill"), ("modules/a.py", "Outer.Inner.m")):
            assert M.unmangle(M.mangled(*f)) == f
        with pytest.raises(ValueError):
            M.unmangle("modules.a.not_mangled")

    def test_a_survivor_is_on_the_list_by_its_function_and_two_lines_or_by_its_hash_moved(self):
        debt = _debt(SURVIVOR_12)
        assert M.on_debt(debt, PROBE_FN, *SURVIVOR_12)
        assert not M.on_debt(debt, PROBE_FN, *SURVIVOR_31), "another line of the same function"
        moved = "modules.readers.elsewhere.probe"
        assert not M.on_debt(debt, moved, *SURVIVOR_12)
        assert M.on_debt(debt, moved, *SURVIVOR_12, "h1"), "moved, its text unchanged"
        assert not M.on_debt(debt, moved, *SURVIVOR_12, "h2"), "moved and changed: not known"

    def test_the_verdict_parts_known_debt_from_new(self):
        results = {f"{PROBE_MUT}__mutmut_12": "survived", f"{PROBE_MUT}__mutmut_31": "survived",
                   f"{PROBE_MUT}__mutmut_1": "killed"}
        shows = {f"{PROBE_MUT}__mutmut_12": _fixture("show-probe-12.txt"),
                 f"{PROBE_MUT}__mutmut_31": _fixture("show-probe-31.txt")}
        v = M.verdict(results, shows, [], {}, _debt(SURVIVOR_12))
        assert [s["mutant"] for s in v["debt"]] == [f"{PROBE_MUT}__mutmut_12"]
        assert [s["mutant"] for s in v["new"]] == [f"{PROBE_MUT}__mutmut_31"]
        per = v["functions"]["modules.readers.reachability.probe"]
        assert (per["debt"], per["verdict"], per["killed"]) == (1, 1, 1)
        text = M.summary("a" * 40, "b" * 40, [PROBE], v, [], 120)
        assert "| `modules.readers.reachability.probe` | 3 | 1 | 2 | 1 | 0 | 0 |" in text, \
            "both open VERDICT survivors counted, one of them on the debt list"
        assert "### New open VERDICT survivors (1)" in text
        assert "### Known debt met tonight (1)" in text

    def test_code_changed_after_it_was_listed_makes_its_survivors_new(self):
        """The operator, 2026-10-14: "new" means a survivor in code changed after the debt was
        listed. Given the function's text hash, an entry counts only at that hash."""
        debt = _debt(SURVIVOR_12, h="h1")
        assert M.on_debt(debt, PROBE_FN, *SURVIVOR_12, "h1"), "the text it was listed at"
        assert not M.on_debt(debt, PROBE_FN, *SURVIVOR_12, "h2"), "changed since: new"
        assert M.debt_unchanged(debt, PROBE_FN, "h1") and not M.debt_unchanged(debt, PROBE_FN,
                                                                                "h2")

    def test_the_baseline_sweep_never_fails_a_night_and_only_at_its_text(self):
        """The operator's approval (2026-10-14), for night #4's sweep only: a survivor off the
        list in a sweep function still at its listed text is `sweep`, never `new`; the same
        survivor once the text changed is new (the rule hardens)."""
        results = {f"{PROBE_MUT}__mutmut_31": "survived"}
        shows = {f"{PROBE_MUT}__mutmut_31": _fixture("show-probe-31.txt")}
        sweep = {PROBE_FN: "h1"}
        at = M.verdict(results, shows, [], {}, {"functions": {}}, {PROBE_FN: "h1"}, sweep)
        assert [s["mutant"] for s in at["sweep"]] == [f"{PROBE_MUT}__mutmut_31"]
        assert at["new"] == []
        moved_on = M.verdict(results, shows, [], {}, {"functions": {}}, {PROBE_FN: "h2"}, sweep)
        assert moved_on["sweep"] == [] and len(moved_on["new"]) == 1
        text = M.summary("a" * 40, "b" * 40, [PROBE], at, [], 120, known=196)
        assert "**196 known, 0 new**, 1 found finishing the baseline sweep" in text
        assert "### Found finishing the baseline sweep (1)" in text
        assert "| `modules.readers.reachability.probe` | 1 | 0 | 1 |" in text

    def test_the_sweeps_additions_are_not_growth_and_only_its_reason_adds_them(self, tmp_path):
        """Entries with the sweep's reason never turn a night red as growth; `debt add` with
        that reason adds only the sweep's survivors, and any other reason only new ones."""
        debt = _debt(SURVIVOR_12)
        debt["functions"][PROBE_FN]["survivors"].append(
            {"was": SURVIVOR_31[0], "now": SURVIVOR_31[1], "reason": M.SWEEP_REASON})
        assert (M.debt_entries(debt), M.debt_entries(debt, counted=True)) == (2, 1)
        cli = _cli()
        swept = {"mutant": f"{PROBE_MUT}__mutmut_31", "function": PROBE_FN,
                 "was": SURVIVOR_31[0], "now": SURVIVOR_31[1]}
        new = {"mutant": f"{PROBE_MUT}__mutmut_12", "function": PROBE_FN,
               "was": SURVIVOR_12[0], "now": SURVIVOR_12[1]}
        report = tmp_path / "report.json"
        report.write_text(json.dumps({"plan": {"head": "HEAD"}, "error": "",
                                      "verdict": {"new": [new], "sweep": [swept]}}))
        listed = tmp_path / "debt.json"
        listed.write_text(json.dumps({"functions": {}}))
        args = ["debt", "add", "--from-report", str(report), "--file", str(listed)]
        assert cli.main(args + ["--reason", M.SWEEP_REASON]) == 0
        got = json.loads(listed.read_text())["functions"][PROBE_FN]["survivors"]
        assert [(s["was"], s["reason"]) for s in got] == [(SURVIVOR_31[0], M.SWEEP_REASON)]
        assert cli.main(args + ["--reason", "accepted on purpose"]) == 0
        got = json.loads(listed.read_text())["functions"][PROBE_FN]["survivors"]
        assert sorted(s["was"] for s in got) == sorted([SURVIVOR_12[0], SURVIVOR_31[0]])

    def test_the_sweep_file_names_real_functions(self):
        """Night #4's 20 left-over functions, each named by its path and qualname and a counted
        function at HEAD (a deleted one would be a stale approval)."""
        with open(M.SWEEP_FILE, encoding="utf-8") as fh:
            funcs = json.load(fh)["functions"]
        assert len(funcs) == 20 and set(M.load_sweep()) == set(funcs)
        for name, f in funcs.items():
            assert M.dotted((f["path"], f["qualname"])) == name
            with open(os.path.join(ROOT, f["path"]), encoding="utf-8") as fh:
                assert M.function_hash(fh.read(), f["qualname"]), name

    def test_the_list_grows_only_with_a_reason_and_never_twice_for_one_survivor(self):
        debt = {"functions": {}}
        new = [{"mutant": f"{PROBE_MUT}__mutmut_12", "function": PROBE_FN,
                "was": SURVIVOR_12[0], "now": SURVIVOR_12[1]},
               {"mutant": f"{PROBE_MUT}__mutmut_31", "function": PROBE_FN,
                "was": SURVIVOR_31[0], "now": SURVIVOR_31[1]}]
        with pytest.raises(ValueError, match="reason"):
            M.add_to_debt(debt, new, "  ", lambda p, q: "h")
        assert M.add_to_debt(debt, new, "moved, C781", lambda p, q: f"hash of {p}::{q}") == 2
        assert M.add_to_debt(debt, new, "again", lambda p, q: "h") == 0
        entry = debt["functions"][PROBE_FN]
        assert (entry["path"], entry["qualname"]) == PROBE
        assert entry["hash"] == "hash of modules/readers/reachability.py::probe"
        assert [s["reason"] for s in entry["survivors"]] == ["moved, C781", "moved, C781"]
        assert M.debt_entries(debt) == 2

    def test_the_debt_is_reported_with_its_change_and_its_biggest_functions(self):
        debt = _debt(SURVIVOR_12, SURVIVOR_31)
        first = M.debt_lines([], debt, None)
        assert first[0].startswith("Known debt: 2 open VERDICT survivor(s) in 1 function(s)")
        assert "first counted tonight" in first[0]
        assert "unchanged since the last night" in M.debt_lines([], debt, 2)[0]
        assert "+1 since the last night (1)" in M.debt_lines([{}], debt, 1)[0]
        assert "1 met tonight" in M.debt_lines([{}], debt, 1)[0]
        assert f"| `{PROBE_FN}` | 2 |" in M.debt_lines([], debt, 2)

    def test_the_record_keeps_open_debt_finished_hashes_and_the_lists_size(self):
        tcp = ("modules/integrations/monitoring_profile.py", "tcp_accepts")
        results = {f"{PROBE_MUT}__mutmut_12": "survived",
                   "modules.integrations.monitoring_profile.x_tcp_accepts__mutmut_1": "killed"}
        state = M.next_state("c" * 40, [PROBE, tcp], results, [f"{PROBE_MUT}__mutmut_12"],
                             {M.key(PROBE): "hp", M.key(tcp): "ht"},
                             finished_before={"modules/old.py::gone": {"hash": "hg"}},
                             debt_count=441)
        assert list(state["functions"]) == [M.key(PROBE)], "the debt survivor runs again"
        assert state["finished"] == {M.key(tcp): {"hash": "ht"},
                                     "modules/old.py::gone": {"hash": "hg"}}
        assert state["debt_entries"] == 441

    @staticmethod
    def _cli(name):
        loader = importlib.machinery.SourceFileLoader(
            name, os.path.join(ROOT, "scripts", "nmas-mutation"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        cli = importlib.util.module_from_spec(spec)
        loader.exec_module(cli)
        return cli

    def _night(self, tmp_path, monkeypatch, listed, previous, how="measured"):
        """The real report step over a night with two open VERDICT survivors of probe (12, 31)
        and one kill, *listed* of them on the debt list, the last night's list *previous*,
        probe's tests chosen tonight *how* (`measured` by the map, at its text)."""
        import json
        cli = self._cli("nmas_mutation_cli_debt_report")
        out = tmp_path / "out"
        out.mkdir()
        (out / "plan.json").write_text(json.dumps({
            "base": "a" * 40, "head": "b" * 40, "planned": [list(PROBE)], "kept": {},
            "hashes": {M.key(PROBE): "h1"}, "moved": {}, "previous_debt_entries": previous,
            "selection": {"how": {M.key(PROBE): how},
                          "map": {"run": "38706838662", "commit": "c" * 40,
                                  "date": "2026-10-15T08:36:09Z", "unusable": ""}}}))
        (out / "run.json").write_text(json.dumps({"kinds": {}}))
        debt_file = tmp_path / "debt.json"
        debt_file.write_text(json.dumps(_debt(*listed)))
        monkeypatch.setattr(cli.M, "DEBT_FILE", str(debt_file))
        results = "\n".join(f"    {m}: {s}" for m, s in {
            **CANARY_KILLED, f"{PROBE_MUT}__mutmut_1": "killed",
            f"{PROBE_MUT}__mutmut_12": "survived", f"{PROBE_MUT}__mutmut_31": "survived"}.items())
        shows = {f"{PROBE_MUT}__mutmut_12": _fixture("show-probe-12.txt"),
                 f"{PROBE_MUT}__mutmut_31": _fixture("show-probe-31.txt")}
        monkeypatch.setattr(cli, "_mutmut", lambda *a: results if a[0] == "results"
                            else shows.get(a[1], ""))

        class A:
            plan, summary = str(out / "plan.json"), str(tmp_path / "summary.md")
            state_out, budget, mutmut_exit = str(tmp_path / "next.json"), 120, 0
        code = cli.cmd_report(A())
        return code, (tmp_path / "summary.md").read_text(), json.loads(
            (tmp_path / "next.json").read_text())

    def test_a_night_whose_open_survivors_are_all_known_is_green_and_says_so(
            self, tmp_path, monkeypatch):
        # Survivor 12 is a known EQUIVALENT (tests/mutation_equivalent.py), judged before the
        # debt is asked; 31 is the debt met tonight.
        code, text, state = self._night(tmp_path, monkeypatch, [SURVIVOR_12, SURVIVOR_31], 2)
        assert code == 0
        assert "Known debt: 2 open VERDICT survivor(s) in 1 function(s)" in text
        assert "unchanged since the last night; 1 met tonight" in text
        assert "### New open VERDICT survivors (0)" in text
        assert "### Known debt met tonight (1)" in text
        assert state["debt_entries"] == 2
        assert state["functions"][M.key(PROBE)]["open"] == [f"{PROBE_MUT}__mutmut_31"], \
            "the debt runs again each night"

    def test_a_survivor_off_the_list_turns_the_night_red(self, tmp_path, monkeypatch):
        code, text, _state = self._night(tmp_path, monkeypatch, [SURVIVOR_12], 1)  # 31 is new
        assert code == 1 and "### New open VERDICT survivors (1)" in text

    def test_the_list_grown_since_the_last_night_turns_it_red_once(self, tmp_path, monkeypatch):
        code, text, state = self._night(tmp_path, monkeypatch, [SURVIVOR_12, SURVIVOR_31], 1)
        assert code == 1 and "**The debt list grew** from 1 to 2" in text
        assert state["debt_entries"] == 2, "the next night measures from here"

    def test_debt_add_takes_a_nights_new_survivors_with_a_reason(self, tmp_path, capsys):
        import json
        cli = self._cli("nmas_mutation_cli_debt_add")
        head = M.git("rev-parse", "HEAD").strip()
        report = tmp_path / "report.json"
        new = [{"mutant": f"{PROBE_MUT}__mutmut_12", "function": PROBE_FN,
                "was": SURVIVOR_12[0], "now": SURVIVOR_12[1]}]
        report.write_text(json.dumps({"error": "", "plan": {"head": head},
                                      "verdict": {"new": new}}))
        debt_file = tmp_path / "debt.json"
        args = ["debt", "add", "--from-report", str(report), "--file", str(debt_file)]
        assert cli.main(args + ["--reason", " "]) == 2 and not debt_file.exists()
        assert cli.main(args + ["--reason", "moved, C781"]) == 0
        saved = json.loads(debt_file.read_text())
        entry = saved["functions"][PROBE_FN]
        source = M.git("show", f"{head}:modules/readers/reachability.py")
        assert entry["hash"] == M.function_hash(source, "probe") and entry["hash"]
        assert entry["survivors"] == [{"was": SURVIVOR_12[0], "now": SURVIVOR_12[1],
                                       "reason": "moved, C781"}]
        assert "the list grows only" not in capsys.readouterr().out
        failed = tmp_path / "failed.json"
        failed.write_text(json.dumps({"error": "mutmut exited 1", "plan": {"head": head},
                                      "verdict": {"new": new}}))
        assert cli.main(["debt", "add", "--from-report", str(failed), "--file",
                         str(tmp_path / "other.json"), "--reason", "r"]) == 2

    def test_every_function_on_the_committed_list_exists_and_every_entry_has_a_reason(self):
        """The operator's rule: an entry for a function that no longer exists is refused (a
        killed, renamed or deleted function's survivors leave the list with it)."""
        assert os.path.exists(M.DEBT_FILE), "tests/mutation_debt.json is committed"
        assert M.debt_problems(M.load_debt()) == []

    def test_a_listed_function_that_is_gone_a_wrong_name_and_no_reason_are_each_named(self):
        """The check above, on planted entries: its control."""
        planted = {"functions": {
            "modules.goldens.no_such": {"path": "modules/goldens.py", "qualname": "no_such",
                                        "hash": "h", "survivors": []},
            "modules.goldens.wrong_name": {"path": "modules/goldens.py",
                                           "qualname": "_identity_for_ip", "hash": "h",
                                           "survivors": []},
            "modules.goldens._nsot_repo_dir": {"path": "modules/goldens.py",
                                               "qualname": "_nsot_repo_dir", "hash": "h",
                                               "survivors": [{"was": "a", "now": "b",
                                                              "reason": " "}]}}}
        problems = M.debt_problems(planted)
        assert len(problems) == 3, problems
        assert any("goldens.no_such: no function 'no_such'" in p for p in problems)
        assert any("goldens.wrong_name: its path and qualname name" in p for p in problems)
        assert any("without both lines or a reason" in p for p in problems)


@pytest.fixture
def moved(tmp_path):
    """A real history: `kept` moves to another module unchanged, `edited` moves and changes."""
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t",
                        "-c", "user.email=t@example.invalid", *args],
                       check=True, capture_output=True)
    os.makedirs(tmp_path / "tests")
    shutil.copy(os.path.join(ROOT, "tests", "coverage_scope.py"), tmp_path / "tests")
    os.makedirs(tmp_path / "modules")
    body = "def kept(x):\n    return x + 1\n\n\ndef edited(x):\n    return x * 2\n"
    (tmp_path / "modules/old.py").write_text(body + "\n\ndef stays():\n    return 0\n")
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-qm", "one")
    (tmp_path / "modules/old.py").write_text("def stays():\n    return 0\n")
    (tmp_path / "modules/new.py").write_text(body.replace("x * 2", "x * 3"))
    git("add", "-A")
    git("commit", "-qm", "two")
    head = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    return str(tmp_path), head


class TestAMovedFunctionIsSaid:
    """Tonight's shared pieces moved module, their text unchanged (the operator, 2026-10-14).
    The record keys a function by path and name, so a moved one is mutated in full, and the
    plan and the summary say it moved rather than call it changed."""

    def test_a_function_moved_unchanged_is_named_with_where_it_was(self, moved):
        root, head = moved
        p = M.plan({}, head, root=root)
        assert set(p["planned"]) == {("modules/new.py", "kept"), ("modules/new.py", "edited")}
        assert p["moved"] == {"modules/new.py::kept": "modules/old.py::kept"}

    def _base(self, root, head):
        return M.git("rev-parse", f"{head}~1", root=root).strip()

    def _kept_hash(self, root, head):
        return M.function_hash(M.git("show", f"{head}:modules/new.py", root=root), "kept")

    def test_a_move_the_record_knows_carries_its_results_renamed(self, moved):
        """The operator, 2026-10-14: a function whose text hash the record holds under another
        name is MOVED; its results carry over and only what was left or open runs."""
        root, head = moved
        old = "modules.old.x_kept__mutmut_"
        state = {"commit": self._base(root, head), "functions": {"modules/old.py::kept": {
            "hash": self._kept_hash(root, head),
            "results": {old + "1": "killed", old + "2": "not checked", old + "3": "survived"},
            "open": [old + "3"]}}}
        p = M.plan(state, head, root=root)
        assert p["carried"] == {"modules/new.py::kept": "modules/old.py::kept"}
        new = "modules.new.x_kept__mutmut_"
        assert p["kept"]["modules/new.py::kept"]["results"] == {
            new + "1": "killed", new + "2": "not checked", new + "3": "survived"}
        assert p["names"]["modules/new.py::kept"] == [new + "2", new + "3"]
        assert ("modules/new.py", "edited") in p["planned"], "moved and changed: afresh"
        assert M.patterns(p) == [new + "2", new + "3", "modules.new.x_edited__mutmut_*"]

    def test_a_move_finished_before_or_on_the_debt_list_is_not_mutated_again(self, moved):
        root, head = moved
        base, h = self._base(root, head), self._kept_hash(root, head)
        finished = M.plan({"commit": base, "functions": {},
                           "finished": {"modules/old.py::kept": {"hash": h}}}, head, root=root)
        assert finished["skipped_moved"] == {"modules/new.py::kept": "modules/old.py::kept"}
        assert ("modules/new.py", "kept") not in finished["planned"]
        debt = {"functions": {"modules.old.kept": {"path": "modules/old.py", "qualname": "kept",
                                                   "hash": h, "survivors": []}}}
        owed = M.plan({"commit": base, "functions": {}}, head, root=root, debt=debt)
        assert owed["skipped_moved"] == {"modules/new.py::kept": "modules/old.py::kept"}
        assert ("modules/new.py", "kept") not in owed["planned"]
        forced = M.plan({"commit": base, "functions": {},
                         "finished": {"modules/old.py::kept": {"hash": h}}}, head, root=root,
                        also=["modules/new.py::kept"])
        assert ("modules/new.py", "kept") in forced["planned"] and not forced["skipped_moved"]

    def test_a_recorded_function_that_no_longer_exists_is_dropped_and_said(self, moved):
        """The AI family's removal (D15, 2026-10-14): a function the record names, unfinished or
        finished, that is gone at head is dropped from the record and named in the summary,
        never an error. The control: one whose text only changed is dropped as changed, not
        called gone."""
        root, head = moved
        base = self._base(root, head)
        stays = M.function_hash(M.git("show", f"{head}:modules/old.py", root=root), "stays")
        state = {"commit": base,
                 "functions": {"modules/old.py::edited": {"hash": "an old hash", "results": {},
                                                          "open": []},
                               "modules/old.py::stays": {"hash": "not its hash now",
                                                         "results": {}, "open": []}},
                 "finished": {"modules/gone.py::f": {"hash": "x"},
                              "modules/old.py::stays": {"hash": stays}}}
        p = M.plan(state, head, root=root)
        assert p["gone"] == ["modules/gone.py::f", "modules/old.py::edited"]
        assert p["dropped"] == ["modules/old.py::stays"], "changed, not gone"
        assert p["finished_before"] == {"modules/old.py::stays": {"hash": stays}}
        nxt = M.next_state(head, [], {}, [], {}, finished_before=p["finished_before"])
        assert "modules/gone.py::f" not in nxt["finished"]
        text = "\n".join(M.gone_lines(p))
        assert "Gone since the record (2)" in text and "a removal, not a failure" in text
        assert "- `modules/gone.py::f`" in text and "- `modules/old.py::edited`" in text
        assert M.gone_lines({"gone": [], "head": head}) == []

    def test_the_summary_says_which_moved(self, moved):
        root, head = moved
        p = M.plan({}, head, root=root)
        planned = [tuple(f) for f in p["planned"]]
        text = M.summary(p["base"], p["head"], planned, M.verdict({}, {}, []), [], 120,
                         "mutmut exited 1", moved=p["moved"])
        assert "Moved, their text unchanged (1 of 2)" in text
        assert "`modules/new.py` kept (moved from `modules/old.py::kept`" in text
        assert "`modules/new.py` edited\n" in text + "\n"


# ── C1616: a run that mutates less than it was to is red ─────────────────────────────────────

OTHER = ("modules/readers/reachability.py", "other")
OTHER_MUT = "modules.readers.reachability.x_other"


class TestARunThatMutatesLessIsRed:
    """C1616 (2026-10-23): runs #21 and #24 planned 4 and 3 named functions, the plan's refresh
    measured nothing, none was mutated, and each ended green. A named run (the dispatch's
    `functions`) is red unless every named function was mutated; any run is red when the
    refresh of a stale map measured nothing; each function named with why."""

    NAMED = ["modules/net.py::changed", "modules/net.py::untouched"]

    def _plan(self, history, monkeypatch, tmp_path, rule="refresh", also=NAMED, cap=None,
              reach=None):
        root, head = history
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        monkeypatch.setattr(cli.M, "plan", lambda state, h, also=(), debt=None, cap=None: M.plan(
            state, h, root=root, also=also, debt=debt, cap=cap))
        monkeypatch.setattr(cli.M, "load_debt", lambda path=None: {"functions": {}})
        monkeypatch.setattr(cli, "_collected", lambda files: set())
        # Runs #21 and #24's refresh: pytest exit 3 and no data.
        monkeypatch.setattr(cli, "_refresh", lambda stale, out, h, files=None: {
            "paths": M.stale_paths(stale), "exit": 3, "seconds": 2952, "failed": [], "rerun": [],
            "why": "the refresh ended with exit 3 and left no data, so it measured nothing "
                   "usable", "reach": reach})
        tmp_path.mkdir(parents=True, exist_ok=True)
        state, summary = tmp_path / "state.json", tmp_path / "summary.md"
        state.write_text(json.dumps({"commit": head}))      # only the named functions
        args = ["plan", "--state", str(state), "--head", head, "--out", str(tmp_path / "o"),
                "--summary", str(summary), "--stale-map", rule]
        for k in also:
            args += ["--also", k]
        if cap is not None:
            args += ["--cap", str(cap)]
        code = cli.main(args)
        # A plan with work writes no summary: the report does.
        return (code, summary.read_text() if summary.exists() else "",
                json.loads((tmp_path / "o" / "plan.json").read_text()))

    def test_a_named_run_whose_refresh_measured_nothing_is_red_naming_each(
            self, history, monkeypatch, tmp_path, capsys):
        code, text, p = self._plan(history, monkeypatch, tmp_path)
        assert code == 1, "runs #21 and #24 ended green here"
        assert p["named"] == self.NAMED and p["planned"] == []
        assert "this run is red** (2 function(s) it was to mutate; 0 planned tonight)" in text
        for k in self.NAMED:
            assert f"- `{k}`: stale map, not mutated: the refresh ended with exit 3" in text
        said = capsys.readouterr().out
        assert "FAILED: 2 function(s) this run was to mutate were not mutated (C1616)" in said
        assert "NOT MUTATED modules/net.py::changed: stale map" in said

    def test_a_named_run_under_the_defer_rule_is_red_and_the_unnamed_night_is_not(
            self, history, monkeypatch, tmp_path):
        code, text, _p = self._plan(history, monkeypatch, tmp_path / "named", rule="defer")
        assert code == 1 and "the stale-map rule is defer" in text
        code, text, p = self._plan(history, monkeypatch, tmp_path / "night", rule="defer",
                                   also=())
        assert code == 0 and "this run is red" not in text and p["named"] == []

    def test_a_named_function_the_cap_left_out_is_red(self, history, monkeypatch, tmp_path):
        """Named three, capped at two: the third is not mutated, so no verdict on it."""
        named = self.NAMED + ["modules/net.py::Box.fill"]
        refreshed = {"functions": {k: [] for k in named}, "tiers": {}, "complete": True}
        code, text, p = self._plan(history, monkeypatch, tmp_path, also=named, cap=2,
                                   reach=refreshed)
        assert len(p["planned"]) == 2 and len(p["deferred"]) == 1, p["deferred"]
        left = next(iter(p["deferred"]))
        assert M.not_mutated(p) == [(left, "capped: the cap of 2 left it for a later run")]
        assert code == 0, "the plan has work: the report decides, below"

    def _report(self, tmp_path, monkeypatch, planned, named, results, mutmut_exit):
        cli = TestTheDebt._cli("nmas_mutation_cli_c1616")
        out = tmp_path / "out"
        out.mkdir(parents=True)
        (out / "plan.json").write_text(json.dumps({
            "base": "a" * 40, "head": "b" * 40, "planned": [list(f) for f in planned],
            "kept": {}, "hashes": {M.key(f): "h1" for f in planned}, "moved": {},
            "previous_debt_entries": 0, "named": [M.key(f) for f in named],
            "selection": {"how": {M.key(f): "measured" for f in planned},
                          "map": {"run": "1", "commit": "c" * 40, "date": "d", "unusable": ""}}}))
        (out / "run.json").write_text(json.dumps({"kinds": {}}))
        debt_file = tmp_path / "debt.json"
        debt_file.write_text(json.dumps({"functions": {}}))
        monkeypatch.setattr(cli.M, "DEBT_FILE", str(debt_file))
        text = "\n".join(f"    {m}: {s}" for m, s in {**CANARY_KILLED, **results}.items())
        monkeypatch.setattr(cli, "_mutmut", lambda *a: text if a[0] == "results" else "")

        class A:
            plan, summary = str(out / "plan.json"), str(tmp_path / "summary.md")
            state_out, budget = str(tmp_path / "next.json"), 120
        A.mutmut_exit = mutmut_exit
        code = cli.cmd_report(A())
        return code, (tmp_path / "summary.md").read_text()

    def test_planned_two_mutated_one_is_red_naming_the_one(self, tmp_path, monkeypatch, capsys):
        """The budget ran out (124) after probe's mutants, before other's first: other is
        never reached, the run red; the next run of the label continues it."""
        code, text = self._report(tmp_path, monkeypatch, [PROBE, OTHER], [PROBE, OTHER],
                                  {f"{PROBE_MUT}__mutmut_1": "killed"}, 124)
        assert code == 1
        assert "this run is red** (1 function(s) it was to mutate; 2 planned tonight)" in text
        assert (f"- `{M.key(OTHER)}`: never reached: the budget ran out before its first "
                "mutant") in text
        assert f"NOT MUTATED {M.key(OTHER)}" in capsys.readouterr().out

    def test_one_left_unfinished_and_one_with_no_mutant_are_each_named(self, tmp_path,
                                                                      monkeypatch):
        code, text = self._report(tmp_path, monkeypatch, [PROBE, OTHER], [PROBE, OTHER],
                                  {f"{PROBE_MUT}__mutmut_1": "killed",
                                   f"{PROBE_MUT}__mutmut_2": "not checked",
                                   f"{PROBE_MUT}__mutmut_3": "not checked"}, 124)
        assert code == 1 and (f"- `{M.key(PROBE)}`: unfinished: 2 of its mutants not checked "
                              "when the budget ran out") in text
        code, text = self._report(tmp_path / "e", monkeypatch, [PROBE], [PROBE], {}, 0)
        assert code == 1 and (f"- `{M.key(PROBE)}`: mutmut made no mutant of it, so nothing "
                              "in it was tested") in text

    def test_a_named_run_that_mutated_every_named_function_stands(self, tmp_path, monkeypatch):
        code, text = self._report(tmp_path, monkeypatch, [PROBE, OTHER], [PROBE],
                                  {f"{PROBE_MUT}__mutmut_1": "killed",
                                   f"{OTHER_MUT}__mutmut_1": "killed"}, 0)
        assert code == 0 and "this run is red" not in text

    def test_the_unnamed_nights_budget_leaves_work_in_the_record_and_stays_green(
            self, tmp_path, monkeypatch):
        code, text = self._report(tmp_path, monkeypatch, [PROBE, OTHER], [],
                                  {f"{PROBE_MUT}__mutmut_1": "killed"}, 124)
        assert code == 0 and "this run is red" not in text


# ── C1640: a stale map's refresh runs the tests that reach its modules ───────────────────────

class TestTheRefreshIsScoped:
    """C1640 (2026-10-24): run #41's refresh of three stale functions ran the whole suite,
    3,207 s of its 80 minutes. C2353 (the operator, 2026-11-18: "scope each refresh to one
    module's tests"): the fourteen campaign runs #93 to #106 refreshed 1,113 files, every file
    reaching any of 137 modules changed since an old map, or the whole suite, and overran. The
    refresh runs the test files the map's module index says reached the stale functions' own
    modules (any phase), those importing them (parsed) and those changed since the map; never
    the tests of the other modules changed since, nor the whole suite."""

    SOURCES = {"tests/test_toy.py": "from modules import toy\n",
               "tests/test_via_page.py": "import app\n",
               "tests/test_caller.py": "from modules.toy_caller import width\n",
               "tests/test_new.py": "def test_x():\n    pass\n",
               "tests/test_unrelated.py": "import json\n"}
    INDEX = {"modules/toy.py": ["tests/test_via_page.py"],      # a fixture's setup reached it
             "modules/toy_caller.py": ["tests/test_caller.py"],
             "modules/far.py": ["tests/test_unrelated.py"]}

    def test_the_files_that_reach_its_module_import_it_or_changed_and_no_other(self):
        got = M.refresh_scope(["modules/toy.py::span"], {"module_files": self.INDEX},
                              self.SOURCES, changed_tests=["tests/test_new.py",
                                                           "tests/fixtures/x.txt"],
                              changed_modules=["modules/toy.py", "modules/toy_caller.py"])
        assert got["files"] == ["tests/test_new.py", "tests/test_toy.py",
                                "tests/test_via_page.py"]
        assert "tests/test_unrelated.py" not in got["files"], "reaches only an unchanged module"
        assert "the 3 test file(s) of 5 that reach 1 module(s)" in got["why"]

    def test_a_changed_modules_tests_are_not_followed(self):
        """C2353: test_caller.py reached toy_caller.py, changed since the map, and nothing of
        toy.py by the index or by import: it is not refreshed, and the words say the changed
        modules' tests are not followed."""
        got = M.refresh_scope(["modules/toy.py::span"], {"module_files": self.INDEX},
                              self.SOURCES,
                              changed_modules=["modules/toy.py", "modules/toy_caller.py"])
        assert "tests/test_caller.py" not in got["files"], got["files"]
        assert "the tests of the 2 module(s) changed since are not followed" in got["why"]

    def test_a_function_the_map_lacks_falls_back_to_its_importers_and_changed_files(self):
        """A new module: the index names no file for it; its importers and the files changed
        since still run."""
        got = M.refresh_scope(["modules/toy.py::span"], {"module_files": {}}, self.SOURCES,
                              changed_tests=["tests/test_new.py"])
        assert got["files"] == ["tests/test_new.py", "tests/test_toy.py"]

    def test_no_index_or_no_usable_map_refreshes_its_importers_never_the_whole_suite(self):
        """C2353: five of the campaign's runs had no usable map and refreshed the whole suite
        (about 5,200 s each, measuring nothing usable). Now: the module's importers and the
        files changed since, never None (the whole suite)."""
        got = M.refresh_scope(["modules/toy.py::span"], {"module_files": None}, self.SOURCES,
                              changed_tests=["tests/test_new.py"])
        assert got["files"] == ["tests/test_new.py", "tests/test_toy.py"]
        assert "holds no module index" in got["why"]
        got = M.refresh_scope(["modules/toy.py::span"], {"module_files": self.INDEX},
                              self.SOURCES, unusable="no coverage drill-down was found")
        assert got["files"] == ["tests/test_toy.py"], "an unusable map's index is not read"
        assert "no coverage drill-down was found" in got["why"]

    def test_the_index_is_read_from_the_drilldown_and_absent_from_an_old_one(self, tmp_path):
        old = M.load_reach(_drilldown(str(tmp_path / "old"), {"modules/toy.py::span": []},
                                      {"tests/test_toy.py::test_a": "unit"}))
        assert old["module_files"] is None
        folder = _drilldown(str(tmp_path / "new"), {"modules/toy.py::span": []},
                            {"tests/test_toy.py::test_a": "unit"})
        path = os.path.join(folder, "coverage.json")
        rep = json.load(open(path, encoding="utf-8"))
        rep["modules"]["modules/toy.py"]["test_files"] = ["tests/test_via_page.py"]
        json.dump(rep, open(path, "w", encoding="utf-8"))
        assert M.load_reach(folder)["module_files"] == {
            "modules/toy.py": ["tests/test_via_page.py"]}

    def test_the_planted_case_scoped_finds_the_callers_test_and_runs_no_other(
            self, planted, monkeypatch, tmp_path):
        """The real refresh, scoped: the map of A indexes toy (test_toy) and nothing else; B
        changes span and its caller and adds the caller's test; a test file reaching nothing
        of either is not run (its marker never written), and the scoped reach is the whole
        suite's (the planted case above)."""
        root, a, b = planted
        marker = os.path.join(root, "unrelated-ran")
        with open(os.path.join(root, "tests", "test_unrelated.py"), "w",
                  encoding="utf-8") as fh:
            fh.write(f"def test_marks():\n    open({marker!r}, 'w').close()\n")
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        stale = ["modules/toy.py::span"]
        reach = {"functions": {}, "tiers": {"t": "unit"},
                 "module_files": {"modules/toy.py": ["tests/test_toy.py"],
                                  "modules/toy_caller.py": []}}
        fresh = M.reach_fresh([("modules/toy.py", "span")], {}, reach, a, b, root=root)
        assert fresh["changed_modules"] == ["modules/toy.py", "modules/toy_caller.py"]
        assert fresh["changed_tests"] == ["tests/test_toy_caller.py"]
        scope = M.refresh_scope(stale, reach, _toy_sources(root), fresh["changed_tests"],
                                fresh["changed_modules"])
        assert scope["files"] == ["tests/test_toy.py", "tests/test_toy_caller.py"]
        got = cli._refresh(stale, str(tmp_path / "out"), b, scope["files"])
        assert got["exit"] == 0 and got["files"] == 2 and got["reach"]["complete"], got
        assert got["reach"]["functions"] == {
            "modules/toy.py::span": ["tests/test_toy.py::test_never_negative",
                                     "tests/test_toy_caller.py::test_width"]}
        assert not os.path.exists(marker), "a file reaching neither module ran"

    def test_a_scope_of_no_file_runs_nothing_and_reaches_none(self, planted, tmp_path,
                                                              monkeypatch):
        """pytest given no path runs the whole suite: an empty scope runs nothing, each
        function reached by none (its mutants then survive, red)."""
        root, _a, b = planted
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        got = cli._refresh(["modules/toy.py::span"], str(tmp_path / "out"), b, [])
        assert got["reach"] == {"functions": {"modules/toy.py::span": []}, "tiers": {},
                                "complete": True}
        assert got["files"] == 0 and "nothing ran" in got["why"]
        assert not os.path.exists(os.path.join(str(tmp_path / "out"), "refresh.log"))


def _show(mutant, was, now):
    """A `mutmut show` diff of one changed line, in the shape of show-probe-12.txt."""
    return (f"# {mutant}: survived\n--- f.py\n+++ f.py\n@@ -1,1 +1,1 @@\n-    {was}\n"
            f"+    {now}\n")


class TestACarriedVerdictIsNotTonights:
    """C4355: mutation-nightly #121 (2026-11-22) listed 334 "new" open VERDICT survivors, and 69
    of console_ztp's 77 fail an existing test applied by hand. Its budget ended after 253 of
    3,664 mutants, and the report took the record's results, measured nights before at another
    commit (the functions entered the record at 6dc78592), as the night's own. A result carried
    from the record names where it was measured; a survivor carried and not run tonight is
    listed apart from the night's new ones (and still fails it); one whose function's tests
    changed since is measured again; and every survivor carried in runs first."""

    CP3 = "modules.nsot.console_session.x_check_plan__mutmut_3"
    MP2 = "modules.nsot.console_ztp.x__masked_program__mutmut_2"
    MP4 = "modules.nsot.console_ztp.x__masked_program__mutmut_4"

    def _report(self, tmp_path, monkeypatch, plan, ran, shows):
        """The real report step over *plan* (plan.json) with mutmut stood in: its results list
        every mutant of the planned functions, as mutmut lists a mutated file's, "not checked"
        but those *ran* tonight; run.json names no kinds, as night #121's did."""
        cli = _cli()
        out = tmp_path / "out"
        out.mkdir()
        (out / "plan.json").write_text(json.dumps(plan))
        (out / "run.json").write_text(json.dumps({"runs": []}))
        debt_file = tmp_path / "debt.json"
        debt_file.write_text(json.dumps({"functions": {}}))
        monkeypatch.setattr(cli.M, "DEBT_FILE", str(debt_file))
        every = {m: "not checked" for rec in plan["kept"].values() for m in rec["results"]}
        every.update(ran)
        text = "\n".join(f"    {m}: {s}" for m, s in {**CANARY_KILLED, **every}.items())
        monkeypatch.setattr(cli, "_mutmut", lambda *a: text if a[0] == "results"
                            else shows.get(a[1], ""))

        class A:
            summary = str(tmp_path / "summary.md")
            state_out, budget, mutmut_exit = str(tmp_path / "next.json"), 120, 124
        A.plan = str(out / "plan.json")
        code = cli.cmd_report(A())
        return (code, (tmp_path / "summary.md").read_text(),
                json.loads((out / "report.json").read_text()),
                json.loads((tmp_path / "next.json").read_text()))

    def test_night_121s_survivors_not_run_tonight_are_carried_never_new(self, tmp_path,
                                                                        monkeypatch):
        """Night #121's own plan for two of its kept functions (tests/fixtures/mutation/
        night-121-carried.json, cut from its plan.json): check_plan's survivor, re-run
        tonight, is new; _masked_program's two, not reached before the budget ended, are
        carried from the record, never counted new. The night reported all three as new. (Its
        artefacts do not say which mutants ran: the report did not record it, and now does;
        the test runs one of each.)"""
        night = json.loads(_fixture("night-121-carried.json"))
        assert night["report_new"] == [self.CP3, self.MP2, self.MP4], "what #121 said"
        shows = {m: _show(m, *lines) for m, lines in night["shows"].items()}
        code, text, report, state = self._report(tmp_path, monkeypatch, night,
                                                 {self.CP3: "survived"}, shows)
        new = text.split("### New open VERDICT survivors (")[1].split("###")[0]
        assert new.startswith("1)") and self.CP3 in new
        assert self.MP2 not in new and self.MP4 not in new, "carried verdicts are not tonight's"
        held = text.split("### Carried open VERDICT survivors (")[1].split("###")[0]
        assert held.startswith("2), not re-run tonight")
        for m in (self.MP2, self.MP4):
            assert (f"`{m}` (carried from an earlier night, at a commit the record did not "
                    "name; not re-run tonight)") in held
        assert "**0 known, 1 new**, 2 carried from an earlier night, not re-run tonight." in text
        assert "Scope: 1 mutant(s) ran tonight" in text
        assert report["ran_tonight"] == [self.CP3]
        assert report["carried_in"][self.MP2] == {"commit": "", "date": ""}, \
            "unknown, never guessed from the function's `since`"
        assert [s["mutant"] for s in report["verdict"]["new"]] == [self.CP3]
        assert code == 1, "a survivor measured tonight fails the night"
        rec = state["functions"]["modules/nsot/console_ztp.py::_masked_program"]
        assert rec["open"] == [self.MP2, self.MP4], "carried survivors stay open in the record"
        assert "measured" not in rec, "no commit is invented for a record that named none"
        cp = state["functions"]["modules/nsot/console_session.py::check_plan"]
        assert list(cp["measured"]) == [night["head"]]
        assert cp["measured"][night["head"]]["mutants"] == [self.CP3]

    def test_a_carried_open_survivor_alone_still_fails_the_night(self, tmp_path, monkeypatch):
        """Night #121's plan with nothing reached: no new survivor, and red on the carried
        ones (their function's text and its tests are as they were when they survived)."""
        night = json.loads(_fixture("night-121-carried.json"))
        shows = {m: _show(m, *lines) for m, lines in night["shows"].items()}
        code, text, report, _state = self._report(tmp_path, monkeypatch, night, {}, shows)
        assert "### New open VERDICT survivors (0)" in text
        assert "or was carried from an earlier night (below)" in text
        assert "### Carried open VERDICT survivors (3)" in text
        assert code == 1

    def test_a_result_measured_one_night_is_carried_with_its_commit_and_day_the_next(self):
        k = M.key(PROBE)
        m1, m2, m3 = (f"{PROBE_MUT}__mutmut_{n}" for n in (12, 2, 3))
        first = {"head": "c" * 40, "planned": [list(PROBE)], "kept": {}, "since": {k: "c" * 40}}
        results = {m1: "survived", m2: "killed", m3: "not checked"}
        carried, measured = M.night_provenance(first, results, {m1, m2}, "2026-11-21")
        at_c = {"commit": "c" * 40, "date": "2026-11-21"}
        assert carried == {} and measured == {m1: at_c, m2: at_c}
        state = M.next_state("c" * 40, [PROBE], results, [m1], {k: "h1"}, measured=measured)
        rec = state["functions"][k]
        assert rec["measured"] == {"c" * 40: {"date": "2026-11-21", "mutants": [m1, m2]}}
        assert M.provenance(rec) == measured
        # The next night: m3 runs and is killed; the budget ends before m1 is run again.
        second = {"head": "d" * 40, "planned": [list(PROBE)], "kept": {k: rec},
                  "since": {k: "c" * 40}}
        merged = M.merge(rec["results"], {m1: "not checked", m3: "killed"})
        carried, measured = M.night_provenance(second, merged, {m3}, "2026-11-22")
        assert carried == {m1: at_c, m2: at_c}
        assert measured == {m1: at_c, m2: at_c, m3: {"commit": "d" * 40, "date": "2026-11-22"}}
        shows = {m1: _fixture("show-probe-12.txt")}
        v = M.verdict(merged, shows, [], carried=carried)
        assert v["new"] == [] and [s["mutant"] for s in v["carried"]] == [m1]
        assert v["functions"][PROBE_FN]["carried"] == 1
        text = M.summary("a" * 40, "d" * 40, [PROBE], v, [], 120)
        assert (f"- `{m1}` (carried from {'c' * 9}, 2026-11-21; not re-run tonight): "
                "`if response and response > 0:` → `if response or response > 0:`") in text
        # The table still counts it among the function's open VERDICT survivors.
        assert f"| `{PROBE_FN}` | 3 | 2 | 1 | 0 | 0 | 0 | 66.7% | 66.7% |" in text
        # Measured tonight, the same survivor is new, as ever.
        again = M.verdict(merged, shows, [], carried={m2: at_c})
        assert [s["mutant"] for s in again["new"]] == [m1] and again["carried"] == []

    def test_a_carried_survivor_whose_tests_changed_is_tagged_its_status_kept(self):
        """Tagged to be measured again, and run first: a survivor whose function's tests
        changed since its commit, one whose commit the record does not name, one git cannot
        compare. Never tagged: one whose tests did not change, a kill, a listed equivalent (not
        open) and known debt at its listed text (not among tonight's names: the operator,
        2026-10-14). No status changes."""
        k = M.key(PROBE)
        m = {n: f"{PROBE_MUT}__mutmut_{n}" for n in range(1, 9)}
        b, c, e = ("b" * 40, "c" * 40, "e" * 40)
        results = {m[1]: "survived", m[2]: "survived", m[3]: "killed", m[4]: "no tests",
                   m[5]: "survived", m[6]: "not checked", m[7]: "survived", m[8]: "survived"}
        rec = {"hash": "h1", "since": c, "results": dict(results),
               # m8 is a listed equivalent: survived, never open.
               "open": [m[1], m[2], m[4], m[5], m[7]],
               "measured": {b: {"date": "2026-11-20", "mutants": [m[1], m[3], m[7], m[8]]},
                            c: {"date": "2026-11-21", "mutants": [m[2]]},
                            e: {"date": "2026-11-21", "mutants": [m[5]]}}}
        # m7 is known debt at its listed text: not among tonight's names.
        names = [m[1], m[2], m[4], m[5], m[6]]
        p = {"planned": [list(PROBE)], "kept": {k: rec}, "since": {k: c},
             "names": {k: list(names)}}
        changed = {b: {"tests/test_reach.py", "tests/test_elsewhere.py"},  # its reach changed
                   c: {"tests/test_elsewhere.py"}}                         # only another file
        M.tag_changed_tests(p, {k: ["tests/test_reach.py"]}, changed.get)  # e: git cannot say
        assert p["kept"][k]["results"] == results, "a status is never overwritten"
        assert p["kept"][k]["open"] == [m[1], m[2], m[4], m[5], m[7]]
        assert p["names"][k] == names
        assert p["tests_changed"] == {k: [
            {"mutant": m[1], "since": b, "files": ["tests/test_reach.py"]},
            {"mutant": m[4], "since": "", "files": []},
            {"mutant": m[5], "since": e, "files": []}]}
        assert M.first_mutants(p) == [m[1], m[4], m[5]], "only those to be measured again"
        text = "\n".join(M.tests_changed_lines(p, {m[1]}))
        assert "Carried survivors to be measured again (3 in 1 function(s))" in text
        assert (f"`{k}`: 3 survivor(s), measured at {'b' * 9}, {'e' * 9}, 1 at a commit the "
                "record did not name; changed since: `tests/test_reach.py`; 1 ran tonight, "
                "2 not reached") in text

    def test_c4360_a_change_in_a_test_helper_or_a_callee_tags_the_survivor(self, tmp_path):
        """C4360: the reach a carried survivor is checked against holds the modules under
        tests/ its test files import, to a fixed point, and the modules under modules/ and
        routes/ the function's own module imports; a change in either tags it, a change
        elsewhere does not."""
        files = {
            "tests/test_reach.py": "from tests import helper_a\n",
            "tests/helper_a.py": "import tests.helper_b\nimport json\n",
            "tests/helper_b.py": "X = 1\n",
            "tests/unused.py": "Y = 1\n",
            "modules/m.py": "import os\nfrom modules import callee\n",
            "modules/callee.py": "Z = 1\n",
            "modules/other.py": "W = 1\n"}
        for rel, text in files.items():
            (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / rel).write_text(text)
        k = "modules/m.py::f"
        reach = M.with_what_they_import({k: ["tests/test_reach.py"]}, str(tmp_path))
        assert reach == {k: ["modules/callee.py", "tests/helper_a.py", "tests/helper_b.py",
                             "tests/test_reach.py"]}
        assert M.CHANGED_SINCE_DIRS == ("tests", "modules", "routes")
        b, c, d = "b" * 40, "c" * 40, "d" * 40
        got = {}
        for commit, changed in ((b, {"tests/helper_b.py"}), (c, {"modules/callee.py"}),
                                (d, {"modules/other.py", "tests/unused.py"})):
            mut = "modules.m.f__mutmut_1"
            rec = {"hash": "h", "since": commit, "results": {mut: "survived"}, "open": [mut],
                   "measured": {commit: {"date": "2026-12-20", "mutants": [mut]}}}
            p = {"planned": [["modules/m.py", "f"]], "kept": {k: rec}, "since": {k: commit},
                 "names": {k: [mut]}}
            M.tag_changed_tests(p, reach, {commit: changed}.get)
            got[commit] = [t["files"] for t in p["tests_changed"].get(k, [])]
        assert got == {b: [["tests/helper_b.py"]], c: [["modules/callee.py"]], d: []}

    def test_a_tagged_survivor_the_budget_does_not_reach_stays_red_and_first_the_next_night(
            self):
        """The budget's end never takes a survivor off the red: tagged and not run, it is a
        carried survivor saying its tests changed, the night fails, the record keeps it open
        at its old measurement, and the next night tags it and runs it first again."""
        k = M.key(PROBE)
        m12, m1 = f"{PROBE_MUT}__mutmut_12", f"{PROBE_MUT}__mutmut_1"
        b = "b" * 40
        rec = {"hash": "h1", "since": b, "results": {m12: "survived", m1: "not checked"},
               "open": [m12], "measured": {b: {"date": "2026-11-20", "mutants": [m12]}}}
        p = {"head": "d" * 40, "planned": [list(PROBE)], "kept": {k: rec},
             "since": {k: b}, "names": {k: [m1, m12]}}
        changed = {b: {"tests/test_reach.py"}}
        M.tag_changed_tests(p, {k: ["tests/test_reach.py"]}, changed.get)
        assert M.first_mutants(p) == [m12]
        merged = M.merge(rec["results"], {m12: "not checked", m1: "killed"})
        carried, measured = M.night_provenance(p, merged, {m1}, "2026-11-22")
        assert carried.get(m12) == {"commit": b, "date": "2026-11-20", "retest": {
            "since": b, "files": ["tests/test_reach.py"]}}
        assert measured[m12] == {"commit": b, "date": "2026-11-20"}, "its measurement kept"
        v = M.verdict(merged, {m12: _fixture("show-probe-12.txt")}, [], carried=carried)
        assert v["new"] == [] and [s["mutant"] for s in v["carried"]] == [m12]
        text = M.summary("a" * 40, "d" * 40, [PROBE], v, [], 120)
        assert (f"- `{m12}` (carried from {'b' * 9}, 2026-11-20; its tests changed since "
                "(tests/test_reach.py); not re-run tonight)") in text
        assert M.debt_candidates(v) == [], "not known to be open until it is measured again"
        state = M.next_state("d" * 40, [PROBE], merged, [m12], {k: "h1"},
                             measured=measured, since={k: b})
        nxt = state["functions"][k]
        assert nxt["results"][m12] == "survived" and nxt["open"] == [m12]
        # The next night: the same record, the same change since b: first again.
        p2 = {"head": "e" * 40, "planned": [list(PROBE)], "kept": {k: nxt},
              "since": {k: b}, "names": {k: [m12]}}
        M.tag_changed_tests(p2, {k: ["tests/test_reach.py"]}, changed.get)
        assert M.first_mutants(p2) == [m12]

    def test_debt_add_takes_a_carried_survivor_whose_verdict_stands(self):
        """A carried survivor measured at a known commit, its tests unchanged since, is one
        `debt add` may list; one to be measured again (its tests changed, its commit unknown)
        is not."""
        at = {"commit": "b" * 40, "date": "2026-11-20"}
        v = {"new": [{"mutant": "n"}],
             "carried": [{"mutant": "stands", "carried": at},
                         {"mutant": "changed", "carried": dict(at, retest={
                             "since": "b" * 40, "files": ["tests/test_reach.py"]})},
                         {"mutant": "unknown", "carried": {"commit": "", "date": "",
                                                           "retest": {"since": "",
                                                                      "files": []}}}]}
        assert [s["mutant"] for s in M.debt_candidates(v)] == ["n", "stands"]

    def test_the_plan_tags_a_survivor_whose_tests_changed_or_whose_commit_is_unknown(
            self, history, monkeypatch, tmp_path):
        """Through the real plan step over a real history: the record's survivor measured
        before tonight's test files were committed is tagged, one measured at head is not, a
        kill is not, and one the record names no commit for is tagged though its function's
        `since` is head (never read as where it was measured); no status changes."""
        root, two = history
        one = M.git("rev-parse", f"{two}~1", root=root).strip()

        def git(*args):
            subprocess.run(["git", "-C", root, "-c", "user.name=t",
                            "-c", "user.email=t@example.invalid", *args], check=True,
                           capture_output=True)
        for rel, text in TestMeasuredReach.SOURCES.items():
            with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
                fh.write(text)
        git("add", "-A")
        git("commit", "-qm", "three: the tests")
        three = M.git("rev-parse", "HEAD", root=root).strip()
        k = "modules/net.py::untouched"
        m = {n: f"modules.net.x_untouched__mutmut_{n}" for n in range(1, 6)}
        results = {m[1]: "survived", m[2]: "survived", m[3]: "killed", m[4]: "not checked",
                   m[5]: "survived"}
        state = tmp_path / "state.json"
        state.write_text(json.dumps({"commit": three, "functions": {k: {
            "hash": M.function_hash(V2, "untouched"), "since": three,
            "results": results, "open": [m[1], m[2], m[5]],
            "measured": {two: {"date": "2026-11-20", "mutants": [m[1], m[3]]},
                         three: {"date": "2026-11-21", "mutants": [m[2]]}}}}}))
        cli = _cli()
        monkeypatch.setattr(cli.M, "ROOT", root)
        monkeypatch.setattr(cli.M, "plan", lambda state, h, also=(), debt=None, cap=None: M.plan(
            state, h, root=root, also=also, debt=debt, cap=cap))
        monkeypatch.setattr(cli.M, "load_debt", lambda path=None: {"functions": {}})
        monkeypatch.setattr(cli, "_collected", lambda files: set())
        drill = _drilldown(str(tmp_path / "d"), TestMeasuredReach.REACH, TestMeasuredReach.TIERS)
        out = tmp_path / "out"
        assert cli.main(["plan", "--state", str(state), "--head", three, "--out", str(out),
                         "--reach", drill, "--reach-commit", one]) == 0
        p = json.loads((out / "plan.json").read_text())
        assert p["tests_changed"] == {k: [
            {"mutant": m[1], "since": two, "files": [
                "tests/test_net.py", "tests/test_net_cli.py", "tests/test_other.py"]},
            {"mutant": m[5], "since": "", "files": []}]}
        assert p["kept"][k]["results"] == results, "no status changes"
        assert p["first"] == [m[1], m[5]]
        assert (out / "patterns.txt").read_text().split() == [m[1], m[2], m[4], m[5]]

    def test_the_carried_survivors_run_first_in_a_run_of_their_own(self, tmp_path, monkeypatch):
        """mutmut runs one run's mutants by their tests' measured time, whatever order they are
        named in (mutmut 3.8.0's `_run`), so the survivors to be measured again are a run of
        their own, before the rest, a MESSAGE one left to the rest (it never fails the night);
        and the night's kinds are saved before either, so a budget that ends mid-run leaves
        them for the report (night #121's run.json held none)."""
        cli = _cli()
        root, out = tmp_path / "root", tmp_path / "out"
        for d in (root / "modules", root / "mutants" / "modules", root / "tests", out):
            d.mkdir(parents=True)
        for rel in ("modules/toy.py", "mutants/modules/toy.py"):
            (root / rel).write_text("def f(x):\n    return x\n")
        shutil.copy(os.path.join(ROOT, M.CANARY_FILE), root / "tests")
        stats = root / "mutants" / "mutmut-stats.json"
        stats.write_text("{}")
        k, m = "modules/toy.py::f", {n: f"modules.toy.x_f__mutmut_{n}" for n in range(1, 5)}
        (out / "plan.json").write_text(json.dumps({
            "planned": [["modules/toy.py", "f"]], "tests": [],
            "names": {k: [m[1], m[2], m[3]]}, "first": [m[1], m[3]]}))
        monkeypatch.setattr(cli.M, "ROOT", str(root))
        monkeypatch.setattr(cli, "STATS", str(stats))
        monkeypatch.setattr(cli.M, "fresh_workspace", lambda root=None: False)
        monkeypatch.setattr(cli.M, "load_tier_records", lambda d: {})
        monkeypatch.setattr(cli.M, "classify_file", lambda mutated, source: {
            "x_f__mutmut_1": "verdict", "x_f__mutmut_2": "verdict", "x_f__mutmut_3": "message",
            "x_f__mutmut_4": "logging"})
        canary = "\n".join(f"    {n}: {s}" for n, s in CANARY_KILLED.items())
        monkeypatch.setattr(cli, "_mutmut", lambda *a: canary)
        runs, saved = [], []

        def fake_run(names, log, env=None):
            runs.append(list(names))
            if set(names) <= set(m.values()):
                saved.append(json.loads((out / "run.json").read_text()))
            return cli.M.FINISHED
        monkeypatch.setattr(cli, "_mutmut_run", fake_run)

        class A:
            pass
        A.out = str(out)
        assert cli.cmd_run(A()) == 0
        night = [r for r in runs if set(r) <= set(m.values())]
        assert night == [[m[1]], [m[2], m[3]]], \
            "the VERDICT survivor to be measured again first, then the rest, the MESSAGE one too"
        assert (saved[0].get("kinds") or {}).get(m[3]) == "message" \
            and saved[0].get("first") == [m[1]], \
            "the kinds are on disk before the night's first mutant"
        record = json.loads((out / "run.json").read_text())
        assert [r["run"] for r in record["runs"]][-2:] == [
            "the night: the carried survivors to be measured again, first", "the night"]
