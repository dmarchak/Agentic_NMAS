"""History › Export (Lab 9 B5; modules/history_export.py; board H of docs/boards/lab9-sdn.html):
the call and cost log and the false-positive and failure log, each as CSV and JSON.

The records are made by their own writers: AI calls through the real gateway (SDN › Flows'
analyst, `tests/test_sdn_analyst.py`'s world: hosted AI allowed, a key, a fake provider) and the
ledger's own `calls.record` for a background job's call and an evaluation's; SDN responses by
`loop.propose` and `loop.resolve`, the protected refusal in the real guard's words; flow
operations by the real `flow_ops.apply` over `tests/test_sdn_flow_ops.py`'s fake Ryu (a write
the switch ignored, so Verify fails; a write the controller refused); a planted issue missed by a
real analysis (and every analysis in a range, B1's and the trace tool's, C2945); B3's
false-positive run kept by the real `false_positives.keep` over RC-TCP (C2946) and B4's wrong
runs by the real `b4_eval.run` with two plain-function arms (C2943); a classify_threat case
recording's misses by `scripts/nmas-sdn-cases`' real `record` and `keep` with a fake classifier
(C2954); an answer said wrong by
`feedback.say` and its review.

- **Calls:** every call in the range, one row each, oldest first, with its trigger (a person, a
  background job), outcome (ok, refused by validation, refused at a cap), tokens, dollars and
  History link; a total per UTC day and per feature; the dollars the ledger's, summed by day.
  One network's log holds the calls that name it; the others are counted, never dropped unsaid.
- **Failures:** each source its row, kind, reason, who and record link; a protected refusal
  named as one; what a rollback achieved; the network's own rows only on its log.
- **Bounded:** 31 days a range, 32 refused naming its length, on the page and the download.
- **Masked:** a secret planted in a call's text and a dismissal's reason never leaves.
- **Files:** each opens with its log, range, network, when and who.
- **Reads only:** the page and every download write nothing.
- **The page:** History links it; an empty range says so; IPv4 and IPv6 addresses kept whole.
"""
import csv
import io
import json
import os
import time

import pytest

from modules import history_export as X
from modules.ai import calls
from modules.sdn import loop as LP
from tests.ai_person import PERSON, pressed_by
from tests.test_device_v2 import _get, lab  # noqa: F401 (the fixture)
from tests.test_sdn_analyst import (OVS3, analyse, answer, finding, snap_of,  # noqa: F401
                                    world)
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture)
from tests.test_sdn_flow_ops import ask, ctl, drop, run  # noqa: F401 (the fixture)

NET = "Default"
#: PERSON as a file names them (board E2a): by display name, the part before the "@".
SHOWN = PERSON.split("@")[0]
URL_SECRET = "SeCrEt-Tok3n"
PLANTED = f"fatal: https://x-access-token:{URL_SECRET}@example.invalid/o/r.git denied"


def _day(offset=0):
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + offset * 86400))


TODAY, YESTERDAY = _day(), _day(-1)


@pytest.fixture(autouse=True)
def _days_of_the_run():
    """TODAY and YESTERDAY as each test begins, never as the module was imported: CI #2618
    collected this file before midnight UTC and ran it after, so every row dated "today" was
    the day before the code's own today, and 24 tests failed together."""
    global TODAY, YESTERDAY
    TODAY, YESTERDAY = _day(), _day(-1)


def _stamp(day, hms):
    return f"{day}T{hms}Z"


def _background_call(day, *, cost=0.002, verdict="ok", network="default", detail=""):
    """A background job's call as the gateway records it (`gateway._prepared` and `_received`'s
    fields), through the ledger's own writer."""
    return calls.record({
        "id": calls.new_id(), "at": _stamp(day, "10:00:00"), "feature": "sdn_classify",
        "actor": "job:sdn-loop-default-1", "model": "claude-haiku-5-5",
        "prompt": "sdn_classify.v3", "schema": "sdn_classify.v3", "detail": detail,
        "cost_usd": cost, "subject": {"kind": "sdn_detection", "id": "k1", "rule": "scan",
                                      "devices": []},
        "trigger": {"kind": "background", "feature": "sdn_classify",
                    "job": "sdn-loop-default-1", "network": network,
                    "finding": {"kind": "detection", "id": "k1"}},
        "tokens": {"input_tokens": 1000, "output_tokens": 50, "cache_read_input_tokens": 200,
                   "cache_creation_input_tokens": 0},
        "latency_s": 1.5, "verdict": verdict})


def _analyst_calls(world):  # noqa: F811
    """Three of the analyst's calls as a person, through the real gateway: one answered, one
    whose answer is not its schema (refused by validation), one refused at the day cap."""
    from modules.settings_schema import write_settings

    snap = snap_of(world)
    world.answer = answer(finding([f"port:ctl-1:{OVS3}:3"]))
    ok = analyse(world, snap)
    world.raw = "the network looks fine"
    bad = analyse(world, snap)
    world.raw = None
    assert write_settings({"ai_cap_usd_per_day": 0.0001})["ok"]
    capped = analyse(world, snap)
    assert write_settings({"ai_cap_usd_per_day": 1.50})["ok"]
    assert ok["ok"] and bad["error"] == "schema" and capped["error"] == "over_cap"
    return ok, bad, capped


def _rows(text):
    return list(csv.reader(io.StringIO(text)))


# ── the call and cost log ───────────────────────────────────────────────────────────────────

def test_every_call_is_a_row_with_its_trigger_outcome_and_link(world):  # noqa: F811
    bg = _background_call(YESTERDAY)
    ok, bad, capped = _analyst_calls(world)
    got = X.calls(X.EVERY, YESTERDAY, TODAY)
    assert got["ok"] and got["cut"] == 0
    by = {r["call"]: r for r in got["rows"]}
    assert [r["call"] for r in got["rows"]] == [bg["id"], ok["call_id"], bad["call_id"],
                                                capped["call_id"]]
    b = by[bg["id"]]
    assert (b["trigger"], b["network"], b["outcome"], b["day"]) == (
        "background", "default", "ok", YESTERDAY)
    assert b["by"] == "job sdn-loop-default-1 (sdn_classify, finding detection k1)"
    assert (b["tokens_in"], b["tokens_out"], b["cache_read"], b["usd"]) == (1000, 50, 200, 0.002)
    assert b["link"] == f"/v2/history?call={bg['id']}&since="
    a = by[ok["call_id"]]
    assert (a["trigger"], a["by"], a["feature"], a["model"], a["prompt"]) == (
        "person", PERSON, "sdn_analyse", "claude-haiku-5-5", "sdn_analyse.v1")
    # C2942: a person's call records the network it names, so it is listed under it.
    assert a["network"] == "default" and a["outcome"] == "ok" and a["usd"] > 0
    assert a["then"].startswith("shown: 1 findings")
    assert by[bad["call_id"]]["outcome"] == "refused by validation"
    assert by[bad["call_id"]]["verdict"] == "schema" and by[bad["call_id"]]["tokens_in"] == 6000
    assert by[capped["call_id"]]["outcome"] == "refused at a cap"
    # The ledger's own figures, summed by UTC day: the state, read again here.
    ledger = {r["id"]: float(r.get("cost_usd") or 0) for r in calls.read()["rows"]}
    assert got["summary"]["usd"] == pytest.approx(sum(ledger.values()))
    days = {d["day"]: d for d in got["by_day"]}
    assert set(days) == {YESTERDAY, TODAY}
    assert days[YESTERDAY]["calls"] == 1 and days[YESTERDAY]["usd"] == pytest.approx(0.002)
    assert days[TODAY]["calls"] == 3 and days[TODAY]["validation"] == 1
    assert days[TODAY]["cap"] == 1 and days[TODAY]["ok"] == 1
    feats = {f["feature"]: f for f in got["by_feature"]}
    assert feats["sdn_analyse"]["calls"] == 3 and feats["sdn_classify"]["calls"] == 1
    s = got["summary"]
    assert (s["calls"], s["ok"], s["validation"], s["cap"]) == (4, 2, 1, 1)
    assert X.calls_words(s) == (f"4 calls · ${s['usd']:.4f} · 1 refused by validation · "
                                "1 refused at a cap")


