"""The refresh audit's cause 7 (design/review/REFRESH_AUDIT.md section 4; C4230): a chart panel
polls its source on a timer, and every answer destroyed and rebuilt the chart, so a person's
zoom and open hover were lost every poll even when nothing had changed. An answer equal to the
one drawn now draws nothing (`NMAS_PANELS.unchanged`, static/js/nmas_panels.js); a changed one,
or a panel with no chart yet, is drawn; a theme change still redraws from the last answer."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "static", "js", "nmas_panels.js")


def _run(js: str):
    import dukpy
    src = open(SRC, encoding="utf-8").read()
    return json.loads(dukpy.evaljs("var window = {};\n" + src + "\n" + js))


def test_an_equal_answer_draws_nothing_and_a_changed_one_draws():
    got = _run("""
        var P = window.NMAS_PANELS, s = {}, a = {series: [{name: 'in', points: [[1, 2]]}]};
        var b = {series: [{name: 'in', points: [[1, 3]]}]};
        var out = {};
        out.first = P.unchanged(s, a);            // nothing drawn yet: draw it
        s.__nmasChart = {};                       // drawn
        out.same = P.unchanged(s, a);             // the same answer: keep what is drawn
        out.copy = P.unchanged(s, JSON.parse(JSON.stringify(a)));  // equal, a new object
        out.changed = P.unchanged(s, b);          // a new value: draw it
        out.back = P.unchanged(s, b);             // then that one is the drawn one
        var t = {};
        out.noChart = (P.unchanged(t, a), P.unchanged(t, a));  // a table or stat: always drawn
        JSON.stringify(out);
    """)
    assert got == {"first": False, "same": True, "copy": True, "changed": False, "back": True,
                   "noChart": False}, got


def _body(src: str, start: str) -> str:
    i = src.index(start)
    return src[i:src.index("\n  }\n", i)]


def test_the_fetch_asks_before_it_draws_and_the_theme_still_redraws():
    src = open(SRC, encoding="utf-8").read()
    fetched = _body(src, "  function load(section) {")
    asks = fetched.index("if (unchanged(section, got.body))")
    assert asks < fetched.index("draw(section, got.body);"), "asked before the draw"
    assert re.search(r"if \(unchanged\(section, got\.body\)\) \{[^}]*return; \}", fetched)
    listener = src[src.index("addEventListener('nmas:theme'"):]
    listener = listener[:listener.index("});")]
    assert "draw(list[i], list[i].__nmasLast)" in listener and "unchanged" not in listener


SERIES = {"series": [{"label": "in", "times": [1], "values": [2]},
                     {"label": "out", "times": [1], "values": [3]}],
          "unit": "bps", "type": "timeseries", "read_at": "2026-12-30T22:00:00Z",
          "range": "1h", "step": 30}


def test_c2827_a_new_answer_of_the_same_shape_draws_in_place_and_any_other_afresh():
    """C2827: a changed answer destroyed the chart and built another every 30 s. One whose series
    and way of drawing match the drawn one now updates the chart; anything else is drawn afresh."""
    a = json.dumps(SERIES)
    got = _run(f"""
        var P = window.NMAS_PANELS, a = {a}, out = {{}};
        function v(f) {{ var b = JSON.parse(JSON.stringify(a)); f(b); return P.sameShape(a, b); }}
        out.newPoints = v(function (b) {{ b.series[0].values = [9]; b.read_at = 'later'; }});
        out.relabelled = v(function (b) {{ b.series[1].label = 'drops'; }});
        out.oneMore = v(function (b) {{ b.series.push({{label: 'x', times: [], values: []}}); }});
        out.reordered = v(function (b) {{ b.series.reverse(); }});
        out.otherUnit = v(function (b) {{ b.unit = '%'; }});
        out.stepped = v(function (b) {{ b.stepped = true; }});
        out.mapped = v(function (b) {{ b.mappings = [{{value: 1, text: 'up'}}]; }});
        out.errored = v(function (b) {{ b.errors = ['Prometheus did not answer']; }});
        out.empty = v(function (b) {{ b.series = []; }});
        out.stat = P.sameShape(a, {{value: 3}});
        out.nothingDrawn = P.sameShape(null, a);
        JSON.stringify(out);
    """)
    assert got == {"newPoints": True, "relabelled": False, "oneMore": False, "reordered": False,
                   "otherUnit": False, "stepped": False, "mapped": False, "errored": False,
                   "empty": False, "stat": False, "nothingDrawn": False}, got


def test_c2827_the_update_gives_the_chart_its_points_and_read_time_and_drops_a_failed_note():
    a = json.dumps(SERIES)
    got = _run(f"""
        var P = window.NMAS_PANELS, b = {a}, removed = [], set = [];
        b.series[0].times = [1, 2]; b.series[0].values = [2, 7];
        b.read_at = '2026-12-30T22:00:30Z';
        var failed = {{parentNode: {{removeChild: function (n) {{ removed.push(n); }}}}}};
        var read = {{textContent: 'old'}};
        var body = {{querySelector: function (sel) {{
            return sel === '.panel-error[data-fetch]' ? failed :
                   sel === '.panel-note[data-read]' ? read : null; }}}};
        var chart = {{setData: function (d) {{ set.push(d); }},
                      destroy: function () {{ set.push('destroyed'); }}}};
        var section = {{__nmasChart: chart, getAttribute: function () {{ return null; }},
                        querySelector: function () {{ return body; }}}};
        P.update(section, b);
        JSON.stringify({{set: set, same: section.__nmasChart === chart,
                         last: section.__nmasLast === b, removed: removed.length,
                         read: read.textContent, want: "1h, step 30 s · read " + P.clock(b.read_at)}});
    """)
    assert got["same"] and got["last"] and got["removed"] == 1
    assert got["set"] == [[[1, 2], [2, 7], [3, None]]], "the new points, never a destroy"
    assert got["read"] == got["want"] and got["want"].endswith(":00:30"), got


def test_c2827_the_fetch_updates_a_drawn_chart_of_the_same_shape_before_drawing_afresh():
    src = open(SRC, encoding="utf-8").read()
    fetched = _body(src, "  function load(section) {")
    assert re.search(r"if \(section\.__nmasChart && sameShape\(section\.__nmasLast, got\.body\)\) "
                     r"update\(section, got\.body\);\s*else draw\(section, got\.body\);", fetched)
    tip = _body(src, "  function hoverTip(holder, p, unit, data) {")
    assert "hoverRows(u.data || data," in tip, "the hover reads the chart's own, updated data"
