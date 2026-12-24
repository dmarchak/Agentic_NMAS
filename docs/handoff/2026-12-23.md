# Handoff: the register's findings worked through (2026-12-23)

## The session from 2026-12-22 20:40 UTC to 2026-12-23 09:30 UTC: read this first

- **CRITICAL (read on the host at ~06:3x UTC):** the emergency access backup is out of date.
  r8 and s1 rotated since the last export, and it passed its 2026-12-22 22:27 UTC deadline.
  It clears when a person downloads a new export (Settings › Credentials), which needs a
  verified sign-in, so it is the operator's. Warnings: the s1 and s2 recurrence rows (6 and
  24 incidents in 24 hours; they clear with known-noise, below), no fleet snapshot (Save all,
  the operator's), and mutation-nightly #126 failed (C2895).
- **Deployed, each gated and SMOKE OK:** 298dfd16 (C3006, C2516 and the CLAUDE.md resume
  line), 5267b370, 3ca07c38, c05356a0, 663cb036, 06d43a3c, 88601014, a11b69d2, d6f8bfe7,
  a9d90f40, 161d01f4, 44522f38, 06c9b949, 70857959, 5edf41ed, 5a2a98ce, d21a93d7, 43296312,
  0f826b5b, 3a4540d1, 16e1d18a, 825dd947, 264ebbc1. The host runs 264ebbc1 (C4648's test
  diagnosis), deployed ~07:5x UTC; GitHub's CI green on it (#2877) and on 825dd947 (#2875).
  b933d2b2 was docs only.
- **CI:** #2874 on 16e1d18a went red on a known flaky browser test (the badge's
  clear-by-time test, fixed twice before: C4365, C4377, C4556); the failed job was re-run and
  passed. C4648 records each badge push the page hears (825dd947), and the test's failure
  lists each badge message the store made (264ebbc1), so its next failure names the stage
  that lost the count's 1. Not reproduced on the laptop: the browser1 shard under load, and
  the class 8 times pinned to 4 starved cores, all passed.
- **The register:** 1,619 open (A 5, B 172, UNKNOWN 92, C 1,350), the same total as at the
  session's start: C2323, C2516, C3006 and C4616 closed; C4632, C4645, C4647 (each C) and
  C4648 (UNKNOWN) new; 20 found and fixed the same session (C4625 to C4631, C4633 to C4644,
  C4646).
- **What changed tonight, each measured on the host first:**
  - the live process at rest: Needs attention's sources, the heal loop's readers, the
    Incidents list and History's sources read kept or held stores instead of whole files
    (C4625 to C4627, C4630, C4631, C4633 to C4641); 149 to 168 active py-spy samples in
    45 s after them, from about 305 at the session's start and 966 on 2026-12-17;
  - positional masking keeps its answer by a digest of the text (C4628, the irreversible
    tier's hand check run twice: 10 mutants and the canary killed);
  - pages: templates kept compiled across restarts (C4642: the smoke's first `/v2/` 2.97 s,
    from 4.4 to 8.6 s), the Devices list's git reads held by head (C4643: 0.04 s), the
    Incidents page and Home's tile read the held list uncopied (C4644: 0.23 and 0.08 s);
  - Needs attention's record is written compact (C4646: 8.2 ms a write, from 29 ms).
- **Closed by reading:** C2323 (both host steps in effect: Telegraf keeps a stopped stream
  90 s, and all 14 telemetry rules carry `detect_seconds` 180).
- **Registered, C:** C4632 (History's Show-commands parse), C4645 (the device-overview reader
  renders every device every 10 minutes, about 2% of a CPU), C4647 (about 13 GB a day
  written to the data folder at rest, more than half the attention record).
- **Left as is, on purpose:** the Self-healing switch's preview and the heal path read
  their stores whole (CLAUDE.md, "Display only"); the integrations reader's new client per
  probe each minute (a TLS trust store load each, about 5% of the samples at rest), since
  its clients' connection code is the egress path's.
- **Waiting on the operator** (each an entry in docs/handoff/OPERATOR.md):
  - known-noise: one press on any s1 or s2 incident; their mails and the two recurrence rows
    continue until then.
  - The break-glass export for r8 and s1, and the fleet snapshot (Save all).
  - ci-log-token: a new token before 2026-12-30 (6 days left).
  - c1980-move-ai-calls: press Move on "AI calls" (Settings › Installation); it also stops the
    AI calls record growing.
  - c1784-which-rows, c2363-reads-drawn, c4610-case-expectations, c1681-mutation-window,
    c3427-walk-carry, c1496-name-the-tokens, c2973-netbox-permissions.
  - Protected guards, not yet approved: c3660-gate-message-first, c4546-gate-own-scope,
    c2934-harness-image-cache, claude-md-ci-row.
  - c2493-sdn-device-state, c1917-netbox-who-may-reach, c1665-s3-attended,
    c2522-same-origin-on, and from earlier sessions c2239-reload-key, repo-history-read,
    kind-field-widen, grammar-replace, archive-first-approve, ack-withdraw,
    c1476-halt-retired.
  - Answered this session and moved to Answered: claude-md-0330-resume, c3006-gate-local-files,
    c2516-local-ci-refs.
- **The session resumes by itself:** a daily job inside the session at 03:33 Denver, and a
  background wait started at this handoff that ends at 10:32 UTC (03:32 Denver).
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the
  agent has no sign-in). The routes' tests, the controls and each deploy's smoke check are
  the evidence.
- **Next:**
  1. C4648: read the next failure of the badge test, if one comes, for the stage that lost
     the count's 1.
  2. C3166's timeline index, the last of its routes.
  3. C1980 once the operator presses Move.
  4. C4645 and C4647 if they become relevant.

The sessions before this one: docs/handoff/2026-12-22.md.
