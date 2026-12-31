"""The register's open rows are open, and each carries its bucket.

Measured 2026-09-28: 31 of the 92 rows in the open sections were FIXED, DONE
or closed in their own status cell and had never moved to Closed, so the open
count read about twice the work there was. The same night, D8 sat CLOSED in
"Scheduled", a section this check did not cover, and every row recorded after
the triage got a home but no BUCKET (C148, blocking the central loop, was filed
as work for 7.3): the severity axis stopped being applied the night it was
defined. So both are now the shape of a row, not a habit.
"""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTER = os.path.join(ROOT, "docs", "OPEN_FINDINGS.md")

#: Every section whose rows are not closed. "Scheduled" included: a row with a
#: home is still a row (C143 was invisible to the triage for having one).
LIVE = ("## A.", "## B.", "## C.", "## D.", "## E.", "## Scheduled")

TAG = re.compile(r"^\*\*\[(A|B|UNKNOWN|C)\b([^\]]*)\]\*\*")
#: A status cell that says the row is finished, after its bucket tag.
DONE = re.compile(r"^(\*\*\[[^\]]*\]\*\*\s*)?\**\s*(FIXED|CLOSED|DONE|MERGED|RE-RUN DONE)\b"
                  r"|^(\*\*\[[^\]]*\]\*\*\s*)?closed\b", re.I)


def split_cells(row):
    """Split a table row on pipes outside backtick code spans (a row may
    quote `a || b`)."""
    cells, cur, code = [], "", False
    for ch in row.strip()[1:-1]:
        if ch == "`":
            code = not code
        if ch == "|" and not code:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
    cells.append(cur.strip())
    return cells


def rows_by_section(text):
    sec, out = None, []
    for line in text.split("\n"):
        if line.startswith("## "):
            sec = line
        m = re.match(r"^\| ([A-Z]\d+) \|", line)
        if m and sec:
            out.append((sec, m.group(1), split_cells(line)))
    return out


def live_rows(text):
    return [(rid, cells) for sec, rid, cells in rows_by_section(text)
            if sec.startswith(LIVE)]


def done_rows_in_live_sections(text):
    """The status can sit in the third cell or the fourth: in "Scheduled" the
    third is a date and D8's CLOSED was in its "Where" (the first version of
    this check read only the third, and passed with D8 in place)."""
    return [rid for rid, cells in live_rows(text)
            if any(DONE.match(c) for c in cells[2:4])]


def bucket_problems(text):
    """Every live row opens its status cell with ONE bucket: B names what it
    blocks, UNKNOWN names the measurement that would settle it."""
    out = []
    for rid, cells in live_rows(text):
        m = TAG.match(cells[2] if len(cells) > 2 else "")
        if not m:
            out.append(f"{rid}: no bucket")
        elif m.group(1) == "B" and "blocks" not in m.group(2):
            out.append(f"{rid}: B names nothing it blocks")
        elif m.group(1) == "UNKNOWN" and not m.group(2).startswith(":"):
            out.append(f"{rid}: UNKNOWN names no measurement")
        elif "sorted 20" not in m.group(2):
            out.append(f"{rid}: the bucket carries no date it was sorted")
    return out


#: A bucket that places a row in a stage other than Stage 9 (the deferral
#: stage): "C, F → 7.2", "→ P.7", "→ Stage 8", "→ each screen as it is rebuilt".
STAGE_PLACED = re.compile(r"→\s*(7\.\d+|P\.\d+|Stage [1-8]\b|each (?:screen|route))")
OPEN = ("## A.", "## B.", "## C.", "## D.", "## E.")


def stage_work_in_open_sections(text):
    """The open count is a claim about DEFERRED work (the operator,
    2026-09-28). 26 of 61 open rows were `C, F → <stage>`: work a stage owns,
    counted as deferred findings, so the register overstated its backlog by
    about 40%, one level up from the 31 done rows. A row a stage owns lives in
    Scheduled; an open row placed in a stage is the defect."""
    out = []
    for sec, rid, cells in rows_by_section(text):
        if not sec.startswith(OPEN):
            continue
        tag = re.match(r"^\*\*\[([^\]]*)\]\*\*", cells[2] if len(cells) > 2 else "")
        if tag and STAGE_PLACED.search(tag.group(1)):
            out.append(rid)
    return out


