"""C2842: a row a person has put state in keeps that state on its own record through a redraw.

The live merge (`static/js/nmas_v2.js`, `mergeChildren`) matches a redrawn child to the child
it was by its key (`keyOf`: `id`, `data-key`, `data-keep`), and an unkeyed child to the next
unkeyed child of the same tag. So in a list whose rows carry no key, a row arriving above
shifts every row down one slot while each slot keeps what the person did in it: a ticked box,
an open disclosure, a typed field or a chosen option now sits beside the next record. That is
a wrong thing that looks right (CLAUDE.md, "Never let a wrong thing look like a working
thing"), and 65 such elements were found on 2026-12-07 in 34 live templates.

This holds the SHAPE: in every template that redraws live (tests/test_live_details_keep.py's
`live_templates`, the population it already defines: an `nmas:` trigger from the body or
Needs attention's, and every template those include or import), every `{% for %}` loop whose
row holds a person's state (a `<details>`, `<textarea>`, `<select>`, or an `<input>` that is not
hidden) draws each element at the row's top level that is or holds that state with a key the
merge reads. Elements that hold none are redrawn whole by place, which loses nothing. A loop's
own `{% else %}` (what draws when there are no rows) is not a row.

What it assumes stays true: a row's elements are written in the loop's body (a macro called
there draws elements this cannot see), and the merge reads the three attributes `keyOf` reads,
which `test_the_keys_are_the_ones_the_merge_reads` holds. The population has a floor, and
planted rows are found.
"""

import os
import re

from tests.test_live_details_keep import live_templates

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COMMENT = re.compile(r"\{#.*?#\}", re.S)
FOR = re.compile(r"\{%-?\s*for\b.*?%\}", re.S)
ENDFOR = re.compile(r"\{%-?\s*endfor\s*-?%\}")
BLOCK = re.compile(r"\{%-?\s*(if|endif|for|endfor|else)\b.*?%\}", re.S)
TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9-]*)\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.S)
#: A person's state: what they open, type, choose or tick.
STATE = re.compile(r"<(?:details|textarea|select)\b|<input\b(?![^>]*type=\"hidden\")")
#: The attributes `keyOf` reads (nmas_v2.js).
KEYS = ("id", "data-key", "data-keep")
KEY = re.compile(r"\s(?:" + "|".join(KEYS) + r")\s*=")
VOID = {"input", "br", "img", "hr", "meta", "link", "wbr", "source", "col", "area"}


def _body_end(text: str, start: int) -> int:
    """Where the loop whose body starts at *start* ends (nested loops counted)."""
    depth, i = 1, start
    while True:
        f, e = FOR.search(text, i), ENDFOR.search(text, i)
        if not e:
            return len(text)
        if f and f.start() < e.start():
            depth, i = depth + 1, f.end()
            continue
        depth, i = depth - 1, e.end()
        if not depth:
            return e.start()


def _row_of(body: str) -> str:
    """*body* up to its loop's own `{% else %}`."""
    ifs = fors = 0
    for m in BLOCK.finditer(body):
        word = m.group(1)
        if word in ("if", "for", "endif", "endfor"):
            step = 1 if word in ("if", "for") else -1
            if word.endswith("if"):
                ifs += step
            else:
                fors += step
        elif not ifs and not fors:
            return body[:m.start()]
    return body


def _top_level(row: str) -> list:
    """[(tag, attributes, offset, the element's whole text)] for each element opened at the
    row's top level; a nested loop at the top level is its own loop, scanned on its own."""
    out, depth, i = [], 0, 0
    while True:
        f, t = FOR.search(row, i), TAG.search(row, i)
        if not t:
            return [(n, a, s, row[s:e if e is not None else len(row)]) for n, a, s, e in out]
        if f and f.start() < t.start() and depth == 0:
            i = _body_end(row, f.end())
            continue
        close, name, attrs = t.group(1), t.group(2).lower(), t.group(3)
        if close:
            depth -= 1
            if depth == 0 and out and out[-1][3] is None:
                out[-1][3] = t.end()
        else:
            opens = name not in VOID and not attrs.rstrip().endswith("/")
            if depth == 0:
                out.append([name, attrs, t.start(), None if opens else t.end()])
            if opens:
                depth += 1
        i = t.end()


