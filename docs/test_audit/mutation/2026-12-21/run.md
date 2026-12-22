# Tool (b), mutation per test: its first run on a real function (2026-12-21)

Step (1) of the operator's decision of 2026-11-03 (docs/TEST_AUDIT.md, "measured on one module,
then (3) narrowed"): one function of the decided target, run whole, to measure what a run costs.
Suspects only: nothing here says whether a finding is real; the independent reviewer classifies.

## The inputs

- **The reach map:** coverage nightly #85's `coverage-drilldown` (run 50787970559, commit
  3223d6d8, 2026-12-21 11:12 UTC), read by `--reach`, `--commit 3223d6d8`. None of the three
  target functions is stale against it.
- **The mutants:** mutmut 3.8.0's, made by `--generate` for the three target functions and the
  canaries: 575 in all (`mask_typed` 53, `mark_replies` 345, `transfer` 163, beside the
  canaries').
- **The times (`--times`):** the three functions' 1,291 covering tests run once, in one pytest
  (`-n 4`, `--junitxml`) on the laptop: all passed in 117 s; per test 0.283 s mean, 0.046 s
  median, 0.55 s at the 90th percentile, 44.4 s at most. `times.tsv` holds each test's seconds
  (the JUnit file itself is not kept: its header names the machine).

## The estimates, before and after the times (`--estimate`, nothing run)

| Function | Mutants | Covering tests | At 1.31 s a test (s) | With the times (s) |
|---|---|---|---|---|
| `modules/ai/gateway.py::mask_typed` | 53 | 1,005 | 72,476 | 19,654 |
| `modules/sdn/detect.py::mark_replies` | 345 | 203 | 92,694 | 18,295 |
| `modules/sdn/detect.py::transfer` | 163 | 152 | 33,053 | 1,039 |
| all three, serial | | | 198,223 (55.1 h) | 38,987 (10.8 h) |

## The run: `modules/sdn/detect.py::transfer`

```
scripts/nmas-test-audit-mutation --reach <coverage-drilldown> --commit 3223d6d8 \
    --mutants <the generated mutants> --times <the timing run's JUnit> \
    --functions modules/sdn/detect.py::transfer --jobs 2 --out transfer.tsv
```

`transfer.tsv` is its whole output. In short:

- **The canaries held:** `in_process` (8 mutants, all killed), `in_child` (3, all killed),
  `untested` (3, all survived).
- **The mutants:** 116 of 163 killed, 47 survived, none timed out.
- **The tests:** 151 of 152 kill some; one kills none,
  `tests/test_sdn_detect.py::TestFlood::test_a_flood_is_never_its_own_baseline` (it fails when
  the function's body raises, so it reaches it, and no mutant changed its outcome).
- **The measurement docs/TEST_AUDIT.md asked for:** 182 pytest runs, 25,155 test executions,
  1,815 s of wall: 6.02 s of start-up a run and 0.030 s in-process a test execution.

## What the measurement says about the rest

- **The estimate's start-up is low:** it assumes 1.2 s a run; the run measured 6.02 s. Its
  per-test figure from `--times` is high, since a test alone carries its file's fixtures:
  0.030 s a test execution in a run against the timing run's 0.283 s mean.
- **The jobs do not divide one function:** `--jobs` shares out whole functions, so this run
  was serial whatever `--jobs` said (C4611; the estimate's "divide by --jobs" holds only
  across functions).
- **At the measured rates,** `mark_replies` is about 347 runs x (6.0 + 203 x 0.03) s, about
  70 minutes, and `mask_typed` about 55 x (6.0 + 1,005 x 0.03) s, about 33 minutes; with
  `--jobs 2` the two run side by side, about 70 minutes of wall.

## The second run: `mark_replies` and `mask_typed`, stopped by its bound

- **What ran:** the same command with `--functions modules/sdn/detect.py::mark_replies
  modules/ai/gateway.py::mask_typed --jobs 2`, under `timeout 7200` (about 1.7 times the
  forecast 70 minutes), from 2026-12-21 ~23:35 UTC. The bound fired at 2026-12-22 ~01:35 UTC with
  neither function finished, so the tool wrote no table (it writes once, at the end) and
  nothing of the run is kept.
- **What was measured instead,** by sampling the tool's pytest children for a minute at
  2026-12-22 ~01:29 UTC: a `mark_replies` run (203 tests) was still going at 57 s, against the forecast
  6.0 + 203 x 0.03 = 12 s; a `mask_typed` run (906 tests) was still going at 2 min 32 s,
  against 6.0 + 906 x 0.03 = 33 s. Both are at least 4.6 times the forecast.
- **So the rate does not carry from one function to another:** 0.030 s a test execution was
  `transfer`'s tests, the SDN detection unit tests; `mask_typed`'s tests include page and
  manual tests whose fixtures cost far more. A forecast for a function needs a rate measured
  on that function's own tests (C4611). At the sampled rates `mark_replies` is at least 347 x
  57 s, about 5.5 hours, and `mask_typed` at least 55 x 152 s, about 2.3 hours.
- **Not run again tonight:** a run of 5.5 hours or more holds the test lock every gate needs.
