"""The fork's step 4 (C4452, docs/UX_FORK.md): an operation card's evidence under one Details.

What an operation acts on and the checks it ran fold under one Details whose summary is the
checks' count. It opens on arrival while any check fails, so a refusal's reason is never folded
away (CLAUDE.md, "Never let a wrong thing look like a working thing"), and is closed otherwise.
Ten cards share the one macro (`op_details` in templates/v2/_macros.html): one code path. The
cards whose checks are their own rows (part 2) call its second form, `op_details_rows`, with the
counts from `check_summary` (routes/v2.py); `op_details` is that form, so the summary and the
fold live in one place.
"""
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CARDS = ["_capture", "_rekey", "_persist", "_deploy", "_retry", "_revert", "_retire", "_rotate",
         "_seed", "_restore"]
#: Part 2: the cards that draw checks of their own and no operands, with the number of check
#: lists each folds. Left out, each with its reason: reapply.html (each device's checks are
#: already inside that device's own details), _console_server_op.html and _intent_check.html
#: (a short list inside a form, not an operation card's parts).
ROW_CARDS = {"_breakglass_export": 1, "_settings_mode": 1, "_settings_switch": 1, "_reload": 1,
             "_profile_op": 1, "_template_op": 2, "_dhcp_lease": 1, "_dhcp_reserve": 1,
             "_dhcp_exclusion": 1, "_dhcp_subnet": 1, "_console_ztp": 1, "_oob_onboard": 1}


def _render(gates, **kw):
    from flask import render_template_string
    import app as A
    args = "".join(f", {k}={v!r}" for k, v in kw.items())
    with A.app.test_request_context("/v2/"):
        return render_template_string(
            '{% from "v2/_macros.html" import op_details %}'
            '{% call op_details(gates' + args + ') %}<dl class="op-ops" id="ops"></dl>{% endcall %}',
            gates=gates)


def _details(html):
    m = re.search(r'<details data-op-details data-keep="op-details[^"]*"( open)?>\s*'
                  r"<summary[^>]*>(.*?)</summary>", html, re.S)
    assert m, html
    return bool(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2))


PASS = {"name": "the device is reachable", "state": "pass", "detail": ""}
FAIL = {"name": "nothing else holds the device", "state": "fail", "detail": "a deploy holds it"}
AT = {"name": "the program is unchanged", "state": "at_apply", "detail": ""}


class TestTheSummary:
    def test_passing_checks_are_folded_and_counted(self):
        html = _render([PASS, dict(PASS, name="b"), dict(PASS, name="c")])
        is_open, words = _details(html)
        assert not is_open
        assert words == "3 checks passed · what it acts on"

    def test_one_failing_check_opens_it_and_says_failed(self):
        html = _render([PASS, FAIL])
        is_open, words = _details(html)
        assert is_open
        assert words == "1 check failed · what it acts on"
        assert 'class="op-details-fail"' in html
        assert "<strong>nothing else holds the device</strong>: a deploy holds it" in html

    def test_a_check_left_for_the_confirm_is_named(self):
        _, words = _details(_render([PASS, AT]))
        assert words == "1 check passed · 1 at confirm · what it acts on"

    def test_the_operands_and_the_checks_are_both_inside(self):
        html = _render([PASS])
        inside = html[html.index("<details"):html.index("</details>")]
        assert 'id="ops"' in inside and ">Acts on<" in inside and ">Checks<" in inside
        assert '<ul class="op-gates">' in inside and 'data-gate="pass"' in inside

    def test_the_deploy_cards_ids_and_reason_gate(self):
        html = _render([PASS, dict(PASS, name="reasons")], checks_id="deploy-checks",
                       reason_gate="reasons", summary_id="deploy-details-sum")
        assert '<ul class="op-gates" id="deploy-checks">' in html
        assert '<summary id="deploy-details-sum">' in html
        assert html.count("data-reason-gate") == 1


