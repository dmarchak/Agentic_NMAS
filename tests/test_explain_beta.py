"""Explain's "Advisory (beta)" label (PHASE8_PLAN 15.12, Explain's ship ruling of 2026-10-29,
condition (b); board AlertsExplain revised 2026-10-29): modules/ai/explain.py (`MEASURED`,
`beta`), templates/v2/_explain_beta.html and every template drawing an Explain answer or its
control.

**Why:** the stop rule was reached (v4 with the fact sheet and the guard: 17 of 21 recorded cases
reliable, 81%, under the 90% bar; confidently wrong 0 of 210 runs as shown), and the operator
ruled that Explain ships as advisory, its screens showing the measured reliability and "a person
should confirm". The defect class: a model's reliability below the bar presented as an answer
to rely on, or a figure on a screen that no longer matches what was measured.

**What is held here:**
- every Explain answer drawn (an answer, no fault found, no fault found with Mercury's needs a
  person) is a card whose header holds the whole label, before anything of the answer (board
  AlertsExplain revised 2026-10-29, "the answer card first"); a refusal draws none on itself,
  and its control draws the whole label;
- every Explain control carries the label: in the card's header when the control is the card's
  Explain again (the control itself drawing none, so the label is drawn once), the whole label
  under it without an answer, on an alert's card and on a past alert's row with no pack;
- the figure comes from the one record: a record changed is a page changed, a pin the record is
  not of says Not measured, and no template holds a figure of its own;
- every field of the record is drawn (on the chip's hover);
- every template that includes the answer partial or draws Explain's control calls the label
  (a scan of the Jinja AST, with a planted template that lacks it).
"""
import os
import pathlib
import re
from html import unescape

import pytest

from modules.ai import explain
from tests.test_ai_explain import _answer, world  # noqa: F401 (the fixture)
from tests.test_alert_history_packs import history  # noqa: F401 (the fixture)
from tests.test_device_v2 import lab  # noqa: F401 (the fixture)
from tests.test_evidence_pack import pack_lab  # noqa: F401 (the fixture)
from tests.test_explain_needs_human_guard import _no_fault

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2 = os.path.join(ROOT, "templates", "v2")
BETA = "v2/_explain_beta.html"
ANSWER = "v2/_explain.html"

#: The record's figure in the label's words, as the ruling reads it (2026-10-29).
FIGURE = "81% of recorded cases reliable in measurement (2026-10-29, 21 cases, 10 runs)"


def _press(world, answer):
    world.answer = answer
    r = world.lab["client"].post(f"/v2/monitoring/alerts/pack/{world.pack['id']}/explain",
                                 headers={"HX-Request": "true"})
    assert r.status_code == 200
    return unescape(r.get_data(as_text=True))


def _done(world):
    """What pressing Explain leaves: the requests sent to the model, the calls recorded in the
    AI ledger, and the answers kept with their packs."""
    from modules.ai import calls, explain_answers
    try:
        with open(calls._path(), encoding="utf-8") as fh:
            recorded = len(fh.read().splitlines())
    except FileNotFoundError:
        recorded = 0
    return len(world.sent), recorded, len(explain_answers.read()["rows"])


def _files(root, skip=None):
    """Every file under *root*, by its bytes: a page that only draws leaves them all. A file
    *skip* names by its relative path is not read at all (C4748: one excused only after its
    read could be renamed away between the listing and the read)."""
    out = {}
    for f in sorted(pathlib.Path(root).rglob("*")):
        name = str(f.relative_to(root))
        if (skip is None or not skip(name)) and f.is_file():
            out[name] = f.read_bytes()
    return out


def _parts(html):
    """The block's control (its form) and its answer (the `.explain` div, which holds the
    control at its card's foot when an answer is drawn), apart."""
    form = re.search(r'<form class="explain-ask[^"]*".*?</form>', html, re.S).group(0)
    answer = html[html.index('<div class="explain"'):]
    return form, answer


def _labels(html):
    return re.findall(r'<p class="explain-beta" data-explain-beta="(\w+)">(.*?)</p>', html, re.S)


