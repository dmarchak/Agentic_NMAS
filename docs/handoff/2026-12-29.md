# Handoff: the register's findings worked through (2026-12-29)

## The session from 2026-12-28 10:32 UTC to 2026-12-29 09:30 UTC: read this first

- **CRITICAL (two rows, read on the host at 08:27 UTC):**
  - **New at 08:21:50 UTC: "Critical syslog received" on s1 and s2,** one incident. Read
    from Loki on the host (read-only, counts only): since 08:00 UTC, s2 sent one line at
    severity 0 to 2, `%LINK-2-INTVULN` on GigabitEthernet0/2, and s1 none. That is C534's
    known vIOS noise, as on 2026-12-28. It stops opening incidents once a person presses
    Known noise… on one of them (OPERATOR.md, known-noise).
  - **The emergency access backup is out of date.** It passed its 2026-12-22 22:27 UTC
    deadline and now names eleven devices that rotated since the last export (2026-11-28
    03:44 UTC): r1, r2, r3, r4, r6, r7, r8, s1, s2, s4 and s5. It clears when a person
    downloads a new export (Settings › Credentials). That needs a verified sign-in, so it
    is the operator's.

  Two warnings sit beside them, both recurrences of the same unclassified alerts: s2, 22
  since 2026-12-28 08:32 UTC, and s1, 7 since 2026-12-28 08:45 UTC. The same Known noise…
  press clears them.
- **Scheduled jobs (read 08:27 UTC):** mutation-nightly #127 and coverage-nightly #92
  failed, both already in the register (C4679, a duplicate of C2551; C4680, closed).
- **The release the host runs:** fb32a28f, deployed 08:24 UTC with smoke OK. Its CI run
  (#3056) was still running at the handoff. GitHub's CI is green through #3055 (335b5a70).
  Nothing gated is left undeployed.
- **This session, every commit gated, pushed and deployed with smoke OK** (the day's report
  has each one):
  - the CI-log token answered again at 17:56 UTC, once the operator renewed it;
  - C2363's 725 presence-only tests converted (aa6d7a3b);
  - C2175's alert-rule generator (226abc86), and C2513's calls-home switch with its host
    step at the operator's word (7d6e9f62);
  - the board comparisons C1302, C1999, C2583, C2858, C2941, C2947 and C2952, and the
    faults those shots showed, each closed;
  - C2728 narrowed twice: `mercury app check` runs an app's tests and every mutant in the
    container harness. `reconcile` is left, because the harness has no Ryu or Open vSwitch
    to run it against;
  - C2459: the fast checks judge the index exactly as staged, as the gate does;
  - three reds on GitHub's CI, each fixed forward the same hour: C4681 (#3040), C4710
    (#3051) and C4712 (#3054).
- **The register:** 981 open (A 5, B 166, UNKNOWN 89, C 721), down from 994.
- **What is left is not the agent's to work alone.** This session's surveys and rechecks
  covered every open A, B and UNKNOWN row, and the C rows the 2026-12-28 survey had judged.
  Each remaining row waits on one of these:
  - the operator, or a person's confirm;
  - the Lab 9 kit or a sitting;
  - a paid AI run;
  - an event or a recurrence on the lab;
  - a protected guard's wording;
  - the irreversible tier's hand check;
  - a design not yet written.

  The rows judged and left, each with its reason, are in the day's report
  (~/Documents/nmas-reports/20261224T1032Z-findings-after-backup.md).
- **Waiting on the operator** (docs/handoff/OPERATOR.md, unchanged this session): C2363's
  remainder, the break-glass export, known noise, and the CLAUDE.md lines and
  protected-guard changes already listed there.
- **The session resumes by itself:** the daily job inside the session at 03:33 Denver
  (93ebccb0), and a background wait started at this handoff that ends at 10:32 UTC.
- **Left running, not started by this session:** a headless Firefox (pid 3705490) and the
  folder /tmp/nmas-control-4o7rma6i (C2381).

The sessions before this one: docs/handoff/2026-12-28.md.
