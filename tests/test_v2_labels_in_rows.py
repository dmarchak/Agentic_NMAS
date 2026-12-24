"""C4251: History's row label (`.lq-lab`, styled for `.lq-row`'s label column,
static/css/nmas-v2.css) is drawn only inside an `.lq-row`, or in a parent that stacks it above
its control.

C2968's form on SDN › Policies put the label bare beside a textarea, where it sat on neither
the control's top nor its baseline; only that form was fixed. This scan holds the shape over
every v2 template (Jinja neutralised and parsed, as tests/test_v2_swaps_never_silent.py parses
them): an element whose class names `lq-lab` fails, naming the template and its line, unless
an ancestor's class names `lq-row` or its parent's class is one the stylesheet stacks (a rule
of that one class setting `flex-direction: column`, so the label sits above its control).
Planted shapes show the scan finds it, and a floor on the labels it passes shows it reads the
templates that hold them. Where a label sits in a real browser is the row's second half, not
built here.
"""
import os
import re
from html.parser import HTMLParser

from tests.test_v2_swaps_never_silent import V2, VOID, _neutral, _templates

LABEL, ROW = "lq-lab", "lq-row"
CSS = os.path.join(os.path.dirname(V2), "..", "static", "css", "nmas-v2.css")


def stacking(css: str) -> set:
    """Each class whose own one-class rule stacks its children (`flex-direction: column`)."""
    return {m.group(1) for m in re.finditer(r"^\.([\w-]+)\s*\{([^}]*)\}", css, re.M)
            if re.search(r"flex-direction:\s*column", m.group(2))}


def _stacks() -> set:
    with open(CSS, encoding="utf-8") as fh:
        return stacking(fh.read())


class _Labels(HTMLParser):
    """Each `.lq-lab` element, inside an `.lq-row` (counted) or bare (named by its line)."""

    def __init__(self, stacks=frozenset()):
        super().__init__(convert_charrefs=True)
        self.stack, self.inside, self.bare, self.stacks = [], 0, [], set(stacks)

    def _element(self, tag, attrs):
        classes = (dict(attrs).get("class") or "").split()
        if LABEL in classes:
            parent = self.stack[-1][1] if self.stack else []
            if any(ROW in c for _t, c in self.stack) or self.stacks & set(parent):
                self.inside += 1
            else:
                self.bare.append((self.getpos()[0], tag))
        return classes

    def handle_starttag(self, tag, attrs):
        classes = self._element(tag, attrs)
        if tag not in VOID:
            self.stack.append((tag, classes))

    def handle_startendtag(self, tag, attrs):
        self._element(tag, attrs)

    def handle_endtag(self, tag):
        if any(t == tag for t, _c in self.stack):
            while self.stack and self.stack.pop()[0] != tag:
                pass


def labels(src: str, stacks=frozenset()) -> _Labels:
    s = _Labels(stacks)
    s.feed(_neutral(src))
    s.close()
    return s


class TestTheScanFindsTheShape:
    def test_a_bare_label_beside_its_control_is_named(self):
        s = labels('<form><div class="sdn-pol">\n<label class="lq-lab" for="w">Words</label>'
                   '<textarea id="w"></textarea></div></form>')
        assert s.bare == [(2, "label")] and s.inside == 0

    def test_a_label_in_a_row_passes_and_one_after_the_row_closes_does_not(self):
        s = labels('<div class="lq-row is-open"><span class="lq-lab {{ x }}">Ask</span>'
                   '<input type="text"></div><span class="lq-lab">After</span>')
        assert s.inside == 1 and s.bare == [(1, "span")]

    def test_a_label_inside_a_row_through_a_wrapper_passes(self):
        s = labels('<div class="lq-row">{% if a %}<div class="col">{% endif %}'
                   '<label class="lq-lab">In</label></div>')
        assert s.inside == 1 and s.bare == []

    def test_a_label_whose_parent_stacks_passes_and_a_grandparent_s_does_not(self):
        css = ".iw-row { display: flex; flex-direction: column; gap: 4px; }\n.side { gap: 4px; }"
        stacks = stacking(css)
        assert stacks == {"iw-row"}
        s = labels('<form class="iw-row"><label class="lq-lab">Words</label><input></form>'
                   '<div class="iw-row"><div class="side"><label class="lq-lab">X</label>'
                   '<textarea></textarea></div></div>', stacks)
        assert s.inside == 1 and s.bare == [(1, "label")]

    def test_the_stylesheet_stacks_the_intent_words_forms(self):
        assert {"iw-row", "iw-commit"} <= _stacks()


def test_every_v2_template_draws_its_row_label_inside_a_row():
    bare, inside, stacks = [], 0, _stacks()
    for path in _templates():
        with open(path, encoding="utf-8") as fh:
            s = labels(fh.read(), stacks)
        inside += s.inside
        bare += [f"{os.path.relpath(path, V2)}:{line} <{tag} class=\"{LABEL}\">"
                 for line, tag in s.bare]
    assert not bare, ("History's row label outside an .lq-row, where it sits on neither its "
                      "control's top nor its baseline (C4251; put it in an .lq-row, in a "
                      "parent that stacks, or use the form's own label): " + "; ".join(bare))
    # A floor under what the scan reads, so a scan that read nothing cannot pass: 25 labels in
    # a row or a stacking parent on 2026-12-24, by the scan and by a grep for the class.
    assert inside >= 20, inside
