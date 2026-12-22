# Handoff: the register's findings worked through (2026-12-22)

## The session from 2026-12-21 18:40 UTC to 2026-12-22 09:30 UTC: read this first

- **CRITICAL:** none open on Default when read on the host at 08:5x UTC. Two warning
  recurrence rows stand: s1 (an alert Mercury has not classified, 9 incidents since
  2026-12-21 09:37 UTC) and s2 (17 since 08:50 UTC). They clear with known-noise, below.
- **Deployed, each gated and SMOKE OK:** 699b0f7c, 845cf0ef, 04cad834, 6a563396, 2483370f,
  3ee3333a, 7623750b, 08c7634b, cfe3b734, 10ffd3c2, a200bcf6, e32244f4, 4a9b8e7b, be1f9291,
  268eefce, cca3f510, a8f3af30, 8d89be46. The host runs 8d89be46 (C4620), deployed 08:27 UTC.
  c0413fe1 was docs only.
- **Gated and pushed, NOT deployed** (the 08:30 to 10:30 UTC window refuses deploys):
  0f4cff74 (C4621, C4622, C4623; CI #2851 green) and 4888a5b2 (C4624). **First thing after
  10:30 UTC:** `nmas-deploy --wait` on head, then a 60 s py-spy record of the live process at
  50 Hz to measure the work at rest after them.
- **The register:** 1,619 open (A 5, B 176, UNKNOWN 91, C 1,347), from 1,622 at the
  session's start; 7 rows closed, 4 new, and 14 found and fixed the same session (C4608
  to C4624 but C4610, C4611 and C4616).
- **The live process at rest (C3923):** 643 active py-spy samples a minute after 4a9b8e7b,
  584 then 404 after a8f3af30. Fixed tonight, each measured on the host first:
  - the step log and the heal decisions read kept by the Incidents list, Needs attention
    and the incident page (C4614, C4617; two independent audits found no reader that
    changes what it is given);
  - the settings file held by its identity for `get_setting` (C4618) and for the readers
    asking whether a key is recorded, which parsed it once per key (C4619);
  - from Needs attention's sources timed one by one: committed intent parsed once per
    committed document (C4620), the owed host steps' checks asked once a read (C4621), the
    name cuts held by head and manifest (C4622), the interrupted source's receipts read kept
    and the retirements held by head (C4623);
  - the records-check reader, which read every record file whole every 5 minutes to count
    it: the AI calls record is 567.6 MB (40,283 lines), 1.9 s and about 600 MB each run; it
    now counts only what was appended (C4624).

  Left: one record showed a reader building a TLS context per request (`load_default_certs`
  32 of 584 samples; the next record missed it). Its caller is not named yet (UNKNOWN, noted
  on C3923); the record must print the nearest Mercury frames (`modules/`, `routes/`) of
  such leaves, since py-spy's short paths hide which frames are libraries. C4616 is
  registered, not built (the Incidents list rebuilds every closed incident's row each
  computation, 0.92 s for 559 rows; a hold needs keys beyond the row's own records). The heal
  incidents store (its callers change what they read) and the SDN detection loop's read stay
  on C3923.
- **C3166:** History's heal rows read the step log kept (e32244f4) and the heal decisions
  kept (C4615, be1f9291), and the AI calls record's read-only window makes nothing per row.
  The five routes still waiting need the timeline index: its own store of rows (time, kind,
  devices, person, source, the row's id), filled by each source's reader, the views read
  from it and a row opened from its source. A device's tab costs about 1.3 s, so holding
  every device's tab in a reader does not scale. The step log holds 2,124 rows; the earlier
  "8,121 rows parsed twice" was not reproduced and is corrected in code, test and register.
- **C3035 (a kept controller app's bytes bound before the confirm):** built and deployed on
  Mercury's side. The controller's copy of the apply script is installed by the Lab 9 kit's
  host step (the operator's); until it is installed again there, a deploy to a unit that
  loads a kept file is refused after the confirm, with nothing written. C3035 stays open for
  the review's HIGH: the deploy account writes the request, so it could leave the binding out.
- **C4469:** Restore intent run on s1 again: RESTORED, receipt bfbbfd87, nothing changed.
- **Waiting on the operator** (each an entry in docs/handoff/OPERATOR.md):
  - known-noise: one press on any s1 or s2 incident. Their mails and the two recurrence rows
    continue until then.
  - c1980-move-ai-calls: press Move on "AI calls" (Settings › Installation). It would also
    stop the 567.6 MB file growing.
  - c1784-which-rows, c2363-reads-drawn, c4610-case-expectations, c1681-mutation-window.
  - ci-log-token: a new token before 2026-12-30 (7 days left).
  - claude-md-0330-resume: the CLAUDE.md line for the 03:30 resume.
  - The gate changes: c3006-gate-local-files and c2516-local-ci-refs were approved ("Approve
    both", relayed); the guard check needs at least three quoted words, so the entry asks for
    wording such as "Approve c3006 and c2516". Not yet approved: c3660-gate-message-first,
    c4546-gate-own-scope, c2934-harness-image-cache, claude-md-ci-row.
  - c2493-sdn-device-state, c3427-walk-carry, c1917-netbox-who-may-reach, c1665-s3-attended,
    c2522-same-origin-on, c2973-netbox-permissions, c1496-name-the-tokens.
  - Unchanged from earlier sessions: c2239-reload-key, repo-history-read, kind-field-widen,
    grammar-replace, archive-first-approve, ack-withdraw, c1476-halt-retired.
  - r8's break-glass export, due 2026-12-22 22:27 UTC; the fleet snapshot.
- **Uncommitted on purpose,** waiting on the operator's quoted words for a protected guard:
  scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py, tests/test_local_ci.py,
  docs/TESTING.md's row for test_nmas_gate.py, and the new scripts/nmas-worktree.
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the
  agent has no sign-in). The routes' tests, the controls and each deploy's smoke check are
  the evidence.
- **How the work went fastest:** time each Needs attention source on the host in one
  process (three passes, then cProfile the top four), and fix what the measurement names.
  While a gate holds the test lock, queue the next commit's aimed tests, controls and wide
  run behind it with `flock -w`, and never touch the index. `nmas-control` runs one at a
  time: they share the checkout's git index.
- **Next:**
  0. After 10:30 UTC: deploy head (4888a5b2, once its CI or the gate's note says green); one
     py-spy record.
  1. Name the TLS-per-request reader from a record that catches it; one session per
     integration's configuration, if that is what it is.
  2. C3166's timeline index.
  3. C1980 once the operator presses Move.

The sessions before this one: docs/handoff/2026-12-21.md.
