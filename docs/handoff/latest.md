# Handoff: the register's findings worked through (2026-12-25)

## The session from 2026-12-24 10:32 UTC to 2026-12-25 09:30 UTC: read this first

- **CRITICAL (one row, read on the host at 08:38 UTC):** the emergency access backup is out
  of date. r8, s1 and s5 rotated since the last export (2026-11-28 03:44 UTC), and it passed
  its 2026-12-22 22:27 UTC deadline. It clears when a person downloads a new export
  (Settings › Credentials). That needs a verified sign-in, so it is the operator's.
  The warnings: the s1 and s2 recurrence rows (3 and 14 unclassified alerts in 24 hours),
  the vIOS switches' known noise (C534), which clears with known-noise.
- **First thing next session, after 10:30 UTC: deploy origin's head** with
  `nmas-deploy --wait`. Two batches were gated and pushed inside the no-change window (08:30
  to 10:30 UTC), which refuses deploys: batch 53 (30166efb) and batch 54 (its sha is in the
  day's report). Check GitHub's CI on the head first: #2934 passed on bd3e7f5b, the release
  the host runs (deployed 08:03 UTC, SMOKE OK); #2935 was running on 30166efb.
- **The register:** 1,155 open (A 5, B 171, UNKNOWN 93, C 886) at the 08:22 count, down from
  1,373 at the session's start. Every batch was gated with its targeted tests and a control
  per fix, each mutant killed; the day's report lists each batch, what it closed and the rows
  looked at and left, with why.
- **Batch 53 (30166efb, pushed, not deployed):** C1283's last parts (a deploy that did not
  verify and rolled nothing back says so; the program's hash; the preview's verify note and
  each dangerous line's prior authorisations).
- **Batch 54 (gated from 08:40 UTC; pushed, not deployed, if its gate passed):** C1860 (the
  not applicable switch's reason box comes with its confirm), C1794 (a syslog line's device
  time with its measured skew), C1820 (a deploy restoring a lost line names the departure).
  If its gate refused, read `.git/nmas-gate-suite-<shard>.out` and fix forward first.
- **Next rows, already read:** C1467 (a pending ZTP device's 15-minute stop alarm counts from
  its Create, not its boot; the reader and the page each judge the rule, so the fix makes the
  page read the reader's judgement and counts from when the device first asked, Kea's lease
  time or the responder's first request, saying "waiting for it to boot and ask" before
  then); C1961 (a paired deploy's Save step shows done while the save is held: the
  stepper reads the hold's progress notes, so the held save needs its own note).
- **Waiting on the operator:** each an entry in docs/handoff/OPERATOR.md, unchanged this
  session (the break-glass export and the fleet snapshot; ci-log-token, which expires
  2026-12-30; the CLAUDE.md lines and protected-guard changes listed there).
- **The session resumes by itself:** a daily job inside the session at 03:33 Denver, and a
  background wait started at this handoff that ends at 10:32 UTC (03:32 Denver).
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the
  agent has no sign-in). The evidence is the routes' tests, the browser tests in the gate,
  the controls and each deploy's smoke check.
- **Next:**
  1. Deploy origin's head after 10:30 UTC (batches 53 and 54).
  2. Keep closing the register's workable rows in batches, as the operator asked
     (2026-12-23), starting with C1467.

The sessions before this one: docs/handoff/2026-12-24.md.
