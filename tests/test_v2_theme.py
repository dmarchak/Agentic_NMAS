"""The redesign's dark mode (the operator, 2026-09-30): a System/Light/Dark
choice, applied before the first paint, every colour a token with a dark
counterpart, and the charts drawn in the theme on screen.

The shipped `nmas_theme.js` and `nmas_panels.js` are executed in duktape
against stub browsers (storage that works, that throws, a system that prefers
dark), never re-implemented here.
"""

import json
import os
import re

import dukpy
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS = os.path.join(ROOT, "static", "css", "nmas-v2.css")


def _js(name):
    return open(os.path.join(ROOT, "static", "js", name), encoding="utf-8").read()


STUB = """
var attrs = {}, events = [];
var store = %(store)s;
var window = {
  localStorage: %(storage)s,
  matchMedia: function (q) { return {matches: %(dark)s, addEventListener: function () {}}; },
  document: {
    documentElement: {
      setAttribute: function (k, v) { attrs[k] = v; },
      removeAttribute: function (k) { delete attrs[k]; }
    },
    createEvent: function () { return {initCustomEvent: function (t, b, c, d) { this.type = t; this.detail = d; }}; },
    dispatchEvent: function (e) { events.push([e.type, e.detail.theme]); }
  }
};
"""
WORKING = "{getItem: function (k) { return store[k] === undefined ? null : store[k]; }, setItem: function (k, v) { store[k] = v; }}"
THROWING = "{getItem: function () { throw new Error('blocked'); }, setItem: function () { throw new Error('blocked'); }}"


def _run(expr, store=None, storage=WORKING, dark=False):
    src = STUB % {"store": json.dumps(store or {}), "storage": storage, "dark": "true" if dark else "false"}
    return dukpy.evaljs(src + _js("nmas_theme.js") + f"\nJSON.stringify({expr});")


class TestTheChoice:
    def test_the_effective_theme_for_each_choice(self):
        got = json.loads(_run("[window.NMAS_THEME.effective('system', false), "
                              "window.NMAS_THEME.effective('system', true), "
                              "window.NMAS_THEME.effective('light', true), "
                              "window.NMAS_THEME.effective('dark', false), "
                              "window.NMAS_THEME.effective('purple', true)]"))
        assert got == ["light", "dark", "light", "dark", "dark"]

    def test_a_saved_dark_is_on_the_page_before_anything_else_runs(self):
        assert json.loads(_run("attrs", store={"nmas.theme": "dark"})) == {"data-theme": "dark"}

    def test_system_sets_nothing_so_the_stylesheet_follows_the_device(self):
        assert json.loads(_run("attrs", store={"nmas.theme": "system"}, dark=True)) == {}
        assert json.loads(_run("window.NMAS_THEME.current()", dark=True)) == "dark"

    def test_a_saved_value_that_is_not_a_choice_is_system(self):
        assert json.loads(_run("[attrs, window.NMAS_THEME.get()]", store={"nmas.theme": "neon"})) == [{}, "system"]

    def test_blocked_storage_follows_the_system_and_a_choice_still_applies(self):
        got = json.loads(_run("[window.NMAS_THEME.get(), window.NMAS_THEME.set('dark'), attrs]",
                              storage=THROWING))
        assert got == ["system", "dark", {"data-theme": "dark"}]

    def test_a_choice_is_stored_applied_and_announced(self):
        snap = "JSON.parse(JSON.stringify(%s))"
        got = json.loads(_run("[window.NMAS_THEME.set('light'), " + ", ".join(snap % v for v in ("store", "attrs", "events"))
                              + ", window.NMAS_THEME.set('system'), " + ", ".join(snap % v for v in ("attrs", "events")) + "]",
                              dark=True))
        assert got[0] == "light" and got[1] == {"nmas.theme": "light"}
        assert got[2] == {"data-theme": "light"}
        assert got[3][0] == ["nmas:theme", "light"]
        assert got[5] == {} and got[6][-1] == ["nmas:theme", "dark"]


