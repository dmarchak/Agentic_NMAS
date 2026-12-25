"""The tool notices a restart, tells planned from unplanned, and keeps every one (the operator,
2026-10-02: five devices restarted in a day, r3 with a crash file, and the tool noticed none).

On s3's REAL sysUpTime around its reboot on 2026-10-01 (`tests/fixtures/heartbeat/
s3_reboot.json`, Prometheus's own answer, captured read-only), and the reload reasons as the
devices print them (r3's crash, the operator's reading; vIOS's "Unknown reason"):

- a restart is found where the counter FELL, never from now minus uptime: s3's clock runs at
  about 0.55, so that would drift and invent restarts (the slow series alone finds none);
- the reader records it once, judged planned only when the tool reloaded it or was told
  (`record_planned`), with the device's own reason and crash file;
- an unplanned restart is a Needs attention row, DANGER with a crash file; a planned one is
  none; both are in the device's History;
- the tool's own reload writes its planned window BEFORE the reload is sent.
"""

import json
import os
import time

import pytest

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "heartbeat", "s3_reboot.json")
R3_CRASH = ("Last reload reason: Critical software exception, check "
            "bootflash:r3_crashinfo_RP_00_00_20261002-083421-UTC\n"
            "r3 uptime is 8 hours, 55 minutes\n")
VIOS = "s3 uptime is 13 hours, 50 minutes\nSystem returned to ROM by reload\n" \
       "Last reload reason: Unknown reason\n"


def _series():
    """s3's REAL capture, its timestamps moved so it ends an hour before NOW (its shape, the
    counter values and the gaps between samples, untouched). Its own dates (2026-10-01) held
    against the seven days a restart stays recent made these tests pass for a week and fail
    after it (C353's survey, 2026-10-03, the suite a week ahead)."""
    values = json.load(open(FIX))["sysUpTime"][0]["values"]
    shift = _ANCHOR - 3600 - values[-1][0]
    return [[t + shift, u] for t, u in values]


#: NOW, once per process: every call moves the capture by the same amount, so two reads of it
#: in one test agree to the sample.
_ANCHOR = time.time()


def _expected_boot():
    """Computed here by a plain walk of the capture, never by the module under test."""
    v = _series()
    i = next(i for i in range(1, len(v)) if v[i][1] < v[i - 1][1])
    return v[i][0] - v[i][1] / 100.0, v[i][0]


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    return tmp_path


class TestDetection:
    def test_the_real_reboot_is_found_where_the_counter_fell(self):
        from modules.restarts import drops
        boot, seen = _expected_boot()
        found = drops(_series())
        assert len(found) == 1, found
        v = _series()
        before = max(t for t, _u in v if t < seen)
        assert found[0]["seen_at"] == seen and found[0]["last_seen"] == before
        # Kept inside the gap the device was silent in, whatever its clock says.
        assert before <= found[0]["at"] <= seen
        assert abs(found[0]["at"] - max(boot, before)) < 1

    def test_an_uptime_longer_than_the_gap_is_kept_inside_it(self):
        """A minimal edit of the real series: the first sample after the drop reports more
        uptime than the gap is long (a stale sample, or a clock running fast). The restart
        is never placed before the last sample that showed the device up."""
        from modules.restarts import drops
        v = [list(p) for p in _series()]
        i = next(i for i in range(1, len(v)) if v[i][1] < v[i - 1][1])
        gap = v[i][0] - v[i - 1][0]
        v[i][1] = (gap + 600) * 100.0
        assert v[i][1] < v[i - 1][1]
        found = drops(v)
        assert found[0]["at"] == v[i - 1][0] == found[0]["last_seen"]

    def test_a_slow_clock_without_a_reset_is_no_restart(self):
        """s3's counter before the reboot: 0.55 of real time, never falling."""
        from modules.restarts import drops
        v = _series()
        i = next(i for i in range(1, len(v)) if v[i][1] < v[i - 1][1])
        before = v[:i]
        rate = (before[-1][1] - before[0][1]) / 100 / (before[-1][0] - before[0][0])
        assert rate < 0.9, rate          # the clock IS slow, so now-minus-uptime would drift
        assert drops(before) == []

    def test_the_reason_is_the_devices_own(self):
        from modules.restarts import reason_from
        assert reason_from(R3_CRASH) == {
            "reason": "Critical software exception",
            "crash_file": "bootflash:r3_crashinfo_RP_00_00_20261002-083421-UTC"}
        assert reason_from(VIOS)["reason"] == "Unknown reason"
        assert reason_from("")["reason"] == "" and reason_from("")["crash_file"] == ""


