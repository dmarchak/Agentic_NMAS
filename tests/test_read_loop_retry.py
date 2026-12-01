"""One retry after a refused read (C4382; the operator, 2026-11-29: "Agree with your
recommendation 1", with "one more pass after a refusal (the refusal names the forms; each pass
is a call, within the caps)"): `read_loop.LoopFeature.retry_refused` and `read_loop._retry`,
through tests/test_ai_read_loop.py's planted family, feature and gateway (no network, no live
AI), and the toolbar assistant's declaration of it (`assistant.loop_feature`, prompt v8, asked
as v10 on the cost diet's v9).

- A two-pass, one-shape feature that declares the retry: a first pass with a refused read is
  asked once more, its pass the *again* one (its reads run), every read so far attached with
  the refusal's reason; the reads it asks run (ids continuing), are logged before they are
  sent, and the last pass answers with all of them: three calls at most.
- No refusal, no retry: the two passes as before. A retry that asks nothing, or whose reads
  all are refused, is the answer: no paid pass without new evidence; one that asked for reads
  and got none run (or only reads it holds) is said as the iterative path's stop (LOW-4).
- Each pass is the gateway's to judge: a cap reached at the retry leaves the first answer.
- Declared only by a one-shape two-pass feature.
"""
import json

import pytest

from modules.ai import read_loop as RL
from tests.test_ai_read_loop import (DPID1, FakeGateway, First, _ask, _feature,  # noqa: F401
                                     _first, _run, class_on)

BAD = _ask("switch_flows", dpid="not-a-dpid")


def _retrying(**over):
    return _feature(**dict(dict(one_shape=True, retry_refused=True), **over))


def _sent(call) -> list:
    return json.loads(call["parts"].get(RL.READS_PART) or "[]")


def _pass(call) -> str:
    return call["parts"].get(RL.PASS_PART) or ""


def test_a_refused_read_is_retried_once_then_the_last_pass_answers():
    gw = FakeGateway(_first(BAD),
                     _first(_ask("switch_flows", dpid=DPID1)),
                     _first(cites=("pack:1", "read:2")))
    got = _run(gw, feature=_retrying())
    assert len(gw.calls) == 3 and got["pass"] == 3, got["words"]
    assert [_pass(c) for c in gw.calls] == [RL.PASS_WORDS["first"], RL.PASS_WORDS["again"],
                                           RL.PASS_WORDS["last"]]
    (refused,) = _sent(gw.calls[1])
    assert refused["verdict"] == "refused" and "not-a-dpid" in refused["reason"], \
        "the refusal and its reason reach the retry"
    assert [(r["id"], r["verdict"]) for r in got["reads"]] == [("read:1", "refused"),
                                                               ("read:2", "run")]
    assert [r["id"] for r in _sent(gw.calls[2])] == ["read:1", "read:2"]
    assert len(got["loops"]) == 2, "the retry's reads logged before they are sent"
    assert got["state"] == "answered" and got["answer"].cites == ["pack:1", "read:2"]
    assert got["retried"] is True and "retried once, then answered" in got["words"]


def test_without_a_refusal_there_is_no_retry():
    gw = FakeGateway(_first(_ask("topology")), _first(cites=("pack:1", "read:1")))
    got = _run(gw, feature=_retrying())
    assert len(gw.calls) == 2 and got["pass"] == 2
    assert _pass(gw.calls[1]) == RL.PASS_WORDS["last"] and "retried" not in got


def test_a_retry_that_asks_nothing_is_the_answer():
    gw = FakeGateway(_first(BAD, _ask("topology")), _first(cites=("pack:1", "read:2")))
    got = _run(gw, feature=_retrying())
    assert len(gw.calls) == 2 and got["pass"] == 2 and got["state"] == "answered"
    assert got["answer"].cites == ["pack:1", "read:2"]
    assert "the retry pass answered" in got["words"]


def test_a_retry_whose_reads_are_all_refused_is_the_answer_with_no_paid_pass_more():
    gw = FakeGateway(_first(BAD), _first(_ask("switch_flows", dpid="still-not")))
    got = _run(gw, feature=_retrying())
    assert len(gw.calls) == 2, "no third call without new evidence"
    assert [r["verdict"] for r in got["reads"]] == ["refused", "refused"]
    assert "none of the retry's reads ran" in got["words"]


def test_a_retry_whose_reads_never_run_is_said_as_a_stop_never_as_still_reading():
    """The second review of 2026-11-29 (LOW-4): the retry's answer was asked under the again
    pass's words, so one whose reads none ran is the iterative path's stop (`_stopped`), in its
    words (`stopped_lead`), never an answer that stands while it says it is reading."""
    gw = FakeGateway(_first(BAD), _first(_ask("switch_flows", dpid="still-not")))
    got = _run(gw, feature=_retrying())
    assert got.get("stopped") == {"rounds": 1, "why": "every new read it asked for was refused "
                                                      "or cut to nothing"}, got.get("stopped")
    assert RL.stopped_lead(got["stopped"]) == (
        "The AI stopped after 1 round of reads: every new read it asked for was refused or cut "
        "to nothing")
    assert "answer stands" not in got["words"], got["words"]


def test_a_retry_asking_only_what_it_holds_is_said_as_a_stop():
    gw = FakeGateway(_first(BAD, _ask("topology")), _first(_ask("topology")))
    got = _run(gw, feature=_retrying())
    assert len(gw.calls) == 2, "no third call without new evidence"
    assert got.get("repeated") and (got.get("stopped") or {}).get("rounds") == 1, got
    assert "already answered in this investigation" in got["stopped"]["why"], got["stopped"]


