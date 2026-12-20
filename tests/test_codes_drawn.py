"""No screen names a register row or a plan section (C4234; C2820's survey, items 32 and 34;
MERCURY_CHARTER, "Human-facing means human-readable", rules 2 and 3).

- **The property:** the text a person reads in every HTML response the v2 walk reads (every
  page, fragment and provider on test_device_v2's lab, `tests/v2_context.measure`) holds no
  register code ("(C1915)", "C1793"), no plan or design code ("(N8)", "PHASE8_PLAN 17.1",
  "Section 7's") and no "production-readiness gate": tests/test_settings_words_name_no_codes.py's
  `CODE` and `visible` (a hover, a script or a comment is not read), so Settings' check and this
  one are one rule. A code's place is the record and the source, never the screen.
- **The manual is inside the population** (C4234's remainder, 2026-11-24): its pages
  (`v2/help.html` and its panel) said their gaps by register row, 38 codes in 18 pages, and now
  say them in words ("a known gap, registered to be built"); the source keeps the row.

Measured 2026-11-24 before the fix: 17 distinct codes in 11 templates' words, and the manual's
67 passages on the 2 help routes the walk reaches (C4234's row).
"""

from types import SimpleNamespace

from flask import Flask

from tests import v2_context as V2
from tests.test_settings_words_name_no_codes import CODE


def test_the_walk_reads_its_responses_and_the_scan_finds_a_planted_code():
    walked = V2.measure()
    # 2015 HTML responses read on 2026-11-24 (C4234's measurement): a walk that stopped
    # reading most of them would fall below this.
    assert walked["bodies"] >= 1500, walked["bodies"]
    # The planted case, through the walk's own recorder: one response whose words name a row
    # and a plan section, and one that names them only on hover and in a script (not read).
    app = Flask(__name__)
    app.add_url_rule("/planted", "planted", lambda: (
        "<p>registered for later, C1915, as PHASE8_PLAN 17.1 says</p>"))
    app.add_url_rule("/hidden", "hidden", lambda: (
        '<p title="C1915">in words</p><script>var row = "C1915";</script>'))
    recorder = V2._Recorder(app)
    with app.test_client() as client:
        for path in ("/planted", "/hidden"):
            recorder._people(client.get(path))
    found = {words for hits in recorder.codes.values() for words in hits}
    assert recorder.bodies == 2, recorder.bodies
    assert len(recorder.codes) == 1 and any("C1915" in w for w in found), recorder.codes
    assert all("/planted" in route for (route, _t) in recorder.codes), recorder.codes


def test_no_screen_names_a_register_row_or_a_plan_section():
    walked = V2.measure()
    found = sorted(f"{route} [{templates}]: “{words}”"
                   for (route, templates), hits in walked["codes"].items()
                   for words in hits)
    assert found == [], (
        f"{len(found)} place(s) show a person a register or plan code. Say what the code stands "
        "for in words, or leave it to the record and the source:\n" + "\n".join(found))


def _described_codes(readers) -> list:
    """Each register or plan code (`CODE`) in a reader's description or its interval's basis."""
    return sorted(f"{r.name} {field}: {m.group(0)}" for r in readers
                  for field in ("what", "interval_basis")
                  for m in CODE.finditer(str(getattr(r, field, "") or "")))


def test_no_reader_or_job_health_check_names_a_register_row():
    """C4234's walk on the host: a reader's description is its job-health row's `what`, which
    Needs attention draws as a stale or failing reader's heading, and its interval's basis is
    said beside it; neither names a register row (heal-detect's "(C3330)" did, which the v2
    walk never draws on its fixtures; reachability's "C92's 106 h measurement", a two-digit
    code `CODE` reads only in brackets, was said in words by hand). The same for job health's
    declared checks."""
    from modules import job_health, reader_job

    readers = list(reader_job.readers())
    # 38 readers on the host's release, 2026-12-16: a population that stopped being read
    # would fall below this.
    assert len(readers) >= 30, len(readers)
    planted = SimpleNamespace(name="planted", what="a read (C3330)",
                              interval_basis="from C1092's measurement")
    assert _described_codes([planted]) == ["planted interval_basis: C1092",
                                           "planted what: (C3330)"], _described_codes([planted])
    # A check's remedies are its Needs attention row's action: the label, and the reference
    # `_attention.html` draws in brackets beside it (C4234, 2026-12-16: "C1791", "NSOT_PLAN
    # P.7" and "docs/OPEN_FINDINGS.md C304" were drawn there).
    said = [(j["unit"], "what", j.get("what")) for j in job_health.JOBS] + [
        (j["unit"], f"{part} {field}", (j.get(part) or {}).get(field))
        for j in job_health.JOBS for part in ("remedy", "finding_remedy")
        for field in ("label", "reference")]
    found = _described_codes(readers) + sorted(
        f"job {unit} {where}: {m.group(0)}" for unit, where, words in said
        for m in CODE.finditer(str(words or "")))
    assert found == [], (
        f"{len(found)} reader or job-health description(s) name a register or plan code; say "
        "what it stands for in words, or leave it to the source:\n" + "\n".join(found))