def _read(previous=None, reason=R3_CRASH, now=None, network="Lab"):
    from modules.readers import restarts as reader
    from modules.restarts import reason_from
    dev = {"hostname": "s3", "ip": "192.0.2.13"}
    return reader.read(previous=previous or {}, clock=lambda: now or _series()[-1][0] + 60,
                       source=lambda window, at: (True, {"s3": [_series()]}),
                       devices=lambda: {"s3": (network, dev)},
                       reason=lambda d: dict(reason_from(reason), error=""))


class TestTheReader:
    def test_an_unplanned_restart_is_recorded_once_with_its_reason(self, store):
        from modules.restarts import events
        v = _read()
        assert [r["device"] for r in v["new"]] == ["s3"]
        r = v["new"][0]
        assert r["planned"] is False and r["reason"] == "Critical software exception"
        assert r["crash_file"].startswith("bootflash:r3_crashinfo")
        assert _read(previous=v)["new"] == [], "the same restart was recorded twice"
        assert len(events("s3")["rows"]) == 1

    def test_c951_of_two_restarts_in_one_read_only_the_newest_has_the_reason(self, store):
        """C951: a read that found two restarts gave each the device's last reload reason, so
        a planned redeploy was recorded with the next day's crash and its crash file. The real
        series with one edit: its samples are run twice, the second copy two hours on, so the
        counter falls twice. The device is asked once, for the newest; the earlier says why
        it has none."""
        from modules.readers import restarts as reader
        from modules.restarts import reason_from
        first = _series()
        second = [[t + 7200, u] for t, u in first]
        series = first + second
        asked = []

        def reason(d):
            asked.append(d["hostname"])
            return dict(reason_from(R3_CRASH), error="")
        v = reader.read(previous={}, clock=lambda: series[-1][0] + 60,
                        source=lambda window, at: (True, {"s3": [series]}),
                        devices=lambda: {"s3": ("Lab", {"hostname": "s3", "ip": "192.0.2.13"})},
                        reason=reason)
        rows = sorted(v["new"], key=lambda r: r["at"])
        assert len(rows) >= 2, rows
        newest, earlier = rows[-1], rows[:-1]
        assert newest["reason"] == "Critical software exception"
        assert newest["crash_file"].startswith("bootflash:r3_crashinfo")
        for r in earlier:
            assert (r["reason"], r["crash_file"]) == ("", ""), r
            assert r["reason_error"].startswith("not read: the device restarted again at "), r
            assert newest["at"] in r["reason_error"], r
        assert asked == ["s3"], asked

    def test_a_restart_it_records_is_told_to_history_and_a_read_recording_none_is_not(
            self, store, monkeypatch):
        """C2406: the rows this reader records are History's, so it tells every open History
        page once per read that recorded one; its own announcement every minute is its value's,
        never a record's, and carries no `history`."""
        from modules import invalidation
        sent = []
        monkeypatch.setattr(invalidation, "_emitter", lambda event, msg: sent.append(msg))
        v = _read()
        assert [m["keys"] for m in sent] == [["history"]]
        assert sent[0]["by"] == "restarts-record"
        sent.clear()
        _read(previous=v)
        assert sent == [], "a read that recorded nothing told History"

    def test_a_planned_window_makes_it_planned(self, store):
        from modules.restarts import record_planned
        boot, _seen = _expected_boot()
        assert record_planned(["s3"], boot - 120, boot + 60, "operator@example.com",
                              "lab redeploy", "test", list_name="Lab")["ok"]
        r = _read(now=time.time())["new"][0]
        assert r["planned"] is True and r["planned_by"] == "operator@example.com"

    def test_a_window_for_another_device_does_not_cover_it(self, store):
        from modules.restarts import record_planned
        boot, _seen = _expected_boot()
        record_planned(["s4"], boot - 120, boot + 60, "x@example.com", "s4 only", "test")
        assert _read()["new"][0]["planned"] is False

    def test_a_planned_record_names_who_and_why_or_is_refused(self, store):
        from modules.restarts import record_planned
        assert not record_planned(["s3"], 0, 10, "", "why", "t")["ok"]
        assert not record_planned(["s3"], 0, 10, "who", " ", "t")["ok"]
        assert not record_planned(["s3"], 10, 0, "who", "why", "t")["ok"]
        assert not record_planned([], 0, 10, "who", "why", "t")["ok"]

    def test_a_restart_at_or_before_its_names_cut_is_no_recent_row(self, store, monkeypatch):
        """C1476's member (5): Needs attention's unplanned restarts were kept 7 days by name,
        so a new device of a retired name showed the retired one's restart. A restart at or
        before the name's cut (`retire.name_cuts`) is an earlier device's: no row; the
        record keeps it."""
        from modules.nsot import retire
        from modules.restarts import _epoch, events
        (r,) = _read()["recent_unplanned"]
        at = _epoch(r["at"])

        def cut_at(epoch):
            monkeypatch.setattr(retire, "name_cuts", lambda l: {"s3": {
                "name": "s3", "at": "", "epoch": epoch, "why": "retired"}} if l == "Lab"
                else {})
        cut_at(at - 60)
        assert [x["device"] for x in _read()["recent_unplanned"]] == ["s3"], \
            "the control: a restart after the name's cut is the device's own"
        cut_at(at + 60)
        assert _read()["recent_unplanned"] == []
        assert len(events("s3")["rows"]) == 1, "the record keeps it"

    def test_an_unreadable_record_is_a_failed_read_never_nothing_restarted(self, store):
        (store / "restarts.jsonl").write_text("{not json\n")
        with pytest.raises(RuntimeError, match="restart record could not be read"):
            _read()