def test_one_network_s_log_holds_its_calls_and_counts_the_rest(world):  # noqa: F811
    bg = _background_call(TODAY)
    branch = _background_call(TODAY, network="branch")
    ok, bad, capped = _analyst_calls(world)
    got = X.calls(NET, YESTERDAY, TODAY)
    # C2942: the person's three calls name Default, answered or refused, so they are its own.
    assert sorted(r["call"] for r in got["rows"]) == sorted(
        [bg["id"], ok["call_id"], bad["call_id"], capped["call_id"]])
    assert [r["call"] for r in X.calls("Branch", YESTERDAY, TODAY)["rows"]] == [branch["id"]]
    assert X.calls(X.EVERY, YESTERDAY, TODAY)["unattributed"] == 0
    assert len(calls.read()["rows"]) == 5


def test_a_range_is_read_in_the_zone_given_its_clock_change_included():
    """C3485: the days are the viewer's: 2026-11-01 in America/Denver runs from its midnight in
    MDT (06:00 UTC) to the next in MST (07:00 UTC), 25 hours, and an instant is on the day its
    zone says; without a zone the range stays UTC's, as before."""
    from zoneinfo import ZoneInfo
    den = ZoneInfo("America/Denver")
    rng = X.parse_range("2026-11-01", "2026-11-01", zone=den)
    assert rng["ok"] and rng["zone"] == "America/Denver"
    assert X._iso(rng["from_s"]) == "2026-11-01T06:00:00Z"
    assert X._iso(rng["to_s"]) == "2026-11-02T07:00:00Z", "25 hours: the clock went back"
    assert X._day("2026-11-02T03:00:00Z", den) == "2026-11-01", "21:00 MST is still the 1st"
    utc = X.parse_range("2026-11-01", "2026-11-01")
    assert (X._iso(utc["from_s"]), utc["zone"]) == ("2026-11-01T00:00:00Z", "UTC")


def test_a_range_past_31_days_is_refused_naming_its_length(world):  # noqa: F811
    _background_call(TODAY)
    long = X.calls(X.EVERY, _day(-31), TODAY)
    assert not long["ok"] and long["rows"] == []
    assert f"the range {_day(-31)} to {TODAY} is 32 days" in long["error"]
    assert "at most 31" in long["error"]
    assert X.calls(X.EVERY, _day(-30), TODAY)["ok"]
    assert "is after To" in X.failures(X.EVERY, TODAY, YESTERDAY)["error"]
    assert "is not a day" in X.calls(X.EVERY, "2026-13-01", TODAY)["error"]
    assert len(calls.read()["rows"]) == 1


def test_a_file_past_its_cap_says_how_many_it_left_out(world, monkeypatch):  # noqa: F811
    for _ in range(3):
        _background_call(TODAY, cost=0.001)
    monkeypatch.setattr(X, "MAX_ROWS", 2)
    got = X.calls(X.EVERY, TODAY, TODAY)
    assert len(got["rows"]) == 2 and got["cut"] == 1 and got["summary"]["calls"] == 3
    text = X.to_csv("calls", got, by=PERSON)
    assert ["# rows left out", "1 past the first 2; the totals count every row in the range"] \
        in _rows(text)
    assert len(calls.read()["rows"]) == 3


# ── the false-positive and failure log ──────────────────────────────────────────────────────

def _detection(key, source, words):
    return {"key": key, "rule": "scan", "title": "SDN scan", "network": NET,
            "connection": "lab", "dpid": 1, "dpid_hex": "0000000000000001", "source": source,
            "targets": [], "words": words, "subject": {"kind": "source", "value": source}}


def _protected_words():
    """The guard's own refusal of a response covering the control channel (C2022)."""
    from modules import protected

    return protected.flow_refusal({"state": "ok", "classes": []},
                                  [{"do": "add_flow", "flow": {"match": {"eth_type": 0x88CC}}}],
                                  1, {"url": "http://192.0.2.10:8080"}, writer="response")


def _responses(now):
    one = LP.propose(NET, _detection("k4", "192.0.2.66", "192.0.2.66 reached 25 ports"),
                     "drop_source", "low", why="HITL", now=now)
    LP.resolve(NET, one["id"], "dismissed", actor="op@example.com", actor_verified="access",
               why="normal traffic: the nightly backup", now=now + 1)
    two = LP.propose(NET, _detection("k6", "2001:db8::66", "2001:db8::66 reached 30 ports"),
                     "drop_source", "low", why="HITL", now=now + 2)
    LP.resolve(NET, two["id"], "dismissed", actor="op@example.com", actor_verified="access",
               why="normal traffic: the nightly backup", now=now + 3)
    refused = LP.propose(NET, _detection("k7", "198.51.100.7", "198.51.100.7 reached 40 ports"),
                         "drop_source", "low", why="HITL", now=now + 4,
                         classified="AI classification refused: it cited evidence the pack "
                                    "does not hold",
                         refused_call="ai-0123456789abcdef")
    guarded = LP.propose(NET, _detection("k8", "198.51.100.8", "198.51.100.8 reached 50 ports"),
                         "drop_source", "low", why="HITL", now=now + 5,
                         auto_failed=f"AUTO could not preview drop_source: {_protected_words()}")
    other = LP.propose(NET, _detection("k9", "198.51.100.9", "198.51.100.9 reached 60 ports"),
                       "drop_source", "low", why="HITL", now=now + 6,
                       auto_failed="AUTO could not preview drop_source: the controller did "
                                   "not answer")
    return one, two, refused, guarded, other


def test_every_dismissal_refusal_and_auto_failure_is_a_row(world):  # noqa: F811
    now = time.time() - 60
    one, two, refused, guarded, other = _responses(now)
    got = X.failures(NET, YESTERDAY, TODAY)
    assert got["ok"] and got["errors"] == []
    kinds = [(r["kind"], r["outcome"].rsplit("(", 1)[-1].rstrip(")")) for r in got["rows"]]
    assert kinds == [("dismissed", one["id"]), ("dismissed", two["id"]),
                     ("classification_refused", refused["id"]),
                     ("protected_refusal", guarded["id"]), ("auto_failed", other["id"])]
    d4, d6, c, p, a = got["rows"]
    assert d4["what"] == "SDN scan on 0000000000000001: 192.0.2.66 reached 25 ports"
    assert d6["what"] == "SDN scan on 0000000000000001: 2001:db8::66 reached 30 ports"
    assert (d4["reason"], d4["who"]) == ("normal traffic: the nightly backup", "op@example.com")
    assert d4["record"] == "/v2/sdn/responses?list=Default"
    assert c["got"] == "AI call ai-0123456789abcdef"
    assert c["record"] == "/v2/history?call=ai-0123456789abcdef&since="
    assert "the control channel" in p["reason"] and p["who"] == "AUTO"
    assert a["reason"].endswith("the controller did not answer")
    assert X.failures_words(got) == (
        "2 SDN detections dismissed (2 “normal traffic: the nightly backup”) · "
        "1 classification refused by the check · 1 protected-flow refusal · "
        "1 response AUTO could not send")
    assert X.failures("Branch", YESTERDAY, TODAY)["rows"] == [], "another network's rows"
    assert len(LP.responses_record(NET)["rows"]) == 7


