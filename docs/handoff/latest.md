# Handoff: the register's findings worked through (2026-12-20)

## The session from 2026-12-19 18:44 UTC to 2026-12-20 09:30 UTC: read this first

- **CRITICAL:** none at 09:15 UTC (Default's Needs attention read live on the host, read-only). One came and
  went during the close: "Critical syslog received" on s2 at 08:52, which cleared itself. Four
  warnings stand: r1's and r2's OSPF adjacency to s3 went down once each in the last day, and the s1
  and s2 alerts Mercury has not classified (8 and 19 times), which the known-noise press settles.
  SDN lab keeps no page until someone opens it, so it was not read.
- **Deployed:** ca1fa039, 09:14 UTC, SMOKE OK, the gate's verdict green; GitHub's CI had not answered at
  the close (653fe644 before it is green there too). Only this docs commit is newer.
- **The register:** 1,631 open, from 1,706 at the start; 89 closed, 14 new (C4583 to C4596).
  The report is ~/Documents/nmas-reports/20261219T1844Z-session-findings-worked.md.
- **The operator's answers (18:44 UTC)** are in docs/handoff/OPERATOR.md under Answered: the alert
  address stays, the lost stream's rung 2 stays and runs only on their Approve, the gate stays on
  the laptop, the config-read guard's gap is closed, the CI-log token is renewed nearer to
  2026-12-30. **Name a scratch script by its full path** in a host send.
- **Waiting on the operator** (each an entry in docs/handoff/OPERATOR.md):
  - known-noise: one press on any s1 or s2 INTVULN incident. Their mails continue until then.
  - c3097-auto-sentence: "use it", or other words. When it is taken,
    tests/test_ai_fix_rule.py part E asserts section 12's sentence: its text changes in the same
    commit. AUTO also needs each rule approved (C2013) and removes only an unauthorised flow that
    diverts (C2021).
  - c1665-s3-attended: told where (Credentials, Profiles, default's row, Rotation policy…).
  - c2522-same-origin-on: one press on Refuse changes from other pages.
  - c2973-netbox-permissions: MAC address view and add, cable change. Hosts found lists hosts and
    writes nothing until then.
  - c1496-name-the-tokens: one line to paste under Other credentials.
  - c2008-temporary-grants: one CLAUDE.md line to approve ("use it").
  - ci-log-token: before 2026-12-30.
  - Moving Default to NetBox has what it needs in Mercury (C1874); whether and when is theirs.
  - Unchanged: c2934-harness-image-cache, c4546-gate-own-scope, c3006-gate-local-files,
    c2516-local-ci-refs, c3660-gate-message-first, c2239-reload-key and claude-md-ci-row.
- **How the work went fastest:** 5 to 10 findings in one gate, each named in the message. While one
  gate runs, the next commit is built in the working tree and snapshotted into an index of its
  own, its commit checks run there, and its tests run on that tree. Four gates stopped on a test
  of something changed that had not been run (a page, a menu, a list of mounts): **after a change,
  run every test file that names what changed.** Never a gate, a wide scan and a third run together: memory falls under
  10 GB.
- **Next:**
  1. The C1513 count from 2026-12-20 18:45 UTC (~/Documents/nmas-reports/c1513-s3-signins.py, its
     dates moved past the deploy): s3's sign-in timeouts should fall from 35% to about 8%.
  2. C2014 and C2017 (AUTO gated on its dry run's agreement, and on the network's stage; both
     now have what they waited for, C2012 and C2013; the threshold is a setting), C1681's rest (nmas-deploy, the mutation workflow and the host steps read no window setting; the
     one-time override), C1496's rest (the credentials Mercury uses itself, each with its expiry).
  3. C3427's pending-value shape, which C3575's rotation half waits on.
- **Uncommitted on purpose,** waiting on the operator's words for a protected guard:
  scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py, tests/test_local_ci.py,
  docs/TESTING.md's row for test_nmas_gate.py, and the new scripts/nmas-worktree.
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the agent
  has no sign-in). Each was pressed in a real browser on the laptop.

The sessions before this one: docs/handoff/2026-12-19.md.
