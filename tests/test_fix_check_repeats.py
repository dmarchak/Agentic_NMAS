"""C4387 (the operator's walk of 2026-11-29, step 8): on Fixes › "BPDU guard recovery (any
port)", Checks before drew check 5 the same as check 3, "The switch does not recover the cause
itself". Stored twice, not drawn twice: the fix (written on New fix… 2026-11-27) holds the
check once with the built-in's read (`show errdisable recovery`) and once with an old saved
script's (`show running-config | include errdisable recovery`), both running
`errdisable.not_recovering_itself`; the editor offered both, deduplicating by the item's digest.

Each test holds one purpose: the stored repeat is collapsed to its first copy as a new version,
Mercury's, an Automatic fix held Manual only until that version has a verified run, recorded once
by the store's write path; a fix with no repeat is untouched; the editor offers each check once,
the built-in's copy before a saved one's; a save of both copies keeps one. Of the host's four
stored fixes (read 2026-11-29 19:1x UTC), only that one repeats a check.
"""
import copy

import pytest

from modules.nsot import saved_plans as S
from tests.test_saved_plans import NET, WHO, script, store  # noqa: F401

OLD_READ = "show running-config | include errdisable recovery"


def _repeat(item: dict) -> dict:
    return dict(item, read=OLD_READ)


def _plant_repeat(key: str) -> dict:
    """The stored fix *key* with its recovery check repeated last under the old saved script's
    read, as the host's any-port fix holds it; written past every writer (as an old store is)."""
    from modules.filestore import read_json_for_write, write_atomic
    import json

    path = S._path()
    doc = read_json_for_write(path, empty={"plans": {}})
    e = doc["plans"][key]
    pre = e["template"]["preconditions"]
    (recovery,) = [i for i in pre if i.get("expect") == "errdisable.not_recovering_itself"]
    e["template"]["preconditions"] = pre + [_repeat(recovery)]
    write_atomic(path, json.dumps(doc, indent=1))
    return recovery


def _raw(key: str) -> dict:
    import json
    with open(S._path(), encoding="utf-8") as fh:
        return json.load(fh)["plans"][key]


