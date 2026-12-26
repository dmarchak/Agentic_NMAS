"""C903 (request R2, an agreed design): every value the Devices table's Status, Intent and
Startup columns can draw has its entry in the manual.

The values are read from the code that draws them, by parsing modules/device_list.py: every
dict literal with a constant "state" and a "words" key (the words' text up to its first
placeholder, each branch of a conditional), and the Startup words (`STARTUP_WORDS`,
`STARTUP_NEVER`). Each value's name (its words up to a ": " reason) must be in the manual's
Devices page under Status, Intent or Startup (docs/manual/screens/devices.md), and every intent
state (`device_list.STATES`) must be drawn by a constant there or named below with the phrase
the manual gives it. A state added without its entry fails here, named. The headers' (i) that
open those entries are held by tests/test_devices_sort_in_a_browser.py, which draws them.
"""

import ast
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "modules", "device_list.py")
MANUAL = os.path.join(ROOT, "docs", "manual", "screens", "devices.md")
SECTIONS = ("status", "intent", "startup")

#: Intent states whose words are no constant in the code, with the phrase the manual gives them:
#: a pending row's words are its onboarding's progress (`onboarding_progress.row_words`).
NOT_CONSTANT = {"pending": "where its onboarding has got to"}


def _texts(node) -> list:
    """The constant text a words expression draws: a string; an f-string's text before its
    first placeholder; each branch of a conditional. A name or a call draws none here."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        lead = ""
        for part in node.values:
            if not (isinstance(part, ast.Constant) and isinstance(part.value, str)):
                break
            lead += part.value
        return [lead] if lead.strip() else []
    if isinstance(node, ast.IfExp):
        return _texts(node.body) + _texts(node.orelse)
    return []


def drawn(source: str) -> set:
    """``{(state, words)}``: what the list's code draws in its three columns."""
    tree = ast.parse(source)
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            keys = [k.value if isinstance(k, ast.Constant) else None for k in node.keys]
            if "state" in keys and "words" in keys:
                state = node.values[keys.index("state")]
                if isinstance(state, ast.Constant):
                    out |= {(state.value, w) for w in _texts(node.values[keys.index("words")])}
        elif isinstance(node, ast.Assign) and any(
                getattr(t, "id", "") == "STARTUP_WORDS" for t in node.targets):
            for k, v in zip(node.value.keys, node.value.values):
                out |= {(k.value, w) for w in _texts(v.elts[0])}
    return out


def sections(text: str) -> str:
    """The manual's Status, Intent and Startup entries, each to the next heading."""
    got = []
    for s in SECTIONS:
        m = re.search(rf"^## [^\n]*\{{#{s}\}}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
        assert m, f"docs/manual/screens/devices.md has no section {{#{s}}}"
        got.append(m.group(1))
    return "\n".join(got)


def missing(source: str, manual: str) -> list:
    """Each drawn value whose name the manual's three entries do not hold."""
    said = re.sub(r"\s+", " ", sections(manual)).lower()
    return sorted(f"{state}: {words!r}" for state, words in drawn(source)
                  if re.sub(r"\s+", " ", words.split(": ")[0]).strip().lower() not in said)


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_every_value_the_columns_draw_has_its_entry():
    source, manual = _read(SOURCE), _read(MANUAL)
    # The parse's population: 20 values measured on 2026-12-26; one that stopped seeing a
    # shape of literal would find fewer.
    assert len(drawn(source)) >= 17, sorted(drawn(source))
    assert missing(source, manual) == []


def test_every_intent_state_is_drawn_and_explained():
    from modules import device_list
    states = {s for s, _w in drawn(_read(SOURCE))}
    unexplained = [s for s in device_list.STATES if s not in states and s not in NOT_CONSTANT]
    assert unexplained == [], ("an intent state with no words the manual can be checked "
                               "against", unexplained)
    said = re.sub(r"\s+", " ", sections(_read(MANUAL)))
    for state, phrase in NOT_CONSTANT.items():
        assert phrase in said, (state, phrase)


def test_a_new_value_without_its_entry_is_found():
    """Planted: a state the code would draw and the manual does not explain, in each shape the
    parse reads, is named; the same source against a manual that explains it is not."""
    source = ("A = {'state': 'parked', 'words': 'parked by policy'}\n"
              "B = {'state': 'held', 'words': f'held by {who}'}\n"
              "C = {'state': 'odd', 'words': ('odd one' if x else f'odd two {y}')}\n"
              "STARTUP_WORDS = {'stale': ('startup stale', 'why')}\n")
    manual = _read(MANUAL)
    assert missing(source, manual) == sorted([
        "held: 'held by '", "odd: 'odd one'", "odd: 'odd two '",
        "parked: 'parked by policy'", "stale: 'startup stale'"])
    told = manual.replace("## Startup {#startup}\n", "## Startup {#startup}\n\nparked by policy, "
                          "held by x, odd one, odd two, startup stale\n")
    assert missing(source, told) == []
