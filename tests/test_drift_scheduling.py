"""Drift scheduling state: per list, merged, and legible.

The cause of "Disabled" on the deployed instance was a **setting**, not a
defect: it was switched off on 2026-08-30, three minutes after a run that
flagged all nine devices, during Lab 1 -- when goldens were saved ad hoc and
the comparison ran against stale files. Noise then, and switching it off was
right.

What the three defects here did was make that decision unrecoverable. The
state file was the only record the checker had ever been on; it recorded
nothing about who switched it off or when; it was installation-wide while
everything it governs is per list; and the scheduler's own save would have
dropped the flag had it ever run while disabled. Six months later the reason
had been fixed for weeks with nothing anywhere to prompt a re-evaluation.

**That is what a silenced check looks like.** The fix is not to refuse to
silence checks -- it is to make the silence say when it started, who started
it, and what the last thing it saw was.
"""

from tests.conftest import active_list
import json
import os

import pytest


@pytest.fixture
def lists(tmp_path, monkeypatch):
    """Two lists, so 'per list' is testable rather than assumed."""
    from modules import drift_check

    for name in ("alpha", "beta", "Default"):
        (tmp_path / name).mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir",
                        lambda name: str(tmp_path / name))
    monkeypatch.setattr("modules.config.get_current_list_name", lambda: "alpha")
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    return {"root": tmp_path, "module": drift_check}


class TestStateIsPerList:
    """One switch governing several networks tells you nothing about the one
    you are looking at."""

    def test_disabling_one_list_does_not_disable_the_other(self, lists):
        d = lists["module"]
        d.set_disabled(True, list_name=active_list())
        assert d._is_disabled(active_list()) is True
        assert bool(d._load_state("beta").get("disabled")) is False

    def test_the_file_lands_in_the_list_directory(self, lists):
        d = lists["module"]
        d.set_disabled(True, list_name=active_list())
        assert os.path.exists(lists["root"] / "alpha" / "drift_state.json")
        assert not os.path.exists(lists["root"] / "beta" / "drift_state.json")

    def test_each_list_keeps_its_own_last_run(self, lists):
        d = lists["module"]
        d._save_state({"last_result": {"summary": "alpha ran"}}, "alpha")
        d._save_state({"last_result": {"summary": "beta ran"}}, "beta")
        assert d._load_state("alpha")["last_result"]["summary"] == "alpha ran"
        assert d._load_state("beta")["last_result"]["summary"] == "beta ran"


class TestTheOldFileIsAdoptedNotDiscarded:
    """It is the only record that drift was ever switched on, and it is Default's: the network
    that held it (C487: every network adopted it, so a new one was born holding Default's run).
    """

    def test_the_installation_wide_state_is_adopted(self, lists):
        d = lists["module"]
        (lists["root"] / "drift_state.json").write_text(json.dumps({
            "disabled": True,
            "last_result": {"summary": "drift on all nine"}}), encoding="utf-8")
        state = d._load_state("Default")
        assert state["disabled"] is True
        assert state["last_result"]["summary"] == "drift on all nine"

    def test_the_old_file_is_left_in_place(self, lists):
        d = lists["module"]
        legacy = lists["root"] / "drift_state.json"
        legacy.write_text(json.dumps({"disabled": True}), encoding="utf-8")
        d._load_state("Default")
        assert legacy.exists(), "copied, not moved"

    def test_adoption_records_where_it_came_from(self, lists):
        d = lists["module"]
        (lists["root"] / "drift_state.json").write_text(
            json.dumps({"disabled": True}), encoding="utf-8")
        assert "migrated_from" in d._load_state("Default")

    def test_adopting_does_not_recurse(self, lists):
        """`_save_state` merges by loading, and loading is what adopts."""
        d = lists["module"]
        (lists["root"] / "drift_state.json").write_text(
            json.dumps({"disabled": True}), encoding="utf-8")
        assert d._load_state("Default")["disabled"] is True   # no RecursionError