class TestTheStoredRepeat:
    def test_a_read_changes_nothing(self, store):
        """The review of 2026-11-29 (M1): a version made at read time slid its time on every
        read; only the store's write collapses a repeat."""
        e = script(store)
        _plant_repeat(e["key"])
        before = copy.deepcopy(_raw(e["key"]))
        got = S.read()["plans"][e["key"]]
        assert got["template"] == before["template"] and "versions" not in got
        assert S.how_of(got) == "automatic"

    def test_the_write_makes_it_one_check_a_new_version_held_manual(self, store):
        e = script(store)
        recovery = _plant_repeat(e["key"])
        n = len(_raw(e["key"])["template"]["preconditions"])
        S._update(lambda doc: None)
        got = _raw(e["key"])
        pre = got["template"]["preconditions"]
        assert len(pre) == n - 1 and pre.count(recovery) == 1, pre
        assert all(i.get("read") != OLD_READ for i in pre)
        assert S.versions(got)[-1]["version"] == 2 and S.versions(got)[-1]["by"] == S.REPEATS_BY
        assert got["mode"] == S.MANUAL and got["held_manual"]["version"] == 2
        assert got["held_manual"]["at"] == S.versions(got)[-1]["at"], "one time, the write's"
        assert S.how_of(got) == "manual"

    def test_a_fix_held_already_waits_for_the_new_versions_run(self, store):
        """The review's M2: one version step for an edit and the collapse alike."""
        e = script(store)
        S._update(lambda doc: doc["plans"][e["key"]].update(
            mode=S.MANUAL, held_manual={"from": "auto", "version": 1, "at": "2026-11-01T00:00:00Z"}))
        _plant_repeat(e["key"])
        S._update(lambda doc: None)
        got = _raw(e["key"])
        assert got["held_manual"]["version"] == S.versions(got)[-1]["version"] == 2, got

    def test_the_stores_write_keeps_it_and_records_it_once(self, store):
        e = script(store)
        _plant_repeat(e["key"])
        S.lower(e["key"], to="dry_run", network=NET, **WHO)
        raw = _raw(e["key"])
        assert [i.get("read") for i in raw["template"]["preconditions"]].count(OLD_READ) == 0
        made = [c for c in raw["changes"] if c["by"] == S.REPEATS_BY]
        assert len(made) == 1 and "1 repeated check removed" in made[0]["words"], made
        S.lower(e["key"], to=S.MANUAL, network=NET, **WHO)
        assert len([c for c in _raw(e["key"])["changes"] if c["by"] == S.REPEATS_BY]) == 1

    def test_a_change_refused_because_of_it_keeps_the_collapse(self, store):
        """The second review's MEDIUM-1: Set Manual only on the Automatic fix holding a repeat
        is refused (the collapse already holds it Manual only), and the collapse is kept, so the
        page shows Manual only and the press is never refused again for the same reason."""
        e = script(store)
        _plant_repeat(e["key"])
        with pytest.raises(S.Refused) as got:
            S.lower(e["key"], to=S.MANUAL, network=NET, **WHO)
        assert "Manual only already" in str(got.value)
        raw = _raw(e["key"])
        assert raw["mode"] == S.MANUAL and S.versions(raw)[-1]["version"] == 2, raw
        assert S.how_of(S.read()["plans"][e["key"]]) == "manual"

    def test_a_save_carrying_a_repeat_is_collapsed_in_its_own_write(self, store):
        e = script(store)
        doc = copy.deepcopy(_raw(e["key"])["template"])
        (recovery,) = [i for i in doc["preconditions"]
                       if i.get("expect") == "errdisable.not_recovering_itself"]
        doc["preconditions"].append(_repeat(recovery))
        S._update(lambda d: d["plans"][e["key"]].update(template=doc))
        got = _raw(e["key"])["template"]["preconditions"]
        assert [i.get("read") for i in got].count(OLD_READ) == 0, got

    def test_a_malformed_entry_never_breaks_a_write(self, store):
        """The second review's LOW-3: a stored version with no number is left as it is, said,
        and every other write still lands."""
        import json

        from modules.filestore import write_atomic
        e = script(store)
        _plant_repeat(e["key"])
        # Another fix, well formed, beside a malformed one holding a repeat.
        good = dict(_raw(e["key"]), key="fix-another", name="Another fix")
        doc = {"plans": {"fix-another": good,
                         e["key"]: dict(_raw(e["key"]), versions=[{"template": {}}])}}
        write_atomic(S._path(), json.dumps(doc, indent=1))
        S._update(lambda d: d["plans"]["fix-another"].update(words="a write that lands"))
        assert _raw("fix-another")["words"] == "a write that lands"
        assert [i.get("read") for i in _raw(e["key"])["template"]["preconditions"]].count(
            OLD_READ) == 1, "the malformed entry's repeat is left as it is"

    def test_in_verify_another_read_is_another_check(self):
        """The second review's LOW-5: verify judges the item's own read when its answer holds
        the table, so there two reads are two checks."""
        a = {"name": "N", "read": "show errdisable recovery",
             "expect": "errdisable.not_recovering_itself"}
        b = dict(a, read="show errdisable recovery | include Timer")
        assert S.unrepeated([a, b], "verify") == [a, b]
        assert S.unrepeated([a, b], "preconditions") == [a]

    def test_a_fix_with_no_repeat_is_untouched(self, store):
        e = script(store)
        before = copy.deepcopy(_raw(e["key"]))
        S.lower(e["key"], to="dry_run", network=NET, **WHO)
        raw = _raw(e["key"])
        assert raw["template"] == before["template"] and "versions" not in raw

    def test_unrepeated_keeps_the_first_copy_in_order(self):
        a = {"name": "A", "expect": "x.a", "read": "show a"}
        b = {"name": "B", "expect": "x.b"}
        assert S.unrepeated([a, b, dict(a), b]) == [a, b]

    @pytest.mark.parametrize("first, second", [
        # The review of 2026-11-29 (H1): each pair is two checks, never merged.
        ({"name": "The port is listed", "read": "show interfaces status err-disabled",
          "expect": "errdisable.port_listed"},
         {"name": "The port is listed", "read": "show interfaces status",
          "expect": "errdisable.port_listed"}),
        ({"name": "Neighbour up", "read": "show cdp neighbors", "expect_line": "sw1 {any}"},
         {"name": "Neighbour up", "read": "show cdp neighbors", "expect_line": "sw2 {any}"}),
        ({"name": "Connected", "read": "show interfaces status",
          "expect": "errdisable.port_connected", "within": 30},
         {"name": "Connected", "read": "show interfaces status",
          "expect": "errdisable.port_connected", "after": 30}),
        ({"name": "A", "expect": "x.a", "read": "show a"},
         {"name": "A", "expect": "x.other", "read": "show a"}),
    ])
    def test_checks_that_differ_in_anything_they_use_are_both_kept(self, first, second):
        assert S.unrepeated([first, second]) == [first, second]

    def test_only_a_check_that_reads_for_itself_ignores_the_items_read(self):
        a = {"name": "N", "read": "show errdisable recovery",
             "expect": "errdisable.not_recovering_itself"}
        assert S.unrepeated([a, dict(a, read=OLD_READ)]) == [a]
        assert set(S.READ_IGNORED) == {"errdisable.not_recovering_itself"}


class TestTheEditor:
    def test_it_offers_each_check_once_the_builtins_copy_first(self, store, monkeypatch):
        """A saved script holding the old read beside the built-in's: one choice, the
        built-in's read."""
        from modules import fix_editor
        e = script(store)
        _plant_repeat(e["key"])
        names = [c["name"] for c in fix_editor.checks()["pre"]]
        assert names.count("The switch does not recover the cause itself") == 1, names
        (c,) = [c for c in fix_editor.checks()["pre"]
                if c["name"] == "The switch does not recover the cause itself"]
        assert c["read"] == "show errdisable recovery", c