def _whole(label):
    state, body = label
    assert state == "measured", label
    assert "Advisory (beta)" in body and FIGURE + "." in body, body
    assert "A person should confirm." in body, body
    link = re.search(r'<a class="info-link info-words" href="([^"]+)"[^>]*>([^<]+)</a>', body)
    assert link and link.groups() == ("/v2/help/alert-evidence#beta", "How was this measured?")


def _in_the_cards_header(drawn, form):
    """The answer card's header holds the one whole label; its Explain again, at the card's
    foot, draws none of its own (the label is drawn once, in the header)."""
    head = re.search(r'<header class="answer-head">.*?</header>', drawn, re.S)
    assert head, drawn
    assert len(_labels(head.group(0))) == 1, head.group(0)
    assert 'class="explain-ask explain-again"' in form and "Explain again" in form, form
    assert not _labels(form) and "Advisory (beta)" not in form, form


# ── on every answer drawn, and beside its control ─────────────────────────────────────────

@pytest.mark.parametrize("kind", ["answer", "no_fault_found", "no_fault_found_set_by_mercury"])
def test_every_answer_is_a_card_with_the_label_in_its_header(world, kind):  # noqa: F811
    answer = {"answer": lambda p: _answer(p),
              "no_fault_found": lambda p: _no_fault(p, needs_human=True),
              "no_fault_found_set_by_mercury": lambda p: _no_fault(p)}[kind](world.pack)
    html = _press(world, answer)
    # One press, one request to the model, its call and its use recorded, its answer kept.
    assert _done(world) == (1, 2, 1), _done(world)
    form, drawn = _parts(html)
    labels = _labels(drawn)
    assert len(labels) == 1, labels
    _whole(labels[0])
    # First in the answer, before its rationale and its causes.
    assert drawn.index('class="explain-beta"') < re.search(
        r'class="[^"]*\bexplain-why\b', drawn).start()
    assert drawn.index('class="explain-beta"') < drawn.index('class="answer-body"')
    if kind == "no_fault_found_set_by_mercury":
        assert drawn.index('class="explain-beta"') < drawn.index("explain-mercury-needs-human")
    _in_the_cards_header(drawn, form)


def test_a_refusal_draws_no_label_and_its_control_the_whole_label(world):  # noqa: F811
    html = _press(world, _answer(world.pack, hypotheses=[{
        "claim": "A cause.", "evidence_refs": ["logs:999"], "confirm_with": "show version"}]))
    # Asked once; the answer Mercury could not use is still kept (couldnt_analyse is an
    # answer: the card draws it again), its call and its refused use recorded.
    assert _done(world) == (1, 2, 1), _done(world)
    form, drawn = _parts(html)
    assert "Not explained: couldn't analyse" in drawn
    assert not _labels(drawn) and "answer-card" not in html
    labels = _labels(form)
    assert len(labels) == 1
    _whole(labels[0])


def test_a_card_opened_with_no_answer_draws_the_whole_label_beside_explain(world):  # noqa: F811
    r = world.lab["client"].get(f"/v2/monitoring/alerts/pack/{world.pack['id']}")
    html = unescape(r.get_data(as_text=True))
    assert r.status_code == 200 and 'data-op="alert-evidence"' in html
    # Opening the card asks the model nothing: Explain is a person's press.
    assert _done(world) == (0, 0, 0), _done(world)
    form, drawn = _parts(html)
    labels = _labels(form)
    assert len(labels) == 1
    _whole(labels[0])
    assert not _labels(drawn)


def test_a_past_alert_with_no_pack_draws_the_whole_label_beside_its_explain(history):  # noqa: F811
    before = _files(history["tmp"])
    html = unescape(history["client"].get("/v2/monitoring/alerts/history?range=all&show=all")
                    .get_data(as_text=True))
    # Drawing the history builds no pack and records nothing: "build it first" is a press.
    assert _files(history["tmp"]) == before, sorted(set(_files(history["tmp"])) ^ set(before))
    rows = re.findall(r'<form class="explain-ask".*?</form>', html, re.S)
    assert rows and all("Build evidence" in f and "build it first" in f for f in rows)
    for f in rows:
        labels = _labels(f)
        assert len(labels) == 1, f
        _whole(labels[0])


