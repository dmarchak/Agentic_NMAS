"""C60's second half: after a run that sent something, its receipt is closed once with what opened
on its device or a neighbour and what was watching (`modules/nsot/follow_up.py`, written by the
`deploy-follow-up` reader), and History and the result card say it.

The world is tests/test_after_fix.py's: the s1 walk's stores, incidents opened by the incidents
store's own writer, and committed intent planted as two devices cabled by one network, in IPv4
and in IPv6, with a third on none. The receipts are written by the deploy's own writer. No device.

- A problem on the device or a neighbour, from the run's start until ten minutes after its end,
  is named on the receipt; one on a device that is not cabled is not.
- Quiet names what was watching; a watcher that had not read to the end is waited for, then named
  as behind; a network whose self-healing is off says nothing was watching, never quiet.
- A row is closed once, only after its window, and not a day late.
- A release from before follow-ups reads the closed row as the row it was.
"""
import datetime
import json
import time

import pytest

from modules.heal import policy
from modules.nsot import follow_up as F
from modules.nsot import receipts as R
from tests.test_after_fix import cabled, opens
from tests.test_device_v2 import lab  # noqa: F401 (the fixture)
from tests.test_fix_choice import NET, walk  # noqa: F401 (the fixture)
from tests.test_saved_plans import store  # noqa: F401 (the fixture)

#: The run of these tests: ended at T, one minute after it began.
T = float(int(time.time()) - 4000)
END = T + F.WATCH_S


def _iso(epoch):
    return R.started(epoch)


def _result(device="s1", **kw):
    return dict({"device": device, "outcome": "deployed", "stage": "", "reason": "",
                 "commands": ["interface Gi0/1", "description x"], "program_hash": "h",
                 "started_at": _iso(T - 60), "verify": {"ok": True}}, **kw)


def wrote(monkeypatch, *results, at=T, **kw):
    """Receipts of a deploy that ended at *at*, by the deploy's own writer."""
    rows = R.rows_for({"results": list(results) or [_result()], "golden": {}}, list_name=NET,
                      action="deploy", actor="p@example.invalid", actor_kind="person")
    for row in rows:
        row.update(at=_iso(at), **kw)
    assert R.write(NET, rows)["ok"]
    return [r["id"] for r in rows]


def row(rid):
    return next(r for r in R.read(NET, limit=None)["rows"] if r["id"] == rid)


@pytest.fixture
def watched(walk, monkeypatch):  # noqa: F811
    """Self-healing on for the network, and each watcher's last read planted by name."""
    read_at = {name: END + 5 for name, _words in F.WATCHERS}
    monkeypatch.setattr(policy, "current", lambda _n: {"mode": "dry_run", "words": "dry run"})
    monkeypatch.setattr("modules.reader_job.read_cached_for", lambda name, _net: {
        "doc": {"last_good": {"value_at": _iso(read_at[name])}} if read_at[name] else {}})
    cabled(monkeypatch)
    return read_at


