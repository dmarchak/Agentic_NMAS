"""What a manual page names must exist in v2 (K33, the operator, 2026-10-19: "every screen, control
and route a page names must resolve to a real v2 template or route ... and every how() slug must
be reachable from its screen").

Mechanised here, each with a planted dead reference:
- **A route:** every ``/v2/...`` path a page names is a route the app serves (a ``<name>`` in the
  page stands for any one path segment).
- **A dialog's control:** every bold label ending in "…" (the interface's mark for a control that
  opens a preview or a form, NSOT_GUI_BRIEF) is drawn, word for word, by a v2 template, a v2
  script, or the code that builds a v2 card's words.
- **Reachable:** every How it works page is opened by a "How does this work?" link (``how()``) or
  an info link (``info()``) on some v2 screen.

The manual against the product both ways (C1844; the populations and their rules are
tests/manual_controls.py's):
- **A pressed control:** every bold label the prose uses as a control (the object of "press",
  "choose", "pick", "click", one joined to it, or one followed by "button") is drawn.
- **A tab:** every bold label the prose calls a tab is a navigation label (a sidebar item or
  heading, a tab, a Settings scope, a breadcrumb's segment).
- **A path:** every "A › B › C" the manual writes, bold or in prose, starts at a navigation
  label or a control, and each later segment is drawn.
- **Every control has its entry:** every v2 control (a button, a ``<summary>`` used as one, a
  link styled or marked as an action) is named in bold by the manual, or is on the declared
  known-gap list (``KNOWN_UNENTERED``), which only shrinks; a control drawn wholly by data is
  counted under a ceiling.

Already mechanised elsewhere (tests/test_manual.py): every info and how link names a page and
section that exist; every sidebar destination and device tab has its page; every declared step of
every operation is named on its page; every action carries its link.

**Not mechanised** (the claims a reviewer reads against the code): whether a control's entry is
on the page for its screen (one bold mention anywhere enters every control with that label), a
bold label naming a control outside a press, a path or an ellipsis ("the card's **Test**"), a
control a script builds, a status word, a column, a default, a limit or number, and what a step
reads, sends and records.
"""

import ast
import functools
import io
import os
import re
import tokenize

from modules import manual
from tests import manual_controls as MC
from tests import source_index

#: A v2 path as a page writes it: `/v2/...`, segments of path characters or `<placeholder>`s.
ROUTE = re.compile(r"(?<![\w/])/v2(?:/(?:<[a-z_]+>|[A-Za-z0-9_.-]+))*/?")
#: A bold label ending in "…": a control that opens a preview or a form.
DIALOG = re.compile(r"\*\*([^*\n]{2,60}…)\*\*")


def manual_texts() -> dict:
    """``{slug: markdown}`` for every declared page."""
    out = {}
    for slug, _title, _group, rel in manual.PAGES:
        with open(os.path.join(manual.MANUAL_DIR, rel), encoding="utf-8") as fh:
            out[slug] = fh.read()
    return out


def route_patterns(rules) -> list:
    """Each served v2 rule as a regex over a path whose `<placeholder>`s are one segment."""
    out = []
    for rule in rules:
        if not rule.startswith("/v2"):
            continue
        parts = re.split(r"(<[^>]+>)", rule)
        out.append(re.compile("".join("[^/]+" if p.startswith("<") else re.escape(p)
                                      for p in parts)))
    return out


def dead_routes(texts: dict, patterns: list) -> list:
    """``(slug, path)`` for each path a page names that no served rule matches. A path ending in
    "/" names what is under it, and resolves when some rule continues it."""
    bad = []
    for slug, text in sorted(texts.items()):
        for path in sorted({p.rstrip(".") for p in ROUTE.findall(text)}):
            probe = re.sub(r"<[a-z_]+>", "x1", path)
            if any(p.fullmatch(probe) or p.fullmatch(probe.rstrip("/")) for p in patterns):
                continue
            if probe.endswith("/") and any(p.pattern.startswith(re.escape(probe)) or
                                           p.match(probe) for p in patterns):
                continue
            bad.append((slug, path))
    return bad