def _blocks():
    css = open(CSS, encoding="utf-8").read()
    light = re.search(r"^:root \{(.*?)^\}", css, re.S | re.M).group(1)
    media = re.search(r":root:not\(\[data-theme=\"light\"\]\) \{(.*?)\}", css, re.S).group(1)
    forced = re.search(r"^:root\[data-theme=\"dark\"\] \{(.*?)^\}", css, re.S | re.M).group(1)
    return css, light, media, forced


def _tokens(block):
    return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", block))


class TestTheTokens:
    def test_every_colour_token_has_a_dark_value_in_both_dark_blocks(self):
        _, light, media, forced = _blocks()
        lt = {k for k, v in _tokens(light).items() if re.match(r"#|rgba?\(", v.strip())}
        assert len(lt) >= 30, sorted(lt)                                  # the floor
        assert lt <= set(_tokens(media)), sorted(lt - set(_tokens(media)))
        assert _tokens(media) == _tokens(forced)
        assert set(_tokens(media)) <= set(_tokens(light))                 # no dark-only ghost

    def test_the_dark_values_differ_where_the_ground_is_drawn(self):
        _, light, media, _ = _blocks()
        L, D = _tokens(light), _tokens(media)
        for k in ("--ground", "--surface", "--ink", "--line", "--accent", "--series-0"):
            assert L[k] != D[k], k

    def test_system_dark_yields_to_a_chosen_light(self):
        css, *_ = _blocks()
        assert "@media (prefers-color-scheme: dark)" in css
        assert ':root:not([data-theme="light"])' in css

    def test_no_colour_outside_the_token_blocks_except_on_the_always_dark_sidebar(self):
        css, light, media, forced = _blocks()
        rest = css
        for b in (light, media, forced):
            rest = rest.replace(b, "")
        found = []
        for line in rest.splitlines():
            if re.search(r"#[0-9A-Fa-f]{3,6}\b|rgba?\(", line):
                found.append(line.strip())
        # None at all since the operator's GUI pick of 2026-11-25 (C's quiet navigation): the
        # sidebar and the phone's top bar were dark in both themes, their white words the one
        # exception; now they draw in the page's own tokens like everything else.
        assert found == [], found


class TestThePage:
    def test_the_theme_script_is_in_the_head_before_the_stylesheet_and_not_deferred(self):
        base = open(os.path.join(ROOT, "templates", "v2", "base.html"), encoding="utf-8").read()
        head = base[:base.index("</head>")]
        tag = "<script src=\"{{ url_for('static', filename='js/nmas_theme.js') }}\"></script>"
        assert tag in head and head.index(tag) < head.index("css/nmas-v2.css")
        assert '<meta name="color-scheme" content="light dark">' in head

    def test_the_menu_offers_three_choices_and_says_where_it_is_kept(self, client_v2=None):
        from app import app

        with app.test_client() as c:
            from tests.test_invalidation_map import _wrote
            kept = _wrote()
            html = c.get("/v2/help/about").get_data(as_text=True)
            assert _wrote() == kept, 'drawing About wrote the store or started a job'
        assert html.count('role="menuitemradio"') == 3
        for words in ("System", "Light", "Dark", "Kept in this browser only."):
            assert words in html
        assert 'x-data="theme"' in html

    def test_the_component_is_registered(self):
        src = _js("nmas_v2.js")
        assert "A.data('theme'" in src
        for m in ("chooseSystem", "chooseLight", "chooseDark"):
            assert m in src