class TestWhatItRecords:
    @pytest.mark.parametrize("family", ["ipv4", "ipv6"])
    def test_a_neighbours_problem_is_named_and_an_uncabled_devices_is_not(
            self, watched, monkeypatch, family):
        cabled(monkeypatch, family)
        (rid,) = wrote(monkeypatch)
        opens("far1", T + 30)
        iid = opens("core1", T + 60)
        assert F.run(NET, now=END + 10) == {"closed": 1, "waiting": 0, "error": ""}
        got = row(rid)["follow_up"]
        assert got["state"] == "new" and [n["incident"] for n in got["new"]] == [iid]
        assert F.words(row(rid)) == (
            "1 problem opened on it or a neighbour within 10 minutes: core1: BGP session down; "
            "watched: the devices' logs, Grafana's alerts, neighbour sessions")

    def test_a_problem_that_opened_while_verify_was_reading_is_counted(self, watched,
                                                                       monkeypatch):
        (rid,) = wrote(monkeypatch)
        opens("core1", T - 30)
        F.run(NET, now=END + 10)
        assert row(rid)["follow_up"]["state"] == "new"

    @pytest.mark.parametrize("error", ["", "1 document did not parse"])
    def test_more_on_a_problem_already_open_there_is_never_quiet(self, watched, monkeypatch,
                                                                 error):
        """A symptom on a device whose incident is open joins it, and opens none."""
        cabled(monkeypatch, error=error)
        open_one = opens("core1", T - 900, words="BGP session down")
        (rid,) = wrote(monkeypatch)
        assert opens("core1", T + 60, words="OSPF neighbour lost") == open_one
        F.run(NET, now=END + 10)
        got = row(rid)["follow_up"]
        if error:
            assert got["state"] == "unreadable" and error in got["why"]
            return
        assert got["state"] == "joined" and [n["incident"] for n in got["new"]] == [open_one]
        assert F.words(row(rid)).startswith(
            "No new problem opened on it or a neighbour within 10 minutes, and 1 already open "
            "there showed more: core1: OSPF neighbour lost; watched: ")

    def test_more_on_an_uncabled_devices_problem_is_not_its_own(self, watched, monkeypatch):
        opens("far1", T - 900)
        (rid,) = wrote(monkeypatch)
        opens("far1", T + 60)
        F.run(NET, now=END + 10)
        assert row(rid)["follow_up"]["state"] == "quiet"

    def test_one_that_opened_before_the_run_began_is_not(self, watched, monkeypatch):
        (rid,) = wrote(monkeypatch)
        opens("core1", T - 90)
        F.run(NET, now=END + 10)
        assert row(rid)["follow_up"]["state"] == "quiet"

    def test_the_incident_a_heal_was_for_is_not_its_own_harm(self, watched, monkeypatch):
        iid = opens("core1", T - 30)
        healed, beside = wrote(monkeypatch, _result("core1"), _result("core1"))
        rows = {r["id"]: r for r in R.read(NET, limit=None)["rows"]}
        assert F.close(NET, dict(rows[healed], heal={"incident": iid}),
                       END + 10)["state"] == "quiet"
        assert F.close(NET, rows[beside], END + 10)["state"] == "new"

    def test_quiet_names_what_was_watching(self, watched, monkeypatch):
        (rid,) = wrote(monkeypatch)
        F.run(NET, now=END + 10)
        assert F.words(row(rid)) == (
            "Quiet on it and its neighbours for 10 minutes after; watched: the devices' logs, "
            "Grafana's alerts, neighbour sessions")

    @pytest.mark.parametrize("read", ["a second short", "never"])
    def test_a_watcher_behind_is_waited_for_and_then_named(self, watched, monkeypatch, read):
        (rid,) = wrote(monkeypatch)
        watched["grafana-alerts"] = None if read == "never" else END - 1
        assert F.run(NET, now=END + F.WAIT_S - 1) == {"closed": 0, "waiting": 1, "error": ""}
        assert row(rid)["follow_up"]["state"] == "not_run"
        assert F.run(NET, now=END + F.WAIT_S)["closed"] == 1
        said = F.words(row(rid))
        assert said.endswith("watched: the devices' logs, neighbour sessions; not read to the "
                             "end: Grafana's alerts"), said

    def test_nothing_read_to_the_end_is_never_watched(self, watched, monkeypatch):
        (rid,) = wrote(monkeypatch)
        watched.update(dict.fromkeys(watched, None))
        F.run(NET, now=END + F.WAIT_S)
        assert "after; nothing was watching; not read to the end: the devices' logs" in (
            F.words(row(rid)))

    def test_self_healing_off_is_not_watched_never_quiet(self, watched, monkeypatch):
        monkeypatch.setattr(policy, "current", lambda _n: {
            "mode": "off", "words": "off: nobody has turned it on"})
        (rid,) = wrote(monkeypatch)
        assert F.run(NET, now=END)["closed"] == 1
        assert F.words(row(rid)) == "Not watched after it: nobody has turned it on"

    def test_intent_that_cannot_be_read_is_said(self, watched, monkeypatch):
        cabled(monkeypatch, error="1 document did not parse")
        (rid,) = wrote(monkeypatch)
        opens("core1", T + 60)
        F.run(NET, now=END + 10)
        got = row(rid)["follow_up"]
        assert got["state"] == "unreadable" and "1 document did not parse" in F.words(row(rid))


class TestWhichRowsAndWhen:
    def test_not_before_its_window_ends_and_once(self, watched, monkeypatch):
        (rid,) = wrote(monkeypatch)
        assert F.run(NET, now=END - 1) == {"closed": 0, "waiting": 1, "error": ""}
        assert F.run(NET, now=END)["closed"] == 1
        opens("s1", T + 30)
        assert F.run(NET, now=END + 60) == {"closed": 0, "waiting": 0, "error": ""}
        assert row(rid)["follow_up"]["state"] == "quiet", "what was recorded stands"

    def test_one_that_sent_nothing_or_is_pending_is_not_closed(self, watched, monkeypatch):
        refused, pending = wrote(monkeypatch, _result(outcome="refused"), _result("core1"))
        rows = R.read(NET, limit=None)["rows"]
        assert [r["id"] for r in F.due(rows, END + 10)] == [pending]
        held = [dict(r, commit_state=R.PENDING) for r in rows]
        assert F.due(held, END + 10) == []
        assert F.words(row(refused)) == ""

    def test_a_day_late_is_left_and_said(self, watched, monkeypatch):
        (rid,) = wrote(monkeypatch)
        assert F.due([row(rid)], T + F.LOOK_BACK_S) and not F.due([row(rid)],
                                                                 T + F.LOOK_BACK_S + 1)
        assert F.run(NET, now=T + F.LOOK_BACK_S + 700)["closed"] == 0
        assert F.words(row(rid)) == ("Not watched after it: no follow-up was recorded for this "
                                     "run")

    def test_while_its_window_is_open_it_says_so(self, watched, monkeypatch):
        (rid,) = wrote(monkeypatch, at=time.time() - 5)
        assert F.words(row(rid)) == "Watching it and its neighbours for 10 minutes"


