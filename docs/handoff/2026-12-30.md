# Handoff: the register's findings worked through (2026-12-30)

## The session from 2026-12-29 10:32 UTC to 2026-12-30 09:30 UTC: read this first

- **CRITICAL (one row, read on the host at 08:44 UTC): the emergency access backup is out
  of date.** It passed its 2026-12-22 22:27 UTC deadline and names eleven devices that
  rotated since the last export: r1, r2, r3, r4, r6, r7, r8, s1, s2, s4 and s5. It clears
  when a person downloads a new export (Settings › Credentials). That needs a verified
  sign-in, so it is the operator's. Yesterday's "Critical syslog received" row on s1 and s2
  has cleared.

  Four warnings sit beside it:
  - no stored fleet snapshot can be re-applied (since 2026-12-21);
  - the unclassified alert recurrences on s1 (11) and s2 (24), which Known noise… clears
    (OPERATOR.md, known-noise);
  - mutation-nightly #127's failure.
- **Scheduled jobs (read 08:44 UTC):** mutation-nightly #127 failed, already in the
  register (C4679, a duplicate of C2551). coverage-nightly #93 passed.
- **The release the host runs:** 8dd1bf91, deployed 08:17 UTC with smoke OK.
  - **Gated and pushed but not deployed:** ecd9ae43 (y12: C4718 closed, C2587's Grafana
    half), and this handoff's own commit (y13: C2587's Prometheus half, with these
    documents). Both gates ended after 08:30 UTC, when deploys are refused. The next
    session's start deploys origin's head, which carries both.
  - GitHub's CI is green through #3079 (8dd1bf91); #3080 (ecd9ae43) was running at the
    handoff.
- **This session: 23 commits before this handoff, each gated and pushed, and each but
  ecd9ae43 deployed with smoke OK** (the day's report has each one):
  - rows closed by code include C1480, C1071, C891, C3920, C2450, C3893, C1285, C969,
    C4716, C2969, C1730, C2068, C2007, C2129, C972, C1563, C2306, C1512, C4373, C159 and
    C4718;
  - two register audits closed rows already fixed or decided (d65f82d5, 07f71df2);
  - C2587 narrowed three times. Loki's and Grafana's readers now wait out each service's
    measured start (rule 14) instead of failing at once, and the Prometheus readers back
    off while it does not answer. All of them raise through one helper,
    `reader_job.ask_failed`;
  - C3424 measured on the host. Since its fix (2026-11-13), 2,180 AI requests went out
    with 0 email-shaped tokens and 1,976 person labels where addresses had been. It is
    queued for the operator's word (below).
- **The register:** 889 open (A 5, B 162, UNKNOWN 87, C 635), down from 981 at the last
  handoff.
- **What is left, and why it waits.** On 2026-12-30 00:57 UTC the operator asked how much
  of the register can be done without the operator. The answer then:
  - 607 rows workable without the operator;
  - 122 workable up to one last step of the operator's;
  - 33 behind another row;
  - 176 truly the operator's, or waiting on an event.

  A read-only sweep of the 189 smallest "build now" rows found none already fixed (C2894
  narrowed), so what is workable is real work. Most of it is:
  - C rows, recorded and worked when relevant;
  - heal and self-healing behaviour, held for the operator;
  - screen changes that need a browser measurement;
  - stores that move by expand and contract.
- **Waiting on the operator** (docs/handoff/OPERATOR.md). New this session:
  - c3424-preview-scan: does the host measurement stand for C3424's fix 3? Recommended:
    yes.
  - c4717-detection-loki-wait: give self-healing detection the same Loki wait the Logs
    readers got? Recommended: yes.

  The older entries are unchanged: C2363's remainder, the break-glass export, known noise,
  and the CLAUDE.md lines and protected-guard changes already listed there.
- **Next, without the operator:** the Prometheus readers declare a Prometheus dependency
  once its start is measured. Its start lines are gone from the host's journal, so they
  are read at its next restart. Coverage reporting and Loki's labels reader are the rest
  of C2587.
- **The session resumes by itself:** the daily job inside the session at 03:33 Denver
  (93ebccb0), and a background wait started at this handoff that ends at 10:32 UTC.
- **Left running, not started by this session:** a headless Firefox (pid 3705490) and the
  folder /tmp/nmas-control-4o7rma6i (C2381).

The sessions before this one: docs/handoff/2026-12-29.md.
