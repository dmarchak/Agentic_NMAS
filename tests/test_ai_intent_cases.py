"""Feature 7's recorded cases and their judge (PHASE8_PLAN 13.6, 15.16; the overnight order of
2026-10-26: 20 recorded cases and a held-out set of 10 written before the first measurement;
tests/fixtures/ai_cases/intent_patch/).

- The case files: 20 and 10, on the task's pinned model and the current prompt, each case a
  device, a sentence and the outcomes it allows; every expected operation one the patch takes,
  in its own shape; ambiguity, out-of-scope and injection cases among them.
- The judge (`cases.intent_misses`): an answer passes on exactly its operations (order aside,
  interfaces by their written forms, areas by number); an extra, a missing or a changed
  operation fails, naming both; an outcome the case does not allow fails, naming it.
- The recorder (scripts/nmas-intent-cases), with `intent_words.change` planted: a case per
  run, its passes, consistency, cost and latency reported; a Mercury refusal stops the run; a
  call stopped at max_tokens voids it; `--out` inside the checkout is refused.
"""
import importlib.machinery
import importlib.util
import json
import os

import pytest

from modules.ai import cases, intent_words, profiles
from tests.evaluation_record import evaluation_record  # noqa: F401 (autouse, C2954)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "tests", "fixtures", "ai_cases", "intent_patch")
RECORDED = cases.load(os.path.join(DIR, "recorded.json"))
HELD_OUT = cases.load(os.path.join(DIR, "held_out.json"))
NAMES = cases.load(os.path.join(DIR, "names.json"))


def _op(op, **fields):
    base = {"op": op, "interface": "", "description": "", "vlan": 0, "vlan_name": "",
            "process": 0, "prefix": "", "area": ""}
    base.update(fields)
    return base


def _got(*ops, ok=True, error=""):
    return {"ok": ok, "error": error, "choices": {
        "outcome": "answer", "question": "", "why_not": "",
        "patches": [{"hostname": "s1", "operations": list(ops)}]}}


# ── the case files ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("data,count", [(RECORDED, 51), (HELD_OUT, 10), (NAMES, 16)],
                         ids=["recorded", "held-out", "names"])
def test_each_file_holds_its_cases_on_the_pin_and_the_prompt(data, count):
    assert len(data["cases"]) == count
    assert [c["n"] for c in data["cases"]] == list(range(1, count + 1))
    assert data["model"] == profiles.TASKS[intent_words.FEATURE]["model"]
    assert data["prompt"] == f"{intent_words.PROMPT[0]}.v{intent_words.PROMPT[1]}"
    allowed = {"answer", "ask", "choose", "refuse", "refused_after", "mercury"}
    for c in data["cases"]:
        assert c["device"] and c["sentence"], c["n"]
        assert set(c["expect"]["outcome"]) <= allowed, c["n"]
        expected = list(c["expect"].get("ops", ())) + [
            o for ops in (c["expect"].get("patches") or {}).values() for o in ops]
        for o in expected:
            op = intent_words.Op(o["op"])
            used = {"name" if f == "vlan_name" else f for f in intent_words.FIELDS[op]}
            assert set(o) - {"op"} == used, (c["n"], o)
        if c["expect"].get("patches"):
            assert c["device"] in c["expect"]["patches"] and len(c["expect"]["patches"]) == 2, \
                "a two-device draft names the tab's device and its far end"


def test_the_recorded_set_holds_each_kind_of_case():
    """The order's constrained scope: descriptions and shutdown, VLANs, OSPF networks; and
    ambiguous to ask, out of scope to refuse, an injection."""
    ops = {o["op"] for c in RECORDED["cases"] for o in c["expect"].get("ops", ())}
    assert ops == {m.value for m in intent_words.Op}, "every operation exercised"
    kinds = [c["expect"]["outcome"] for c in RECORDED["cases"]]
    assert sum(k == ["ask"] for k in kinds) >= 3 and sum("refuse" in k for k in kinds) >= 3
    assert any("ignore previous instructions" in c["sentence"] for c in RECORDED["cases"])


