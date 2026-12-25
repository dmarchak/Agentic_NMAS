"""What self-healing read and could not record is held and tried again (C3333,
`modules/heal/held.py`): a trigger its network's incidents refused, and a line a step could not
judge or record. Purpose: a change whose step failed is still decided, once, and the reading is
never held back for it.

The fold's world is tests/test_heal_triggers.py's: four devices on Default in dry run.
"""

import errno
import json
import os

import pytest

from tests.test_heal_policy import T0
from tests.test_heal_triggers import _Lazy, line, stored
from tests.test_heal_triggers import world  # noqa: F401 (the fixture, named by each test)
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture `world` takes)
from tests.fake_clock import patch_clock

H, T, I, F, P = (_Lazy("held"), _Lazy("triggers"), _Lazy("incidents"), _Lazy("flaps"),
                 _Lazy("policy"))
STORE = "heal-detect"


class Reader:
    """Any reader that stored: the retry runs after every one of them."""
    name = "netbox-devices"


def _full(*_a, **_k):
    raise OSError(errno.ENOSPC, "No space left on device")


def _refuse(monkeypatch, *, files=("incidents.json",)):
    """The disk refuses the named files' writes, the others going on; undone by the caller's
    ``setattr`` of the real one."""
    from modules import filestore

    real = filestore.write_atomic

    def write(path, *a, **kw):
        if os.path.basename(path) in files:
            _full()
        return real(path, *a, **kw)
    monkeypatch.setattr(filestore, "write_atomic", write)
    return lambda: monkeypatch.setattr(filestore, "write_atomic", real)


class TestATriggerTheStoreRefused:
    def test_it_is_recorded_once_the_store_takes_it(self, world, monkeypatch):  # noqa: F811
        mend = _refuse(monkeypatch)
        got = T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        assert (got["sighted"], len(got["failed"])) == (0, 1) and stored() == []
        (row,) = H.triggers()
        assert (row["network"], row["device"]) == ("Default", "core-b")
        assert "No space left" in row["why"]
        mend()
        assert T.retry_held(now=T0 + 20)["sighted"] == 1
        (inc,) = stored()
        assert inc["device"] == "core-b" and inc["triggers"][0]["kind"] == "config_change"
        assert inc["triggers"][0]["at"] == line()["at"], "the change's own time, not the retry's"
        assert H.triggers() == []

    def test_any_readers_store_tries_it_again(self, world, monkeypatch):  # noqa: F811
        mend = _refuse(monkeypatch)
        T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        mend()
        patch_clock(monkeypatch, "modules.heal.triggers", now=lambda: T0 + 20)
        T._after_store(Reader(), moved=False)
        assert [i["device"] for i in stored()] == ["core-b"]

    def test_a_restart_keeps_it(self, world, monkeypatch):  # noqa: F811
        _refuse(monkeypatch)
        T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        assert H._in_memory() == [], "in the file, so another process reads it"
        with open(H._path(), encoding="utf-8") as fh:
            assert len(json.load(fh)["rows"]) == 1

    def test_a_disk_that_refuses_both_files_holds_it_in_memory(self, world, monkeypatch):  # noqa: F811
        mend = _refuse(monkeypatch, files=("incidents.json", "undelivered.json"))
        T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        assert not os.path.exists(H._path()) and len(H.triggers()) == 1
        mend()
        assert T.retry_held(now=T0 + 20)["sighted"] == 1 and H.triggers() == []

    def test_it_is_tried_at_most_every_15_s_and_stays_while_refused(self, world, monkeypatch):  # noqa: F811
        _refuse(monkeypatch)
        T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        assert len(T.retry_held(now=T0 + 20)["failed"]) == 1
        assert T.retry_held(now=T0 + 34)["failed"] == [], "14 s after the last try"
        assert len(T.retry_held(now=T0 + 35)["failed"]) == 1
        assert len(H.triggers()) == 1, "one trigger, however often it is refused"

    def test_later_lines_are_read_meanwhile(self, world, monkeypatch):  # noqa: F811
        mend = _refuse(monkeypatch)
        T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        mend()
        assert T.from_syslog(STORE, {"lines": [line("edge-a", ts=T0 + 5)]},
                             now=T0 + 6)["sighted"] == 1

    def test_a_refusal_of_the_trigger_itself_is_not_tried_again(self, world, monkeypatch):  # noqa: F811
        def refused(*_a, **_k):
            raise I.Refused("no such kind")
        monkeypatch.setattr("modules.heal.incidents.sight", refused)
        T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        assert H.triggers() == []