def _real():
    return open(REGISTER, encoding="utf-8").read()


def test_no_finished_row_sits_in_a_live_section():
    text = _real()
    rows = rows_by_section(text)
    assert len(live_rows(text)) >= 40, len(live_rows(text))
    assert len([r for r in rows if r[0].startswith("## Closed")]) >= 100
    assert done_rows_in_live_sections(text) == []


def test_every_live_row_carries_its_bucket():
    assert bucket_problems(_real()) == []


def malformed_rows(text):
    """A row whose leading pipe was lost is not a row to any check here, so a
    bad edit could hide a finding from every rule at once (measured
    2026-09-28: a scripted C166 edit dropped the pipe, and every hygiene test
    still passed)."""
    return [ln[:12] for ln in text.split("\n") if re.match(r"^[A-E]\d+ \|", ln)]


def test_no_row_has_lost_its_leading_pipe():
    assert malformed_rows(_real()) == []
    assert malformed_rows("| C1 | ok | x | y |\nC166 | lost | x | y |") == ["C166 | lost "]


#: A table's separator line: `|---|---|`, colons allowed.
SEPARATOR = re.compile(r"^\|(\s*:?-{3,}:?\s*\|)+\s*$")
#: The triage sections' tables are read as the register's state too (C591).
TRIAGE = ("## Triage",)


def tables(text):
    """``(section, header cells, [(line number, row cells)])`` for every table: a
    header is a row whose next line is a separator, and its rows run to the first
    line that is not a row."""
    lines, sec, out, i = text.split("\n"), None, [], 0
    while i < len(lines):
        if lines[i].startswith("## "):
            sec = lines[i]
        if lines[i].startswith("|") and i + 1 < len(lines) and SEPARATOR.match(lines[i + 1]):
            header, rows, j = split_cells(lines[i]), [], i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append((j + 1, split_cells(lines[j])))
                j += 1
            out.append((sec, header, rows))
            i = j
            continue
        i += 1
    return out


def rows_with_the_wrong_cell_count(text):
    """C591 (2026-10-08): C571's live row had three cells, its Where lost to an
    edit, and every check here passed: a row reads by position, so a lost cell
    moves every cell after it. Each row of a live or triage table has exactly its
    header's count."""
    out = []
    for sec, header, rows in tables(text):
        if not (sec and sec.startswith(LIVE + TRIAGE)):
            continue
        for line, cells in rows:
            if len(cells) != len(header):
                out.append(f"{cells[0]} (line {line}): {len(cells)} cells, "
                           f"its table's header has {len(header)}")
    return out


def test_every_live_row_has_its_tables_cell_count():
    text = _real()
    judged = [r for s, _h, rows in tables(text) if s and s.startswith(LIVE + TRIAGE)
              for r in rows]
    assert len(judged) >= 100, len(judged)                  # the floor
    assert rows_with_the_wrong_cell_count(text) == []


def test_a_row_that_lost_a_cell_is_found():
    planted = "\n".join([
        "## C. Tooling that reports wrongly", "| # | Finding | Kind | Where recorded |",
        "|---|---|---|---|",
        "| C900 | a thing | **[C, M; sorted 2026-10-08]** build | here |",
        "| C901 | a thing | **[C, M; sorted 2026-10-08]** build |",
        "| C902 | a `x || y` thing | **[C, M; sorted 2026-10-08]** build | here |",
        "", "## Triage, 2026-09-28: every open row placed", "| Bucket | Rows | Count |",
        "|---|---|---|", "| **A** | C143 | **1** |",
        "## Triage against the charter", "| # | Class | Where | Why |", "|---|---|---|---|",
        "| C143 | CORE | Now |",
        "## Closed", "| # | Finding | Closed | Reason |", "|---|---|---|---|",
        "| C906 | a thing | 2026-09-28 |",
    ])
    assert rows_with_the_wrong_cell_count(planted) == [
        "C901 (line 5): 3 cells, its table's header has 4",
        "C143 (line 15): 3 cells, its table's header has 4"]