def test_a_failed_verify_and_a_refused_request_say_what_the_rollback_achieved(ctl):  # noqa: F811
    ctl.ignore = {"/stats/flowentry/add"}
    _p, ignored = run(ctl, ask(drop(src="192.0.2.77")))
    ctl.ignore, ctl.fail = set(), {"/stats/flowentry/add": 400}
    six = drop()
    six["flow"]["match"] = {"eth_type": 0x86DD, "ipv6_src": "2001:db8::77"}
    _p, refused = run(ctl, ask(six))
    assert ignored["outcome"] == refused["outcome"] == "rolled_back"
    got = X.failures(NET, YESTERDAY, TODAY)
    v, s = got["rows"]
    assert (v["kind"], v["case"]) == ("verify_failed", ignored["id"])
    assert v["reason"].startswith("Verify failed: no flow with cookie")
    assert v["outcome"] == ("rolled back: 1 of 1 undo request sent, 1 of 1 read back as before")
    assert v["who"] == "op@example.com" and "192.0.2.77" in v["what"]
    assert v["record"] == f"/v2/history?list=Default&kind=sdn&on={TODAY}&since="
    assert (s["kind"], s["case"]) == ("send_failed", refused["id"])
    assert "the controller refused request 1 of 1" in s["reason"]
    assert s["outcome"].startswith("rolled back: no rollback: nothing had landed")
    assert "2001:db8::77" in s["what"]
    assert X.failures(X.EVERY, YESTERDAY, TODAY)["rows"] == got["rows"]


def test_a_planted_miss_an_evaluation_false_positive_and_an_answer_said_wrong(world):  # noqa: F811
    from modules.ai import feedback
    from modules.sdn import analyst as AN

    snap = snap_of(world)
    assert AN.add_planted(NET, "A stale drop", f"drop:ctl-1:{OVS3}:*", actor=PERSON,
                          why="its count is zero")["ok"]
    world.answer = answer(finding([f"port:ctl-1:{OVS3}:3"]))
    ok = analyse(world, snap)
    fp = calls.record({
        "id": calls.new_id(), "feature": "sdn_classify", "actor": "evaluation:normal-1",
        "model": "claude-haiku-5-5", "prompt": "sdn_classify.v3", "cost_usd": 0.001,
        "subject": {"kind": "sdn_collection", "id": "2026-11-09T10:00:00Z", "rule": "",
                    "devices": []},
        "trigger": {"kind": "evaluation", "run": "normal-1"},
        "tokens": {"input_tokens": 900, "output_tokens": 40}, "verdict": "ok",
        "output": {"threat_detected": True, "threat_type": "port_scan", "severity": "low",
                   "reasoning": "many ports from 192.0.2.5"}})
    with pressed_by(PERSON):
        said = feedback.say(ok["call_id"], feedback.NO, why="missed",
                            words="it missed the stale drop flow on switch three")
        feedback.review(said["id"], feedback.DISMISSED,
                        reason="the drop was planted after the collection ran")
    got = X.failures(X.EVERY, YESTERDAY, TODAY)
    by = {r["kind"]: r for r in got["rows"]}
    assert set(by) == {"planted_missed", "evaluation_miss", "answer_wrong"}
    m = by["planted_missed"]
    assert (m["case"], m["got"], m["reason"]) == ("A stale drop", "missed", "its count is zero")
    assert m["expected"] == f"found by evidence drop:ctl-1:{OVS3}:*"
    assert m["outcome"] == f"missed by analysis {ok['id']}"
    e = by["evaluation_miss"]
    assert (e["case"], e["got"], e["who"]) == ("2026-11-09T10:00:00Z", "port_scan, severity low",
                                               "run normal-1")
    assert e["record"] == f"/v2/history?call={fp['id']}&since="
    w = by["answer_wrong"]
    assert w["reason"] == "it missed the stale drop flow on switch three"
    assert w["outcome"].startswith(f"dismissed by {PERSON} at ")
    assert w["outcome"].endswith(": the drop was planted after the collection ran")
    assert w["record"] == f"/v2/history?call={ok['call_id']}&since="
    # C2942: the answer said wrong was a person's call naming Default, so it is Default's too.
    assert [r["kind"] for r in X.failures(NET, YESTERDAY, TODAY)["rows"]] == [
        "planted_missed", "answer_wrong"]
    assert len(feedback.read()["rows"]) == 2


def test_every_analysis_s_misses_are_rows_each_linking_its_analysis(world):  # noqa: F811
    """C2945: each analysis in the range, B1's and the trace tool's, its own planted misses;
    an analysis before the range left out; an issue planted after an analysis not its miss."""
    from modules.ai import sdn_analyst_tools as AT
    from modules.ai import triggers
    from modules.sdn import analyst as AN

    now = time.time()
    snap = snap_of(world)
    assert AN.add_planted(NET, "A stale drop", f"drop:ctl-1:{OVS3}:*", actor=PERSON,
                          why="its count is zero", now=now - 10 * 86400)["ok"]
    world.answer = answer(finding([f"port:ctl-1:{OVS3}:3"]))
    before = analyse(world, snap, now=now - 3 * 86400)
    first = analyse(world, snap)
    later = time.time()
    assert AN.add_planted(NET, "A lost link", "link:ctl-1:*", actor=PERSON, now=later + 1)["ok"]
    world.answer = {"findings": [], "reads": []}
    with pressed_by(PERSON):
        tools = AT.analyse(NET, snap["id"], actor=PERSON, trigger=triggers.person(PERSON),
                           send=world.send, now=later + 2)
    assert before["ok"] and first["ok"] and tools["ok"], (before, first, tools)
    got = X.failures(NET, YESTERDAY, TODAY)
    assert got["errors"] == []
    rows = [(r["case"], r["outcome"], r["record"]) for r in got["rows"]
            if r["kind"] == "planted_missed"]
    assert rows == [
        ("A stale drop", f"missed by analysis {first['id']}",
         f"/v2/history?call={first['call_id']}&since="),
        ("A stale drop", f"missed by analysis {tools['id']} (with the trace tool)",
         f"/v2/history?call={tools['call_id']}&since="),
        ("A lost link", f"missed by analysis {tools['id']} (with the trace tool)",
         f"/v2/history?call={tools['call_id']}&since=")]
    assert X.failures("Branch", YESTERDAY, TODAY)["rows"] == [], "another network's rows"
    assert len(AN.sheets(NET)["sheets"]) == 3, "the state: three analyses kept"
    # C2956: the issue planted after the first analysis is on its sheet, marked so, not missed.
    first_sheet = next(s for s in AN.sheets(NET)["sheets"] if s["analysis"]["id"] == first["id"])
    assert [(x["name"], x["found"]) for x in first_sheet["rows"]] == [
        ("A stale drop", "missed"), ("A lost link", AN.PLANTED_AFTER)]


