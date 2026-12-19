# Handoff: findings worked through the night (2026-12-19, written 09:27 UTC)

## The session from 2026-12-18 16:25 UTC to 2026-12-19 09:30 UTC: read this first

- **CRITICAL:** none on any network (Needs attention computed live on the host, read-only, 09:03 UTC). Four
  warnings: r1's and r2's OSPF adjacency to s3 went down once each, and the s1 and s2 alerts
  Mercury has not classified (9 and 24 times), which are the mails below.
- **The s1 and s2 mails (your request):**
  - **The cause, confirmed before any change:** vIOS logs `%LINK-2-INTVULN` on Gi0/2 of s1
    and s2. One such line fires "Critical syslog received" at once, and it clears about 5
    minutes later. Each firing opened an incident and sent two mails. It is not a switch fault.
  - **The change (14068bd2, C534):** a person can classify a message as known noise. Its
    firings then open no incident and send no mail. Any other critical line still does.
  - **They continue until you press it once:** Known noise… on any s1 or s2 INTVULN incident
    (for example `hi-9c3fa3468d6f`), with a reason. One press covers Gi0/2 on both switches.
    Until then they also crowd the incident history: 196 of the 200 closed incidents kept
    are theirs, and it reaches back 5.7 days (C4582).
- **Landed and deployed, each through the gate, SMOKE OK:** 
  - **Self-healing and incidents:** C534 (known noise), C3545 and C3158 (Review the fix…,
    Re-subscribe…, Lift the halt…, Stop and Resume everywhere open as modals), C2844 (a
    can't-fix told again after a restart), C4572 (the AI's plan is offered beside its shorter
    route), C4220, C3084, C4574 (Run… on a built-in fix's page, broken on the host from
    07fad7a3d, 2026-12-18 02:32 UTC, until 53fac8a2), C3905 (a repair that can restart a
    router says so) and C1430 (an intent edit that drops Mercury's way in is named and needs a
    tick), both b366298f.
  - **Operations drawn as their stages, part of C3163:** deploy, restore, rotation, reload,
    Restore intent and Adopt. C4469 and C4470 in part: Restore intent is held by a no-change
    window and offers the archive it lacks.
  - **Credentials:** C2032 (the emergency access backup's age and reach, a rotation policy's
    day), C1665 (devices attended only), C3766 (the AI refused at every store it could write).
  - **SDN:** C4569 (the Lab 9 kit's fixes on main), C3023, C3097 in part.
  - **Speed:** C3166 (a page load no longer pays for a full collection).
  - **History, search, DHCP:** C3177 and C3290 in part, C1784 in part, C2422, C1399, C1783
    (the search finds the port a host is on).
  - **The night's last commits:** C1793 (where an endpoint was before), C2908 in part, C4400 (a kept snapshot's own Analyse) (817a295d); one commit: C3055 and C4580 (Retire on a NetBox-sourced network failed at its last step, and could not be run again), C2548 (a fresh install's first device), C3600 (a restore of several devices stops at its first failure), C1731, C1875, C3900, C3025, C4161 (what AI reads wait on, and the pings and the collector route it was refused), C3777 (command shapes waiting on an admin, on Fixes), C4576, C2766 in part (a switch that left its controller is a row), C4469 in part (Restore intent refuses a file with no route back to Mercury), C1513 in part (readers that sign in wait for a held device), C4575, C4578, C4579 (three faults scans found), C559, C1571, C1792, C3774, C1970, C472 (8957422a); **landed, NOT deployed yet** (its gate ended as the backup window began): C1527, C1600 in part (Abandon removes the link subnet its Add device added), C1468 in part (a Verify that stops commits what it wrote), C1513 in part (two readers that sign in to devices no longer do so at once, which timed out the sign-in to s3 in 35% of such runs), C4581 (a DHCP change whose record failed is never said not done), C2290 in part (Change it in words says what it covers when it refuses) (40761b46).
- **Your five speed-ups ("Do all five", 2026-12-18 17:23 UTC), read only at 09:19 UTC:** they came
  through another session and sat unread for 16 hours. Where each stands:
  - Batching findings per gate, and only the changed modules' tests per fix: already how the
    night's last commits were made. Choosing those tests is still by hand, and it missed one file
    tonight, which cost a gate.
  - The gate on the PowerEdge: needs a VM from you (gate-on-the-poweredge).
  - Parallel worktrees: not started (two agents at most on this laptop, one test run at a time).
  - A short handoff with the rest archived, and a script for the fidelity hashes: not started.
- **Waiting on you (docs/handoff/OPERATOR.md):**
  - alert-mail-recipient: whether alert mails go to your "+mercury" address. Not changed.
  - gate-on-the-poweredge: the VM above.
  - c4573-rung-2: recreating the telemetry subscriptions restarted r7 on 2026-11-17. Keep
    that fix on the ladder or not. Recommended: keep it, its risk stated, run only by your
    Approve.
  - known-noise: the press above.
  - c2346-hook-missing-file: the config-read hook lets a script through when the file is
    not on disk yet. Recommended: your words for that one refusal.
  - c1665-s3-attended: s3 set to Attended only in default's rotation policy.
  - c3097-auto-sentence: the sentence's words.
  - ci-log-token: it expires 2026-12-30.
  - Unchanged: c2934-harness-image-cache, c4546-gate-own-scope, c3006-gate-local-files,
    c2516-local-ci-refs, c3660-gate-message-first, c2239-reload-key, c2522-same-origin-on and
    claude-md-ci-row.
- **Not walked:** no screen of this session was opened in a browser on the host (C3596: the
  agent has no sign-in). C3055 was not run on the Lab 9 kit. Not run on devices or Kea:
  a restore of several devices (C3600), Restore intent's route check (C4469), Verify with
  NetBox writes off (C2548), and Abandon's subnet step (C1527).
- **First next time:** the speed-ups not started: the module-to-test map (from the per-test contexts
  `scripts/nmas-coverage` already records; templates need their own, since the file missed tonight
  draws a changed template), this file cut to a short summary with the rest archived, and the
  fidelity hashes by script. Before them, deploy the last commit (C1527, C4581 and the readers that take turns),
  outside 02:30 to 03:30 Denver: `nmas-deploy --wait`. Then the count that proves C1513's fix. Before it, s3's sign-in timed out in
  35% of the runs where the endpoints and RIP readers started together, and in 8% of the
  endpoints reader's runs alone (Mercury's own log, 12 to 19 December). Count again a day
  after the deploy (~/Documents/nmas-reports/c1513-s3-signins.py, sent with `nmas-host`, its
  dates moved past the deploy); then
  C2512 (one setting that stops the four readers that ask GitHub; the plan is in its row, its
  board first), and C3515's narrower shape, written in its row.
- **In the session-end commit:** this handoff, and the register: C3908 (a batch's fixes start in seconds), C454 (the telemetry copy drops what its source expires), C1582 (s4's heartbeat gaps no longer spread) and C3835 closed by reading, C2979 answered (UNKNOWN to C), C2529, C2540 and C2541 UNKNOWN to C (no such switch here), C2417 UNKNOWN to C, C4577 and C4582 (C, new),
  notes on C2721, C3692, C3020,
  C3762, C2184, C3515, C3888, C2346,
  C2512 (its fix planned in the row), C2576,
  C1500, C1682 (s3's heartbeat window reads current), C1856 (one syslog rule is 242 of the week's 243 alerts)
  and C4469 (its route check read on the 12 devices: none refused), and the open count recomputed.