@functools.lru_cache(maxsize=1)
def drawn_words() -> str:
    """Every v2 template, v2 script and the Python that builds a card's words, as one text.
    Read once a process (a text, never changed by a caller): two tests read it, and each read
    parses every module (the week plan's Stage 2, C4184)."""
    files = (source_index.tracked("templates/v2", suffix=".html", recursive=False) +
             [f for f in source_index.tracked("static/js", suffix=".js", recursive=False)
              if os.path.basename(f).startswith("nmas_")] +
             source_index.tracked("routes", suffix=".py", recursive=False) +
             source_index.tracked("modules", suffix=".py"))
    out = []
    for f in sorted(files):
        with open(f, encoding="utf-8") as fh:
            text = fh.read()
        out.append(file_words(f, text))
    return "\n".join(out)


def file_words(name: str, text: str) -> str:
    """The words a file can draw, read by its kind."""
    return (visible(text) if name.endswith(".html") else
            code_words(text) if name.endswith(".py") else text)


def visible(html: str) -> str:
    """A template's words as a person reads them: `Save <span x-text="count">({{ n }})</span>…`
    is "Save ({{ n }})…". A Jinja or HTML comment is never drawn (C1368: **Exclude…** passed
    on a `{# #}` comment while the page draws "Exclude <address>…")."""
    html = re.sub(r"\{#.*?#\}|<!--.*?-->", "", html, flags=re.S)
    return re.sub(r"<[^>{}]+>", "", html)


def code_words(py: str) -> str:
    """A Python file's source without its docstrings and comments, the words its strings can
    draw (C1368: **Exclude…** passed on a route's docstring)."""
    tree = ast.parse(py)
    docs = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                and body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            docs.update(range(body[0].lineno, body[0].end_lineno + 1))
    cut = {}
    for tok in tokenize.generate_tokens(io.StringIO(py).readline):
        if tok.type == tokenize.COMMENT:
            cut[tok.start[0]] = tok.start[1]
    return "\n".join(line[:cut.get(n, len(line))]
                     for n, line in enumerate(py.splitlines(), 1) if n not in docs)


def label_pattern(label: str):
    """A control's label as a page writes it, as a regex over the code that draws it: the last
    segment of a path ("Actions › Save…" is the menu's "Save…"), and each ``<placeholder>`` the
    page writes for a value the template fills (``{{ ... }}``)."""
    last = re.split(r" › | > ", label)[-1]
    parts = re.split(r"<[^>]+>", last)
    return re.compile(r"\{\{[^}]*\}\}".join(re.escape(p) for p in parts))


def dead_controls(texts: dict, drawn: str) -> list:
    """``(slug, label)`` for each dialog control a page names that nothing in v2 draws."""
    return [(slug, label) for slug, text in sorted(texts.items())
            for label in sorted(set(DIALOG.findall(MC.inline_text(text))))
            if not label_pattern(label).search(drawn)]


def linked_slugs(templates_text: str) -> set:
    """Every page a how() or info() link names: one page, or each page of a card's list (C4738,
    "One per card": ``how(['deploy', 'persist'])``)."""
    one = set(re.findall(r"\b(?:how|info)\(\s*'([a-z0-9-]+)'", templates_text))
    listed = {p for m in re.finditer(r"\bhow\(\s*\[([^\]]*)\]", templates_text)
              for p in re.findall(r"'([a-z0-9-]+)(?:#[a-z0-9-]+)?'", m.group(1))}
    return one | listed


def unreachable(pages, linked: set) -> list:
    """The How it works pages no v2 screen links to."""
    return [slug for slug, _t, group, _r in pages if group == manual.H and slug not in linked]


def _app_rules():
    import app as A
    return [r.rule for r in A.app.url_map.iter_rules()]


def _templates_text():
    out = []
    for f in source_index.tracked("templates/v2", suffix=".html", recursive=False):
        with open(f, encoding="utf-8") as fh:
            out.append(fh.read())
    return "\n".join(out)


class TestEveryReferenceResolves:
    def test_the_population(self):
        texts = manual_texts()
        assert len(texts) >= 58
        assert sum(len(ROUTE.findall(t)) for t in texts.values()) >= 15
        assert sum(len(DIALOG.findall(t)) for t in texts.values()) >= 40

    def test_every_route_a_page_names_is_served(self):
        assert dead_routes(manual_texts(), route_patterns(_app_rules())) == []

    def test_every_dialog_control_a_page_names_is_drawn(self):
        assert dead_controls(manual_texts(), drawn_words()) == []

    def test_every_how_it_works_page_is_reachable_from_a_screen(self):
        assert unreachable(manual.PAGES, linked_slugs(_templates_text())) == []