def _cached(value):
    return {"state": "ok", "doc": {"last_good": {"value": value,
                                                 "value_at": "2026-10-02T09:00:00Z"},
                                   "stale_after_seconds": 180}}


class TestNeedsAttention:
    def test_a_crash_is_a_danger_row_naming_the_crash_file(self, store):
        from modules.attention import restart_source
        v = _read(now=time.time())
        rows = restart_source(cached=_cached(v))["rows"]
        assert len(rows) == 1 and rows[0]["level"] == "danger"
        assert "s3 restarted unexpectedly at" in rows[0]["what"]
        assert "reason: critical software exception (crash file saved)" in rows[0]["what"]
        assert "Read the crash file (bootflash:r3_crashinfo" in rows[0]["action"]["label"]
        assert rows[0]["action"]["href"] == "/v2/device/s3?tab=history"

    def test_no_crash_file_is_a_warning(self, store):
        from modules.attention import restart_source
        v = _read(reason=VIOS, now=time.time())
        rows = restart_source(cached=_cached(v))["rows"]
        assert rows[0]["level"] == "warning" and "reason: unknown reason" in rows[0]["what"]

    def test_a_planned_restart_is_no_row(self, store):
        from modules.attention import restart_source
        from modules.restarts import record_planned
        boot, _seen = _expected_boot()
        record_planned(["*"], boot - 60, boot + 60, "x@example.com", "redeploy", "t", "Lab")
        v = _read(now=time.time())
        assert v["new"][0]["planned"] and restart_source(cached=_cached(v))["rows"] == []


class TestHistory:
    def test_every_restart_is_in_the_devices_history(self, store, monkeypatch):
        from modules import device_page
        from modules.nsot import listref
        _read()
        monkeypatch.setattr("modules.nsot.repo.golden_history", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.hostvars.intent_commits", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.receipts.read",
                            lambda *a, **k: {"state": "absent", "rows": []})
        ref = listref.ListRef(name="Lab", slug="lab", data_dir=str(store), repo_dir=str(store),
                              csv_path="")
        h = device_page.history(ref, {"hostname": "s3"})
        ev = [e for e in h["events"] if e["kind"] == "restart"]
        assert len(ev) == 1 and ev[0]["what"] == "Restarted unexpectedly"
        assert ev[0]["outcome"] == "crash" and "crash file bootflash:" in ev[0]["detail"]


