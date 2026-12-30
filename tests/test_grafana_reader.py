"""The Grafana alert reader (modules/readers/grafana_alerts.py) and its Needs
attention source (attention.grafana_source), against the REAL capture in
tests/fixtures/grafana/ (read-only, 2026-09-28T20:25:30Z, sixteen rules, a
quiet fleet). Every firing case is a MINIMAL EDIT of a real piece: a real
rule's real instance with its state changed, or an Alertmanager entry
carrying that instance's real labels. Each test says which edit it made."""

import copy
import json
import os
import re
import time

import pytest

from modules import attention as A
from modules import config
from modules import reader_job as R
from modules.readers import grafana_alerts as G

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "grafana")
READ_AT = 1790627130.0     # the capture's own time, 2026-09-28T20:25:30Z


def load(name):
    with open(os.path.join(FIX, f"{name}.json"), encoding="utf-8") as fh:
        return json.load(fh)


def rule(view, title):
    for grp in view["data"]["groups"]:
        for r in grp["rules"]:
            if r["name"] == title:
                return r
    raise KeyError(title)


def parse(view=None, alerts=None, read_at=READ_AT):
    return G.parse(load("ruler"), view or load("rules_view"), alerts or [], read_at)


# ---------------------------------------------------------------------------
# The reader, on the capture as it is
# ---------------------------------------------------------------------------

class TestTheQuietFleetAsCaptured:
    def test_every_rule_is_read_and_nothing_is_alerting(self):
        v = parse()
        assert v["counts"]["rules"] == 16 and v["configured_rules"] == 16
        assert v["instances"] == [] and v["stalled_groups"] == []
        # The three rules whose no-data state is OK by decision read
        # "Normal (NoData)": counted, never a row.
        assert v["counts"]["normal_no_data"] >= 3

    def test_which_device_comes_from_where_is_decided_per_rule(self):
        rules = {r["title"]: r for r in parse()["rules"]}
        assert rules["NMAS heartbeat missing: r1"]["device_source"]["from"] == "label"
        syslog = rules["Critical syslog received"]["device_source"]
        assert syslog["from"] == "line" and syslog["matches_definition"] is True
        assert rules["Device unreachable (SNMP)"]["device_source"]["from"] == "address_or_none"

    def test_a_line_rule_with_another_pattern_is_named_as_not_the_definition(self):
        """C166's first fix captured the IOS sequence number as the device."""
        wrong = G.device_source({}, ['sum by (device) ({job="x"} | regexp "(?P<device>\\\\d+): ")'])
        assert wrong["from"] == "line" and wrong["matches_definition"] is False
        assert "NOT the one definition" in wrong["why"]


class TestCompleteness:
    def test_a_rule_counting_more_instances_than_it_lists_is_refused(self):
        """Edit: drop one of Device unreachable's nine real instances."""
        view = load("rules_view")
        r = rule(view, "Device unreachable (SNMP)")
        r["alerts"] = r["alerts"][1:]
        with pytest.raises(G.PartialAnswer, match="counts 9 instances and lists 8"):
            parse(view)

    def test_a_next_page_token_is_refused(self):
        view = load("rules_view")
        view["data"]["groupNextToken"] = "abc"
        with pytest.raises(G.PartialAnswer, match="next-page token"):
            parse(view)

    def test_an_evaluator_that_stopped_is_its_own_state(self):
        """The same capture read four minutes later: 200, nothing firing,
        and nothing evaluated. It reads exactly like a healthy fleet."""
        v = parse(read_at=READ_AT + 240)
        assert {g["group"] for g in v["stalled_groups"]} == {"nmas-heartbeat", "1m"}
        assert parse(read_at=READ_AT + 60)["stalled_groups"] == []


