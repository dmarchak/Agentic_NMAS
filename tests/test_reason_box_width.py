"""A reason box is wide enough to read what is typed in it (C901, item 16: the operator's
walk W1 found the removal's reason box too narrow; the card-foot rule reached only an input in
`.op-ft`). Read from the stylesheet's own rules, comments removed."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _full_width_selectors(css: str) -> list:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    wide = []
    for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        if re.search(r"(?:^|;)\s*width:\s*100%", body):
            wide += [s.strip() for s in selectors.split(",")]
    return wide


def test_c901_a_reason_box_outside_a_card_foot_is_full_width():
    """A reason typed in a card's body (a removal's, a reservation's) sat in a browser-default
    box too narrow to read; the reason box's rule reaches every text input in an `.op-reason`,
    not only one in a card's foot."""
    with open(os.path.join(ROOT, "static", "css", "nmas-v2.css"), encoding="utf-8") as fh:
        wide = _full_width_selectors(fh.read())
    assert len(wide) >= 5, wide                       # the reader finds the sheet's rules
    assert '.op-reason input[type="text"]' in wide


def test_the_reader_finds_a_planted_rule_and_ignores_a_comment():
    assert _full_width_selectors('a, .x input { width: 100%; }') == ["a", ".x input"]
    assert _full_width_selectors('/* .x { width: 100%; } */ .y { max-width: 100%; }') == []