class TestTheIcons:
    """An icon is drawn as a line in the text's colour, its stroke said once in the stylesheet's
    `.ico` rule rather than on every icon's tag (C3562: 105 bytes an icon, 44 icons on a device
    page, the page within 611 bytes of its ceiling). An icon whose tag and rule both lack the
    stroke draws as a solid black shape (SVG's defaults: fill black, no stroke)."""

    STROKE = {"fill": "none", "stroke": "currentColor", "stroke-width": "2",
              "stroke-linecap": "round", "stroke-linejoin": "round"}

    def test_each_icon_s_stroke_is_drawn_by_its_tag_or_its_rule(self):
        import app as A
        from flask import get_template_attribute

        with A.app.test_request_context("/v2/"):
            tag = re.match(r"<svg[^>]*>", str(get_template_attribute(
                "v2/_macros.html", "icon")("search"))).group(0)
        on_tag = dict(re.findall(r'\s([\w-]+)="([^"]*)"', tag))
        rule = re.search(r"(?m)^\.ico \{([^}]*)\}", open(CSS, encoding="utf-8").read())
        in_rule = dict((k.strip(), v.strip()) for k, v in
                       (d.split(":", 1) for d in rule.group(1).split(";") if ":" in d))
        for prop, value in self.STROKE.items():
            assert on_tag.get(prop, in_rule.get(prop)) == value, (prop, tag, rule.group(0))
        # Said once: in the rule, not again on every icon's tag.
        assert not set(self.STROKE) & set(on_tag), tag


class TestTheCharts:
    PANEL_STUB = """
var window = {
  getComputedStyle: function () { return {getPropertyValue: function (n) { return %(vals)s[n] || ''; }}; },
  document: {documentElement: {}}
};
"""

    def _palette(self, vals):
        src = self.PANEL_STUB % {"vals": json.dumps(vals)} + _js("nmas_panels.js")
        return json.loads(dukpy.evaljs(src + "\nJSON.stringify(window.NMAS_PANELS.palette());"))

    def test_the_charts_take_the_theme_tokens(self):
        dark = {"--series-0": " #5AA2D8", "--ink-2": "#A9B3BE", "--line-2": "#232C35", "--line": "#2E3843"}
        p = self._palette(dark)
        assert p["series"][0] == "#5AA2D8" and p["axis"] == "#A9B3BE" and p["grid"] == "#232C35"

    def test_with_no_stylesheet_the_light_constants_draw(self):
        p = self._palette({})
        assert p["series"][:2] == ["#1E5E8C", "#D97706"] and p["axis"] == "#4A5260"

    def test_a_theme_change_redraws_from_the_last_answer_and_fetches_nothing(self):
        src = _js("nmas_panels.js")
        listener = src[src.index("addEventListener('nmas:theme'"):]
        listener = listener[:listener.index("});")]
        assert "draw(list[i], list[i].__nmasLast)" in listener and "fetch" not in listener
        assert "'#4A5260', grid: {stroke: '#EEF0EC'}" not in src      # the old hard-coded axes


# ── WCAG 2.2 AA: contrast and focus (the operator, 2026-11-13: "WCAG 2.2 AA contrast and
#    focus") ─────────────────────────────────────────────────────────────────────────────

def _luminance(colour: str) -> float:
    """WCAG 2.x relative luminance of a `#RRGGBB` colour."""
    parts = []
    for i in (1, 3, 5):
        c = int(colour[i:i + 2], 16) / 255
        parts.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(a: str, b: str) -> float:
    """WCAG 2.x contrast ratio of two `#RRGGBB` colours, 1 to 21."""
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


#: The tokens words are drawn in on a page's own grounds (each is a `color:` of the
#: stylesheet), and the grounds a word can sit on: the page, a card, a raised card, a hovered
#: row, and each soft ground a notice, a badge or a chosen row is filled with.
WORDS = ("--ink", "--ink-2", "--ink-3", "--accent", "--accent-ink", "--ok", "--warn", "--danger",
         "--lab", "--ai", "--sdn")