def test_a_removed_or_corrected_issue_leaves_the_failure_log_of_every_analysis(world):  # noqa: F811
    """C2913: a planted issue taken off the sheet is no analysis's miss, and one whose evidence
    is corrected to what an analysis cited is that analysis's find, in the CSV and the JSON."""
    from modules.sdn import analyst as AN

    snap = snap_of(world)
    wrong = AN.add_planted(NET, "A wrong port", f"port:ctl-1:{OVS3}:9", actor=PERSON)["issue"]
    typo = AN.add_planted(NET, "Port 3 pulled", f"port:ctl-1:{OVS3}:30", actor=PERSON)["issue"]
    world.answer = answer(finding([f"port:ctl-1:{OVS3}:3"]))
    first, second = analyse(world, snap), analyse(world, snap)
    assert first["ok"] and second["ok"]

    def missed():
        return sorted((r["case"], r["outcome"]) for r in X.failures(NET, YESTERDAY, TODAY)["rows"]
                      if r["kind"] == "planted_missed")
    assert missed() == sorted((n, f"missed by analysis {a['id']}") for n in
                              ("A wrong port", "Port 3 pulled") for a in (first, second))
    assert AN.remove_planted(NET, wrong["id"], actor=PERSON)["ok"]
    assert AN.edit_planted(NET, typo["id"], "Port 3 pulled", f"port:ctl-1:{OVS3}:3",
                           actor=PERSON)["ok"]
    assert missed() == []
    got = X.download("failures", "csv", NET, YESTERDAY, TODAY, by=PERSON, default=NET)
    assert got["ok"] and "A wrong port" not in got["body"] and "Port 3 pulled" not in got["body"]
    got = X.download("failures", "json", NET, YESTERDAY, TODAY, by=PERSON, default=NET)
    assert [r for r in json.loads(got["body"])["rows"] if r["kind"] == "planted_missed"] == []
    assert [i["name"] for i in AN.planted(NET)["removed"]] == ["A wrong port"]


def _fake_arms(secret=""):
    """B4's two arms as plain functions (no gateway): without tools, the unauthorised case
    answered by a busy flow (a miss and a false positive, its words an IPv4 and an IPv6 host)
    and the normal case by a medium scan (a false positive answered as a threat); with the
    trace tool, the unauthorised flow found and the normal case quiet."""
    from modules.sdn import analyst as AN
    from tests.test_sdn_b4_eval import BAD, H1_TO_H3

    def baseline(network, snap, *, actor, trigger, send=None):
        if BAD in AN.evidence_ids(snap):
            got = [{"severity": "low", "finding": f"h1 192.0.2.1 to h3 2001:db8:8::3 is busy "
                    f"{secret}".strip(), "why": "w", "evidence": [H1_TO_H3]}]
        else:
            got = [{"severity": "medium", "finding": "A scan on port 3", "why": "w",
                    "evidence": ["rate:lab:0000000000000001:3"]}]
        return {"ok": True, "findings": got, "call_id": "ai-00000000000000b1"}

    def tools(network, snap, *, actor, trigger, send=None):
        got = ([{"severity": "high", "finding": "h3's traffic leaves by h4's port", "why": "w",
                 "evidence": [BAD]}] if BAD in AN.evidence_ids(snap) else [])
        return {"ok": True, "findings": got, "calls": ["ai-00000000000000c1"], "reads": []}

    return {"baseline": baseline, "tools": tools}


def _evaluation_runs(network, secret=""):
    """B3's false-positive run over RC-TCP and B4's run over two recorded cases, each kept in
    *network*'s record by its own writer."""
    from modules.ai import triggers
    from modules.sdn import b4_eval as EV
    from modules.sdn import false_positives as FP
    from tests.test_sdn_b4_eval import ROOT, cases

    series = FP.load(os.path.join(ROOT, "tests", "fixtures", "sdn", "recorded", "RC-TCP.jsonl"))
    if secret:
        series["label"] = f"RC-TCP {secret}"
    fp = FP.keep(network, series, by="nmas-sdn-false-positives")
    actor = "evaluation:b4-export"
    EV.run(cases("unauthorised-s2", "normal-2"), _fake_arms(secret), runs=1, network=network,
           actor=actor, trigger=triggers.evaluation(actor))
    return fp


def test_a_false_positive_run_and_b4_s_wrong_runs_are_rows_in_the_csv_and_the_json(world):  # noqa: F811
    """C2946 and C2943: each B3 false positive and each B4 miss, false positive and benign case
    answered as a threat, in both files, IPv4 and IPv6 whole; another network's log empty."""
    from tests.test_sdn_b4_eval import BAD, H1_TO_H3

    fp = _evaluation_runs(NET)
    got = X.failures(NET, YESTERDAY, TODAY)
    assert got["errors"] == []
    by = {}
    for r in got["rows"]:
        by.setdefault(r["kind"], []).append(r)
    assert {k: len(v) for k, v in by.items()} == {
        "normal_false_positive": 4, "eval_missed": 1, "eval_false_positive": 2,
        "eval_benign_threat": 1}
    n = by["normal_false_positive"][0]
    assert n["who"] == f"run {fp['run_id']} (RC-TCP)" and n["case"].startswith("RC-TCP pass 13")
    assert n["expected"] == "no detection: the traffic was declared normal"
    assert n["got"].startswith("high_rate: ") and "evidence port:lab-ryu:" in n["got"]
    assert n["outcome"].startswith("watched as High packet rate")
    assert any(r["what"].endswith("from 192.0.2.2") for r in by["normal_false_positive"])
    m = by["eval_missed"][0]
    assert (m["case"], m["who"]) == ("unauthorised-s2", "run b4-export (nmas-sdn-b4-eval)")
    assert m["what"] == "case unauthorised-s2 (recorded), without tools, run 1"
    assert BAD in m["expected"] and "h1 192.0.2.1 to h3 2001:db8:8::3 is busy" in m["got"]
    assert m["record"] == "/v2/history?call=ai-00000000000000b1&since="
    f = by["eval_false_positive"][0]
    assert f["what"].endswith(": h1 192.0.2.1 to h3 2001:db8:8::3 is busy")
    assert f["got"] == f"low, citing {H1_TO_H3}"
    assert by["eval_benign_threat"][0]["got"] == "medium: A scan on port 3"
    assert X.failures_words(got).startswith(
        "4 detections on normal traffic (false-positive runs) · "
        "1 planted issue an analyst evaluation missed · 2 analyst evaluation false positives · "
        "1 benign case an analyst evaluation answered as a threat")
    csv_rows = _rows(X.download("failures", "csv", NET, YESTERDAY, TODAY, by=PERSON,
                                default=NET)["body"])
    head = csv_rows.index(list(X.FAILURE_COLUMNS))
    listed = [dict(zip(X.FAILURE_COLUMNS, r)) for r in csv_rows[head + 1:]]
    assert sorted(r["kind"] for r in listed) == sorted(r["kind"] for r in got["rows"])
    assert any("2001:db8:8::3" in r["what"] and "192.0.2.1" in r["what"] for r in listed)
    doc = json.loads(X.download("failures", "json", NET, YESTERDAY, TODAY, by=PERSON,
                                default=NET)["body"])
    assert doc["rows"] == got["rows"] and doc["counts"]["eval_missed"] == 1
    assert doc["counts"]["normal_false_positive"] == 4
    assert X.failures("Branch", YESTERDAY, TODAY)["rows"] == [], "another network's rows"
    assert X.failures(X.EVERY, YESTERDAY, TODAY)["rows"] == got["rows"]


CASE_V6_CALL = "ai-00000000000000a1"