def test_no_open_row_is_work_a_stage_owns():
    text = _real()
    assert stage_work_in_open_sections(text) == []
    # The floor: Scheduled really holds the stage work (a check that could
    # pass because the section vanished would prove nothing). 20 rows after the
    # register triage of 2026-10-28 closed 20 of its 40 as overtaken (C2035); 14 after C58
    # closed by its fix (2026-12-31), so the floor stands at 12, still a section, not a stub.
    scheduled = [r for s, r, _c in rows_by_section(text) if s.startswith("## Scheduled")]
    assert len(scheduled) >= 12, len(scheduled)


PLANTED = "\n".join([
    "## C. Tooling that reports wrongly", "| # | Finding | Kind | Where |", "|---|---|---|---|",
    "| C900 | a thing | **[C, M; sorted 2026-09-28]** **FIXED 2026-09-28**: done | here |",
    "| C901 | a thing | closed | here |",
    "| C902 | a `x || y` thing | **[B, later: blocks 7.4; sorted 2026-09-28]** build | here |",
    "| C903 | a thing | build | here |",
    "| C904 | a thing | **[B; sorted 2026-09-28]** build | here |",
    "| C905 | a thing | **[UNKNOWN; sorted 2026-09-28]** measure | here |",
    "| C907 | a thing | **[C, F → 7.2; sorted 2026-09-28]** build | here |",
    "| C908 | a thing | **[C, M → Stage 9; sorted 2026-09-28]** later | here |",
    "| C909 | a thing | **[C, F → each screen as it is rebuilt; sorted 2026-09-28]** | x |",
    "| C910 | a thing | **[C, F → P.7; sorted 2026-09-28]** build | here |",
    "## Scheduled out of the register", "| # | Finding | Scheduled | Where |", "|---|---|---|---|",
    "| D900 | a thing | **[C, F; sorted 2026-09-28]** 2026-09-26 | **CLOSED** by X |",
    "| D901 | a thing | **[C, F → 7.3; sorted 2026-09-28]** 2026-09-28 | **7.3** |",
    "## Closed", "| # | Finding | Closed | Reason |", "|---|---|---|---|",
    "| C906 | a thing | 2026-09-28 | **FIXED** |",
])


def test_the_planted_rows_are_found():
    """The control: a finished row after a tag, a bare one, and one in
    Scheduled are found; a tagged open row is left alone; and a missing
    bucket, a B that blocks nothing and an UNKNOWN with no measurement are
    each named. A Closed row is never examined."""
    assert done_rows_in_live_sections(PLANTED) == ["C900", "C901", "D900"]
    assert bucket_problems(PLANTED) == [
        "C901: no bucket", "C903: no bucket", "C904: B names nothing it blocks",
        "C905: UNKNOWN names no measurement"]
    # Stage work in an open section is named; Stage 9 (the deferral stage)
    # and a stage-placed row already in Scheduled are left alone.
    assert stage_work_in_open_sections(PLANTED) == ["C907", "C909", "C910"]


#: The Count section's newest statement: its first bold line, "**<n> open at <when>, COUNTED
#: from the rows (A <a>, B <b>, UNKNOWN <u>, C <c>; …".
COUNT_LINE = re.compile(r"^\*\*(\d+) open at [^*]*?\(A (\d+), B (\d+), UNKNOWN (\d+), C (\d+);",
                        re.M)