class TestTheCheckCanFail:
    def test_a_dead_route_is_found_and_a_served_one_is_not(self):
        patterns = route_patterns(["/v2/device/<name>", "/v2/device/<name>/rotate/<job>",
                                   "/v2/history", "/static/<path:f>"])
        texts = {"p": "Open /v2/device/<name>, then /v2/history. See /v2/nowhere and "
                      "/v2/device/<name>/rotate/ and /v2/device/<name>/gone."}
        assert dead_routes(texts, patterns) == [("p", "/v2/device/<name>/gone"),
                                                ("p", "/v2/nowhere")]

    def test_a_dead_control_is_found_and_a_drawn_one_is_not(self):
        texts = {"p": "Press **Move to the database…**, then **Frobnicate…**, then **Save**, "
                      "then **Actions › Save every device of <network> (<count>)…**, then "
                      "**Save every device of the network…**."}
        drawn = ('<button>Move to the database…</button>'
                 '<a>Save every device of {{ d.list }} ({{ d.managed }})…</a>')
        assert dead_controls(texts, drawn) == [("p", "Frobnicate…"),
                                               ("p", "Save every device of the network…")]

    def test_a_label_split_by_markup_is_read_as_a_person_reads_it(self):
        texts = {"p": "Choose **Actions › Save (<count>)…**."}
        drawn = '<button><span>Save <span x-text="count">({{ picked | length }})</span>…</span>'
        assert dead_controls(texts, drawn) == [("p", "Actions › Save (<count>)…")]
        assert dead_controls(texts, visible(drawn)) == []

    def test_a_label_only_in_a_comment_or_docstring_is_not_drawn(self):
        # C1368's planted case: each place K33 found a label that no page draws.
        texts = {"p": "Press **Exclude…**."}
        html = "{# Exclude… #}<button>Exclude {{ a }}…</button><!-- Exclude… -->"
        assert dead_controls(texts, file_words("t.html", html)) == [("p", "Exclude…")]
        py = ('"""Exclude…"""\n\n\ndef f():\n    """Exclude…\n    over two lines."""\n'
              '    return 1  # Exclude…\n')
        assert dead_controls(texts, file_words("r.py", py)) == [("p", "Exclude…")]
        assert dead_controls(texts, file_words("r.py", py + 'X = "Exclude…"  # drawn\n')) == []
        assert dead_controls(texts, file_words("t.html", "{# a #}<button>Exclude…</button>")) == []

    def test_an_unlinked_page_is_found(self):
        pages = (("deploy", "t", manual.H, "f"), ("orphan", "t", manual.H, "f"),
                 ("devices", "t", "Screens", "f"))
        assert unreachable(pages, linked_slugs("{{ how('deploy') }}")) == ["orphan"]


# ---------------------------------------------------------------- C1844: both directions

def dead_pressed(found: list, drawn: str) -> list:
    """``(slug, label)`` for each control the prose presses that nothing in v2 draws."""
    return [(slug, label) for slug, label in found if not label_pattern(label).search(drawn)]


def gap_problems(found: dict, known: dict) -> list:
    """What the controls without a manual entry say against the declared list: a new one (a
    control added without its entry) and a stale one (named since, or gone)."""
    bad = []
    for name in sorted(set(found) | set(known)):
        now, was = set(found.get(name, ())), set(known.get(name, ()))
        bad += [f"{name}: the control {l!r} has no manual entry (name it in bold on its "
                "screen's or operation's page)" for l in sorted(now - was)]
        bad += [f"{name}: {l!r} is listed in KNOWN_UNENTERED but is named by the manual now, "
                "or gone: remove it from the list" for l in sorted(was - now)]
    return bad


@functools.lru_cache(maxsize=1)
def _drawn():
    return drawn_words()


@functools.lru_cache(maxsize=1)
def _v2():
    return MC.template_texts()


@functools.lru_cache(maxsize=1)
def _controls():
    # C2146: the buttons the pages' scripts build are controls too.
    return MC.all_controls(_v2()) + MC.js_controls(MC.js_texts())[0]