# ── the figure is the record's ────────────────────────────────────────────────────────────

def test_the_page_follows_the_record(world, monkeypatch):  # noqa: F811
    """The control: the record changed, the page's figure changes with it, and the ruling's
    figure is gone."""
    monkeypatch.setattr(explain, "MEASURED", dict(explain.MEASURED, at="2026-11-02", cases=24,
                                                   reliable=22, runs=5, round="msgbatch_test"))
    html = _press(world, _answer(world.pack))
    assert _done(world) == (1, 2, 1), _done(world)
    body = _labels(_parts(html)[1])[0][1]
    assert "92% of recorded cases reliable in measurement (2026-11-02, 24 cases, 5 runs)." in body
    assert FIGURE not in html and "81%" not in html
    assert "round msgbatch_test" in html


@pytest.mark.parametrize("moved", [{"prompt": ("explain", 3)}, {"model": "claude-haiku-5-5"}])
def test_a_pin_the_record_is_not_of_says_not_measured(world, monkeypatch, moved):  # noqa: F811
    monkeypatch.setattr(explain, "MEASURED", dict(explain.MEASURED, **moved))
    html = _press(world, _answer(world.pack))
    state, body = _labels(_parts(html)[1])[0]
    assert state == "not_measured"
    got = explain.beta()
    assert got["percent"] is None
    assert body.count("Not measured: Explain now asks explain v4 on ") == 1, body
    assert "the measurement of 2026-10-29 was of explain v" in body
    assert "%" not in body and "A person should confirm." in body
    # Drawn once, in the card's header: no other mark of the beta anywhere says "measured".
    assert 'data-explain-beta="measured"' not in html
    assert html.count('data-explain-beta="not_measured"') == 1


def test_the_record_is_the_rulings_and_of_the_pin_now():
    """The record as the round of 2026-10-29 measured it (C2117, C2141), and of what is pinned:
    a pin moved without a new record is drawn Not measured (above), never this figure."""
    from modules.ai import profiles
    m = explain.MEASURED
    assert (m["reliable"], m["cases"], m["runs"], m["passed_runs"]) == (17, 21, 10, 194)
    assert (m["wrong_shown"], m["wrong_raw"], m["blind"]) == (0, 10, None)
    assert tuple(m["prompt"]) == tuple(explain.PROMPT)
    assert m["model"] == profiles.task("explain")["model"]
    assert explain.beta()["state"] == "measured" and explain.beta()["words"] == FIGURE


def test_c2171_the_manuals_restated_figures_are_the_records():
    """C2171: the manual's beta section restates the measurement in its own words, so an
    adoption that writes a new `explain.MEASURED` and leaves the manual says the old round as
    today's. Each figure the section restates is the record's, or this names the manual."""
    from modules.ai import profiles
    m = explain.MEASURED
    page = os.path.join(ROOT, "docs", "manual", "how-it-works", "alert-evidence.md")
    text = open(page, encoding="utf-8").read()
    section = text[text.index("{#beta}"):]
    section = " ".join(section[:section.index("\n#")].split())
    total = m["cases"] * m["runs"]
    pct = round(100 * m["reliable"] / m["cases"])
    said = [f"What the round measured ({m['at']})",
            f"The {m['cases']} recorded cases",
            f"asked about each pack {m['runs']} times",
            f"prompt version {m['prompt'][1]} on {profiles.profile(m['model'])['words']}",
            f"{m['reliable']} of the {m['cases']} cases reliable ({pct}%), "
            f"{m['passed_runs']} of the {total} runs passing",
            f"({m['wrong_shown']} of {total} runs",
            f"{m['wrong_raw']} of {total} as the model answered"]
    missing = [s for s in said if s not in section]
    assert not missing, (f"docs/manual/how-it-works/alert-evidence.md#beta does not say the "
                         f"record's figures: {missing}")