def _template_codes(name: str, source: str) -> list:
    """Each `CODE` in a template's own text, its Jinja and HTML comments left out (a comment
    is the source's, never drawn), as "<name>:<line>: <code>"."""
    import re

    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))

    kept = re.sub(r"<!--.*?-->", blank, re.sub(r"\{#.*?#\}", blank, source, flags=re.S),
                  flags=re.S)
    return [f"{name}:{n}: {m.group(0)}" for n, line in enumerate(kept.splitlines(), 1)
            for m in CODE.finditer(line)]


def test_no_v2_template_writes_a_register_row_in_its_own_words():
    """C4234's template pass, 2026-12-16: nine codes were written into v2 templates' words in
    states the walk's fixtures never draw (the Monitoring tab's empty device variable "(C232)",
    the heartbeat's inseparable gaps "(C1318)", SDN responses' "(C2278)", "(C2313)", "(C4124)"
    and the "Decided in code" hover's "(C2305)", DHCP's "(C529 step 5)", the change record's
    "(PHASE8_PLAN 15.12)"). Every template's text outside its comments, hovers included, holds
    none; its comments may name the row it answers."""
    from pathlib import Path

    from tests import source_index

    templates = [Path(p) for p in source_index.tracked("templates/v2", suffix=".html",
                                                         recursive=False)]
    # 331 templates on 2026-12-16: a glob that stopped finding them would fall below this.
    assert len(templates) >= 250, len(templates)
    planted = ('{# C2305: the decision #}<span title="Decided in code (C2305)">x</span>\n'
               "<!-- C1318 -->\n<p>its clock (C1318)</p>")
    assert _template_codes("planted.html", planted) == [
        "planted.html:1: (C2305)", "planted.html:3: (C1318)"], _template_codes(
            "planted.html", planted)
    found = [c for p in templates for c in _template_codes(p.name, p.read_text())]
    assert found == [], (
        f"{len(found)} template passage(s) write a register or plan code in their own words; "
        "say what it stands for, or leave it to a comment:\n" + "\n".join(found))


#: The keys whose text a person reads: a refusal, a reason, a result's words.
_SAID_KEYS = {"error", "reason", "words", "why", "detail", "note"}


def _said(tree):
    """Each expression a person can be shown: what is raised, and what is given as a refusal,
    a reason or words (a dict's value or a call's argument under `_SAID_KEYS`)."""
    import ast
    for n in ast.walk(tree):
        if isinstance(n, ast.Raise) and n.exc is not None:
            yield n.exc
        elif isinstance(n, ast.Dict):
            yield from (v for k, v in zip(n.keys, n.values)
                        if isinstance(k, ast.Constant) and k.value in _SAID_KEYS)
        elif isinstance(n, ast.keyword) and n.arg in _SAID_KEYS:
            yield n.value


def _said_codes(name: str, tree) -> tuple:
    """``(how many strings, the ones holding a `CODE`)`` among what *tree* says to a person."""
    import ast
    strings = {id(c): c for e in _said(tree) for c in ast.walk(e)
               if isinstance(c, ast.Constant) and isinstance(c.value, str)}
    return len(strings), [f"{name}:{c.lineno}: {m.group(0)}" for c in strings.values()
                          for m in CODE.finditer(c.value)]


def test_no_refusal_reason_or_result_names_a_register_row():
    """C4234's last part, 2026-12-20: 28 refusals and reasons in 24 modules ended in "(C1245)",
    "(C175)" or "(PHASE8_PLAN 13.5)", in states the v2 walk's fixtures never reach. A
    protected-set refusal's own citation ("(B, C2379)", `protected.CITATION`) is a name in a
    variable, read back by History's failure log, so this scan does not see it."""
    import ast
    from pathlib import Path

    from tests import source_index

    planted = ast.parse('def f():\n    raise ValueError("IPv4 only (C1245)")\n'
                        'def g():\n    return {"ok": False, "error": f"{x} is busy (C98)"}\n'
                        'def h():\n    """C1245\'s fix."""\n    say(reason="held, PHASE8_PLAN 3")\n')
    assert _said_codes("p", planted)[1] == ["p:2: (C1245)", "p:4: (C98)", "p:7: PHASE8_PLAN"]
    total, found = 0, []
    for path in source_index.tracked("modules", "routes", suffix=".py"):
        n, hits = _said_codes(Path(path).name, source_index.tree(path))
        total, found = total + n, found + hits
    # 17,693 strings on 2026-12-20: a scan that stopped reading them would fall below this.
    assert total >= 12000, total
    assert found == [], (
        f"{len(found)} refusal(s) or reason(s) name a register or plan code; say what it stands "
        "for in words, or leave it to a comment:\n" + "\n".join(found))
