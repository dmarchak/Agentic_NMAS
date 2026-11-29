# A mutation night's carried verdicts (C4355, C4359)

How `scripts/nmas-mutation` and `scripts/nmas_mutation.py` tell a survivor measured tonight
from one carried from an earlier night, since 2026-11-28. The rules are in docs/TESTING.md's
"Mutation testing" section ("A carried verdict is not tonight's"), on the operator's words of
2026-11-29 (OPERATOR.md#mutation-testing-text); this note keeps the narrative and the
measurements behind them.

## What was wrong

Night #121 (2026-11-22) listed 334 "new" open VERDICT survivors, every one of them a survivor
the record already held open. Its budget ended mid-run (`mutmut_exit` 124); its report counts
264 of the planned functions' mutants with a result that night ("Scope: 264 mutant(s) ran
tonight"), every result equal to the record's: so 264 of the 334 were measured that night and
survived again, and 70 were carried from earlier nights. Of console_ztp's 77 listed survivors,
69 fail an existing test applied by hand, so most of them must be among the 70 (mutmut runs the
mutants with the slowest tests last). The report could not tell the two apart, nor which 70
they were. The operator's dispatched #122 listed the same 334.

## What the night does now

- **Where each result was measured.** Each function in the record keeps `measured` (an added
  field: `{commit: {"date", "mutants"}}`). A record from before it names none, and that is
  unknown, never guessed from the function's `since`. report.json's `ran_tonight` names the
  mutants run that night.
- **Tagged to be measured again.** At the plan, an open survivor the record carries in is
  tagged (`tag_changed_tests`) when a test file tonight runs against its function changed
  between its measured commit and tonight's head, or its measurement is unknown, or git cannot
  compare. Its status is never changed. Known debt at its listed text and listed equivalents
  are never tagged (they are not among the mutants a night re-runs: the operator's rule of
  2026-10-14), and a kill is never tagged (only a test made weaker undoes one, which the
  test-weakening check refuses at the commit).
- **Run first.** The tagged survivors, MESSAGE ones excepted (at the run, where the kinds are
  known), run first, in a mutmut run of their own (`first_mutants`): mutmut 3.8.0 orders one
  run's mutants by their tests' measured time, whatever order they are named in (its `_run`
  sorts by `estimated_worst_case_time`). An open survivor whose tests are as they were runs
  with the rest, as before (taking it out of the night's names could empty `patterns.txt`, and
  the workflow would then skip the mutate and report steps and silence the red).
- **Listed apart, still red.** The report lists a survivor not run tonight apart: "carried from
  <commit>, <day>[; its tests changed since (<files>)]; not re-run tonight", never among the
  night's new survivors. It still turns the night red: its last measurement is a survival, and
  one tagged and not reached is not known to be killed (a false red is the safe direction). The
  tag holds while its reason does, so it runs first again the next night.
- **The debt.** `debt add` takes a carried survivor whose verdict stands (a known commit, its
  tests unchanged), never a tagged one.
- **The kinds first (C4359).** The run step writes run.json, the mutants' kinds included,
  before the night's first mutant: #121's budget ended its run before it was written, so its
  report read no kinds and counted every survivor as VERDICT, none as MESSAGE; 87 of its 334
  change only a string's text.

## The first run's cost, measured on #121's logs

Mutant generation took 104.3 to 105.9 s in each of its five mutmut runs (`done in …ms`), so the
extra run costs about 105 s of generation, plus a clean run of the first run's tests and the
forced-fail test (one test, failing at once). mutmut 3.8.0 prints no time for the clean run
unless it fails; its bound is the night's whole selection, which the copy check ran in 341 s on
two workers (1,872 tests, copy-run.log), and mutmut's clean run is one process, so up to about
twice that. So the extra run costs about 105 s plus one more clean run of the first run's part
of the selection: at most about 13 minutes of the 120-minute budget, the bound when the first
run's functions reach every test of the night. It is measured exactly the first night it runs
(the step's time).

The first night after this lands tags about 247 survivors (no record holds `measured` yet), so
that night may run few new mutants; read it from its `ran_tonight`.

Its limit: C4360 (helpers, fixtures and called modules are not compared when tagging).
Tests: tests/test_nmas_mutation.py `TestACarriedVerdictIsNotTonights`.
