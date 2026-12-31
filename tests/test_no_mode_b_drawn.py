"""No v2 template draws "Mode B" (C901, the operator's walks W1 and W2: "'Mode B' in sentences a
person reads"). Mode B is the design's name for a removal a person selects unit by unit with a
reason (CLAUDE.md, "Merge-only; a removal is Mode B"); a screen says what happens in those
words instead. A template's comments (`{# … #}`) may name it; its text and its hovers may not.
"""
import os
import re

from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2 = os.path.join(ROOT, "templates", "v2")
_COMMENT = re.compile(r"\{#.*?#\}", re.S)


def drawn_mode_b(source: str) -> list:
    """Each line of *source*, its comments removed, that still says "Mode B"."""
    return [line.strip() for line in _COMMENT.sub("", source).splitlines() if "Mode B" in line]


def test_c901_no_v2_template_draws_mode_b():
    paths = tracked(V2, suffix=".html")
    assert len(paths) >= 300, len(paths)                 # 359 on 2026-12-31
    found = {}
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            said = drawn_mode_b(fh.read())
        if said:
            found[os.path.relpath(p, ROOT)] = said
    assert found == {}


def test_the_scan_finds_a_hover_and_leaves_a_comment():
    assert drawn_mode_b('<span title="removed (Mode B)">x</span>') == [
        '<span title="removed (Mode B)">x</span>']
    assert drawn_mode_b("{#- a removal is Mode B -#}\n<p>removed</p>") == []