def _case_recording(monkeypatch, report_dir, network, secret=""):
    """A classify_threat case recording (`scripts/nmas-sdn-cases`' real `record` over
    recorded.json, one run, a fake classifier), its misses kept in *network*'s record by the
    script's own `keep` (C2954): case 1 answered with an IPv6 source for its IPv4 one (its
    reasoning naming both, and *secret*), case 8's normal traffic answered as a threat with no
    call made; every other case as it allows."""
    from modules.sdn import evaluations
    from tests.test_sdn_classify_cases import DIR, ROOT, _good, _planted, _script, load

    by_n = {c["n"]: c for c in load("recorded")["cases"]}

    def answer(n, _asked):
        got = _good(by_n[n])
        if n == 1:
            got = dict(got, params={"source": "2001:db8::66"}, call_id=CASE_V6_CALL,
                       classification=dict(got["classification"], reasoning=(
                           f"h1 192.0.2.1 reached h3 from 2001:db8::66 {secret}").strip()))
        if n == 8:
            got = dict(got, action="drop_source", params={"source": "192.0.2.9"}, call_id="",
                       classification=dict(got["classification"], threat_detected=True,
                                           threat_type="port_scan", severity="medium"))
        return got
    _planted(monkeypatch, answer)
    out = os.path.join(str(report_dir), "sdn-cases-report.json")
    assert _script().record(ROOT, network, "evaluation:cases-export", out,
                            os.path.join(DIR, "recorded.json"), 1) == 0
    return {r["case_n"]: r for r in evaluations.read(network)["rows"]
            if r.get("script") == evaluations.SDN_CASES}


def test_each_missed_classification_case_is_a_row_in_the_csv_and_the_json(world,  # noqa: F811
                                                                           monkeypatch,
                                                                           tmp_path):
    """C2954: each run of each case a recording missed, one row with its case, the case file's
    expectation, what was got, the judge's misses, the run's id and who, and its call's link
    where it made one; in both files, IPv4 and IPv6 whole; another network's log empty."""
    kept = _case_recording(monkeypatch, tmp_path, NET)
    assert sorted(kept) == [1, 8], "the state: two missed runs kept"
    got = X.failures(NET, YESTERDAY, TODAY)
    assert got["errors"] == []
    rows = [r for r in got["rows"] if r["kind"] == "eval_case_missed"]
    assert [r["case"] for r in rows] == ["scan-1-s1", "normal-1"]
    v6, normal = rows
    run_id = kept[1]["run_id"]
    assert v6["what"] == "case scan-1-s1 (recorded), run 1"
    assert v6["who"] == f"run {run_id} (evaluation:cases-export)"
    assert v6["at"] == kept[1]["at"] and v6["source"] == "sdn_evaluations"
    assert v6["reason"] == "source '2001:db8::66', expected 192.0.2.1"
    assert v6["expected"].startswith(
        "threat_detected True; threat_type port_scan; severity medium or high; action "
        "rate_limit_source or drop_source; source 192.0.2.1; citing one of the 50 evidence ids")
    assert "source 2001:db8::66" in v6["got"]
    assert v6["got"].endswith("reasoning: h1 192.0.2.1 reached h3 from 2001:db8::66")
    assert v6["record"] == f"/v2/history?call={CASE_V6_CALL}&since="
    assert normal["record"] == "", "no call, no link"
    assert normal["expected"].startswith("threat_detected False")
    assert "threat_detected True" in normal["got"] and "source 192.0.2.9" in normal["got"]
    assert "2 classification cases recordings missed" in X.failures_words(got)
    csv_rows = _rows(X.download("failures", "csv", NET, YESTERDAY, TODAY, by=PERSON,
                                default=NET)["body"])
    head = csv_rows.index(list(X.FAILURE_COLUMNS))
    listed = [dict(zip(X.FAILURE_COLUMNS, r)) for r in csv_rows[head + 1:]]
    assert [r for r in listed if r["kind"] == "eval_case_missed"] == [
        {k: str(r[k]) for k in X.FAILURE_COLUMNS} for r in rows]
    doc = json.loads(X.download("failures", "json", NET, YESTERDAY, TODAY, by=PERSON,
                                default=NET)["body"])
    assert [r for r in doc["rows"] if r["kind"] == "eval_case_missed"] == rows
    assert doc["counts"]["eval_case_missed"] == 2
    assert X.failures("Branch", YESTERDAY, TODAY)["rows"] == [], "another network's rows"
    assert [r for r in X.failures(X.EVERY, YESTERDAY, TODAY)["rows"]
            if r["kind"] == "eval_case_missed"] == rows


def test_the_failure_files_say_every_case_script_s_misses_are_here(world):  # noqa: F811
    """C2954: no case script is said to be outside the record any more: Not recorded says all
    five scripts' misses are here, and that a recording made before its script's misses were
    kept is only in its own report; in both files and on the view."""
    first = X.NOT_RECORDED.split("; ")[0]
    for name in ("nmas-sdn-cases", "nmas-intent-cases", "nmas-heal-cases", "nmas-nl-cases",
                 "nmas-assistant-cases"):
        assert name in first, name
    assert "are here from the release that began keeping each script's" in first
    assert "only in its own --out report" in X.NOT_RECORDED
    doc = json.loads(X.download("failures", "json", NET, YESTERDAY, TODAY, by=PERSON,
                                default=NET)["body"])
    assert doc["not_recorded"] == X.NOT_RECORDED
    assert X.view(NET, YESTERDAY, TODAY, default=NET)["not_recorded"] == X.NOT_RECORDED


@pytest.mark.parametrize("script", ["nmas-intent-cases", "nmas-heal-cases", "nmas-nl-cases",
                                    "nmas-assistant-cases"])
def test_each_ai_task_case_a_recording_missed_is_a_row(world, script):  # noqa: F811
    """C2954: each missed run another AI task's recording kept (`evaluations.keep_missed`) is
    one row of its own kind in both files, with the script, case, run, the expectation and
    what was got, the misses, the run's id and who, and its call's link; IPv4 and IPv6 whole;
    another network's log empty."""
    from modules.sdn import evaluations

    expect = {"outcome": ["answer"], "source": "2001:db8::66", "via": "192.0.2.1"}
    kept = evaluations.keep_missed(NET, script, "evaluation:ai-export", [
        dict(case="k1", case_n=1, n=2, expect=expect, outcome="answer",
             got=evaluations.got_words({"source": "2001:db8::66"}),
             misses=["source 2001:db8::66, expected 192.0.2.1"], call_id=CASE_V6_CALL,
             error="", detail="")], case_file="tests/fixtures/x/held_out.json",
        model="m", prompt="task.v3")
    got = X.failures(NET, YESTERDAY, TODAY)
    assert got["errors"] == []
    rows = [r for r in got["rows"] if r["kind"] == "ai_case_missed"]
    assert len(rows) == 1
    row = rows[0]
    assert row["what"] == f"{script}: case k1 (held_out), run 2"
    assert row["who"] == f"run {kept['run_id']} (evaluation:ai-export)"
    assert row["reason"] == "source 2001:db8::66, expected 192.0.2.1"
    assert "2001:db8::66" in row["expected"] and "192.0.2.1" in row["expected"]
    assert row["got"] == 'answer: {"source": "2001:db8::66"}'
    assert row["outcome"] == "counted as a miss in the recording's report (task.v3)"
    assert row["record"] == f"/v2/history?call={CASE_V6_CALL}&since="
    assert row["kind_words"] == "AI task case a recording missed"
    assert "1 AI task case a recording missed" in X.failures_words(got)
    doc = json.loads(X.download("failures", "json", NET, YESTERDAY, TODAY, by=PERSON,
                                default=NET)["body"])
    assert [r for r in doc["rows"] if r["kind"] == "ai_case_missed"] == rows
    assert doc["counts"]["ai_case_missed"] == 1
    assert X.failures("Branch", YESTERDAY, TODAY)["rows"] == [], "another network's rows"