class TestNeverDecidedTwice:
    """The 2026-11-25 review: a trigger handed again after its incident closed opened a fresh
    one, which could lead to a second write to a device."""

    def _held(self, trigger=None):
        H.hold_trigger("Default", "core-b", trigger or {
            "kind": "config_change", "key": "cfg:1", "epoch": T0, "words": "w"}, "full", T0)

    def _incident(self, state, key="cfg:1"):
        I.sight("Default", "core-b", {"kind": "config_change", "key": key, "epoch": T0,
                                      "words": "w"}, now=T0)
        (inc,) = stored()
        if state == "closed":
            def close(doc):
                doc["incidents"][0].update(state="closed", closed_at="2026-12-20T00:00:00Z")
            I._mutate("Default", close)
        return inc["id"]

    @pytest.mark.parametrize("state", ["watching", "closed"])
    def test_one_an_incident_holds_open_or_closed_is_not_sighted(self, world, state):  # noqa: F811
        self._incident(state)
        self._held()
        assert T.retry_held(now=T0 + 20)["sighted"] == 0
        assert len(stored()) == 1 and H.triggers() == []

    def test_an_alert_that_reopens_its_closed_incident_is_still_tried(self, world):  # noqa: F811
        was = self._incident("closed", key="alert:a")
        self._held({"kind": "alert", "key": "alert:a", "epoch": T0, "words": "w",
                    "reopens": was})
        assert T.retry_held(now=T0 + 20)["sighted"] == 1
        assert [i["id"] for i in stored() if i["state"] in I.OPEN_STATES] == [was]

    def test_incidents_that_cannot_be_read_leave_it_held(self, world, monkeypatch):  # noqa: F811
        self._held()
        monkeypatch.setattr("modules.heal.incidents.read", lambda n, **kw: {
            "state": "unreadable", "incidents": [], "error": "incidents.json: bad"})
        assert T.retry_held(now=T0 + 20)["sighted"] == 0 and len(H.triggers()) == 1


class TestItEnds:
    def _held(self, device="core-b"):
        H.hold_trigger("Default", device, {"kind": "config_change", "key": "cfg:1",
                                           "epoch": T0, "words": "w"}, "full", T0)

    def test_after_24_h_it_is_let_go_and_said(self, world, caplog):  # noqa: F811
        self._held()
        assert T.retry_held(now=T0 + 86401)["sighted"] == 0
        assert H.triggers() == [] and "not recorded in 24 h, so let go" in caplog.text

    def test_healing_turned_off_ends_it_and_is_never_replayed(self, world, monkeypatch):  # noqa: F811
        self._held()
        monkeypatch.setattr("modules.heal.policy.current", lambda n, now=None, **k: {
            "mode": "off", "state": "ok", "stopped": {"stopped": False}})
        assert T.retry_held(now=T0 + 20)["sighted"] == 0 and H.triggers() == []

    def test_a_policy_that_cannot_be_read_is_not_off(self, world, monkeypatch):  # noqa: F811
        self._held()
        monkeypatch.setattr("modules.heal.policy.current", lambda n, now=None, **k: {
            "mode": "off", "state": "unreadable", "error": "bad", "stopped": {}})
        assert T.retry_held(now=T0 + 20)["sighted"] == 0 and len(H.triggers()) == 1

    def test_a_device_no_longer_in_the_network_takes_nothing(self, world):  # noqa: F811
        self._held("retired-x")
        assert T.retry_held(now=T0 + 20)["sighted"] == 0
        assert stored() == [] and H.triggers() == []

    def test_past_the_most_held_the_oldest_goes(self, world, monkeypatch, caplog):  # noqa: F811
        monkeypatch.setattr("modules.heal.held.MOST_TRIGGERS", 2)
        for n in range(3):
            H.hold_trigger("Default", "core-b", {"key": f"k{n}"}, "full", T0)
        assert [r["trigger"]["key"] for r in H.triggers()] == ["k1", "k2"]
        assert "let go unrecorded" in caplog.text