def test_the_command_sent_is_the_declared_one():
    """The send carries the literal (so the command scans see a read) and it is REASON_COMMAND."""
    from modules import restarts
    src = open(restarts.__file__, encoding="utf-8").read()
    assert f'"{restarts.REASON_COMMAND}"' in src


class TestTheCommand:
    def _main(self):
        from importlib.machinery import SourceFileLoader
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts",
                            "nmas-planned-restart")
        return SourceFileLoader("nmas_planned_restart", path).load_module().main

    def test_a_past_window_is_recorded_from_its_start(self, store):
        from modules.restarts import _read_jsonl, _data
        assert self._main()(["Lab", "*", "--from", "2026-10-01T15:20Z", "--minutes", "110",
                             "--why", "the lab redeploy", "--by", "operator@example.com"]) == 0
        row = _read_jsonl(_data("planned_restarts.jsonl"))["rows"][0]
        assert row["from"] == "2026-10-01T15:20:00Z" and row["until"] == "2026-10-01T17:10:00Z"
        assert row["devices"] == ["*"] and row["via"] == "nmas-planned-restart"

    def test_a_time_that_is_not_one_is_refused(self, store):
        assert self._main()(["Lab", "s3", "--from", "yesterday", "--minutes", "5",
                             "--why", "a hand reload"]) == 1


class TestAWindowRecordedLater:
    """The operator, 2026-10-02: "don't let a planned-restart window declared after the fact
    clear an unplanned restart. Refuse a window declared after a restart it would cover
    unless it's explicitly marked as a correction, with its reason." """

    def _history(self, store, monkeypatch):
        from modules import device_page
        from modules.nsot import listref
        monkeypatch.setattr("modules.nsot.repo.golden_history", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.hostvars.intent_commits", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.receipts.read",
                            lambda *a, **k: {"state": "absent", "rows": []})
        ref = listref.ListRef(name="Lab", slug="lab", data_dir=str(store), repo_dir=str(store),
                              csv_path="")
        return [e for e in device_page.history(ref, {"hostname": "s3"})["events"]
                if e["kind"] == "restart"]

    def test_a_late_window_is_refused_naming_the_restart(self, store):
        from modules.attention import restart_source
        from modules.restarts import _data, _read_jsonl, record_planned
        v = _read(now=time.time())
        boot, _seen = _expected_boot()
        got = record_planned(["*"], boot - 600, boot + 60, "operator@example.com",
                             "the redeploy", "nmas-planned-restart", list_name="Lab")
        assert not got["ok"] and "covers 1 restart(s) the tool has already seen (s3 at" \
            in got["error"] and "correction" in got["error"]
        assert _read_jsonl(_data("planned_restarts.jsonl"))["state"] == "absent"
        assert len(restart_source(cached=_cached(v))["rows"]) == 1

    def test_a_late_window_written_anyway_clears_nothing(self, store, monkeypatch):
        """A window in the record (an older release wrote it, or by hand) recorded after the
        restart was seen and not a correction: the row stays and History says unexpected."""
        import json
        from modules.attention import restart_source
        v = _read(now=time.time())
        boot, _seen = _expected_boot()
        late = {"devices": ["*"], "list": "Lab", "from": _iso(boot - 600),
                "until": _iso(boot + 60), "by": "operator@example.com", "why": "the redeploy",
                "via": "nmas-planned-restart", "recorded_at": _iso(time.time() + 5)}
        (store / "planned_restarts.jsonl").write_text(json.dumps(late) + "\n")
        assert len(restart_source(cached=_cached(v))["rows"]) == 1
        assert self._history(store, monkeypatch)[0]["what"] == "Restarted unexpectedly"

    def test_a_correction_with_its_reason_counts_and_history_says_so(self, store, monkeypatch):
        from modules.attention import restart_source
        from modules.restarts import record_planned
        v = _read(now=time.time())
        boot, _seen = _expected_boot()
        bad = record_planned(["*"], boot - 600, boot + 60, "operator@example.com",
                             "the redeploy", "t", list_name="Lab", correction="late")
        assert not bad["ok"] and "a correction needs its own reason" in bad["error"]
        got = record_planned(["*"], boot - 600, boot + 60, "operator@example.com",
                             "the redeploy", "t", list_name="Lab",
                             correction="the redeploy was planned before the tool could record it")
        assert got["ok"] and len(got["covered"]) == 1
        assert restart_source(cached=_cached(v))["rows"] == [], \
            "the page judges against the windows recorded now, not the reader's last value"
        ev = self._history(store, monkeypatch)
        assert ev[0]["what"] == "Restarted as planned" and ev[0]["who"] == "operator@example.com"
        assert ev[0]["correction"] == "the redeploy was planned before the tool could record it"

    def test_a_window_recorded_before_the_restart_was_seen_needs_no_correction(self, store):
        from modules.restarts import record_planned
        boot, _seen = _expected_boot()
        assert record_planned(["s3"], boot - 120, boot + 60, "operator@example.com",
                              "a hand reload", "t", list_name="Lab")["ok"]
        assert _read(now=time.time())["new"][0]["planned"] is True

    def test_the_command_takes_a_correction(self, store):
        from importlib.machinery import SourceFileLoader
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts",
                            "nmas-planned-restart")
        main = SourceFileLoader("nmas_planned_restart", path).load_module().main
        _read(now=time.time())
        boot, _seen = _expected_boot()
        args = ["Lab", "*", "--from", _iso(boot - 600), "--minutes", "11", "--why",
                "the redeploy", "--by", "operator@example.com"]
        assert main(args) == 1
        assert main(args + ["--correction", "planned before the tool could record it"]) == 0