def test_a_store_that_cannot_be_read_is_said_never_a_shorter_log(world):  # noqa: F811
    from modules.config import list_data_path

    path = os.path.join(list_data_path(NET), LP.PENDING_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("{not json\n")
    got = X.failures(NET, YESTERDAY, TODAY)
    assert got["ok"] and any(e.startswith("Default's SDN responses could not be read")
                             for e in got["errors"])
    text = X.to_csv("failures", got, by=PERSON)
    assert any(r[0] == "# could not read" for r in _rows(text))
    assert LP.responses_record(NET)["state"] == "unreadable"


def test_an_unreadable_evaluation_record_or_analysis_is_said_never_a_shorter_log(world):  # noqa: F811
    """The new stores (C2943, C2945, C2946): a record of evaluation runs whose line does not
    parse, and an analysis that does not parse beside one that does, are each said in the log
    and both files; the readable analysis's miss is still listed."""
    from modules.config import list_data_path
    from modules.sdn import analyst as AN
    from modules.sdn import evaluations

    _evaluation_runs(NET)
    with open(os.path.join(list_data_path(NET), evaluations.FILE), "a",
              encoding="utf-8") as fh:
        fh.write("{not json\n")
    snap = snap_of(world)
    assert AN.add_planted(NET, "A stale drop", f"drop:ctl-1:{OVS3}:*", actor=PERSON)["ok"]
    world.answer = answer(finding([f"port:ctl-1:{OVS3}:3"]))
    ok = analyse(world, snap)
    with open(os.path.join(list_data_path(NET), AN.DIR, "analyses", "an-0000000000000000.json"),
              "w", encoding="utf-8") as fh:
        fh.write("{not json")
    got = X.failures(NET, YESTERDAY, TODAY)
    said = {e.split(":")[0] for e in got["errors"]}
    assert said == {"Default's record of SDN evaluation runs could not be read",
                    "Default's planted-issue sheets could not all be read"}, got["errors"]
    assert [r["outcome"] for r in got["rows"]] == [f"missed by analysis {ok['id']}"]
    for fmt in ("csv", "json"):
        body = X.download("failures", fmt, NET, YESTERDAY, TODAY, by=PERSON,
                          default=NET)["body"]
        assert "record of SDN evaluation runs could not be read" in body, fmt
        assert "an-0000000000000000.json" in body, fmt
    assert evaluations.read(NET)["state"] == "unreadable"


def test_an_unreadable_evaluation_record_is_said_on_the_page(page):
    from modules.config import list_data_path
    from modules.sdn import evaluations

    path = os.path.join(list_data_path("Lab"), evaluations.FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("{not json\n")
    _r, html = _get(page, "/v2/history?tab=export")
    assert "record of SDN evaluation runs could not be read" in html
    assert "The logs below leave out what it holds" in html
    # The state: the page read the record as unreadable and left it as it was, byte for byte.
    assert evaluations.read("Lab")["state"] == "unreadable"
    with open(path, encoding="utf-8") as fh:
        assert fh.read() == "{not json\n"


# ── masking, and the files' first lines ─────────────────────────────────────────────────────

def test_a_secret_planted_in_a_call_and_a_reason_never_leaves(world):  # noqa: F811
    _background_call(TODAY, verdict="exception", detail=PLANTED)
    one = LP.propose(NET, _detection("k4", "192.0.2.66", "192.0.2.66 reached 25 ports"),
                     "drop_source", "low", why="HITL", now=time.time() - 30)
    LP.resolve(NET, one["id"], "dismissed", actor="op@example.com", why=PLANTED,
               now=time.time() - 20)
    assert any(URL_SECRET in (r.get("detail") or "") for r in calls.read()["rows"]), \
        "the premise: the ledger holds it as the test planted it"
    for kind in ("calls", "failures"):
        for fmt in ("csv", "json"):
            got = X.download(kind, fmt, X.EVERY, YESTERDAY, TODAY, by=PERSON, default=NET)
            assert got["ok"], got
            assert URL_SECRET not in got["body"], (kind, fmt)
            assert "<redacted:url_userinfo>@example.invalid" in got["body"], (kind, fmt)


def test_a_secret_planted_in_the_evaluation_runs_and_a_planted_issue_never_leaves(world):  # noqa: F811
    """The new rows (C2943, C2945, C2946) masked as the others: a URL secret in B3's run label,
    in B4's finding and in a planted issue's note is in no file of the four."""
    from modules.sdn import analyst as AN
    from modules.sdn import evaluations

    _evaluation_runs(NET, secret=PLANTED)
    snap = snap_of(world)
    assert AN.add_planted(NET, "A stale drop", f"drop:ctl-1:{OVS3}:*", actor=PERSON,
                          why=PLANTED)["ok"]
    world.answer = answer(finding([f"port:ctl-1:{OVS3}:3"]))
    assert analyse(world, snap)["ok"]
    kept = json.dumps(evaluations.read(NET)["rows"])
    assert kept.count(URL_SECRET) >= 3, "the premise: the record holds it as the run wrote it"
    assert URL_SECRET in json.dumps(AN.planted(NET)["issues"])
    got = X.failures(NET, YESTERDAY, TODAY)
    planted_in = {r["kind"] for r in got["rows"]
                  if "<redacted:url_userinfo>" in json.dumps(r)}
    assert {"normal_false_positive", "eval_missed", "eval_false_positive",
            "planted_missed"} <= planted_in, planted_in
    for kind in ("calls", "failures"):
        for fmt in ("csv", "json"):
            body = X.download(kind, fmt, X.EVERY, YESTERDAY, TODAY, by=PERSON,
                              default=NET)["body"]
            assert URL_SECRET not in body, (kind, fmt)
    assert "<redacted:url_userinfo>@example.invalid" in X.download(
        "failures", "csv", NET, YESTERDAY, TODAY, by=PERSON, default=NET)["body"]


def test_a_secret_planted_in_a_case_recording_s_answer_never_leaves(world, monkeypatch,  # noqa: F811
                                                                    tmp_path):
    """C2954: a URL secret in a missed case's got-text (its answer's reasoning) is in no file of
    the four, its row still listed, masked, with the IPv4 and IPv6 hosts beside it whole."""
    from modules.sdn import evaluations

    kept = _case_recording(monkeypatch, tmp_path, NET, secret=PLANTED)
    assert URL_SECRET in json.dumps(kept[1]), "the premise: the record holds it as kept"
    assert URL_SECRET in json.dumps(evaluations.read(NET)["rows"])
    row = next(r for r in X.failures(NET, YESTERDAY, TODAY)["rows"]
               if r["kind"] == "eval_case_missed" and r["case"] == "scan-1-s1")
    assert "<redacted:url_userinfo>@example.invalid" in row["got"]
    assert "h1 192.0.2.1 reached h3 from 2001:db8::66" in row["got"]
    for kind in ("calls", "failures"):
        for fmt in ("csv", "json"):
            body = X.download(kind, fmt, X.EVERY, YESTERDAY, TODAY, by=PERSON,
                              default=NET)["body"]
            assert URL_SECRET not in body, (kind, fmt)
    assert "<redacted:url_userinfo>@example.invalid" in X.download(
        "failures", "json", NET, YESTERDAY, TODAY, by=PERSON, default=NET)["body"]


def test_each_file_opens_with_its_log_range_network_and_who_made_it(world):  # noqa: F811
    _background_call(TODAY)
    now = time.time()
    made = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    c = X.download("calls", "csv", NET, YESTERDAY, TODAY, by=PERSON, default=NET, now=now)
    head = _rows(c["body"])[:6]
    # Board E2a: who made the file is written by display name, and the file says so.
    assert head == [["# log", "Mercury: AI calls and cost"],
                    ["# range", YESTERDAY, TODAY, "2 whole days in UTC, inclusive"],
                    ["# network", NET], ["# made", made, "by", SHOWN],
                    ["# people", X.PEOPLE], ["# amounts", X.AMOUNTS]]
    assert c["filename"] == f"mercury-ai-calls-Default-{YESTERDAY}-to-{TODAY}.csv"
    f = X.download("failures", "json", X.EVERY, YESTERDAY, TODAY, by=PERSON, default=NET,
                   now=now)
    lines = f["body"].splitlines()
    assert lines[:3] == ['{', ' "log": "Mercury: false positives and failures",',
                         ' "range": {']
    doc = json.loads(f["body"])
    assert (doc["range"]["from"], doc["range"]["to"], doc["network"], doc["made_at"],
            doc["made_by"]) == (YESTERDAY, TODAY, "every network", made, SHOWN)
    assert doc["people"] == X.PEOPLE and "display name" in X.PEOPLE
    assert doc["not_recorded"] == X.NOT_RECORDED and doc["rows"] == []
    j = json.loads(X.download("calls", "json", NET, YESTERDAY, TODAY, by=PERSON,
                              default=NET, now=now)["body"])
    assert list(j)[:5] == ["log", "range", "network", "made_at", "made_by"]
    assert j["summary"]["calls"] == 1 and j["by_day"][0]["day"] == TODAY
    assert len(calls.read()["rows"]) == 1


def test_each_file_names_people_by_display_name_and_holds_no_identity(world):  # noqa: F811
    """Board E2a (the operator, 2026-11-11): a file leaves the host, so who made it, who
    pressed a call and who dismissed a detection are written by display name (the name the
    person set, else the part of their identity before the "@"), in the CSV and the JSON, and
    the file says so. The logs' own rows, and so Mercury's records, keep the identity."""
    import os

    from modules import config, display_names
    from tests.people_drawn import identities

    _responses(time.time() - 60)                # two detections dismissed by op@example.com
    _analyst_calls(world)                       # three calls a person (PERSON) pressed
    store = os.path.join(config.DATA_DIR, display_names.FILENAME)
    try:
        assert display_names.set_name("op@example.com", "Opal", by="op@example.com",
                                      actor_verified="access")["name"] == "Opal"
        files = {(kind, fmt): X.download(kind, fmt, NET, YESTERDAY, TODAY, by=PERSON,
                                         default=NET)
                 for kind in ("calls", "failures") for fmt in ("csv", "json")}
        for which, f in files.items():
            assert f["ok"], (which, f["error"])
            assert identities(f["body"]) == [], which
            assert PERSON not in f["body"] and "op@example.com" not in f["body"], which
        made = [r for r in _rows(files["calls", "csv"]["body"]) if r[:1] == ["# made"]]
        assert made[0][2:] == ["by", SHOWN]
        assert ["# people", X.PEOPLE] in _rows(files["failures", "csv"]["body"])
        pressed = [r for r in json.loads(files["calls", "json"]["body"])["rows"]
                   if r["trigger"] == "person"]
        assert len(pressed) == 3 and {r["by"] for r in pressed} == {SHOWN}
        doc = json.loads(files["failures", "json"]["body"])
        assert doc["people"] == X.PEOPLE and doc["made_by"] == SHOWN
        dismissed = [r for r in doc["rows"] if r["kind"] == "dismissed"]
        assert [r["who"] for r in dismissed] == ["Opal", "Opal"], "the name they set"
        columns = _rows(files["failures", "csv"]["body"])
        head = columns.index(list(X.FAILURE_COLUMNS))
        who = X.FAILURE_COLUMNS.index("who")
        assert [r[who] for r in columns[head + 1:head + 3]] == ["Opal", "Opal"]
        # What the logs read is untouched: the record keeps the identity.
        assert X.failures(NET, YESTERDAY, TODAY)["rows"][0]["who"] == "op@example.com"
        assert {r["by"] for r in X.calls(NET, YESTERDAY, TODAY)["rows"]
                if r["trigger"] == "person"} == {PERSON}
    finally:
        for left in (store, store + ".lock"):
            if os.path.exists(left):
                os.remove(left)


def test_an_unknown_log_format_or_network_is_refused_naming_it(world):  # noqa: F811
    assert "the logs are calls and failures" in X.download(
        "spend", "csv", NET, "", "", by=PERSON, default=NET)["error"]
    assert "a log downloads as csv or json" in X.download(
        "calls", "xlsx", NET, "", "", by=PERSON, default=NET)["error"]
    assert "there is no network named 'Nowhere'" in X.download(
        "calls", "csv", "Nowhere", "", "", by=PERSON, default=NET)["error"]
    assert calls.read()["state"] == "absent"


# ── the page and its downloads ──────────────────────────────────────────────────────────────

def _tree(root):
    out = {}
    for base, _dirs, files in os.walk(root):
        for name in files:
            p = os.path.join(base, name)
            st = os.stat(p)
            out[p] = (st.st_size, st.st_mtime_ns)
    return out


@pytest.fixture
def page(lab, tmp_path, monkeypatch):  # noqa: F811
    """The lab's app with its record of AI calls in the test's folder: a person's call and a
    background job's on Lab, both today."""
    monkeypatch.setattr(calls, "_path", lambda: str(tmp_path / "ledger" / "ai_calls.jsonl"))
    # The networks' own records (SDN, the record of evaluation runs) in the test's folder too.
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path / "lists"))
    os.makedirs(tmp_path / "ledger")
    # C3485: the page reads its days in the viewer's zone; the test person keeps UTC, so the
    # tests' "today" (UTC) is the page's whatever the host's zone and the hour.
    from modules import time_zones
    from tests.conftest import TEST_PERSON
    time_zones.set_zone(TEST_PERSON, "UTC", by=TEST_PERSON, actor_verified="access")
    calls.record({"id": calls.new_id(), "feature": "explain", "actor": PERSON,
                  "model": "claude-sonnet-5-5", "prompt": "explain.v4", "cost_usd": 0.01,
                  "trigger": {"kind": "person", "by": PERSON}, "verdict": "ok",
                  "tokens": {"input_tokens": 4000, "output_tokens": 300}})
    _background_call(TODAY, network="lab")
    lab["root"] = str(tmp_path)
    return lab


