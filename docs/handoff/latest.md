# Handoff: the operator's answers, and the speed-ups (2026-12-19)

## The session from 2026-12-19 18:44 UTC: read this first

- **Deployed:** 71f11074 (40761b46's code), 18:45 UTC, SMOKE OK, the gate's and GitHub's CI green.
- **The operator's answers (18:44 UTC), each in docs/handoff/OPERATOR.md under Answered:**
  - The alert mails' address stays as it is.
  - The lost stream's rung 2 stays, its risk stated, run only by the operator's Approve (C4573
    closed).
  - The gate stays on the laptop: the PowerEdge has not the memory to spare.
  - The config-read guard's gap is closed (C2346): a host send fed a file the hook cannot find is
    refused. **Name a scratch script by its full path:** `< $S/x.py` is refused now too.
  - The CI-log token is renewed nearer to 2026-12-30.
- **Still waiting on the operator:**
  - known-noise: one press on any s1 or s2 INTVULN incident. Their mails continue until then.
  - c1665-s3-attended: told where (Credentials, Profiles, Rotation policy… on default's row).
  - c3097-auto-sentence: one sentence proposed in the entry; "use it", or other words.
  - Unchanged: c2934-harness-image-cache, c4546-gate-own-scope, c3006-gate-local-files,
    c2516-local-ci-refs, c3660-gate-message-first, c2239-reload-key, c2522-same-origin-on and
    claude-md-ci-row.
- **The speed-ups ("Do all five"):**
  - Findings in one gate, 3 to 5 at a time: in use.
  - The tests of a change: `scripts/nmas-pregate --nearest 40`, ranked by what the coverage
    nightly measured each test to run. `scripts/nmas-coverage reach` fetches the map; fetch it
    once a day.
  - Fidelity hashes: `scripts/nmas-fidelity`, then `nmas-fidelity again --words FILE RECORD…`.
  - This file: one session's part, at most 1,500 words (tests/test_handoff_is_short.py).
  - Parallel worktrees: `scripts/nmas-worktree` is part of the protected-guard work below.
- **Next:**
  1. The C1513 count, a day after the deploy (from 2026-12-20 18:45 UTC): s3's sign-in
     timeouts should fall from 35% to about 8%
     (~/Documents/nmas-reports/c1513-s3-signins.py, its dates moved past the deploy).
  2. C2512 (one setting that stops the four readers that ask GitHub; its board first), then
     C3515's narrower shape, each planned in its row.
- **Uncommitted on purpose,** waiting on the operator's words for a protected guard:
  scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py, tests/test_local_ci.py,
  docs/TESTING.md's row for test_nmas_gate.py, and the new scripts/nmas-worktree.
- **Not walked:** no screen of the last two sessions was opened in a browser on the host (C3596:
  the agent has no sign-in).

The sessions before this one: docs/handoff/2026-12-19.md.