GROUNDS = ("--ground", "--surface", "--surface-2", "--hover", "--muted-soft", "--line-2",
           "--accent-soft", "--ok-soft", "--warn-soft", "--danger-soft", "--gold-soft",
           "--lab-soft", "--ai-soft", "--sdn-soft")
#: A word drawn on a filled control or a dark panel, with the fill it is drawn on.
ON_FILLS = (("--on-accent", "--accent"), ("--on-danger", "--danger"), ("--side-ink", "--side"),
            ("--side-ink", "--side-on"), ("--code-ink", "--code-bg"), ("--mark-ink", "--mark"),
            ("--on-warn", "--warn-mark"), ("--side-ink-2", "--side"), ("--side-ink-2", "--side-on"),
            ("--side-strong", "--side"), ("--side-strong", "--side-on"))


class TestContrast:
    """1.4.3 Contrast (Minimum): words at 4.5:1 on every ground they are drawn on, in the
    light theme and the dark; 1.4.11 and 2.4.7: the focus ring at 3:1, and no control without
    one."""

    def test_the_measure_is_wcags(self):
        """Known answers, so the check is shown able to see: black on white is 21; #767676
        on white passes 4.5 and #777777 does not; and the muted token as it was (#9AA3AE on
        white, the review's 2.55:1 of 2026-11-13) fails."""
        assert round(contrast("#000000", "#FFFFFF"), 2) == 21.0
        assert contrast("#767676", "#FFFFFF") >= 4.5 > contrast("#777777", "#FFFFFF")
        assert round(contrast("#9AA3AE", "#FFFFFF"), 2) == 2.55
        assert round(contrast("#6E7A87", "#161C23"), 2) == 3.92          # the dark one, as it was

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_words_reach_4_5_on_every_ground(self, theme):
        _, light, media, _forced = _blocks()
        t = _tokens(light if theme == "light" else media)
        assert all(re.fullmatch(r"#[0-9A-Fa-f]{6}", t[k].strip()) for k in WORDS + GROUNDS)
        low = sorted(f"{w} {t[w]} on {g} {t[g]}: {contrast(t[w].strip(), t[g].strip()):.2f}"
                     for w in WORDS for g in GROUNDS
                     if contrast(t[w].strip(), t[g].strip()) < 4.5)
        assert low == [], ("words under 4.5:1 (WCAG 2.2 AA, 1.4.3); change the token's value, "
                           "in both dark blocks when it is the dark one:\n" + "\n".join(low))

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_a_word_on_a_fill_reaches_4_5(self, theme):
        _, light, media, _forced = _blocks()
        t = _tokens(light if theme == "light" else media)
        low = [f"{w} on {g}: {contrast(t[w].strip(), t[g].strip()):.2f}" for w, g in ON_FILLS
               if contrast(t[w].strip(), t[g].strip()) < 4.5]
        assert low == [], low

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_the_sidebar_and_the_phones_top_bar_are_dark_in_both_themes(self, theme):
        """The operator, 2026-11-27: "Revert their colours, light and dark themes, to what they
        were before Stage 5 (before 5cd8683f). Keep the new layout and type." Before it the
        sidebar's ground was dark in both themes (#14202B light, #0A0F14 dark), its strongest
        words white, and the phone's top bar drew on it. Measured as a property: the ground's
        luminance is a dark one's, its words light, and the phone's top bar and the sidebar both
        draw on `--side`."""
        css, light, media, _forced = _blocks()
        t = _tokens(light if theme == "light" else media)
        assert _luminance(t["--side"].strip()) < 0.05, (theme, t["--side"])
        for w in ("--side-ink", "--side-strong"):
            assert _luminance(t[w].strip()) > 0.5, (theme, w, t[w])
        assert re.search(r"^\.sidebar \{[^}]*background: var\(--side\)", css, re.M)
        phone = re.search(r"^  \.topbar \{ padding: 0 12px;[^}]*\}", css, re.M)
        assert phone and "background: var(--side)" in phone.group(0), phone

    def test_every_word_colour_of_the_stylesheet_is_held(self):
        """The population, by property: each token a rule draws words in (`color: var(--x)`).
        Each is among the words held on the grounds, the words held on their fill, or is a
        ground itself, drawn as words only on a dark fill (`--surface`, `--side`); a new
        colour for words joins a check or fails here. Two are drawn as marks, not held as
        words: `--warn-mark` (an icon, a large figure) and `--line` (a locked grip)."""
        css, *_ = _blocks()
        used = set(re.findall(r"(?:^|[\s;{])color:\s*var\((--[\w-]+)\)", css))
        assert len(used) >= 18, sorted(used)                              # 22 on 2026-11-13
        held = set(WORDS) | {w for w, _g in ON_FILLS} | {"--side-ink-2", "--code-dim"}
        fills = {"--surface", "--side"}
        marks = {"--warn-mark", "--line"}
        assert used - held - fills - marks == set(), sorted(used - held - fills - marks)

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_the_focus_ring_is_drawn_and_reaches_3_on_every_ground(self, theme):
        css, light, media, _forced = _blocks()
        ring = re.search(r"^:focus-visible \{([^}]*)\}", css, re.M)
        assert ring and re.search(r"outline:\s*2px solid var\(--accent\)", ring.group(1)), ring
        t = _tokens(light if theme == "light" else media)
        low = [f"{g}: {contrast(t['--accent'].strip(), t[g].strip()):.2f}" for g in GROUNDS
               if contrast(t["--accent"].strip(), t[g].strip()) < 3.0]
        assert low == [], low

    def test_a_rule_that_removes_the_outline_draws_focus_another_way(self):
        """Every rule setting `outline: none` belongs to a control whose own class has another
        rule drawing focus (an outline on `:focus-within`, a stroke on `:focus`): the search
        field's box, the topology's link."""
        css, *_ = _blocks()
        removed = re.findall(r"([^{}]+)\{[^}]*outline:\s*(?:none|0)\b[^}]*\}", css)
        assert removed, "the scan reads the rules it is about"
        for selector in removed:
            own = re.match(r"\s*(\.[\w-]+)", selector.strip().split(",")[0])
            assert own, selector
            shown = re.search(re.escape(own.group(1)) + r":focus(?:-within|-visible)?[^{]*"
                              r"\{[^}]*(?:outline:\s*\d|stroke:)", css)
            assert shown, f"{selector.strip()} removes the outline and draws no focus"


