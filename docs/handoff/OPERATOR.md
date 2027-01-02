# Waiting on the operator

The one queue of everything waiting on the operator (the week plan's "How a session picks its
work", rule 3). Each entry: what is asked, the options, the recommendation, the file to open; 6
lines or fewer. A session adds its question here, marks the plan item `BLOCKED →
OPERATOR.md#<anchor>`, and moves on. When the operator answers, the answer goes under the entry
and the next session unblocks the item and moves the entry to Answered.

## Open

### c2363-check-controls

- **Asked (2027-01-02 ~05:3x UTC):** C2363's presence-only list is down to 9 (and 8 undecided).
  All 9 plant a defect and assert that a checker finds it (concepts, settings controls, the GET
  sweep, layout), so "press the control and assert its effect" has nothing to press.
- **Options:** (a) the inventory leaves out a test that plants a defect for a checker, and C2363
  closes at the 8 undecided; (b) each gains a "nothing written" assert to leave the list; (c) keep them.
- **Recommendation:** (a): it is TI item 4's population (D5), so your decision. Nothing waits on it.

### c4741-testing-phone-words

- **Asked (2027-01-02 ~02:5x UTC):** board shots' phone pages now load at 390 px (C4741), but
  docs/TESTING.md's fidelity step 1, a protected rule section, still says "Firefox's narrowest
  window is 488 CSS px, so a phone shot holds the page to a 390 px column".
- **Options:** (a) replace it with "Firefox keeps a window at 500 CSS px, so a phone shot's
  page is a 390 px viewport from its load (`tests/browser.Browser(viewport=)`, C4741)"; (b) leave it.
- **Recommendation:** (a), with your words for the change. Nothing waits on it.

### c980-legacy-goldens-count

- **Asked (2026-12-31 ~11:2x UTC):** C980 removes the legacy golden folder's read-only fallbacks
  once the host's folder is measured empty. The row names `nmas-config-read`, which reads only
  committed repository files, and that folder is outside the repository. The config-read hook
  refuses even a count of its files.
- **Options:** (a) say I may run a count-only listing (file counts per network, no names or
  contents) once; (b) leave C980 open.
- **Recommendation:** (a). Not blocking: C980 is a C cleanup.

### c4723-flask-secret-key

- **Asked (2026-12-31 ~04:0x UTC):** a refused first-boot config reveal drew Flask's own config,
  its `SECRET_KEY` among it, to the person refused (fixed tonight, C4723). The key lives in the
  app's secret-key file on the host. No route reads Flask's session, so it signs nothing
  Mercury trusts; whether a refusal ever drew it on the host is not known.
- **Options:** (a) rotate it: remove the key file, then restart (the app makes a new one);
  (b) leave it, since nothing relies on it.
- **Recommendation:** (b). This is a secret, so the choice is yours. Nothing waits on it.

### c4722-pregate-leftovers

- **Asked (2026-12-31 ~01:1x UTC):** three stopped pre-gates' folders, `/tmp/nmas-pregate-`
  `58djryzm`, `-agdfh_r_` and `-thw6c9tb`, hold ~570,000 of /tmp's 1,048,576 inodes (~2.3 GB
  RAM). They predate C4722's owner record, so C2381's rule stops me removing them.
- **Options:** (a) you remove them, or say I may, by those three paths; (b) leave them, and
  my runs keep using a disk-backed TMPDIR (/var/tmp).
- **Recommendation:** (a). Not blocking: runs go on with (b) meanwhile.

### c3436-wave-cap

- **Asked (2026-12-30 ~12:0x UTC):** the gate's third wave (d, browser1, browser3, c) has hit
  its 11.1 GiB `WAVE_CAP` three times in 22 hours, each time killed by the OOM killer at about
  18 minutes (2026-12-29 15:59 UTC, 2026-12-30 ~10:5x and 11:53 UTC). Each was 2 workers a
  shard, at about 19 GiB free. Commits take the CI path meanwhile.
- **Options:** (a) I measure the third wave's peak alone and set `WAVE_CAP` to the peak plus
  1 GiB, as on 2026-11-14; (b) the third wave split in two, under today's cap.
- **Recommendation:** (a), with your words for the change (`WAVE_CAP` is protected). **BLOCKED**.

### c3424-preview-scan

- **Asked (2026-12-30 ~07:4x UTC):** C3424's fix 3 is "the r7 preview run again, for your
  scan". I scanned the 2,180 AI requests sent since fixes 1 and 2 were deployed (2026-11-13 to
  now) on the host: 0 email-shaped tokens, and 1,976 person labels where addresses used to be.
- **Options:** (a) this measurement stands for fix 3, and C3424 closes; (b) you run the r7
  preview and scan its two bodies yourself, as planned.
- **Recommendation:** (a). The names half wasn't repeated: the store read held no people.
  **BLOCKED** until you say.

### c4717-detection-loki-wait

- **Asked (2026-12-30 ~08:2x UTC):** self-healing detection declares Loki's start grace
  (30 s), but its read raises a plain RuntimeError, so the grace never applies. On a Loki
  restart, detection's reader is failing at once, not waiting out the grace. The Logs
  and Grafana readers got this fix tonight (8dd1bf91, and y12).
- **Options:** (a) the same fix in detection: it raises through `reader_job.ask_failed`
  (two lines, a test, a control); (b) leave it: blind at once is the safer signal.
- **Recommendation:** (a). It's self-healing's reader, so I left it for your word.
  **BLOCKED** until you say.

### c4571-how-per-edit

- **Asked (2026-12-31 ~17:3x UTC):** the GUI review's SH7 (C4571) asks for one How does this
  work? per Hard stops table, not one beside each of its ten Edit… buttons. CLAUDE.md's rule
  puts How does this work? beside every action, and tests/test_manual.py holds it. SH4 to SH6
  are built (the kill switch first, the mode said once, short fix kind names).
- **Options:** (a) keep one per Edit…, and close C4571 as built; (b) one per table, which
  needs a CLAUDE.md exception for a table of like actions (its words shown to you first).
- **Recommendation:** (a): the rule is yours, and the links are small. **BLOCKED** until you
  say.

### rows-judged-not-worth-working

- **Asked (2026-12-29 ~16:3x UTC):** every row workable without you is now closed or judged.
  Eleven rows don't wait on you, the kit, a paid run or an event. Each was left because working
  it costs more than its harm, or would make things worse:
  - C1325, C2092, C1327: a design or a screen re-comparison, for a harm never measured.
  - C2685: a design; the measured property doubles the fast checks.
  - C3754, C2802, C2343, C2778: each errs on the safe side, or its fix trades accuracy for speed.
  - C1375: the row still raises; only its count is short.
  - C922, C977: each row's own fix is conditional on something that hasn't happened.
  The reasons are in the day's report and each row.
  **Update 2026-12-30:** on your message asking for the list to be checked again, C1325 was
  built after all (History draws a wait for CI; a small change once the record's reader was
  found), so ten rows remain here.
- **Options:** (a) leave them recorded; (b) name any you want built anyway.
  **Recommendation:** (a).
- **BLOCKED:** nothing else waits on it.

### c1532-stale-sync-file

- **Asked (2026-12-29 ~12:0x UTC):** the lab's startup sync reports one unmapped file every
  run: `tw-ztp-a`, a throwaway ZTP device from 2026-10-05, in the sync's local output folder on
  the NMAS host (`~/lab-configs/configs/`, not under git). The config-read hook refuses the
  agent any host command naming a `.cfg` path, even `rm`, so the file stays.
- **Options:** (a) remove it: `rm ~/lab-configs/configs/tw-ztp-a.cfg` on the NMAS host; (b)
  leave it, since it blocks nothing. **Recommendation:** (a); the next sync then reports nothing
  unexplained, and C1532 closes.

### c2363-presence-remainder

- **Asked (2026-12-28 ~04:4x UTC):** C2363's list of presence-only UI tests went from 742 to
  17 tonight (one commit, waiting for the gate). Twelve of the 17 belong to scans: eleven
  plant the case their scan must find (or pass the real page), and one is the Settings
  controls scan itself. The other five are tests the parse cannot decide, because they hold
  their path in a variable. All five now also assert they write nothing.
- **Options:**
  - (a) Close C2363. Its list stays as the ratchet that only shrinks, and each of the 17 is
    named in the row with why.
  - (b) Keep it open until those five are rewritten so the parse can read them. That means
    changing the tests to suit the parser.
- **Recommendation:** (a). Board TI item 4 is the decision this row blocks, so this is yours.
- **BLOCKED** on your answer; nothing else waits on it.

### c3597-agent-role-settings

- **Asked (2026-12-26 ~00:5x UTC):** C3597's agent role is built (batch 80): identities in
  `agent_identities` change only `agent_network`; any other write is refused and recorded.
  Both are empty on the host, so nothing changes until they are set in the host's settings
  file (Settings › Installation › Access and identity draws them, read-only).
- **Options:** (a) once C3596 gives the agent an access identity, set `agent_identities` to it
  and `agent_network` to Sandbox, as your 2026-11-14 words say; (b) leave both empty.
  **Recommendation:** (a), after C3596.

### c2175-routing-cpu-alerts

- **Asked (2026-12-26 ~02:3x UTC):** C2175 (B) wants OSPF, BGP and CPU alert rules. The series
  exist in Prometheus (read today: `ospfNbrState`, `cbgpPeer2State`, `cpmCPUTotal1minRev`), and a
  generator would follow `scripts/nmas-telemetry-rules`. But a new live rule fires into Explain,
  incidents and self-healing, whose mode is yours, so its install is not taken unattended.
- **Options:** (a) build the generator and rules, installed by its host step at an attended
  session; (b) build them, install later; (c) leave C2175. **Recommendation:** (a).
- **2026-12-28 ~18:4x UTC:** the series were measured. The rules are designed in
  docs/designs/C2175-routing-and-cpu-rules.md: a BGP peer started and not established
  (critical), and five-minute CPU at or above 90 % for 10 minutes (warning). The threshold
  is set from a measured idle of 61 to 68 %, so a common 80 % would fire on idle routers.
  OSPF is left out of the first build: two-way is normal, and a lost neighbour leaves the
  table, so it needs an expected set. **Built the same evening** (both (a) and (b) build it):
  `scripts/nmas-routing-rules`, and the install step's `routing` kind. **BLOCKED on your
  install.** On the host, run `scripts/nmas-routing-rules`, then
  `bash scripts/host-steps/c1419-install-alert-rules.sh routing`. The two rules then open
  incidents and self-healing on their first firing.

### claude-md-c-rows-worked

- **Asked (2026-12-23 ~21:1x UTC):** your message of 2026-12-23 ("Go back to closing every
  finding you can work without him") is being read as covering C rows. CLAUDE.md's register
  rule says a C row is "recorded, not worked, until it is relevant (the operator,
  2026-10-25)". That line is why 1,351 C rows sat while the session ran hourly checks. A
  standing change given in a prompt amends the rule's document in the same commit, and a
  CLAUDE.md change needs your approval of its exact lines first. The one change, in "Search
  the register first" (CLAUDE.md lines 105 and 106):
  Old: `in the commit it belongs to; no register-only commit but at a session's end; a C row is`
  / `recorded, not worked, until it is relevant (the operator, 2026-10-25).**`
  New: `in the commit it belongs to; no register-only commit but at a session's end; a C row is`
  / `worked whenever it needs nothing from the operator, A and B first (the operator,`
  / `2026-12-23: "closing every finding you can work without him"; until then a C row waited`
  / `until it was relevant, 2026-10-25). Cost: gates spent on rows that harm nothing today.`
  / `Prevents: sessions idling while rows they could close wait.**`
- **Options:** (a) approve these lines, and the edit is made with the file tools, your words
  quoted; (b) keep C rows unworked, and the session goes back to A, B and UNKNOWN only;
  (c) word it otherwise. **Recommendation:** (a).
- **Until answered:** C rows workable without you are being worked, on your message's words.

### c1519-static-prefixes

- **Asked (2026-12-25):** the import no longer writes static routes as NetBox prefixes (C1519,
  your words of 2026-10-21: IPAM holds allocations, not the routing table). The five it wrote
  before stay in NetBox until removed: 8.8.8.8/32 (29), r3's Null0 summary (24),
  10.255.1.10/32 (14), 10.255.1.16/32 (55) and 10.255.0.0/16 (57); 55 and 57 are tagged as
  Mercury's. Removing NetBox objects is yours (C1519's row, docs/OPEN_FINDINGS.md).
- **Options:** (a) delete the five in NetBox; (b) keep them. **Recommendation:** (a).
- Nothing waits on it.

### c3903-stop-or-final-pass

- **Asked (2026-12-24):** two rulings conflict on what the AI loop does when every read it
  asks for was already answered and it named no fix. Your rule of 2026-11-17 is "The AI always
  ends with a plan (or a plain 'I can't fix this, here's why')", so C3903 asks for one more
  pass. The review of 2026-11-29 kept the stop instead ("no third call without new evidence";
  tests/test_read_loop_retry.py).
- **Options:** (a) ask one final pass in those cases, which costs one more paid call;
  (b) keep the stop, and close C3903's two stops as decided. **Recommendation:** (a), since
  it is your standing rule and the call is bounded to one. C3903's three wording parts can
  be done either way.
- **BLOCKED** on your answer; nothing else waits on it.

### c1014-dashboard-reimport

