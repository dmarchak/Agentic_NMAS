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


# ---- the counts two person-facing modules compose (C901's remainder, 2026-12-31)

#: The modules whose f-strings Needs attention and every confirm draw: their counts go through
#: `words.counted` (a count's noun), and a preview's `unit` keeps its marker for the page to
#: settle (`words.resolved`). Part 2 (the same day): the deploy pipeline, History's sources, job
#: health, and the golden, restore, retire, onboarding and adoption operations whose results and
#: refusals the pages draw.
COMPOSED = ("modules/attention.py", "modules/preview_confirm.py",
            "modules/pipeline.py", "modules/history_sources.py", "modules/job_health.py",
            "modules/nsot/retire.py", "modules/nsot/restore_intent.py", "modules/nsot/onboard.py",
            "modules/nsot/adopt.py", "modules/nsot/render_artifact.py",
            "modules/nsot/golden_state.py", "modules/nsot/config_check.py",
            "routes/golden.py", "routes/deploy.py",
            # and every other module outside heal, SDN, AI and the irreversible tier
            "modules/alert_rule_changes.py", "modules/apps/sources.py",
            "modules/apps/transport.py", "modules/cli_grammar_probe.py", "modules/config.py",
            "modules/config_read.py", "modules/deploy_job.py", "modules/device_actions.py",
            "modules/device_list.py", "modules/device_page.py", "modules/dhcp_reservations.py",
            "modules/dhcp_subnets.py", "modules/drift_check.py", "modules/fixit/auto.py",
            "modules/fixit/handover.py", "modules/fixit/incident.py", "modules/fixit/proof.py",
            "modules/grafana_rule_deletes.py", "modules/heal_notice.py",
            "modules/history_export.py", "modules/in_flight.py", "modules/incident_page.py",
            "modules/jobs/gate.py", "modules/login_carry.py", "modules/netbox_jobs.py",
            "modules/netbox_ops.py", "modules/nsot/approval.py", "modules/nsot/archive.py",
            "modules/nsot/baseline_event.py", "modules/nsot/bulk_intent.py",
            "modules/nsot/command_plan_run.py", "modules/nsot/console_path.py",
            "modules/nsot/console_profiles.py", "modules/nsot/deploy.py",
            "modules/nsot/differs.py", "modules/nsot/hostvars.py", "modules/nsot/intent_match.py",
            "modules/nsot/ip_sla_policy.py", "modules/nsot/keep.py", "modules/nsot/migrate.py",
            "modules/nsot/normalize.py", "modules/nsot/privileged.py",
            "modules/nsot/profile_propose.py", "modules/nsot/read_account_replace.py",
            "modules/nsot/reads.py", "modules/nsot/rekey_op.py", "modules/nsot/reload_op.py",
            "modules/nsot/remote.py", "modules/nsot/repo.py", "modules/nsot/save_op.py",
            "modules/nsot/template_inputs.py", "modules/nsot/ztp.py",
            "modules/nsot/ztp_relayed.py", "modules/nsot/ztp_responder.py",
            "modules/op_progress.py", "modules/plan_engine.py", "modules/prometheus_targets.py",
            "modules/reader_job.py", "modules/readers/credential_health.py",
            "modules/readers/remote_publication.py", "modules/records_db.py",
            "modules/records_docs.py", "modules/records_migrate.py", "modules/restarts.py",
            "modules/sdn_apps_page.py", "modules/sdn_switches_page.py", "modules/update_op.py",
            "routes/breakglass.py", "routes/device_v2.py", "routes/reads_v2.py", "routes/v2.py")
_AFTER_A_COUNT = re.compile(r"^ (?:[A-Za-z][\w-]* ){0,3}[a-z-]+\((?:i?e)?s\)")


def counts_then_marker(source: str) -> list:
    """The line of each f-string in *source* that draws a value and then, right after it, up to
    three words ending in a noun with "(s)", "(es)" or "(ies)": `f"{n} device(s)"`."""
    import ast

    out = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.JoinedStr):
            continue
        parts = node.values
        for a, b in zip(parts, parts[1:]):
            if isinstance(a, ast.FormattedValue) and isinstance(b, ast.Constant) \
                    and isinstance(b.value, str) and _AFTER_A_COUNT.match(b.value):
                out.append(node.lineno)
    return out


def test_c901_no_count_the_two_modules_compose_says_s_in_brackets():
    found = {}
    for rel in COMPOSED:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            got = counts_then_marker(fh.read())
        if got:
            found[rel] = got
    assert not found, ("a count followed by a noun with (s): say it through words.counted: "
                       f"{found}")


@pytest.mark.parametrize("source", [
    'x = f"{len(rows)} device(s) here"',
    'x = f"{n} job-health row(s)"',
    'x = f"all {n} stored baseline(es)"',
    'x = (f"{a} were " f"{n} adjacency entr(ies)")',
])
def test_the_composed_scan_finds_a_count_with_a_marker(source):
    assert counts_then_marker(source) == [1]


@pytest.mark.parametrize("source", [
    'x = f"{words.counted(n, \'device\')} here"',
    'x = "line(s) sent"',
    'x = f"the {name}: line(s) sent and more"',
])
def test_the_composed_scan_leaves_a_counted_noun_and_a_unit(source):
    assert counts_then_marker(source) == []


@pytest.mark.parametrize("text,n,said", [
    ("line(s) sent", 1, "line sent"), ("line(s) sent", 3, "lines sent"),
    ("line(s) sent", 0, "lines sent"), ("record entr(ies) forgotten", 1, "record entry forgotten"),
    ("record entr(ies) forgotten", 2, "record entries forgotten"),
    ("write(s) to NetBox", "?", "writes to NetBox"), ("address(es)", 1, "address"),
    ("address(es)", 2, "addresses"), ("step(s); nothing is sent", 1, "step; nothing is sent")])
def test_c901_a_unit_settles_by_its_count(text, n, said):
    assert words.resolved(text, n) == said


def test_c901_a_preview_draws_its_unit_settled_by_its_count():
    """The program's count beside its unit, one line in the singular (`_preview_parts.html`),
    and the break-glass export's the same way."""
    from app import app

    tpl = app.jinja_env.from_string(
        "{{ lines | length }} {{ unit | resolved(lines | length) }}")
    assert tpl.render(lines=["a"], unit="line(s) sent") == "1 line sent"
    assert tpl.render(lines=["a", "b"], unit="line(s) sent") == "2 lines sent"
    for name, expr in (("_preview_parts.html", "t.program.unit | resolved(t.program.lines | length)"),
                       ("_breakglass_export.html", "prog.unit | resolved(prog.lines | length)")):
        with open(os.path.join(V2, name), encoding="utf-8") as fh:
            assert expr in fh.read(), name
