# The existing-test audit (workstream TA)

**The operator's direction, 2026-11-03 ~07:5x UTC.** Goal: an honest count of tests that do not
fulfil their purpose. The agent builds the mechanical part. A reviewer outside the agent's
context classifies the results, and nothing is fixed until then. The workstream runs alongside
Phase 8, not after it (PHASE8_PLAN 0.3).

## The tools

Each tool is committed, and each run's raw output is committed beside it under
`docs/test_audit/<tool>/<UTC date>/`. A tool counts only once its canary has passed (below).

| Tool | What it lists | How |
|---|---|---|
| **(a) Deletion** | every test that still passes with the product functions it covers stubbed out | for each test, the functions its run executes (the coverage nightly's per-test contexts, `scripts/nmas_mutation.py`'s `load_reach`); each replaced by a stub raising `NotImplementedError`, in a throwaway worktree; the test run alone |
| **(b) Mutation, per test** | each test that kills zero mutants of the code it covers, with every test's kills | mutmut 3.8.0's mutants, one at a time, each run once against all the tests the map says cover its function, every failure recorded, so each mutant's killing tests are all named (`scripts/nmas-test-audit-mutation`). **Full** on deploy, credentials and secrets, drift, Needs attention, SDN detect and respond, egress, and every Phase 8 module (`modules/ai/`, `modules/sdn/`); **sampled** elsewhere (a recorded seed, a stated share) |
| **(c) Static patterns** | tautologies, assertion-free tests, mocks of the module under test, swallowed exceptions, status-only asserts | parsing each test file (`ast`), never matching text |
| **(d) Dead** | always skipped or xfail, uncollected, shadowed names | pytest's own collection (`--collect-only`) against the parsed definitions; a skip read from its decorator or call |
| **(e) Fakes** | each fake whose answers differ from a recording of the real service it stands for | each fake (`tests/*fake*`, the classes and functions tests use in place of a client) asked the recording's requests, its answers compared field by field |

## The canary, first

A throwaway branch, never pushed, plants at least one known-bad test of each shape the tools
look for, at least 8 in all:
- a tautology (`assert x == x`);
- an assertion-free test;
- a test mocking the module it tests;
- a swallowed exception (`try: … except Exception: pass`);
- a status-only assertion;
- an always-skipped test;
- a shadowed name (two functions of one name);
- a test that passes with its product function stubbed;
- a test that kills no mutant of its function;
- a fake diverging from its recording.

**Every tool must flag its own plants before its results count.** The canary's result (each
plant, the tool that should flag it, flagged or missed) is reported first and committed with
the tool. A tool that misses a plant is fixed before its results are read.

## Suspects named before any tool runs

- **40 tests coupled to one recording's label** (the operator, 2026-11-03, from C2313): the
  Lab 8 walk's floods (walk-flood-1 and walk-flood-2), recorded as "flood", were the fixture of
  40 tests across six files. When the label's meaning changed (one large-packet sender
  watched, option (i)), all 40 failed together:
  - tests/test_sdn_source_from_topology.py (11);
  - tests/test_sdn_auto_confirm_refused.py (8);
  - tests/test_sdn_incidents.py (7);
  - tests/test_sdn_auto_preview_failed.py (5);
  - tests/test_sdn_auto_inferred_source.py (5);
  - tests/test_sdn_classify_walk_cases.py (4).

  Each test's own id is in C2313's commit, under its `Test-Weakened:` trailer. The question for
  the reviewer is how many of them test a flood's handling at all, rather than borrowing a
  flood as a fixture.

## The output