class TestTheRecord:
    def test_only_the_last_days_receipts_are_read(self, watched, monkeypatch, caplog):
        (old,) = wrote(monkeypatch, at=T - 10 * 86400)
        (new,) = wrote(monkeypatch)
        assert R.write(NET, [R.completion(row(old), old)])["ok"]
        since = datetime.datetime.fromtimestamp(T - 3600, datetime.timezone.utc)
        assert [r["id"] for r in R.recent(NET, since)["rows"]] == [new] != [old]
        assert "which no row has" not in caplog.text, "an older row's completion is no error"

    def test_an_older_release_reads_the_row_it_was(self, watched, monkeypatch):
        """Before follow-ups, every line with ``completes`` was a commit's completion: the
        four fields that release took from one leave the row as it was."""
        (rid,) = wrote(monkeypatch, commit_state=R.COMMITTED, golden_commit="a" * 40)
        before = row(rid)
        F.run(NET, now=END + 10)
        with open(R.path_for(NET), encoding="utf-8") as fh:
            line = [json.loads(x) for x in fh][-1]
        assert line["completes"] == rid
        assert (line["commit_state"], line["golden_commit"], line["at"], line["batch_id"]) == (
            before["commit_state"], before["golden_commit"], before["at"], before["batch_id"])
        after = row(rid)
        assert {k: v for k, v in after.items() if k != "follow_up"} == {
            k: v for k, v in before.items() if k != "follow_up"}

    def test_a_receipt_that_cannot_be_written_is_an_error_not_a_closing(self, watched,
                                                                        monkeypatch):
        wrote(monkeypatch)
        monkeypatch.setattr(R, "write", lambda *_a: {"ok": False, "error": "disk full"})
        assert F.run(NET, now=END + 10) == {"closed": 0, "waiting": 0, "error": "disk full"}

    def test_receipts_that_cannot_be_read_are_an_error(self, watched, monkeypatch):
        monkeypatch.setattr(R, "recent", lambda *_a: {"state": "unreadable", "rows": [],
                                                      "error": "torn line"})
        assert F.run(NET, now=END + 10)["error"] == "torn line"


class TestTheReader:
    def test_one_networks_failure_is_said_beside_the_others(self, monkeypatch):
        from modules.nsot import listref
        from modules.readers import deploy_follow_up as D
        monkeypatch.setattr(listref, "network_id", str.lower)

        def run(name, _now):
            if name == "Bad":
                raise OSError("no such folder")
            return {"closed": 2, "waiting": 0, "error": ""}
        got = D.read(lists=["Default", "Bad"], run=run)["lists"]
        assert got[listref.network_id("Default")]["closed"] == 2
        assert got[listref.network_id("Bad")]["error"] == "OSError: no such folder"
        assert D.READER.announce_if({}, {"lists": got})
        with pytest.raises(RuntimeError, match="no such folder"):
            D.read(lists=["Bad"], run=run)

    def test_it_announces_only_when_it_closed_one(self):
        from modules.readers import deploy_follow_up as D
        assert not D.READER.announce_if(None, {"lists": {"a": {"closed": 0}}})
        assert D.READER.invalidates == ("history",)


class TestWhereAPersonReadsIt:
    def test_history_draws_it_on_the_run(self, lab):  # noqa: F811
        from tests.test_device_v2 import _get, _text
        (kept,) = R.rows_for({"results": [_result("r3")], "golden": {}}, list_name="Lab",
                             action="deploy", actor="p", actor_kind="person")
        found = {"state": "new", "minutes": 10, "more": 1, "watched": [],
                 "new": [{"incident": "i1", "device": "r4", "at": "", "words": (
                     "a line: snmp-server community PLANTEDFOLLOW RO")}]}
        assert R.write("Lab", [kept, R.follow_line(kept, found)])["ok"]
        _r, html = _get(lab, "/v2/device/r3/history")
        text = _text(html)
        assert "After it 2 problems opened on it or a neighbour within 10 minutes: r4: " in text
        assert "PLANTEDFOLLOW" not in html, "masked on the way out"
        (got,) = R.read("Lab")["rows"]
        assert got["follow_up"]["state"] == "new", "drawn from what the record keeps"

    def test_a_result_says_what_happens_next(self, watched, monkeypatch):
        one, two = (_result(), _result("core1"))
        now = [dict(r, at=_iso(time.time())) for r in R.rows_for(
            {"results": [one, two], "golden": {}}, list_name=NET, action="deploy",
            actor="p", actor_kind="person")]
        assert F.result_words(now[:1]) == "Watching it and its neighbours for 10 minutes."
        assert F.result_words(now).startswith("Each device is watched with its neighbours for "
                                              "10 minutes; its row on History then says")
        assert F.result_words([dict(now[0], sent=False)]) == (
            "Nothing was sent, so nothing is watched after it.")