class TestTheManualAgainstTheProduct:
    """C1844: what the manual names exists, and every control is named (or a known gap)."""

    def test_the_populations(self):
        texts = manual_texts()
        # Every bold span the renderer draws: 2442 measured 2026-10-29 (C2218; the raw-line
        # reading found 2363, 116 wrapped labels missed and 37 mis-paired runs of prose in
        # their place, on 27 pages).
        assert sum(len(MC.bold_spans(t)) for t in texts.values()) >= 2200
        assert len(MC.pressed_names(texts)) >= 15
        assert len(MC.tab_names(texts)) >= 8
        assert len(MC.paths(texts)) >= 90
        assert len(MC.nav_labels(_v2())) >= 45
        controls = _controls()
        assert len(controls) >= 450
        assert {c["template"] for c in controls} >= {"base.html", "_devices.html",
                                                      "_actions_menu.html", "_deploy.html"}
        entered, gap, _data = MC.split(controls, MC.bold_names(texts))
        assert len(entered) >= 350 and len(gap) <= 140

    def test_every_control_the_prose_presses_is_drawn(self):
        assert dead_pressed(MC.pressed_names(manual_texts()), _drawn()) == []

    def test_every_tab_the_prose_names_is_one(self):
        assert MC.dead_tabs(MC.tab_names(manual_texts()), MC.nav_labels(_v2())) == []

    def test_every_path_the_manual_writes_resolves(self):
        labels = {l for c in _controls() for l in c["labels"]}
        assert MC.dead_paths(MC.paths(manual_texts()), MC.nav_labels(_v2()) | labels,
                             _drawn()) == []

    def test_every_control_has_a_manual_entry_or_is_known(self):
        found = MC.unentered(_controls(), MC.bold_names(manual_texts()))
        assert gap_problems(found, MC.KNOWN_UNENTERED) == []

    def test_the_controls_drawn_wholly_by_data_stay_under_their_ceiling(self):
        data = MC.split(_controls(), MC.bold_names(manual_texts()))[2]
        assert len(data) <= MC.DATA_LABELLED_CEILING, \
            [(c["template"], c["labels"]) for c in data]


class TestTheBoldSpansAreTheRenderersOwn:
    """C2218: `MC.inline_text` follows the renderer's loop because the renderer does not expose
    its joining; this holds the two together, every page's bold spans, in order, being exactly
    the ``<strong>`` elements modules/manual.py draws (its figure caption's own lead aside)."""

    def test_every_page_reads_its_bold_as_the_renderer_draws_it(self):
        bad, pages = [], 0
        for slug, text in sorted(manual_texts().items()):
            drawn = [s for s in re.findall(r"<strong>(.*?)</strong>", manual.render(text)["html"],
                                           re.S) if s != "The diagram in words."]
            read = [manual._inline(l, []) for _s, _e, l in MC.bold_spans(text)]
            pages += bool(drawn)
            if read != drawn:
                bad.append((slug, [x for x in read if x not in drawn],
                            [x for x in drawn if x not in read]))
        assert pages >= 50 and bad == []      # 68 of 69 pages draw bold, 2026-10-29


