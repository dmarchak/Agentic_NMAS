"""C4628: positional masking's unkeyed answers are kept by a digest of the text.

History's readers (activity-days, history-newest) mask the same heal and AI rows again at
every run: on the host (2026-12-22) one build of a network's 14 days made 7,396 such calls,
1.2 s of 4.2 s. The answer is a function of the text alone, so a text masked before is
answered from what was kept.

- A text masked twice gets the same answer, the second the kept one, and the kept answer is
  the masked one, a diff's marked line included.
- Two texts of the same length each get their own answer.
- A keyed call (the reads engine's fingerprints) and a long text (a configuration) are never
  kept, and no text is held: only its digest.
- Past the characters budget, what is kept is cleared whole.
"""
from modules import redact

TEXTS = [
    "snmp-server community Xq7pLm RO",
    "username backup privilege 15 secret 0 hunter22",
    "+snmp-server community abc123 RO",
    "the step said: no line in a secret's position",
]


def _nothing_kept():
    """What is kept cleared, so a test reads only its own (kept answers are the masked ones,
    so one left by another test changes no answer)."""
    with redact._positional_kept_lock:
        redact._POSITIONAL_KEPT.clear()
        redact._positional_kept_chars = 0


def _fresh(text):
    """The answer computed as `redact_positional` computes it, with nothing kept."""
    out = redact._positional(text, False)
    return redact._DIFF_MARKED.sub(lambda m: m.group(1) + redact._positional(m.group(2), False),
                                   out)


def test_a_text_masked_twice_is_answered_from_what_was_kept():
    _nothing_kept()
    first = [redact.redact_positional(t) for t in TEXTS]
    second = [redact.redact_positional(t) for t in TEXTS]
    assert first == [_fresh(t) for t in TEXTS]
    assert "Xq7pLm" not in first[0] and "hunter22" not in first[1] and "abc123" not in first[2]
    assert first[2].startswith("+snmp-server community ")
    assert all(a is b for a, b in zip(first, second)), "the second answer is the kept one"


def test_two_texts_of_one_length_each_get_their_own_answer():
    _nothing_kept()
    a, b = "snmp-server community AAAAAA RO", "snmp-server location BBBBBBBBBB"
    assert len(a) == len(b)
    assert redact.redact_positional(a) == _fresh(a)
    assert redact.redact_positional(b) == _fresh(b) == b
    assert redact.redact_positional(a) == _fresh(a) != a


def test_a_keyed_call_and_a_long_text_are_never_kept_and_no_text_is_held():
    _nothing_kept()
    redact.redact_positional(TEXTS[0], "run-1")
    assert redact._POSITIONAL_KEPT == {}
    long = "\n".join([TEXTS[0]] * 200)
    assert len(long) > redact._POSITIONAL_KEPT_TEXT
    assert redact.redact_positional(long) == _fresh(long)
    assert redact._POSITIONAL_KEPT == {}
    redact.redact_positional(TEXTS[0])
    (key, (table, value)), = redact._POSITIONAL_KEPT.items()
    assert isinstance(key, bytes) and len(key) == 16 and value == _fresh(TEXTS[0])
    assert table is redact._POSITIONAL


def test_an_answer_kept_under_another_table_is_never_served(monkeypatch):
    """The log canary removes a pattern and must see its shape leak
    (tests/test_reveal_and_log_redaction.py): an answer kept under the whole table is not the
    answer under the table without it."""
    _nothing_kept()
    line = TEXTS[0]
    assert "Xq7pLm" not in redact.redact_positional(line)
    monkeypatch.setattr(redact, "_POSITIONAL",
                        tuple(p for p in redact._POSITIONAL if not p[1].search(line)))
    assert redact.redact_positional(line) == line, "no pattern left to mask it"


def test_past_the_budget_what_is_kept_is_cleared_whole(monkeypatch):
    _nothing_kept()
    monkeypatch.setattr(redact, "_POSITIONAL_KEPT_CHARS",
                        len(_fresh(TEXTS[0])) + len(_fresh(TEXTS[3])) - 1)
    redact.redact_positional(TEXTS[0])
    redact.redact_positional(TEXTS[3])
    assert len(redact._POSITIONAL_KEPT) == 1, "the second would pass the budget: cleared first"
    assert redact.redact_positional(TEXTS[3]) == _fresh(TEXTS[3])