def figures_typed(texts: dict) -> list:
    """Templates holding a reliability figure of their own: a percentage beside "reliable", or
    "N of M cases", in the text a template draws (comments removed)."""
    out = []
    for name, text in texts.items():
        drawn = re.sub(r"\{#.*?#\}", "", text, flags=re.S)
        if re.search(r"\d+\s*%[^<{]{0,40}reliab|\d+ of \d+ (?:recorded )?cases", drawn):
            out.append(name)
    return out


def test_no_template_types_a_figure_of_its_own():
    texts = {f: open(os.path.join(V2, f), encoding="utf-8").read()
             for f in sorted(os.listdir(V2)) if f.endswith(".html")}
    assert len(texts) >= 100
    assert figures_typed(texts) == []
    planted = {"_planted.html": "<p>{{ badge('Advisory (beta)') }} 81% of recorded cases "
                                "reliable</p>", "_planted2.html": "<p>17 of 21 cases</p>"}
    assert figures_typed(planted) == ["_planted.html", "_planted2.html"]


def test_every_field_of_the_record_is_drawn_on_the_chips_hover(world):  # noqa: F811
    m = explain.MEASURED
    total = m["cases"] * m["runs"]
    drawn = {"at": f"Measured {m['at']}", "prompt": f"{m['prompt'][0]} v{m['prompt'][1]} on ",
             "model": f"({m['model']})", "fact_sheet": "Mercury's fact sheet",
             "guard": "its needs-a-person guard", "round": f"round {m['round']}",
             "commit": f"on {m['commit']}", "cases": f"{m['cases']} recorded alerts",
             "reliable": f"{m['reliable']} of {m['cases']} cases reliable",
             "runs": f"{m['runs']} runs each",
             "passed_runs": f"{m['passed_runs']} of {total} runs passed",
             "wrong_shown": f"confidently wrong {m['wrong_shown']} of {total} runs as shown",
             "wrong_raw": f"{m['wrong_raw']} as the model answered",
             "blind": "The blind held-out set is not yet measured"}
    assert set(drawn) == set(m), sorted(set(drawn) ^ set(m))
    html = _press(world, _answer(world.pack))
    assert _done(world) == (1, 2, 1), _done(world)
    hover = re.search(r'<span class="badge badge-info" title="([^"]+)">Advisory \(beta\)', html)
    assert hover
    for key, words in drawn.items():
        assert words in hover.group(1), (key, words, hover.group(1))


# ── every template drawing an answer or the control calls the label ───────────────────────

def _ast(source):
    import app as A
    return A.app.jinja_env.parse(source)


def explain_drawers(templates: dict) -> dict:
    """The templates that draw an Explain answer (include the answer partial, or are it) or
    Explain's control (`ai_control('explain')`), by the Jinja AST, never by text: {template:
    (why, whether it draws the label)}. A template draws the label when it calls
    `_explain_beta.html`'s `label`, or includes a template of *templates* that draws it (since
    board AlertsExplain's revision of 2026-10-29 the answer card draws the label in its header
    and holds its own control, and the block includes the card and the control): an include of
    a template not in *templates*, or of one that does not draw it, draws nothing."""
    from jinja2 import nodes

    facts = {}
    for name, source in templates.items():
        tree = _ast(source)
        includes = {n.template.value for n in tree.find_all(nodes.Include)
                    if isinstance(n.template, nodes.Const)}
        control = any(isinstance(n.node, nodes.Name) and n.node.name == "ai_control"
                      and n.args and isinstance(n.args[0], nodes.Const)
                      and n.args[0].value == "explain" for n in tree.find_all(nodes.Call))
        aliases = {n.target for n in tree.find_all(nodes.Import)
                   if isinstance(n.template, nodes.Const) and n.template.value == BETA}
        called = any(isinstance(n.node, nodes.Getattr) and isinstance(n.node.node, nodes.Name)
                     and n.node.node.name in aliases and n.node.attr == "label"
                     for n in tree.find_all(nodes.Call))
        facts[name] = (includes, control, called)
    draws = {n for n, (_i, _c, called) in facts.items() if called}
    while True:
        more = {n for n, (inc, _c, _d) in facts.items() if n not in draws and inc & draws}
        if not more:
            break
        draws |= more
    out = {}
    for name, (includes, control, _called) in facts.items():
        answer = ANSWER in includes or name == ANSWER
        if answer or control:
            out[name] = ("draws an Explain answer" if answer else "draws Explain's control",
                         name in draws)
    return out