class TestKindsAndTheJoin:
    def test_an_alerting_address_instance_is_a_condition_joined_to_its_fingerprint(self):
        """Edit: one real Device unreachable instance set Alerting, and the
        Alertmanager entry that carries its real labels."""
        view = load("rules_view")
        inst = next(a for a in rule(view, "Device unreachable (SNMP)")["alerts"]
                    if a["labels"]["instance"] == "10.255.1.11")
        inst["state"] = "Alerting"
        inst["activeAt"] = "2026-09-28T20:20:00Z"
        am = [{"fingerprint": "f1", "startsAt": "2026-09-28T20:22:00Z", "labels": dict(inst["labels"]),
               "status": {"state": "active", "silencedBy": []}}]
        (i,) = parse(view, am)["instances"]
        assert i["kind"] == "condition" and i["fingerprint"] == "f1"
        assert i["starts_at"] == "2026-09-28T20:22:00Z" and i["active_at"] == "2026-09-28T20:20:00Z"
        assert i["device_from"] == "address" and i["address"] == "10.255.1.11"
        assert "device" not in i, "an address is stored as an address, never a guessed name"

    def test_grafana_s_own_no_data_alert_is_no_data_never_a_condition(self):
        """C165: DatasourceNoData instances made "0 against 2" read as a
        disagreement. Edit: an Alertmanager entry of Grafana's own shape for
        a real rule."""
        am = [{"fingerprint": "f2", "startsAt": "2026-09-28T20:00:00Z",
               "labels": {"alertname": "DatasourceNoData", "rulename": "IP SLA probe failing",
                          "grafana_folder": "RCN Lab", "datasource_uid": "x", "ref_id": "A"},
               "status": {"state": "active"}}]
        v = parse(alerts=am)
        (i,) = v["instances"]
        assert i["kind"] == "no_data" and i["rule"] == "IP SLA probe failing"
        assert v["counts"]["no_data"] == 1 and v["counts"]["condition"] == 0
        assert v["alertmanager_only"] == 1