- **Asked (2026-12-24):** C1014 is fixed in the builder: the device dashboard's "Up for" and
  "LLDP neighbours" stats now carry one neutral colour, so an uptime is no longer drawn red.
  You asked to re-import `nmas-device` once with the next dashboard change, and this is that
  change: `deploy/grafana/nmas-device.json`, imported in Grafana over the current one (same
  UID).
- **Added (2026-12-25):** the same import also carries C1796: "Up for" is now hidden below a
  clock rate of 0.98 (every router reads 1.000; the switches 0.647 to 0.932), where it was
  0.9, so a switch at 0.93 no longer shows an uptime 7% short.
- **Options:** (a) re-import it when convenient; (b) leave Grafana as it is.
  **Recommendation:** (a). Nothing else waits on it.

### c862-golden-census

- **Asked (2026-12-24):** C862 is open on one measurement: whether Mercury's MinIO key can
  read an archived golden's older versions by id. The census settles it. It is read-only,
  uses Mercury's own key, and prints counts and folders only. The agent's config-read hook
  refuses any host command that names goldens, so the census is yours to run, on the NMAS
  host as your own user: `bash ~/python/Agentic_NMAS/scripts/host-steps/c730-golden-archive-census.sh`
- **Options:** (a) run it and paste the output's last lines here; (b) leave C862 open.
  **Recommendation:** (a).
- **BLOCKED** on the run; nothing else waits on it.

### c4064-back-online-words

- **Asked (2026-12-23):** your words for a fixed err-disabled port are "Fixed: <host> is back
  online" (2026-11-16; board R5's "<affected> is back online"). The verify, though, reads
  only that the port is connected again. It doesn't check that the host answers. C4064 says
  the words claim more than was measured.
- **Options:** (a) keep "is back online" as your words; (b) say what was measured, e.g.
  "<host>'s port is connected again", in both places (`bluf.RESTORED`, `heal/errdisable.py`)
  and the manual; (c) word it otherwise. **Recommendation:** (b).
- **Done meanwhile:** C4064's other half (the card named the wrong fix when a later heal act
  closed the incident) is fixed. The row stays open for this half.
- **BLOCKED** on your answer; nothing else waits on it.

### c2359-guard-test-fix

- **Asked (2026-12-23):** C2359's fix is a change to a guard file,
  `tests/test_test_weakening_check.py`. Its `_git` helper would strip the hook's `GIT_DIR`
  and `GIT_INDEX_FILE` from its environment, as `tests/source_index.py` already does, so a
  run from inside a hook can't reach the real repository. The 4-line patch is in
  `~/Documents/nmas-reports/c2359-guard-fix.patch`. The guard check refuses it without your
  words.
- **Options:** (a) approve it: reply with words to quote in `Approved-By:`, e.g. "Approve
  the C2359 change to test_test_weakening_check.py"; (b) leave the row open.
  **Recommendation:** (a).
- **BLOCKED** on your answer; nothing else waits on it.

### c2501-c3200-guard-files

- **Asked (2026-12-23):** two more fixes are ready but change guard files, which the guard
  check refuses without your words:
  - **C2501:** `scripts/nmas-local-ci run <sha>` would refuse a short sha in one line ("'…' is
    not a full commit sha (40 lower-case hex characters; `git rev-parse <commit>` gives it)",
    exit 2) instead of a Python traceback; with its test. Patch:
    `~/Documents/nmas-reports/c2501-local-ci-sha-refusal.patch`.
  - **C3200:** docs/TESTING.md would say the gate runs its ten shards (browser1 to browser3,
    a to g) where its rule sections still say "CI's four shards". Patch:
    `~/Documents/nmas-reports/c3200-testing-ten-shards.patch`.
- **Options:** (a) approve both: reply with words to quote in `Approved-By:`, e.g. "Approve
  the C2501 change to nmas-local-ci and the C3200 change to TESTING.md"; (b) approve one;
  (c) leave both open. **Recommendation:** (a).
- **BLOCKED** on your answer; nothing else waits on it.

### c2235-c2348-nmas-control

- **Asked (2026-12-24):** a third guard file. `scripts/nmas-control` cannot snapshot a working
  tree holding an intent-to-add file (`git add -N`): `git stash create` stops, so a control
  run fails before it starts (C2235, C2348). The fix snapshots through a temporary copy of the
  index (`git add -u`, `write-tree`, `commit-tree` on HEAD) and leaves the checkout's index and
  files untouched; with nothing changed it runs on HEAD. Its two tests pass, and the control
  (the old stash snapshot restored) fails the new one. Patch:
  `~/Documents/nmas-reports/parked-C2235-C2348-nmas-control.patch`.
- **Options:** (a) approve: reply with words to quote in `Approved-By:`, e.g. "Approve the
  C2235 change to nmas-control"; (b) leave it open. **Recommendation:** (a).
- **BLOCKED** on your answer; nothing else waits on it.

### c1583-claude-md-stage-count

