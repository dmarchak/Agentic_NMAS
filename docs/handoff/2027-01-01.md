# Handoff: the register's findings worked through (2027-01-01)

## The session from 2027-01-01 05:22 UTC to 09:30 UTC: read this first

- **RED CI, fix forward first:** ci/y60's run #3118 (244f1319a) failed one test, job g:
  `tests/test_handoff_is_short.py::test_the_handoff_is_one_short_session_and_names_the_one_before`.
  The end commit's handoff was 1533 words in two session parts. **The fix is in the working
  tree, uncommitted:** this file, one session's part, and the older parts moved to
  docs/handoff/2026-12-31.md (new). It could not be committed at the stop, because pre-gate
  y61 held the test lock. Nothing red reached main: origin/main is still 662c7b4af.
- **CRITICAL (one row, read on the host at about 08:46 UTC):** the emergency access backup is
  out of date, since 2026-12-21 (about 10 days); 11 devices rotated since the last export. A
  verified person's new export clears it; once the queued release is deployed its button opens
  the export (C4736). Three warnings beside it: no stored fleet snapshot can be re-applied;
  unclassified alerts on s1 (8) and s2 (28).
- **The host runs 662c7b4af** (deployed 06:56 UTC, smoke OK; CI green, #3116 and #3117).
- **Committed, not on main:** 662c7b4af..244f1319a, seven commits (C4104; C4735 and C4736
  from the operator's walk with their forward fix; C1521's measurement; C4737's Configuration
  tab rename; C4739's proposed-intent fix and `nmas-config-read --working`; the register
  commit), whose pre-gate y60 passed; then f4b1b2468 C1612 (Add device's review takes the
  uplink from stored LLDP) and 8b2ad8e55 C4738 (one line a recent change, its reason on hover),
  whose pre-gate y61 started at 09:07 UTC (log /tmp/claude-1000/s/453540929607/pregate_y61.log).
- **Resume in this order (after 10:30 UTC):**
  1. Read y61's verdict. Commit the handoff fix on 8b2ad8e55 (docs only; the stage guard
     lists docs/handoff/2026-12-31.md as new). Run tests/test_handoff_is_short.py first.
  2. Pre-gate the fix commit's range from 8b2ad8e55 (a docs-only commit runs the doc set
     alone), push the head to a ci/ branch, and on green check `git merge-base
     --is-ancestor origin/main <head>` and push the head to main.
  3. Before deploying, read the host's plan runs (scratchpad host_plan_runs.py); hold if any
     ran in the last 30 minutes. At 08:00 UTC none had (the newest was 2026-12-01). Deploy
     the head that CI passed.
  4. After the deploy, stage C1521 step E: s1 Gi1/1's `hold_queue` 256 out taken out of intent
     plus the deploy's `remove` id 12d3b7770274 (scratchpad c1521e_rm.json; the running release
     refused that id, since it does not offer hold-queue as removable yet). Add it to the
     staged-confirms file as batch 6 and say it in chat.
- **The operator's confirms, staged:** ~/Documents/nmas-reports/staged-confirms-20270101T0629Z.md
  (batches 1 to 5, each previewed on the host, every step ok). None pressed when read at 08:00
  UTC.
- **The operator's walk (2027-01-01):** points 1 to 3 done (C4737, C4736, C4735); point 4 kept
  as the pattern; point 5 (C4738) half done: the change lines are one line now, and the how
  links: the operator answered "One per card" (07:36 UTC, relayed at 09:28); the CLAUDE.md
  lines in docs/handoff/OPERATOR.md c4738-how-links were approved at 10:00 UTC ("Yes, approve
  it"); the edit and the build follow the deploy.
- **Register:** 798 open (A 5, B 158, UNKNOWN 81, C 554) at 8b2ad8e55.

The sessions before this one: docs/handoff/2026-12-31.md.
