# Handoff: the register's findings worked through (2026-12-21)

## The session from 2026-12-20 20:15 UTC to 2026-12-21 09:30 UTC: read this first

- **CRITICAL:** one at 08:53 UTC, "Critical syslog received is alerting on s2", since 08:50 UTC
  (Default's Needs attention, read live on the host, read-only). The same alert came at 08:52
  yesterday and cleared itself; s2's alerts are what the known-noise press settles. Two warnings
  stand: s1's and s2's alerts Mercury has not classified, 7 and 22 times in 24 hours. SDN lab
  keeps no page until someone opens it, so it was not read.
- **Deployed, each gated and SMOKE OK:** 68d1dbfd, 8968a1cb, f2e7e7ac, d7ee413b, 4030e300, 9bb8e2f4,
  763c0fe9, b3ae81e9, db3d7ee5, ee12d59f, b1fc9287 and 0e5d9a0e (the host runs 0e5d9a0e).
  **281427f1 (History's timeline from the history-newest reader) is gated green and pushed but
  NOT deployed:** nmas-deploy refused it at 08:50 UTC, inside the installation's daily no-change
  window (08:30 to 10:30 UTC, the nightly backup in both seasons). Deploy it first thing after
  10:30 UTC: `nmas-deploy --wait` deploys origin's head, which after this docs commit has the
  same code.
- **The register:** 1,622 open (A 5, B 177, UNKNOWN 94, C 1,346), from 1,631 at the start; 14 closed
  (C1496, C1953, C1989, C2008, C2014, C2122, C2493, C2766, C3031, C3033, C3097, C3177, C3698,
  C3706), 5 new and open (C4598, C4600, C4601, C4603, C4605), and C4597, C4599, C4602, C4604 and
  C4606 found and fixed in the session. The report is
  ~/Documents/nmas-reports/20261220T2015Z-session-findings-worked.md.
- **The operator's three answers (2026-12-20)** are in: SDN AUTO's sentence and the
  temporary-grants line (3f85576d). The gate changes are summarised in docs/handoff/OPERATOR.md
  and stay uncommitted until the operator OKs them.
- **C3166 (no page waits on a source), most of the night:** every device-page card and tab, Plan a
  deploy, Monitoring's Apply, Re-apply, Templates' deep links, Coverage's combined deploy, console
  ZTP's offer, Address from, the metrics builder and the Performance tab now draw at once. The
  Performance tab's checks come from a new reader, device-folds; on the host it holds all 12 of
  Default's devices, none failed. History as it opens now draws from another new reader,
  history-newest. Measured before: 4.1 s at the median, and 12.5 s the first time a process
  read the timeline, 9.9 s of that the record of AI calls (568 MB, C1980). **What is left of the
  list:** History's filtered and paged views and a device's History tab, five routes, one design
  (a timeline index).
- **Waiting on the operator** (each an entry in docs/handoff/OPERATOR.md):
  - known-noise: one press on any s1 or s2 incident. Their mails continue until then.
  - c2493-sdn-device-state, c3427-walk-carry, c1917-netbox-who-may-reach, c1665-s3-attended,
    c2522-same-origin-on, c2973-netbox-permissions, c1496-name-the-tokens.
  - ci-log-token: before 2026-12-30.
  - claude-md-0330-resume: the CLAUDE.md line for the 03:30 resume.
  - The gate changes: c4546-gate-own-scope, c3660-gate-message-first, c3006-gate-local-files,
    c2516-local-ci-refs, c2934-harness-image-cache, claude-md-ci-row.
  - Unchanged since earlier sessions: c2239-reload-key, repo-history-read, kind-field-widen,
    grammar-replace, archive-first-approve, ack-withdraw, c1476-halt-retired.
  - Moving Default to NetBox has what it needs in Mercury (C1874); whether and when is theirs.
- **Next:**
  0. After 10:30 UTC: deploy head (281427f1's code), then read the history-newest reader on the
     host (counts only), as was done for device-folds.
  1. C3166's timeline index: History's filtered and paged views and a device's History tab
     (`v2.history_page` and `v2.history_timeline` with a filter, `v2.history_timeline_more`,
     `device_v2.history`, `device_v2.history_more`).
  2. C1980, approved: the record of AI calls moved to the records database, with rollups and an
     index. It is the cold 9.9 s behind History and every restart's readiness.
- **Uncommitted on purpose,** waiting on the operator's words for a protected guard:
  scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py, tests/test_local_ci.py,
  docs/TESTING.md's row for test_nmas_gate.py, and the new scripts/nmas-worktree.
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the agent
  has no sign-in). The routes' tests, the controls and each deploy's smoke check are the evidence.
- **How the work went fastest:** while one gate runs, build the next commit in files the gate
  does not hold. A brand-new test file must import new code inside its tests, never at module
  level: red-green refuses a file that does not collect on the parent, and a lab whose setup
  needs the new code makes every test of the file a setup error there.

The sessions before this one: docs/handoff/2026-12-20.md.