class TestTheRead:
    class Fake:
        def __init__(self, fail=None):
            self.asked, self.fail = [], fail

        def _get(self, path):
            self.asked.append(path)
            if path == self.fail:
                return {"ok": False, "error": "HTTP 403"}
            body = {G.RULER: load("ruler"), G.RULES_VIEW: load("rules_view"),
                    G.ALERTMANAGER: load("alertmanager"), G.SILENCES: load("silences")}[path]

            class Resp:
                def json(self):
                    return copy.deepcopy(body)
            return {"ok": True, "response": Resp()}

    def test_it_reads_the_four_endpoints_it_names(self):
        f = self.Fake()
        v = G.read(f)
        assert f.asked == [G.RULER, G.RULES_VIEW, G.ALERTMANAGER, G.SILENCES]
        # Grafana's four; Prometheus for acknowledged-within-a-band series (C433), which
        # this run has none of; and Mercury's own records and Loki for a lost telemetry
        # stream's past (the fix-it path's first step, modules/heal/seen_before.py), read
        # only while a lost-stream alert fires, which this quiet fleet has none of.
        grafana = [e for e in G.READER.endpoints
                   if not e.startswith(("Prometheus:", "Mercury's own records"))]
        assert set(grafana) == set(f.asked) and v["counts"]["rules"] == 16
        assert v["bands"] == {}
        assert (v.get("streams") or {}).get("state") == "read"
        assert v["streams"]["devices"] == {}

    def test_a_refusal_names_the_endpoint_and_is_a_failed_attempt(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        from modules import reader_job
        # C4718: Grafana refusing with 403 is Grafana answering, a failed read at its
        # interval, never rule 14's "not answering yet" (`reader_job.not_answering`).
        with pytest.raises(RuntimeError, match="rules.*HTTP 403") as got:
            G.read(self.Fake(fail=G.RULES_VIEW))
        assert not reader_job.not_answering(got.value)

    def test_c4718_grafana_not_answering_is_rule_14_s_and_it_waits_for_grafana(
            self, tmp_path, monkeypatch):
        from modules import reader_job
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        f = self.Fake()
        f._get = lambda path: {"ok": False, "not_answering": True,
                               "error": "Could not connect to http://[2001:db8::3]:3000"}
        with pytest.raises(RuntimeError, match="Could not connect") as got:
            G.read(f)
        assert reader_job.not_answering(got.value)
        assert G.READER.dependency is reader_job.GRAFANA

    def test_the_value_it_stores_carries_a_lost_streams_past(self, tmp_path, monkeypatch):
        """The fix-it path's first step (modules/heal/seen_before.py): with a lost-stream
        alert firing, the reader's own read keeps what Mercury's records say of it in the
        value it stores, so a page reads nothing more. Grafana answers with the captures
        (the 2026-10-26 rules view, r2's two real lost-stream instances set firing, and the
        ruler with the generator's rules for them); the alert history holds one past loss,
        written by the reader's own writer; the reader's dependency, the records' sources,
        is tests/test_seen_before.py's (the networks said, the clock fixed)."""
        # Imported here: tests/test_seen_before.py imports this module for its loaders.
        from tests import test_seen_before as T

        T.make_world(tmp_path, monkeypatch)
        T.past_loss()
        monkeypatch.setattr("modules.heal.seen_before.Sources", T.Src)
        view = T.history_load("rules_view")
        for sub in T.SUBS:
            inst = rule(view, f"NMAS telemetry stream lost: r2 subscription {sub}")
            inst["alerts"][0]["state"], inst["alerts"][0]["activeAt"] = T.FIRING, T.LOST_2
        bodies = {G.RULER: T.ruler_for("r2"), G.RULES_VIEW: view, G.ALERTMANAGER: [],
                  G.SILENCES: []}

        class Grafana:
            def _get(self, path):
                class Resp:
                    def json(self):
                        return copy.deepcopy(bodies[path])
                return {"ok": True, "response": Resp()}

        v = G.read(Grafana())
        streams = v.get("streams") or {}
        assert streams.get("state") == "read", streams
        assert streams["devices"]["r2"]["seen"]["state"] == "match"
        assert G.store_name() == T.STORE == G.READER.name

    def test_the_reader_is_declared_with_its_measured_interval(self):
        assert G.READER in R.readers() and G.READER.interval_seconds == 60
        assert "60 s" in G.READER.interval_basis and G.READER.invalidates == ("alerts",)


# ---------------------------------------------------------------------------
# The Needs attention source, from the cache
# ---------------------------------------------------------------------------

INVENTORY = [{"hostname": h, "ip": ip} for h, ip in (
    ("r1", "10.255.1.11"), ("r2", "10.255.1.12"), ("r3", "10.255.1.13"), ("r4", "10.255.1.14"),
    ("r6", "10.255.0.32"), ("s1", "10.255.1.21"), ("s2", "10.255.1.22"), ("s3", "10.255.1.23"),
    ("s4", "10.255.1.24"))]


def cached(value, value_at=READ_AT):
    return {"state": "ok", "why": "", "doc": {
        "endpoints": list(G.READER.endpoints), "stale_after_seconds": 180,
        "last_good": {"value": value, "value_at": R._iso(value_at)}}}


@pytest.fixture
def inventory(monkeypatch):
    from modules import device
    monkeypatch.setattr(device, "load_saved_devices", lambda *a, **k: list(INVENTORY))


def heartbeat_silence(view, devices, silence_at, phase):
    """Edit: each named device's real heartbeat instance set Alerting at the
    moment its OWN window runs out after one silence, its last heartbeat
    `phase[d]` seconds before the silence (a device heartbeats every 300 s)."""
    for d in devices:
        inst = rule(view, f"NMAS heartbeat missing: {d}")["alerts"][0]
        window = int(inst["labels"]["window_seconds"])
        inst["state"] = "Alerting"
        inst["activeAt"] = R._iso(silence_at - phase[d] + window)
    return view


class TestTheSource:
    def test_nothing_stored_is_an_unknown_row_never_nothing_firing(self):
        res = A.grafana_source(cached={"state": "absent", "doc": None, "why": "no reader has run"})
        assert res["state"] == "unreadable" and "not read yet" in res["rows"][0]["cause"]

    def test_the_quiet_capture_draws_no_row_and_says_what_it_read(self, inventory):
        res = A.grafana_source(cached=cached(parse()))
        assert res["rows"] == [] and res["stale_after_seconds"] == 180
        assert res["value_at"] == R._iso(READ_AT)
        assert "16 rule(s)" in res["checked"]
        # C1186: the no-data count says what it holds, never "silence by decision".
        assert re.search(r"\d+ instance\(s\) whose query now returns nothing, read as healthy "
                         r"by their rule's no-data setting \(a rule that returns a series only "
                         r"while failing, such as an IP SLA probe's, counts here each instance "
                         r"that failed and recovered\)", res["checked"]), res["checked"]

    def test_an_alert_on_an_address_names_the_device_and_where_it_came_from(self, inventory):
        view = load("rules_view")
        inst = next(a for a in rule(view, "Device unreachable (SNMP)")["alerts"]
                    if a["labels"]["instance"] == "10.255.1.11")
        inst["state"], inst["activeAt"] = "Alerting", "2026-09-28T20:20:00Z"
        (row,) = A.grafana_source(cached=cached(parse(view)))["rows"]
        assert row["what"] == "Device unreachable (SNMP) is alerting on r1"
        assert row["level"] == "danger" and row["devices"] == ["r1"]
        (m,) = row["operands"]["members"]
        assert m["device_from"] == "address" and "10.255.1.11" in m["device_note"]
        assert row["triage"] is None, "the slot 8.6's triage attaches to"

    def test_an_address_no_device_holds_is_said_never_guessed(self, inventory):
        view = load("rules_view")
        inst = next(a for a in rule(view, "Device unreachable (SNMP)")["alerts"]
                    if a["labels"]["instance"] == "10.255.1.11")
        inst["state"], inst["labels"]["instance"] = "Alerting", "192.0.2.9"
        (row,) = A.grafana_source(cached=cached(parse(view)))["rows"]
        assert row["devices"] == [] and "matches no device" in row["cause"]

    def test_one_silence_across_the_fleet_is_one_incident_whose_subject_is_the_pipeline(self, inventory):
        """8.6: per-device windows fire one outage hundreds of seconds apart,
        so grouping on startsAt would split it; on the onset it is one."""
        devices = ["r1", "r2", "r3", "r4", "r6", "s1", "s2", "s3", "s4"]
        phase = {d: (37 * i) % 300 for i, d in enumerate(devices)}
        view = heartbeat_silence(load("rules_view"), devices, READ_AT - 3000, phase)
        rows = A.grafana_source(cached=cached(parse(view)))["rows"]
        (incident,) = rows
        assert incident["what"] == "Every device's syslog heartbeat stopped at once"
        assert sorted(incident["devices"]) == sorted(devices)
        assert len(incident["operands"]["members"]) == 9
        starts = [time.mktime(time.strptime(m["onset"], "%Y-%m-%dT%H:%M:%SZ"))
                  for m in incident["operands"]["members"]]
        assert max(starts) - min(starts) <= A.INCIDENT_GAP_SECONDS

    def test_two_silences_further_apart_than_an_onset_s_uncertainty_are_two(self, inventory):
        view = heartbeat_silence(load("rules_view"), ["r1"], READ_AT - 3000, {"r1": 0})
        view = heartbeat_silence(view, ["s4"], READ_AT - 3000 + A.INCIDENT_GAP_SECONDS + 60,
                                 {"s4": 0})
        rows = A.grafana_source(cached=cached(parse(view)))["rows"]
        assert sorted(r["what"] for r in rows) == ["NMAS heartbeat missing: r1 is alerting on r1",
                                                   "NMAS heartbeat missing: s4 is alerting on s4"]

    def test_c2250_a_silent_device_s_heartbeat_and_unread_drift_fold_under_its_silence(
            self, inventory):
        """C2250 (PHASE8_PLAN 20.5): a device that stopped answering was three rows, its
        reachability, its Grafana heartbeat incident and its drift check's "could not be
        checked". The heartbeat row (the captured rules, r1's heartbeat rule alerting) and the
        unread drift fold under the not-answering row, each kept with its own level; another
        device's heartbeat, and a rule that is no heartbeat, stay rows of their own."""
        view = heartbeat_silence(load("rules_view"), ["r1"], READ_AT - 3000, {"r1": 0})
        view = heartbeat_silence(view, ["s4"], READ_AT - 3000 + A.INCIDENT_GAP_SECONDS + 60,
                                 {"s4": 0})
        rows = A.grafana_source(cached=cached(parse(view)))["rows"]
        assert all(m["heartbeat"] for r in rows for m in r["operands"]["members"])
        r1 = next(r for r in rows if r["devices"] == ["r1"])
        s4 = next(r for r in rows if r["devices"] == ["s4"])
        down = A.row(source="reachability", kind="not-answering", key="not-answering",
                     level="danger", what="r1 is not reachable", cause="3 misses",
                     action={"label": "Check its path"}, devices=["r1"], since=READ_AT - 2900)
        unread = A.row(source="drift", kind="unreachable", key="Default:unreachable:r1",
                       level="warning", what="r1 could not be checked for drift",
                       cause="no answer", action={"label": "Check the device answers"},
                       devices=["r1"], since=READ_AT - 2800)
        other = dict(r1, id="grafana:incident:other", operands={"members": [
            dict(r1["operands"]["members"][0], heartbeat=False)]})
        got = A._fold_silent_devices([down, r1, unread, s4, other])
        assert got == [down, s4, other], [r["what"] for r in got]
        assert down["folded"] == [r1, unread] and down["folded_silence"] == 2
        assert {r["silence_of"] for r in down["folded"]} == {down["id"]}
        assert [r["level"] for r in down["folded"]] == [r1["level"], "warning"]

    def test_c2250_a_silent_device_s_row_takes_its_most_severe_level(self, inventory):
        view = heartbeat_silence(load("rules_view"), ["r1"], READ_AT - 3000, {"r1": 0})
        (r1,) = A.grafana_source(cached=cached(parse(view)))["rows"]
        r1 = dict(r1, level="danger")
        down = A.row(source="reachability", kind="not-answering", key="not-answering",
                     level="warning", what="r1 is not reachable", cause="3 misses",
                     action={"label": "Check its path"}, devices=["r1"], since=READ_AT - 2900)
        assert A._fold_silent_devices([down, r1]) == [down] and down["level"] == "danger"

    def test_a_rule_in_no_data_is_a_row_with_no_instance_needed(self, inventory):
        view = load("rules_view")
        rule(view, "Interface error rate elevated")["health"] = "nodata"
        (row,) = A.grafana_source(cached=cached(parse(view)))["rows"]
        assert row["what"] == "Interface error rate elevated reads no data"
        assert "unknown" in row["cause"] and row["level"] == "warning"

    def test_a_stalled_evaluator_is_a_danger_row(self, inventory):
        rows = A.grafana_source(cached=cached(parse(read_at=READ_AT + 240)))["rows"]
        assert {r["what"] for r in rows} == {"Grafana has stopped evaluating nmas-heartbeat",
                                             "Grafana has stopped evaluating 1m"}
        assert {r["level"] for r in rows} == {"danger"}

    def test_the_floor_names_an_inventory_device_with_no_heartbeat_rule_the_reader_sees(
            self, monkeypatch):
        from modules import device
        monkeypatch.setattr(device, "load_saved_devices",
                            lambda *a, **k: INVENTORY + [{"hostname": "r7", "ip": "10.255.0.40"}])
        (row,) = A.grafana_source(cached=cached(parse()))["rows"]
        assert row["id"] == "grafana:heartbeat-floor" and row["devices"] == ["r7"]
        assert "cannot see it" in row["cause"]

    def test_an_alert_for_a_device_that_left_is_named_as_that(self, monkeypatch):
        from modules import device
        monkeypatch.setattr(device, "load_saved_devices",
                            lambda *a, **k: [d for d in INVENTORY if d["hostname"] != "r6"])
        view = heartbeat_silence(load("rules_view"), ["r6"], READ_AT - 3000, {"r6": 0})
        (row,) = [r for r in A.grafana_source(cached=cached(parse(view)))["rows"]
                  if r["id"].startswith("grafana:incident")]
        assert "NOT in the inventory" in row["cause"]


class TestThePanelDrawsMembers:
    def test_each_member_with_its_device_origin_and_onset_basis(self, inventory, monkeypatch):
        devices = ["r1", "r2", "r3", "r4", "r6", "s1", "s2", "s3", "s4"]
        view = heartbeat_silence(load("rules_view"), devices, READ_AT - 3000,
                                 {d: 0 for d in devices})
        monkeypatch.setattr(A, "SOURCES", (lambda: A.grafana_source(cached=cached(parse(view))),))
        page = A.needs_attention()
        from tests.test_needs_attention import _panel
        html = _panel(page)
        # v2's member line carries its provenance on hover (a `title`, C1277), so the element is
        # matched by its tag with any attributes; still exactly one per member.
        import re
        assert len(re.findall(r"<li(?: [^>]*)?>NMAS heartbeat missing:", html)) == 9
        assert "from the rule&#39;s device label" in html or "from the rule's device label" in html
        assert "minus the rule" in html and "[object Object]" not in html


class TestAStoppedStreamsOnset:
    """C2188: a telemetry absence fires its rule's `detect_seconds` after the stream stopped
    (Telegraf's exporter keeps the series that long past the device's last sample, then the
    rule's window passes; measured 2026-12-11 on the NMAS host over 61 recorded firings: the
    rule fired 115 to 145 s after Prometheus's last sample, the exporter's 90 s before that), so
    its onset is the alert's start less that label, as a heartbeat's is less its window."""

    START = "2026-11-08T20:04:00Z"

    def test_its_onset_is_the_alert_s_start_less_its_detection_time(self):
        inst = {"active_at": self.START, "window_seconds": None,
                "labels": {"nmas": "telemetry", "device": "r7", "subscription": "101",
                           "detect_seconds": "180"}}
        onset, basis = A._onset(inst)
        assert onset == A._ts(self.START) - 180, (onset, basis)
        assert "180 s" in basis and "stopped stream" in basis, basis

    def test_a_rule_without_the_label_keeps_when_its_condition_first_held(self):
        inst = {"active_at": self.START, "window_seconds": None,
                "labels": {"nmas": "telemetry", "device": "r7", "subscription": "101"}}
        assert A._onset(inst) == (A._ts(self.START), "when the condition first held")

    def test_a_heartbeat_s_window_still_wins(self):
        inst = {"active_at": self.START, "window_seconds": 600,
                "labels": {"window_seconds": "600", "detect_seconds": "180"}}
        onset, basis = A._onset(inst)
        assert onset == A._ts(self.START) - 600 and "600 s window" in basis, (onset, basis)


# ---------------------------------------------------------------------------
# Silences set in Grafana: who and until when (the operator, 2026-09-30)
# ---------------------------------------------------------------------------
#
# The REAL silence list, read 2026-09-30 through the app's integration, was
# empty (tests/fixtures/grafana/silences.json), so no real silence object has
# been captured yet. The one below is the Alertmanager v2 API's
# `gettableSilence` shape (id, status.state, createdBy, comment, startsAt,
# endsAt, matchers), PROVISIONAL until the staged capture (NSOT_STAGE7_PLAN,
# "Staged runs": the operator silences the syslog test alert and
# `nmas-capture-grafana-alerts` records it). That capture replaces this
# object with a real one; until then these tests say which shape they assume.

SILENCE_ID = "8f1c2d3e-0000-4000-8000-000000000001"
SILENCE = {"id": SILENCE_ID, "status": {"state": "active"}, "updatedAt": "2026-09-30T10:00:00Z",
           "createdBy": "operator@example.com", "comment": "send log 2 test <b>",
           "startsAt": "2026-09-30T10:00:00Z", "endsAt": "2026-09-30T10:15:00Z",
           "matchers": [{"name": "alertname", "value": "Critical syslog received",
                         "isRegex": False, "isEqual": True}]}


def silenced_syslog(ids=(SILENCE_ID,)):
    """Edit: the real `Critical syslog received` instance set Alerting for s4
    (the device from the line, as the rule's regexp extracts it), and the
    Alertmanager entry carrying its labels, suppressed by `ids`."""
    view = load("rules_view")
    inst = rule(view, "Critical syslog received")["alerts"][0]
    inst["state"], inst["activeAt"] = "Alerting", "2026-09-30T09:59:00Z"
    inst["labels"]["device"] = "s4"
    am = [{"fingerprint": "f9", "startsAt": "2026-09-30T09:59:30Z",
           "labels": dict(inst["labels"]),
           "status": {"state": "suppressed", "silencedBy": list(ids)}}]
    return view, am


class TestSilences:
    def test_the_real_silence_list_was_read_and_was_empty(self):
        assert load("silences") == [], "the capture of 2026-09-30: nothing silenced"

    def test_a_silenced_instance_carries_who_until_when_and_why(self):
        view, am = silenced_syslog()
        v = G.parse(load("ruler"), view, am, READ_AT, silences=[SILENCE])
        (i,) = v["instances"]
        (s,) = i["silences"]
        assert s["created_by"] == "operator@example.com" and s["ends_at"] == "2026-09-30T10:15:00Z"
        assert s["comment"] == "send log 2 test <b>" and s["state"] == "active"
        assert s["matchers"] == ["alertname=Critical syslog received"]
        assert i["silenced_by"] == [SILENCE_ID] and v["counts"]["silenced"] == 1
        assert v["silences"] == [s] and v["silences_read"] is True

    def test_an_id_the_list_does_not_hold_is_kept_and_unresolved_never_dropped(self):
        view, am = silenced_syslog(ids=["gone"])
        v = G.parse(load("ruler"), view, am, READ_AT, silences=[SILENCE])
        assert v["instances"][0]["silences"] == [{"id": "gone", "unresolved": True}]

    def test_a_list_not_read_leaves_every_silence_unresolved_and_says_so(self):
        view, am = silenced_syslog()
        v = G.parse(load("ruler"), view, am, READ_AT)
        assert v["instances"][0]["silences"] == [{"id": SILENCE_ID, "unresolved": True}]
        assert v["silences_read"] is False

    def test_an_expired_silence_decides_nothing(self):
        expired = dict(SILENCE, id="old", status={"state": "expired"})
        pending = dict(SILENCE, id="later", status={"state": "pending"})
        v = G.parse(load("ruler"), load("rules_view"), [], READ_AT,
                    silences=[SILENCE, expired, pending])
        assert sorted(s["id"] for s in v["silences"]) == sorted([SILENCE_ID, "later"])

    def test_a_negative_and_regex_matcher_is_written_as_grafana_means_it(self):
        s = G._silence(dict(SILENCE, matchers=[
            {"name": "device", "value": "s.*", "isRegex": True, "isEqual": True},
            {"name": "severity", "value": "info", "isRegex": False, "isEqual": False}]))
        assert s["matchers"] == ["device=~s.*", "severity!=info"]


def _quiet(monkeypatch):
    """What drawing v2's Needs attention must leave as it was: every file of the store
    (test_explain_beta's `_files` over `config.DATA_DIR`) and Grafana unasked, the reader's
    `read` recording each call made while the panel draws from the value it holds."""
    import pathlib

    from tests.test_explain_beta import _files
    calls = []
    real = G.read
    monkeypatch.setattr(G, "read", lambda *a, **k: calls.append(a) or real(*a, **k))
    return lambda: (_files(pathlib.Path(config.DATA_DIR)), list(calls))


class TestASilenceStaysARow:
    def test_the_row_keeps_its_level_and_says_who_silenced_it_until_when(self, inventory):
        view, am = silenced_syslog()
        (row,) = A.grafana_source(cached=cached(
            G.parse(load("ruler"), view, am, READ_AT, silences=[SILENCE])))["rows"]
        assert row["level"] == "danger", "a silence hides nothing here"
        assert row["what"].endswith("(silenced in Grafana)")
        assert ("silenced in Grafana by operator@example.com until 2026-09-30T10:15:00Z"
                in row["cause"])
        assert row["operands"]["members"][0]["silences"][0]["created_by"] == "operator@example.com"

    def test_an_unresolved_silence_is_named_by_its_id(self, inventory):
        view, am = silenced_syslog(ids=["gone"])
        (row,) = A.grafana_source(cached=cached(
            G.parse(load("ruler"), view, am, READ_AT, silences=[])))["rows"]
        assert "silence gone, whose author and end" in row["cause"]

    def test_an_unsilenced_alert_says_nothing_about_silences(self, inventory):
        """The control: the words appear only when a silence does."""
        view, am = silenced_syslog(ids=[])
        (row,) = A.grafana_source(cached=cached(
            G.parse(load("ruler"), view, am, READ_AT, silences=[SILENCE])))["rows"]
        assert "silenced" not in row["what"] and "silenced" not in row["cause"]

    def test_the_shipped_panel_draws_it_and_escapes_the_comment(self, inventory, monkeypatch):
        view, am = silenced_syslog()
        value = G.parse(load("ruler"), view, am, READ_AT, silences=[SILENCE])
        monkeypatch.setattr(A, "SOURCES", (lambda: A.grafana_source(cached=cached(value)),))
        from tests.test_needs_attention import _panel
        html = _panel(A.needs_attention())
        # Board E2a: the silence's author by display name, the part before the "@"; its end by
        # the one clock, the UTC instant on the hover.
        assert ('<strong>silenced in Grafana</strong> by operator until <time class="clock" '
                'datetime="2026-09-30T10:15:00Z" data-clock="date" '
                'title="2026-09-30 10:15:00 UTC">') in html
        assert "send log 2 test &lt;b&gt;" in html and "test <b>" not in html

    def test_v2s_panel_draws_it_on_the_member_and_escapes_the_comment(self, inventory,
                                                                       monkeypatch):
        """C1277: v2's Needs attention (GET /v2/attention, the route the landing page
        re-fetches) draws the silence on the member it covers as today's panel did: who,
        until when and the comment, escaped, so a silenced alert never reads as one firing
        unattended."""
        view, am = silenced_syslog()
        value = G.parse(load("ruler"), view, am, READ_AT, silences=[SILENCE])
        monkeypatch.setattr(A, "SOURCES", (lambda: A.grafana_source(cached=cached(value)),))
        import app as APP
        left = _quiet(monkeypatch)
        kept = left()
        html = APP.app.test_client().get("/v2/attention").get_data(as_text=True)
        assert left() == kept, "drawing Needs attention wrote in the store or asked Grafana"
        members = html[html.index('<ul class="att-members">'):]
        members = members[:members.index("</ul>")]
        # Board E2a: the silence's author by display name, the part before the "@".
        assert ('<strong>silenced in Grafana</strong> by operator until <time class="clock" '
                'datetime="2026-09-30T10:15:00Z" data-clock="date" '
                'title="2026-09-30 10:15:00 UTC">') in members, members
        assert "(&ldquo;send log 2 test &lt;b&gt;&rdquo;)" in members, members
        assert "test <b>" not in html
        # Its onset and the basis for it, as today's panel drew them beside the silence.
        (member,) = A.grafana_source(cached=cached(value))["rows"][0]["operands"]["members"]
        assert f'; onset <time class="stamp" datetime="{member["onset"]}"' in members, members
        from html import unescape
        assert unescape(members).count(f'({member["onset_basis"]})') == 1, members

    def test_v2s_panel_names_an_unresolved_silence_by_its_id(self, inventory, monkeypatch):
        view, am = silenced_syslog(ids=["gone"])
        value = G.parse(load("ruler"), view, am, READ_AT, silences=[])
        monkeypatch.setattr(A, "SOURCES", (lambda: A.grafana_source(cached=cached(value)),))
        import app as APP
        left = _quiet(monkeypatch)
        kept = left()
        html = APP.app.test_client().get("/v2/attention").get_data(as_text=True)
        assert left() == kept, "drawing Needs attention wrote in the store or asked Grafana"
        assert ("<strong>silenced in Grafana</strong> by silence gone, whose author and end "
                "Grafana did not return") in html, html

    def test_v2s_panel_says_nothing_of_a_silence_on_an_unsilenced_alert(self, inventory,
                                                                       monkeypatch):
        """The control: the member draws a silence only when one covers it."""
        view, am = silenced_syslog(ids=[])
        value = G.parse(load("ruler"), view, am, READ_AT, silences=[SILENCE])
        monkeypatch.setattr(A, "SOURCES", (lambda: A.grafana_source(cached=cached(value)),))
        import app as APP
        left = _quiet(monkeypatch)
        kept = left()
        html = APP.app.test_client().get("/v2/attention").get_data(as_text=True)
        assert left() == kept, "drawing Needs attention wrote in the store or asked Grafana"
        assert '<ul class="att-members">' in html and "silenced in Grafana" not in html
