# Handoff: the register's findings worked through (2027-01-01)

## The session from 2027-01-01 05:22 UTC to 09:30 UTC: read this first

- **The host runs 662c7b4af** (deployed 06:56 UTC, smoke OK; GitHub's CI green on it, #3116
  and #3117). It carries the clean stop's 21 commits below (retire's cable deletes, C1515,
  C1518, C1037, C150 among them).
- **Seven commits after it are not on main yet, 662c7b4af..(this handoff):** C4104 (a declined
  incident's "nothing to heal" drawn neutral), C4735 and C4736 (a device header counts its
  neighbours up; the emergency-access row opens its export; the operator's walk), its
  forward fix (the Neighbours tab draws the up count, comments name no device), C1521
  (hold-queue's removal measured exact on IOS), C4737 (every "Intent tab" a person reads says
  the Configuration tab), C4739 (a plan preview's proposed intent is never compared with the
  working file; `nmas-config-read --working`), and the end commit. The first pre-gate of
  this range (y59) failed two scans on C4735, fixed forward. **Next:** pre-gate the whole
  range, push a ci/ branch, fast-forward main on green, and deploy after 10:30 UTC, first
  checking the host's plan runs and holding if any ran in the last 30 minutes (the operator
  may be pressing the staged confirms).
- **The operator's confirms, staged:** ~/Documents/nmas-reports/staged-confirms-20270101T0629Z.md
  holds batches 1 to 5 (C673, C2748, C695, C1544 in two plans, C2812, C671's bounce, C3734,
  C254's bounce), each previewed on the host with every step ok, and why each other item of
  the ordered list is not staged. After the deploy, C1521 step E (s1's hold-queue line
  removed through Mode B) can be staged too.
- **The operator's walk (2027-01-01):** point 1 (Intent tab and Actions) is C4737, done;
  point 2 (the emergency-access row's button) C4736, done; point 3 (r2's "0 neighbours up")
  C4735, done; point 4 (the deploy screen) kept as the pattern; point 5 (crowded screens)
  C4738, whose "How does this work?" trim changes a CLAUDE.md rule, so it waits on the
  operator's answer (docs/handoff/OPERATOR.md, c4738-how-links).
- **Register:** 799 open (A 5, B 158, UNKNOWN 81, C 555).

## Stopped early, 2027-01-01 ~00:10 UTC (the operator asked for a clean stop by 17:00 Denver)

All of this section's work was committed, pre-gated and deployed as 662c7b4af (above).

- **Nothing was pushed or deployed this evening.** The host still runs the release named in
  the section below (or the last one deployed after it); origin/main is 2f2b15d56.
- **Local main holds 18 unpushed commits, 2f2b15d56..d1223fdf5** (C1178, C603, C3539, C897,
  C2791, C4732, the y55 scan fix 971925456, C3707, C1529, C879, C3767). Their pre-gate (y56)
  FAILED two scans in its confined part (2 failed, 26973 passed), both from C1529
  (77fc79268); the browser part was stopped:
  - `tests/test_free_held_address.py::TestOneHome::test_retire_and_free_call_the_same_freeing_code`:
    Retire's NetBox step called `_nb_delete(` for cables;
  - `tests/test_counts_agree.py::test_c901_no_count_the_two_modules_compose_says_s_in_brackets`:
    "still holds cable(s)" in `modules/nsot/retire.py`.
  - **Both are fixed in the working tree, uncommitted** (`retire.delete_netbox_cables`, the
    message reworded). Not yet run through the aimed tests: they were stopped for the clean
    stop.
- **Uncommitted in the working tree, coherent, not yet tested as a set:**
  - C1515 narrowed (a prefix takes its device's site), C1518 closed (a prefix carries its
    SVI's or subinterface's VLAN), C1037 narrowed (a device's interfaces and addresses read
    once; the fake renders `tagged_vlans` as NetBox does), with
    tests/test_netbox_prefix_scope.py, test_netbox_prefix_vlan.py, test_netbox_import_reads.py
    and test_netbox_subinterface.py's three `_tagged` assertions;
  - C150 closed (a removal reads NetBox back; the per-device removal too), with
    tests/test_netbox_removal_reads_back.py;
  - register-only, for the session's end commit: C1353 narrowed (measured on the host), C1208,
    C1201 (logged in STANDING_APPROVAL_LOG) and C1525 closed, C1449 narrowed, C3888's re-read
    noted. The working register counts 798 open.
- **Resume in this order:**
  1. Run the aimed tests on the working tree (the NetBox, retire, hosts, manual and register
     test files).
  2. Commit the retire fix first, on d1223fdf5 (no docs).
  3. Commit the import (C1515, C1518, C1037, C1353's narrowing), then the removal (C150),
     each with its own register rows and count lead, then the end commit. Red-green will
     want Guards-Existing lines for the new tests that pass on their parent (the prefix-VLAN
     controls, the re-import test, the old-row drawing test).
  4. Pre-gate the whole range from 2f2b15d56, push a ci/ branch, then on green fast-forward
     main and deploy outside 08:30 to 10:30 UTC.

## The session from 2026-12-30 10:32 UTC to 2026-12-31 09:30 UTC: read this first

- **CRITICAL (one row, read on the host at 08:05 UTC, Default's kept page):** the emergency
  access backup is out of date. It is past its 2026-12-22 22:27 UTC deadline and names
  eleven devices rotated since the last export (r1, r2, r3, r4, r6, r7, r8, s1, s2, s4 and
  s5). It clears when a verified person downloads a new export (Settings › Credentials), so
  it is the operator's.

  Three warnings sit beside it:
  - no stored fleet snapshot can be re-applied (since 2026-12-21);
  - unclassified alerts on s1 (4) and s2 (20), which Known noise… clears (OPERATOR.md,
    known-noise).
- **Scheduled jobs (read 08:06 UTC):** mutation-nightly #127 failed, already in the register
  (C4679). coverage-nightly #94 passed.
- **The release the host runs:** 60097da00, deployed 07:57 UTC with smoke OK. GitHub's CI
  passed on that exact sha (#3099). It carries the night's eight commits, from 246ccb56b to
  60097da00, the day's report lists each one. #3098 (b49366b) was red on a ci/ branch and
  never reached main; the range that followed fixes it, and #3099 is green.
- **Not yet on main: be5ccaea7 (y32, below), this handoff, and 2bbb7a45f.**
  - be5ccaea7's pre-gate passed, but GitHub's CI went red on one test (#3101, and #3102 on
    the handoff). `test_deploy_layer_provenance` still asserted "1 line(s)". The pre-gate
    runs only the tests its changed files select, and that file was not among them.
  - 2bbb7a45f corrects the test (pre-gate passed). Its CI was running on ci/y33 at the
    handoff.
  - Next session: on a green ci/y33, fast-forward main to 2bbb7a45f and deploy (deploys
    are refused from 08:30 to 10:30 UTC). On a red one, fix forward first.
- **This session's rows:**
  - closed by code, among them C978, C3650, C1809, C4296, C1711, C2827, C3760, C1447,
    C2334, C4082, C3754, C4568, C376, C7, C2802, C250, C328, C1209, C4722, C58, C3429,
    C3548, C41, C3526, C828, C451, C900, C1475, C1296, C2356, C4723, C2341, C3730, C3689,
    C4535 and C4605;
  - C334 and C339 closed as overtaken;
  - C901 (the operator's W1 copy notes) is now mostly done. be5ccaea7 makes every count on
    a v2 page agree with its noun ("1 line", "3 lines") and removes "Mode B" from what a
    person reads. Left in the row: the scheduled rotation's actor, the double placeholder
    (C4724) and the notes that still need measuring on the page;
  - found and fixed the same night: C4723 (a refused first-boot reveal drew Flask's config,
    its secret key among it).
- **C4724, found tonight and left open on purpose.** The masker leaves a value that begins
  with "<" in clear and masks the type digit before it. That is where the double placeholder
  W1 saw ("secret <redacted:user_password> <value>") comes from.
  - A fix was written and measured. It broke three tests holding that a `<…>` mention is
    never a value (C743, C2085), against CLAUDE.md's "allowing by resemblance is not" safe.
    It was not committed.
  - The patch is kept at ~/Documents/nmas-reports/c4724-parked-20261231.patch, outside the
    repository.
  - Its one measurement was taken on the host through nmas-config-read, as counts only. The
    12 held goldens have 46 credential lines, and none has a value that begins with "<".
    So the row is sorted C. What is seen is a guard's form drawn as a double placeholder.
    The choice between C743's premise and masking by resemblance is in the row.
- **C3280, measured on the host after this deploy's restart:** every restart reads the logs
  buffer's whole window again. That is 24 hours of lines and heartbeats and 30 days of
  changes, on each network. Loki's own query log, read by a bounded tail, puts the cost of
  the 7 minutes after the restart at 10,352 queries and 229 s of Loki time. A quiet
  7 minutes before it was 1,591 queries and 17 s. The seven-day queries run at the start and
  again about four minutes later; their caller is still to be named.
- **The register:** 823 open (A 5, B 159, UNKNOWN 85, C 574), down from 889 at the last
  handoff.
- **Waiting on the operator** (docs/handoff/OPERATOR.md). New this session:
  - c4723-flask-secret-key: rotate the app's secret key? Recommended: (b), leave it.
  - c4722-pregate-leftovers: may three stopped pre-gates' /tmp folders be removed?
    Recommended: (a), yes.

  The older entries are unchanged.
- **Also for the operator:** ~/Documents/nmas-reports/confirms-the-operator-presses-
  20261230T1754Z.md, the 48 findings that end in a confirm only the operator can press, most
  closing first.
- **Next, without the operator:**
  1. land be5ccaea7 and this commit (verdict, ci/, main, deploy);
  2. C3280: resume the backfill from what the buffer held, and name the seven-day sender;
  3. the C901 notes that need a measurement on the page;
  4. then the workable rows as before.
- **The session resumes by itself:** the daily job at 03:33 Denver (93ebccb0), and a
  background wait started at this handoff that ends at 10:32 UTC.
- **Left running, not started by this session:** a headless Firefox (pid 3705490) and the
  folder /tmp/nmas-control-4o7rma6i (C2381).

The sessions before this one: docs/handoff/2026-12-30.md.