def _iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


class TestTheFarEnd:
    """C2749 (the operator, 2026-11-08): "a planned window for any link-affecting operation
    must cover the far end's device and interface too". Trial 1a's bounce of r4's Gi4 opened
    an incident on r3, the link's other end, which no window named."""

    LINK = {"r3": {"interfaces": [{"name": "GigabitEthernet4",
                                   "ipv4": "192.0.2.13 255.255.255.252",
                                   "ipv6": ["2001:DB8:34::3/64", "FE80::3 link-local"]}]},
            "r4": {"interfaces": [{"name": "Gi4", "ipv4": "192.0.2.14 255.255.255.252",
                                   "ipv6": ["2001:DB8:34::4/64"]},
                                  {"name": "Loopback0", "ipv4": "192.0.2.4 255.255.255.255"}]},
            "r9": {"interfaces": [{"name": "GigabitEthernet1",
                                   "ipv4": "192.0.2.21 255.255.255.252"}]}}

    @pytest.mark.parametrize("family", ["ipv4", "ipv6"])
    def test_the_far_end_is_the_device_on_the_same_network(self, family):
        from modules.neighbours import far_ends
        only = {h: {"interfaces": [{k: v for k, v in i.items() if k in ("name", family)}
                                   for i in hv["interfaces"]]} for h, hv in self.LINK.items()}
        assert far_ends(only, "r4", "GigabitEthernet4") == [("r3", "GigabitEthernet4")]
        assert far_ends(only, "r3", "Gi4") == [("r4", "Gi4")]
        assert far_ends(only, "r4", "Loopback0") == [], "a /32 names no link"
        assert far_ends(only, "r9", "GigabitEthernet1") == [], "no other end in intent"

    @pytest.mark.parametrize("address,owner", [("192.0.2.13", "r3"), ("2001:db8:34::4", "r4"),
                                               ("198.51.100.9", "")])
    def test_a_peer_address_names_its_device(self, address, owner):
        from modules.neighbours import peer_device
        assert peer_device(self.LINK, address) == owner

    def test_the_window_explains_the_far_end_and_only_its_port(self, store):
        from modules import restarts
        from modules.heal.flaps import planned_spans
        now = time.time()
        got = restarts.record_planned(["r4"], now, now + 300, "operator@example.com",
                                      "a port bounce", "self-healing", list_name="Lab",
                                      interfaces=["GigabitEthernet4"],
                                      far_ends=[("r3", "GigabitEthernet4"), ("r4", "x")])
        assert got["ok"], got
        assert got["record"]["expected"]["far_ends"] == [{"device": "r3",
                                                          "interface": "GigabitEthernet4"}]
        why = restarts.explained_by("r3", "Lab", now + 10)
        assert why["how"] == "far_end", why
        assert why["words"].startswith("r3 GigabitEthernet4 is the far end of r4 "
                                       "GigabitEthernet4, taken down on purpose"), why
        assert restarts.explained_by("r3", "Other", now + 10) is None, "another network's"
        assert restarts.explained_by("r9", "Lab", now + 10) is None
        assert restarts.explained_by("r3", "Lab", now + 300 + restarts.SETTLE_SECONDS + 5) \
            is None, "past the window and its settle time"
        assert len(planned_spans("Lab", "r3", "Gi4")) == 1, "the far end's own port"
        assert planned_spans("Lab", "r3", "GigabitEthernet2") == [], "not its other ports"

    def test_a_window_without_far_ends_reads_as_before(self, store):
        from modules import restarts
        now = time.time()
        got = restarts.record_planned(["r4"], now, now + 300, "operator@example.com",
                                      "a restart", "nmas-planned-restart", list_name="Lab")
        assert "expected" not in got["record"]
        assert restarts.far_ends_of(got["record"]) == []
        assert restarts.explained_by("r3", "Lab", now + 10) is None


