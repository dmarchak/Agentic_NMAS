# Handoff: the register's findings worked through (2026-12-24)

## The session from 2026-12-23 20:5x UTC to 2026-12-24 09:30 UTC: read this first

- **CRITICAL (two rows, read on the host at 08:35 UTC):**
  - The emergency access backup is out of date. r8, s1 and s5 rotated since the last
    export, and it passed its 2026-12-22 deadline. It clears when a person downloads a new
    export (Settings › Credentials). That needs a verified sign-in, so it is the operator's.
  - "Critical syslog received is alerting on s2" since 08:33:50 UTC. This is the vIOS
    switches' known noise (C534), which clears with known-noise, below.
  - The warnings: no stored fleet snapshot can be re-applied (Save all, the operator's),
    and the s1 and s2 recurrence rows (4 and 27 times; they also clear with known-noise).
- **First thing next session, after 10:30 UTC: deploy the two pushed batches,** batch 20
  (d333682c) and batch 22 (0d5c7ce7). Each was gated and pushed. Each deploy waits because the
  no-change window (08:30 to 10:30 UTC) refuses it. Run `nmas-deploy --wait` on origin's
  head once the window ends, and check that GitHub's CI is green on that sha first.
- **Deployed this session, each gated and SMOKE OK:** 0ddc29ce, 3f8adf2b, 798460e1,
  47753c02, 8835e2f0, f170cb46 and d219849a, then 78d2b33e (batch 19), at about 07:47 UTC.
  The host runs 78d2b33e. GitHub's CI is green on it (#2901) and on d219849a (#2900).
- **The register:** 1,373 open (A 5, B 172, UNKNOWN 92, C 1,104), down from 1,619 at the
  session's start: 248 closed, and two new (C4657 and C4658, each found misplaced in the
  Closed section and moved to its own). The breakdown the
  operator asked for (2026-12-23) was given at the start: 165 rows wait on the operator, 105
  on the Lab 9 kit and 33 on a live condition. The rest can be worked without him and were
  taken in batches, each gated with its targeted tests and a control per fix.
- **Batch 20 (pushed, not deployed):** C2775, C1832, C4577, C1703, C2716, C2740, C4100, C4108,
  C3467, C914, C1588, C1960; C4658 registered (five older copies of the phone-width table
  layout).
- **Batch 22 (pushed, not deployed):** C2219, C2220, C1984; C870 in part (its icons; its
  undrawn keys stay open).
- **Left, each with why (the day's report has the list):** C1961, C1456, C853, C2610, C4283,
  C4270, C3973 (a prompt part's form is data sent off the host: the irreversible tier, so a
  hand check comes first), C2080 (the shipped `_common.j2` is copied into each network's
  library, where template approval keys on it), C995 (device holds across processes).
- **Waiting on the operator** (each an entry in docs/handoff/OPERATOR.md): known-noise;
  the break-glass export (r8, s1, s5) and the fleet snapshot; ci-log-token (expires
  2026-12-30); c1980-move-ai-calls; claude-md-c-rows-worked, c1583-claude-md-stage-count and
  claude-md-ci-row (CLAUDE.md lines); the protected guards c2359-guard-test-fix,
  c2501-c3200-guard-files, c2235-c2348-nmas-control (its patch is kept in the reports
  folder), c3660-gate-message-first, c4546-gate-own-scope and c2934-harness-image-cache;
  c4064-back-online-words, c1784-which-rows, c2363-reads-drawn, c4610-case-expectations,
  c1681-mutation-window, c3427-walk-carry, c1496-name-the-tokens, c2973-netbox-permissions,
  c1917-netbox-who-may-reach, c2493-sdn-device-state, c1665-s3-attended,
  c2522-same-origin-on, c2239-reload-key, c1476-halt-retired, repo-history-read,
  kind-field-widen, grammar-replace, archive-first-approve, ack-withdraw.
- **The session resumes by itself:** a daily job inside the session at 03:33 Denver, and a
  background wait started at this handoff that ends at 10:32 UTC (03:32 Denver).
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the
  agent has no sign-in). The evidence is the routes' tests, the browser tests in the gate,
  the controls and each deploy's smoke check.
- **Next:**
  1. Deploy batches 20 and 22 after 10:30 UTC.
  2. Keep closing the register's workable rows in batches, as the operator asked
     (2026-12-23).

The sessions before this one: docs/handoff/2026-12-23.md.
