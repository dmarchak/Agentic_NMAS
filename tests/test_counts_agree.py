"""A count and its noun agree on every v2 page: "1 line", "3 lines", never "line(s)" (C901, the
operator's walk W1: "device(s)/group(s)"). Templates say a count through the `counted` and
`plural` filters, one helper in `modules/words.py`; a template's comments may still write
"(s)", its text, its hovers and the strings its expressions draw may not.
"""
import os
import re

import pytest

from modules import words
from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2 = os.path.join(ROOT, "templates", "v2")
_COMMENT = re.compile(r"\{#.*?#\}", re.S)
# A noun with "(s)", "(es)" or "(ies)" after it, in text or in a quoted string an expression
# draws; a call whose argument is named s, closing its tag (a macro's `answer_and_run(s)`), is
# code, not words.
_EITHER = re.compile(r"\b[a-z]+\((?:i?e)?s\)|'[^'\n]*\w\((?:i?e)?s\)[^'\n]*'")
_CALL = re.compile(r"\b\w+\(s\)\s*-?(\}\}|%\})")


def drawn_either(source: str) -> list:
    """Each line of *source*, its comments removed, that draws a noun with "(s)"."""
    out = []
    for line in _COMMENT.sub("", source).splitlines():
        cleaned = _CALL.sub("", line)
        if _EITHER.search(cleaned):
            out.append(line.strip())
    return out


def test_c901_no_v2_template_draws_a_noun_with_s_in_brackets():
    paths = tracked(V2, suffix=".html")
    assert len(paths) >= 300, len(paths)                 # 359 on 2026-12-31
    found = {}
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            said = drawn_either(fh.read())
        if said:
            found[os.path.relpath(p, ROOT)] = said
    assert found == {}


@pytest.mark.parametrize("line", [
    "<p>{{ n }} line(s) on {{ host }}</p>",
    "<p><strong>{{ n }}</strong> line(s)</p>",
    "<span>{{ n }} line(s) {{ 'to send' }}</span>",
    '<span title="from {{ n }} sent call(s)">x</span>',
    "Steer DHCP on {{ n }} switch(es)",
    "{{ bad }} adjacency(ies) intent implies",
    "{{ t.unit or 'line(s)' }}",
])
def test_the_scan_finds_a_noun_with_s_in_brackets(line):
    assert drawn_either(line) == [line]


@pytest.mark.parametrize("line", [
    "{#- each line(s) -#}<p>x</p>",
    "{%- if s.run %}{{ answer_and_run(s) }}{% endif %}",
    "{%- macro source_options(s) -%}",
    "<select>{{ source_options(s) }}</select>{{ source_why(s) }}</div>",
])
def test_the_scan_leaves_a_comment_and_a_call(line):
    assert drawn_either(line) == []


@pytest.mark.parametrize("n, said", [(0, "0 lines"), (1, "1 line"), (2, "2 lines"),
                                     ("1", "1 line"), (None, "None lines")])
def test_c901_a_count_and_its_noun_agree(n, said):
    assert words.counted(n, "line") == said


def test_c901_an_irregular_plural_is_named():
    assert words.counted(1, "switch", "switches") == "1 switch"
    assert words.counted(3, "switch", "switches") == "3 switches"
    assert words.plural(2, "entry", "entries") == "entries"


def test_c901_the_filters_draw_the_agreeing_words():
    from app import app

    env = app.jinja_env
    said = env.from_string(
        "{{ 1 | counted('line') }}; {{ 4 | counted('line') }}; "
        "<strong>{{ n }}</strong> {{ n | plural('read') }}").render(n=1)
    assert said == "1 line; 4 lines; <strong>1</strong> read"


def test_c901_a_page_draws_one_line_as_one_line():
    """The device's Logs card says one unsynchronised line in the singular, its verb with it."""
    from app import app

    tpl = app.jinja_env.from_string(
        "{{ g.unsync | counted('line') }} {{ 'carries' if g.unsync == 1 else 'carry' }}")
    assert tpl.render(g={"unsync": 1}) == "1 line carries"
    assert tpl.render(g={"unsync": 3}) == "3 lines carry"
    with open(os.path.join(V2, "_logs.html"), encoding="utf-8") as fh:
        logs = fh.read()
    assert "{{ g.unsync | counted('line') }} {{ 'carries' if g.unsync == 1 else 'carry' }}" in logs