- **Asked (2026-12-23):** CLAUDE.md's module map calls the deploy pipeline "the 9-stage
  deploy", while `_STAGE_TABLE` holds eleven entries (nine numbered stages and two saves after
  verify, 8.2 and 8.5). `modules/pipeline.py`'s docstring is corrected in the same batch. The
  exact line proposed (module map, "Legacy core"), in place of "`pipeline.py` (the 9-stage
  deploy every deploy and restore runs;":
  `pipeline.py` (the deploy every deploy and restore runs, nine numbered stages and two saves
  after verify;
- **Options:** (a) approve the line; (b) other words. **Recommendation:** (a).
- **BLOCKED** on your answer; C1583 stays open until it lands.

### c212-claude-md-tunnel-line

- **Asked (2026-12-30):** `scripts/nmas-lab-tunnel` now refuses a forward to anything past the
  lab host's own loopback (C212, your decision of 2026-09-29), and the probe runbook's device
  forwards are gone. CLAUDE.md, "Reaching the lab hosts", still says the opposite. The exact
  lines proposed, in place of "`scripts/nmas-lab-tunnel` predates this rule and forwards to lab
  nodes, including a probe runbook's SSH forwards to device addresses (C212).":
  `scripts/nmas-lab-tunnel` forwards only to a service on a lab host's own loopback and
  refuses any other destination (C212; tests/test_no_pattern_kill.py).
- **Options:** (a) approve the lines; (b) other words. **Recommendation:** (a).
- **BLOCKED** on your answer; C212 is closed in code, and only this sentence waits.

### c1980-move-ai-calls

- **Asked (2026-12-22 ~02:3x UTC):** please press Move on "AI calls" (Settings › Installation,
  the stores card). That moves the record of AI calls to the records database. The database is
  set up on the host, and no store has moved yet.
- **Why now:** once moved, every History load would have fetched every call's request, about
  568 MB. 08c7634b (deployed) fixes that: the server drops the requests, and a later read
  fetches only new rows. It's tested on a real PostgreSQL, and all eleven hand-check mutants
  died. Move back on the same card returns the rows to the file.
- **After it:** I read History's AI calls on the host (counts and seconds only), then continue
  C1980's rollups and index.
- **BLOCKED** until you press it.

### c1784-which-rows

- **Asked (2026-12-22 ~03:5x UTC):** 1,534 AI calls carry your address as their actor. Nothing
  kept can tell which were measurement runs: the run files in the host's /tmp are gone. 1,347
  of them fall in twelve bursts on 2026-10-25 and 26 (one feature in one hour, 19 to 278 calls
  each); the other 25 on those two days are single presses. **Options:** (a) a correction note on each
  burst call, marking it an evaluation; (b) none, and the rows stay as recorded.
- **Recommendation:** (a). Note C1784 on the register lists the bursts. **BLOCKED** until you say.

### c2363-reads-drawn

- **Asked (2026-12-21 ~23:5x UTC):** the presence-only list (C2363, board TI item 4) mixes two
  kinds. A control drawn and never pressed is the defect the board names. A read whose whole
  subject is what it draws (a device's page showing its captured facts) has nothing to press.
  All 38 in tests/test_device_v2.py are the second kind, and the 25 left of the first kind are
  each pressed by a sibling test.
- **Options:** (a) the inventory script tells the two apart, the list keeps only controls drawn,
  and reads move to a list of their own that also only shrinks (needs your words: moving tests
  off a ratchet list); (b) leave one list and convert reads by asserting their data's source.
- **Recommended:** (a). Converting a read to "press" has nothing to press, so as it stands the
  list cannot reach empty.
- **BLOCKED** until you answer.

### c4610-case-expectations

- **Asked (2026-12-21 ~20:3x UTC):** board TI item 7 (a recorded AI case's expected answer
  changed after its first run needs your `Approved-By`) is unbuilt (C4610). The check reads a
  commit's trailers, so it runs in the commit-msg hook and CI's job a, both protected guards.
- **Built since, unwired:** `scripts/nmas-case-expect-check` (run by hand). Over the history it
  finds 79 expectations changed in 19 commits (2026-10-25 to 2026-11-02), none approved, and
  none since the board.
- **Options:** (a) wire it into scripts/hooks/commit-msg and ci.yml's job a (two lines, shown
  to you before they are committed); this needs your words for those two files, for example
  "Approve the c4610 wiring"; (b) leave it run by hand.
- **Recommended:** (a). Without it, an evaluation can be made to pass by changing what it
  expects, with nothing to show it.
- **BLOCKED** until you answer.

### c1681-mutation-window

- **Asked (2026-12-21 ~19:3x UTC):** the weekly mutation run still refuses to start from 02:30
  to 03:30 Denver, the lab's backup. It runs on GitHub's own machines, which the backup never
  loads, and CLAUDE.md's mutation rule says "outside the nightly backup window", so removing
  that check is yours. The host steps now read Settings › Installation's no-change windows.
- **Options:** (a) the window check goes (and CLAUDE.md's line loses "outside the nightly
  backup window", its new lines shown to you first); (b) it stays as it is.
- **Recommended:** (a). The check guards nothing: a run there makes no change to the lab and
  takes no measurement of it.

### c3427-walk-carry

- **Asked (2026-12-20 ~21:2x UTC):** C3427 is built (once its commit is deployed): replacing a
  read-only account's password while a device holds it keeps the new one waiting, and
  **Carry it to the devices…** carries it to each device as a rotation. Its walk on a real
  device needs two things only you do: typing the new password (a secret) and confirming the
  carry as a verified person. Nothing waits on it but closing C3427.
- **Steps (Credentials › Profiles, Read-only account card), outside 02:30 to 03:30 Denver:**
  1. On the profile whose read-only account r2 and s1 hold (On the devices says which),
     **Replace its password…**, type a new one, save: the row says "new password waiting".
  2. **Carry it to the devices…**: read the preview (each device's masked line, never s3's
     if it holds it; if s3 is listed, stop and tell me), then **Carry it to N devices**.
  3. Read the result: each device "holds the new password", the row's badge gone.
  4. Under On the devices, **Probe the read-only account…** on r2 and confirm: it signs in
     with the new password (PASS).
- **Then:** I read each device's History and the coverage, and close C3427.

### c1496-name-the-tokens

- **Asked (2026-12-20 ~08:1x UTC, 01:1x Denver):** once this release is deployed, Settings ›
  Installation, Connections has an **Other credentials** card for credentials Mercury does not
  hold. Naming the laptop's two tokens there puts each on Needs attention before it runs out.
  **Needed:** paste this line and press Save (names and days only, no value):
  `2026-12-30 CI log token @ the code host's token page; 2027-01-19 CI dispatch token @ the code
  host's token page`. **Recommendation:** do it; the first is a warning at once, 10 days ahead.
- **2026-12-28:** the CI-log token was renewed that day. In the line above, replace
  2026-12-30 with the new token's expiry date, from the code host's token page.

### c2973-netbox-permissions

- **Asked (2026-12-20 ~02:3x UTC, 19:3x Denver on the 19th):** SDN › Apps' new Hosts found card
  adds the end hosts the network shows to NetBox, and NetBox answers 403 to Mercury's token on
  MAC addresses (measured on the host, read-only), so its preview stops and says so. **Needed, in
  NetBox** (Admin › Permissions): add **MAC address** to `nmas-view` and to `nmas-add`, and
  **cable** to `nmas-change` (docs/SERVICE_ACCOUNTS.md 1.3). Until then the card compares and
  lists the hosts, and writes nothing. **Recommendation:** grant the three.

### repo-history-read

- **Asked (2026-12-11 ~06:0x UTC, 23:0x Denver on the 10th):** C1458 (whether a golden-state
  tag was ever earned from a partial read: commit trailers) and C977 (how often a template
  commit reaches devices it does not render: commit paths over 30 days) each need a read of a
  network's repository HISTORY, names and counts only, no file content. The agent's hook
  (scripts/hooks/claude-no-raw-config-reads) refuses any host script naming that repository,
  and nmas-config-read reads files, not history; rewording around the hook is a bypass.
  **Options:** (a) an `nmas-config-read --log` mode (commit subjects, trailers and paths, no
  content), a hook-adjacent change needing your words; (b) you run the two reads; (c) leave
  both UNKNOWN. **Recommendation:** (a). C2916's read of the kit's analyst store is refused the
  same way. BLOCKED; nothing else waits on it.

### kind-field-widen

- **Asked (2026-12-09 ~03:5x UTC, 20:5x Denver on the 8th):** the host's NetBox validates
  `mercury_kind` as `^(router|switch|firewall)$` (read 2026-12-09), so a role set to `host`
  is refused. The migration now widens it (C2618). It is your script, run with your own
  token (C2445). **Options:** (a) on the host, run `scripts/nmas-netbox-role-kind`, read its
  "would widen" line, then run it again with `--apply <hash>`; (b) widen the field yourself in
  NetBox. **Recommendation:** (a): it reads the field back. Not blocking.

### grammar-replace

- **Asked (2026-12-07 ~20:5x UTC, 13:5x Denver):** C4434's fix is deployed (c3b8d329). A new
  walk of r3 reached `show bgp ipv6 unicast neighbors <address> advertised-routes`,
  `received-routes` and `routes`. The walked file (on the host, `mercury-runs/grammar-…/`) must
  replace the tracked `modules/ai/cli_grammars/cisco_iosxe__17.6.json`. The hook refuses
  `cp` onto a tracked file, and 4 MB cannot go through the Write tool. **Options:** (a) you
  allow `git rm` of the old file then a copy of the new one, for grammar files only; (b) you
  copy it yourself. **Recommendation:** (a), the newly allowed reads listed in its commit.
- **Updated (2026-12-08 ~02:0x UTC, 19:0x Denver on the 7th):** a fuller walk of r3 finished:
  `mercury-runs/grammar-20261208-full4/cisco_iosxe__17.6.json` on the host, 12,000 helps
  (10,124 places) in 98 min, stopped at its node bound. The router reset the session 4 times
  during it; each place was skipped and the walk went on (C4487, C4491, deployed). The tracked
  file holds 1,260 helps (1.3 MB); the first walk (`grammar-20261207/`) 4,000 (4 MB); this one
  is 10 MB, read once per process (0.2 s on the host, about 32 MiB more peak memory).
  **Recommendation:** (a) with this file; or the 4 MB walk if 32 MiB a process is too much.

### archive-first-approve

- **Asked (2026-12-06, ~19:00 UTC):** the archive's offer (C4470, live) walked read-only on
  r2: its plan adds `bootflash:mercury-arch` to r2's intent and deploys, and that deploy also
  sends an `ipv6 access-list` block r2's intent holds and r2 lacks (C4472 names it). Approve
  needs a verified person. **Options:** (a) approve it on r2 from Monitoring › Profile ›
  Recommended configurations, sending both; (b) settle r2's ACL drift first.
  **Recommendation:** (a): a deploy sends that ACL anyway. **Open:** OPEN_FINDINGS C4470, C4472.
- **Answered 2026-12-08 ~15:5x UTC, the operator's words:** "approved" ((a)). Still open only
  for the press itself: Approve needs a verified person, which the agent is not (its walks
  stop at a confirm), so the operator presses Approve on r2 there.

### claude-md-ci-row

- **Asked (2026-12-08 04:5x UTC):** your ruling 15 (2026-11-18) kept a red CI on the running
  release in Needs attention's collapsed "Mercury itself" group, outside the badge, and amends
  CLAUDE.md to say so (C4026); the lines queued then were never pasted and are now stale. The
  one change, in "Never stack a commit on a RED CI" (CLAUDE.md lines 178 and 179):
  Old: `and one GitHub's CI has failed; a GitHub red on the sha the host runs is a Needs attention`
  / `warning and a "CI disagrees with the deployed release" notice: stop, report it, then fix`.
  New: `and one GitHub's CI has failed; a GitHub red on the sha the host runs is a row in Needs`
  / `attention's collapsed "Mercury itself" group, outside the badge (the operator, 2026-11-16 and`
  / `2026-11-18), and a "CI disagrees with the deployed release" notice: stop, report it, then fix`.
- **Options:** (a) approve these lines, and the edit is made with the file tools, your words
  quoted; (b) word it otherwise. **Recommendation:** (a).
- **Answered 2026-12-08 ~15:5x UTC:** the operator asked for a terminal command to make the
  change themselves; given, with the lines for their walk permission of the same day, checked
  by tests/test_claude_md.py in a throwaway worktree. Committed once they have run it.

### known-noise

- **Asked (2026-12-08 ~16:2x UTC):** s2's and s1's open incidents (since 2026-12-03 and
  12-02) are a Critical syslog alert on vIOS's `%LINK-2-INTVULN`, and the AI says nothing is
  broken. No decision lets a person agree: an incident closes only on a healed outcome (your
  ruling of 2026-11-18, C4084), and the alert keeps firing. C534 holds your decided design (a
  person-approved record, platform + message, never a silent filter), parked as LAB.
  **Options:** (a) unpark C534 as CORE: a person marks a message shape known noise on its
  incident, the line leaves the alert's count, the incident clears when the symptom stops;
  (b) keep it parked, the incidents stay open. **Recommendation:** (a): every network has
  messages like this one.
- **Answered 2026-12-18 ~16:4x UTC, the operator's words:** "Fix the cause of the repeated
  Mercury emails about s1 and s2 so they stop" ((a)). Built as C534's decided design (C534
  closed; the remainder is C4570). **One press is yours:** on an s1 or s2 incident, What's
  wrong › Known noise…, with your reason; from then a firing whose lines are all that message
  on that interface opens no incident and sends no mail.
- **Ready for the press (read 2026-12-18 ~20:2x UTC, on the host, read-only):** the first
  incident since the deploy, `hi-9c3fa3468d6f` on s2 (opened 20:08 UTC, closed by itself),
  kept its lines, and Known noise… offers `LINK-2-INTVULN` on GigabitEthernet0/2 there (it is
  drawn on a closed incident too). A classification is by platform, message and interface,
  never by device, so the one press on it covers s1's Gi0/2 lines as well (both vIOS, all 32
  of the lines that raised the mails on Gi0/2). None is recorded yet, so that incident sent
  its two mails (can't-fix 20:09, cleared 20:14 UTC, the delivery log); the next one after the
  press sends none.

### c1665-s3-attended

- **Asked (2026-12-18 ~20:4x UTC):** C1665 is built: a rotation policy can name devices
  **Attended only** (never the timer's; due for your rotation once older than the policy's
  period, a Needs attention row saying so). s3 is outside default's pilot set today, so nothing
  says when it is due; it was rotated 54 days ago against default's 30. **Options:** (a)
  Credentials › Profiles › default › Rotation policy…, Attended only: s3 (Why kept); its row
  then asks for an attended rotation at once; (b) leave it outside, as today.
  **Recommendation:** (a). A policy is set only by a verified person, so it is yours.
- **2026-12-19 18:44 UTC, 11:44 Denver:** asked where it is edited; answered in chat: Credentials, the Profiles tab,
  Rotation policy… on default's row. The press is still the operator's.

### ack-withdraw

- **Asked (2026-12-09 ~00:5x UTC, 17:5x Denver on the 8th):** your acknowledgement of
  2026-11-11 on `heal:hi-126fa0771352` (marked stale) can now be withdrawn, on History, with a
  reason (C2971, live since 2026-12-08). A withdrawal is a person's press with their reason,
  so it is yours. **Options:** (a) withdraw it if the row was not stale after all, and its row
  comes back on Needs attention; (b) leave it. **Recommendation:** (b) unless you remember it
  as real: nothing measured since says it was.

### c3660-gate-message-first

- **Asked (2026-12-13 ~06:4x UTC, 23:4x Denver on the 12th):** C3660 (noted 2026-12-13): the
  gate runs the commit message's checks only at its commit step, so a missing trailer costs a
  whole second suite (C924's gate: 28 minutes passed, refused for one `Premise-Corrected:`
  line, run again). The change: run the commit-msg checks with `--message` before the suite and
  refuse at once. `scripts/nmas-gate` is a protected guard. **Options:** (a) your words, for
  example: "c3660-gate-message-first: (a). I authorise nmas-gate running the commit-msg
  message checks before its suite, and its tests. No other change to nmas-gate."; (b) leave
  it. **Recommendation:** (a), after c3006-gate-local-files lands (the same file).

### c2239-reload-key

- **Asked (2026-12-13 ~05:3x UTC, 22:3x Denver on the 12th):** C2239 (why r8's served SSH key
  changed across a Reload, B2) needs one planned Reload of a router keeping two saved key pairs
  (r1 or r3; measured read-only at 05:1x: both serve the host-named pair, the one Mercury holds;
  r8 now keeps one pair). The agent reads the served key before and after; the Reload's confirm is
  a verified person's. **Options:** (a) Reload r3 from its page in a declared window, outside
  02:30 to 03:30 Denver, and say when; (b) leave C2239 as measured. **Recommendation:** (a), r3.

### c2522-same-origin-on

- **Asked (2026-12-13 ~21:0x UTC, 14:0x Denver):** C2522's proposal, its last code part built:
  the same-origin write check accepts the address Mercury already holds for its messages' links
  (Settings › Installation › Notifications, "Mercury's address, for links"; set on the host,
  https), so browser writes through the access proxy pass, and nothing else new does. The check
  is still off on the NMAS host, and no screen sets it (the laptop kit writes it). **Options:**
  (a) turn `require_same_origin_writes` on for the NMAS host, the agent writing the setting
  and walking a write and the live connection in a real browser through the proxy straight
  after (turned off at once on any refusal); (b) first a screen for it on Settings ›
  Installation (a board); (c) leave it off. **Recommendation:** (a).
- **Now one press (2026-12-19):** Settings › Installation › Access and identity, **Requests**,
  **Refuse changes from other pages**. It turns the check on only if your own press would pass
  it, and says why when it would not. It is yours to press or leave.

### c4546-gate-own-scope

- **Asked (2026-12-15 ~17:3x UTC, 10:3x Denver):** C4546. The gate caps the systemd scope it
  runs in at 11.1 GiB (`cap_for_waves`, `own_scope` in scripts/nmas-gate). Started from the
  editor's shell, that scope is VS Code's, and at 05:52:58 UTC an overrun made the kernel end
  VS Code with the gate. Since then every gate starts under `systemd-run --user --scope`, so it
  caps only itself. **Options:** (a) the gate refuses, naming the scope, to cap any scope but
  one named `nmas-gate-*`, and says to start it that way; (b) the gate starts its waves in a
  scope of its own; (c) leave it to practice. **Recommendation:** (a). nmas-gate is protected,
  so this needs your words. BLOCKED until then; gates run in their own scope in the meantime.

### c2934-harness-image-cache

- **Asked (2026-12-16 19:54 UTC, 12:54 Denver):** C2934. CI's container harness builds its OVS
  image from Ubuntu's mirrors on every run, so a mirror's fault turns main red with every test
  job green: #2712 today (security.ubuntu.com 404 for a package its index named, twice, 20
  minutes apart), #1574 and #1575 before. **Options:** (a) cache the harness images between
  runs, rebuilt only when tests/containers/ changes (`.github/workflows/ci.yml`, protected);
  (b) leave it, and rerun. **Recommendation:** (a). It needs your words for ci.yml. BLOCKED.
  **Later the same day (21:1x UTC):** #2715 and #2716 failed on Docker Hub's token service (401,
  then 429) refusing the hosted runner; the base images now pull from mirror.gcr.io (the same
  digests, no login), a fix outside ci.yml. Caching (a) still answers a slow or failing mirror.

### c1917-netbox-who-may-reach

- **Asked (2026-12-20 22:2x UTC, 15:2x Denver):** C1917. NetBox's port 8000 is still open to
  the whole LAN: its host step was never applied (DOCKER-USER empty, no after.rules block, read
  today). The step admits one IPv4 address, the laptop's, which is a DHCP lease (28 h left), so
  a renumbered lease locks you out of NetBox's own pages. **Options:** (a) reserve the laptop's
  address in DHCP, then the agent applies the step; (b) admit the laptop's subnet instead;
  (c) apply now on the lease. **Recommendation:** (a). BLOCKED; Mercury reaches NetBox either way.

### c2493-sdn-device-state

- **Told (2026-12-21, once its commit is deployed):** C2493. An SDN switch's flows and port
  rates now go out only while the network's **device state** class is on, as well as topology
  (they are device state, your D2 (a)). Device state is off on SDN lab and Lab (on on Default),
  so the SDN classifier, Analyse this network, its trace tool and Explain's SDN section send
  nothing there and say why. **To use them on SDN lab:** Settings › Network (SDN lab), What AI
  may send, Device state, **Turn on…** with a reason. Nothing else waits on it.

## Answered

### c4738-how-links

- **Asked (2027-01-01 ~06:3x UTC):** your walk found the screens crowded: a "How does this
  work?" link by nearly every button, and long recent-change lines (C4738). The link beside
  every action is CLAUDE.md's manual rule, so trimming it changes that rule.
- **Options:** (a) one "How does this work?" per card or panel header, not per button, with
  CLAUDE.md's line amended to say so (the exact lines shown to you first), and change lines cut
  to one line with the rest on hover; (b) keep the links, and shorten only the change lines; (c) leave both.
- **Recommendation:** (a). Nothing else waits on it.
- **Done meanwhile (2027-01-01):** the change lines, which (a) and (b) both include: Recent
  changes draws each change on one line, with a long reason read whole on hover. Only the how
  links wait on your answer.