def label_missing(templates: dict) -> list:
    """The Explain drawers that call no label: (template, why)."""
    return [(n, why) for n, (why, called) in explain_drawers(templates).items() if not called]


def _v2_templates():
    return {f"v2/{f}": open(os.path.join(V2, f), encoding="utf-8").read()
            for f in sorted(os.listdir(V2)) if f.endswith(".html")}


def test_every_template_drawing_an_answer_or_the_control_calls_the_label():
    texts = _v2_templates()
    population = list(explain_drawers(texts))
    # The floor: the answer, its block (the control), and the past alert's row.
    assert {"v2/_explain.html", "v2/_explain_block.html", "v2/_alert_history.html"} <= \
        set(population), population
    assert label_missing(texts) == []
    # Every route that renders an Explain partial renders one of the population.
    routes = os.path.join(ROOT, "routes")
    rendered = set()
    for f in sorted(os.listdir(routes)):
        if f.endswith(".py"):
            with open(os.path.join(routes, f), encoding="utf-8") as fh:
                rendered |= set(re.findall(r'render_template\(\s*"(v2/_explain[^"]*)"', fh.read()))
    assert rendered and rendered <= set(population), rendered


def test_a_planted_template_without_the_label_is_found():
    planted = {
        "v2/_planted_answer.html": '{% include "v2/_explain.html" %}',
        "v2/_planted_control.html": "{%- set aic = ai_control('explain') %}<button>x</button>",
        # Imported but never called is still missing.
        "v2/_planted_import.html": '{%- import "v2/_explain_beta.html" as beta -%}'
                                   '{% include "v2/_explain.html" %}',
        # In a comment only: the AST has no call.
        "v2/_planted_comment.html": "{# beta.label() #}{% include \"v2/_explain.html\" %}",
        "v2/_drawn.html": '{%- import "v2/_explain_beta.html" as b -%}{{ b.label() }}'
                          '{% include "v2/_explain.html" %}',
        "v2/_unrelated.html": "{%- set aic = ai_control('ask_in_words') %}",
        # Through an include: a control drawn by a partial that draws the label is drawn; one
        # whose partial does not (or is not among the templates scanned) is missing.
        "v2/_planted_ask.html": "{%- import \"v2/_explain_beta.html\" as beta -%}"
                                "{%- set aic = ai_control('explain') %}{{ beta.label() }}",
        "v2/_planted_block.html": '{% include "v2/_planted_ask.html" %}'
                                  '{% include "v2/_explain.html" %}',
        "v2/_planted_bare_ask.html": "{%- set aic = ai_control('explain') %}<button>x</button>",
        "v2/_planted_bad_block.html": '{% include "v2/_planted_bare_ask.html" %}'
                                      '{% include "v2/_explain.html" %}',
        # Its chip alone is not the label.
        "v2/_planted_chip.html": '{%- import "v2/_explain_beta.html" as beta -%}{{ beta.chip() }}'
                                 '{% include "v2/_explain.html" %}',
    }
    assert label_missing(planted) == [
        ("v2/_planted_answer.html", "draws an Explain answer"),
        ("v2/_planted_control.html", "draws Explain's control"),
        ("v2/_planted_import.html", "draws an Explain answer"),
        ("v2/_planted_comment.html", "draws an Explain answer"),
        ("v2/_planted_bare_ask.html", "draws Explain's control"),
        ("v2/_planted_bad_block.html", "draws an Explain answer"),
        ("v2/_planted_chip.html", "draws an Explain answer")]