class TestSavingMergesRatherThanReplaces:

    def test_a_completed_run_does_not_drop_the_disabled_flag(self, lists):
        """The scheduler's `finally` handed `json.dump` a fresh three-key dict.

        Unreachable while disabled, so it never fired -- but a switch a
        completed run can silently flip is one bug away from switching itself
        back on, with no record either way.
        """
        d = lists["module"]
        d.set_disabled(True, list_name=active_list())
        d._save_state({"last_check_ts": 123.0, "last_result": {"summary": "x"}}, active_list())
        assert d._is_disabled(active_list()) is True

    def test_unrelated_keys_survive(self, lists):
        d = lists["module"]
        d._save_state({"something_a_later_version_added": 1}, active_list())
        d._save_state({"last_check_ts": 5.0}, active_list())
        assert d._load_state(active_list())["something_a_later_version_added"] == 1


class TestSilenceSaysWhenAndWhoAndWhat:

    def test_disabling_records_the_time(self, lists):
        d = lists["module"]
        d.set_disabled(True, list_name=active_list())
        assert d._load_state(active_list())["disabled_at"]

    def test_disabling_records_the_actor(self, lists):
        d = lists["module"]
        d.set_disabled(True, actor="operator@example.com", list_name=active_list())
        assert d._load_state(active_list())["disabled_by"] == "operator@example.com"

    def test_re_enabling_clears_the_note(self, lists):
        d = lists["module"]
        d.set_disabled(True, actor="someone", list_name=active_list())
        d.set_disabled(False, list_name=active_list())
        state = d._load_state(active_list())
        assert state["disabled"] is False
        assert state["disabled_at"] is None

    def test_the_last_run_survives_being_switched_off(self, lists):
        """What was silenced must stay visible, or nothing prompts a
        re-evaluation when the reason stops holding."""
        d = lists["module"]
        d._save_state({"last_result": {"summary": "drift on all nine"}}, active_list())
        d.set_disabled(True, list_name=active_list())
        assert d._load_state(active_list())["last_result"]["summary"] == "drift on all nine"


class TestStatusDistinguishesOffFromIdle:
    """A scheduler that is alive and waiting looked exactly like one switched
    off: both showed a null `next_at` and nothing else."""

    def test_disabled_says_disabled(self, lists):
        d = lists["module"]
        d.set_disabled(True, list_name=active_list())
        assert d.DriftChecker().status(active_list())["state"] == "disabled"

    def test_enabled_and_waiting_says_idle(self, lists):
        d = lists["module"]
        d.set_disabled(False, list_name=active_list())
        assert d.DriftChecker().status(active_list())["state"] == "idle"

    def test_the_status_names_the_list_it_describes(self, lists):
        d = lists["module"]
        assert d.DriftChecker().status(active_list())["list"] == "alpha"

    def test_the_status_carries_the_disabling_note(self, lists):
        d = lists["module"]
        d.set_disabled(True, actor="operator@example.com", list_name=active_list())
        s = d.DriftChecker().status(active_list())
        assert s["disabled_by"] == "operator@example.com"
        assert s["disabled_at"]