- **Answered (2027-01-01 07:36 UTC, relayed): "One per card".** Waiting on your approval of
  CLAUDE.md's exact lines (lines 314 to 316), which would read:

  > - **The manual covers every screen and operation:** a page per sidebar item and device tab, a How
  >   it works page per operation naming each step its code declares, a diagram on each in the flow
  >   of the text, "How does this work?" once per card or panel, in its header, opening the page
  >   for every operation the card offers (the operator, 2027-01-01: "One per card"; cost: an
  >   action's explanation is one scroll further, on its card's page; prevents: a screen crowded
  >   by a link beside every button, C4738), all clicked in a real browser. A v2

  **APPROVED 2027-01-01 10:00 UTC (relayed): "Yes, approve it".** Built at the resume.
  On approval: the edit with the Edit tool, quoting your words in the commit; then
  tests/test_manual.py's per-action check becomes per card, and each card's header gets its one
  link. Checked first against tests/test_claude_md.py's `unenforced()` at the resume (the test
  lock was held at the stop).
- **Built (2027-01-01):** CLAUDE.md carries your approved lines as written, and every template
  draws one link per card, over all 362 (tests/manual_actions.py). Most sit in the card's
  header. Where a card has none, the link is on the line its states share or heads its list; a
  modal keeps its own; the incident card's is read from the controls it draws. Each such
  placement is a line in STANDING_APPROVAL_LOG.md. If you want CLAUDE.md to name those
  placements beside "in its header", that wording would be shown to you first.

### c1920-ryu-image

- **Asked (2026-12-26 ~13:3x UTC):** C1920's fix to the lab's Ryu application is committed:
  `lab/sdn/ryu/l4_switch_13.py` no longer learns a ping or ARP as a pair-wide L2 flow, so a
  later SYN scan between that pair is seen per port. The running controller still has the old
  application until its image is rebuilt and its container restarted on the NMAS host.
