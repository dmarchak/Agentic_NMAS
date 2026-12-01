"""C4397 (the blind grading of prompt v10, 2026-11-30): Haiku answered four device questions from
reads it had run, citing them (`read:1` …), and set ``covered`` false, which says whether the
MANUAL'S passages cover the question; `assistant.drawn` drew each as "The manual doesn't cover
this" and recorded a gap. An answer citing a read Mercury ran is answered, whatever the flag;
only a read that ran counts (a refused or failed one grounds nothing).
"""
from modules.ai import assistant, schemas

PERSON = "person@example.invalid"


def _words(**over):
    assistant.PROMPT  # noqa: B018 (the registry's models are registered at import)
    model = schemas.REGISTRY[("assistant", 6)]
    base = {"answer": "r2's GigabitEthernet3 is described as a point-to-point link to s2.",
            "cites": ["read:1"], "covered": False, "screens": [], "plan": None,
            "handoff": None, "reads": [], "no_tool": None, "confidence": None}
    return model.model_validate(dict(base, **over))


def _read(verdict="run", rid="read:1"):
    return {"id": rid, "op": "intent", "args": {"device": "r2"}, "verdict": verdict,
            "reason": "", "run": ""}


def _drawn(words, records, monkeypatch):
    from modules.ai import calls
    uses = []
    monkeypatch.setattr(calls, "record_use", lambda *a, **k: uses.append(a[1]) or {})
    got = assistant.drawn(words, {"place": {}, "drawn": []}, actor=PERSON,
                          call_id="ai-0123456789abcdef", cost_usd=0.0, records=records)
    return got, uses


def test_an_answer_citing_a_read_that_ran_is_answered_whatever_its_flag(monkeypatch):
    got, uses = _drawn(_words(), [_read()], monkeypatch)
    assert got["state"] == "answered" and got["gap"] is False, got
    assert got["answer"].startswith("r2's GigabitEthernet3"), got
    assert [s["id"] for s in got["sources"] if s.get("kind") == "read"] == ["read:1"]
    assert uses == ["shown: answered"], uses


def test_a_read_that_did_not_run_grounds_nothing(monkeypatch):
    for verdict in ("refused", "failed"):
        got, _uses = _drawn(_words(), [_read(verdict)], monkeypatch)
        assert got["state"] == "not_covered", (verdict, got)


def test_citing_a_read_that_was_never_asked_grounds_nothing(monkeypatch):
    got, _uses = _drawn(_words(cites=["read:2"]), [_read()], monkeypatch)
    assert got["state"] == "not_covered", got


def test_with_no_read_cited_the_manuals_flag_still_decides(monkeypatch):
    """The property's control: an answer citing no read, ``covered`` false, is not covered."""
    got, _uses = _drawn(_words(cites=[]), [_read()], monkeypatch)
    assert got["state"] == "not_covered", got


import pytest  # noqa: E402 (beside the cases below, the file's only parametrized ones)


@pytest.mark.parametrize("second,said", [
    ({"ok": False, "error": "max_tokens", "detail": "", "call_id": "ai-2"},
     "it stopped at the most it may write, with no answer"),
    ({"ok": False, "error": "timeout", "detail": "no answer in 120 s", "call_id": "ai-2"},
     "the call failed (timeout: no answer in 120 s)"),
    ({"ok": True, "why": "it cites read:9, which never ran", "call_id": "ai-2"},
     "Mercury's check refused it (it cites read:9, which never ran)"),
])
def test_an_answer_after_the_reads_that_could_not_be_used_is_said_never_a_gap(monkeypatch,
                                                                              second, said):
    """The operator, 2026-12-01: "propose changes to s1 and s2 …" read three things, then the
    answer after them was cut off at the 2,000 tokens then capped (Opus thinking); the first
    pass's "I'm reading …" was drawn as "The manual doesn't cover this" and recorded as a gap.
    A second pass that failed, was cut off or was refused is said as that, the reads it ran
    listed, nothing recorded as the manual's gap."""
    from modules.ai import calls
    monkeypatch.setattr(calls, "record_use", lambda *a, **k: {})
    first = _words(answer="Before proposing a change I'm reading s1's and s2's intent.",
                   cites=[], covered=True)
    records = [_read(rid=f"read:{n}") for n in (1, 2, 3)]
    got = {"state": "first_pass", "answer": first, "reads": records, "call_ids": ["ai-1", "ai-2"],
           "first": {"ok": True, "call_id": "ai-1"}, "second": second, "cost_usd": 0.1}
    out = assistant.settle(got, {"place": {}, "drawn": [], "model": None}, actor=PERSON)
    assert out["state"] == "refused" and out["gap"] is False, out
    assert out["detail"].startswith("Mercury ran 3 reads, but the model's answer after them "
                                    "could not be used: " + said), out["detail"]
    assert "Nothing was proposed or changed" in out["detail"]
    assert [r["id"] for r in out["reads"]] == ["read:1", "read:2", "read:3"]
