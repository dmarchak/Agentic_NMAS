# Handoff: the register's findings worked through (2026-12-31)

## The session from 2026-12-30 10:32 UTC to 2026-12-31 09:30 UTC: read this first

- **CRITICAL (one row, read on the host at 08:05 UTC, Default's kept page):** the emergency
  access backup is out of date. It is past its 2026-12-22 22:27 UTC deadline and names
  eleven devices rotated since the last export (r1, r2, r3, r4, r6, r7, r8, s1, s2, s4 and
  s5). It clears when a verified person downloads a new export (Settings › Credentials), so
  it is the operator's.

  Three warnings sit beside it:
  - no stored fleet snapshot can be re-applied (since 2026-12-21);
  - unclassified alerts on s1 (4) and s2 (20), which Known noise… clears (OPERATOR.md,
    known-noise).
- **Scheduled jobs (read 08:06 UTC):** mutation-nightly #127 failed, already in the register
  (C4679). coverage-nightly #94 passed.
- **The release the host runs:** 60097da00, deployed 07:57 UTC with smoke OK. GitHub's CI
  passed on that exact sha (#3099). It carries the night's eight commits, from 246ccb56b to
  60097da00, the day's report lists each one. #3098 (b49366b) was red on a ci/ branch and
  never reached main; the range that followed fixes it, and #3099 is green.
- **Not yet on main: be5ccaea7 (y32, below), this handoff, and 2bbb7a45f.**
  - be5ccaea7's pre-gate passed, but GitHub's CI went red on one test (#3101, and #3102 on
    the handoff). `test_deploy_layer_provenance` still asserted "1 line(s)". The pre-gate
    runs only the tests its changed files select, and that file was not among them.
  - 2bbb7a45f corrects the test (pre-gate passed). Its CI was running on ci/y33 at the
    handoff.
  - Next session: on a green ci/y33, fast-forward main to 2bbb7a45f and deploy (deploys
    are refused from 08:30 to 10:30 UTC). On a red one, fix forward first.
- **This session's rows:**
  - closed by code, among them C978, C3650, C1809, C4296, C1711, C2827, C3760, C1447,
    C2334, C4082, C3754, C4568, C376, C7, C2802, C250, C328, C1209, C4722, C58, C3429,
    C3548, C41, C3526, C828, C451, C900, C1475, C1296, C2356, C4723, C2341, C3730, C3689,
    C4535 and C4605;
  - C334 and C339 closed as overtaken;
  - C901 (the operator's W1 copy notes) is now mostly done. be5ccaea7 makes every count on
    a v2 page agree with its noun ("1 line", "3 lines") and removes "Mode B" from what a
    person reads. Left in the row: the scheduled rotation's actor, the double placeholder
    (C4724) and the notes that still need measuring on the page;
  - found and fixed the same night: C4723 (a refused first-boot reveal drew Flask's config,
    its secret key among it).
- **C4724, found tonight and left open on purpose.** The masker leaves a value that begins
  with "<" in clear and masks the type digit before it. That is where the double placeholder
  W1 saw ("secret <redacted:user_password> <value>") comes from.
  - A fix was written and measured. It broke three tests holding that a `<…>` mention is
    never a value (C743, C2085), against CLAUDE.md's "allowing by resemblance is not" safe.
    It was not committed.
  - The patch is kept at ~/Documents/nmas-reports/c4724-parked-20261231.patch, outside the
    repository.
  - Its one measurement was taken on the host through nmas-config-read, as counts only. The
    12 held goldens have 46 credential lines, and none has a value that begins with "<".
    So the row is sorted C. What is seen is a guard's form drawn as a double placeholder.
    The choice between C743's premise and masking by resemblance is in the row.
- **C3280, measured on the host after this deploy's restart:** every restart reads the logs
  buffer's whole window again. That is 24 hours of lines and heartbeats and 30 days of
  changes, on each network. Loki's own query log, read by a bounded tail, puts the cost of
  the 7 minutes after the restart at 10,352 queries and 229 s of Loki time. A quiet
  7 minutes before it was 1,591 queries and 17 s. The seven-day queries run at the start and
  again about four minutes later; their caller is still to be named.
- **The register:** 823 open (A 5, B 159, UNKNOWN 85, C 574), down from 889 at the last
  handoff.
- **Waiting on the operator** (docs/handoff/OPERATOR.md). New this session:
  - c4723-flask-secret-key: rotate the app's secret key? Recommended: (b), leave it.
  - c4722-pregate-leftovers: may three stopped pre-gates' /tmp folders be removed?
    Recommended: (a), yes.

  The older entries are unchanged.
- **Also for the operator:** ~/Documents/nmas-reports/confirms-the-operator-presses-
  20261230T1754Z.md, the 48 findings that end in a confirm only the operator can press, most
  closing first.
- **Next, without the operator:**
  1. land be5ccaea7 and this commit (verdict, ci/, main, deploy);
  2. C3280: resume the backfill from what the buffer held, and name the seven-day sender;
  3. the C901 notes that need a measurement on the page;
  4. then the workable rows as before.
- **The session resumes by itself:** the daily job at 03:33 Denver (93ebccb0), and a
  background wait started at this handoff that ends at 10:32 UTC.
- **Left running, not started by this session:** a headless Firefox (pid 3705490) and the
  folder /tmp/nmas-control-4o7rma6i (C2381).

The sessions before this one: docs/handoff/2026-12-30.md.