def counted(text):
    """``{"open", "A", "B", "UNKNOWN", "C"}`` of the live rows, one per id, by their tag."""
    seen, out = set(), {"open": 0, "A": 0, "B": 0, "UNKNOWN": 0, "C": 0}
    for rid, cells in live_rows(text):
        if rid in seen:
            continue
        seen.add(rid)
        m = TAG.match(cells[2] if len(cells) > 2 else "")
        out["open"] += 1
        if m:
            out[m.group(1)] += 1
    return out


def stated(text):
    """The Count section's newest totals, the same keys, or None when it states none."""
    section = text.split("\n## Count", 1)[1] if "\n## Count" in text else ""
    m = COUNT_LINE.search(section)
    if not m:
        return None
    return dict(zip(("open", "A", "B", "UNKNOWN", "C"), (int(g) for g in m.groups())))


def test_the_count_line_states_the_rows():
    """C1755: the Count line is the one statement of what is open (CLAUDE.md), written by
    hand; its newest totals are the rows', counted as `live_rows` reads them. A commit that
    moves a row writes the count it leaves (two rows filed in Closed while open went
    uncounted for a session, 2026-12-24)."""
    text = open(REGISTER, encoding="utf-8").read()
    rows = counted(text)
    assert rows["open"] > 500, f"the scan saw {rows['open']} open rows: too few to be the register"
    said = stated(text)
    assert said is not None, "the Count section states no total in its newest line's shape"
    assert said == rows, f"the Count line says {said}; the rows hold {rows}"


def test_a_row_the_count_line_leaves_out_is_found():
    """The control: one open row more than its line states, and one bucket moved, are each
    a difference; the line restated is none."""
    line = "**3 open at 2026-12-24 12:00 UTC, COUNTED from the rows (A 0, B 1, UNKNOWN 1, C 1; x):**"
    planted = "\n".join([
        "## C. Tooling", "| # | Finding | Status | Where |", "|---|---|---|---|",
        "| C1 | a thing | **[B: blocks 7.4; sorted 2026-12-24]** build | here |",
        "| C2 | a thing | **[UNKNOWN: one read; sorted 2026-12-24]** measure | here |",
        "| C3 | a thing | **[C, F; sorted 2026-12-24]** later | here |",
        "| C4 | a thing | **[C, F; sorted 2026-12-24]** later | here |",
        "## Count", "", line, "",
        "## Closed", "| # | Finding | Closed | Reason |", "|---|---|---|---|",
        "| C5 | a thing | 2026-12-24 | **FIXED** |"])
    assert counted(planted) == {"open": 4, "A": 0, "B": 1, "UNKNOWN": 1, "C": 2}
    assert stated(planted) == {"open": 3, "A": 0, "B": 1, "UNKNOWN": 1, "C": 1}
    fixed = planted.replace(line, line.replace("**3 open", "**4 open").replace("C 1;", "C 2;"))
    assert stated(fixed) == counted(fixed)
    moved = fixed.replace("| C4 | a thing | **[C, F;", "| C4 | a thing | **[A: wrong now;")
    assert stated(moved) != counted(moved)


#: A closed row says it closed, in the words a close is written in, opening a sentence of its
#: status or reason ("Fixed 2026-12-25 …", "**Overtaken …", "; duplicate of …", "Answered."),
#: or in a bold lead of two words and "closed" or "fixed" ("**Measured and closed …"), or its
#: status is the close's date alone (the older rows' shape).
CLOSE_WORDS = (r"(closed|fixed|done|merged|duplicate|withdrawn|superseded|resolved|overtaken|"
               r"answered|measured|recorded|built|decided|repaired|moot|parked|settled|"
               r"corrected|not seen|retired|by design|already done|read clean|"
               r"no longer measured|not a defect|kept as built|re-run done|stood)")
CLOSE_LEAD = re.compile(r"(?:^|\*\*|\.\s|:\s|;\s)\**" + CLOSE_WORDS + r"\b"
                        r"|\*\*(?:[\w-]+ ){1,2}(?:closed|fixed)\b", re.I)
BUCKET_LEAD = re.compile(r"^\*\*\[[^\]]*\]\*\*\s*")