def state_loops(templates: dict) -> list:
    """[(template, line, row)] for every loop whose row holds a person's state."""
    out = []
    for f, raw in sorted(templates.items()):
        text = COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), raw)
        for m in FOR.finditer(text):
            row = _row_of(text[m.end():_body_end(text, m.end())])
            if STATE.search(row):
                out.append((f, m.end(), text, row))
    return out


def unkeyed(templates: dict) -> list:
    """'template:line <tag>' for each element at a state loop's top level that is or holds a
    person's state and carries no key the merge reads."""
    out = []
    for f, at, text, row in state_loops(templates):
        for name, attrs, offset, whole in _top_level(row):
            if STATE.search(whole) and not KEY.search(" " + attrs):
                out.append(f"{f}:{text.count(chr(10), 0, at + offset) + 1} <{name}>")
    return out


def test_the_population_has_its_floor():
    loops = state_loops(live_templates())
    # Measured 2026-12-07: 112 loops in 53 of the 186 live templates.
    assert len(loops) >= 100, len(loops)
    assert len({f for f, *_ in loops}) >= 45


def test_every_row_a_person_works_in_is_keyed():
    assert unkeyed(live_templates()) == [], (
        "a row a person ticks, opens, types or chooses in, in a live region, is merged by "
        "place unless it carries a key (id, data-key or data-keep): a row arriving above moves "
        "the person's state onto the next record (C2842). Key it by its record, never by "
        "loop.index where rows can arrive above it")


def test_planted_rows_are_found():
    planted = {"_planted.html": (
        '<ul hx-trigger="nmas:goldens from:body">{% for d in devices %}'
        '<li><label><input type="checkbox" name="d" value="{{ d }}"> {{ d }}</label></li>'
        "{% endfor %}</ul>"
        "{% for d in devices %}<label><input type=\"checkbox\" name=\"e\"></label>{% endfor %}"
        "{% for d in devices %}<details><summary>s</summary></details>{% endfor %}"
        "{% for d in devices %}<select name=\"s\"></select>{% endfor %}"
        "{% for d in devices %}<textarea name=\"t\"></textarea>{% endfor %}")}
    assert unkeyed(planted) == ["_planted.html:1 <li>", "_planted.html:1 <label>",
                                "_planted.html:1 <details>", "_planted.html:1 <select>",
                                "_planted.html:1 <textarea>"]


def test_a_keyed_or_stateless_row_is_not_found():
    planted = {"_planted.html": (
        '{% for d in devices %}<li data-key="d-{{ d }}"><input type="checkbox"></li>{% endfor %}'
        '{% for d in devices %}<li id="d-{{ d }}"><input type="checkbox"></li>{% endfor %}'
        '{% for d in devices %}<details data-keep="d-{{ d }}"></details>{% endfor %}'
        # hidden inputs carry no person's state
        '{% for d in devices %}<input type="hidden" name="d" value="{{ d }}">{% endfor %}'
        # a stateless sibling of a keyed stateful element is redrawn by place, losing nothing
        '{% for d in devices %}<h3>{{ d }}</h3><details data-keep="x-{{ d }}"></details>'
        "{% endfor %}"
        # the loop's own else is not a row
        '{% for d in devices %}<p>{{ d }}</p>{% else %}<label><input name="n"></label>'
        "{% endfor %}")}
    assert unkeyed(planted) == []


def test_each_branch_of_a_row_is_its_own_element():
    planted = {"_planted.html": (
        "{% for s in steps %}{% if s.done %}<li data-key=\"s-{{ s.id }}\">done</li>"
        "{% else %}<li><input type=\"checkbox\" name=\"s\"></li>{% endif %}{% endfor %}")}
    assert unkeyed(planted) == ["_planted.html:1 <li>"]


def test_the_keys_are_the_ones_the_merge_reads():
    """The three attributes this holds are exactly those `keyOf` reads, by its own source."""
    js = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
    body = re.search(r"function keyOf\(n\) \{(.*?)\n  \}", js, re.S)
    assert body, "nmas_v2.js has no keyOf"
    assert tuple(re.findall(r"getAttribute\('([^']+)'\)", body.group(1))) == KEYS