class TestTheCount:
    """`check_summary`: what a Details summary says, and whether it arrives open."""

    def _s(self, rows):
        from routes.v2 import check_summary
        return check_summary(rows)

    def test_passes_are_counted_and_folded(self):
        assert self._s(["pass", "pass"]) == {"open": False, "failed": 0,
                                             "lead": "2 checks passed", "rest": []}

    def test_a_failure_leads_and_opens_it(self):
        s = self._s(["pass", "fail"])
        assert s["open"] and s["failed"] == 1 and s["lead"] == "1 check failed"

    def test_every_row_shape_is_read(self):
        assert self._s([("fail", "x"), {"state": "fail"}, "fail"])["failed"] == 3

    def test_a_reason_asked_for_opens_it_without_a_failure(self):
        s = self._s([{"state": "ack"}, {"state": "pass"}])
        assert s["open"] and s["lead"] == "1 check passed" and s["rest"] == ["1 needs your reason"]

    def test_a_value_that_differs_opens_it(self):
        s = self._s([("warn", "x"), ("warn", "y")])
        assert s["open"] and s["rest"] == ["2 differ"]

    def test_waiting_and_notes_are_named_and_leave_it_folded(self):
        s = self._s(["pass", "at_apply", "pending", "at commit", "note"])
        assert not s["open"]
        assert s["rest"] == ["2 at confirm", "1 at commit", "1 note"]


class TestTheSecondForm:
    def _render(self, rows, what=""):
        from flask import render_template_string
        import app as A
        with A.app.test_request_context("/v2/"):
            return render_template_string(
                '{% from "v2/_macros.html" import op_details_rows %}'
                '{% call op_details_rows(rows | check_summary, what=what) %}'
                '<ul class="op-gates" id="rows"></ul>{% endcall %}', rows=rows, what=what)

    def test_the_cards_rows_are_inside_the_fold(self):
        html = self._render(["pass"])
        assert 'id="rows"' in html[html.index("<details"):html.index("</details>")]
        assert _details(html) == (False, "1 check passed")

    def test_a_reason_asked_for_arrives_open(self):
        assert _details(self._render(["pass", "ack"])) == (True, "1 check passed · 1 needs your reason")

    def test_a_refusal_arrives_open_in_the_danger_colour(self):
        html = self._render(["fail", "fail"])
        assert _details(html) == (True, "2 checks failed")
        assert 'class="op-details-fail"' in html


class TestEveryCardUsesTheOneMacro:
    @pytest.mark.parametrize("card", CARDS)
    def test_the_card_calls_op_details_and_draws_no_parts_of_its_own(self, card):
        text = (ROOT / "templates" / "v2" / f"{card}.html").read_text()
        assert text.count("{% call op_details(") == 1, card
        assert "<h3>Operands</h3>" not in text and "<h3>Checks</h3>" not in text
        assert "for g in c.gates" not in text

    @pytest.mark.parametrize("card", sorted(ROW_CARDS))
    def test_a_card_with_rows_of_its_own_calls_the_second_form(self, card):
        text = (ROOT / "templates" / "v2" / f"{card}.html").read_text()
        assert text.count("{%- call op_details_rows(") == ROW_CARDS[card], card
        assert "<h3>Checks" not in text, card

    def test_apply_folds_each_devices_gates_under_the_one_summary(self):
        # Part 3: Apply's per-device fold keeps its light form inside a fleet-long list, its
        # summary the one macro's, open while a gate fails.
        text = (ROOT / "templates" / "v2" / "_apply_preview.html").read_text()
        assert "{%- set n = r.gates | check_summary %}" in text
        assert '<details class="apply-evidence"{% if n.open %} open{% endif %}>' in text
        assert "{{ details_summary(n, 'what it acts on') }}" in text
        assert "Gates and operands" not in text

    def test_the_summary_is_drawn_in_one_place(self):
        macros = (ROOT / "templates" / "v2" / "_macros.html").read_text()
        assert macros.count('<span class="op-details-fail">') == 1
        body = macros[macros.index("{% macro op_details_rows("):]
        assert "{{ details_summary(n, what, summary_id) }}" in body[:body.index("{%- endmacro %}")]

    def test_no_template_draws_an_operands_part(self):
        from tests import source_index
        found = [os.path.basename(p)
                 for p in source_index.tracked("templates/v2", suffix=".html", recursive=False)
                 if "<h3>Operands</h3>" in open(p, encoding="utf-8").read()]
        assert found == []


class TestTheDeployReplanOpensIt:
    def test_the_script_opens_a_cards_details_when_a_check_blocks(self):
        js = (ROOT / "static" / "js" / "nmas_v2.js").read_text()
        body = js[js.index("function openBlockingDetails(scope)"):js.index("function drawDeploys(")]
        assert "details[data-op-details]" in body and "checksBlock(" in body and ".open = true" in body
        draw = js[js.index("function drawDeploys(scope)"):]
        assert draw.index("openBlockingDetails(scope)") < draw.index("button[data-needs]")
        assert "'deploy-details-sum'" in js[js.index("var REPLAN_REGIONS"):][:200]