class TestTheTwoWayCheckCanFail:
    def test_a_control_without_a_manual_entry_is_found_and_a_named_one_is_not(self):
        v2 = {"x.html": '<button type="button" class="btn"><span class="op-idle">Frobnicate '
                        '{{ d.name }}</span><span class="op-busy">Frobnicating…</span></button>'
                        '<button>Save</button><a class="btn" href="/x">Plan a deploy…</a>'
                        '<a href="/v2/devices">Devices</a><summary>More detail</summary>'
                        '<summary class="btn btn-small">Actions</summary>'
                        '<summary hx-get="/x">Network</summary>'}
        controls = MC.all_controls(v2)
        # A plain link is navigation and a bare summary a disclosure: neither is a control.
        assert [c["labels"] for c in controls] == [["Frobnicate <x>"], ["Save"],
                                                   ["Plan a deploy…"], ["Actions"], ["Network"]]
        names = {"Save", "Plan a deploy…", "Seed…", "Network"}
        assert MC.unentered(controls, names) == {"x.html": ["Actions", "Frobnicate <x>"]}
        # A bold path's segments are names: "Actions › Seed…" names the Actions menu too.
        assert MC.unentered(controls, names | {"Frobnicate <device>", "Actions › Seed…"}) == {}

    def test_a_control_is_read_as_a_person_reads_it(self):
        v2 = {"y.html": (
            '{% macro close_button(words) %}<button class="btn">{{ words }}</button>{% endmacro %}'
            "{{ close_button('Dismiss') }}"
            "{% for label, op in [('Capture…', 'capture'), ('Persist', 'persist')] %}"
            '<a role="menuitem" data-op="{{ op }}">{{ label }}</a>{% endfor %}'
            "<button>{% if again %}Explain again{% else %}Explain{% endif %}</button>"
            "<button>{{ 'Preview again' if p else 'Preview' }} {{ icon('x', 14) }}</button>"
            '<button aria-label="Close the panel" x-bind:aria-label="label">{{ icon("x") }}</button>'
            '<a role="menuitem"><span>Save (<span x-text="n">{{ n }}</span>)…</span>'
            '<span class="menu-sub muted">to startup and as golden</span></a>'
            "{# <button>Commented out</button> #}")}
        # The loop's one element reads each of its rows' words; the comment draws nothing.
        assert [c["labels"] for c in MC.all_controls(v2)] == [
            ["Dismiss"], ["Capture…", "Persist"], ["Explain", "Explain again"],
            ["Preview", "Preview again"], ["Close the panel"], ["Save (<x>)…"]]
        # The manual's placeholder and the template's value meet.
        assert MC.unentered(MC.all_controls(v2), {
            "Dismiss", "Capture…", "Persist", "Explain", "Preview", "Close the panel",
            "Actions › Save (<count>)…"}) == {}

    def test_a_placeholder_stands_for_one_value_never_a_run_of_words(self):
        names = MC.Names({"Open <device>", "Move N lines", "Deploy <N> line(s) to <device>"})
        assert names.enter("Open r1") and names.enter("Open <x>")
        assert not names.enter("Open its card in the device page")
        assert names.enter("Move <x> line<x>") and names.enter("Deploy <x> line(s) to <x>")

    def test_busy_words_under_any_class_list_are_no_part_of_the_label(self):
        """C2219: busy words under `op-busy` among other classes (`op-busy grow`) were read as
        part of the control's label; they are the control's pressed state, never its name."""
        (c,) = MC.controls("x.html", '<button type="submit"><span class="op-idle">Save</span>'
                                     '<span class="op-busy grow">Saving…</span></button>')
        assert c["labels"] == ["Save"], c

    def test_c2146_a_muted_label_before_the_value_names_the_picker(self):
        """C2146: Monitoring's dashboard picker leads with ``<span class="muted">Dashboard</span>``
        and then its value; the muted span was dropped as a description, so the picker was named
        by its value ("none chosen"). A description follows words of the control's own; a muted
        label with none before it is the name. Control: a muted span after the name is still a
        description, dropped."""
        (c,) = MC.controls("x.html", '<button type="button" class="btn btn-select" '
                                     'aria-haspopup="listbox"><span class="muted">Dashboard</span>'
                                     " <strong>none chosen</strong></button>")
        assert c["labels"] == ["Dashboard none chosen"], c
        (d,) = MC.controls("x.html", '<button type="submit">Save <span class="muted">to startup'
                                     "</span></button>")
        assert d["labels"] == ["Save"], d

    def test_c2146_the_buttons_the_scripts_build_are_in_the_population(self):
        """C2146: "Show it now" and "Try again" are built in static/js, outside every template,
        so no manual entry was required of them. Each button a script builds with literal words
        is a control; the one whose words are a function's answer (the live region's "newer"
        note) is named, the only one."""
        found, unread = MC.js_controls(MC.js_texts())
        labels = {c["labels"][0] for c in found}
        assert {"Show it now", "Try again"} <= labels, labels
        assert unread == [("nmas_v2.js", "b")], unread
        assert MC.unentered(found, MC.bold_names(manual_texts())) == {}
        planted = ("var p = doc.createElement('p'), go = doc.createElement('button');\n"
                   "go.textContent = 'Frobnicate';\ngo.title = 'Does a thing';\n")
        assert MC.js_controls({"x.js": planted})[0] == [
            {"template": "x.js", "labels": ["Frobnicate"], "names": ["Does a thing"]}]

    def test_a_new_gap_and_a_stale_entry_are_found(self):
        known = {"x.html": ["Frobnicate <x>", "Named since"]}
        found = {"x.html": ["Frobnicate <x>"], "y.html": ["New control"]}
        assert gap_problems(found, known) == [
            "x.html: 'Named since' is listed in KNOWN_UNENTERED but is named by the manual "
            "now, or gone: remove it from the list",
            "y.html: the control 'New control' has no manual entry (name it in bold on its "
            "screen's or operation's page)"]
        assert gap_problems(known, known) == []

    def test_a_pressed_label_naming_nothing_is_found(self):
        texts = {"p": "Press **Frobnicate**, then **Save**. Press **Escape** to close it. The row "
                      "is marked **refused**. The **Test** button reads it; **Mode** is a field."}
        found = MC.pressed_names(texts)
        assert found == [("p", "Frobnicate"), ("p", "Save"), ("p", "Test")]
        assert dead_pressed(found, "<button>Save</button><button>Test</button>") == [
            ("p", "Frobnicate")]

    def test_a_bold_label_wrapped_across_a_line_break_is_found(self):
        """C2218: the renderer joins a paragraph's lines before it reads bold, so a label
        wrapped across a line break is one span, and a list item's continuation line joins its
        item; a blank line ends a paragraph, and a fenced block is never read."""
        texts = {"p": "Open the page and press **Frobnicate the\nwidget**, then **Save**.\n\n"
                      "- Choose **Plan a\n  deploy…** to preview it.\n\n"
                      "The **Mode\n\nfield** is two paragraphs.\n\n```\n**Not bold**\n```\n"}
        assert [l for _s, _e, l in MC.bold_spans(texts["p"])] == [
            "Frobnicate the widget", "Save", "Plan a deploy…"]
        assert MC.pressed_names(texts) == [("p", "Frobnicate the widget"), ("p", "Save")]
        # The wrapped label enters its control, and the wrapped dialog label is checked.
        v2 = {"x.html": "<button>Frobnicate the widget</button><button>Plan a deploy…</button>"}
        assert MC.unentered(MC.all_controls(v2), MC.bold_names(texts)) == {}
        assert dead_controls(texts, "") == [("p", "Plan a deploy…")]
        assert dead_controls(texts, v2["x.html"]) == []

    def test_a_tab_naming_nothing_is_found(self):
        texts = {"p": "Open the **Intent** tab, then the **Nowhere** tab; **Intent** alone."}
        assert MC.tab_names(texts) == [("p", "Intent"), ("p", "Nowhere")]
        assert MC.dead_tabs(MC.tab_names(texts), {"INTENT"}) == [("p", "Nowhere")]

    def test_a_path_wrapped_across_a_line_is_read_whole(self):
        """C2221: a paragraph's lines are one block to the renderer, so a path whose line
        ends in its separator is read with its tail, and a dead tail there is found."""
        texts = {"p": "Open Settings ›\nNowhere › Thing to see it."}
        found = MC.paths(texts)
        assert [(lead, middle, tail) for _s, lead, middle, tail in found] == [
            (("Open", "Settings"), ("Nowhere",), ("Thing", "to", "see", "it"))]
        assert MC.dead_paths(found, {"Settings"}, "<b>Thing</b>") == [
            ("p", "Open Settings › Nowhere › Thing to see it", "'Nowhere' is drawn nowhere")]

    def test_a_path_naming_nothing_is_found(self):
        texts = {"p": "Open Settings › Installation › Connections. See Settings › Nowhere › "
                      "Thing, then Elsewhere › Foo; and [History › Gone](history)."}
        found = MC.paths(texts)
        assert [(lead, middle, tail) for _s, lead, middle, tail in found] == [
            (("Open", "Settings"), ("Installation",), ("Connections",)),
            (("See", "Settings"), ("Nowhere",), ("Thing",)),
            (("then", "Elsewhere"), (), ("Foo",)),
            (("and", "History"), (), ("Gone",))]
        drawn = "<a>Installation</a><a>Connections</a><b>Thing</b><b>Foo</b>"
        assert MC.dead_paths(found, {"Settings", "History"}, drawn) == [
            ("p", "See Settings › Nowhere › Thing", "'Nowhere' is drawn nowhere"),
            ("p", "then Elsewhere › Foo", "'then Elsewhere' ends in no sidebar item, tab or "
                                         "control"),
            ("p", "and History › Gone", "'Gone' is drawn nowhere")]

    def test_the_navigation_labels_are_read_from_the_markup(self):
        v2 = {"z.html": '<a class="tab{% if t %} on{% endif %}" href="/x">Coverage</a>'
                        '<div class="nav-head">SOURCE OF TRUTH</div>'
                        '<a class="nav-item" href="/y">{{ icon("d") }}<span>Devices</span></a>'
                        '<a class="scope-item"><b>Installation</b><small>every network</small></a>'
                        '<p class="crumbs small"><a href="/d">Devices</a> › Onboard devices › '
                        'Discovered</p><a class="plain">Not a place</a>'}
        nav = MC.nav_labels(v2)
        assert {"Coverage", "SOURCE OF TRUTH", "Devices", "Installation", "Onboard devices",
                "Discovered"} <= nav
        assert "Not a place" not in nav
