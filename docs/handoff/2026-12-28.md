# Handoff: the register's findings worked through (2026-12-28)

## The session from 2026-12-27 10:32 UTC to 2026-12-28 09:30 UTC: read this first

- **CRITICAL (two rows, read on the host at 09:06 UTC):**
  - **The emergency access backup is out of date.** It passed its 2026-12-22 22:27 UTC
    deadline. It now names six devices that rotated since the last export (2026-11-28 03:44
    UTC): r1, r2, r3, r8, s1 and s5. It clears when a person downloads a new export
    (Settings › Credentials). That needs a verified sign-in, so it is the operator's.
  - **New at 09:01:50 UTC: "Critical syslog received" alerting on s2** (an incident). Read
    from Loki on the host (read-only, counts only): s2 sent 3 lines at severity 0 to 2 since
    08:00 UTC, all `%LINK-2-INTVULN` on GigabitEthernet0/2. That is C534's known vIOS noise.
    It stops opening incidents once a person presses Known noise… on one of them, a
    decision the tool cannot take (OPERATOR.md, known-noise).

  Two warnings sit beside them, both recurrences of unclassified alerts: s2, 17 since
  2026-12-27 12:49 UTC, and s1, 3 since 2026-12-27 21:26 UTC.
- **The release the host runs:** 860ee7e1, the last of this session's daytime batches, with
  CI green through #3039.
- **Blocked: the gate.** The CI-log token answers 401, ahead of its stated expiry. The gate's
  first step reads main's CI through that token, so nothing has been committed since
  860ee7e1, and the gate is not routed around. The operator has the steps to put in a new
  token (docs/handoff/OPERATOR.md, ci-log-token). At the handoff the token file was still
  dated Sep 30. `scripts/nmas-scheduled-failures` reads through the same token, so it could
  not run either.
- **One commit waits in the working tree, staged and pre-gated.** Its message is msg_b163.txt
  in the session's scratch folder (`<scratch>` below); its first line begins
  "C2363: seven hundred and". Its last pre-gate (05:30 UTC) was 730 selected, 4 red, 726
  excused and 0 refused. The whole suite, run confined in CI's interpreter at 05:11 UTC,
  gave 38,280 passed, 581 skipped and none failed. It holds:
  - **C2363 (B), narrowed from 742 to 17:** 725 presence-only UI tests now press their
    control or read their state, each shown able to fail by a control. Twelve of the 17
    left belong to scans (eleven plant the case their scan must find, and one is the
    Settings controls scan itself). The other five are tests the parse cannot decide.
    Whether to close the row is the operator's (OPERATOR.md, c2363-presence-remainder).
  - **C1513 (B), a product change:** a reader that signs in to devices now waits, before
    each scheduled run, while an operation holds a device. It asks every HOLD_POLL_S and
    reads anyway after HOLD_BOUND_S. Left: the full transit budget.
  - **C2146 and C2479 narrowed** (a test helper's tag pattern; the cause of the collector
    tests' failures as root).
  - This handoff file itself, because no docs-only gate could run either.
- **First thing next session:**
  1. Check the token with `scripts/nmas-ci-log runs --limit 1`.
  2. If it answers, `git add -A` and launch gate b163 with the case prefix
     "C2363: seven hundred and".
  3. After 10:30 UTC, deploy with `timeout 900 bash <scratch>/after_gate.sh b163`.
  4. Then run `scripts/nmas-scheduled-failures --write`.

  If the scratch folder is gone, the work is still in the working tree. Stage it and write a
  new message from the report's account.
- **The register:** 994 open (A 5, B 171, UNKNOWN 89, C 729), unchanged in number tonight:
  rows were narrowed, not closed.
- **What is left is not the agent's to work tonight.** Read-only surveys covered all 89
  UNKNOWN rows, all 536 C rows and all 164 B rows, and found nothing else workable without
  the operator, the Lab 9 kit, a device, a paid AI call, a protected guard or the
  irreversible tier. The rows judged and left, each with its reason, are in the day's report
  (~/Documents/nmas-reports/20261224T1032Z-findings-after-backup.md).
- **Waiting on the operator** (docs/handoff/OPERATOR.md):
  - the new CI-log token;
  - C2363's remainder;
  - the break-glass export;
  - the CLAUDE.md lines and protected-guard changes already listed there.
- **The session resumes by itself:** a daily job inside the session at 03:33 Denver
  (93ebccb0), and a background wait started at this handoff that ends at 10:32 UTC.
- **Not walked:** no screen of this session was opened in a browser on the host (C3596).
- **Left running, not started by this session:** a headless Firefox (pid 3705490) and the
  folder /tmp/nmas-control-4o7rma6i (C2381).

The sessions before this one: docs/handoff/2026-12-27.md.
