# Handoff: the register's findings worked through (2026-12-27)

## The session from 2026-12-26 10:32 UTC to 2026-12-27 09:30 UTC: read this first

- **CRITICAL (one row, read on the host at 08:46 UTC, unchanged since 2026-12-22):** the
  emergency access backup is out of date. r8, s1 and s5 rotated since the last export
  (2026-11-28 03:44 UTC), and it passed its 2026-12-22 22:27 UTC deadline. It clears when a
  person downloads a new export (Settings › Credentials). That needs a verified sign-in, so it
  is the operator's. The warnings are the s1 and s2 recurrence rows (6 and 31 unclassified
  alerts in 24 hours, s2's up from 14) and the vIOS switches' known noise (C534).
- **The release the host runs:** 981ba1ca (b130, deployed 08:20 UTC, SMOKE OK), the night's
  last deploy before the no-change window (08:30 to 10:30 UTC).
- **First thing next session, after 10:30 UTC:** check GitHub's CI
  (`scripts/nmas-ci-log runs --limit 4`), then deploy origin's head with
  `nmas-deploy --wait`. b131 (65ee4447) and b132 (1147fdb3) were gated and pushed inside the window, so
  they are not deployed. Both change tests only. If a CI run is red, fix it forward first.
- **The register:** 993 open (A 5, B 170, UNKNOWN 89, C 729) at the 08:43 count, down from
  1,031 at the last handoff (2026-12-26 07:52 UTC). Batches b93 to b132 were each gated with
  their targeted tests and a control per fix, and every mutant was killed. The day's report
  (~/Documents/nmas-reports/20261224T1032Z-findings-after-backup.md, "After the backup window
  (2026-12-26)") lists each batch, what it closed, and the rows looked at and left, with why.
- **This session's last batches:**
  - b123: C4672.
  - b124: C1280, C1080, C921 and C1695 closed; C338 and C1768 narrowed.
  - b125 and b126: C1768 closed. History now reaches every store's older rows, and no store
    is read by count only.
  - b127: C1880. Devices says an unread NetBox inventory is unread, and the first read
    announces itself.
  - b128: C849 fixed, and C2746 and C3555 decided, each logged in STANDING_APPROVAL_LOG.
  - b129: C2531.
  - b130 to b132: C2363 narrowed. Seven presence-only tests were converted; 964 remain listed.
- **What is left is mostly not the agent's to work.** Most remaining rows wait on one of
  these:
  - the Lab 9 kit, or a measurement on a device or the host that needs a first event (a webhook
    send, a heal of an adjacency, a physical PoE port);
  - the operator's words (protected guards, CLAUDE.md lines, C4104's colour);
  - a mockup or a design question;
  - effort M work already analysed (C4645, C3439, C450).

  The one open stream that can be worked without the operator is C2363 (B): 964 tests still
  listed, each to be converted to press its control or read its state, a few per gate.
- **Waiting on the operator:** each is an entry in docs/handoff/OPERATOR.md, unchanged this
  session:
  - the break-glass export and the fleet snapshot;
  - ci-log-token, which expires 2026-12-30, so a new one is needed before then;
  - the CLAUDE.md lines and protected-guard changes listed there.
- **Scheduled jobs:** mutation-nightly #126 failed and already has its register row;
  coverage-nightly #90 passed (scripts/nmas-scheduled-failures at 09:0x UTC, nothing new
  written).
- **The session resumes by itself:** a daily job inside the session at 03:33 Denver
  (93ebccb0, armed), and a background wait started at this handoff that ends at 10:32 UTC
  (03:32 Denver).
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the
  agent has no sign-in). The evidence is the routes' tests, the browser tests in the gate,
  the controls and each deploy's smoke check.
- **Left running, not started by this session:** a headless Firefox (pid 3705490) and the
  folder /tmp/nmas-control-4o7rma6i. Neither is removed by name (C2381).
- **Next:**
  1. After 10:30 UTC, check CI and deploy origin's head (b131 and b132).
  2. Keep closing workable rows in batches, as the operator asked (2026-12-23). The rows
     looked at and left this session are listed in the report. C2363's conversions are the
     steady stream.

The sessions before this one: docs/handoff/2026-12-26.md.