No classification and no fixes:
- **one table per tool:** test id, module, what it shows;
- **a combined suspects list:** each test any tool flagged, and which tools;
- **the total test count** (pytest's collection), so each count has its denominator.

## What it costs, measured before each run

- **(c), (d), (e):** minutes.
- **(a):** one run a test with its functions stubbed. On about 20,000 tests, at a measured
  seconds each, hours. It is sharded and reported on its first shard's measured time.
- **(b), full on the named modules:** thousands of functions. The last weekly run (#67) needed
  about 2 hours for 30 functions and 1,806 mutants. Its estimate is measured on a first module
  and stated before the rest runs. The weekly run has not completed a measurement since 10-25
  (C1651), so its clean run is fixed first.

## Where it stands (2026-11-03 ~13:0x UTC)

- **Built, canaried and run:**
  - **(a) deletion:** 9 of 9 plants, 325 listed of 11,493 in scope;
  - **(c) static:** 8 of 8 plants, 1,376 tests;
  - **(d) dead:** 9 of 9 plants, 4 tests;
  - **(e) fakes:** 5 of 5 plants, 198 differing fields across 6 fakes.

  Each one's outputs are under `docs/test_audit/<tool>/2026-11-03/`.
- **The combined suspects list:** 1,730 of 21,154 tests, in
  `docs/test_audit/suspects/2026-11-03/`.
- **(b), first run on a real function (2026-12-21, step (1) of the decision below):**
  `detect.transfer` against coverage nightly #85's map, canaries held, 116 of 163 mutants
  killed, one of its 152 tests killing none; the measured cost, 6.02 s of start-up a run and
  0.030 s a test execution, puts `mark_replies` and `mask_typed` at about 70 minutes of wall
  together. The record: `docs/test_audit/mutation/2026-12-21/run.md`.
- **(b), mutation with per-test kills: built and canaried (2026-11-04 ~10:0x UTC).**
  - **The tool:** `scripts/nmas-test-audit-mutation`, the operator's option (1) below:
    - mutmut 3.8.0's mutants, made once by `--generate` and committed to a file;
    - the weekly run's canaries first, a must-die canary and a null canary;
    - per function: a baseline, a reach check (the body raising) and each mutant;
    - each in one pytest run holding all the covering tests, every failure recorded;
    - tool (a)'s throwaway copies, each module restored and compared byte for byte.
  - **Its canary:** `docs/test_audit/mutation/2026-11-04/canary.md`. All 6 tests of the
    canary function have their exact kill sets. The planted weak test is the only one listed.
  - **The narrowed first target cannot be estimated from run #36's map:**
    - `detect.mark_replies` and `gateway.mask_typed` have moved since that map was made;
    - `detect.transfer` is not in that map at all;
    - `--estimate` leaves all three out, as stale or missing.

    It needs a coverage nightly made after their last change. The arithmetic, with the
    staleness set aside, is in the canary's record.
  - **What the weekly run gives:** the mutation workflow ran green on Phase 8 functions
    (run #69: both canaries held, 217 of 273 killed on 5 functions, C2354).
  - **What (b) needs beyond it:** mutmut stops a mutant at its first failing test, so its
    results name no test's own kills. (b) needs every covered test run alone against each
    mutant of the functions it covers.
  - **Its cost, sized 2026-11-03 ~13:2x UTC, before it is built:**
    - **The inputs:** the coverage nightly #36's per-test reach; #69's 273
      mutants over 5 functions, about 55 a function; and tool (a)'s 1.31 s of wall per test
      run alone.
    - **`modules/ai/`:** 543 functions, 530 reached, 86,611 function and test pairs; about
      4.7 million test runs, about 1,721 h serial.
    - **`modules/sdn/`:** 449 functions, 444 reached, 58,461 pairs; about 3.2 million runs,
      about 1,162 h.
  - **As specified, it is not runnable** (about 2,900 h for the two Phase 8 modules alone,
    before the other full-scope areas). One pytest run per mutant holding all its covering
    tests, every failure recorded (`--continue-on-collection-errors`, no `-x`), saves the
    start-up per test, but still pays each test's own time.
  - **The measurement it needs:** a covering test's in-process time, read from one module's
    run.
  - **Decided by the operator, 2026-11-03:** "option (1) measured on one module, then (3)
    narrowed to the combined suspects and the weakest functions".
    1. **Measure:** one run per mutant, holding all its covering tests, every failure recorded,
       on one module.
    2. **Then run, narrowed to:** the functions the combined suspects list's tests cover, and the
       weakest functions by mutation score (C2354: `detect.mark_replies`, `detect.transfer`,
       `gateway.mask_typed` first).

## The independent review

A snapshot of the repository at a named commit is made for the reviewer
(`~/Documents/nmas-reports/snapshots/<sha>/`, by `git archive`, no history). The audit's
committed outputs are under `docs/test_audit/`.