class TestOnlyAPersonsWindowHoldsAHeal:
    """Guard 3 (`heal.guards.g3_planned`) asks `explained_by_person` (70e89a47, the operator,
    2026-11-17: "planned-work windows I set"): a window a person declared (``api``, the
    planned-restart endpoint; ``reload``, the Reload's own) explains and holds; one a deploy or
    a heal declared itself explains its signals (`explained_by`) and holds no heal."""

    def test_a_deploys_window_explains_and_holds_nothing(self, store):
        from modules import restarts
        now = time.time()
        assert restarts.record_planned(["r4"], now, now + 300, "operator@example.com",
                                       "a deploy", "deploy", list_name="Lab")["ok"]
        assert restarts.explained_by("r4", "Lab", now + 10)["how"] == "restarting"
        assert restarts.explained_by_person("r4", "Lab", now + 10) is None

    def test_a_persons_window_holds(self, store):
        from modules import restarts
        now = time.time()
        for via in restarts.PERSON_VIAS:
            assert restarts.record_planned(["r4"], now, now + 300, "operator@example.com",
                                           f"declared by {via}", via, list_name="Lab")["ok"]
            got = restarts.explained_by_person("r4", "Lab", now + 10)
            assert got and got["how"] == "restarting", via



class TestItsWordsWriteInstants:
    """C3290: a restart's words write its instants (when it restarted, when it last answered)
    for the screen's one clock to say in the viewer's zone; Python writes no "UTC" time."""

    def test_both_times_are_the_record_s_own_instants(self):
        from modules import restarts
        got = restarts.words({"device": "r3", "at": "2026-10-02T08:45:01Z",
                              "last_seen": "2026-10-02T08:41:30Z", "reason": "Reload command"})
        assert got == ("r3 restarted unexpectedly at 2026-10-02T08:45:01Z (last answered "
                       "2026-10-02T08:41:30Z) — reason: reload command"), got
        assert " UTC" not in got