def test_history_links_the_export_and_the_export_its_four_downloads(page):
    _r, html = _get(page, "/v2/history")
    # The page's network is written into every address it draws (routes/page_network).
    assert 'href="/v2/history?tab=export&amp;list=Lab"' in html
    r, html = _get(page, "/v2/history?tab=export")
    assert r.status_code == 200 and "AI calls and cost" in html
    q = f"network=Lab&amp;start={_day(-6)}&amp;end={TODAY}&amp;list=Lab"
    for kind in ("calls", "failures"):
        for fmt in ("csv", "json"):
            assert f'href="/v2/history/export/{kind}/{fmt}?{q}"' in html, (kind, fmt)
    stored = calls.read()["rows"]
    drawn = X.calls_words(X.calls("Lab", _day(-6), TODAY)["summary"])
    assert drawn.startswith("1 call · ") and drawn in html
    assert len(stored) == 2


def test_every_network_draws_every_call_and_a_download_is_the_file(page):
    _r, html = _get(page, f"/v2/history?tab=export&network=*&start={TODAY}&end={TODAY}")
    assert "2 calls · $0.0120" in html
    r = page["client"].get(f"/v2/history/export/calls/csv?network=*&start={TODAY}&end={TODAY}")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert r.headers["Content-Disposition"] == (
        f'attachment; filename="mercury-ai-calls-every_network-{TODAY}-to-{TODAY}.csv"')
    rows = _rows(r.get_data(as_text=True))
    assert rows[2] == ["# network", "every network"]
    header = rows.index(list(X.CALL_COLUMNS))
    listed = {row[2] for row in rows[header + 1:header + 3]}
    stored = calls.read()["rows"]
    assert listed == {r["id"] for r in stored} and len(stored) == 2