- **Uncommitted on purpose:** the protected-guard work waiting on your words
  (scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py, tests/test_local_ci.py,
  docs/TESTING.md's guard hunk, and the new scripts/nmas-worktree). nothing else.

## The session from 2026-12-17 18:57 UTC to 2026-12-18 09:30 UTC: read this first

- **CRITICAL:** none on any network (Needs attention computed live on the host, read-only,
  08:2x UTC). Default holds 2 warnings: s1 and s2, alerts Mercury has not classified (the
  known vIOS lines, C534). Lab and SDN lab hold no rows.
- **The laptop crashed at 02:35 UTC** (your words after it: "pc crashed, figure out why and
  then continue"). The journal stops mid-stream with no shutdown. There was no OOM, panic,
  thermal or machine-check line, and memory was 24 GB free. That leaves a hard freeze that
  wrote nothing, the pattern of a GPU, driver or firmware hang; the logs cannot say which.
  The machine now boots kernel 7.0.0-48. The crash left nine empty git objects in the index.
  They were deleted, and the index was rebuilt from HEAD. `git fsck` is clean and no edit
  was lost. The full account is in the session's report.
- **Findings worked (your ask: "Keep working through open findings"):** 23 commits. Every
  one went through the gate in its own scope and was pushed. Every product change was
  deployed with SMOKE OK. Details are in the session's report.
  - b1259f54, 7494d5a0, f488ebd2: C4557, C4560 and C4558 were registered and fixed: Diagnose
    reads NetBox's cables as a reader holds them; the heal source and analysis records are
    read once.
  - C3166 narrowed five more times (75f130ea, 8e6c9acb, 9e108393, ad8006a3, 8baa6565), and
    C1980 once (c9545631).
  - ced49e0f, fc4fcb5b, c5329221: C2911, C2914 and C2666 closed. Their screens were shot
    beside their boards.
  - afb773b6: C4562 fixed. AI models are named as people name them, with the id on hover.
  - 07fad7a3, ba2f2185, 76e5e146, 4df3d935: C3543 closed. Every heading on the walk is at
    most 70 characters, and a scan holds it.
  - 77e2ef1a: C4134 fixed. SDN › Flows draws Collect now's snapshot without a reload.
  - 7d09842b, 3c59b2e4, 2ab3878a: C3390 closed (21 of 21 parts measured, six fixed) and C2192
    fixed.
  - 378138b4: C3874 closed by measurement.
  - 7ed05728: C4567 registered and fixed. A device page holds one operation card, never two.
    This also closed C4035 and C4037: the Alerts Explain and device board shots now walk to
    their end.
- **The host:** it runs 7ed05728 (SMOKE OK, 08:16 UTC). CI is green through 89321dad
  (#2760; 7ed05728's #2759 is green too). The scheduled failure is mutation-nightly #125,
  which is C4537 (C).
- **CI's history read for the flake rows (in the second end commit):** C3020's browser3
  out-of-memory has not recurred since #2534. C2229's port test has not failed since its
  second fix. No new flake appeared in #2636 to #2760.
- **Registered last, C4568 (C):** 62 agent worktrees from earlier sessions are still
  registered (under `<home>/nmas-worktrees` and `<home>/nmas-wt`). 51 hold uncommitted
  changes and 6 have a HEAD not on main. Nothing was removed: which of them hold work not
  yet landed is unread.
- **Registered last, C4569 (UNKNOWN), found while sizing C4568:** the Lab 9 kit's branch
  `lab9-demo-fixes` holds seven Topology fixes and their rows (C4417, C4418, C4419) that
  never reached main (`git cherry`: 7 of 7 not on main). The measurement is to apply them to
  main in a throwaway worktree and read main's Topology tests against each. The Count is now
  1738 (UNKNOWN 126, C 1333).
- **In the session-end commit:**
  - The Count: 1736 open (A 5, B 274, UNKNOWN 125, C 1332).
  - C2743 closed by measurement.
  - Re-sorted to C by measurement: C2477, C2565, C2694 and C922.
  - Registered: C4559 (C).
  - Noted: C2422, C2572, C1980, C3166, C2907, C3923, C3841 and C3545.
- **Refused by a hook, not routed around:**
  - Four times, a stray empty heredoc into python3. Nothing ran.
  - Once, a `python3 -c` that wrote a staged copy of the register. It was redone with the
    Edit tool.
  - All are recorded as slips in the report.
- **Waiting on you (docs/handoff/OPERATOR.md):** unchanged. ci-log-token expires
  2026-12-30. Also: c2934-harness-image-cache, c4546-gate-own-scope, c3006-gate-local-files,
  c2516-local-ci-refs, c3660-gate-message-first, c2239-reload-key, c2522-same-origin-on and
  claude-md-ci-row.
- **Uncommitted on purpose:** the protected-guard work waiting on your words.
  - Changed: scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py,
    tests/test_local_ci.py, and docs/TESTING.md's guard hunk.
  - New: scripts/nmas-worktree.

## The session from 2026-12-16 17:58 UTC to 2026-12-17 09:30 UTC

- **CRITICAL:** none on any network (Needs attention computed live on the host, read-only,
  07:4x UTC). Default holds 3 warnings:
  - s1 and s2: alerts Mercury has not classified (the known vIOS lines, C534).
  - New since 07:44 UTC: s2, "something is wrong, and its configuration matches intent". It
    was first seen just after the 07:41 deploy restarted the app. Read it before acting on it.
  - SDN lab has no rows.
- **Findings worked (your ask: "continue to work on open findings"):** every commit went
  through the gate in its own scope and was pushed. Every product change was deployed with
  SMOKE OK and walked on the host. Details are in the session's report.
  - 1b087265: C4234 narrowed (plan references in words; the screens' code pattern reads them).
  - 6f6dd659 and 443641b2: C1402's and C1426's code. C1426 is closed; C1402 stays open until
    a Verify with a declined section is walked.
  - e3a0eb3d, 276a012b: C1639 and C1432 fixed.
  - 5fceca5f: C2335 narrowed.
  - eb2e0de9, 4c879d7e: C2934 narrowed. The harness images retry and come from a mirror.
  - 53067db9, bd0f9e38, 6ac4c881, ce1f5514: C4549, C4550, C4551 and C4548. Each was
    registered and fixed in the deploy planner's line comparison.
  - 228d6ad5: C4553 fixed (the remote-publication reader's git status took the index lock).
  - 789a3a55: C2860 fixed (Export from NetBox reads NetBox in a job).
  - C3166 narrowed six times. History's remote header, a pending ZTP device's page,
    Monitoring › Coverage, a device's Monitored by card, its NetBox tab, and History's
    metrics question now draw held values (f13808bd, da8fc3ee, f864cd24, c6dd3c8b, e2f3385d,
    5d4f7ba9). At the end, Diagnose's card was measured asking nothing and moved to held. Its
    "NetBox's cables" reason was stale. 24 routes are left.
  - bb6513c6: C4554 fixed (Monitoring › Profile counts from the coverage reader's grid).
  - 2ef4b8a9: C2329 fixed. The badge's hover names the late source, and the counts agree by
    construction. Walked: Default's badge read 3 against 3 rows and named "Reachability".
- **The host:** it runs 57ad37bd (SMOKE OK, 08:36 UTC). Heal mode as the deploy read it:
  Default dry run, SDN lab off. CI is green through 4a8b3839 (#2733). 57ad37bd's run was
  started by its push; read it first. The scheduled failure is mutation-nightly #125, which is C4537 (C).
- **C4556, registered and fixed:** C4377's browser flake
  (`test_a_row_that_clears_by_time_leaves_the_count_with_nothing_announced`) failed C2329's
  first gate. The second gate passed unchanged.
  - It never failed locally: alone 8 of 8, under load 6 of 6, the class 25 of 25, and the
    gate's first five files 326 of 326.
  - The cause, reproduced in the store's unit world: a pass that the test's `clear()`
    dropped mid-read pushed its count to nobody, and recorded it as the new holder's. The next
    pass's equal count was then never pushed.
  - Fixed in 57ad37bd: such a pass now holds and pushes nothing. Its control bit. Deployed
    08:36 UTC with SMOKE OK. The store then held and kept Default's page (3 against 3 rows,
    08:37:59).
  - The Count is now 1741 open (B 280).
- **In the session-end commit:**
  - Closed: C890 (measured, no defect).
  - Re-sorted to C by measurement: C977 and C1485.
  - Registered: C4555 (C).
  - Noted: C3835, C3736, C2383, C4556 and C2329's walk.
  - The Count: 1742 open (A 5, B 281, UNKNOWN 134, C 1322).
- **Refused by a hook, not routed around:**
  - C862's HEAD-by-version probe named goldens. C862 stays with the census host step.
  - Twice, a stray empty heredoc into python3. Nothing ran either time; both are recorded as
    slips.
  - Once, a `sed -i` on this handoff. Nothing was written; it is recorded as a slip.
- **Waiting on you (docs/handoff/OPERATOR.md):**
  - New: c2934-harness-image-cache. It needs your words for ci.yml.
  - Unchanged: ci-log-token (expires 2026-12-30), c4546-gate-own-scope, c3006-gate-local-files,
    c2516-local-ci-refs, c3660-gate-message-first, c2239-reload-key, c2522-same-origin-on and
    claude-md-ci-row.
- **Uncommitted on purpose:** the protected-guard work waiting on your words.
  - Changed: scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py,
    tests/test_local_ci.py, and docs/TESTING.md's guard hunk.
  - New: scripts/nmas-worktree.

## The session from 2026-12-15 17:3x UTC to 2026-12-16 09:30 UTC

- **CRITICAL:** none on any network (Needs attention computed live on the host, read-only).
  Default holds 3 warnings: AI troubleshooting's automatic start over its estimate, and s1
  and s2, alerts not classified (the known vIOS lines, C534).
- **Findings worked (your ask: "keep working through open findings"):** every commit went
  through the gate in its own scope and was pushed. Every product change was deployed with
  SMOKE OK. Details are in the session's report.
  - feb60fa4 and 50c235db: C3047 narrowed and C3528 fixed. A paused rollout keeps its place
    across a restart.
  - 356d8025 to 71569e90 (six commits): C1944 fixed. Every network-keyed reader value is
    keyed by the network's id, expanded first, then contracted.
  - c64ee440: C2403 fixed (a count over the whole range is asked once).
  - ab0d91fc, ac9d41d9, 4c615062, a031bb96: C3594, C3592 and C1721 fixed, and C3660's
    pre-gate half done. All laptop tooling.
  - 5f659bed and ab88fddc: C2364. 21 tests now press the control they assert is drawn. The
    rest were surveyed and each is pressed somewhere, so the row closes in the session-end
    commit.
  - b1abbe48: C2654 narrowed (a read run records the controller's Python). Its walk waits on
    the kit.
  - f17581cb: C2026 narrowed (a rate limit never meters toward a host on a gone switch).
  - 6363b345: C2820 fixed (heal's fix kinds and refusals say each kind in words).
  - 3e79e300, b38ad98e, 47ab46e4, 4b4879ab and da760b96: C4234 narrowed. About 140
    register codes were taken out of refusals, heal steps, checks, job health's remedies, and
    readers' and templates' words. Two tests now hold the readers, job health's checks and
    remedies, and every v2 template's own words to the screens' code pattern.
  - 5b9b1756 and d19f82ad: C3290 narrowed. Self-healing's switch-on name is drawn in your
    zone, and the manual quotes the times its screens now draw locally.
  - C3056 widened: three more board-fidelity records are checked by nothing.
- **The host:** it runs da760b96 (SMOKE OK, 09:01 UTC). Heal mode as the deploy read it:
  Default dry run, SDN lab off. CI is green through ffcaa288 (#2707); #2708 (da760b96) was
  running at the handoff. The scheduled failure is mutation-nightly #125, which is C4537 (C).
- **Closed in the session-end commit:** C2364, C2328, C2646 and C3070. Notes were added to
  C551, C2908, C2739, C454 and C3290.
- **Waiting on you (docs/handoff/OPERATOR.md):**
  - New: ci-log-token. The CI-log token expires 2026-12-30; renew it before then.
  - Unchanged: c4546-gate-own-scope, c3006-gate-local-files, c2516-local-ci-refs,
    c3660-gate-message-first, c2239-reload-key, c2522-same-origin-on, claude-md-ci-row
    (C4026), and the history read (C977, C2916).
- **Uncommitted on purpose:** the protected-guard work waiting on your words.
  - Changed: scripts/nmas-gate, scripts/nmas-local-ci, tests/test_nmas_gate.py,
    tests/test_local_ci.py, and docs/TESTING.md's guard hunk.
  - New: scripts/nmas-worktree.

## The session of 2026-12-14 13:01 UTC to 2026-12-15 17:3x UTC

- **Written late:** VS Code crashed at 05:52:58 UTC, so the 09:30 UTC handoff was missed. This
  section covers the session up to 17:3x UTC. The full one follows at 2026-12-16 09:30 UTC.
- **The crash, C4546 (B):** a gate started from the editor's shell caps the editor's own scope
  at 11.1 GiB, and a wave's overrun made the kernel end VS Code with the gate. Every gate now
  starts in its own `systemd-run --user --scope`, and a RAM watchdog runs. The durable fix is
  in nmas-gate, which is protected: **c4546-gate-own-scope in OPERATOR.md, waiting on your
  words.**
- **Findings worked (your ask: "keep working through open findings"):** each gated, pushed and
  deployed where it was a product change. Details are in the session's report.
  - ee2408b0: C3291 fixed.
  - da0d60a2 to 04b73069: C3290 narrowed across about a dozen commits, with two fixed forward
    (3853fb3e, 2e5a248d, C4542).
  - 261bb2df: C1822 fixed.
  - d08c702b: C3562 fixed.
  - 962c0f51 and 67f98e9d: C3594 narrowed.
  - 494cc486: C3590 narrowed.
  - 1604816c: C2517 and C2497 closed on CI #2680.
  - 3071716c: C4543, the hourly heartbeat check that queued about 2,000 Loki pieces ahead of
    every other read, now reads two devices at a time. Closed on twelve checks measured on
    the host.
- 56aa53fc: C2806 narrowed (a device attached to an incident folds its symptoms under it),
  gated in its own scope and deployed with SMOKE OK. The walk waits for an incident with an
  attached member; none is open.
- **Registered:** C4545 (UNKNOWN: Mercury's wider Loki callers) and C4546. C4544 was closed
  as not a defect.
- **CI:** green through 3071716c (#2681), which is the host's release.
- **Waiting on you (docs/handoff/OPERATOR.md):**
  - New: c4546-gate-own-scope.
  - Unchanged: c3006-gate-local-files, c2516-local-ci-refs, c3660-gate-message-first,
    c2239-reload-key, c2522-same-origin-on, claude-md-ci-row (C4026), and the history read
    (C977, C2916).

## The session of 2026-12-13 18:55 UTC to 2026-12-14 09:30 UTC

- **CRITICAL, read on the host at 08:03 UTC:** none, on any network. Default holds 4
  warnings: AI troubleshooting's automatic start at 698% of its estimate; s1 and s2, alerts
  not classified (the known vIOS lines, C534); s2, "something is wrong, and its configuration
  matches intent". Heal mode as the deploy read it: Default auto, SDN lab off.
- **Scheduled failures:** mutation-nightly #125, now C4537 (C). The weekly measurement ran
  and ended red on 136 new open verdict survivors in five functions (`dhcp_leases.committed`
  62, `drift_check.run_drift_check` 46, `attention_record.present` 22, two others 3 each). Its
  canary died whole. Registered, not worked, as the standing rule says, unless you direct a
  campaign.
- **Findings worked (your ask: "keep working through open findings"):** every product commit
  gated (14 steps, full scope), pushed, deployed with SMOKE OK and walked on the host
  read-only. Details are in the session's report.
  - 48185c4a to c70d387a, de1e8c15: C1476 in five parts (a new device of a retired name
    inherits nothing of the old one's: rotation, credential age, restarts, drift, halts,
    cards, the Ask tab, interrupted operations); c1476-halt-retired's recommended option
    taken.
  - 7e2c738e, e1d7850a, 322ca644: C3082 and C3529 (Capture's record, Add the read-only
    account and the SDN configure run as jobs; a job's end listed until opened), and C4531
    (a running console run is one row under In progress, not two).
  - 1cc6e653: C2522 narrowed (a write from the address people open Mercury by counts as
    its own); turning the check on is c2522-same-origin-on, yours.
  - 5941d4a7: C1993 (a page opened for one network names no other network's device).
  - 53af6843: C2816 and C2390 (a probe's alert folds into the device it probes); C3023
    narrowed.
  - 25c6cf21: C2324 (a network never inherits Default's fleet dashboard).
  - 88a90c14: C2686 (SDN › Switches draws each switch's ports). The SDN lab's controller has
    no switch attached now, so it has nothing to draw yet.
  - 73c6c800: C3720, C3836 and C3198 (a device's collector side reads each stream's data and
    the collector's log; a fix a person ran is in the incident's timings).
  - 1e34a00e: C1531 (a ZTP device that fetched its config never reads as not having asked).
  - be82d608: C4536, the two defects the C3198 walk found (a run after the incident's close
    is not its attempt; Decided says when a person's run started). Walked: the cleared
    incident and a fixed one whose run came 2,848 s after its fix now draw no attempt.
  - 56ddf783: C2874 (a self-healing proposal names each device folded into its incident,
    can't tell). Default's one proposal has none folded in.
  - 5da0e3d8: C3067 (Diagnose… offers "A telemetry stream is lost"; a lost stream's row
    whose diagnosis was not read opens it). Walked: the card plans it for all 7 Default
    routers (5 reads each, 0.14 s at most); the 5 switches are refused by name, their intent
    declaring no subscription. A deviation from artboards I and J (a third choice in their
    pattern), logged.
  - f694cd2f: CI #2635 and #2636 fixed forward. 658e13ef, bdb318c0, fda584ee and
    233a0208: C3594 narrowed (test speed only; the last, the device-loop scan, beside two
    shared-parse scans 21.5 s to 19.0 s, nothing to deploy).
- **Measured and noted:** C4532 closed (mutation-nightly's late start was GitHub's); C3841
  re-measured (no held incident has an approved plan run now, so its last measurement waits
  for the next one); C3166's request log read (since 2026-12-10, only the deploy's smoke
  check on a just-started process waited over 2 s). Registered C: C4533, C4534, C4535,
  C4537.
- **Waiting on you (docs/handoff/OPERATOR.md), unchanged:** c3006-gate-local-files,
  c2516-local-ci-refs, c3660-gate-message-first, c2239-reload-key, c2522-same-origin-on,
  claude-md-ci-row (C4026), and the history read (C977, C2916).
- **Register:** 1757 open (A 5, B 297, UNKNOWN 140, C 1315), down from 1768. CI was green
  through 828d60dc (#2657), the host's 5da0e3d8 (#2655) included; #2658 (233a0208, tests
  only) was running at the handoff. The host runs 5da0e3d8.
- **Next:** C3291 (History › Query's times drawn by the server in your zone): sized this
  session at more than an hour. Surveyed: `_history_ask_parts.html`'s `when` (24 uses in
  `_history_ask_logs.html` and `_history_ask_metrics.html`) and `zone` (one column head) move
  to the viewer's zone through `routes/v2.py` `clock_words`; a span and the 'dty' form need
  modes `CLOCK_FORMS` and nmas_v2.js `clockWords` lack, and 'dt' reads "22 Oct 13:00" where
  `clock` reads "Oct 22 13:00", a visible change. It retires nmas_logq.js's `times` and
  `timeText`, so tests/test_history_ask_logs.py's `TestOneZonePerView` (three tests, one of
  them duktape on `timeText`), its legend regex and its browser test's zone read change, and
  tests/test_local_times.py's `BROWSER_WRITTEN` loses `data-lq-when`; a removed duktape case
  takes a Test-Weakened trailer. Then the next open B row.
- **Uncommitted, by design:** scripts/nmas-gate, tests/test_nmas_gate.py, scripts/nmas-worktree
  and docs/TESTING.md's row (C3006), scripts/nmas-local-ci and tests/test_local_ci.py (C2516):
  protected guards, waiting on your words.

## The session of 2026-12-12 15:40 UTC to 2026-12-13 09:30 UTC

- **CRITICAL, read on the host at 08:3x UTC:** one, on Default: "2 devices (s1, s2): 2
  alerts: Critical syslog received", since 07:53:50 UTC. The lines are the known vIOS
  `%LINK-2-INTVULN` on Gi0/2 under the IP SNMP process (s2 07:53:07, s1 07:54:26). That is
  C534, parked as LAB and already put to you (OPERATOR.md), so nothing new was registered.
  At 05:47 there was no CRITICAL, and Default held 8 warnings:
  - r1 to r4: "OSPF adjacency to s3 went down 1 time in the last day" (the grammar walk of
    03:40 UTC, C4504).
  - AI troubleshooting at 667% of its estimate.
  - r2: "changed outside Mercury, 6 times". This was unchanged since the 05:07 removal probe,
    so C4520 holds on a real run.
  - s1 and s2: alerts not classified.

  Heal mode as the deploy read it: Default auto, SDN lab off.
- **Scheduled failures:** only mutation-nightly #124, already C4481.
- **Findings worked (your ask: "keep working through open findings"):** every product commit
  gated (14 steps, full scope), pushed and deployed with SMOKE OK. Details and the earlier
  commits are in the session's report.
  - a1f34bd5: C1660 (a switch's printed VLAN range and intent's VLANs one by one are one
    set).
  - 68d87ebd: C4504 narrowed (the grammar walk stops when its network stops answering).
  - c27e5fc6: C4315 (a control a live update turns off is drawn off at once).
  - 39c223f9: C924, your state design of 2026-10-26: after a one-device deploy, each
    device's saved config is compared with the newest earned fleet snapshot; all at it is no
    row, a device that differs is named. Not yet seen live: Default's last decision earned
    one.
  - da748722: C1458 (a save naming a device it could not read never earns a snapshot).
  - b7177b0c, f6b8acc0 and a24341a4: C3594 narrowed three times; test speed only, nothing
    to deploy. tests/test_source_index.py went from 28.2 s to 13.0 s, with the survey's
    answer identical over all 1,322 files. The dict-key scan now reads the shared parse
    (29.5 s to 26.1 s beside two other shared-parse scans).
  - 16306335: CI #2628 (da748722, browser2) fixed forward. Its live-updates-stopped browser
    test found the stopped server's port answered, which looks like another process taking
    the freed port (a self-connect was ruled out by measurement). The test now holds the
    port once its server closes. Logged in C2229's flake log; #2629 was green.
- **Measured and re-sorted:** C3602 (the read-only account probe on r1, r3, r6, r8: no router
  INCOMPLETE, every one FAIL on the telemetry reads, `mac` unmeasured everywhere) and C1892
  to C; C3529 to B (the read-only account's Add preview, about 54 to 91 s in one request at
  900 devices); C3642 and C3587 to C (earlier). Noted: C1468, C2239, C1230, C2860, C3660.
- **Waiting on you (docs/handoff/OPERATOR.md):** new: c2239-reload-key (a planned Reload of r3
  from its page, so the served SSH key is read before and after) and c3660-gate-message-first
  (your words for nmas-gate to run the message checks before its suite). Unchanged: the
  history read (C977, C2916), the guard changes C3006 and C2516.
- **Register:** 1768 open (A 5, B 311, UNKNOWN 142, C 1310). CI was green through f6b8acc0
  (#2631).
- **Next:** C3594's remaining scans, counted in smaller batches under the 300 s process
  bound with the parse-counting plugin, kept at ~/mercury-runs/parsecount/parsecount.py
  (`PYTHONPATH=<that folder> scripts/nmas-test -p parsecount -n 0 <files>`); then the next
  open B row.
- **Uncommitted, by design:** scripts/nmas-gate, tests/test_nmas_gate.py, scripts/nmas-worktree
  and docs/TESTING.md's row (C3006), scripts/nmas-local-ci and tests/test_local_ci.py (C2516):
  protected guards, waiting on your words.

## The session of 2026-12-11 17:25 UTC to 2026-12-12 09:30 UTC

- **CRITICAL, read on the host at 08:42 UTC:** none, on any network. Default holds 4
  warnings, down from 19 at 07:48 UTC: the 15 rows for self-healing incidents of 2026-11-08
  were closed incidents pruned from their store (C4519, fixed and deployed in f8d78d21). The
  four left: three recurrence rows (r2's "changed outside Mercury, 10 times" is Mercury's own
  removal probe, C4520, fixed for the next run; s1 and s2 raising alerts not classified) and
  AI troubleshooting over its estimate.
- **Scheduled failures:** only mutation-nightly #124, already C4481; no new row.
- **Findings worked (your ask: "keep working through open findings"):** 1808 open at the
  start, 1784 now (A 5, B 324, UNKNOWN 152, C 1303). Every product commit was gated (14
  steps, full scope), pushed and deployed with SMOKE OK; the host runs 83e42965 since 09:09
  UTC and nothing waits to deploy. Details in the session's report.
  - 7f0ba7a4: C1987, C1986 (the AI adapter retries a provider failure that processed nothing,
    and says so on the call's record; the irreversible tier's hand check logged).
  - b75330c0: C2194, C2244 (Revert intent puts back a removed list item or block; a shut
    interface's RIP and RIPng losses are expected effects).
  - 42f95481: C3046, C3831, C2869, C3586, C2954, C2754 fixed; C1557 measured.
  - f734b23f: C1540, C1566, C1957, C3179, C4449 fixed; C2546 measured.
  - 2cb809a7: the removal probe's second-group examples, for C4516's measurement.
  - 32e0e1c8: C4516 (a rollback puts back the access group or IPv6 traffic filter a new one
    replaced: measured on r2 and s1, the second replaces the first), C2870 (the three ACL
    removal shapes measured exact on both platforms, so W7's ACL is now a Tier 2 proposal), and
    C3026, C3641, C3518, C3517 measured on r2.
  - 655fd113 (docs): C3858 (r7 reaches the collector by intent's static default via r6: not
    a defect) and C3516 (privilege 1 misses nothing on IOS) measured, C3642's level-1
    reading, and the new rows C4518, C4519 and C4520.
  - f8d78d21: C4519 (a closed incident pruned from its store past the 200 kept reads
    cleared on Incidents, its page and Needs attention; deployed 08:41 UTC and walked: the
    15 rows left).
  - 83e42965: C4520 (the removal probe records its run as Mercury's own, so its lines never
    raise "changed outside Mercury"; deployed 09:09 UTC, not yet walked: no probe was run so
    near the backup window); C4521 registered (the replace and revert probes have the same
    gap).
- **Device work this session, outside the backup window and never on s3:** the removal probe
  on r2 and s1 (scratch lines, running config only, restored and compared, never saved), the
  read-only account probe on s1 and r2 (reads; the commands it expects refused are answered
  at once), and read-only captures on r2, s1 and r7.
- **C2681 stays open, measured:** IOS refuses every address form of `show ipv6 neighbors`. The
  fix needs an interface operation in the AI read set, and three released schemas name the
  operations (a new version of each), so it was held back.
- **GitHub CI:** green through f8d78d21 (#2601, read 09:10 UTC); #2602 (83e42965) was
  running, so check it and the session's last docs commit's run first.
- **Next:** C4521 (record the replace and revert probes' runs as the removal probe's now
  are), and a removal probe run on r2 to walk C4520 (its lines read as Mercury's own).
- **Waiting on you (docs/handoff/OPERATOR.md):** unchanged from the last session (the history
  read for C1458, C977, C2916; the guard changes C3006 and C2516), and the Update button's
  first full press.
- **Uncommitted, by design:** scripts/nmas-gate, tests/test_nmas_gate.py, scripts/nmas-worktree
  and docs/TESTING.md's test_nmas_gate.py row (C3006), scripts/nmas-local-ci and
  tests/test_local_ci.py (C2516): protected guards, waiting on your words.

## The session of 2026-12-10 16:42 UTC to 2026-12-11 09:30 UTC

- **CRITICAL, read on the host at 09:00 UTC:** none, on any network. Default holds 3
  warnings and one of Mercury's own: AI troubleshooting at 405% of its estimate, s1 (10
  times) and s2 (24 times) raising alerts Mercury has not classified, mutation-nightly #124
  (C4481); #2585's CI warning and s1's "matches intent" row have cleared. **Read at 07:5x
  UTC:** none either. C4484's false s1 row has
  cleared. Default holds 4 warnings and one of Mercury's own: background AI troubleshooting at
  405% of its estimate; s1 (9 times since 12-10 16:03 UTC) and s2 (22 times since 16:41)
  raising alerts Mercury has not classified; s1 "something is wrong, and its configuration
  matches intent" (since 07:44 UTC); mutation-nightly #124 (C4481).
- **Scheduled failures:** only mutation-nightly #124, already C4481; no new row.
- **The deploy fix (the operator's first ask):** the in-app Update was held by design until
  the root-owned updater ran the terminal deploy's gates. It now runs both (the SDN-loop
  refusal and the page smoke with its rollback) as the service user, and Update offers the
  next pushed commit again (C2339, e95dc2bd, installed and walked as root on the host). **Its
  first full run is a verified person's press: yours.**
- **The register review (the second ask):** 123 rows closed or merged, 217 corrected; 2026
  open became 1901. **Then findings worked (the third ask): 1808 open now (A 5, B 339,
  UNKNOWN 162, C 1302; C2213 moved from UNKNOWN to C by reading).**
- **Commits, each gated (14 steps, full scope) and pushed; every product commit deployed with
  SMOKE OK.** In order (details in the session's report):
  - e95dc2bd (C2339, the Update button), e718f948 (the register review), 5916422f, 844c74b4
    (C2782, C2101, C1962, C2849, C2103), f7221ee0 (C3915 and ten more), 8fb2be8e (C3085,
    C3080), 8916a1e0 (Lab 9's three Ryu apps: C3925, C3929, C3938, C3936), 7b74d1eb
    (C3926 and seven more), 3d3292b8 (C4274, C2564, C2521, C3060, C2055, C3231), 5317f64e
    (C1705 and eight more), 5e18796d (C3145 and six more; its updater host step run),
    c03d1ec7 (C1811).
  - 476ee330: C1759 (a long diff line no longer widens History), C2100 (persist and rotation
    record inside their holds), C2188 (a stopped stream's onset is when it stopped), C1581
    (the heartbeat page writes exactly the ticks it shows, named at the confirm), C2028 (a
    standing Needs attention row keeps when it began), C3547, C3105, C2222, C2060, C4517
    closed; C1993 and C2916 narrowed.
  - da4b7c38 and 8c49d940 (the host runs 8c49d940, deployed 08:15 UTC): C2241 closed: GitHub, or a network's own remote, not answering is
    a line under What was checked, never a Needs attention row; an error either answered
    with stays its row.
  - 40549798: C1765 closed as measured (the test order it measured to fail passes; the store
    is put back after every test).
  - 1e744d6c, 76c466ed, c50db0cc and the session's last commit: the handoff, C2229's flake
    entry, C2879 closed as overtaken (the backlog list its failure needed is empty since
    C2820), C2408 closed as measured (the Self-healing tab's Auto preview draws in 0.13 to
    0.21 s at every width, against its 10 s wait), and C2226 and C1937 merged into C2229's
    flake log (one failure each, none since in six weeks).
- **GitHub CI:** green through 76c466ed (#2589, read 09:00 UTC); #2573's red (5916422f) was fixed forward by
  844c74b4. #2585 (8c49d940) failed once in browser2 on
  `test_show_commands.py::test_boards_c2_and_f_in_a_real_browser_stay_inside_their_cards[f-1366]`
  ("assert 0 >= 3", no cells drawn; 12 of 12 locally, its first failure, logged in C2229); its
  rerun passed (attempt 2, green). The host's "GitHub's CI failed 8c49d9405f" warning,
  read at 08:3x UTC, had cleared by 09:00 UTC. Check #2590 (c50db0cc), #2591 (77b26f5c) and
  the last commit's run first; every commit after 8c49d940 is docs only, so the host runs
  8c49d940 and nothing waits to deploy.
- **A CRITICAL came and went:** "Critical syslog received is alerting on s2" was held on
  Default from 08:32:50 UTC and gone by the next read at 08:3x UTC; not investigated further
  in the session's last hour (its alert history is under Monitoring › Alerts).
- **Waiting on the operator (docs/handoff/OPERATOR.md):** repo-history-read (C1458, C977 and
  C2916 need a read of a repository's history that the agent's hook refuses by name;
  recommended: an `nmas-config-read --log` mode), c3006-gate-local-files and
  c2516-local-ci-refs (each changes a protected guard: your words in `Approved-By:`), and the
  rest of the queue. Still yours from before: the 59 pending package upgrades, C2518's second
  layer, C3424's third fix, C4026's CLAUDE.md lines, the Lab 9 apps not on the kit, C3060's
  kit fix, the kit's OOB address note (C2564), the device dashboard import (C2125), C4516's
  device measurement, a waiting proposal for C2499. Heal mode reads auto on Default and off on
  SDN lab (state only).
- **Uncommitted, by design:** scripts/nmas-gate, tests/test_nmas_gate.py, scripts/nmas-worktree
  and docs/TESTING.md's test_nmas_gate.py row (C3006), scripts/nmas-local-ci and
  tests/test_local_ci.py (C2516): protected guards, waiting on your words.

## The session of 2026-12-08 09:3x UTC to 2026-12-09 09:30 UTC

- **CRITICAL, read on the host at 08:30 UTC:** one danger row, C4484's false one ("The last
  restore intent to s1: done, and its verify did not pass", since 2026-12-07 02:21 UTC). Its
  fix is live (2ec830fc), but the row reads the receipt stored before it: acknowledge it, or
  let the next clean restore to s1 clear it. There are 9 warnings: AI spend over its estimate,
  no baseline since 12-01, three held deploy saves (12-01), and four heal can't-fix rows
  (since 12-08 15:51 UTC).
- **Scheduled failures:** mutation-nightly #124 (C4481) and coverage-nightly #72 (C4507),
  both already in the register; no new row.
- **The commits, each gated (14 steps, full scope) and pushed. Every one that changed the
  product was deployed with SMOKE OK; the host runs f31a6b5c.** In order (details in the
  session's report):
  - 419c2c63 to 7cd35c41: C2388 and C2847 (a refused commit shows its REFUSED lines first),
    C4502, C4503, C3191, C2406, C3866 and C3867, C2971 (Withdraw an acknowledgement on
    History), C2628, C4395, C3334 and C3203 narrowed (the logs tail records Loki's arrival
    delays), C4508 (A: a router's empty VLAN 1 row no longer reads as a VLAN database),
    C3498, C3402, C3073 (eleven scripts act on `--help`).
  - 9fe74acc: C2763 (device-write path, reviewed): a rollback no longer sends a negation
    measured to do something else on that platform; it leaves the line, says `incomplete`
    and names it.
  - 7828865f, 6d535d4b, bfaac8c7, ea1757bb: C3854, C1362, C2726, C1713, C2662, C4509, C2643,
    C2663, then the fix forward for CI #2560 (red 02:48 to 04:00 UTC: a unit test ran a real
    container), then C2622, C2567 (the heal's bounce spares protected ports), C2618, C2653.
  - 94a398a2: C3783 with C2867 and C847: after every test, the store outside the lists is put
    back, so one test's records never decide another's (the worker-order CI reds).
  - d2664389, f31a6b5c: C2710 (the deploy plan's conformance table draws both sides);
    C2723 (the blast radius reads IPv6), whose host walk found C4511 (a device reached over
    IPv4 was cut when only its IPv6 path went), fixed forward and walked again: 0 of 12 cuts
    moved; C3927 (a Linux host's `systemctl status` and `journalctl -u` reads); C2627.
  - 961db023: C4112: the close rulings' nine surviving heal mutants each meet a test (M3i
    equivalent, its reason kept).
  - edc52e87 (the first end commit): C2697 re-sorted to B, measured on the host: 6 of 928 log
    lines reached Loki more than 10 s late (largest 23.6 s), and flap detection's cursor skips
    such a line.
  - C4510 closed (28ba1e79; tests and the register only, nothing to deploy):
    a survey of unit shards a to g found no test that reaches `docker`. A first shim, on
    every child's PATH, was refused by the gate on browser1, because
    tests/test_check_deployed_patches.py needs `docker` absent. So `docker` is now shimmed
    only where a child's own PATH holds one: a test that starts a real container is refused
    on the laptop as in CI, and an absent one stays absent.
- **The NMAS host was restarted (C1533)** at 05:40 UTC on kernel 6.8.0-151; everything came
  back. 59 non-security package upgrades are pending: scheduling them is yours.
- **GitHub CI:** green through f31a6b5c (#2566). Check the runs for 961db023, edc52e87,
  28ba1e79 and the handoff commit first: a red there stops new work until fixed forward.
- **Waiting on the operator:** nothing new this session. Still open: kind-field-widen, grammar-replace,
  archive-first-approve and the rest of the queue; `ack-withdraw` (C2971 can withdraw the
  2026-11-11 acknowledgement of `heal:hi-126fa0771352` if it was not stale).
- **Register:** 2026 open at 08:57 UTC (A 9, B 420, UNKNOWN 232, C 1365), from 2048 at
  01:28 UTC.

## The session of 2026-12-07 09:3x UTC to 2026-12-08 09:30 UTC

- **Sixteen commits, each through the gate and pushed, and live (859d47e2 deployed 08:21
  UTC, SMOKE OK; the host now runs 22537db7, below).** In order:
  - The grammar walk (C4434, C4390, C4487, C4490, C4491; c3b8d329 to ffa2d360): a place
    whose help does not come back is skipped, a late Ctrl-U waited out, a session the device
    closes skips its place, one closed between writes is a lost session and the preview says
    so. Shipping the grammar is still BLOCKED (OPERATOR.md#grammar-replace).
  - C4324 (6627d617): a call its caller stops is recorded in the caller's words.
  - VLANs (C1691, C4486, C4488; 83eb5697, 5d127118, cf12fb59): a VLAN's removal is a Mode B
    shape, refused while anything uses it; a rollback never removes a VLAN the switch holds,
    nor one a VTP server keeps outside its configuration.
  - C2850 (0eb3995c): a self-healing row is its incident's, and the row a person points into
    keeps its place.
  - C4135 (7c6a53a4): SDN's Analyse card says when its snapshot is over an hour old.
  - C2490, C2696 (6a6b6763); C2443 (e91155fa): a can't-fix never told says so; a BGP finding
    lacks only the reads not interpreted; a device held for a person and an incident closed
    after its team was told are notified.
  - 7c83c4f3: C4493, C4494, C4495, C3002 (nothing says a network is halted; findings name
    their problem plainly; History counts a local sign-in).
  - 9f44a711: C2796, C3833, C3832, C1556, C3522 closed, C2440 built (a bounce restarts
    nothing; a read runs beside a hold; a cable end found by type; alike log lines fold). Its
    first gate refused on a test still holding a device to keep its read away (C3832's
    premise); four tests corrected (three inverted by the operator's words, one premise
    corrected).
  - a26e8caa: C3568 (a held save records no golden), C3891 (one investigation per moment's
    failures), C3512 (the read-only account's ping card in Settings), C4017 (a port's plan fix
    closes only its port's incident), C2774 (every action writes its NetBox journal entry),
    C2438 (journal entries never hold a network's delete), C2843 (a half-down dual-stack
    adjacency is never ruled up). Its gate refused twice: a deploy test whose verify
    recorded nothing (premise corrected) and two preview tests asserting only their answer
    (strengthened).
  - 859d47e2: C4080 (an interface-less alert is a port's own only when it fired on that port's
    line), C3741 (the recovery's connect bound 55 s and the classifier's lookback 150 s,
    measured), C4106 (a plan cut off mid-run no longer holds its incident's direct run), and
    C2440 closed on its host run (the secret-storage checker passes: 0 unclassified, 2,042
    before).
  - 22537db7, after the end commit e4c97e0b: C2383 narrowed. The notifier's email bound is
    12 s, about 2.5 times the slowest of the host's 116 relay sends (4.76 s); a webhook keeps
    its 30 s placeholder (`WEBHOOK_TIMEOUT_S`) until its first sends measure it. Gate green,
    deployed 09:09 UTC (SMOKE OK), so the host runs 22537db7.
- **GitHub CI:** green through 859d47e2 (#2539); check the runs for e4c97e0b and 22537db7
  first, since a red there stops new work until fixed forward.
- **The one CRITICAL row on the host is still C4484's false one** ("The last restore intent to
  s1: done, and its verify did not pass", since 2026-12-07 02:21 UTC). Its fix is live
  (2ec830fc), but the row reads the receipt stored before it: acknowledge it, or let the next
  clean run to s1 clear it.
- **Measured and settled without code (register only, in this session's end commit):** closed
  C3742 (overtaken), C2400 (overtaken), C3183 (answered), C3939 (overtaken), C2496 (answered:
  the host kept no collections from 2026-10-29, and B4 builds from Collect's snapshots);
  re-sorted C2406 and C3191 to B (a pack's History carries 22 whole addresses, all labelled on
  the way out, and one two-word actor both masks send as recorded), and to C: C3414, C2788
  (every network on the host keeps a local inventory), C2793 (892 reads records read in
  0.09 s), C3069 (no lab device logs its commands), C2065 (0 over-cap refusals in 39,319
  calls) and C2104 (checked 12 equals the inventory's 12). C2776 tried (it needs a NetBox
  network); C2856 re-read (no code repository fetch has run yet); C2088 and C3888 noted with
  their reads. Raised C4500 and C4501 (both C).
- **Waiting on the operator:** OPERATOR.md#gate-refusal-reason (C2388, C2847: the fix is in
  scripts/nmas-gate, a protected guard) and OPERATOR.md#claude-md-ci-row (C4026: the CLAUDE.md
  lines are there for approval); OPERATOR.md#grammar-replace stands.
- **Next:** C2406 (History's timeline misses keys for 21 of its 46 sources; it needs a
  per-source key map and one debounce across many events, so a design first), then C3191's
  fix (a person field labelled whatever its shape; the irreversible tier, its hand check
  logged).

## The session of 2026-12-06 09:3x UTC to 2026-12-07 09:30 UTC: read this first

- **The operator's two requests of 2026-12-06 are built and deployed:**
  - C4470: a refused command offers Configure it… or Cancel, one approval (67e2a3a3).
  - C4471: Monitoring › Profile's Recommended configurations, the archive first, one press to
    add it to the devices missing it and deploy (5a66e20f); slice 2, a profile section's
    devices missing it deploy from its row (38f0f06a). Its second shape (a section the profile
    lacks) has no case in the lab and was decided against on board recommended-configs-2.
  - Waiting on the operator: the first live Approve (OPERATOR.md#archive-first-approve), r2's
    archive, which also lets Restore run on the router.
- **Restore intent (C4469) is on the device page (4ff5437a) and was run live on s1:**
  - Run 2 (22:10 UTC): "not a valid config file" → C4474, C4475 (the version line).
  - Run 3 (23:18 UTC): five passes never converged → C4476 (read as refused), C4477 (the
    device's own forms: boot markers, ACL numbering) and C4478 (what the device holds and
    intent cannot, kept).
  - Run 4 (01:40 UTC, 92bc4d11): markers and ACLs converged; banners failed from `^C`; the
    device's archive holds 0x03 → the ETX change (012928e8).
  - Run 5 (02:20 UTC): RESTORED, at intent, 0 passes, banners kept, the golden unchanged
    (record restore-run-s1-20261207T022145Z.json on the host). C4477 closed.
- **Keep device (C4375) is on the device page** beside Restore intent…, the operation card
  (6decdbf8, deployed 03:38 UTC). Its preview read on the host for s1 and r2: each changed,
  at the device once kept, a deploy sending 0 lines, 2 and 3 items kept from committed
  intent. Its confirm is walked only by tests (it commits intent): the first live Keep is
  the operator's to press, from either device's Overview.
- **The incident card offers the choice (C4469 item 4, aa16e5d5, deployed 04:39 UTC):** a
  configuration-drift incident needing a person, its device departing from intent by the
  Overview's own Intent check, offers Restore intent… (primary) and Keep device…, each opening
  its card on the device page, the lines masked in Details. The Overview's lines fold one
  level down (board A): 91506213, deployed 05:07 UTC.
- **C4481 closed (542732b4):** the attention tests keep their own acknowledgements, so
  mutmut's clean run passes. mutation-nightly #124 (12-06 21:33 UTC) failed on it before the
  fix; the next weekly run shows whether it holds.
- **C2842 closed (4b303690, deployed 06:19 UTC):** every live row a person ticks, opens, types
  or chooses in carries a key, so a refresh with a row arriving above keeps their state on its
  record (65 elements in 34 templates; tests/test_live_rows_keyed.py holds the shape).
- **C2330 and C4451 closed (00f48650, one commit, deployed 06:54 UTC):** every YAML read goes
  through libyaml's safe loader (`modules/yaml_load.safe_load`, 39 calls); measured on the
  host, Default's committed intent reads in 0.07 to 0.13 s, so no per-tree cache. A plan card
  draws a list's change as a sequence, so a swapped or re-added ACL entry is never
  "unchanged". The first gate refused on the new scan's disk walk (test_source_index); fixed
  to `tracked()`.
- **C4450 closed (b4ba2204, then its review's fix-forward 7a7a2714, both deployed 08:03
  UTC):** a plan's new list item is shaped as the parser writes one (an IP SLA, VLAN or track
  by its number, an address family by `afi` or `family`, with the fields its template reads),
  so a plan adding an IP SLA or an IPv6 address family renders. Its independent review found
  a HIGH in b4ba2204 (`static_routes.ipv6` set whole replaced a device's IPv6 route in intent
  while the merge-only deploy kept the old one), so b4ba2204 was never deployed alone; the
  fix-forward refuses any step into a static route, reads each list's key from
  `intent_layers.KEY_FIELDS` and its defaults from the parser's `ITEM_DEFAULTS` (the
  duplicated purpose the review blocked on), and fixes the LOWs. Its re-review read all seven
  fixed and found a HIGH older than the change (a step into a list of lines appended a mapping
  printed as a line), fixed in the same commit.
- **C4484 closed (2ec830fc, deployed 08:33 UTC; the host runs it):** the host's one CRITICAL
  row, "The last restore intent to s1: done, and its verify did not pass", was false: run 5
  restored and verified, but Restore's receipt recorded its verify with no `ok` and its last
  stage as where it stopped. New runs record both rightly; the old receipt keeps its row until
  a later clean deploy or restore to s1, or the operator acknowledges it (reason: restored and
  verified, the receipt recorded it wrongly, C4484).
- **C2322 closed, overtaken:** every device tab redraws on its source's announcement (Logs
  within about 5 s of a new line).
- **CI reds, each a browser flake, each failed job re-run green:** #2514 (aa16e5d5, browser3,
  Firefox out of memory, recorded on C3020); #2517 (00f48650, job c, the assistant's scroll
  test: a person's scroll event and a redraw in the same frame, C4483).
- **Registered:** C4479 (C), C4480 (C), C4481 (closed), C4482 (C: a new ACL by a field step
  has no `type`; its render is refused, fails closed), C4483 (UNKNOWN, then C once measured), C4484 (closed);
  C3692's second CI red (rerun green).
- **CI:** green to 020512f6 (#2522, 09:07 UTC), through 2ec830fc (#2520), the sha the host
  runs. Only this handoff's own CI correction follows it; read its run first.
- **Next:**
  1. Read CI on the last pushed sha first; a red is fixed forward before new work.
  2. C4483 is now C, recorded and not worked: 0 failures in 40 runs on the laptop (08:43 to
     08:49 UTC) against its one CI red. If CI reds on it again, work it then.
     - Run it outside the namespace, in CI's interpreter, under the test lock (9 s a run):
       `env NMAS_DATA_DIR=<an empty scratch folder>
       ~/.local/share/nmas-py312/bin/python -m pytest -q -p no:cacheprovider <the test>`.
       Through `scripts/nmas-test`, Firefox cannot start and the test skips.
     - The design read from the code: the race needs a second redraw of the same step landing
     between the test's `scrollTop = 0` and its scroll event, since the test pauses before
     the next step. Do not set `stick` from `nearBottom` at `htmx:beforeSwap`, because a
     panel made shorter while at the foot would then stop following. Keep the scrollTop that
     `toFoot` set, and at `beforeSwap` in the conversation clear `stick` only when the
     scrollTop is more than `NEAR_PX` above it, which means the person moved up.
  3. C4434 (B): the grammar walk ends at the first stalled help (`cli_grammar_probe.walk`,
     the `Unclear` branch); a stalled branch should be skipped and the line confirmed clear
     before the walk goes on. Measure first on r3 or r4 how IOS-XE 17.6 leaves the line after
     `show bfd neighbors interface nve ?` (never s3).
  4. The operator's live presses are still waiting: the first Approve of Recommended
     configurations (r2's archive), the first Keep device, and acknowledging C4484's old row.

# Earlier: Restore intent built, reviewed and hand-checked; not yet run on a device (2026-12-06, 09:30 UTC)

## The session of 2026-12-05 19:35 UTC to 2026-12-06 09:30 UTC

- **Restore intent (RESTORE_OR_KEEP_DESIGN item 2, C4469) is built as an operation; no route
  calls it.**
  - Slice 1, the preview: 7f867f2c.
  - Slice 2, the run, the responder's own serving gate, and B asked of a whole replace:
    05715fb8.
  - An independent review read slice 2 as NOT SAFE as first built. Each finding was fixed in
    4a05883e, and ten controls were shown failing. The four high findings:
    - H1: a refused rollback was confirmed anyway;
    - H2: the only copy of the configuration before was deleted on failure;
    - H3: a device without an archive had no timer, so Restore is now refused there;
    - H4: the raw configuration was in the answer.
  - The serving gate's irreversible-tier hand check: 36 mutants and a canary, all killed, two
    by new tests. Commit f413cb92; docs/TIER_HAND_CHECK.md, 2026-12-06.
  - CI is green to 4a05883e (#2495). f413cb92's run (#2496) was in progress at 09:04 UTC;
    read it first next session.
- **Nothing is deployed after 75570d95** (the host, since 04:32 UTC). Everything after it is a
  test, a document, or Restore code no route reaches. Deploy it with the next real change.
- **First, the operator's two requests of 2026-12-06 (09:3x UTC), in this order:**
  1. **C4470:** "If a command is blocked by configurations such as archive, the process should
     prompt the user letting them know and give them the option to configure it or cancel the
     command. If approved, the configuration should be done automatically."
     - Survey the members first. Known now: Restore's archive gate, heal's bounce 13f
       (`bounce.archive_refusal`, which tells the person to edit `archive.path` and deploy by
       hand), and the probe's timed legs.
     - Build one declared table of prerequisites, each with its intent key and its check.
     - Configure it adds the prerequisite to committed intent and deploys it through the one
       pipeline (preview, confirm by hash, verify, rollback, record). Then the command is
       asked again. Cancel sends nothing.
  2. **C4471:** "The coverage profile should include recommended configurations like archive,
     syslog, etc, and give users a 1 button click option to add them to intent and deploy."
     - Monitoring › Profile and Coverage gain recommended sections, archive first.
     - Each missing section gets one press that adds it to intent and deploys it to the devices
       missing it. C4470's Configure it is the same code path for one device.
     - The confirm by hash stays (CLAUDE.md, "Every device-changing operation").
     - Industry need first, then a mockup signed off before the screen changes.
  - With r2's archive added this way, Restore can run on the router too.
- **Then, in order (C4469's owed list):**
  1. L2: the hold ends while the device's timer may still revert. Its shape is the replace
     probe's `settle` (wait out the timer's end and `SETTLE_BOUND_S`, then poll until nothing
     is pending), moved into `ReplaceSession` so the probe and `apply` share it. After it, read
     once and record what the timer did. It is a device-write change and takes its own review.
  2. L1: a fetch from an `ip address dhcp` interface is refused though the preview passes. It
     fails safe. The fix is the preview reading the device's live addresses.
  3. A first live run on the switch s1, which keeps an archive, called from a harness in a
     planned window, never s3. The router r2 has no archive, so Restore is refused there.
  4. Slice 3: the route, its gates, the buttons on boards A, E, G and I, and the manual page,
     compared with the board.
- **Earlier this session, deployed in 75570d95:** C4457 (94a42de6); the fork's leftovers
  (d3108d01, C4459 to C4462, C4455, C4456); the replace probe (C4463, d4ab4988); CI reds fixed
  forward (C4464 9e45a183, C4254 8ec5fdfa); the probe's first runs (C4465, C4466). After it,
  pushed: C4467 (b37f2aa8) and the probe's second runs with the board signed off (01029685).
- **The host, read 07:44 UTC (00:44 Denver), via LAN:** Default's Needs attention has 9 rows,
  the worst a warning, so no CRITICAL. No scheduled job is failing.

# Earlier: the UX fork joined main and is live (2026-12-05, 19:30 UTC)

## 2026-12-05 18:53 to 19:35 UTC: read this first

- **The UX fork is in main and deployed.** The operator, 2026-12-05: "Merge the fork into
  main".
  - Merged forward as a8d41d6f (no conflict). Its message carries the merged commits'
    trailers, and five `Bypass:` lines for skips whose line numbers moved in the merge.
  - CI passed (#2483), then `nmas-deploy --to a8d41d6f9 --wait` deployed it: 655f74e4 to
    a8d41d6f, running since 19:28:48 UTC.
  - Smoke OK: health at a8d41d6f; its five pages 200; the journal has 0 tracebacks; heal modes
    unchanged (Default dry_run, SDN lab off).
  - All 45 `/v2` links Home draws answer 200 on the host.
  - The local-account preflight was not run: the config-reads hook refuses it, as before.
- **Next, the fork's costs as findings on main:** C4456 (the taller pages), the three slices'
  unbuilt parts (docs/UX_FORK_ASSESSMENT.md, "What was not built"), C4457 (the Map's whole page
  for a network that no longer exists; the fix is in `topology_v2.page()`), and C4455. C4452
  closes once they are worked. The worktree `<home>/nmas-worktrees/overnight-gui` can be
  removed once nothing more is wanted from it.
- **C4458 closed:** coverage-nightly's #69 started 2026-12-05 12:38 UTC (05:38 Denver) and
  succeeded. GitHub's scheduler started it nearly nine hours late; the workflow was not
  disabled.
- **The laptop's stray headless Firefox (pid 31744) was closed** at the operator's request. A
  kill was refused by snap's AppArmor profile, so it was closed through WebDriver BiDi's
  `browser.close` on its own debugging port.

## The session of 2026-12-04 18:32 UTC to 2026-12-05 09:30 UTC

- **The UX fork is built and assessed.** Steps 9b to 13 landed on `ux/redesign`, each gated and
  pushed: 9b 945c284b, 9c 67270224, 10a 5b415a1e, 10b aad7cd09, 10c 78dbf4fc, 11a 2b0d03e2,
  11b 0bd68ec8, 11c 1ca8336c, 12a 842038c2, 12b 4d3f9fbf, 12c d0e3ec40, C4454's fix 68970900,
  12d and 12e 1eaed5d4, main merged forward ca34366c (CI green, #2474), step 13 296ec7be,
  C4457 measured 7a79069e (CI green, #2476), C4455's diagnostic a2cb5fff, C4457 surveyed
  610f444c (the branch's head). The
  worktree is `<home>/nmas-worktrees/overnight-gui`. Nothing on the branch is deployed, and main
  holds none of it.
- **Waiting on the operator: the fork's verdict.** docs/UX_FORK_ASSESSMENT.md on the branch,
  written for the operator, recommends joining main. The decision, and the merge, are the
  operator's.
  - Navigation: the sidebar goes from 17 items to 10, a device's tabs from 8 to 5, and
    Settings' tab rows become one menu.
  - Settings: a network's page goes from 83 controls and 5,794 px to 22 controls and 2,091 px.
  - Safety: the route gate table is identical on both sides, and the device-operation code
    changed in words only.
  - Costs, measured: Home, a device's Configuration tab, Settings › Network and Connections are
    taller (C4456), and three slices left parts unbuilt.
  - Where it was measured: the suite's planted lab, 57 pages both sides draw.
  - The shots and measures are in `<home>/Documents/nmas-reports/ux-fork-assessment/`.
- **CI on the fork was red for six runs while every local gate passed (C4454):** at 1366 px
  the Platforms tab's Remove button ran past its card on CI's fonts after 11a's side menu. CI's
  runs had not been read between slices. Fixed in 68970900, CI green (#2472). Two more rows are
  registered on the branch.
  - C4455 (UNKNOWN): the status dot's test raced once. With the update read delayed 1.5 s it
    passed 3 of 3, so a slow answer is not the cause. Its failing message now names what the
    update slot held.
  - C4457 (B): /v2/topology answers 500 ("UnknownList") for a viewer whose network no longer
    exists, where Settings answers 410. This is on main too, and its fix needs a design first.
    The survey found the fix is in `topology_v2.page()` alone: its region already has a
    handler. The row moves to main's register if the fork is left out.
- **C4458 (main), read again 08:53 UTC:** a second scheduled day is missed (2026-12-05 03:47
  UTC). The workflow file is unchanged since before the last good run, so the next measurement
  is the workflow's enabled state on GitHub (25b20dc6).
- **Main:** OPERATOR.md's fork-ai-chip answered ("keep the AI chip"), this commit; C4458 (the
  coverage-nightly's scheduled run missing since 2026-12-04 04:49 UTC) registered, this commit.
- **The host, read 07:11 UTC (00:11 Denver):** Needs attention's held page for Default: 11 rows,
  all warnings, no CRITICAL row. Scheduled jobs: coverage-nightly silent past 26 hours (C4458);
  mutation-nightly green. Nothing was deployed this session.
- **Next:** the operator's verdict on the fork. If it joins main: merge `ux/redesign` into main
  (never a rebase), its CI on the merged sha, a deploy by the usual bar, then C4456's costs and
  the unbuilt parts. If it is left out: nothing to undo on main.

# Earlier: the UX fork, steps 5 to 9a (2026-12-04, 02:30 Denver)

## The session of 2026-12-04 (UTC): the UX fork

- **The operator's order:** "Approve all, but implement as a fork. The final product will be
  assessed as to whether it joins main or is left out" (on the interface proposal). The work is
  on branch `ux/redesign` only, worked in the worktree `<home>/nmas-worktrees/overnight-gui`;
  nothing on it is deployed, and main is unchanged by it. The plan and its state:
  docs/UX_FORK.md on that branch (13 steps).
- **Landed on the fork, each gated and pushed:** steps 1 to 3 (78524c3a), step 4's Details
  (762ada83), step 5a, Mercury's own health on Settings › System health (b0c96c19), steps 5b
  to 6 (6f693312), steps 7 and 8 (584ec604), step 9a (15bd0433).
- **Steps 7 and 8 (584ec604):** a device's page opens on its health header and five tabs, with
  the command bar; operations open over the page; Intent is drawn by section, each value
  editable in place for a person who may edit; the interface table's State column is an Admin
  switch (Up or Shut, each a plan); a changes tray gathers the section edits (up to 32) and
  builds one plan from them (intent edit, then deploy), previewed and confirmed as every plan
  is. 8b needed no code: the header's Config tile already states the Intent check's answer
  (STANDING_APPROVAL_LOG).
- **Step 9a (15bd0433):** an incident's card draws its lifecycle as a progress rail under its
  title (board incident-rail): the stages it needed, done, current, failed or still to come.
  The stages are the lifecycle's own, not the proposal's five, so the rail and the Timeline
  name one set.
- **Main:** C4453's measured cause (the Cisco VPN, `cscotun0`, drops containers' bridged
  traffic; with it off the harness passes) recorded in the register, this commit. Until buildx
  is installed, gate with the VPN disconnected.
- **Waiting on the operator:** fork-ai-chip (OPERATOR.md): the proposal folded the AI chip into
  Status, and CLAUDE.md's AI cost rule keeps it in the bar; the fork keeps it until answered.
- **Next on the fork:** 9b (the queue beside the case) and 9c (Incidents › Self-healing as one
  control panel), surveyed in `<home>/Documents/nmas-reports/ux-fork-2026-12-03/step9-survey.md`;
  then steps 10 to 13 (docs/UX_FORK.md). The worktree is clean at 15bd0433.
- **The host, read 08:36 UTC (01:36 Denver), via LAN:** Needs attention's held page for
  Default: 11 rows, all warnings, no CRITICAL row; scheduled jobs: none failing. Nothing was
  deployed this session.

# Earlier: the UX fork, steps 1 to 4 (2026-12-03, 02:30 Denver)

## The session of 2026-12-03 (UTC): the UX fork

- **The operator's order:** "Approve all, but implement as a fork. The final product will be
  assessed as to whether it joins main or is left out" (on the interface proposal). The work is
  on branch `ux/redesign` only, worked in the worktree `<home>/nmas-worktrees/overnight-gui`;
  nothing on it is deployed, and main is unchanged by it. The plan and its state:
  docs/UX_FORK.md on that branch (13 steps).
- **Done on the fork:** step 1 (the sidebar's nine destinations, a destination's pages beneath
  it), step 2 (the top bar: one Status menu, the theme under your name), step 3 (the words,
  batches 1 to 4: Remove lines, Accept new host key, emergency access backup, saved config,
  Save all configs, Start intent from saved config, fleet snapshot, shared settings, Save
  running config), and step 4 part 1 (the ten operation cards' Operands and Checks under one
  Details, open while a check fails). Stored data, commit trailers, the AI's prompts and the
  lab tooling keep the old words by design; the words change only where a person reads them.
  Readers and Needs attention's renames come with step 5.
- **Nothing of the fork is pushed yet: the local gate cannot pass on the laptop tonight
  (C4453).** Steps 1 to 3 are STAGED in the worktree as one commit (message
  `<home>/Documents/nmas-reports/ux-fork-2026-12-03/msg13.txt`, first line "C4452 fork steps 1 to 3: the sidebar's nine
  destinations, the Status menu, the proposal's words"); its second gate passed the suite and
  all 418 browser tests, then refused at the container harness step: the laptop's Docker has
  no buildx, so the harness's apptest image rebuilds on every run, and that build cannot reach
  PyPI (containers' name lookups hang). Step 4 part 1 is UNSTAGED on top (its message `msg4.txt` beside it), tested: its
  aimed tests and the cards' browser tests pass, and its control fails exactly the two aimed
  tests. Step 4's next part is surveyed in `step4-part2-survey.md` beside the messages: none of
  the 15 remaining cards fits the macro as it stands. The worktree `fork-index` holds an
  earlier stage of the same staged set; remove it once the fork's commit lands. To resume: fix the laptop's Docker (C4453 is
  yours: buildx and containers' DNS), gate the staged set, then `git add -A`, the aimed tests
  (tests/test_op_details.py and the seven card test files the message names), and gate step 4.
- **A correction to the proposal:** its "Re-key → Change credentials" misread the action (Re-key
  keeps a device's new SSH host key; changing a credential is Rotate). The fork names it
  "Accept new host key"; the operator's assessment can overrule it.
- **Waiting on the operator:** fork-ai-chip (OPERATOR.md): the proposal folded the AI chip into
  Status, and CLAUDE.md's AI cost rule keeps it in the bar; the fork keeps it until answered.
- **Next on the fork:** step 4's later parts (the cards with Checks and no Operands, then
  incidents' and refusals' evidence), then step 5.
- **The host, read 08:08 UTC (01:08 Denver):** Needs attention's held page for Default: 15 rows,
  all warnings, no CRITICAL row; scheduled jobs: none failing. Nothing was deployed this session.

# Earlier: the operator's walk done, the cost diet, the AI's reads by each device's grammar (2026-11-30, 02:30 Denver)

## The session of 2026-11-29 18:19 UTC to 2026-11-30 09:30 UTC: read this first

- **Last, 08:24 UTC (01:24 Denver): Stage 5 step 6 deployed, 4b59693f** (SMOKE OK, Default in
  dry run, 0 tracebacks; GitHub run #2415 on it **success**, read 08:38 UTC; scheduled jobs
  none failing). C4398 raised (C: four pages' own words for a missing integration). Thirteen
  pages say their state as the sentence under the title, no box; `not_read_yet` has a sentence
  and a words form (the first gate refused three pages' own never-read words, the one-home
  scan). What is left of step 6, each with its reason: design/review/index.md. Templates'
  sentence was looked at and not started: its counts are re-read live inside the table partial
  (C516), so a sentence under the title needs the page head to update with it; decide that
  first. Walked on the host after the deploy (read-only GETs, 08:57 UTC): all twelve changed
  pages 200; SDN › Switches still draws its no-export state in a box (C4399, the next step 6
  slice, small). Needs attention on the host at 09:14 UTC: no CRITICAL row; Default 9 items,
  the worst a warning. CI green through #2419 (b3a1a208, the last push).
- **State (read 2026-11-30 ~06:1x UTC).** The host ran **9dac3d02** until 08:24 UTC (SMOKE OK,
  Default in dry run). Main is 462c063b2 (the probe's stop text; a script, not deployed) plus this handoff's
  docs commit. CI green on every run read (#2406 to #2408 and later). mutation-nightly #123
  (Sunday's, 7.5 h late) **success**, the first green since C4355's carried verdicts;
  coverage-nightly green; scheduled jobs: none failing.
- **Deployed today, each through the capped gate:** de8794333 (C4384 a description-then-deploy
  plan runs; C4385 a fix's mode lowered by one press; C4381 the gate's Firefox), e2c7e69a0
  (C4386 plan refusals in plain words; C4383 confidence on every answer; C4387 a fix's repeated
  check collapsed), d8220c83 (C4388 the cost diet and an interface's common changes with no AI:
  the Intent tab's Interfaces card), 794e2c4ac (C4382, C4389, C4391: the AI's `show` judged by
  each platform's captured CLI grammar, narrowed by shape; one retry; prompt v10), 9dac3d02
  (C4397 an answer citing a read that ran is answered).
- **The operator's walk:** done ("walk done"). Step 2 failed and was fixed (C4384); step 8 found
  no way back from Automatic (C4385); the operator set "BPDU guard recovery (any port)" Manual
  19:55 UTC; its repeated check collapsed to version 2 (C4387).
- **Measured:** the assistant's cost (docs/design/ai-cost-diet.md section 1: 64% of a $0.38
  change was manual passages); prompt v10 on the 20 pressed cases, graded blind against v6
  (Opus 14/4/1, Haiku 8/3/8; $0.0141 and $0.877; $0.90 of the operator's $6 spent in all;
  report outside the repository, ~/Documents/nmas-reports/assistant-eval-2026-11-30/REPORT.md).
- **The PC froze from memory at ~20:13 UTC** (three agents testing at once). The rule since,
  in memory (agent-concurrency-memory): every test run and gate through
  `flock ~/.cache/nmas-test-run.lock` and a capped scope (`scripts/nmas-workers --beside`, or
  `~/Documents/nmas-reports/capped-gate.sh … -- scripts/nmas-gate …`); at most two agents, one
  a builder; nothing under 14 GiB free. Every gate after it ran capped, peak about 9.5 GB, no
  OOM.
- **Open, for the next session:** C4390 (the probe's stops: intermittent; the next stop's
  masked text is now recorded by itself); C4395 (a browser test missing under the gate's load:
  its miss now prints what it saw); C4392, C4393, C4394, C4396 (C, recorded); the NetBox
  source-of-truth plan parked by the operator (no work until they say).
- **Waiting on the operator:** next week's plan, drafted (docs/plan/week-2026-11-30.md), for
  their review; OPERATOR.md has nothing else open.

## The night of 2026-11-29, 00:3x to 09:30 UTC

- **State (read 07:4x UTC, 00:4x Denver).** The host runs 02cf9b51 since 07:45 UTC (gate
  green; SMOKE OK; every page 200; 0 tracebacks; Default in dry run). Main is 02cf9b51 plus
  this handoff's docs commit. GitHub CI green on every push from 598161e8 to 2f20ec68 (#2388 to
  #2394); #2395 on 02cf9b51 was running at the handoff: read it first. Register: 2064 open (A
  9, B 455, UNKNOWN 283, C 1317). Scheduled jobs: coverage-nightly ran in the last 26 hours,
  success; mutation-nightly's last run #121 (2026-11-22) failure, its next Sunday 14:00 UTC
  today, the first with C4355's carried verdicts and the 42 equivalents listed.
- **The assistant (C4371, 02cf9b51, deployed 07:45 UTC):** every answer states the model's
  confidence out of 100 (its basis on hover, "not stated" when absent or unreadable), a plan's
  card shows it above Approve and offers Ask another model…; three reviews SAFE. Its own gates
  found two real races in the chat (C4376: a turn drawn twice, or left "working") and the
  missing AI mark, all fixed. Prompt v7 has had no provider run: the operator's decision.
- **The operator's answers of 2026-11-29 (OPERATOR.md, each entry's Answered line):**
  mutation stays weekly; the 42 equivalents listed (598161e8); the carried-verdict rules in
  TESTING.md (598161e8); any port fix may be Automatic once a verified person approves it,
  its risk stated (C4366, b43dd08a, deployed); no model routing, a confidence score out of 100
  on every answer, Ask another model… at approval (C4371, see below); back-to-working's two
  items cleared; the break-glass export done; the CLAUDE.md edit given to the agent once the
  operator approves the lines (C4367), the capture tool an allowed reader (C4368), Restore
  intent the one exception to merge-only (all fb513011).
- **Landed and deployed:** Keep device (C4375, 14f6be15: five reviews, six rounds of the hand
  check; no route or screen yet), with C4370 (a refusal printed the value it refused); the
  port rule (C4366, b43dd08a). The host runs the sha in STATE-LINE.
- **CI's two reds tonight, both fixed forward:** #2387 (C4369, a rollout test left its run
  going past teardown) and #2392 (C4377, the badge's clear-by-time test, C4365's first fix
  not enough: the clock now starts after the store is cleared; a recurrence prints each
  read's time). C4378: Keep's tests had depended on the worker's shared credential store.
- **The operator's walk** (asked 2026-11-29 08:3x UTC): the assistant's approval and
  implementation, eight steps, at the end of docs/handoff/reports/2026-11-28.md. Its one device
  change is r2 GigabitEthernet3's description, put back in step 7. Hold deploys from the walk's
  start until the operator says it is done.
- **The morning's first build, decided (OPERATOR.md#ai-read-forms, 09:1x UTC):** the AI's
  device reads by each platform's own CLI grammar, not a hand-kept list: capture `show ?` trees
  on a real device per platform and image (read-only; never s3), allow a command whose every
  word is a keyword the device offers there or a typed value (an interface it has, an IPv4 or
  IPv6 address, a number, a name from intent), safe pipes only, a short exclusion list for
  heavy commands; plus one retry pass after a refusal; an independent review before deploy.
  The operator's reason: the cheaper models get more value and the calls cost less.
- **Found by the walk's step 1 (08:51 UTC), the morning's first work:** C4382 (B: Haiku and
  Sonnet asked for `show interfaces GigabitEthernet3 description`, not a listed form, so it was
  refused; Haiku then called a device question a manual gap; only Opus picked listed forms; the
  form to be captured on r2 first, then listed; whether a refused read gets one more pass) and
  C4383 (B: a "not covered" answer draws no confidence at all; the chip is drawn only for
  `answered`). No deploy until the operator says the walk is done.
- **Waiting on the operator:** OPERATOR.md#assistant-v7-measure (prompt v7 unmeasured on a
  real model, a spend for the operator to approve); OPERATOR.md#gate-browser-path (C4381:
  the gate's commit step lacks the gate's Firefox, so new browser tests read "skipped" at the
  commit; the fix is parked in ~/Documents/nmas-reports/parked/, needing the operator's words
  because the guard check protects scripts/nmas-gate); Restore's next measurements are
  device writes in a planned window (the agent's under the Phase 7 mode, after the board's
  sign-off); the restore-or-keep board (docs/boards/restore-or-keep.html, uncommitted) waits
  on Restore's measurements.

## The session of 2026-11-28 from 18:19 UTC (11:19 Denver)

- **State.** The host runs 9b67e809f since 21:52 UTC (gate green; SMOKE OK; Default in dry
  run). Main is 112fbc124 (test and docs commits on top). GitHub CI green on every commit
  through 1870cbba0; later runs to be read at the session's end.
- **The operator's two orders of 2026-11-28, both done:**
  - **mutation-nightly:** it never stopped (weekly by the 2026-10-25 rule; C4344,
    OPERATOR.md#mutation-schedule). The report's "ran on its schedule" line built (C4345).
    #121 and #122 read: the same 334 survivors. The campaign worked all six rows (C4346 to
    C4353): 230 killed by new tests, 69 never live, 42 proposed equivalent for the operator
    (OPERATOR.md#mutation-equivalents). The cause of the false survivors fixed (C4355, C4359);
    its text awaits the operator for TESTING.md's guarded section
    (OPERATOR.md#mutation-testing-text). C4354's mask scan fixed (112fbc124).
  - **The assistant model test:** done; the report is
    `~/Documents/nmas-reports/assistant-eval-2026-11-28/REPORT.md` (kept outside the repo: it
    names the lab's devices); the day's report carries its summary. Spent $6.25 of $11 (each
    model inside its cap). Recommendation: Haiku for manual questions, Opus for device reads
    and changes, routed by code; not Sonnet. A routing build waits on the operator's word.
- **Found by the model test and fixed the same evening:** C4356, a deploy could take down a
  device's management interface (every model planned "Shut Loopback0 on r1" and Mercury's own
  preview passed it); now refused at preview and apply, walked on the host.
- **In progress:** Keep device (RESTORE_OR_KEEP_DESIGN item 3) in the worktree
  `~/nmas-worktrees/keep-device`: built, reviewed NOT SAFE (secret values on modelled lines in
  the merged intent; two communities collapsing; inherited values made overrides), its fixes
  being made, then the irreversible tier's hand check, then a second review. Not on main.

## The last hour of 2026-11-28's early session, 07:50 to 09:30 UTC

- **State.** The host runs cd355a7dc, deployed 08:38 UTC on CI #2373 green.
  - The deploy's checks: SMOKE OK, 0 tracebacks, Default in dry run, the SDN lab off.
  - Main is cd355a7dc plus three docs commits: the handoff b2ba09f1c, the register's
    measurements 3a4b0b366 and this line's. Every CI run on them is green (#2374 on cd355a7dc,
    #2375, #2376).
  - Needs attention on the host at 08:40 UTC: no rows, 8 acknowledged, and Mercury itself holds
    the two scheduled-job warnings, as before.
  - The deploy went the CI path again (pre-gate, then a ci/ branch). The laptop's WinBoat VM
    still holds 8 GiB, under the gate's floor.
- **What landed:**
  - Restore or keep's first item, the printed-defaults table (e6e9ad4ed, 2ffcb5442): eight lines
    a C8000v prints when nothing sets them, for the IOS-XE dialect only, are left out of the
    device's side where intent lacks them. That covers Intent-Match (the Intent row, Save All's
    baseline, Reload's gate, the previews, the heal's departure) and the Intent editor's
    departs rows. A first boot from a startup file therefore reads at intent. A changed value
    still departs, and every template-fidelity question still compares every line.
  - The independent review found it UNSAFE. All four findings were fixed before any deploy,
    and the re-review found it SAFE. The biggest finding: `license boot level …` is
    configuration the image's install step sets, so it is left out of the table, against the
    order's list. That decision is logged in STANDING_APPROVAL_LOG.md.
  - CI #2371 went red on the platform-keying scan, which the pre-gate does not choose. It was
    fixed forward in cd355a7dc.
  - C4331, measured in Firefox and fixed (850ab191e): the assistant's panel previewed all 20
    planned answers on every open. It now previews only the newest, and the rest load on
    scroll.
  - Registered: C4340 and C4341, both C and both in the safe direction; C4342, also C: the
    pre-gate does not choose the keying scan behind #2371's red.
  - UNKNOWN rows measured on the host (read-only):
    - C4292 went to C; the 5-second ERROR it exposed is C4343.
    - C4255 and C4217 closed, no defect.
    - C4262 went to C.
    - C4049 measured in part; the kit is left.
- **Waiting on the operator:** the same as below (assistant-v6-cases, automatic-port-scope, the
  break-glass export).
- **Next:** Restore or keep's item 3, Keep device. Seed's parse is merged into a device's full
  intent, keeping `no_shutdown`, secret refs and unmodelled keys, and is previewed by the Intent
  editor's two diffs. Then item 2, Restore (its measurements first), then the board.

## The evening of 2026-11-27 to 28 (to 02:30 Denver)

- **State.** The host runs 72ddb6cde since 07:20 UTC (CI #2364 and #2365 green, SMOKE OK, Default
  in dry run). Main is 71e4ecc86 (docs on top of it) plus this handoff's commit. Every deploy
  tonight went the CI path (the laptop's WinBoat VM holds 8 GiB, under the gate's floor): a
  pre-gate, a ci/ branch, GitHub CI on the exact sha, then main fast-forwarded. Needs attention
  on the host at 07:3x UTC: no rows, 8 acknowledged; Mercury itself holds coverage-nightly and
  mutation-nightly (the first failed on C4090's loop scan before C4090 landed: it clears at its
  next scheduled run; C4339, C4279 closed).
- **What landed** (every sha with its tests and red-on-parent evidence in its message; the day's
  report, docs/handoff/reports/2026-11-27.md, has the list):
  - The Assistant: a model selector (Haiku default, Sonnet, Opus; the egress hand check; reviewed,
    its HIGH and MEDIUM fixed); the senior network engineer (a change is one plan of Mercury's
    operations, approved by hash in the chat; "Mercury has no tool for this" said and recorded;
    reads of named devices; reviewed SAFE); then C4329 (a long change previews), C4334 (no device
    command in its words, narrowed after review), C4332 (a dropped plan says which step), C4330
    (a change request reaches the model though no passage is chosen; review's MEDIUMs fixed),
    and the panel opening empty on the next page in Firefox 156 (C4328).
  - Needs attention: Acknowledged only under its chip; Mercury itself a plain list; r7's failed
    run cleared by the later baseline (C4322); a command plan titled by its plan's name (C4321);
    one slow Loki answer asked once more within a measured bound (C4327, the operator's "How do I
    clear this error?").
  - The sidebar's Self-healing removed; SDN's mode in words, never "HITL" (C4295); C4310, C4305,
    C4300.
- **Waiting on the operator:** OPERATOR.md#assistant-v6-cases (measure prompt v6, about $1 on
  Haiku); OPERATOR.md#automatic-port-scope (C4320); the break-glass export.
- **Next:** Restore or keep's defaults table (Stage 6): its nine lines are measured and where it
  applies is written (docs/RESTORE_OR_KEEP_DESIGN.md, item 1); build it with the independent
  review device-facing comparisons get. Then the register's open B rows.

## 0000000000000000. The night of 2026-11-24 to 25 (17:05 to 02:30 Denver)

- **State.** Main's head is b6688704 plus this handoff's commit (the last code commit is
  78a0599f; those after it are docs and the register). CI on every push from cdd4e46c to
  c46eaf6f, the last read at 08:57 UTC, is red on C4090's loop test alone. Its three loops,
  `_fixit_section.html` F.more and `_inc_proof.html` P.net_zero.lines and P.reads, wait on
  records only the operator can make (OPERATOR.md#c4090-records). Nothing was deployed: there
  has been no fully green CI. The full local suite at c46eaf6f is the same: see the last
  bullets.
- **What landed.** Every item, with its sha, is in docs/handoff/reports/2026-11-24.md, under
  Done. Since 23:40 Denver:
  - C3601 closed: every page job is listed by In progress and reopens.
  - C4260: job ids in page links are shape-checked.
  - C4253.
  - Save, Promote and Set Automatic are bound to what their card drew (C4057, C4050, C4261);
    the retry runs only on the incidents named (`retry.run`'s `only`). Each was reviewed
    independently before any deploy.
  - C2528: EOS, AOS-CX and ProCurve credential lines are masked by position, its tier hand
    check logged.
  - Measured and closed: C4041, C3983, C3986, C4040, C3409. Measured and re-sorted: C4037 and
    C4106 to B, C4048 to C.
  - C3852: a pooled read needs the same named account (a defence: not reachable through
    today's callers, reviewed) (dbeaed3f).
  - C3884: a heal that could not be confirmed still needs proof after a re-decision. It has
    its own flag, `unconfirmed`, and one test, `incidents.needs_proof`, read by the seven
    proof readers. Reviewed; its commit is the night's last code commit.
  - C3977 narrowed:
    - its cap case already held;
    - Gate 2's limits guard given back its test, shown red with the guard off (4d623a2e);
    - the cap's refusals name the next call's cost, not a worst case, with a canary
      (c8feebef);
    - a failed AI start leads its incident's Incidents row (e1d65f16);
    - In progress names a run's declared step mid-apply (8ea80209). The same commit fixed a
      red I caused: tests/test_job_stepper.py's scan depended on the folder's order, and
      94443c71 made it fail in this checkout's order.
  - C2611 narrowed (abaf4b45).
  - C3977's last part (`record` drawn skipped before it ran) is not reproduced from the
    declared steps: mid-run, the plan engine's and a command plan's `record` draw waiting
    (measured 08:27 UTC, on the row). The fix-it agent's own run record would settle it.
- **Register:** 2,030 open (A 9, B 452, UNKNOWN 283, C 1,286), counted at 09:00 UTC (C3778
  closed and C3739 measured at the stop, b6688704). Open A
  and B rows blocking Phase 8: 56, under rule 4's cap of 60 (3 of them tagged Lab 9 or Lab 10:
  blocks), counted 08:27 UTC.
- **Waiting on the operator (OPERATOR.md):**
  - c4090-records and c4090-confirms: the last red.
  - c4075-smoke (new): should `--wait` deploys run the smoke check with the local-account
    flag?
  - claude-md-0230, gui-direction, ci-shards-gate, c2518-runner, c4135-age.
- **Lessons** (decisions-2026-11-24.md, the last eight entries):
  - Read a standing red by its list, not its name.
  - Run the presence scan for any test that reads a page.
  - A review of a new link pattern asks what else uses it.
  - Measure with the caller's own input.
  - A close note is one paragraph.
  - The aimed set for a page's new query field includes tests/test_ai_typed_text.py (the
    cdd4e46c red).
  - A fix's shape copied to a neighbour needs its premise checked there (C4261's own incident).
- **Next session:** C4090's records first (the operator's 13:15 order). Then CI's 10 shards,
  then Stage 5's direction-independent items, each deployed on a fully green CI.
- **Rows read tonight and left, each for a reason:**
  - C3884 was built at the end, not left: see What landed. Its review's three low items are
    C4263 (C).
  - C3911: a moved switch-on line's batch words and guard 8's grace. C3909 keeps "the
    problems open at the press" by design, so the change is to recording and grace, inside
    the batch.
  - C2490: a late can't-fix notice can start AI analysis calls, a cost decision.
  - C4262: the card's per-line reads, to be measured on the host.
  - C2717 and C3002: each needs a vocabulary or wording choice first.
  - The Lab 9 apps' A rows (C3925, C3929, C3936, C3938): their corrected copies are outside
    the repository, and Lab 9 work waits for the operator's go.
- **The full suite at c46eaf6f**, the night's last code included (local, six workers,
  confined, started 08:39 UTC): **1 failed (C4090's loop test), 32,211 passed, 432 skipped in
  695 s.**
- **The full suite at dbeaed3f** (local, six workers, confined, `NMAS_TEST_TIMEOUT=1500`,
  started 07:58 UTC): **1 failed, 32,207 passed, 432 skipped in 700 s.** The one failure is
  C4090's loop test (its three loops); the browser tests skip confined, and CI runs them. The
  first run, at 788388cb, was stopped by the default
  300 s whole-run bound at 34%, with no failure in the 11,290 tests that had finished.

## 000000000000000. The evening of 2026-11-24 (15:45 to 17:05 Denver)

- **Landed (each pushed, CI running):** C3157 a run reopened by its record (bd03b81d); C4034
  the summary's one duration (c3c54925); C4033 the strip's open count (f66333ff); C3489 the halt
  card's link (4ced67a8); C4032 Fixes' condition words (167650fa); C3505 the analysis's score
  in words (ca752e6f); C3506 the removal refusals in words, measured on the host first (no
  stored decision held the probe command; efd41a92, C4248 C); C3550 the kinds toggle's preview
  (f04946ff); C3093 a held device's proposal card (c2c0cc00); C3716 Persist's bottom line
  first (2a156cc8); C3464 the AI refusals' amounts through `money.exact_usd`, its tier hand
  check logged (a6687f9a: the canary and 11 of 21 died, 10 words-only survivors are C4249 C);
  C4247 the amounts outside the AI modules (d8e21ab6); C3485 History › Export's days in the
  viewer's zone (47660ae6).
- **Fixed forward (CI reds I caused):** two draw-only tests (7ff73264), C3506's words in four
  more tests, a device name in a comment, and a scratch path holding the home folder's name in
  this file since 24946278 (fe2c0867), Persist's details' keep key (4592f81f). Lessons in the
  decisions file: the presence, device-name and publication scans go in every aimed set that
  touches UI or product text; for a change of words, grep every test for each old phrase.
- **The full suite at 21b5766c** (local, six workers, confined, 17:30 Denver): 1 failed (C4090's
  loop test alone), 32,100 passed, 425 skipped (the browser tests skip confined; CI runs them).
  Two earlier local suites found the reds since fixed forward (a3cbe893, 72cfe886, 21b5766c).
  Main still waits on C4090 alone for its deploy. Since: C3714 (8219d709), C3713 (d7433e78),
  C3416 (fa18bbfa), C3581 and C3723 closed as measured (77478119, 3f43e9ad).
- **Since 18:00 Denver:** C2851's decision half (dd27d674: History redraws on a decision; the
  mark's half waits, measured: its own redraw takes the press's answer, the same root as C2405);
  C2735, C2762, C4086, C3121, C3494, C3988, C3963 closed as measured or overtaken; C3480 Who is
  told's answer below its Save (251b870a); C2878 the reach runbook's read words name its ends
  (d713c298); C3087's card half (7f3fd20e); C4035 narrowed (b5841ec7: the canvas folder its
  shot needs is not on this laptop). Waiting on design or a browser: C3703 (htmx disables the
  submitter first), C3482 with C3545 (the "…" modal), C3856 (a signed card's structure),
  C3002 (the operator's wording), C2696 (BGP captures, C2414).
- **Since 18:30 Denver:** C3651 (2b6bfcaa), C3982 (d855813a), C2461 (dc1518d1), C2393 a
  stopped detect pass is a job-health row (b3b866f2); C2371 and C2377 closed as overtaken (the
  heal and notify are built); three pins fixed forward (f1507630). Full suite at f1507630: only
  C4090's test. C2796 waits (its fix touches guard 13e's planned spans; review owed); C2490 is
  a policy choice (email a late can't-fix, or record it not sent); C3884 and C2774 sit on the
  heal's decide path and NetBox writes. Register: 2,087 open, B 500.
- **The scan set** for every UI or wording change: `~/mercury-runs/ui_scan_set.txt` (the
  manual, fidelity, presence, device-name, publication, walk, details-keep and other scans).
- **Next rows:** C3087 (a read's stored answer linked from History), C3713 and C3714 (the device
  page's two answers to one question), C4223's design, C4248 and C4249 (C, recorded).

## 00000000000000. The afternoon of 2026-11-24 (14:00 to 14:55 Denver)

- **Work until 02:30 Denver** (the operator, 13:25): never end a turn before 02:30, never stop
  to report, summarise or ask; progress in the day's report; questions in OPERATOR.md with the
  item BLOCKED. START.md and the week plan say so; the CLAUDE.md line waits as paste-ready text
  in OPERATOR.md#claude-md-0230. Never ask in a dialog (memory: no-dialog-questions).
- **Blocked, each in OPERATOR.md:** c4090-confirms (C4090's records need two confirms only a
  verified person gives; a walk sheet offered), ci-shards-gate (the gate's shard constants are
  a protected guard the 10-shard words do not name), c2518-runner (scripts/nmas-local-ci is a
  guard path; the patch is `~/mercury-runs/c2518-runner.patch`), claude-md-0230.
- **Landed:** Stage 2 DONE (587 s at 10 workers; serial and parallel agree, C4222 closed,
  cf819581). Stage 5: the audit's cause 7 (a chart's unchanged poll keeps its zoom, 6438b246),
  cause 8 measured not a defect (1bad9c09), self-healing's "departed" in "differs" words
  (f8080e46, reviewed SAFE; the manual's four are C4243). Stage 6, C3601: Show commands' and
  Ask the device's runs (1719cad2) and the logging path's test (c3da65e8) listed by In progress.
  A rows: C3862, C3863, C4109, C4110 closed as measured (fixed earlier, tests pass today);
  C4111 fixed (bad5a051, reviewed SAFE; C4244 B from it); C3864 closed with its missing test
  (82c212e2); C3880's page half (4e60db80). Main is red only on C4090 (CI #2102 on fad30e81).
- **A rows left:** C3424 waits on the operator's scan (fix 3); C2239, C139, C551 and the Lab 9
  Ryu rows (C3925, C3929, C3936, C3938) need device measurement or hardware; C3601's last
  callers (adopt, the golden capture batch, an app's deploy) each need a page to host its job
  (adopt's form is a dialog fragment); C3902's fuller version is "after the demo".
- **Since 14:55:** C4244 (7511a554); the landing's union merge corrected, C4226, C4228, C4230
  closed (902954d8: a union keeps a line one side deleted; resolve the register by the
  patch's side next time); C4184 closed (11fd8d43); C4235 Go on once (f3cdf251) and C4245 the
  rollout's Continue once (e1569b25, 5c9e2d77), both reviewed SAFE; C4210 the save check's own
  4 MiB cap (df96a07c); C4212 not a defect, folded into C4213, C4213 measured to C (e1c59b3b,
  e7e0e31d); C3103's two hidden tests run (c4c20c8b; the same shape found nowhere else);
  OPERATOR.md#c4135-age asked.
- **Next:** C4223's design (the pointer's keep: go down to the control once the pointer left,
  without redrawing the opened record; a browser investigation of why Right moved); C3464
  (amounts in the AI gateway's refusals through `money.usd`: about 30 lines, the irreversible
  tier's hand check owed); then B rows by user impact.

## 0000000000000. The operator's decisions of 2026-11-24, 13:15 Denver

They supersede the 11:50 deploy order below (decisions file, 13:15 lines, the words verbatim).
- **No fast lane: it is retired. No deploy until CI is fully green.** CI #2102 on fad30e81 is
  red only on C4090's loop test (coverage and every other job green): main's code is ready.
- **1. C4090's records:** make them on the sandbox device through Mercury (outside 02:30-03:30
  Denver, never on s3): main's current code if it can run against the sandbox, otherwise the
  deployed version, checking the records' shape matches what main's loops write today (the
  three loops: `_fixit_section.html` `(F.more or ())` two saved fixes matching one incident;
  `_inc_proof.html` `P.net_zero.lines` and `P.reads`, a Fixed command-plan run with a net-zero
  difference and its reads; C4090's row). Capture them masked (`nmas-config-read --records`,
  2ab64859), add the providers in tests/v2_context.py from them, C4090 green, then
  `nmas-deploy --wait` on a fully green CI. This touches devices: a planned-restart window
  only if a restart is involved; nothing staged on s3.
- **2. CI shards** (authorised in the operator's words, decisions file): ci.yml's test matrix
  and scripts/nmas-shards to 10 shards, each runner at the worker count a 4-core hosted runner
  supports; no other ci.yml change; show the pass/fail/skip counts equal before and after.
  ci.yml is a protected guard: quote the words in the commit's `Approved-By:`.
- **Never ask in a dialog:** a question goes in OPERATOR.md, the item BLOCKED, then the next item.
- Then, as before: Stage 5's direction-independent items (each deployed when green), Stage 6.
  Stage 2 is DONE (587 s at 10 workers; serial and parallel agree, C4222 closed, cf819581).

## 000000000000. The operator's decisions of 2026-11-24, 11:50 Denver (superseded at 13:15)

- **The order:** (1) deploy, C4090 the only allowed failure (decisions file, 11:50 line, the
  operator's words); (2) then make C4090's records on the sandbox device through Mercury on the
  deployed version (outside 02:30-03:30 Denver, never on s3), capture them masked
  (`nmas-config-read --records`), and make C4090 green; (3) Stage 2's serial vs parallel
  counts; (4) Stage 5's direction-independent items, each deployed when green; (5) Stage 6.
- **The deploy target is fad30e81** (12:55 Denver): CI on fa7e5f0a (#2097, the full run) was red
  on C4090's loop test and on the coverage ratchet (roundtrip.py's render-cache `clear()`
  reached by no unit test), so fad30e81 adds that test; 7fa974fa's run (#2099) was the docs-only
  set and is no code verdict (a docs-only commit runs the doc tests alone). Wait for GitHub's
  CI on **fad30e81**, read every job (coverage included), not only the tests.
- (Superseded: wait for GitHub's CI on 7fa974fa.) CI was about 20 runs behind at 12:20 Denver (4 at a time, ~26 min
  each). When it completes, read its failures (`scripts/nmas-ci-log failed`): if the only one is
  tests/test_v2_context_is_drawn.py::TestTheFixturesReachTheState::test_every_loop_drew_or_is_declared,
  deploy with `scripts/nmas-deploy --to fad30e81… --fast-lane "<CI run #, its result: only C4090's
  loop test failed, the operator's exception of 2026-11-24>"` (the fast lane keeps the window,
  preflight and smoke check; `--override-ci-red` cannot carry it: it needs another source
  green). Any other red: fix forward first, no exception for it. Log the deploy in the report.
- **Stage 2:** the under-10-minute target is DONE (587 s at 10 workers on 3f478dda). The serial
  run (one process, for the counts) started 12:20 Denver in an nmas-control tree; its log and
  JUnit file: `serial.log` and `serial.xml` in that session's scratch folder (gone after a reboot: then run it again). Compare its failures with
  the parallel run's (C4090's loop test only): any test failing serially alone is C4222's.
- design/proposals.zip exists (53 MB, 2026-11-23); the proposals are A Workbench, B Inbox,
  C Document.

## 00000000000. The 10:45 session (2026-11-24, from VS Code)

- **The overnight loop is retired** (the operator, 2026-11-24): START.md no longer writes a
  STATE word or restarts at 03:35. Sessions run from VS Code, whose label makes the namespace,
  so the hook's red-green runs and test changes commit. OPERATOR.md#session-namespace answered.
- **Everything that waited landed on main**, one commit per patch, hooks run (decisions file,
  10:45 lines, for each excuse):
  eac546ae c3886 · adfe287a c4207-c4208 · b6454600 c4205 · 2ab64859 c4090-reader ·
  c164dc6b c4195-c4196 · (c4081 already ccbdeceb) · d58e9cb9 c4200 · 96ef2a41 render-cache ·
  ab5f8be4 stage4-assistant · c55c9c54 stage5-settings-descriptions · 12856126 c4229 ·
  c12f21a6 c4228 · 05757d72 c4226 · 35f915d4 c4230 · ad4ac142 c4216 · 0c298581 c2820-held ·
  3d9e4595 c4231 · 73139098 c4232 · 7981f6f5 c2820-departs · 1c65f99b c2820-sdn ·
  480486c2 c2820-settings · 00f1fe69 c2820-ai-words · 500c03c9 c2820-codes ·
  d6c75170 c2820-labels · c285269a c2820-guards · cc2ff86d c2820-tiers ·
  4b3db80c c4234-measured · a64c1d38 c4234 · 41d1cf02 c2820-departs-rid · f430983a c4234-manual
  · edeaf472 c3601-coverage · 6cda46f4 c3601-pathtrace · 51184a35 c3601-fleetchange ·
  f91ba3f8 c3601-rotation · d030f04a c3601-save. Then 8cd85190 (C4234's two test defects the
  full suite found) and **fa7e5f0a** (C4237 to C4239, C3886's final review's MEDIUMs; its own
  device-write review SAFE, review-devicewrite-2026-11-24-c4237-c4239.md).
- `~/mercury-runs/*.patch` are all landed: do not apply them again. The worktree
  `~/nmas-worktrees/rulings-gui-kit` (branch rulings/gui-kit) is at fa7e5f0a, clean, behind main
  by this handoff's docs commit (`git merge --ff-only origin/main` there first).
- **Full suite on d030f04a** (scripts/nmas-control, 8 workers, worksteal, 639 s): 10 failed,
  32,045 passed, 425 skipped: C4090's loops (1), and C4234's two test defects (9), fixed in
  8cd85190 (131 passed). So main is red only on C4090 (OPERATOR.md#c4090-records): no deploy.
- **Browser tests and red-green:** the hook's runner cannot start Firefox (nor
  `nmas-test --allow-unconfined` here); CI's interpreter run directly can
  (`~/.local/share/nmas-py312/bin/python -m pytest`). Show a browser test red on its parent in
  an nmas-control tree with the parent's code and the commit's tests, then write its
  Guards-Existing trailer (the scratchpad's red_on_parent.sh did this; see decisions).
- **A test importing a name its commit adds to an existing module** at module level never
  collects on the parent and no trailer excuses it: import the module, read the name in the body.
- **Next:** read CI on fa7e5f0a (`scripts/nmas-ci-log main-ci`), fix forward any red but
  C4090's; then Stage 6: C3601's next callers (reads and the logging path, scoped in the 09:34
  section below), C4235's measurement; C4240 to C4242 are C.

## 0000000000. The 09:34 session (2026-11-24)

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **The stack's trees:** `~/mercury-runs/tree-stack-33.txt` (with c3601-pathtrace),
  `tree-stack-34.txt` (c3601-fleetchange), `tree-stack-35.txt` (c3601-rotation) and
  `tree-stack-36.txt` (c3601-save). Make the next patch against tree-stack-36; the worktree
  `~/nmas-worktrees/c2820-sdn` holds it staged. land_all.sh now ends
  `c3601-fleetchange c3601-rotation c3601-save` (36).
- **C3601's Save slice BUILT as a patch**, `~/mercury-runs/c3601-save.patch` and `.msg`:
  Save's job passes `page=` (Devices › Save, `job`), the page draws `save_page.job_card`, and
  Save's answer says its end in words. Device-write review SAFE
  (`~/Documents/nmas-reports/review-devicewrite-2026-11-24-c3601-save.md`); its two low
  findings fixed (a heading with no count, 200 for a refused job). Red first, four controls;
  aimed 189 files, C4090's loops the one red. **C4236** (new, C): three fidelity records end
  with stray `</content>` / `</invoke>` lines.
- **The opened mark is not missing:** In progress's Open the result posts `seen_run`
  (C3081) before it opens a page job's link, for a verified viewer; reviews keep raising
  it, it is kept.
- **C3601's scheduled rotation slice BUILT as a patch**, `~/mercury-runs/c3601-rotation.patch`
  and `.msg`: Rotate due devices now's job passes `page=` (Profiles, `rot_job` / `rot_run`),
  the tab draws the run's card (`_rotate_op`, lifted from the card route), and the answer
  carries `scheduled_rotation.outcome` (it said `ok` whatever the run did: a stopped run would
  have been green). Device-write review SAFE
  (`~/Documents/nmas-reports/review-devicewrite-2026-11-24-c3601-rotation.md`); its medium
  finding (a skipping run green) fixed in the patch. Red first, four controls; aimed 295
  files, C4090's loops the one red. **A UI test must press the control**
  (tests/test_presence_only.py): drive the POST, never the module's start function.
- **C3601's fleet change slice BUILT as a patch**, `~/mercury-runs/c3601-fleetchange.patch`
  and `.msg`: the plan's and both runs' jobs pass `page=` (`fleet_change.job_page`, the intent
  page with `plan_job` or `run_job`), the page draws that job's card above the layers (the
  card routes' bodies lifted out, `_plan_of_job` / `_run_of_job`), a paused run says "waits
  for your Go on". `ip.finished` now draws in the walk: its exemption removed and
  EMPTY_IN_FIXTURE_CEILING 325 → 324. Red first, three controls; aimed 210 files, 6,511
  passed, C4090's loops the one red. **Device-write review SAFE**
  (`~/Documents/nmas-reports/review-devicewrite-2026-11-24-c3601-fleetchange.md`); it found
  **C4235** (new, UNKNOWN): a paused run's Go on can be pressed twice.
- **Aimed sets must include tests/test_v2_context_is_drawn.py** when a page job's page changes
  (the walk's providers start jobs): the path trace set did not; the walk starts no trace, so
  it is unaffected, and the fleet change set (on top of it) ran it.
- **C3601's path trace slice BUILT as a patch**, `~/mercury-runs/c3601-pathtrace.patch` and
  `.msg`: the trace's job carries Topology opened on the trace as its page (built by
  `topology_page.qs`), and its answer carries the new `path_trace.outcome` (done "delivered" /
  "leaves the network", stopped "N of M branches not delivered", failed). Its answer was the
  trace's id only, the same red-"no reason" trap. Red first, three controls; aimed 195 files, 6,045 passed, 66 skipped, none red
  (541 s at -n 4).
- **Next:** land the 36 once session-namespace is answered; meanwhile C3601's next callers,
  each as a patch against tree-stack-36, or C4235's measurement. Scoped:
  - **Reads and the logging path** (`modules/nsot/reads.py:1076`, `logging_path.py:386`):
    both open `/v2/show-commands/run/<run>?job=…&list=…` (`reads_v2.show_commands_result`,
    the page a `page=` should name), and both answer only `{"run": id}`: the red "refused:
    no reason" trap. Each needs its own outcome from its record: reads' `summary.by_state`
    (answered / failed / skipped / unknown); the logging path's results (received / not
    received / not sent / unknown). One helper building the link, two outcomes.
  - **The capture preview** (`routes/golden.py:361`, its one caller the device page's
    Capture, `routes/device_v2.py:1052`): a device-page card, so it is `device=` and
    `card="capture"` on the job, `"capture"` added to `device_actions.REOPENS` and `job_card`
    (`capture_card` needs the viewer's confirm part, which `job_card` has no request for):
    larger than the page-job slices.
  - Then an app's deploy (`modules/apps/deploy_op.py:778`) and adopt (`routes/adopt_v2.py:112`).

## 000000000. The 09:06 session (2026-11-24): read this first

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **The stack's trees:** `~/mercury-runs/tree-stack-31.txt` (with c4234-manual) and
  `tree-stack-32.txt` (with c3601-coverage). Make the next patch against tree-stack-32; the
  worktree `~/nmas-worktrees/c2820-sdn` holds it staged. land_all.sh now ends
  `c2820-departs-rid c4234-manual c3601-coverage` (32 patches).
- **C3601's template coverage slice BUILT as a patch**, `~/mercury-runs/c3601-coverage.patch`
  and `.msg`: the check's job carries the Coverage tab as its page, the tab draws the job from
  `job`, and the job's answer says `ok`. **A trap for the next callers:** a page job's finished
  row is green only when its payload says `ok` or has a `state` in `in_flight.PAGE_LEVELS`;
  coverage's said neither, so it would have been drawn red "refused: no reason". In progress
  names a page job by its `kind`, so a kind must be words. Red first, three controls; aimed
  140 files, 4,155 passed, C4090's loops the one red. Nine callers left (the row lists them).
- **C4234's manual pass BUILT as a patch**, `~/mercury-runs/c4234-manual.patch` and `.msg`:
  the manual's 34 code passages in 18 pages and two diagrams' labels (modules/manual_diagrams.py,
  SVGs rewritten by scripts/nmas-manual-diagrams) in words; tests/test_codes_drawn.py's
  manual exclusion removed, its floor now a planted response through `v2_context._Recorder`.
  Red first (the stack's manual: 67 places, the 67 measured), two controls bite; aimed 77
  files, 2,969 passed, C4090's three loops the one red.
- **C2820 item 31 deferred** (decisions file): its text is not recorded, and its candidates are
  in modules/heal/dampening.py (device-write path). **C2820 has nothing else left.**
- **Next:** land the 32 once session-namespace is answered; meanwhile C3601's next caller
  (path trace, `modules/path_trace.py:542`), each as a patch against the newest stack tree.

## 00000000. The 08:22 session (2026-11-24)

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **The stack's trees:** `tree-stack-27.txt` (with c2820-tiers), `tree-stack-28.txt` (with
  c4234-measured), `tree-stack-29.txt` (with c4234), `tree-stack-30.txt` (with
  c2820-departs-rid). Make the next patch against tree-stack-30; the worktree
  `~/nmas-worktrees/c2820-sdn` holds it staged. land_all.sh now ends
  `c2820-tiers c4234-measured c4234 c2820-departs-rid` (30 patches).
- **A stack defect found and fixed as a patch** (`c2820-departs-rid.patch`): item 9's patch
  changed the duplicate router-id row to "differs from its intent" and left
  tests/test_duplicate_router_id.py expecting "departed" (red on tree-stack-26). Earlier
  aimed sets missed it: **aimed runs over 300 s need `NMAS_TEST_TIMEOUT` raised** (the
  default bounds the whole run: 407 files took 700 s at -n 4 with 2400).
- **C2820 item 27 BUILT as a patch**, `~/mercury-runs/c2820-tiers.patch` and `.msg`: Fix kinds'
  chips say who fixes each kind ("Mercury by itself", "A person approves", "No configuration
  fix", "A person only"), the tier on hover; the security row drew "4 never" (a template
  else) and now "A person approves". Red first, two controls; aimed 39 files, 1,624 passed,
  C4090's loops the one red. **C2820 left:** only 31's `dampening` backtick.
- **C4234 measured, UNKNOWN to B** (`c4234-measured.patch`, docs only): the walk's 2,015
  responses draw 17 distinct codes in 11 templates' words; the manual 38 in 18 pages.
- **C4234 BUILT as a patch**, `~/mercury-runs/c4234.patch` and `.msg`: the 17 in words, and
  tests/test_codes_drawn.py over every response the walk reads (a `codes` scan in
  tests/v2_context.py's recorder). Red first (51 places), two controls bite; four tests'
  premises corrected (they asserted the code itself in the words); aimed 407 files, 11,733
  passed, C4090's loops the one red left. Kept outside the
  scan: the manual, the running commit's subject, a console profile's description (hashed:
  changing it asks surveyed devices to survey again; decisions file).
- **Next:** land the 30 once session-namespace is answered; meanwhile C4234's manual pass
  (38 codes in docs/manual), C2820 31's backtick, or Stage 6's rows.

## 0000000. The 07:48 session (2026-11-24)

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **The stack's trees:** `~/mercury-runs/tree-stack-24.txt` (with c2820-codes),
  `tree-stack-25.txt` (with c2820-labels) and `tree-stack-26.txt` (with c2820-guards). Make
  the next patch against tree-stack-26; the worktree `~/nmas-worktrees/c2820-sdn` holds it
  staged (its index is tree-stack-26). land_all.sh now ends
  `c2820-codes c2820-labels c2820-guards` (26 patches).
- **C2820 item 29 BUILT as a patch**, `~/mercury-runs/c2820-guards.patch` and `.msg`: the
  hard stops' labels say what they count ("a flap: times one interface went down or up", no
  "updown", no "sections a heal"). Red first, two controls bite; aimed 34 files, 1,486 passed.
- Kept (decisions file): "Dry run" (the operator's word), item 35's sentence and "golden",
  item 33's check names. **C2820 left:** item 27 (Tier words), 31's `dampening` backtick.
- **C2820 items 32 and 34 BUILT as a patch**, `~/mercury-runs/c2820-codes.patch` and `.msg`:
  no Settings screen's visible text names a register row, a plan section or "the AUTO
  production-readiness gate" (new tests/test_settings_words_name_no_codes.py over every
  Settings screen; Auto's preview checks in test_heal_policy). Red first (12), a control
  bites; aimed 168 files, 4,713 passed, C4090's loops the one red. sdn-settings and sdn
  fidelity records compared by the diff. **C4234 (new, UNKNOWN):** the same codes in 339
  string constants outside Settings, how many drawn unmeasured (its one measurement in the row).
- **C2820 item 26 BUILT as a patch**, `~/mercury-runs/c2820-labels.patch` and `.msg`:
  "Check the certificate", "Token sent as", "VMs whose backups are checked", "Listen
  address". Red first (3), a control bites; aimed 85 files, 3,392 passed, C4090's the one red.
- Kept (decisions file): item 30's hashes (what a confirm binds), the AI classes' names.
- **Next:** land the 26 once session-namespace is answered; meanwhile C2820's item 27 (Tier
  words: check first whether "Tier 1/2" is the operator's or the plan's naming, as "Dry run"
  was), or C4234's measurement (the CODE scan over Needs attention, History, the device page,
  DHCP, SDN and Coverage rendered on the suite's fixtures), or Stage 6's rows.

## 000000. The 07:11 session (2026-11-24)

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **The stack's trees:** `~/mercury-runs/tree-stack-20.txt` (all 20 patches, made by
  applying c4232 and c2820-departs onto tree-stack-18) and `tree-stack-21.txt` (with the new
  one; 22 and 23 with the next two). Make the next patch against tree-stack-23
  (`git read-tree -u --reset <tree>` in a
  fresh worktree, then `git diff --cached --binary <tree>`).
- **C2820 items 15 and 16 BUILT as a patch**, `~/mercury-runs/c2820-sdn.patch` and `.msg`
  (worktree `~/nmas-worktrees/c2820-sdn`, staged): SDN's Needs attention rows and SDN ›
  Responses name the switch (one namer, `sdn_ops_page.switch_namer`, lifted from
  `incident_rows`), the action by its catalogue label and the escalation threshold by its
  setting's title; ids and keys in the row's operands or on hover; the attack row loses
  "C2279:" and its ids. Red first (17 tests), four controls bite; aimed 114 files, 3,429
  passed, the one red C4090's loops. docs/fidelity/sdn.md compared by the diff, one approval
  log line. Not device-write (display only).
- **C2820 item 25 in part BUILT as a patch**, `~/mercury-runs/c2820-settings.patch` and
  `.msg` (same worktree, against `tree-stack-21.txt`; `tree-stack-22.txt` is the stack with
  it): a `setting_label` filter (routes/v2.py, over `settings_page.field_label`) names each
  field in Settings' save notices and a switch preview as its card labels it, the key on
  hover. Red first (3 tests), a control bites; aimed 26 files, 817 passed, C4090's loops the
  one red. docs/fidelity/settings.md compared by the diff. land_all.sh now ends
  `c2820-departs c2820-sdn c2820-settings` (22 patches).
- **C2820 item 25, Settings › AI, BUILT as a patch**, `~/mercury-runs/c2820-ai-words.patch`
  and `.msg` (same worktree, against `tree-stack-22.txt`; `tree-stack-23.txt` is the stack
  with it): an `ai_feature` filter (routes/v2.py, over `background.FEATURES`' words) names
  the feature in Settings › AI's on, off, already-off and caps notices, its Turn on heading
  and the spend panel's Turn off answer, the key on hover. Red first (6 tests), a control
  bites; aimed 79 files, 2,789 passed, C4090's loops the one red. Two fidelity records
  compared by the diff. land_all.sh now ends `c2820-sdn c2820-settings c2820-ai-words`
  (23 patches).
- **Next:** land the 23 patches once session-namespace is answered; meanwhile C2820's items
  26 to 35 (Settings' labels and tier words), or "departed" in self-healing's words; or
  Stage 6's rows. New patches against tree-stack-23.

## 00000. The 06:10 session (2026-11-24)

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md). This
  session's host read was refused too (`Permission denied (publickey)`: no SSH key in its
  environment), so Stage 6's host page times were not measured; not retried.
- **The stack's tree is recorded**, `~/mercury-runs/tree-stack-18.txt` (`git write-tree` of
  the landing worktree's 18 staged patches on 012526a8): new patches are made against it
  (`git read-tree -u --reset <tree>` in a fresh worktree, then `git diff --cached --binary
  <tree>`), and `~/mercury-runs/fidelity_mismatch.py <tree>` lists every fidelity record a
  patch left stale.
- **C2820 item 9 ("departs") BUILT as a patch**, `~/mercury-runs/c2820-departs.patch` and
  `.msg` (worktree `~/nmas-worktrees/c2820-departs`, staged): a device off its intent is said
  to differ, the lines in words (`intent_match.said`, `state_said`), on the Devices badge
  (short, lines on hover), device page, History, capture, Save All denial, Needs attention,
  diagnoses, guard 4 and the decision's words for new records, seven templates, six manual
  quotes, five fidelity records compared again. Red first, three controls bite; aimed 8,712
  passed, the only red C4090's loops. Its act.py change is a refusal's words only; it goes to
  the device-write review with C4232. land_all.sh now ends `c2820-departs`.
- **C4232 (new): the fleet change run and the read-only account rollout drew no stepper while
  running** (the batch deploy draws one over the same engine): **fixed as a patch**,
  `~/mercury-runs/c4232.patch` and `.msg` (worktree `~/nmas-worktrees/c4232-waves`, staged;
  scratch `~/mercury-runs/c4232-scratch/`): deploy_job's recorder lifted out as `track` /
  `track_wave` and its rows as `_live_rows` / `_ended_row`, `waves_card` drawing both runs;
  read_account's `_PROGRESS` and text line gone. Red first, 7 controls; aimed 1,507 passed
  (C4090's loops the one red). Its two fidelity records compared against their own words
  (boards not on the machine) and FC5/R5 logged as one deviation. land_all.sh now ends
  `c4232 c2820-departs` (20 patches; both checked to apply in that order).
- **The device-write review of both: SAFE**
  (`~/Documents/nmas-reports/review-devicewrite-2026-11-24-c4232-c2820-departs.md`). Its
  MEDIUM fixed in c4232.patch: the two runs announce `device_progress` (`ENGINE_PROGRESS`),
  never `deploy_job`, which wakes the `rip` and `endpoints` readers (sessions to every device
  mid-rollout); tested, a control bites. The batch deploy's own case registered as C4233
  (UNKNOWN, its measurement named). Its LOWs are in the report, not worked.
- **Next:** land the 20 patches once session-namespace is answered (land_all.sh order), then
  one full suite; meanwhile Stage 5's human-readable leftovers (the heal record words saying
  "departed" need captured records; SDN catalogue keys; Settings) or Stage 6's rows.
- Items 11 ("start not tracked", the operator's words) and SDN's mode names kept: decisions
  file.

## 0000. The 04:49 session (2026-11-24)

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **C4216 closed in a patch**, `~/mercury-runs/c4216.patch` and `.msg` (worktree
  `~/nmas-worktrees/c4216` on 012526a8, staged): every pressed `<a>`/`<button>` carrying
  `hx-get` (271: tabs, DHCP, SDN, NetBox links) busy on itself by one stylesheet rule (the
  menu row's spinner, C399), and every press that loads another page busy until the page
  replaces it (nmas_v2.js `markNavigating`, never on a download: every attachment route's
  link declares `download`, by a scan). ACTIONS.md corrected (the device menu, the panel and
  the console offer were never "none"). Red on main's stylesheet, six controls
  (`~/mercury-runs/c4216_control*.sh`). land_all.sh now ends `c4216`.
- **c4226.patch had a defect, fixed in it** (found running the 121 browser and v2-script
  files over the stack: tests/test_topology_v2.py's three drag tests red, bisected to c4226;
  the 199-file run had missed that file): its press merge took the topology's drop (a
  script's submit inside `#topo`) and kept the dragged device's `data-dx`, drawing it 108 px
  from its saved place. `pressedUnit` now needs a trusted event and work outside the unit
  (`workOutside`); two new tests, two controls. c4230.patch re-based on it (content
  unchanged). The old patches are `*.patch.before-topology`.
- **Full suite over the stack (16 patches; 12 workers, 765 s): 4 failed, 32,615 passed**
  (`~/mercury-runs/suite/landing3-012526a8.{log,xml}`): test_nmas_workers' two
  unconfined-only cases, C4090's loop (its three, as before), and test_tmp_roots, which
  fails on main too in a session without USER: **C4231, fixed as a patch**
  (`~/mercury-runs/c4231.patch`: the bound asks pytest's `get_user()`; a control bites).
  So the stack lands green but for C4090 (OPERATOR.md#c4090-records).
- **C2820 item 4 (the held rows) BUILT as a patch**, `~/mercury-runs/c2820-held.patch` and
  `.msg` (worktree `~/nmas-worktrees/c2820`): the ratchet now reads the installation's held
  decisions (new fixture `tests/fixtures/heal_records/held_decisions.jsonl`, guards 4, 6, 9;
  on main's attention.py: 3 guard numbers, 2 History lookups); `_held_said` says each in
  words, the guard in the record. Aimed 2,032 passed (C4090's loop the one red).
- land_all.sh now ends `c4216 c2820-held c4231` (18 patches); all apply; the three new
  patches' tests pass on the stack (116).
- Left in Stage 5 item 1: ACTIONS.md's "could reuse it" list (busy-and-in-place actions moved
  onto the stepper as jobs).

## 000. The 03:35 session (2026-11-24)

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **C4226's fix BUILT as a patch**, `~/mercury-runs/c4226.patch` and `.msg`, now based on
  c4229 + c4228 (the tree `~/mercury-runs/tree-c4229-c4228.txt`, a `git write-tree`, no
  commit): `pressedUnit`, `fresh` in `morph`, `loaded` (htmx:load on the drawn unit). Red
  first (4 of 5; the fifth guards the merge), three controls bite. Aimed on c4228 alone: the
  199 files reading the v2 script or serving a browser, 6,428 passed.
- **c4229.patch had a defect, fixed in it** (worktree `~/nmas-worktrees/c4229` staged, patch
  and .msg refreshed): the focused control counted as a person's work, so the update page's
  Check again kept "Still no answer" after the check answered
  (test_update_button's test_a_check_that_hangs_…, red with c4229, green on main and now).
  `holdsWork` skips `ctx.pointed`.
- **C4230 cause 6 and C4223 measured (UNKNOWN to B); cause 6 fixed as a patch**,
  `~/mercury-runs/c4230.patch` and `.msg` (worktree `~/nmas-worktrees/c4230` = c4229 + c4228 +
  c4226 + c4230, the last staged against `tree-c4226.txt`): `keptRevisited` for every kept
  part but the pointer's, `drawnAlike` so a marker never restarts a component. Red first, two
  controls bite. The pointer's keep is left out: revisited, it moved C2841's Right 80 to
  182 px (test_live_marks, the same incident held), so C4223 stays open, measured, needing
  its own design.
  Cause 5 measured: no shift in Firefox (scroll anchoring). Causes 7, 8 unmeasured.
- **The four together (c4229 + c4228 + c4226 + c4230) over the 199 files that read the v2
  script or serve a browser: 6,432 passed, 0 failed** (`~/mercury-runs/c4230-stack-aimed2.log`).
- land_all.sh's order now ends `c4229 c4228 c4226 c4230`. The scratch measurements are
  `~/mercury-runs/c4226_*.sh`, `c4230_*_measure_test.py`, `c4230_controls.sh`.
- **Next:** the plan's Stage 5 item 1 (one shared progress component) or the human-readable
  pass; everything test-changing stays a patch.

## 00. The 02:11 session (2026-11-24): the 02:30 handover only

- Started at 02:11 Denver, 19 minutes before the handover: no full suite, deploy or patch
  started (C4226's fix needs a red test first and the C4228 merge-path interaction, below).
  This file was kept as `docs/handoff/2026-11-24.md`; nothing else changed. **The next
  session (03:35) starts at section 0's Next: C4226's fix as a patch on top of c4228.patch.**
- A second session started at 02:13 Denver: still label `unconfined`, OPERATOR.md unanswered
  (session-namespace, c4090-records); the handover only again, nothing else changed.
- A third session started at 02:15 Denver: the same (label `unconfined`, no answer, origin at
  44af9da6); the handover only, nothing else changed.

## 0. The small-hours session (from 01:02 Denver, 2026-11-24): read this first

- **Still blocked the same way** (label `unconfined`, no answer in OPERATOR.md).
- **The landing stack:** `~/mercury-runs/land_all.sh` applies all ten patches in section 1's
  order onto a scratch worktree (`~/nmas-worktrees/landing`, made fresh on f9ec3f88 each
  time), keeping both sides in the three append-only docs (OPEN_FINDINGS, TIER_HAND_CHECK,
  STANDING_APPROVAL_LOG); write one fresh Count line after (register_count.py). Every patch
  applies; no code conflict.
- **First full suite over it** (`suite/landing-f9ec3f88.xml`, 12 workers, worksteal, 775 s):
  9 failed. Known: C4090's three loops, test_nmas_workers' two unconfined cases. **The stack's
  own six, each fixed in its patch** (worktree staged, patch and .msg refreshed):
  C3886's save-check docstring named r1 and s1 (test_device_names); the assistant's read-loop
  `ask` hid its trigger in `**k` (test_ai_triggers), `assistant_threads._masked` was in no
  masking list (test_url_userinfo_masked), assistant.py not in KNOWN_LOOP
  (test_read_loop_never_read), two masking tests asserted only their answer (test_presence_only:
  now the kept thread, two controls bite), and tab-intent, in-progress and incidents records
  stale (re-compared by diff; one log line, "The Assistant's button is drawn disabled while it
  is off").
- **C3709 closed inside the assistant patch** (the diagram from STEPS as built; manual tests 73
  passed). It is NOT in the second stack run (made before it); its own tests passed.
- **Second full suite over the corrected stack** (`suite/landing2-f9ec3f88.xml`, 780 s): **3
  failed, 32,589 passed**: test_nmas_workers' two cases (pass in a namespace) and C4090's three
  loops, now asked as OPERATOR.md#c4090-records. So once session-namespace is answered the
  patches land green but for C4090.
- **Landing, once a commit can be made:** per patch in order, `git apply --3way --index`, keep
  both sides in the three docs, a fresh Count line, the aimed tests in its .msg, commit
  (`git commit -F`, its first line checked), push; then one full suite; then deploy if C4090 is
  answered. The scratch `~/nmas-worktrees/landing` was removed at 01:55; `land_all.sh`
  rebuilds it on a fresh `git worktree add --detach` (now eleven patches, C4229's last).
- **C4228 measured, UNKNOWN to B** (01:56 session, scratch `~/mercury-runs/c4228_measure_test.py`,
  same harness): an answer a press draws inside a part of a region (the Settings group card is
  no region) is kept in all eight cases; an answer drawn by a press that swaps a REGION itself
  (e.g. _ai_classes.html, _code_repo.html cards) is captured as the server's copy and removed
  by the next merge. Surveyed (`~/mercury-runs/c4228_survey.py`): 117 of 301 presses, in 57
  templates, target a region (111) or live part (6) by id (an upper bound). **Its fix is BUILT
  as a patch**, `~/mercury-runs/c4228.patch` and `.msg` (base cc39f197; worktree
  `~/nmas-worktrees/c4228`, branch fix/c4228, staged): `markUnread`, `answersSeen`, `heldParts`
  keeps an unread answer. Keep test red on cc39f197, seen test bites under a control; aimed
  798 passed. Applies cleanly after c4229 (checked); added to land_all.sh last. At landing,
  move C4228's row to Closed.
- **C4226 measured, UNKNOWN to B** (scratch `~/mercury-runs/c4226_measure_test.py`: a real
  htmx press, its answer set on the region's own beforeSwap): a press in card B swapping the
  whole live region (outerHTML or innerHTML) drops card A's typed text, tick and open state,
  the focus in the field notwithstanding. **Next:** C4226's fix as a patch (a press's answer
  into a remembered region merged, held parts outside the pressed card kept: `mergeSpec`
  ~1125 and `holdWhileEditing` ~480 in nmas_v2.js), its test red first from the scratch shape;
  then C4230. **Watch:** once a region press merges (mergeSpec letting a non-live swap into a
  remembered region through), `captureSwapped` returns early on `nmasMerged`, so C4228's
  `markUnread` must move into that merge path too; build C4226's patch on top of c4228.patch
  and re-run TestAPressAnswerIsKeptUntilSeen. Not started (02:10 Denver, too close to 02:30). The previous handoff is
  docs/handoff/2026-11-24.md (this file at the 02:30 handover; before it, 2026-11-23.md).
- **C4227 closed as measured** (the refresh audit's cause 2): the live merge keeps a tick, a
  radio and a chosen option (Devices through a real `reachability` redraw; keyed rows merged
  directly, changed and unchanged). The scratch test is `~/mercury-runs/c4227_measure_test.py`
  (run by `nmas-control`; it reuses tests/test_live_merge.py's `_merge` and a real page). Its
  Devices case drew no row change, so C4229 was measured next with the same harness.
- **C4229 measured, UNKNOWN to B:** rows inside a `<form x-data>` (Devices' selection form)
  lose every tick, radio and option when one row's text changes (`morph`'s restart,
  static/js/nmas_v2.js ~844, replaces the component whole). **Its fix is BUILT as a patch**,
  `~/mercury-runs/c4229.patch` and `.msg` (base 933f1c08; worktree `~/nmas-worktrees/c4229`,
  branch fix/c4229, staged): `morph` merges a component in place while it holds a person's
  work (`personsIn`, new; `holdsPart`). The new test is red on 933f1c08's script, and a
  control of the select logic bites. Land it after the stage5 patch (section 1's order), and
  add `c4229` to land_all.sh's list.
- Committed only docs (a9d1108d and the commit after); nothing deployed.

## 0a. The late session (from 22:37 Denver, 2026-11-23)

- **Still blocked the same way:** AppArmor label `unconfined`, no answer in OPERATOR.md, so
  test-changing work stays patches. Every patch's code still applies on 1c6d3687; each
  conflicts only in docs/OPEN_FINDINGS.md (checked 23:00 Denver in a scratch worktree).
- **Landed (pushed):** 3e5c9b51 (C4222's History case: the `planted` fixture keeps the AI call
  record in its own folder; reproduced red then green), d5d966d1 (C4184: three scans once a
  process, each answer compared equal: readers 22.4 to 5.9 s, manual references 18.6 to 14.1 s,
  source survey 48.2 to 24.8 s), 1c6d3687 (C2974 fixed: dns_blacklist's TESTING.md item 1;
  C4225 closed, measured: the request lines land, the host had one page visit in 400 hours),
  bb7fdb14 (C4184: the v2 walk parses each template once, 58.4 to 50.0 s), b5ce81b7 (C2820:
  the bare-identifier backlog 11 to 0, History's AI-call and notification rows), b0afda01
  (C4222's last case: conftest puts the device-holds store back per module; five modules'
  children left 22 interrupted-operation rows on every later Needs attention page).
- **C4222 now waits only on C4200's patch**; after it lands, one serial run confirms the
  serial and parallel counts match (Stage 2 item 1).
- **Main's CI still red** on C3886's test_heal_act and C4090's three loops (the host's fix-it
  records re-read: the same 14 files as the 00:51 UTC capture, so no new kinds).
- **C3709** (the assistant's manual diagram) waits for the Stage 4 patch: that patch changes
  the assistant's steps (`place` first) but not `manual_diagrams.assistant`, so the diagram is
  redrawn from the steps after it lands.
- **Measured (Stage 2):** b0afda01 with the render-cache and C4200 patches, `-n 12 --dist
  worksteal` (CI's scheduler): **774 s wall**, 7,738 s summed (`suite/ws12-b0afda01.xml`); the
  default scheduler on d5d966d1 gave 832 s. So once the patches land about 175 s remain over
  10 minutes; the tail is the longest single tests (the v2 walk 70 s, the source survey's
  population 56 s, the swap clicks 50 s) and collection (27 s a process). A 12-worker run
  needs `NMAS_TEST_TIMEOUT=1470` (the 300 s default stopped the first one).
- **Next:** land the patches (latest's section 1 order) once session-namespace is answered;
  then Stage 2's tail (split the walk's long single tests?) and Stage 6's rows.

## 0b. The night session (from 20:03 Denver, 2026-11-23)

- **Still blocked:** this session too has AppArmor label `unconfined` (no namespace), so every
  test-changing commit stays a patch (OPERATOR.md#session-namespace).
- **CI on main is red** on three tests (every run since before d24cbdc4): C3886's
  test_heal_act (fixed in `c3886-keyed-placeholder.patch`), C4090's three loops in
  test_v2_context_is_drawn (need captured records, or the operator's words for
  EMPTY_IN_FIXTURE), and test_no_utc_drawn (b0c9b952's captured records): **the last fixed,
  c6ca9163.**
- **The assistant's hand check: DONE** in its worktree, the patch refreshed
  (`stage4-assistant.patch`, 33 tests): 20 mutants all died by run 2, 7 new tests.
- **C4200 found and fixed as a patch** (`~/mercury-runs/c4200.patch`, `.msg`; worktree
  `~/nmas-worktrees/c4200-fix`, branch fix/c4200): the test before the one the probe named,
  `test_the_tag_survives_the_declarations_expiry`, ran `decide.run` in AUTO outside
  `acts_with`, so a real heal job outlived it and wrote a needs-a-person step into the
  session's store. **Its serial full run (85 min, 20:55 to 22:20 Denver): 25 failed to 7;**
  19 of C4222's 21 serial-only failures pass. Left serial-only: test_history_one_timeline (1)
  and test_no_control_moves's Needs attention row (1): C4222's next step. The patch's message
  carries the measurement.
- **Stage 5's refresh audit DONE** (9f905ced, `design/review/REFRESH_AUDIT.md`): C4226 to
  C4230, each UNKNOWN with its measurement; the fixes change tests/test_live_merge.py.
- **Last measured full suite:** serial 5,092 s (the C4200 run); 12 workers on 9f905ced 949 s
  (`suite/main12-9f905ced.xml`, 14 failed: main's two reds, test_nmas_workers' two
  unconfined cases, and C4200's victims, test_one_cause_one_row 9 and test_no_control_moves
  1). The cut files 707 s to 263 s summed; the rest ran 15% slower that run (machine load).
- **Stage 2 (C4184), landed:** 7ef8673e (AI route scans once per text, 216 s summed to ~14 s),
  a4e32125 (source index survey), 7ea5a823 (the v2 walk shared across xdist workers; C1763's
  app log read from the store), 8c307c32 (writer-site scan once a process). Measured: 8,263 s
  summed in the 12-worker run, so ~1,800 s must go for 10 minutes (C4184's row).
- **Render's compiled-code cache: a patch** (`~/mercury-runs/render-cache.patch`, `.msg`;
  worktree `~/nmas-worktrees/render-cache`, branch speed/render-cache, staged; base
  6f18deea). Its first device-write review found a HIGH (a constant secret folded into kept
  code), fixed with `pass_context` and a test; the second review says SAFE
  (`~/Documents/nmas-reports/review-devicewrite-2026-11-24-render-cache-r2.md`). It changes
  a test, so it lands with the other patches. Deploy files about half the time.
- **Stage 6, first ranking** (`~/mercury-runs/page_times.py`, the walk's fixture lab, warm,
  in-process): 2,024 requests in 22 s; slowest GET /v2/device/<d>/deploy (0.10 s mean, 0.38
  worst), POST /v2/sdn/dhcp/confirm and /v2/sdn/flow/confirm (1.5 s once each), intent
  words and check posts (0.25 to 0.7 s). Nothing over a second on a page GET; real host times
  are the next measurement.

Read CLAUDE.md, this file and the standing plan, `docs/plan/week-2026-11-23.md`, then
`docs/handoff/OPERATOR.md` (what waits on the operator). docs/handoff/START.md is the standing
prompt. Decisions: `docs/handoff/decisions-2026-11-23.md`. Today's report:
`docs/handoff/reports/2026-11-23.md`. The previous handoff is in git (e201a705's latest.md).

## 1. The blocker: a loop session cannot commit a test change

A session the loop starts has the AppArmor label `unconfined`, so `scripts/nmas-test` cannot make
its network namespace, and the commit hook's red-green (`scripts/nmas-red-green`) says COULD NOT
ASK and refuses any commit that adds or changes a test function. Commits that change no test
function pass. Asked: `OPERATOR.md#session-namespace`. Never `--no-verify`; red-green is a
protected guard. Tests themselves run with `scripts/nmas-test --allow-unconfined`.

**Test-changing work is kept as patches in `~/mercury-runs/`**, each with its commit message
(`.msg`), made with `git diff --cached --binary` on main at a287651e. Once a commit can be made:
`git apply --3way --index <patch>` on main, resolve docs/OPEN_FINDINGS.md (both patches and later
commits add a Count line and Closed rows at the same places: keep every row, write one fresh Count
line by `~/mercury-runs/register_count.py`, run from the checkout), run the aimed tests named in the message, commit with
`git commit -F <msg>` (check its first line), push.
- `c3886-keyed-placeholder.patch`: C3886 (the operator's keyed-fingerprint ruling), its
  device-write review done (`~/Documents/nmas-reports/review-devicewrite-2026-11-24-c3886.md`:
  safe, its MEDIUM 2 and LOWs 1 to 4 and 7 answered in the patch; MEDIUM 1 is C4210). Hand check
  in the patch (14 of 14 mutants died). Worktree `~/nmas-worktrees/c3886` (branch
  rulings/c3886-keyed, staged). `~/nmas-worktrees/rulings-gui-kit` holds an older staged copy:
  ignore it.
- `c4207-c4208.patch` (base a287651e): C4207 and C4208 (the operator's rulings). Its first
  device-write review said not safe (H1, M1, M2, L1: review-devicewrite-2026-11-24-c4207-c4208.md);
  each fixed and tested in the patch; C4217 registered (L3). Its second review, with C4205's, was
  started at about 17:50 Denver: `review-devicewrite-2026-11-24-c4207-c4208-r2-c4205.md`.
  Worktree `~/nmas-worktrees/c4207` (branch rulings/c4207-c4208, staged).
- `c4205-runs-on.patch` (base b0e450c2): C4205, Save's "runs on" line follows the ticks and
  Dry run. Reviewed with C4207's second review. Worktree `~/nmas-worktrees/c4205`.
- `c4090-reader.patch` (base b0e450c2): `nmas-config-read --records`, its test, C4218. Worktree
  `~/nmas-worktrees/c4090`. The records it captured from the host's Default network (masked) are
  in `~/mercury-runs/c4090-capture/` (2026-11-24 00:51 UTC); an agent was building C4090's
  fixtures and providers from them in the main checkout (tests/v2_context.py and a new
  tests/fixtures folder, staged, not committed): that part changes no test function, so it can
  be committed here once its checks pass.
  C4090's fixtures and providers landed (b0c9b952): seven of ten loops.
- `c4195-c4196.patch` (base b0e450c2): the SDN scan-reply problems; red-green checked by hand
  (5 selected, 5 red); its device-write review was started at about 18:25 Denver:
  `review-devicewrite-2026-11-24-c4195-c4196.md`. Worktree `~/nmas-worktrees/c4195`.
- C4207-C4208 and C4205 had their second review: both safe
  (`review-devicewrite-2026-11-24-c4207-c4208-r2-c4205.md`); its N1, N2 and N4 fixed in the
  patches, N3 in the decisions file.
- C4081 DONE (ccbdeceb): the press's own invalidation redrew the page over its focused answer;
  the live merge now keeps a focused answer (static/js only).
- C4195-C4196 revised after its review (the HIGH and both MEDIUMs fixed, C4221 registered in the
  patch); its second review was started at about 19:00 Denver:
  `review-devicewrite-2026-11-24-c4195-c4196-r2.md`.
- The assistant patch's hand check (data to the model) is NOT done: an agent started it in
  `~/nmas-worktrees/assistant` at about 18:45 Denver and had written no entry when this session
  ended (20:05). Check that worktree's `git status` and docs/TIER_HAND_CHECK.md; redo it if no
  entry "2026-11-24: the toolbar assistant's stage 2" is there, then refresh the patch.
- `stage4-assistant.patch` (base b0e450c2; applies on 64ed46b2): Stage 4, the assistant to
  `docs/design/assistant.md`; 26 tests, the model mocked, 21 controls shown failing. Owed
  before its deploy: the irreversible tier's hand check (new data to the model,
  docs/TIER_HAND_CHECK.md). Its decisions are in the decisions file. Worktree
  `~/nmas-worktrees/assistant`.
- C4195-C4196's review said not safe (a HIGH: a scan's only replying host taken as a mirror and
  rate-limited in AUTO; two MEDIUMs); its builder was fixing them in the same patch.
- C4195-C4196: reviewed three times, the third safe (`...-c4195-c4196-r3.md`); its under-
  responses are C4224 (on main).
- `stage5-settings-descriptions.patch` (on 17e86d7c): every Settings screen's setting shows its
  one line from `settings_schema.DESCRIPTIONS`; run the publication denylist test in the
  checkout before committing it (the worktree lacks the local files). Worktree
  `~/nmas-worktrees/settings-desc`.
- Land them in this order (then the assistant and the settings descriptions): C3886, C4207-C4208, C4205, C4090's reader, C4195-C4196 (after its
  review), C4081, then a full suite.

## 2. Where the plan stands

- **Stage 1:** C4206 DONE (c591f1c6). C3886, C4207 and C4208 built as patches (above). C4090,
  C4205, C4081, C4200, C4195 and C4196 not started: each changes a test (BLOCKED).
- **Stage 2:** the serial run finished (6,522 s): 25 failed, 21 of them only serially (C4222,
  `~/mercury-runs/suite/serial-vs-m.txt`). C4200's whole-suite probe runs detached from 19:04
  Denver in `~/nmas-worktrees/c4200-probe` (b0e450c2), about 110 minutes: the first line of
  `~/mercury-runs/c4200-full.jsonl` with rows names the test that leaves an incident behind:
  **found at 19:56: `tests/test_fault_drills.py::TestTheTag::test_a_tag_that_cannot_be_read_is_real`**
  (C4200's row). Next: find where its incident is written outside its `lab` store and fix it
  there; then compare the probe's JUnit (`suite/c4200-serial.xml`) with `serial.xml`, and
  remove the worktree once the probe ends (about 20:55). Fixes that change tests: BLOCKED.
- **Stage 3: DONE** (fd9e6e77, a287651e, 15da95a2, 401dc9a4). The operator is asked to pick a
  direction (OPERATOR.md#gui-direction); Stage 5's after-pick items wait on it.
- **Stage 4 next:** the assistant (`docs/design/assistant.md`); code and tests, so built as a
  patch until session-namespace is answered.

## 3. State

- (06:10 session) main is 219e6faf plus this session's handoff commit (pushed); 20 patches
  wait (land_all.sh). Nothing deployed.
- (earlier) main is f9ec3f88 plus this session's handoff commit (pushed). Nothing deployed. Main's CI
  red as before (#2030: C3886's test_heal_act, C4090's loops). Full suites this session: two
  over the landing stack, 12 workers (775 s and 780 s).