class TestTheFileRecordsAndMemoryDecides:
    """An operator set `next_ts` in the state file and waited. Nothing fired.

    The file holds three things read at three different times, and nothing
    said so:

    * `disabled` is **live** -- re-read on every pass of the loop;
    * `last_check_ts` is read **once**, at construction, to rebuild the
      schedule across a restart;
    * `next_ts` was **read nowhere at all**.

    Editing the first works within a minute. Editing the third does nothing,
    for ever. Same file, no indication, and the key was written by the
    scheduler after every run -- which is what made it look authoritative.

    The schedule lives in `DriftChecker.next_ts(<network>)`, one per network (C491), set by construction,
    by a completed run, by `trigger()`, by re-enabling, or by an interval
    change. That is the whole list.
    """

    def test_the_stored_next_ts_is_not_read(self, lists):
        """The headline: the operator's edit was a no-op."""
        import time

        d = lists["module"]
        d._save_state({"last_check_ts": time.time() - 10_000,
                       "next_ts": time.time()}, active_list())
        checker = d.DriftChecker()
        # Built from last_check_ts + interval, not from the stored next_ts.
        assert abs(checker.next_ts("alpha")
                   - (d._load_state(active_list())["last_check_ts"] + d._get_interval())) < 1

    def test_the_scheduler_stops_writing_it(self, lists):
        """A key nothing reads must not be written, or the next operator
        reaches the same wrong conclusion from the same evidence.

        Asserted on the KEY, not on the text `next_ts`, which appears three
        times in this method as `self._next`. The first version of this
        test looked for `'"next_ts"'` with double quotes -- `ast.unparse`
        emits single ones, so it could not fail. Sixth can't-fail control of
        this project, and the second in a test written about a key that was
        never read.
        """
        import ast

        d = lists["module"]
        tree = ast.parse(__import__("textwrap").dedent(
            __import__("inspect").getsource(d.DriftChecker.record)))
        keys = [k.value for node in ast.walk(tree)
                if isinstance(node, ast.Dict)
                for k in node.keys
                if isinstance(k, ast.Constant)]
        assert "next_ts" not in keys, keys

    def test_last_check_ts_IS_read_at_construction(self, lists):
        """The contrast that makes the file confusing: one key survives a
        restart, the next one down does not exist."""
        d = lists["module"]
        d._save_state({"last_check_ts": 1_700_000_000.0}, active_list())
        assert d.DriftChecker().next_ts("alpha") == 1_700_000_000.0 + d._get_interval()

    def test_disabled_is_live_not_only_at_construction(self, lists):
        d = lists["module"]
        d.set_disabled(False, list_name=active_list())
        checker = d.DriftChecker()
        d.set_disabled(True, list_name=active_list())                   # changed AFTER construction
        assert checker.status(active_list())["state"] == "disabled"

    def test_status_says_where_the_next_run_time_comes_from(self, lists):
        d = lists["module"]
        d.set_disabled(False, list_name=active_list())
        assert d.DriftChecker().status(active_list())["next_from"] == "memory"

    def test_re_enabling_pushes_the_next_run_a_full_interval_out(self, lists):
        """What produced the 04:02:55 in the report: not the file, and not the
        last run -- the moment the toggle was flipped."""
        import time

        d = lists["module"]
        checker = d.DriftChecker()
        d._save_state({"last_check_ts": time.time() - 10_000}, active_list())
        checker.set_disabled(False, list_name=active_list())
        assert abs(checker.next_ts("alpha") - (time.time() + d._get_interval())) < 2

    def test_trigger_is_the_only_way_to_bring_a_run_forward(self, lists):
        import time

        d = lists["module"]
        checker = d.DriftChecker()
        checker.trigger(active_list())
        assert checker.next_ts("alpha") <= time.time() + 1