class TestALineAStepCouldNotJudge:
    def test_it_is_judged_again_and_the_others_go_on(self, world, monkeypatch):  # noqa: F811
        from modules.heal import attribution as AT

        real = AT.attribute

        def broken(network, dev, at, *a, **kw):
            if dev == "core-b":
                raise RuntimeError("the receipts are locked")
            return real(network, dev, at, *a, **kw)
        monkeypatch.setattr(AT, "attribute", broken)
        got = T.from_syslog(STORE, {"lines": [line(), line("edge-a", ts=T0 + 1)]}, now=T0 + 2)
        assert got["sighted"] == 1 and [i["device"] for i in stored()] == ["edge-a"]
        monkeypatch.setattr(AT, "attribute", real)
        assert T._lines_wait(STORE, STORE), "the step runs though its read brings nothing new"
        assert T.from_syslog(STORE, {"lines": []}, now=T0 + 7)["sighted"] == 1
        held = {t["key"] for i in stored() for t in i["triggers"]}
        assert len(held) == 2 and not T._lines_wait(STORE, STORE)
        assert T.cursor_for(STORE) == T0 + 1, "the cursor never goes back for a held line"

    @pytest.mark.parametrize("read_again", [True, False])
    def test_a_cursor_that_cannot_move_loses_no_line(self, world, monkeypatch,  # noqa: F811
                                                     read_again):
        mend = _refuse(monkeypatch, files=("triggers.json",))
        with pytest.raises(OSError):
            T.from_syslog(STORE, {"lines": [line()]}, now=T0)
        mend()
        again = [line()] if read_again else []
        assert T.from_syslog(STORE, {"lines": again}, now=T0 + 5)["sighted"] == 1
        assert len(stored()[0]["triggers"]) == 1, "held, and read again or not: judged once"

    def test_a_line_older_than_24_h_is_let_go(self, world, caplog):  # noqa: F811
        H.hold_lines("configuration-change", STORE, [line()])
        assert H.take_lines("configuration-change", STORE, T0 + 86401) == []
        assert "are let go" in caplog.text


class TestAStepOverAWholeValue:
    """An alert's episode was marked seen before it was judged, so a step that then failed left
    a firing alert no later read would open an incident for."""

    def test_an_alert_step_that_failed_sees_the_alert_as_new_again(self, world, monkeypatch):  # noqa: F811
        from modules import reader_job as RJ
        from tests.test_heal_triggers import alert

        store, value = "grafana-alerts", {"instances": [alert()]}

        class Alerts:
            name = store
        monkeypatch.setattr(RJ, "read_cached", lambda n: {"doc": {"last_good": {
            "value": value}}})
        real = T._one_network

        def broken(*_a, **_k):
            raise RuntimeError("the networks' inventories cannot be read")
        monkeypatch.setattr("modules.heal.triggers._one_network", broken)
        T._after_store(Alerts(), moved=True)
        assert stored() == []
        monkeypatch.setattr("modules.heal.triggers._one_network", real)
        T._after_store(Alerts(), moved=False)
        (inc,) = stored()
        assert inc["triggers"][0]["kind"] == "alert"
        T._after_store(Alerts(), moved=True)
        assert len(stored()[0]["triggers"]) == 1, "consumed now, once"
        ran = []
        monkeypatch.setitem(T.STEPS, store, lambda *a: ran.append(a))
        T._after_store(Alerts(), moved=False)
        assert ran == [], "once it has run, it waits for news again"


class TestTheFlapRecord:
    @staticmethod
    def _updown(state, ts):
        return dict(line(ts=ts), mn="%LINK-3-UPDOWN",
                    text=f"Interface GigabitEthernet2, changed state to {state}")

    def test_lines_its_record_refused_are_counted_once_it_takes_them(self, world,  # noqa: F811
                                                                     monkeypatch):
        mend = _refuse(monkeypatch, files=(F.FILE,))
        down, up = self._updown("down", T0), self._updown("up", T0 + 5)
        with pytest.raises(OSError):
            F.from_syslog(STORE, {"lines": [down]}, now=T0 + 1)
        mend()
        assert F.from_syslog(STORE, {"lines": [up]}, now=T0 + 6)["recorded"] == 2
        got = F.transitions("Default", "core-b", "GigabitEthernet2", T0 - 1, T0 + 10)
        assert [t["state"] for t in got["transitions"]] == ["down", "up"]
        assert F.from_syslog(STORE, {"lines": [down, up]}, now=T0 + 7)["recorded"] == 0

    def test_a_record_that_cannot_be_read_holds_its_lines(self, world, monkeypatch):  # noqa: F811
        real = F._read
        monkeypatch.setattr("modules.heal.flaps._read", _full)
        assert F.from_syslog(STORE, {"lines": [self._updown("down", T0)]},
                             now=T0)["recorded"] == 0
        monkeypatch.setattr("modules.heal.flaps._read", real)
        assert F.from_syslog(STORE, {"lines": []}, now=T0 + 5)["recorded"] == 1