#: The grounds a form field is drawn on: the page, a card, a raised card, a hovered row.
FIELD_GROUNDS = ("--ground", "--surface", "--surface-2", "--hover")


def _field_rules(css):
    """Every rule whose selector names a form field, by element (`input`, `select`,
    `textarea`) or by a class a field carries (`*-input`), with its declarations."""
    return [(sel.strip(), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
            if re.search(r"(?<![\w-])(?:input|select|textarea)(?![\w-])|[\w-]+-input(?![\w-])",
                         sel) and not sel.strip().startswith("@")]


class TestAFieldsEdge:
    """1.4.11 Non-text Contrast (C3469): a text field, a select or a text area is found by its
    boundary, so the edge it is drawn with reaches 3:1 on every ground it sits on. The page's
    dividers (`--line`, about 1.4:1) are decoration and stay quiet; a field draws its edge in
    `--field-line`."""

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_the_field_edge_reaches_3_on_every_ground(self, theme):
        _, light, media, _forced = _blocks()
        t = _tokens(light if theme == "light" else media)
        low = [f"{g}: {contrast(t['--field-line'].strip(), t[g].strip()):.2f}"
               for g in FIELD_GROUNDS if contrast(t["--field-line"].strip(), t[g].strip()) < 3.0]
        assert low == [], low

    def test_no_field_is_edged_in_a_divider(self):
        css, *_ = _blocks()
        rules = _field_rules(css)
        assert len(rules) >= 40, len(rules)                                 # the floor
        quiet = [sel for sel, body in rules
                 if re.search(r"border[\w-]*:[^;]*var\(--line(?:-2)?\)", body)]
        assert quiet == [], ("fields edged in a divider token, under 3:1 (WCAG 2.2 AA, "
                             "1.4.11); draw them in var(--field-line):\n" + "\n".join(quiet))

    def test_the_scan_finds_a_planted_quiet_field(self):
        planted = ".x input { border: 1px solid var(--line); }\n.y-input { color: red; }"
        assert [s for s, _b in _field_rules(planted)] == [".x input", ".y-input"]


class TestTheWarnMarkIsALargeFigureOnly:
    """1.4.3 (C3469): `--warn-mark` measures about 3.2:1 on white, enough only for large text
    (24px, or 18.66px bold). A panel's 13px table cell takes `stat-warn` as a word, so the
    class draws words in `--warn`; the mark colour stays on the 30px figure alone."""

    def test_a_warn_cell_s_words_reach_4_5(self):
        css, *_ = _blocks()
        bare = re.search(r"(?:^|\}\s*)\.stat-warn \{([^}]*)\}", css, re.M)
        assert bare and re.search(r"color:\s*var\((--[\w-]+)\)", bare.group(1)).group(1) in WORDS

    def test_the_mark_colour_draws_only_the_large_figure(self):
        css, *_ = _blocks()
        figure = re.search(r"^\.stat-value \{([^}]*)\}", css, re.M).group(1)
        size = int(re.search(r"font-size:\s*(\d+)px", figure).group(1))
        assert size >= 24, size                                    # large text under WCAG
        marked = [sel.strip() for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
                  if re.search(r"(?:^|[\s;])color:\s*var\(--warn-mark\)", body)
                  and "stat" in sel]
        assert marked == [".stat-value.stat-warn"], marked


def _over(colour: str, ground: str, alpha: float) -> str:
    """`colour` drawn at `alpha` over `ground`, as the browser composites it."""
    f = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(ground[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(alpha * x + (1 - alpha) * y):02X}" for x, y in zip(f, b))


class TestTheMapLinksFocus:
    """1.4.11 (C3469): a topology link draws focus as a halo on its wide hit path; at 25% of
    the accent it measured 1.47:1 on a card. The halo, composited over the grounds a map sits
    on, reaches 3:1 in both themes."""

    def test_the_composite_is_measured(self):
        assert _over("#1E5E8C", "#FFFFFF", 0.25) == "#C7D7E2"
        assert round(contrast("#C7D7E2", "#FFFFFF"), 2) == 1.47              # as it was

    @pytest.mark.parametrize("theme", ["light", "dark"])
    def test_the_halo_reaches_3_on_the_map_s_grounds(self, theme):
        css, light, media, _forced = _blocks()
        rule = re.search(r"^\.topo-hit:focus path \{([^}]*)\}", css, re.M).group(1)
        assert re.search(r"stroke:\s*var\(--accent\)", rule), rule
        alpha = float(re.search(r"stroke-opacity:\s*([\d.]+)", rule).group(1))
        t = _tokens(light if theme == "light" else media)
        low = [f"{g}: {contrast(_over(t['--accent'].strip(), t[g].strip(), alpha), t[g].strip()):.2f}"
               for g in ("--surface", "--ground")
               if contrast(_over(t["--accent"].strip(), t[g].strip(), alpha), t[g].strip()) < 3.0]
        assert low == [], low


def _button_classes_used(paths) -> dict:
    """``{class: [template]}``: each ``btn-<variant>`` class token the class attributes of the
    templates at *paths* name (the v2 templates git tracks, `source_index.tracked`)."""
    found = {}
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for attr in re.findall(r'class="([^"]*)"', text):
            for token in re.findall(r"(?<![\w-])btn(?:-[a-z]+)+(?![\w-])", attr):
                found.setdefault(token, []).append(os.path.relpath(path, ROOT))
    return found


def test_every_button_variant_a_template_names_is_styled():
    """C3141: Update's "It is done" named `btn-sm`, which the stylesheet does not define, so it
    drew at the default size. Every `btn-<variant>` a v2 template names is a selector in
    nmas-v2.css."""
    with open(CSS, encoding="utf-8") as fh:
        styled = set(re.findall(r"\.(btn(?:-[a-z]+)+)(?![\w-])", fh.read()))
    from tests import source_index
    used = _button_classes_used(source_index.tracked("templates/v2", suffix=".html"))
    assert len(used) >= 4 and "btn-small" in used, used          # the population's floor
    assert {k: v for k, v in used.items() if k not in styled} == {}


def test_the_scan_finds_a_planted_unstyled_variant(tmp_path):
    (tmp_path / "x.html").write_text('<button class="btn btn-sm">It is done</button>')
    assert _button_classes_used([str(tmp_path / "x.html")]) == {"btn-sm": [os.path.relpath(
        str(tmp_path / "x.html"), ROOT)]}


def test_c1299_the_retired_record_s_heading_sits_in_the_card_head():
    """C1299: "Its record" was a bare h2 in its card, drawn at the browser's own size and
    margins (1.5em, 0.83em above and below), in disproportionate empty space. It sits in the
    `.card-head` every card uses, whose rule sets its size and no margin."""
    with open(CSS, encoding="utf-8") as fh:
        rule = re.search(r"^\.card-head h2 \{([^}]*)\}", fh.read(), re.M)
    assert rule and "margin: 0" in rule.group(1) and "font-size: 15px" in rule.group(1)
    with open(os.path.join(ROOT, "templates", "v2", "retired.html"), encoding="utf-8") as fh:
        card = re.search(r'<section class="card retired-card">(.*?)</section>', fh.read(), re.S)
    first = re.sub(r"\{#.*?#\}", "", card.group(1), flags=re.S).strip()
    assert first.startswith('<div class="card-head"><h2>Its record</h2></div>'), first[:200]


#: The classes that draw a table cell's column name from its `data-l` at phone width (C4658):
#: one shape for every stacked table, and Path trace's hops, numbered in their margin.
LABEL_OWNERS = {".stack-table": "each row a block, every cell under its column's name",
                ".topo-of-table": "Path trace's hops (board D, artboard G): each hop numbered "
                                  "in its margin, its cells led by their names inline"}


def _label_rules(css: str) -> list:
    """Each selector (one per comma) of a rule that draws `attr(data-l)`, comments left out."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [part.strip() for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
            if "attr(data-l)" in body for part in sel.split(",")]


class TestOneStackedTableShape:
    """C4658: five tables drew one phone-width layout with five copies of one block, each its
    own breakpoint and label width, so a correction made to one was not made to the others.
    Every table drawn that way carries `.stack-table`, keeping only what differs."""

    def test_only_the_owners_draw_a_cell_s_column_name(self):
        with open(CSS, encoding="utf-8") as fh:
            rules = _label_rules(fh.read())
        assert len(rules) >= 2, rules                                       # the floor
        strays = [s for s in rules if not s.startswith(tuple(LABEL_OWNERS))]
        assert strays == [], ("a table draws its cells' column names by a copy of "
                              f".stack-table's block; give it the class: {strays}")

    def test_the_scan_finds_a_planted_copy(self):
        planted = ("/* .x td[data-l] { } */\n.stack-table td[data-l]::before { content: "
                   "attr(data-l); }\n.x td[data-l]::before, .y td::before { content: "
                   "attr(data-l); }\n.z td { color: red; }")
        assert _label_rules(planted) == [".stack-table td[data-l]::before",
                                         ".x td[data-l]::before", ".y td::before"]