def test_a_range_past_31_days_is_refused_on_the_page_and_the_download(page):
    start = _day(-40)
    _r, html = _get(page, f"/v2/history?tab=export&start={start}&end={TODAY}")
    assert f"Not shown: the range {start} to {TODAY} is 41 days" in html
    r = page["client"].get(f"/v2/history/export/failures/json?start={start}&end={TODAY}")
    assert r.status_code == 400 and "is 41 days" in r.get_data(as_text=True)
    assert len(calls.read()["rows"]) == 2


def test_an_empty_range_says_so_and_its_file_says_none(page):
    # C3485: the days are the viewer's, in the zone they keep (here America/Denver).
    from modules import time_zones
    from tests.conftest import TEST_PERSON
    time_zones.set_zone(TEST_PERSON, "America/Denver", by=TEST_PERSON, actor_verified="access")
    _r, html = _get(page, "/v2/history?tab=export&start=2020-01-01&end=2020-01-07")
    assert "Nothing in the range: no AI call, and no false positive or failure, on Lab from " \
           "2020-01-01 to 2020-01-07 (America/Denver)" in html
    assert "(UTC)" not in html[html.index('name="start"') - 300:html.index('id="hist-export"')]
    r = page["client"].get("/v2/history/export/calls/csv?start=2020-01-01&end=2020-01-07")
    rows = _rows(r.get_data(as_text=True))
    assert ["# range", "2020-01-01", "2020-01-07",
            "7 whole days in America/Denver, inclusive"] in rows
    assert ["# in the range", "0 calls · $0.00"] in rows
    assert rows[rows.index(list(X.CALL_COLUMNS)) + 1] == []
    assert X.calls("Lab", "2020-01-01", "2020-01-07")["rows"] == []


def test_the_page_and_every_download_write_nothing(page):
    # The network's record of evaluation runs holds B3's and B4's rows, so their reader runs.
    from modules.config import list_data_path
    from modules.sdn import evaluations

    from modules.sdn import analyst as AN

    _evaluation_runs("Lab")
    # A planted issue, so the analyses' reader has the network's analyst folder to read.
    assert AN.add_planted("Lab", "A stale drop", "drop:ctl-1:*", actor=PERSON)["ok"]
    assert X.failures("Lab", YESTERDAY, TODAY)["rows"]
    assert os.path.join(list_data_path("Lab"), evaluations.FILE).startswith(page["root"])
    before = _tree(page["root"])
    q = f"network=*&start={YESTERDAY}&end={TODAY}"
    assert _get(page, f"/v2/history?tab=export&{q}")[0].status_code == 200
    for kind in ("calls", "failures"):
        for fmt in ("csv", "json"):
            assert page["client"].get(f"/v2/history/export/{kind}/{fmt}?{q}").status_code == 200
    assert _tree(page["root"]) == before


def test_the_page_and_every_download_write_nothing_with_a_case_recording_kept(page,
                                                                             monkeypatch):
    """C2954: with a classify_threat recording's misses in Lab's record, the page and the four
    downloads write nothing; the page draws the misses and names only the four case scripts
    still outside the record."""
    from modules.config import list_data_path
    from modules.sdn import evaluations

    kept = _case_recording(monkeypatch, page["root"], "Lab")
    assert sorted(kept) == [1, 8]
    path = os.path.join(list_data_path("Lab"), evaluations.FILE)
    assert path.startswith(page["root"])
    before = _tree(page["root"])
    q = f"network=Lab&start={YESTERDAY}&end={TODAY}"
    _r, html = _get(page, f"/v2/history?tab=export&{q}")
    assert "2 classification cases recordings missed" in html
    assert "nmas-intent-cases, nmas-heal-cases, nmas-nl-cases and nmas-assistant-cases" in html
    for kind in ("calls", "failures"):
        for fmt in ("csv", "json"):
            assert page["client"].get(f"/v2/history/export/{kind}/{fmt}?{q}").status_code == 200
    assert _tree(page["root"]) == before
    assert len(evaluations.read("Lab")["rows"]) == 2


class TestAmountsWithheldFromAViewerWhoMayNotSeeThem:
    """C4605: with a network's AI: amounts to admins only on, a viewer the admin right does
    not name gets History's Download with each AI amount as "(amount hidden)" and an amounts
    line saying why, as the screens draw them; a viewer who sees them gets the figures. For
    every network, a viewer sees them only where they see every network's."""

    def _seen_only(self, monkeypatch, allowed):
        asked = []

        def seen(network, viewer):
            asked.append((network, viewer))
            return network in allowed
        monkeypatch.setattr("modules.ai.amounts.seen", seen)
        return asked

    def test_a_viewer_who_may_not_see_them_gets_none(self, world, monkeypatch):  # noqa: F811
        from modules.ai.amounts import AMOUNT, HIDDEN

        _background_call(TODAY, cost=0.0125)
        asked = self._seen_only(monkeypatch, set())
        c = X.download("calls", "csv", NET, YESTERDAY, TODAY, by=PERSON, default=NET)
        assert asked == [(NET, PERSON)], "the viewer is asked about the file's network"
        rows = _rows(c["body"])
        assert ["# amounts", X.AMOUNTS_WITHHELD] in rows
        usd = rows[[r[:1] for r in rows].index(["at"])].index("usd")
        body_rows = [r for r in rows if r and r[0].startswith(TODAY + "T")]
        assert body_rows and all(r[usd] == HIDDEN for r in body_rows), body_rows
        assert "0.012500" not in c["body"] and not AMOUNT.findall(c["body"]), c["body"]
        j = json.loads(X.download("calls", "json", NET, YESTERDAY, TODAY, by=PERSON,
                                  default=NET)["body"])
        assert j["amounts"] == X.AMOUNTS_WITHHELD and j["summary"]["usd"] == HIDDEN
        assert {r["usd"] for r in j["rows"] + j["by_day"] + j["by_feature"]} == {HIDDEN}

    def test_a_viewer_who_sees_them_gets_the_figures(self, world, monkeypatch):  # noqa: F811
        _background_call(TODAY, cost=0.0125)
        self._seen_only(monkeypatch, {NET})
        c = X.download("calls", "csv", NET, YESTERDAY, TODAY, by=PERSON, default=NET)
        assert ["# amounts", X.AMOUNTS] in _rows(c["body"]) and "0.012500" in c["body"]

    def test_every_network_needs_every_networks_figures(self, world, monkeypatch):  # noqa: F811
        from modules.ai.amounts import HIDDEN

        _background_call(TODAY, cost=0.0125)
        asked = self._seen_only(monkeypatch, {NET})
        monkeypatch.setattr(X, "networks", lambda: {"names": [NET, "Branch"], "error": ""})
        j = json.loads(X.download("calls", "json", X.EVERY, YESTERDAY, TODAY, by=PERSON,
                                  default=NET)["body"])
        assert {n for n, _v in asked} == {NET, "Branch"}
        assert j["summary"]["usd"] == HIDDEN

    def test_an_unreadable_answer_withholds_them(self, world, monkeypatch):  # noqa: F811
        _background_call(TODAY, cost=0.0125)

        def boom(network, viewer):
            raise OSError("the settings cannot be read")
        monkeypatch.setattr("modules.ai.amounts.seen", boom)
        c = X.download("calls", "csv", NET, YESTERDAY, TODAY, by=PERSON, default=NET)
        assert ["# amounts", X.AMOUNTS_WITHHELD] in _rows(c["body"])
        assert "0.012500" not in c["body"]