class TestEachNetworkHasItsOwnSchedule:
    """C1809 (the operator's (a), 2026-10-26: "the interval a per-network setting, as
    endpoint_read_interval_minutes is"): a network's `drift_check_interval_minutes` is its
    schedule, within the installation's bounds; unset (0), the installation's; a change
    rebuilds its next run from its last, as `rearm` does for the installation's."""

    @staticmethod
    def _set(monkeypatch, minutes: dict):
        """Each network's setting as *minutes* holds it (absent: unset), read as Mercury reads
        a network setting (`list_settings.value`)."""
        def value(name, key, default=None):
            assert key == "drift_check_interval_minutes", key
            got = minutes.get(name, default)
            if isinstance(got, Exception):
                raise got
            return got
        monkeypatch.setattr("modules.list_settings.value", value)

    def test_unset_a_network_runs_on_the_installation_s_schedule(self, lists, monkeypatch):
        d = lists["module"]
        self._set(monkeypatch, {"beta": 0})
        assert d.interval_for("alpha") == d.interval_for("beta") == d._get_interval()

    def test_set_it_is_the_network_s_own_within_the_installation_s_bounds(self, lists,
                                                                           monkeypatch):
        d = lists["module"]
        self._set(monkeypatch, {"alpha": 30, "beta": 1, "Default": 5000})
        assert d.interval_for("alpha") == 1800.0
        assert d.interval_for("beta") == 300.0, "below the bounds: the installation's least"
        assert d.interval_for("Default") == 86400.0, "above them: the installation's most"
        d._save_state({"last_check_ts": 1_700_000_000.0}, "alpha")
        d._save_state({"last_check_ts": 1_700_000_000.0}, "Default")
        checker = d.DriftChecker()
        assert checker.next_ts("alpha") == 1_700_000_000.0 + 1800
        assert checker.next_ts("Default") == 1_700_000_000.0 + 86400
        assert checker.status("alpha")["interval_s"] == 1800.0

    def test_a_changed_setting_rebuilds_the_next_run_and_a_check_now_keeps_its_time(
            self, lists, monkeypatch):
        import time

        d = lists["module"]
        minutes = {"alpha": 30}
        self._set(monkeypatch, minutes)
        d._save_state({"last_check_ts": 1_700_000_000.0}, "alpha")
        checker = d.DriftChecker()
        assert checker.next_ts("alpha") == 1_700_000_000.0 + 1800
        minutes["alpha"] = 60
        assert checker.next_ts("alpha") == 1_700_000_000.0 + 3600
        checker.record("alpha", {"summary": "ran"})
        assert abs(checker.next_ts("alpha") - (time.time() + 3600)) < 2
        checker.trigger("alpha")
        minutes["alpha"] = 90
        assert checker.next_ts("alpha") <= time.time() + 1, "Check now is not moved"

    def test_a_setting_that_cannot_be_read_uses_the_installation_s_and_says_so(
            self, lists, monkeypatch, caplog):
        d = lists["module"]
        self._set(monkeypatch, {"alpha": OSError("settings unreadable (a test's own words)")})
        with caplog.at_level("WARNING", logger="modules.drift_check"):
            assert d.interval_for("alpha") == d._get_interval()
        assert any("alpha's drift_check_interval_minutes could not be read" in r.getMessage()
                   for r in caplog.records), [r.getMessage() for r in caplog.records]

    def test_an_at_intent_ages_by_its_network_s_schedule(self, lists, monkeypatch):
        from modules import device_list

        d = lists["module"]
        self._set(monkeypatch, {"alpha": 30})
        assert device_list.stale_after("alpha") == 2.5 * 1800
        assert device_list.stale_after("beta") == device_list.stale_after() == \
            2.5 * d._get_interval()

    def test_it_is_declared_one_network_s_with_a_default_that_changes_nothing(self):
        from modules import settings_schema as SS
        from modules import settings_scope as SC

        assert SC.SCOPES["drift_check_interval_minutes"] == (SC.NETWORK, "drift")
        assert "drift" not in SC.CARDLESS and SC.GROUP_LABELS["drift"] == "Drift check"
        assert SS.DEFAULTS["drift_check_interval_minutes"] == 0
        shape = SS.SCHEMA["properties"]["drift_check_interval_minutes"]
        assert (shape["minimum"], shape["maximum"]) == (0, 1440)


def test_a_run_is_stamped_with_its_instant_whatever_zone_the_host_is_in(lists, monkeypatch):
    """C3290: the stamp was the host's clock time with no zone named, and the device page reads
    such a stamp as UTC: a run just made was drawn seven hours old on a host in Denver."""
    import time

    from modules import drift_check
    from routes.v2 import instant

    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [])
    monkeypatch.setenv("TZ", "America/Denver")
    time.tzset()
    try:
        before = time.time()
        run = drift_check._run_drift_check("a test", "alpha")
        assert before - 1 <= instant(run["timestamp"]) <= time.time()
        monkeypatch.setattr(drift_check, "run_drift_check",
                            lambda **kw: (_ for _ in ()).throw(ValueError("unread")))
        failed = drift_check.DriftChecker().run_one("alpha", "a test")
        assert not failed["ok"] and before - 1 <= instant(failed["timestamp"]) <= time.time()
    finally:
        monkeypatch.undo()
        time.tzset()