def open_rows_under_closed(text):
    """C4667: the ids of rows under Closed whose status and reason say no close. An open row
    is its bucket and the proposed fix, its last cell the location; C4665 sat so under Closed
    for four hours, each count leaving it out. The bucket tag is read past (an open row's
    tag says "sorted"); a status that opens a sentence with a closing word reads as closed
    (110 of 1,068 open rows did on 2026-12-25, mostly "Measured …:" notes), so the check finds
    a misplaced open row unless its status says so, never a closed row read as open."""
    out = []
    for sec, rid, cells in rows_by_section(text):
        if not sec.startswith("## Closed"):
            continue
        status = BUCKET_LEAD.sub("", cells[2]) if len(cells) > 2 else ""
        if re.match(r"\s*20\d\d-\d\d-\d\d\b", status):
            continue
        if not any(CLOSE_LEAD.search(c) for c in [status] + cells[3:]):
            out.append(rid)
    return out


def test_no_open_row_sits_under_closed():
    text = _real()
    closed = [r for r in rows_by_section(text) if r[0].startswith("## Closed")]
    assert len(closed) > 3000, f"the scan saw {len(closed)} closed rows: too few to be the register"
    assert open_rows_under_closed(text) == []


def test_an_open_row_filed_under_closed_is_found():
    """The control: C4665's shape (its bucket, the fix it proposes, its location) under
    Closed is named; the close helper's shape, a reason cell, a bold "Measured and closed"
    and a date-only status are each read as closed."""
    planted = "\n".join([
        "## Closed", "| # | Finding | Closed | Reason |", "|---|---|---|---|",
        "| C1 | a page never asks | **[C: the mark is asked elsewhere; sorted 2026-12-25]** the "
        "incident's own row carries its decision's mark where one is folded under it | "
        "`modules/attention.py` |",
        "| C2 | a thing | **[C; sorted 2026-12-20]** the fix. Fixed 2026-12-25: built. | here |",
        "| C3 | a thing | **[C; sorted 2026-12-20]** the fix | Overtaken. |",
        "| C4 | a thing | **[UNKNOWN: a read; sorted 2026-12-20]** **Measured and closed "
        "2026-12-21:** read. | here |",
        "| C5 | a thing | 2026-09-28 | the reason |",
        "| C6 | a thing | **[B: blocks 7.4; sorted 2026-12-20]** build it | `routes/x.py` |"])
    assert open_rows_under_closed(planted) == ["C1", "C6"]


#: C1292 (the operator, 2026-10-18: Lab 7's practice 4, a walked defect gets a survey of its
#: shape): a row found by walking the path for real carries this marker in its finding, written
#: when it is recorded (never matched from prose), and moves to Closed only with a `Survey:`
#: naming the population surveyed and what it found.
WALKED = "*[walked]*"


def walked_rows_closed_without_a_survey(text):
    """Each closed row carrying `WALKED` whose cells name no `Survey:`."""
    return [rid for sec, rid, cells in rows_by_section(text)
            if sec.startswith("## Closed") and WALKED in " ".join(cells)
            and "Survey:" not in " ".join(cells)]


def test_c1292_a_walked_row_closes_only_with_its_survey():
    assert walked_rows_closed_without_a_survey(_real()) == []


def test_c1292_a_walked_row_closed_without_a_survey_is_found():
    """The planted rows: a walked row closed without a survey is named; one with its survey,
    and an unmarked row that only says it was walked in prose, are not."""
    planted = "\n".join([
        "## Closed", "| # | Finding | Closed | Reason |", "|---|---|---|---|",
        "| C1 | *[walked]* a page draws stale | 2026-12-30 | Fixed: built. |",
        "| C2 | *[walked]* a page draws stale | 2026-12-30 | Fixed. Survey: every v2 page's "
        "panels (41): 2 more, registered as C3 and C4. |",
        "| C5 | a page draws stale, found walking it | 2026-12-30 | Fixed. |"])
    assert walked_rows_closed_without_a_survey(planted) == ["C1"]