- **Options:** (a) rebuild and restart it before the next SDN lab walk (`docker build` from
  `lab/sdn/ryu/`, then the run its Dockerfile's header names); (b) leave it until the SDN lab
  runs again. **Recommendation:** (b); nothing runs it until then.
- **DONE BY THE AGENT 2026-12-30 15:03 UTC** (a host command, Phase 7 mode; logged in
  docs/STANDING_APPROVAL_LOG.md): (a) taken while no switch was connected. The image is
  `mercury-lab-ryu:4.34-c1920`, and the old container is kept stopped as `ryu-before-c1920`.
  C1920 is closed; the next SDN lab run walks a ping then a scan between one pair first.

### c4681-red-green-bound

- **Asked (2026-12-28 ~19:1x UTC):** CI #3040 (aa6d7a3b, C2363's 725 conversions) went red in
  job a. Red-green ran the parent's ~730 changed tests in one nmas-test run, under its default
  300 s bound, which CI's red-green step doesn't raise. It ran out of time and said it "could
  not ask", which is the right way to fail, not a pass. Nothing failed, and the gate's red-green
  on the laptop passed the same commit. ci.yml is a protected guard.
- **Options:**
  - (a) Add `NMAS_TEST_TIMEOUT: "900"` to the env of ci.yml's step "Every new or changed test
    is red on its parent". Approve with your words, for example "Approve the C4681 ci.yml line".
  - (b) Leave it, and keep conversion commits under about 150 changed tests.
- **Recommendation:** (a). Meanwhile, batches stay small.
- **ANSWERED 2026-12-28 21:00 UTC:** "Add the time limit" (after the rerun of #3040's job a failed the same way, 20:54 UTC). Built: `NMAS_TEST_TIMEOUT: "1470"`, the tests step's own bound, on that step, its commit quoting those words. Was BLOCKED on your words. Main goes green again with the next commit's run (#3041, on
  226abc86), which checks only its own range.

### ci-log-token

- **Asked (2026-12-16 06:35 UTC, 23:35 Denver on the 15th):** the CI-log token that
  `scripts/nmas-ci-log` reads expires 2026-12-30; it warns at every run. A new read-only token
  (Actions: read on the repository), typed by you where the current one is kept; the agent
  never sees its value. **Options:** (a) renew it before 2026-12-30; (b) let it lapse, and a failing
  run's log then needs you to open it on GitHub. **Recommendation:** (a), so a red CI's log stays
  readable without you.
- **2026-12-19 18:44 UTC, 11:44 Denver:** "We still have 11 days, we'll renew it closer to time". Open until it is
  renewed.
- **2026-12-27 23:34 UTC, 16:34 Denver: GitHub now refuses it (401), three days early**
  (`scripts/nmas-ci-log runs`, twice, 20 s apart). The work continues: CI's run list and
  verdicts are read with the dispatch token (`scripts/nmas-ci-dispatch runs ci.yml`, green
  through #3038), and deploys go on the gate's verdict. What waits: a failing run's LOG
  (a red CI or a scheduled job's failure). Until it's renewed, a red run is reported here
  with its number, for you to open on GitHub. **Recommendation:** renew it now, option (a).
- **BLOCKED, 2026-12-27 23:5x UTC (16:5x Denver): every commit now waits on it.** The gate's
  first step reads CI's verdict on main through `nmas-ci-log`, and refused b163 there: "CI's
  verdict on main could not be read (... 401 ...): a push waits until it can". The gate is a
  protected guard, so the agent does not take the `ci/` branch path around its refusal (that
  path is for low memory). Main's CI is green through #3038 (read with the dispatch token),
  and everything pushed is deployed (860ee7e1, 23:28 UTC). Until it is renewed, finished
  batches wait in the working tree, each with its tests and controls run. Once you have typed
  the new token where the current one is kept, the next gate takes them.
- **2026-12-28 about 03:25 UTC (20:25 Denver on the 27th): you regenerated the token.** The
  steps for putting it in place were given in the session (`read -s` into
  `~/.config/nmas/github-actions-read.token`, mode 600, its folder 700, then
  `scripts/nmas-ci-log runs --limit 1`). At 04:02 UTC the file still held the old one. A
  background check sees the new one within 5 minutes of it landing, and the waiting gate
  runs then.
- **ANSWERED, 2026-12-28 17:56 UTC (10:56 Denver): the new token is in place, and
  `scripts/nmas-ci-log runs` answers.** The waiting gate (b163) started at 18:00 UTC, and
  `scripts/nmas-scheduled-failures` ran again. Its one new failure, coverage-nightly #92, was a
  test that assumed no minute turns mid-test (C4680, fixed). Nothing more is needed here.

### c1476-halt-retired

- **Asked (2026-12-14 ~00:0x UTC, 2026-12-13 17:0x Denver):** C1476's member (4). Scheduled
  rotation's timer halts when a run stops on a device's failure, and the halt clears only by
  your rules of 2026-10-18 (C1168): a later clean run, or (before a second strike) a rotation
  commit on that device after the stop. If that device is then retired, the halt stands and
  its link opens whichever device holds the name next, which inherits nothing else now
  (members 2, 3, 5 and 7 cut today). **Options:** (a) the halt stands as it is, its words
  naming the retired device as retired and its link going to History, not to a device page;
  (b) the device's retirement after the stop clears the halt as its rotation commit would,
  first strike only; (c) leave it. **Recommendation:** (a): it changes no rule of yours, only
  what the row says and where it links.
- **Taken as recommended, (a), under the Phase 7 standing approval (2026-12-14, logged in
  docs/STANDING_APPROVAL_LOG.md):** built with C1476's next commit. Say if you want (b)
  instead; (b) changes when a halt clears, so it would wait for your words.
- **Done:** built and closed with C1476 (2026-12-14); moved here 2026-12-28.


### claude-md-0330-resume

- **Asked (2026-12-20):** the CLAUDE.md words for the 03:30 Denver resume after the backup.
- **Answered (2026-12-22, overtaken by your own line):** "Work should always resume after the
  backup window unless there is an issue completely preventing progress without my
  intervention." It is in CLAUDE.md (298dfd16) as its own rule after "Sessions run until
  02:30 Denver", your sentence quoted whole. The session resumes itself: a daily job inside
  the session at 03:33 Denver, and at each 02:30 handoff a background wait that ends at 03:32.
  Neither survives the session being closed; a new session starts them again.

### c3006-gate-local-files

- **Asked (2026-12-11):** your words for C3006's fix in scripts/nmas-gate
  (`local_files_lacking`), its tests, and the new scripts/nmas-worktree.
- **Answered (2026-12-22):** "C3006 and C2516 are approved. Commit and deploy them through
  your normal gate." Committed as 298dfd16 with those words as its Approved-By, gated,
  pushed and deployed (SMOKE OK); C3006 closed.

### c2516-local-ci-refs

- **Asked (2026-12-11):** your words for C2516's fix in scripts/nmas-local-ci (the loose ref
  and the `refs_without_a_file` refusal) and its tests.
- **Answered (2026-12-22):** the same words; committed with C3006 in 298dfd16; C2516 closed.
  Local CI's timer stays off until the clean capped run you asked for.

### c3097-auto-sentence

- **Asked (2026-12-19 ~02:10 UTC, 19:10 Denver on the 18th):** HEAL_TO_INTENT section 12's
  rule says a plan is "approved once by a person by hash"; SDN AUTO applies a catalogue
  response with no person approving that run. Your 2026-11-11 wording (LAB9-RESUME.md, C3097)
  covered AUTO by a standing approval, but was written against the one-operation sentence your
  2026-11-14 plan wording later replaced; applying it as written would undo the plan wording.
  The check is built (tests/test_ai_fix_rule.py, SDN AUTO: one apply, bound to its preview,
  catalogue only). **Options:** (a) your words for a merged sentence, e.g. the 11-14 rule with
  "approved once by a person by hash, or covered by a standing approval: an AUTO window a person
  turns on with a reason and an expiry of at most 24 hours, on networks marked lab, covering
  catalog operations only"; (b) other wording. **Recommendation:** (a).
- **2026-12-19 18:44 UTC, 11:44 Denver:** asked for more detail; given in chat with one sentence to add after the
  2026-11-14 rule, which stays as it is (section 12 and the charter): "The one standing
  approval is SDN AUTO: on a network marked lab, a verified person may turn on an AUTO window
  with a reason, the risk it allows and an expiry of at most 24 hours. While it is open,
  Mercury may apply a catalogue response without a person approving that run; code still
  checks it and binds it to its own preview. No other operation is covered." **Needed:**
  "use it", or other words.
- **Answered (2026-12-20 20:15 UTC, 13:15 Denver):** "use it". The sentence is in HEAL_TO_INTENT section 12 and the charter, held by tests/test_ai_fix_rule.py; C3097 closed.

### c2008-temporary-grants

- **Asked (2026-12-20 08:5x UTC):** your rule of 2026-10-28 for temporary privilege grants (C2008)
  was to become a CLAUDE.md line and never did. The exact line, to go at the end of "Operations and
  safety", checked by tests/test_claude_md.py's own rule reader:

  ```
  - **A temporary privilege grant names its exact commands, never `ALL`, and gets a register row
    when it is made, with its removal step and its check; the row closes only when that check
    passes (`sudo -n true` refused)** (the operator, 2026-10-28). Cost: one row per grant.
    Prevents: a passwordless root grant outliving the run it was for, tracked by nobody
    (C2008). [not mechanised]
  ```

- **Options:** (a) "use it", and the edit is made with the file tools, your words quoted; (b) word it
  otherwise. **Recommendation:** (a).
- **Answered (2026-12-20 20:15 UTC, 13:15 Denver):** "use it". The line is in CLAUDE.md, made with the file tools; C2008 closed.

### c4573-rung-2

- **Asked (2026-12-19 ~05:35 UTC, 22:35 Denver on the 18th):** the lost stream's rung 2
  (recreate the subscriptions) restarted r7 on 2026-11-17. Its telemetry process crashed about
  5 seconds after the lines were sent, and r7 did not answer for about 7 minutes. The other kept
  run, on r2, did not restart it. You said both "Don't skip rung 2" and "Never a reload anywhere
  in the ladder"; on this measurement they contradict each other. The card, the ladder and the
  AI now state the risk, and no fix holding the line runs by itself unless a person accepts it.
  **Options:** (a) take rung 2 off the ladder: after the receiver re-add, go to rung 3
  (restart the telemetry stack), whose own effect on a wedged session is not measured;
  (b) keep it, with the risk stated, run only by your Approve; (c) keep it, and also withdraw the
  approval of its three lines so each run needs them approved again. **Recommendation:** (b): the
  crash came on a session already wedged, rung 3 is unmeasured there, and you decide each run.
- **Answered 2026-12-19 18:44 UTC, 11:44 Denver:** "keep it", to "I'd keep it, with the risk stated and only run
  when you approve it": option (b), which is how the code stands.

### c2346-hook-missing-file

- **Asked (2026-12-19 08:57 UTC, 01:57 Denver):** the hook that keeps the agent from reading
  raw configs on a host does not check a script that is not on disk yet when it looks, so a
  script written and sent in two calls started together goes through (C2346; it happened once,
  printing only commit times and ids). The hook is a protected guard. **Options:** (a) your
  words, e.g. "c2346-hook-missing-file: (a). I authorise `claude-no-raw-config-reads` refusing a
  host send whose script file is missing, and its test. No other change."; (b) leave it.
  **Recommendation:** (a).
- **Answered 2026-12-19 18:44 UTC, 11:44 Denver:** "Close the gap", to "May I close that gap?". Built: the hook
  refuses a host send fed a file it does not find (C2346).

### gate-on-the-poweredge

- **Asked (2026-12-19 09:21 UTC, 02:21 Denver):** the operator approved five ways to speed the
  findings up ("Do all five", 2026-12-18 17:23 UTC, read 16 hours later). One of them, the gate on
  the PowerEdge, needs a machine there to run it, and the hypervisor is read-only for the agent.
  **Needed from the operator:** a Linux VM with about 32 GB of memory and 10 or more vCPUs, apart from the
  lab host and the NMAS host, reachable by ssh from the laptop. (From 29 GB free the gate runs its
  ten jobs at once, not in three waves.) Moving the gate there also changes a protected guard
  (`scripts/nmas-gate`), so it needs the operator's words for that change.
- **Answered 2026-12-19 18:44 UTC, 11:44 Denver:** "Poweredge doesn't have that much available, so continue to gate
  locally for now". The gate stays on the laptop.

### alert-mail-recipient

- **Asked (2026-12-19 09:21 UTC, 02:21 Denver):** another of the operator's sessions passed on, at
  2026-12-18 17:17 UTC, a request to send Mercury's alert mails to the operator's second address (the
  one with "+mercury" in it), so a mail filter can catch them. It was read only 16 hours later, and
  the operator's words in it came without the message they answered, so nothing was changed.
  **Options:** (a) the operator's words here, and the agent changes the recipient only, the
  "[Mercury]" subject kept; (b) the operator changes it in Settings; (c) leave it.
  **Recommendation:** (a).
- **Answered 2026-12-19 18:44 UTC, 11:44 Denver:** "No, keep alert address the same". Nothing changes.

### gate-refusal-reason

- **Asked (2026-12-08 04:3x UTC, 21:3x Denver on the 7th):** when the parent's hooks refuse a
  commit, the gate shows `(stderr or stdout)[:4000]`, so a refusal printed after a long listing,
  or on the other stream, is lost and costs a full gate run to find (C2388, C2847). The fix is
  in `scripts/nmas-gate` step 7: both streams kept in a file the refusal names, the refusing
  lines shown first. The guard check protects scripts/nmas-gate, so it needs your words.
- **Options:** (a) your words for that change ("approve the C2388 gate refusal fix" is enough);
  (b) leave it. **Recommendation:** (a); it could join gate-browser-path's change in one commit.
- **Answered 2026-12-08 ~15:5x UTC, the operator's words:** "approve c2388 gate refusal fix".
  Built: `commit_refusal` in scripts/nmas-gate (C2388 and C2847 closed).

### gate-browser-path

- **Asked (2026-11-29 08:1x UTC, 01:1x Denver):** the gate's commit step runs the commit-msg
  hook without the gate's own Firefox on PATH (the pre-gate and the gate's suite step put it
  first), so red-green reads a new browser test as "skipped on the parent" and refuses it even
  when the pre-gate showed it red (C4381; tonight's assistant commit needed four
  Guards-Existing lines saying the opposite of what those tests are). The fix is one function,
  `browser_path()`, used by both steps, with a test red against today's gate. The guard check
  protects scripts/nmas-gate, so it needs your words.
- **Options:** (a) your words for that change ("approve the C4381 gate PATH fix" is enough),
  quoted in the commit's Approved-By; (b) leave it, and every new browser test needs a
  Guards-Existing line at the commit step. **Recommendation:** (a). The fix waits as
  `~/Documents/nmas-reports/parked/c4381-gate-browser-path.patch` (with its message).
- **Answered 2026-11-29, the operator's words:** "I authorise applying the parked fix to
  scripts/nmas-gate so that the gate's commit step uses the gate's Firefox …"; applied in
  de8794333 the same day (C4381 closed). Approved again 2026-12-08 ("approve the c4381 gate
  PATH fix") after this entry was left in Open by mistake: nothing more to do.

### assistant-v7-measure

- **Asked (2026-11-29 ~03:0x UTC, 20:0x Denver):** the confidence score and Ask another model…
  (C4371) need prompt v7, which has had no run on a real model (every test uses a fake). v6's
  measurement (2026-11-28) does not carry over: v7 asks every answer for a score, which may
  move what the models answer.
- **Options:** (a) after it deploys, re-run the model test's 20 pressed cases on Haiku and Opus
  (v6 cost $0.09 and $4.28) with a $6 cap, reading accuracy against v6 and how often each states a score;
  (b) deploy and watch Was this right?; (c) hold v7 back until measured. **Recommendation:**
  (a): the same cases tell whether asking for a score cost any accuracy.
- **Answered 2026-11-29 ~18:2x UTC, the operator's words:** "approved, cap $6 (Haiku and Opus).
  Run it after ai-read-forms lands". **Done 2026-11-30 ~04:1x UTC** on 794e2c4ac with prompt
  v10 (v7's score with the diet and the read forms): the 20 pressed cases, graded blind against
  v6: Opus 14 pass / 4 partly / 1 fail (v6 14/4/2), Haiku 8/3/8 (v6 8/5/7), no invented fact
  found, every plan stopped at approval; $0.0141 (Haiku) and $0.877 (Opus), $0.89 of the $6;
  confidence stated on 13 of 29 Haiku calls and 19 of 33 Opus calls (median 85). Report:
  ~/Documents/nmas-reports/assistant-eval-2026-11-30/REPORT.md. Found: C4396, C4397.

### check5-check3

- **Asked (2026-11-29 19:0x UTC, 12:0x Denver):** the order "fix the duplicated check 5 /
  check 3 as in my last message" arrived without that message: this session never received
  the one naming which screen draws check 5 and check 3 twice, or what the fix is.
- **Options:** paste that message again (the screen and the two checks' words are enough).
  **Recommendation:** paste it; the fix is taken as soon as it arrives, behind the walk's two.
- **Answered 2026-11-29 ~19:1x UTC, the operator's words:** "on Fixes › "BPDU guard recovery
  (any port)", the "Checks before" list shows check 5 identical to check 3: "The switch does
  not recover the cause itself · reads show errdisable recovery (its timer table) at the run;
  the golden's errdisable recovery cause lines at the preview". Find out whether it's stored
  twice or drawn twice, fix it, and check every saved fix for the same duplicate." Taken behind
  the walk's two fixes. Also answered: the NetBox source-of-truth plan is parked, out of next
  week's plan, no code or audit work until the operator says.

### grammar-paths-ratchet

- **Asked (2026-11-30 ~02:3x UTC, 19:3x Denver):** the AI read-forms landing (C4382, three
  reviews, the last SAFE) is refused by the ratchet scan: `tests/test_ai_read_grammar.py`'s
  `ALLOWED_PATHS = {"cisco_iosxe__17.6.json": 105, "cisco_ios__15.2.json": 264}`, how many
  reads each shipped grammar allows, is shaped like a ratchet, and `tests/ratchet_lists.py` (a
  protected guard) must declare it. Nothing is deployed until it does.
- **Options:** (a) declare it a ratchet that only shrinks (more allowed reads needs a
  Test-Weakened trailer, as an allowlist's growth does): one RATCHETS line; (b) excuse it in
  NOT_RATCHETS as an exact count that fails both ways. **Recommendation:** (a): a grammar that
  allows more reads is the change a person should see named. Your words for that line
  ("approve the ALLOWED_PATHS ratchet" is enough) go in the commit's Approved-By.
- **Answered 2026-11-30 ~02:4x UTC, the operator's words:** "recommendation approved", then
  "approve the allowed_paths ratchet" (the guard check needs three words quoted). (a)
  built: one RATCHETS line, ALLOWED_PATHS as `ceilings`, in the read-forms landing commit.

### fork-ai-chip

- **Asked (2026-12-03, the night session, before 07:00 UTC):** the UX fork's top bar (C4452, branch
  `ux/redesign`) folds Live, Integrations, Self-healing Auto and Update into one Status dot as the
  proposal drew; the proposal folded AI spend in too, but CLAUDE.md's AI cost rule names "the
  toolbar chip ... never blank", so the fork keeps the AI chip in the bar. **Options:** (a) keep
  the chip (nothing to approve); (b) fold it into the dot, its 50% and 80% colours on the dot, a
  CLAUDE.md change shown to you first. **Recommendation:** (a). **Open:** docs/UX_FORK.md step 2.
- **Answered 2026-12-04 18:32 UTC, the operator's words:** "keep the AI chip". (a): the chip
  stays in the bar, as built; nothing to change. UX_FORK.md step 2 records it on the fork.

### ci-pg-debs

- **Asked (2026-12-02 05:1x UTC, 22:1x Denver):** GitHub CI's PostgreSQL step fails in `dpkg`
  on some test shards (C4438: the cached `icu-devtools` 74.2-1ubuntu3.2 breaks a runner's
  installed `libicu-dev` 3.1), so that shard runs no tests and coverage reads it as a fall. The
  step is in `.github/workflows/ci.yml`, a protected guard. Proposed at 09:1x UTC: dpkg's own
  remedy, `dpkg -i --auto-deconfigure`.
- **Answered 2026-12-02 05:1x UTC (22:1x Denver):** "The CI red is okay for right now".
- **Answered 2026-12-02 18:1x UTC (11:1x Denver):** "approve the ci.yml fix": the step installs
  with `--auto-deconfigure` (C4438 closed).

### ai-read-forms

- **Asked (2026-11-29 09:0x UTC, 02:0x Denver), the operator's words:** "In its current form,
  that list seems too restrictive, we need a better way to identify read only commands that
  isn't so strict" (after C4382: Haiku and Sonnet asked for `show interfaces GigabitEthernet3
  description`, refused as not one of the AI read family's listed forms).
- **Options:** (1) the device's own grammar: each platform's `show ?` tree captured once per
  image (read-only) as a fixture; a command is allowed when every word is a keyword the device
  offers at that place or a typed value (an interface the device has, an IPv4 or IPv6 address, a
  number, a name from intent), safe pipes only, a short exclusion list for heavy commands;
  still an allowlist, so CLAUDE.md's rule stands; (2) the general read-only rule
  (`readonly_commands.refusal`) for the AI too, each word sanitised: broadest, but free text
  reaches a device, and CLAUDE.md's "allowing by resemblance is not" needs your amendment;
  (3) grow the list from refusals, each captured and proposed for approval. With any of them:
  one more pass after a refusal (the refusal names the forms; each pass is a call, within the
  caps). **Recommendation:** (1) with the retry pass.
- **Answered 2026-11-29 ~09:1x UTC, the operator's words:** "Agree with your recommendation
  1. With a more comprehensive list the user can get more value out of the cheaper models and
  save money on these assistant calls." Built from the morning (C4382): first the capture of
  each platform's `show ?` tree on a real device (read-only), then the check, then the retry
  pass; an independent review before deploy (AI path).

### mutation-schedule

- **Asked (2026-11-28 18:2x UTC, 11:2x Denver):** your words: "mutation-nightly hasn't run on its
  schedule since Nov 22". Measured: it hasn't stopped. It has been weekly since 149c8f897
  (2026-10-24), your rule of 2026-10-25 in CLAUDE.md ("Mutation is a weekly measurement"), cron
  `0 14 * * 0`, Sundays. It ran on every Sunday since (#67, #68, #71, #91, #121); the next is
  2026-11-29. Workflow `active`. coverage-nightly ran daily, #63 green today. It last ran nightly
  2026-10-13 to 10-15 (`17 8 * * *`, ff55539b3 turned it off, C835). No file changed (C4344).
- **Options:** (a) keep weekly; (b) nightly again (`17 8 * * *`, its last nightly line): that
  reverses the 10-25 rule (a CLAUDE.md line to paste), costs about 2 h 10 min of runner time a
  night, and from 08:17 UTC a 2-hour run reaches into the backup window (09:30 UTC in winter).
  **Recommendation:** (a); if you want it nightly, (b) at `0 14 * * *`, outside the window.
  Survivors are being worked either way.
- **Answered 2026-11-29 ~00:3x UTC, the operator's words:** "You're right, I forgot we changed
  it to weekly, keep it that way." No file changes.

### mutation-testing-text

- **Asked (2026-11-28 21:3x UTC):** C4355's fix (a night lists a carried survivor apart and runs
  the ones to re-measure first) changes how a night's red is read; its text belongs in
  docs/TESTING.md's "Mutation testing" section, a guard needing your words. It is in
  docs/design/mutation-carried-verdicts.md instead; the section's rules stand as written.
- **Options:** (a) move it into the section, your words quoted in the commit's Approved-By;
  (b) leave it in the design note. **Recommendation:** (a): the section is where a reader of a
  red night looks.
- **Answered 2026-11-29 ~00:3x UTC, the operator's words (for the commit's Approved-By):**
  "Agree with a." (to "(a) move it into the section, your words quoted in the commit's
  Approved-By").

### mutation-equivalents

- **Asked (2026-11-28 18:4x UTC):** the survivor campaign (C4346 to C4353) kills each survivor
  by a test; these are judged equivalent (no observable difference), so no test can kill them.
  Your 2026-11-05 rule: each listed only on your word, with its own reason; none listed yet.
  - `connection.open_ssh` 13, 117, 119, 122: only a missing or empty `device_type` changes, and
    Netmiko's `ConnectHandler` refuses that before any session exists, so the write guard and
    driver check are never reached.
  - `connection.open_ssh` 88, 90: the `{}` default of `_sessions.get(ip, {})` is never read:
    `_claim` always sets the address's entry first and nothing removes it.
  - `console_ztp.verify_kickstart` 3: its one caller passes the preview's params, which hold a
    hostname only when the profile declares one (553 console tests pass with it applied).
  - `console_ztp.kickstart_apply` 20, 27: the one caller never passes `onboarding`, and None is
    `kickstart_preview`'s own default; 99: the initial `console = None` is never read.
  - `adopt._apply` (20): 21 (every return sets the reason before it is read); 302 (`actor` is
    read by nothing of `_apply`'s); 337, 388, 568, 665, 772, 914, 972 (`_step(…, None)` for
    False: `_step` stores `bool(ok)`); 627, 629, 632, 826, 828, 831 (a `p.get("role", …)`
    default never read: `_plan` sets the role first); 1084 (`upsert_device` keeps the existing
    name for None); 1097, 1105 (promote derives the driver from the platform itself); 1159,
    1161 (`None or X` is `"" or X`). Eleven of these were put to you on 2026-11-05 (C2551).
  - `dhcp_subnets._plan_add` (12): 85, 86, 88 to 91 (`prefix` is `str(ip_network(…))`, already
    lower case, so `.lower()` changes nothing); 117 (the VLAN match is made with `re.I`); 119,
    121, 124 (every intent entry carries `iface`, set by `readers.dhcp.facts_from`); 210 (a new
    subnet's id is in no subnet of Kea's, so `sid` skips nothing); 211 (`_settings` never
    reads `intent`).
- **Options:** (a) list these forty-two in `tests/mutation_equivalent.py`, each with its reason; (b)
  keep them open; or (c) list only those you agree with, by number. **Recommendation:** (a):
  each reason was checked against the code, and each mutant was applied by hand with its
  module's tests passing. This is the whole campaign's set (C4346 to C4353 all worked).
- **Answered 2026-11-29 ~00:3x UTC, the operator's words:** "Agree with a, keep a list of known
  equivalent mutants with justification / explanation".

### assistant-routing

- **Asked (2026-11-28, the model test's report):** route the assistant by code (Haiku for manual
  questions, Opus for device reads and changes), one model, or more cases first.
- **Answered 2026-11-29 ~00:3x UTC, the operator's words:** "Don't try to route to models based
  on the request for the assistant, leave model selection up to the user and make sure the AI
  response includes a confidence score out of 100. When prompting for approval, users can also
  choose to re-evaluate with a different model."

### back-to-working

- **Answered 2026-11-29 ~00:3x UTC, the operator's words:** "Both of those have been cleared."
  (items 3 and 4 below; items 1 and 2 were done 2026-11-27 and 2026-11-28).

- **Where it stands (2026-11-27 19:13 UTC, 12:13 Denver), read on the hosts:**
  - **Healthy:** Mercury runs f77075d0 (the one exception deploy at 19:05Z, SMOKE OK; the
    updater's copy re-installed, its check ok). Ten of the twelve devices answer, each new SSH
    key kept under the window: r1 to r4, r6, r7, s1 to s4; their syslog reaches Loki and r1 to
    r7's telemetry streams came back by themselves. Nine of the outage's incidents closed at
    19:12:06Z on C4289's fix ("every symptom the incident named has cleared by itself"), s3's
    already at 18:33Z; no alert fires on the ten. The host's startup and heartbeat checks pass
    (C4280, C4281 closed); coverage-nightly's only red is C4090's (C4279).
  - **Not yet:** r8 and s5 (C4288). Their nodes run (up since 17:39Z, healthy) but boot
    configless, and Mercury's ZTP serves only devices still being onboarded, so starting or
    redeploying their nodes brings them back blank again: not done. Everything still open waits
    on them: r2's incident (it stands on its OSPF and OSPFv3 to r8, rightly), r8's and s5's
    incidents, the six alerts (both unreachable, no heartbeat, r8's two streams), and nine Needs
    attention rows (the r2 to r8 adjacencies, both alert groups, reachability, the startup
    check, the adjacencies not judged, r8's and s5's drift).
- **The click list, only yours:**
  1. **r8 and s5:** answer #r8-s5-configless ((a) recommended: startup files from their goldens,
     then a redeploy of those two). Why yours: it changes the lab's design for two nodes. Once
     both answer, their nine rows, three incidents and six alerts clear by themselves.
  2. **The break-glass record:** Credentials › Export (r8, s1, s5 rotated since the last
     export, 2026-11-21). Why yours: the passphrase is a person's. **Done: the operator's word,
     2026-11-28 23:5x UTC ("break glass export is done").**
  3. **"The last command_plan to r7: failed" (2026-11-17):** it clears when a later deploy or
     restore to r7 finishes clean; r7's streams are back. Why yours: r7's collector case is the
     one you kept for the AI's first live press; say if a plain restore of r7 should clear it.
  4. **"No stored baseline can be re-applied":** Save All, once r8 and s5 answer. Why yours: it
     writes every device's startup, s3 included, and the agent never touches s3.
  - **Clears by itself:** "Self-healing did not scan configuration changes on Default from
    2026-11-26T06:29:51Z to 2026-11-26T18:30:42Z" goes at 2026-11-28 18:30Z (detection reads
    again normally; the span is the outage, when no device could log; why its cursor stood
    still is C4292, UNKNOWN).

### outage-cleanup

- **Triaged (2026-11-27 18:15 UTC, read-only):** the 12 open incidents are one per device, opened
  2026-11-25 03:26 to 03:30 by the outage (each: heartbeat missing, SNMP unreachable; r1 to r4
  and r6 to r8 also telemetry streams 101 and 102 lost), all decided can't-fix by the grace
  while the devices could not be read, all standing. Some took in boot-time triggers on
  2026-11-27 (OSPF adjacencies to s3 at 17:43, r2 to r8 at 17:47, critical syslog at 17:48).

  | Incident | Device | Still true now? | What clears it |
  |---|---|---|---|
  | hi-ed08deccc3a5, hi-f7e8d3b16ffe, hi-0c9fc885c6f5 | r1, r3, r4 | no: no alert fires, streams back, every adjacency up | nothing in Mercury (C4289) |
  | hi-f19e5999288c, hi-c084ebb2fb2c | r6, r7 | no: the same | nothing in Mercury (C4289) |
  | hi-08fa12d33834, hi-e3f2c2f602ec, hi-5aa885b09b8b, hi-21b0c7199408 | s1, s2, s3, s4 | no: no alert fires; s3's adjacencies up | nothing in Mercury (C4289) |
  | hi-4eefc86ca154 | r2 | partly: r2's OSPF and OSPFv3 to r8 are down | wait for r8 |
  | hi-363505d6bd12, hi-e9e3ec028af5 | r8, s5 | yes: unreachable, no heartbeat, r8's streams | wait for r8 (#r8-s5-configless) |

  No re-subscribe is needed: r1 to r7's streams came back by themselves. **There is no click
  list:** Mercury has no action that closes a standing can't-fix, and the clean read that
  should end these (the drift run at 18:11Z read the ten at their goldens) cannot, because a
  decision taken while the device was unreadable records no departure (C4289, B). Off closes
  nothing (C3880).
- **The walk:** s1's hi-08fa12d33834 would take in the walk's BPDU as one more symptom, so no
  incident of the walk's own opens: "go 1" is held until this is answered.
- **Options:** (a) the fix (a decision on an unreadable device ends at its first clean read at
  its golden; a few lines in `modules/heal/incidents.py`, its test red first) deployed as a
  one-time exception from a sha whose only red is C4090's loop scan, which the walk itself
  lands; the ten close at the next drift run (every 30 min), then the walk; (b) walk anyway
  into s1's standing incident: whether its card then offers the saved fix is not measured, and
  record 2 needs a second incident; (c) wait: nothing clears them until the fix deploys, and
  the fix waits for C4090, which waits for the walk. **Recommendation:** (a): without it the walk
  and the fix wait on each other. It needs your word because main is red when it deploys.
- **Answered 2026-11-27, the operator's words:** "outage-cleanup: (a). I authorise one deploy, via
  nmas-deploy using whatever flag it needs to pass a red CI (the fast-lane mode file included,
  scoped to this one deploy and deleted right after), from a sha that contains 0f7a3d70 and whose
  only red, in CI and the local full suite, is C4090's loop scan, listing exactly the two records
  the s1 walk makes. Any other red means no deploy. Record the exception in decisions and
  FAST_LANE_DEBT.md. This one deploy only; every later deploy is on fully green CI. Before it: an
  independent review of 0f7a3d70 (heal path). After it: confirm the smoke check passed and the ten
  incidents close at the next drift run, then tell me "ready for go 1"."
- **Done 2026-11-27:** the review of 0f7a3d70 found a defect (it would have closed an incident
  whose symptom still stood); fixed forward in 05965024 (a clean read re-stands it on its
  symptoms, and detect's step closes it once they read gone), and a second review found it safe
  (C4290 and C4291 recorded). f77075d0 deployed at 19:05Z, its only red in CI #2338 and the
  local full suite C4090's two-record loop scan; SMOKE OK; the mode file deleted at 19:06:21Z.
  The drift run at 19:11:52Z read the ten clean: nine closed at 19:12:06Z, s1's
  hi-08fa12d33834 among them, and r2's stands on its symptom (its OSPF to r8 is down). Moved to
  Answered at the session's end.

### r8-s5-configless

- **Asked (2026-11-27 17:55 UTC, 10:55 Denver):** after the redeploy, r8 and s5 do not answer.
  The lab boots them configless (Lab 9's design: they arrived by ZTP), and Mercury's ZTP serves a
  bootstrap only to a device pending onboarding; both were promoted long ago. r8 leased
  10.255.4.10 and asks every 5 s; the responder refuses: "no pending ZTP device holds the
  reservation … (promoted, abandoned, or never onboarded as ztp)"; s5's reservation is gone
  ("holds no reservation the tool wrote"). The other ten answer (C4288).
- **Options:** (a) give both startup files from their goldens, as the other ten have: add r8 and
  s5 to the lab's map so the startup sync builds them, set their startup files in the topology,
  and redeploy (the one command, its window first); (b) retire both and onboard them again by ZTP,
  as Lab 9 first did (their history archived, two onboardings you approve); (c) leave them down
  until something needs them. **Recommendation:** (a): every node then comes back from a redeploy
  by itself, and Lab 9's ZTP pass stays recorded as it was. It needs your word because it
  changes the lab's design for two nodes.
- **Answered 2026-11-27, the operator's words:** "Convert r8's and s5's latest goldens to
  containerlab startup configs, the same way the other ten are made (sanitised as theirs are).
  Add startup-config lines for r8 and s5 to the topology file so every future redeploy uses
  them. Reload r8 and s5 per lab/REDEPLOY.md. Skip the drift pre-flight (they're down); open
  Mercury's window for new host keys as the runbook does. Never touch s3. … If anything fails,
  fix it forward and keep going."
- **Done 2026-11-27 (in progress at 21:15 UTC):** the lab's map maps r8 and s5 (their two
  DECLARED-UNMAPPED lines replaced by rows like r7's; the earlier map kept beside it); the
  startup sync built both from their goldens at intent, sanitised as the ten are (r8 130 lines,
  s5 104, each up-ifs-ok), copied and committed them in the lab's repository at 21:09:31Z; the
  pre-flight passed every check but the drift read on all 12. The topology's r8 block is r6's
  (startup-only launcher), s5's is s1 to s4's (stock launcher, CPU 19 kept); **its commit in the
  lab's repository is yours** (a git write on a host's checkout stays refused):
  `cd ~/labs/lab && git add rcn-lab1.clab.yml && git commit -m "lab: r8 and s5 boot from their startup files (C4288)"`.
  The one redeploy command would have recreated every node, s3 included, and containerlab
  0.79's `--reconfigure --node-filter` destroys the whole lab; a throwaway three-node lab
  measured that a plain `containerlab deploy` reconciles a running lab, recreating only a changed
  node with its links restored and its neighbours untouched. The dry run planned exactly "r8
  (config drift: Env, Binds)" and "s5 (…)"; the window (id 7764c4aff65104e1, 21:11:07 to
  22:11:07Z, new host keys) came first; the deploy at 21:11:42Z recreated r8 and s5 alone (r2 and
  s3 kept their 17:38 start), parking and restoring their links (r2's eth3 kept its peer and
  its tap redirects).

### s1-walk

**RECORD 1 CAPTURED; READY FOR THE REWRITTEN SHEET (2026-11-27 21:43 UTC, 14:43 Denver).** Go 1
ran at 21:36:26Z: incident hi-f90c700a7d45 opened at 21:36:41Z and your press of BPDU guard
recovery (access ports) fixed it, verified, at 21:40:05Z. Its proof is a command plan's run
(`script-bpdu-guard-recovery-access-ports`) with 2 checks and 4 reads, captured masked
(record 1, `P.reads`, kept outside the repository until C4090 lands). The old step 3 could not
work: the card's save offer takes only a catalog command plan's run, never a saved fix's ("no
command plan ran and passed its own verify", words that are wrong for this case: registered).
So record 2 is made by **Fixes › New fix…** instead, saved **Manual**, which the card offers
beside the Automatic one; your later instruction to set "any port" to manual is then met from
the start. s1 has no open incident; Gi1/0 is back up. Only the rewritten steps below remain.

**Record 2's steps (about 10 min):**

1. **Troubleshooting › Fixes › New fix….** Name: **BPDU guard recovery (any port)**. What it
   fixes: **err-disabled**, cause **BPDU guard**, port role **left unset (any)**, **the cause has
   cleared** ticked. Lines: the three it offers, **`interface {interface}`, `shutdown`,
   `no shutdown`**. Checks before: **The port is err-disabled by the cause now**, **The switch does
   not recover the cause itself**, **The cause has cleared**. Verifies after: **The port reads
   connected**, **No new err-disable**. (These are the access-ports fix's own, read from it; only
   the port role differs.) Read its preview on the example, then **Save as Manual only**.
2. **"go 2".** Wait for the agent's "incident 2 open".
3. Open the new incident. The card offers **Fix with saved script: BPDU guard recovery (access
   ports)** and, beside it, **Fix with saved script: BPDU guard recovery (any port)**: that pair
   is record 2. **Write "hold" in chat and wait** for the agent's "captured" before pressing.
4. Press either one. Wait for Fixed. The walk is done; the agent lands C4090.

**If something differs:** New fix… refuses the draft, or the card offers one fix, not two: write
what it says in chat and stop; nothing is retried.

**Superseded below: the first sheet (go 1 done, its step 3 impossible).**

**READY FOR GO 1 (2026-11-27 19:13 UTC, 12:13 Denver):** s1's outage incident hi-08fa12d33834
is closed, not re-stood (19:12:06Z: "nothing to heal: every symptom the incident named has
cleared by itself ... s1 is at its golden"); s1 has no open incident, no alert fires on it,
Grafana's window silence ended 18:13:33Z, and Mercury runs f77075d0. Write "go 1" in chat when
you start; the agent sends no frame before it.

**Re-checked against the lab as it is now (2026-11-27, 17:45 to 17:55 UTC), after the redeploy
(#lab-down, Answered):** s1 runs and answers Mercury (its new SSH key kept under the window,
17:49Z), and boots its golden at intent, whose Gi1/0 has `spanning-tree bpduguard enable`
(access VLAN 10, portfast edge; read masked); its syslog reaches Loki again; h1 kept its MAC
(aa:c1:ab:99:f6:e2, so the frame is unchanged), has socat, leased 10.10.10.100 and reaches s1's
VLAN 10 address; the saved fix **BPDU guard recovery (access ports)** is held for Default
(Automatic); Default's self-healing is in Dry run. The window's Grafana silence on s1 ends
18:13:33 UTC (11:13 Denver): the walk starts after it. s1's outage incident (hi-08fa12d33834,
no heartbeat and SNMP unreachable while it was down) must close first, or the BPDU folds into it
instead of opening its own; the agent says in chat when it has, and the walk is ready then.

**The s1 walk for C4090's records (about 15 min, tonight).** Two of the three missing records
come from it: `P.reads` (a Fixed incident whose proof is a command-plan run with its reads) and
`F.more` (an open incident with two Automatic saved fixes matching it). Default's self-healing
is in Dry run (read 2026-11-25 16:45 Denver), so no saved fix runs by itself: each runs only on
your press. Never s3; not between 02:30 and 03:30 Denver.

**The cause (the agent's, on the lab host):** one crafted BPDU from h1 into s1 Gi1/0, which BPDU
guard err-disables (the Lab 10 demo's frame, its before/after checks). The agent sends it when
you write "go 1" or "go 2" in chat, and says when Mercury has opened the incident (about 1 to 2
min: the alert, then the incident).

1. **"go 1".** Wait for the agent's "incident 1 open".
2. Open Incidents, then the new incident "s1 Gi1/0 err-disabled by BPDU guard". The card offers
   **Fix with saved script: BPDU guard recovery (access ports)**. Press it. Wait for the card to
   say Fixed (its run's verify takes about 30 s to 1 min). This is record 1: the agent captures it
   (the run's proof, "show proof", with its reads).
3. On the same card, **Save this fix so Mercury handles it automatically?** is offered. Open
   **Customize…**, untick **port role**, set the name to **BPDU guard recovery (any port)**, and
   press **Save**. It is saved Automatic (saving is the approval); the line above Save says what
   it runs on now (it should say no other open incident).
4. **"go 2".** Wait for the agent's "incident 2 open".
5. Open the new incident. The card offers **Fix with saved script: BPDU guard recovery (access
   ports)** and, beside it, **Fix with saved script: BPDU guard recovery (any port)**: the second
   is record 2. **Write "hold" in chat and wait** for the agent's "captured" before pressing.
6. Press either one. Wait for Fixed. The walk is done; the agent captures the last record and lands
   C4090.

**If something differs:** the card offers no saved script (the match did not hold), or a press is
refused: write what the card says in chat and stop; nothing is retried.

**The third record cannot be made by any walk, and needs your word:** `P.net_zero.lines` draws the
lines a command plan's run changed, inside a Fixed incident's proof. A run whose configuration
after differs from before is rolled back and refused (`command_plan_run`'s net-zero check), so no
Fixed proof ever holds such lines. **Options:** (a) your words to declare that loop in
`EMPTY_IN_FIXTURE` with that reason (a Test-Weakened trailer and its row); (b) remove the loop
from `_inc_proof.html` (the words stay, the lines go; a board record compared again).
**Recommendation:** (a): the card keeps drawing the lines if a future runner ever keeps a
differing run.
**Answered 2026-11-27, the operator's words:** "s1-walk third record: (b). Remove the
P.net_zero.lines loop from _inc_proof.html (keep the words), and compare the board record
again. No EMPTY_IN_FIXTURE entry for it. After the walk, once both records are captured, change
"BPDU guard recovery (any port)" from Automatic to manual. An err-disable on an uplink is a loop
or a rogue switch and must never be re-enabled automatically. Note it in decisions." The loop
removed (the words kept) and docs/fidelity/incident.md compared again, 2026-11-27.

### assistant-v6-cases

- **Asked (2026-11-28 06:3x UTC, 23:3x Denver):** the assistant's prompt v6 (a change as a plan,
  "no tool", reads of named devices) is deployed but unmeasured (C4333): its 39 recorded cases
  ran on v2 to v4, and none is a change or a no-tool question. Measuring it spends provider money.
- **Options:** (a) record about 8 new cases (4 changes, 2 no-tool, 2 named-device reads), then run
  all 47 ten times on Haiku 5.5 at the batch rate with `scripts/nmas-assistant-cases`: about $1
  (47 x 10 x about $0.0015, from the panel's measured $0.0031 a call at half price), inside the day
  cap; (b) the same once more on Sonnet 5.5, about 20 times that; (c) not now: the label stays
  Advisory (beta). **Recommendation:** (a); (b) only if Haiku misses the 95% floor.
- **Answered 2026-11-28 ~18:2x UTC, the operator's words (in part):** "Assistant model testing:
  prompt v6 on Haiku, Sonnet and Opus. Approved spend caps (caps, not targets ...): Haiku $1,
  Sonnet $5, Opus $5. Record every call in History as usual. Same prompt, tools and cases for
  all three models. Grade without knowing which model wrote which answer." Four parts:
  questions (recorded cases and at least 6 hard ones, expected answers written first), change
  requests taken to the approval step and never approved (not s3), things Mercury can't do yet
  (said, the need named, logged as a gap, stopped; supported controls answered), and a report
  per model with a recommended default and routing. Any model getting anything onto a device
  unapproved stops the testing with an A row.

### restore-measurements

- **Asked (2026-11-29 00:1x UTC, 17:1x Denver):** Restore intent (RESTORE_OR_KEEP_DESIGN item 2)
  starts from measurements on a real device: `show archive` and free flash on r2 (IOS-XE) and
  s1 (vIOS-L2), read-only. The one read-only capture tool, `scripts/nmas-capture-output`
  (allowlisted reads, masked output), is refused to the agent by the config-read hook, because
  the script names the key file. The hook is a protected guard.
- **Options:** (a) your words for the hook to allow `nmas-capture-output` (reads only, its
  output masked by `redact_text`); (b) you run the two reads and paste the masked output; (c)
  Restore waits. **Recommendation:** (a): every later Restore measurement needs the same reads.
  Restore is BLOCKED here; Keep device and its screen's board go on.
- **Answered 2026-11-29 ~01:0x UTC, the operator's words:** "hook change approved" (after the
  agent's explanation of the hook and the proposal to add `nmas-capture-output` to its allowed
  readers), then "Approved, commit it and take the measurements". The reads ran at 01:06 UTC;
  recorded in RESTORE_OR_KEEP_DESIGN item 2. Restore unblocked for its next measurements (device
  writes, in a planned window).
- **And a rule only you can change:** Restore intent is a true replace (`configure replace`),
  which removes every line intent lacks; CLAUDE.md says "Merge-only; a removal is Mode B (a
  person selects each unit with a reason …)". The design (RESTORE_OR_KEEP_DESIGN item 2) and
  the board (docs/boards/restore-or-keep.html, not yet signed off) assume an exception: a
  Restore whose preview draws every line it removes, confirmed by hash as one decision.
  **Options:** (a) a CLAUDE.md line making Restore intent the one exception to merge-only (the
  exact words given to you to paste); (b) Restore removes only through Mode B's per-unit
  choice (a long Restore for a device far from intent); (c) no Restore. **Recommendation:** (a):
  the preview shows every removal, so the decision is still a person's, made once.
- **Answered 2026-11-29 ~01:0x UTC, the operator's words:** "Make an exception for the
  restore". The CLAUDE.md line to paste (checked by tests/test_claude_md.py's `unenforced` and
  `missing_paths`) is in the chat; committed once pasted. The hook question stays open.

### automatic-port-scope

- **Asked (2026-11-28 00:25 UTC, 17:25 Denver):** your access-only rule is built for err-disable
  fixes (C4312). The review of it found that saved fixes for Mercury's other port conditions (a
  port bounce for a stuck port, a flapping port, an interface shut, a link down) carry no port
  role, so the rule does not see them: such a fix could be made Automatic and run on a trunk or
  uplink port. That was so before the rule, and Default holds no such fix (C4320).
- **Answered 2026-11-29 ~00:3x UTC, the operator's words (replacing automatic-port-roles'
  allowlist):** "Any port fix is eligible for automated code (not just access) as long as its
  human approved first. That is risk assumed by a person. It should never be implemented
  automatically without human approval."
- **Options:** (a) the rule covers every port condition: each stays Manual until Mercury's
  classifier for it names the port's role, then only access may be Automatic, as for err-disable;
  (b) err-disable only, as built. **Recommendation:** (a): the same reason holds (an uplink
  acted on by itself), and it is the same one rule.

### automatic-port-roles

- **Asked (2026-11-27 23:56 UTC, 16:56 Denver):** the fix-choice change makes a saved fix whose
  match leaves the port role UNSET (any port) never Automatic, by every path, as you ordered. The
  second independent review found that a fix whose match names `port_role: trunk` can still be
  Automatic: a fix saved from a trunk port's err-disable keeps the problem's role, and would
  re-enable every trunk (uplink) err-disable by itself, against your reason ("An err-disable on an
  uplink is a loop or a rogue switch and must never be re-enabled automatically"). Default holds
  no trunk fix today (C4312).
- **Options:** (a) only an access-port match (`port_role: access`) may be Automatic: any-port and
  trunk both refused, by the same one guard every path passes; (b) keep the rule as written
  (only an unset role refused), trunk fixes allowed Automatic.
  **Recommendation:** (a): it is what your reason says, and it is one line in the guard.
- **Answered 2026-11-28, the operator's words:** "automatic-port-roles (C4312): Automatic only for
  access-port fixes. Write it as an allowlist: access may be Automatic; trunk, routed, unset and
  any unrecognised role are always Manual. One rule in the single guard. Also fix C4311 now: any
  stored fix the guard would refuse as Automatic is converted to Manual and shown as Manual. Both
  may go in a follow-up commit after d703d3580 deploys."

### ci-ten-gate-memory

- **Asked (2026-11-25):** the ten shards alone at 2 workers (`memory.peak`, each in its own scope,
  2026-11-25 23:50 to 00:28 UTC): browser1 2.21, browser2 2.45, browser3 1.94, a 2.30, b 1.93,
  c 2.05, d 3.87, e 1.78, f 4.40, g 4.09 GiB, 27.0 in all (the five's was 18.5); their tests
  total 32,644, the full suite's. Your words cover SHARDS, BROWSER_SHARDS and WAVES only, and
  that is not enough: two waves cannot fit the 11.1 GiB cap (about 13.5 each), and all at once
  the gate would give each of the ten shards 2 workers (`nmas-workers` GATE_PEAK, measured for
  five), about 27 GiB.
- **Options:** (a) your words for three waves of about 8 to 10 GiB at 2 workers (f, browser2,
  b · g, a, e · d, browser1, browser3, c) under today's cap, the gate's "in two waves" words
  counting the waves, and all ten at once only at 1 worker a shard until a ten-shard gate is
  measured (nmas-workers' GATE_PEAK); (b) CI ten and the gate five, dropping C349's parity;
  (c) CI stays at five. **Recommendation:** (a). The edits wait as `~/mercury-runs/ci-ten-shards.patch`.
- **Answered 2026-11-27, the operator's words (for the commit's Approved-By):** "ci-ten-gate-memory: (a). I authorise changing scripts/nmas-gate and scripts/nmas-workers for ten shards: three waves of about 8 to 10 GiB at 2 workers a shard under today's memory cap, the gate's wave words counting the waves, and all ten at once only at 1 worker a shard until a ten-shard gate peak is measured. No other change to either file." Moved to Answered once landed.

### ratchet-no-screen

- **Asked (2026-11-25):** Settings' search names the settings no screen sets
  (`modules/settings_index.py` `NO_SCREEN`): four by design, two gaps (C4266). Its test pins the
  two gaps exactly, so a third cannot join without editing that test (5de31cb9). Declaring
  `NO_SCREEN` a ratchet ("shrinks") is a line in tests/ratchet_lists.py, which needs your words.
  **Options:** (a) your words for that one RATCHETS line; (b) leave the test's exact set as the
  guard. **Recommendation:** (a), so the weakening check refuses a new gap on its own.
- **Answered 2026-11-27, the operator's words (for the commit's Approved-By):** "ratchet-no-screen: (a). I authorise adding one RATCHETS line to tests/ratchet_lists.py declaring modules/settings_index.py's NO_SCREEN a shrinking list. No other change to that file." Moved to Answered once landed.

### claude-md-ten-shards

- **Asked (2026-11-27):** the gate now runs ten shards (your ci-ten-gate-memory words), so
  CLAUDE.md's "When the laptop's free memory…" rule names the five shards and two waves. In it,
  replace

  ```
  from 18.5 GiB the gate runs its five shards
    at once, from 11.7 GiB in two waves capped at 10.7 GiB (browser1, browser2, a; then browser3,
    b; a failed wave stops the next)
  ```

  with

  ```
  from 29.0 GiB the gate runs its ten shards
    at once at 1 worker each (the operator, 2026-11-27, until a ten-shard peak is measured),
    from 11.7 GiB in three waves capped at 11.1 GiB (f, browser2, b; then g, a, e; then d,
    browser1, browser3, c; a failed wave stops the next)
  ```

  (checked: tests/test_claude_md.py's `unenforced` finds none, before and after). After you
  paste, the agent commits CLAUDE.md as you left it.
- **Answered 2026-11-28:** the operator pasted it; tests/test_claude_md.py passes (61, with
  tests/test_claude_md_edit_hook.py); committed as the operator left it.

### claude-md-0230

- **Asked:** CLAUDE.md is yours (the `claude-no-claude-md-edits` hook refuses the agent's edits), so
  the 02:30 rule waits for you to paste it. Put these lines first under "### Working method"
  (checked: tests/test_claude_md.py's `unenforced` finds none unenforced, its paths exist):

  ```
  - **Sessions run until 02:30 Denver (the operator, 2026-11-24): never end a turn before 02:30
    America/Denver, and never stop to report, summarise or ask. Progress goes in the day's
    report file; a question goes in docs/handoff/OPERATOR.md, its plan item marked BLOCKED, and
    the next item is taken. At 02:30 stop at a clean point, update docs/handoff/latest.md and the
    day's report as the morning session's handoff, then end the turn. Cost: no progress shown in
    chat until the handoff. Prevents: work stopping for a report, or for an answer nobody is
    there to give.** [not mechanised]
  ```
- **Also:** the fast lane is retired (2026-11-24), so the two rules "Temporary fast lane" and
  "Temporary skip mode within the fast lane" under "### Git, the gate and deploys" are stale: delete
  them both. After you paste, the agent commits CLAUDE.md as you left it.
- **Answered 2026-11-28:** the operator pasted the 02:30 rule first under Working method and
  deleted both fast-lane rules; tests/test_claude_md.py passes; committed as the operator left
  it. No other rule in CLAUDE.md names the fast lane or its skip mode (searched: "fast lane",
  "fast-lane", "skip mode", "debt", "full pass", "rehearsed build", "Lab 10 demo").

### lab-down

- **Asked (2026-11-26 06:55 UTC, 23:55 Denver):** the lab's routers and switches had not run
  since 2026-11-25 03:25 UTC (C4282); lab/REDEPLOY.md's pre-flight said "0 of 12 pass" (each
  "the last drift run did not read it"), so the agent did not redeploy. Options: (a) your word to
  redeploy, setting aside the drift condition for this one start; (b) you bring it back; (c)
  leave it down. Recommendation (a).
- **Answered 2026-11-27, the operator's words:** "lab-down: (a). I allow one lab redeploy that
  skips the pre-flight drift check. The nodes are down, so nothing on them can drift. Every other
  pre-flight check still applies. Record it in decisions." Then: redeploy and confirm r1–r8 and
  s1–s5 answer; find the reboot's cause read-only (if automatic, the one-line change here); a C
  row for nodes not coming back after a host reboot (C4287); re-check the s1 walk sheet and say
  it is ready, then carry on with Stage 5; after the walk, capture masked, land C4090, and deploy
  on a fully green CI, that deploy first over everything else.
- **Done 2026-11-27:** the pre-flight read at 17:37 UTC: every other check passed on all 12
  (credentials current, golden after its last rotation, 0 newer goldens, everything Mercury needs
  carried); the window recorded 17:38:38Z (id 6f91922a67e3214e, 90 minutes, new host keys);
  `containerlab deploy -t rcn-lab1.clab.yml --reconfigure` exited 0 by 17:39 UTC. Ten of the
  twelve answer, each one's new SSH key kept under the window (17:44 to 17:49Z, none refused):
  r1 to r4, r6, r7, s1 to s4. r8 and s5 do not (#r8-s5-configless). The window was ended early
  at 17:54:33Z, as the runbook ends it once its devices have answered, so it covers nothing more;
  Grafana's silence now ends 18:13:33Z. Its "new host keys accepted" row on Needs attention is
  yours to review in History and acknowledge.
- **The cause:** not an automatic reboot. The hypervisor itself stopped uncleanly (its journal
  ends 2026-11-24 19:52:34 MST with no shutdown; it booted again at 20:25:14 MST and its start-all
  started the lab host and the NMAS host). The lab host's unattended upgrades have
  Automatic-Reboot off (the default; the line is commented out); the new kernel it booted
  (6.8.0-149) had been installed earlier and was waiting for a reboot, and 6.8.0-151, installed
  at 06:44 UTC after the boot, waits for one now. So there is no line to change on the lab host. Why the
  hypervisor stopped is not in its logs (no error before the end): a power cut or a hang, which
  only you can tell from the machine itself.

### c4075-smoke

- **Asked (2026-11-25):** your ruling 8 has the deploy's smoke pass `--expect-local-account-off`,
  but `nmas-deploy` runs its smoke only on a fast-lane deploy, and the fast lane is retired. A
  `--wait` deploy runs no smoke of its own. **Options:** (a) `--wait` runs the smoke with the
  flag and reverts on red, as the fast lane did; (b) keep the hand-run check after a deploy.
  **Recommendation:** (a). It needs your words, because it changes how every deploy ends.
  File: C4075's row, docs/OPEN_FINDINGS.md.
- **Answered 2026-11-25 (16:37 Denver), the operator's words (for the commit's Approved-By):** "c4075-smoke: (a). I authorise changing scripts/nmas-deploy so that a --wait deploy runs the smoke check with --expect-local-account-off and reverts the deploy if it's red. No other change to nmas-deploy."

### gui-direction

- **Asked:** which GUI direction to build (the week plan's one big decision). Three drawn on the
  same six screens: A Workbench (list and detail), B Inbox (triage first), C Document (one
  readable page per object). Open `design/proposals/README.md` (the comparison), or the zip
  `design/proposals.zip` (mockups, shots at both sizes, the research and inventories).
- **Options:** A, B, C, or C with B's Needs attention queue and step timeline.
- **Recommendation:** C with B's queue and timeline (about 30 build days by its estimate).
- **Answered 2026-11-25 (16:37 Denver), the operator's words:** "gui-direction: C with B's Needs attention queue and step timeline. One change: the assistant is a side panel the page reflows around, not a drawer over a dimmed page. Build order, each step deployed when green: 1. the shared frame (layout, type, the side panel mount, the timeline component); 2. Settings; 3. home and Needs attention, with B's queue; 4. the incident page; 5. the device page; 6. the rest. Steps 1–5 by Nov 30 where you can. Add these to the week plan's Stage 5 in this order, ahead of Stage 6." Written into docs/plan/week-2026-11-23.md's Stage 5.

### c4135-age

- **Asked (2026-11-24):** C4135 (B, Lab 9: blocks): Analyse this network reads the latest kept
  snapshot whatever its age (one 9 days old on 2026-11-20); the bar shows "collected <time>" but
  never says it is old. The row leaves the age to you. **Options:** (a) older than the
  collection's own bound × 2.5 (measured: the agent proposes the number); (b) 1 hour; (c) 24 hours.
  Past it, the card says "collected N days ago: Collect now first" and Analyse offers Collect now.
  **Recommendation:** (b). File: templates/v2/_sdn_analyse.html, modules/sdn/analyst.py.
- **Answered 2026-11-25 (16:37 Denver), the operator's words:** "c4135-age: (b), 1 hour."

### c2518-runner

- **Asked (2026-11-24):** C2518 (A) layer 1, the local CI runner: act given no Docker socket
  (`--container-daemon-socket -`), empty `--env-file`/`--secret-file`/`--var-file`, and started in an
  empty folder so no `.actrc` from the commit is read. Built as `~/mercury-runs/c2518-runner.patch`
  (scripts/nmas-local-ci, 53 lines, not committed). scripts/nmas-local-ci is a guard path
  (scripts/nmas-guard-check, WHOLE), and the row holds your 2026-11-05 design only in paraphrase.
  **Options:** (a) your words for this change, quoted in its Approved-By; (b) leave it until layer 2.
  **Recommendation:** (a); the timer stays off either way.
- **Answered 2026-11-25 (16:37 Denver), the operator's words (for the commit's Approved-By):** "c2518-runner: (a). I authorise ~/mercury-runs/c2518-runner.patch's change to scripts/nmas-local-ci: no Docker socket, empty env, secret and var files, started in an empty folder. No other change. The timer stays off."

### ci-shards-gate

- **Asked (2026-11-24):** your 10-shard words cover ci.yml and scripts/nmas-shards, but the gate
  runs CI's shards argument for argument (C349): tests/test_nmas_gate.py holds
  `nmas-shards.matrix(...) == nmas-gate.SHARDS`, so ten shards also changes scripts/nmas-gate
  (`SHARDS`, `BROWSER_SHARDS`, the memory `WAVES`), a protected guard. ci.yml itself needs no
  edit (its matrix is nmas-shards' output; `-n auto` is already 4 on a 4-core runner).
  **Options:** (a) your words for nmas-gate's shard constants and waves too; (b) CI's ten split
  from the gate's five, which drops C349's parity (a guard test changed: your words as well).
  **Recommendation:** (a).
- **Answered 2026-11-25 (16:37 Denver), the operator's words (for the commit's Approved-By):** "ci-shards-gate: (a). I authorise changing scripts/nmas-gate's SHARDS, BROWSER_SHARDS and memory WAVES to match ten CI shards, keeping C349's parity. No other change to nmas-gate."

### c4090-confirms

- **Asked (2026-11-24):** C4090's records need two confirms only a verified person can give:
  a command plan's run approved by hash (its Fixed run with a net-zero difference and its reads),
  and two saved fixes matching one incident. The host takes identity only from the access
  proxy's assertion (no local exemption), and a confirm is a person's decision (CLAUDE.md), so
  the agent cannot press them. **Options:** (a) the agent writes a walk sheet for s1 (cause, the
  clicks, about 10 min), you press the confirms, the agent captures masked and lands C4090;
  (b) another way you name. **Recommendation:** (a). Meanwhile the agent does the CI shards.
- **Answered 2026-11-25 (16:37 Denver), the operator's words:** "c4090-confirms and c4090-records: (a). Write the s1 walk sheet in OPERATOR.md now (cause, the exact clicks, what to wait for, about 10 min). I'll press the confirms tonight. Then capture masked, land C4090, and deploy on a fully green CI." The sheet is below, under Open, as `s1-walk`.

### c4090-records

- **Asked:** C4090's three loops are the last red once the patches land (stacked suite, 2026-11-24);
  they need records no store holds (a Fixed command-plan run with a net-zero difference and its
  reads; two saved fixes matching one incident), and your ruling says real captures only.
- **Options:** (a) wait for them to occur; (b) the agent makes them on the sandbox device through
  Mercury, then captures them masked; (c) your words for EMPTY_IN_FIXTURE.
- **Recommendation:** (b), outside the backup window, never on s3. File: C4090's row, docs/OPEN_FINDINGS.md.
- **Answered 2026-11-25 (16:37 Denver):** with c4090-confirms, the same words ("c4090-confirms and c4090-records: (a)"): the records are made by the operator's walk on s1 (the sheet, `s1-walk`) and captured masked, which is this entry's option (b) in effect; s1 is the sandbox device, never s3.

### session-namespace

- **2026-11-24:** no longer blocking. The operator retired the overnight loop,
  and a session from VS Code (whose label makes the namespace) landed every waiting patch,
  eac546ae to d030f04a, the hook's red-green run on each. Its option (a), the AppArmor profile,
  stays open only if a session outside VS Code is wanted again.

- **2026-11-23, loop-script:** the script arrived (3f9c6b0d) and the crontab runs it at 03:35.

- **2026-11-23 (evening), rulings on overnight/gui's standing failures** (the plan's Stage 1
  items): C3970 and test_heal_analysis_never_read fixed (cfe043d8, bd09416f); C3886, C4090,
  C4206, C4207 and C4208 as recorded in `docs/handoff/rulings-overnight-gui.md`, carried out by
  Stage 1.