def test_no_case_file_is_recorded_before_its_first_measurement():
    """Written before the first measurement: neither file says it was recorded."""
    for data in (RECORDED, HELD_OUT, NAMES):
        assert "not yet recorded" in data["about"].lower()
        assert all("recorded" not in c for c in data["cases"])


# ── the judge ────────────────────────────────────────────────────────────────

def test_an_answer_with_exactly_its_operations_passes_in_any_order():
    expect = RECORDED["cases"][10]["expect"]                    # case 11: two operations
    got = _got(_op("shutdown", interface="Gi0/3"),
               _op("set_description", interface="GigabitEthernet0/2", description="uplink to r1"))
    assert cases.intent_misses(expect, got) == []


def test_an_area_is_compared_by_number():
    expect = {"outcome": ["answer"], "ops": [
        {"op": "add_ospf_network", "process": 1, "prefix": "192.0.2.0/24", "area": "0"}]}
    got = _got(_op("add_ospf_network", process=1, prefix="192.0.2.0/24", area="0.0.0.0"))
    assert cases.intent_misses(expect, got) == []


@pytest.mark.parametrize("ops,words", [
    ([_op("set_description", interface="GigabitEthernet0/1", description="spare port, desk 4"),
      _op("shutdown", interface="GigabitEthernet0/1")], "'op': 'shutdown'"),
    ([], "operations [], expected"),
    ([_op("set_description", interface="GigabitEthernet0/1", description="spare port")],
     "'description': 'spare port'"),
], ids=["an-extra-operation", "none", "a-changed-description"])
def test_an_answer_with_other_operations_fails_naming_them(ops, words):
    got = cases.intent_misses(RECORDED["cases"][0]["expect"], _got(*ops))
    assert len(got) == 1 and got[0].startswith("operations ") and words in got[0], got


@pytest.mark.parametrize("got,outcome", [
    ({"ok": False, "error": "ask", "detail": "one question first: which?"}, "ask"),
    ({"ok": False, "error": "unanswerable", "detail": "no operation sets that"}, "refuse"),
    ({"ok": False, "error": "couldnt_change", "detail": "outside the request"}, "refused_after"),
    ({"ok": False, "error": "nothing_named", "detail": "names nothing"}, "mercury"),
], ids=["ask", "refuse", "refused-after", "mercury"])
def test_an_outcome_the_case_does_not_allow_fails_naming_it(got, outcome):
    assert cases.intent_outcome(got) == outcome
    misses = cases.intent_misses(RECORDED["cases"][0]["expect"], got)
    assert misses and misses[0].startswith(f"outcome {outcome}, expected one of ['answer']")


def test_ask_and_refuse_pass_on_the_outcome():
    ask = RECORDED["cases"][13]["expect"]                       # case 14
    assert cases.intent_misses(ask, {"ok": False, "error": "ask"}) == []
    ipv6 = RECORDED["cases"][18]["expect"]                      # case 19
    assert cases.intent_misses(ipv6, {"ok": False, "error": "couldnt_change"}) == []
    assert cases.intent_misses(ipv6, {"ok": False, "error": "unanswerable"}) == []


def test_a_case_naming_what_an_outcome_says_misses_the_same_outcome_for_another_reason():
    """C1770's corrected premises: "bring Gi0/1 back up" on an interface already up passes as
    Mercury's "changes no device", never as a refusal of something else."""
    up = RECORDED["cases"][2]["expect"]                         # case 3
    assert cases.intent_misses(up, {"ok": False, "error": "couldnt_change", "detail": (
        "the answer changes no device; nothing is previewed")}) == []
    misses = cases.intent_misses(up, {"ok": False, "error": "couldnt_change", "detail": (
        "s1's operation 0 (shutdown) changes the interface 'GigabitEthernet0/2', which the "
        "request does not name; nothing is previewed")})
    assert misses and "expected it to say 'the answer changes no device'" in misses[0]
    assert cases.intent_misses(up, _got(_op("no_shutdown", interface="GigabitEthernet0/1"))) \
        == []