def test_the_assistant_says_a_stopped_retry_as_a_stop(monkeypatch):
    """The toolbar assistant draws the stop beside the answer (`assistant.settle`)."""
    from modules.ai import assistant, calls

    monkeypatch.setattr(calls, "record_use", lambda *a, **k: None)
    monkeypatch.setattr(assistant, "drawn", lambda words, prep, **kw: {
        "ok": True, "state": "answered", "answer": "Reading the interface first."})
    got = {"state": "answered", "answer": object(), "first": {"call_id": "c1"},
           "answer_call": "c2", "reads": [],
           "stopped": {"rounds": 1, "why": "every new read it asked for was refused or cut "
                                           "to nothing"}}
    out = assistant.settle(got, {"drawn": [], "place": {}}, actor="person:p")
    assert out.get("note", "").startswith(
        "The AI stopped after 1 round of reads: every new read"), out
    answered = dict(got, stopped=None)
    assert "note" not in assistant.settle(answered, {"drawn": [], "place": {}}, actor="p")


def test_a_cap_reached_at_the_retry_leaves_the_first_answer():
    gw = FakeGateway(_first(BAD), {"error": "over_cap", "detail": "the day's cap"})
    got = _run(gw, feature=_retrying())
    assert len(gw.calls) == 2 and got["state"] == "first_pass"
    assert got["answer"].claim == "a scan from 192.0.2.5"
    assert "the retry second pass not run: a cap is reached: the day's cap" in got["words"]


def test_a_feature_that_does_not_declare_it_is_not_retried():
    gw = FakeGateway(_first(BAD))
    got = _run(gw, feature=_feature(one_shape=True))
    assert len(gw.calls) == 1 and "second pass not run: no read was run" in got["words"]


@pytest.mark.parametrize("over", [dict(one_shape=False),
                                  dict(iterative=True, again=(("ping", 1), First), max_reads=9,
                                       wall_s=240.0)])
def test_only_a_one_shape_two_pass_feature_may_declare_it(over):
    _feature(**over)                                   # declarable without the retry
    with pytest.raises(RL.Undeclarable, match="retry after a refused read"):
        _retrying(**over)


def test_the_assistant_declares_it_and_its_prompt_v8_says_so():
    from modules.ai import assistant, prompts

    # v10 asks v8's words on v9's diet (the rebase onto the cost diet, 2026-11-29); v8 stays.
    # v11 (C4416, 2026-12-01) keeps v10's read lines.
    assert assistant.PROMPT == ("assistant", 11)
    # C4413: the assistant's loop is iterative, so every pass after a refused read may ask
    # again (the retry is part of it; an iterative feature may not also declare it).
    feature = assistant.loop_feature([])
    assert feature.iterative is True and feature.again is not None
    assert feature.retry_refused is False
    for version in (8, 10, 11):
        text = prompts.load("assistant", version)["text"]
        assert "any show form the device's own CLI offers" in text, version
        assert '"interfaces GigabitEthernet3 description"' in text, version
        assert "you may ask once more" in text and "as one word" in text, version
    assert "any show form the device's own CLI offers" in assistant.read_set()


def test_prompt_v10_is_v9s_diet_with_v8s_read_lines():
    """v10 holds both: every line v9 (the cost diet) added to v7, and every line v8 (the
    device's own read forms and the retry) added to v7, and nothing else."""
    from modules.ai import prompts

    def lines(v):
        return prompts.load("assistant", v)["text"].splitlines()

    v7, v8, v9, v10 = (lines(v) for v in (7, 8, 9, 10))
    from_v8 = [ln for ln in v8 if ln not in v7]
    from_v9 = [ln for ln in v9 if ln not in v7]
    assert from_v8 and from_v9
    assert all(ln in v10 for ln in from_v8), "v8's read forms and retry words"
    assert all(ln in v10 for ln in from_v9), "the diet's words"
    assert sorted(ln for ln in v10 if ln not in v9) == sorted(from_v8)
    assert all(ln in v10 for ln in v9), "nothing of v9 dropped"


def test_the_assistants_retry_pass_reads_pass_1s_cached_prefix_and_asks_the_models_maximum():
    """The retry is one more call whose system prefix (the prompt, the screens, the plans, the
    read set) is pass 1's byte for byte and marked, so the provider's cache answers it, and it
    asks the model's maximum like every assistant call (the operator, 2026-12-01: "Remove token
    caps"; C4412); only its user turn differs (the pass's words and the reads)."""
    from modules.ai import profiles
    from modules.ai import assistant, gateway, triggers

    feature = assistant.loop_feature([])
    data, ctx = {"question": "what does show interfaces say?"}, {"screens": ["Devices"]}
    refused = {"id": "read:1", "op": "show", "args": {"device": "r2", "words": "intrefaces"},
               "why": "w", "hypothesis": "h", "verdict": "refused",
               "reason": "the device offers interfaces at word 1"}
    first = RL.first_request(feature, data, ctx, plain=False)
    again = RL.again_request(feature, data, ctx, [refused])
    assert again[0] == first[0] == assistant.PROMPT and again[1] is first[1]
    bodies = [gateway.request_body("assistant", p, s, parts, context=c, kind=triggers.PERSON)
              ["body"] for p, s, parts, c in (first, again)]
    assert bodies[0]["system"] == bodies[1]["system"], "the retry misses no cached byte"
    assert bodies[1]["system"][-1]["cache_control"] == {"type": "ephemeral"}
    assert again[2][RL.PASS_PART] == RL.PASS_WORDS["again"] != first[2][RL.PASS_PART]
    assert "intrefaces" in again[2][RL.READS_PART], "the refusal rides in the user turn"
    assert gateway.asked_tokens("claude-opus-5-5", 12_000, feature="assistant")[0] == \
        profiles.max_output("claude-opus-5-5")