class TestAChangeOfMercurysAroundIt:
    """C3905: a repair of Mercury's crashed a router's telemetry process on 2026-11-17; the run
    was kept as "unverified" and the restart as unexplained, and neither named the other."""

    RECEIPT = os.path.join(os.path.dirname(__file__), "fixtures", "receipts",
                           "r7_command_plan_unverified.json")
    #: The restart as Mercury's record kept it: last answered, then back.
    KEPT = {"device": "r7", "list": "Default", "at": "2026-11-17T01:31:47Z",
            "last_seen": "2026-11-17T01:25:26Z", "planned": False,
            "reason": "Critical process pubd fault on rp_0_0 (rc=139)"}

    def _receipt(self, **over):
        with open(self.RECEIPT, encoding="utf-8") as fh:
            return dict(json.load(fh)["receipt"], **over)

    def test_the_run_recorded_around_the_restart_is_the_one_named(self):
        from modules import restarts as R
        mine = self._receipt()
        assert R.change_before(self.KEPT, [mine]) == mine
        older = self._receipt(id="older", at="2026-11-17T01:20:00Z")
        assert R.change_before(self.KEPT, [older, mine])["id"] == mine["id"], "the newest"
        repair = self._receipt(id="repair", at="2026-11-17T01:40:00Z")
        assert R.change_before(self.KEPT, [repair, mine, older])["id"] == mine["id"], \
            "a repair sent once it was back is not named over the change before it"
        assert R.change_before(self.KEPT, [repair])["id"] == "repair", "recorded after its reads"

    @pytest.mark.parametrize("over", [
        {"sent": False}, {"stage": "pre_snapshot"}, {"at": "2026-11-17T01:10:25Z"},
        {"at": "2026-11-17T01:46:48Z"}], ids=["not-sent", "stopped-before", "before", "after"])
    def test_a_run_that_sent_nothing_or_was_not_near_is_not_named(self, over):
        from modules import restarts as R
        assert R.change_before(self.KEPT, [self._receipt(**over)]) == {}

    def _row(self, monkeypatch, answer):
        from modules.attention import restart_source
        monkeypatch.setattr("modules.nsot.receipts.read", lambda *a, **k: answer)
        v = {"configured": True, "devices": 1, "window": 3600, "recent_unplanned": [self.KEPT]}
        (row,) = restart_source(cached=_cached(v))["rows"]
        return row

    def test_needs_attention_names_the_change_and_sends_the_person_to_it(self, store,
                                                                         monkeypatch):
        row = self._row(monkeypatch, {"state": "ok", "rows": [
            self._receipt(device="r9", at="2026-11-17T01:31:40Z"), self._receipt()]})
        assert row["cause"].startswith("Mercury sent it 14 lines around then (run of "), row
        assert "recorded at 2026-11-17T01:31:38Z). Its uptime" in row["cause"]
        assert row["action"]["label"].startswith("Read what Mercury sent it")

    def test_no_change_is_named_for_another_devices_run(self, store, monkeypatch):
        row = self._row(monkeypatch, {"state": "ok", "rows": [self._receipt(device="r9")]})
        assert row["cause"].startswith("Its uptime counter reset"), row["cause"]
        assert row["action"]["label"].startswith("Read the device's log")

    def test_receipts_that_cannot_be_read_are_said_never_no_change(self, store, monkeypatch):
        row = self._row(monkeypatch, {"state": "unreadable", "rows": [], "error": "planted"})
        assert row["cause"].startswith(
            "whether Mercury sent it a change around then could not be read (planted)")
        assert row["action"]["label"].startswith("Read the device's log"), "nothing to open"

    def test_history_names_it_on_an_unplanned_restart_only(self, store, monkeypatch):
        from modules import device_page
        from modules.nsot import listref
        boot, _seen = _expected_boot()
        near = self._receipt(device="s3", list="Lab",
                             at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(boot)))
        monkeypatch.setattr("modules.nsot.repo.golden_history", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.hostvars.intent_commits", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.receipts.read",
                            lambda *a, **k: {"state": "ok", "rows": [near]})
        ref = listref.ListRef(name="Lab", slug="lab", data_dir=str(store), repo_dir=str(store),
                              csv_path="")

        def detail():
            (e,) = [e for e in device_page.history(ref, {"hostname": "s3"})["events"]
                    if e["kind"] == "restart"]
            return e["detail"]
        _read()
        assert "; Mercury sent it 14 lines around then (run of " in detail()
        from modules.restarts import record_planned
        assert record_planned(["s3"], boot - 120, boot + 60, "operator@example.com", "redeploy",
                              "test", list_name="Lab", correction="the window was only declared after it")["ok"]
        assert "Mercury sent it" not in detail()