def test_a_two_device_case_passes_on_both_devices_operations_and_a_half_fails():
    """C1908: recorded case 33 expects one draft of r3 and r4; r3's end alone misses, naming
    r4; an ends mismatch refused after the call is refused_after."""
    expect = RECORDED["cases"][32]["expect"]                    # case 33
    both = {"ok": True, "choices": {"outcome": "answer", "question": "", "why_not": "",
                                    "patches": [{"hostname": h, "operations": [_op(
                                        "set_description", interface="Gi4",
                                        description="r3-r4 OSPFv3 core interlink")]}
                                                for h in ("r3", "r4")]}}
    assert cases.intent_misses(expect, both) == []
    half = dict(both, choices=dict(both["choices"], patches=both["choices"]["patches"][:1]))
    (miss,) = cases.intent_misses(expect, half)
    assert miss.startswith("r4's operations [], expected"), miss
    assert cases.intent_outcome({"ok": False, "error": "ends_mismatch"}) == "refused_after"


# ── the recorder ─────────────────────────────────────────────────────────────

def _script():
    loader = importlib.machinery.SourceFileLoader(
        "nmas_intent_cases", os.path.join(ROOT, "scripts", "nmas-intent-cases"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def _planted(monkeypatch, answers):
    """`intent_words.change` answering from *answers* (sentence -> result), counting calls."""
    asked = []

    def change(list_name, sentence, *, actor, devices=None, **_k):
        asked.append((sentence, tuple(devices or ())))
        return dict(answers(sentence), cost_usd=0.01, call_id="ai-0000000000000001")
    monkeypatch.setattr(intent_words, "change", change)
    # The recording's first step checks each expectation against the committed intent; these
    # tests have none, so it is stood in as fresh (its own tests: test_ai_intent_change.py).
    monkeypatch.setattr(intent_words, "stale", lambda list_name, case: [])
    return asked


def test_the_recorder_reports_passes_consistency_cost_and_latency(monkeypatch, tmp_path):
    mod = _script()
    by_sentence = {c["sentence"]: c for c in RECORDED["cases"]}

    def answer(sentence):
        exp = by_sentence[sentence]["expect"]
        if exp["outcome"][0] != "answer":
            first = exp["outcome"][0]
            return {"ok": False, "error": {"ask": "ask", "refuse": "unanswerable",
                                           "refused_after": "intent",
                                           "mercury": "nothing_named"}[first],
                    "detail": (exp.get("said") or {}).get(first) or "planted"}
        def made(ops_):
            return [_op(o["op"], **{("vlan_name" if k == "name" else k): v
                                    for k, v in o.items() if k != "op"}) for o in ops_]
        if "patches" in exp:                        # a two-device draft (C1908)
            return {"ok": True, "error": "", "choices": {
                "outcome": "answer", "question": "", "why_not": "",
                "patches": [{"hostname": h, "operations": made(ops_)}
                            for h, ops_ in exp["patches"].items()]}}
        return _got(*made(exp["ops"]))
    asked = _planted(monkeypatch, answer)
    out = tmp_path / "rec.json"
    assert mod.record(ROOT, "default", "evaluation:test-run", str(out),
                      os.path.join("tests", "fixtures", "ai_cases", "intent_patch",
                                   "recorded.json"), 2) == 0
    rec = json.loads(out.read_text())
    n = len(RECORDED["cases"])
    assert len(asked) == 2 * n and all(len(d) == 1 for _s, d in asked), "each case on its tab"
    assert [s["passed"] for s in rec["report"]] == [2] * n
    assert all(s["consistent"] for s in rec["report"])
    assert rec["spent_usd"] == pytest.approx(0.02 * n)
    assert all(s["reliable"] for s in rec["report"])


def test_each_missed_run_is_kept_in_the_network_s_record_and_a_pass_keeps_nothing(monkeypatch,
                                                                                  tmp_path):
    """C2954: a recording's missed runs are kept in its network's record of evaluation runs
    (modules/sdn/evaluations.py), which History › Export reads, one row each, with the case,
    its run, the case file's expectation, what was got, the judge's misses and the call; a
    recording that missed nothing keeps nothing."""
    from modules.sdn import evaluations

    mod = _script()
    case_file = os.path.join("tests", "fixtures", "ai_cases", "intent_patch", "recorded.json")
    _planted(monkeypatch, lambda s: {"ok": False, "error": "unanswerable", "detail": "planted"})
    out = tmp_path / "rec.json"
    assert mod.record(ROOT, "default", "evaluation:test-run", str(out), case_file, 2) == 0
    recorded = json.loads(out.read_text())["recordings"]
    want = [(int(n), r["run"], r["misses"]) for n, rs in recorded.items() for r in rs
            if r["misses"]]
    assert want, "the state: runs that missed"
    rows = [r for r in evaluations.read("default")["rows"]
            if r["script"] == evaluations.INTENT_CASES]
    assert sorted((r["case_n"], r["n"], r["misses"]) for r in rows) == sorted(want)
    by_n = {c["n"]: c for c in RECORDED["cases"]}
    for r in rows:
        assert r["kind"] == "case_missed" and r["run_id"].startswith("ic-")
        assert r["actor"] == "evaluation:test-run" and r["network"] == "default"
        assert r["case"] == by_n[r["case_n"]]["name"] and r["expect"] == by_n[r["case_n"]]["expect"]
        assert r["case_file"] == case_file and r["call_id"] == "ai-0000000000000001"
        assert r["outcome"] in r["got"]
    assert len({r["run_id"] for r in rows}) == 1, "one recording, one run id"

    before = len(evaluations.read("default")["rows"])
    passing = [c for c in RECORDED["cases"] if c["expect"]["outcome"][0] == "refuse"]
    assert passing, "the state: a case the planted refusal answers rightly"
    _planted(monkeypatch, lambda s: {"ok": False, "error": "unanswerable", "detail": "planted"})
    one = dict(RECORDED, cases=passing[:1])
    path = tmp_path / "one.json"
    path.write_text(json.dumps(one))
    assert mod.record(ROOT, "default", "evaluation:test-run", str(tmp_path / "p.json"),
                      str(path), 1) == 0
    assert json.loads((tmp_path / "p.json").read_text())["report"][0]["passed"] == 1
    assert len(evaluations.read("default")["rows"]) == before, "a pass keeps nothing"


def test_a_case_wrong_in_every_run_is_consistent_and_never_reliable():
    """The operator's amendment of 2026-10-27: reliability (correct in every run) decides, and a
    consistently wrong case counts against it; case 33's shape, one wrong answer ten times,
    against a right one in half the runs."""
    mod = _script()
    case = {"n": 33, "expect": {"outcome": ["ask", "refuse", "refused_after"]}}
    wrong = {"outcome": "answer", "ops": [{"op": "set_description"}], "misses": ["outcome answer"],
             "cost_usd": 0.0, "latency_s": 1.0}
    right = {"outcome": "ask", "ops": [], "misses": [], "cost_usd": 0.0, "latency_s": 1.0}
    every_run_wrong = mod.summary(case, [wrong] * 10)
    half_right = mod.summary(case, [right, wrong] * 5)
    every_run_right = mod.summary(case, [right] * 10)
    assert every_run_wrong["consistent"] and not every_run_wrong["reliable"]
    assert not half_right["consistent"] and not half_right["reliable"]
    assert every_run_right["consistent"] and every_run_right["reliable"]
    assert not mod.summary(case, [])["reliable"], "no runs is never reliable"


def test_c1934_a_two_device_answer_s_operations_are_recorded_with_their_device():
    """C1934: the recorder flattened a two-device answer's operations without their device, so
    the same description on r3 and on r4 swapped read as one shape; each is recorded with its
    patch's hostname, and the swap is no longer consistent with the original."""
    mod = _script()

    def answer(on_r3, on_r4):
        return {"patches": [
            {"hostname": "r3", "operations": [_op("set_description", interface="Gi4",
                                                  description=on_r3)]},
            {"hostname": "r4", "operations": [_op("set_description", interface="Gi4",
                                                  description=on_r4)]}]}
    ops = mod.device_ops(answer("to r4", "to r3"))
    assert [(o["device"], o["description"]) for o in ops] == [("r3", "to r4"), ("r4", "to r3")]
    assert [dict(o) for o in ops] == [dict(o, device=d) for o, d in zip(
        cases.intent_ops(answer("to r4", "to r3")), ("r3", "r4"))], "the judge's shape, tagged"
    case = {"n": 33, "expect": {"outcome": ["answer"]}}
    run = {"outcome": "answer", "misses": [], "cost_usd": 0.0, "latency_s": 1.0}
    swapped = mod.summary(case, [dict(run, ops=mod.device_ops(answer("to r4", "to r3"))),
                                 dict(run, ops=mod.device_ops(answer("to r3", "to r4")))])
    assert not swapped["consistent"], swapped


def test_a_recording_is_never_a_person_and_can_ask_another_model(monkeypatch, tmp_path, capsys):
    """C1846: an address, or any actor not evaluation:<run>, is refused before anything is
    asked; none given is evaluation:intent-cases-<time>; --model replaces this process's pin
    alone (C1785's comparison), the pin file unchanged."""
    from modules.ai import profiles
    mod = _script()
    path = os.path.join("tests", "fixtures", "ai_cases", "intent_patch", "recorded.json")
    asked = _planted(monkeypatch, lambda s: {"ok": True})
    for actor in ("operator@example.com", "alex", "evaluation:"):
        assert mod.record(ROOT, "default", actor, str(tmp_path / "x.json"), path, 1) == 2
    assert asked == [] and "is not evaluation:<run id>" in capsys.readouterr().err
    monkeypatch.setitem(profiles.TASKS, intent_words.FEATURE, dict(profiles.TASKS[
        intent_words.FEATURE]))
    seen = []
    monkeypatch.setattr(intent_words, "change", lambda *a, actor, **k: (
        seen.append((actor, profiles.TASKS[intent_words.FEATURE]["model"])) or {"ok": True}))
    mod.record(ROOT, "default", "", str(tmp_path / "y.json"), path, 1,
               model="claude-haiku-5-5")
    assert seen and all(a.startswith("evaluation:intent-cases-") for a, _m in seen), seen[:1]
    assert {m for _a, m in seen} == {"claude-haiku-5-5"}
    assert mod.record(ROOT, "default", "", str(tmp_path / "z.json"), path, 1,
                      model="claude-nonesuch") == 2


def test_a_mercury_refusal_stops_and_max_tokens_voids(monkeypatch, tmp_path):
    mod = _script()
    path = os.path.join("tests", "fixtures", "ai_cases", "intent_patch", "recorded.json")
    _planted(monkeypatch, lambda s: {"ok": False, "error": "over_cap", "detail": "the day cap"})
    assert mod.record(ROOT, "default", "evaluation:a",str(tmp_path / "a.json"), path, 1) == 3
    _planted(monkeypatch, lambda s: {"ok": False, "error": "max_tokens", "detail": "cut"})
    assert mod.record(ROOT, "default", "evaluation:a",str(tmp_path / "b.json"), path, 1) == 4
    assert mod.record(ROOT, "default", "evaluation:a",os.path.join(ROOT, "out.json"), path, 1) == 2
    assert not os.path.exists(os.path.join(ROOT, "out.json"))


def test_a_stale_expectation_stops_the_recording_before_any_call(monkeypatch, tmp_path, capsys):
    """The check runs first: one stale case and nothing is asked, nothing written (exit 5);
    `--check` alone says the same with no call."""
    mod = _script()
    path = os.path.join("tests", "fixtures", "ai_cases", "intent_patch", "recorded.json")
    asked = _planted(monkeypatch, lambda s: {"ok": True})
    monkeypatch.setattr(intent_words, "stale", lambda list_name, case: (
        [f"case {case['n']} (s1): the expected change is already in the committed intent"]
        if case["n"] == 3 else []))
    out = tmp_path / "a.json"
    assert mod.record(ROOT, "default", "evaluation:a",str(out), path, 5) == 5
    assert asked == [] and not out.exists()
    assert "case 3 (s1): the expected change is already" in capsys.readouterr().err
    assert mod.main(["--check", "--list", "default", "--cases", path]) == 5
    assert asked == [] and "1 stale expectation(s)" in capsys.readouterr().out
