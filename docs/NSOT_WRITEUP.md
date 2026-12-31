# The NSoT conversion: the writeup

[Author]

This is the writeup of NMAS's conversion into a Network Source of Truth, one
entry per phase and sub-task. [NSOT_WRITEUP_NOTES.md](NSOT_WRITEUP_NOTES.md)
is the notebook it draws on: raw findings, arguments and lessons, written as
they happened. This file is the account built from them.

## Development method

The operator directed the work throughout. The operator set the goals and the
order of the work, made every design decision recorded here (each is
attributed to "the operator" where it appears), and ran every step that
touched hardware or the lab: deploys to the host, device runs, lab probes,
NetBox, Grafana and Proxmox changes, and the acceptance runs that close each
stage. An AI coding agent implemented the code, the tests and the
documentation under that direction, including this writeup and its notebook.
The agent's work reached the host only by being pushed to the repository and
deployed by the operator; the agent ran read-only measurements on the lab
hosts where the operator allowed it, and nothing that changes a device, a
store or a lab service.

Where the text says "the implementation", "the check" or "the tool" was wrong,
that is the agent's work being described; where it says "the operator", the
decision or the observation was the operator's. The findings are reported as
they happened, including the ones the implementation caused.

## How it is kept

**An entry is written in the turn its stage or sub-task closes, while the
detail is still in hand** (the operator's requirement, 2026-09-29). Two
reasons. First, this project has already lost detail to summarisation: the
tenants-versus-regions exchange existed only in a conversation that was later
compressed, and it had to be reconstructed by measuring. Second, an entry
written at close carries the numbers (commits, time, findings, estimate versus
actual) that are hard to recover later, and the forecast corrections are part
of the story.

Every entry has the same parts:

1. **What it was**: the goal, in a paragraph.
2. **How it was implemented**: the design and the main mechanisms, not a
   commit list.
3. **Issues encountered**: the findings it produced, by register ID
   ([OPEN_FINDINGS.md](OPEN_FINDINGS.md)), including those outside its scope.
4. **How they were resolved**: fixed, deferred by decision, or withdrawn, with
   the reason.
5. **Numbers**: commits (with the rule that selected them, so a reader can
   check), elapsed time, findings, estimate versus actual, and the acceptance
   measurement.
6. **Where it left the product**: one sentence.

**A detail that cannot be recovered says so ("Not recoverable: …") and is
never filled in.** Every number carries its source in brackets.

**Closing a stage also checks its forecast against its actuals**, in the
entry, before the next forecast is made (the operator, 2026-09-29): 7.2's
forecast was never checked when it closed, so the next one would have been
built on an unexamined one. And a forecast is made from a finished stage of the
SAME KIND: the 7.1 multiplier, applied to Mode B, was about seven times too
high.

**This file is published once, at the end, as the deliverable** (the operator,
2026-09-29). Until then it lives only here: a published copy would be a second
owner of every fact in it, stale from the next entry on.

**Backfilled entries** (Phases 0 to 3.3, 4C, the branch site, Phase 2 (DHCP), P.1 to P.6, 7.0 to 7.2, and the side campaigns) were drafted on 2026-09-29
from the plan, the register and the git history, after the fact, and each says
where its sources ran out. They are marked *backfilled*. Entries written at
close are marked *written at close*.

A second backfill, on 2026-10-16 (docs/PHASE7_BURNDOWN.md, item P7-09), wrote
the sub-tasks that had closed without an entry between 2026-09-30 and
2026-10-15:
- P.9's step (d) and P.11;
- Ask the device with Show commands;
- Remote set-up, Logs, DHCP, the fleet Monitoring page and its Profile;
- criterion 13 and the 7.8 removals;
- the Update operation.
Each states its selection rule and what could not be recovered. It also records
why 7.3 and 7.D are not closed. The rule had required each entry at its close,
and it was not applied for these.

A third pass, on 2026-10-17 (the same burn-down item, after the walks W2 and W3),
wrote the Stage 7 rows that still had no entry of their own:
- 7.3's Reload, walked in W2 and again, quiet, in W3;
- 7.4's several-device deploy, Change a setting and Adopt (boards B, D and G);
- 7.5 (History), 7.6 (Source of truth) and 7.7 (Settings), each as one entry over
  its sub-tasks, pointing to the entries already written for its parts;
- what moved since 2026-10-16 for P.11, DHCP and 7.8;
- where 7.3, 7.4 and 7.D stand, and section 11's forecast checked as far as the
  record allows.
Each is marked *written 2026-10-17*. It also corrects one claim of the second
pass: revert and retry had run on the host on v2, on 2026-10-05 and 06.

### Conventions

- **Dates and times.** Git records commit times in local time (UTC−6). The
  plan and the register appear to date events in UTC. This is an inference,
  not a recorded convention: three drafts reached it independently from the
  times. For example, the register puts C70's re-run at "23:42–23:45, at
  `d17d650`", and git dates `d17d650` 2026-09-27 17:28 −0600, which is 23:28
  UTC. So an evening event can carry the next day's date in the documents.
  Times below are as each source prints them.
- **Commit hashes.** Every hash cited below was checked against this
  repository on 2026-09-29. Six are not in it: `7fd0ac0`, `2fb07db`,
  `5055fe5`, `c7711d6`, `e1e8e49` and `be60f59`. These are commits in a
  list's `config_repo` on the deployment host (the golden and intent record),
  not in the code. They are cited from the documents that recorded them, and
  not verified here. Five more are named as unverifiable where they appear:
  `758d1f56`, `092501f` and `2443892` (the same config_repo), and `e014843`
  and `32dbab73` (the lab's own config repository, Phase 2's migration).
- **Commit counts depend on a selection rule**, because several threads often
  shared one window. Each entry states its rule.

## Status of every entry

| Part | Item | State |
|---|---|---|
| Before the P-items | Phases 0, 1, 2, 3a, 3b, 3c; Stage 2; 3.3; 4C; r6 phase 1; the branch site; Phase 2 (DHCP) | Backfilled below (Part 0) |
| P-items | P.1 to P.6 | Backfilled below |
| | P.7 (alert rules generated and tested), P.8 (per-list settings) | P.7 partly built and P.8 steps 1 to 8 built by 2026-10-05 (NSOT_STAGE7_PLAN.md section 11); no entry written for either. P.8's design document written 2026-10-04 (NSOT_P8_DESIGN.md) |
| | P.9 step (d) | Backfilled 2026-10-16: built through (d4)'s add path. C290's change path waits on staged run 9, after cutover (D3) |
| | P.11 (Topology) | Backfilled 2026-10-16: steps 1 and 2 and the operator's reviews. The page was walked in W2 (2026-10-16, CUTOVER row 70 closed; added 2026-10-17). Time travel and the wall are after cutover (D3) |
| | P.15 (several people at once) | Open. The decided fixes written below (R1, R2, R4, R5, R13, R19, R20, R24, R25, R28), then a second batch across processes (R6, R3's store half, R11, R12, R14, R15, R16); the audit's medium rows, three decisions and the multi-worker half (9.S) not built |
| Stage 7 | 7.0, 7.1, 7.2 | Backfilled below |
| | 7.3 | Open (reread 2026-10-17). Sub-tasks written below: seed intent, retire, Mode B, C188, persist, rotate, revert and retry, the break-glass export, every device action on v2, Ask the device with Show commands, and Reload (walked in W2 and W3, written 2026-10-17). Left: adopt's first real run and C148's loop on v2, both in W4 |
| | 7.4 to 7.10 | Written: Devices › Save (7.4); the several-device deploy, Change a setting and Adopt (7.4, 2026-10-17), with where 7.4 stands (open: W4); History (7.5, 2026-10-17) and its Remote set-up; Source of truth (7.6, 2026-10-17); Settings (7.7, 2026-10-17); Logs (C652); DHCP (C529, open); the fleet Monitoring page; Monitoring › Profile (C566); criterion 13 (C738); the 7.8 removals (open: P7-21 to P7-27); the Update operation. 7.9 was removed at 7.8 (Configure). 7.10 is after cutover (D3) |
| | 7.D | Open (reread 2026-10-17). Left: C650's four screens for W4 (save, pending, retired, about); the other eleven unchecked go to Stage 7's tail. C342's panel was built 2026-10-16. P.12's mockups are after cutover |
| Stage 8, Stage 9 | | Not started |
| Side campaigns | The store-hardening family (C20, C157, C158, C160), the Grafana rule audit (C165 to C168), the verify family (C62 to C68, C108, C114, C115, C178), Mode B's probe campaign | Backfilled below (Part III). The verify family's last member, C178, is built and awaits its real-device run |

## Part 0. Before the P-items: the phases

These phases predate the register (it began 2026-09-25 at `da4d479`), so their in-phase findings have no IDs; later rows against their mechanisms are named. Each of Phases 0, 1 and 2 landed as one squashed commit, so git records when a phase finished, not when it started. A naming hazard: the register's "Phase 2 ledger, 15 defects" is onboarding's DHCP phase 2 (below, and [PHASE2_DHCP.md](PHASE2_DHCP.md)), not the golden-repository Phase 2.

### Phase 0 — Foundation, portability, and safety

*Backfilled 2026-09-29.*

**1. What it was**

Make the codebase safe to build the NSoT work on, with no user-facing
features. NetBox writes had to become fail-closed, secrets encrypted, the app
deployable headless on Linux, settings schema-validated, and the test suite
runnable [PLAN §6 "Phase 0"; CHANGELOG at git eac9c5e]. Its acceptance: all
existing tests pass, the app starts on Windows and headless Linux, settings
round-trip, and with allow-writes off no code path can write to NetBox
[PLAN §6].

**2. How it was implemented**

- **Write gate.** All NetBox writes go through three chokepoints
  (`_nb_post`, `_nb_patch`, `_nb_delete`), each checking
  `netbox_guard`. `netbox_allow_writes` defaults off [CHANGELOG at
  git eac9c5e].
- **Dry run.** `netbox_guard.dry_run()` is a thread-local context. Inside it
  the chokepoints record the write they would make and return a synthetic
  object with a negative id, so the unmodified sync code produces the
  preview. A dry run is read-only, so the Import button stays clickable with
  the gate closed [NOTES "Key design decision"].
- **Provenance.** Every object NMAS creates is tagged `nmas-managed` (in
  `_nb_post` only) and its id recorded in `data/netbox_created_ids.json`.
  Remove deletes only objects that are tagged AND recorded [NOTES "Other
  decisions"].
- **One-shot authorization** (follow-up). A preview issues a single-use,
  5-minute token bound to a SHA-256 of the plan. Execute consumes it,
  recomputes the plan, and aborts if the hash differs. The master switch is
  checked before the token is consumed [git e7c3e66].
- **Settings.** `settings_schema.py`: defaults, JSON Schema validation
  (`jsonschema`, not pydantic), versioned forward migration. Each of the 70
  new settings defaults to prior behaviour, `netbox_allow_writes` excepted
  [NOTES "Other decisions"].
- **Secrets.** `secrets_store.py` encrypts settings secrets with the existing
  Fernet key, as `enc:v1:<token>`. Unprefixed legacy values are upgraded in
  place; an undecryptable value returns `""` and logs [NOTES "Other
  decisions"].
- **Integrations.** `modules/integrations/`: a base client plus nine clients
  with `test_connection()` only, drawn as cards from a JS spec [git eac9c5e;
  NOTES "Trade-offs accepted"].
- **Portability.** Bind host, port, browser auto-open, TFTP root and the
  Jenkins step shell come from settings or environment; `routes/` blueprint
  scaffolding; `pytest.ini` [CHANGELOG at git eac9c5e].

**3. Issues encountered**

The register did not exist yet (it began 2026-09-25 [git da4d479]), so
in-phase findings have no IDs.

- Plan audit: of the plan's 11 current-state findings, 9 accurate and 2 partly
  wrong. The plan's `bat`-step attribution was also wrong [NOTES
  "Verification"].
- Missed by the plan: Remove deleted by site membership, not provenance; list
  deletion silently cascaded into NetBox; `requests` missing from
  requirements; `pytest tests/` could not collect; the NetBox token stored in
  plaintext; `config.py` created a literal `C:` directory at import; an
  IPv4-only golden-header regex [NOTES "Verification"].
- Post-review: confirming an import set `netbox_allow_writes` persistently,
  so the second import needed no confirmation; the dry run over-counted
  shared objects (three manufacturers previewed, one created); `_nb_patch`
  returned a synthetic id for existing objects, planning spurious child
  creates [NOTES "Phase 0 follow-up"].

Later findings against this phase's mechanisms:

- A3: the nine reference devices predate provenance, so Remove is blind to
  them [OPEN_FINDINGS A3].
- C155: the token was checked in the NetBox tab's routes, not at the
  chokepoint, so list deletion's opt-in removal deleted with no token
  [OPEN_FINDINGS C155].
- C59 and C131: an untagged create; the host's created record held the
  suite's fixture ids [OPEN_FINDINGS].
- C130, C134, C135, C136: removal forgot unreadable objects; a preview
  overwrote the last import's record; the preview listed tag writes the import
  never makes ("preview count is the executed count" had been checked for
  creates only); the preview masked its own token [OPEN_FINDINGS].
- C8, C149: write failures logged at DEBUG with `failed=0`; 56 of 58
  modifications carried no actor [OPEN_FINDINGS].
- C171: five Phase 0 NSoT-git settings read by nothing [OPEN_FINDINGS C171].
- Settings: a version bump seeded 98 keys on a v1 install; the settings file
  erased itself on 2026-09-23 [CLAUDE.md "Settings"]. No register ID located.

**4. How they were resolved**

- In-phase: fixed in the phase commits: provenance-based removal, cascade
  made opt-in, token encrypted and upgraded, `requests` added, `pytest.ini`
  added, TFTP root no longer created at import [CHANGELOG at git eac9c5e].
  The persistent confirmation became the one-shot token; the over-count got a
  virtual overlay (preview equals execution at 1, 3 and 5 devices); PATCH
  returns the real id [NOTES "Phase 0 follow-up"].
- Later: C155 closed 2026-09-28 (the check moved to the write, and list
  deletion never deletes NetBox objects). C130, C134, C135, C136, C8 and C149
  fixed. C59 closed by decision, and its remedy withdrawn after C131. A3 is
  scheduled to 7.10, waiting on C100. C171's probe half is fixed, the rest
  sent to 7.7 [OPEN_FINDINGS].

**5. Numbers**

- Commits: 2. eac9c5e, 2026-09-20 01:59:13 -0600 (41 files, +5197/-325);
  e7c3e66, 2026-09-20 02:09:35 -0600 (11 files, +1097/-69) [git].
- Elapsed: 10 min 22 s between the two commits [git]. Start time: not
  recoverable (see the list at the end).
- Tests at close: 209 (120 pre-existing + 89 new) [NOTES "Phase 0" Status];
  243 after the follow-up (+34) [git e7c3e66].
- Findings in phase: 2 partly wrong plan claims, 7 missed defects, 3
  post-review defects [NOTES]. Later rows: listed above.
- Estimate: none recorded.

**6. Where it left the product**

NetBox writes were gated, previewed and provenance-bound, secrets encrypted,
and the app runnable headless with a collectable test suite.


### Phase 1 — NetBox as the source of truth for inventory

*Backfilled 2026-09-29.*

**1. What it was**

Let a device list take its inventory from NetBox instead of a CSV, while every
existing consumer kept working. Add a credential store, fix device lookup,
and give templates a render context with interfaces and addresses
[PLAN §6 "Phase 1"].

**2. How it was implemented**

- **One dispatch point.** `load_saved_devices()` had 79 call sites across 11
  modules. It now checks the list's source (`source.json`; absent means local)
  and returns CSV rows or adapted NetBox devices. The other 78 call sites did
  not change [NOTES "The design decision"].
- **Shape fidelity.** The adapter returns credentials still
  Fernet-encrypted, as a CSV row does, because callers decrypt at use
  [NOTES "The design decision"].
- **No network I/O in dispatch.** A background refresh queries NetBox and
  resolves and encrypts credentials once per refresh. Dispatch returns a deep
  copy from memory. The persisted cache holds identity only, never
  credentials [NOTES "Amendment"].
- **Credentials** (`modules/credentials.py`): device override, then the
  list's designated credential list, then role, site and default profile.
  Each device carries `_cred_source` [git d9e868d].
- **Partial success.** A missing `primary_ip4`, unmapped platform or
  unresolvable credential skips the device with a reason; an unmapped role is
  a warning [NOTES "Partial success"].
- **Stale devices** are inert, not deleted [NOTES "Stale devices"].
- **Lookup** is exact name, then IPAM, then "not found" [NOTES "The lookup
  fix"]. `build_render_context()` is the one way templates get data [NOTES
  "Render context"].

**3. Issues encountered**

No register IDs for in-phase findings; the register began later
[git da4d479].

- The stale-device comparison read the file it had just overwritten, so a
  departed device could never be detected. Caught by a test [NOTES "Getting
  the stale-device comparison wrong first"].
- `netbox_get_device` fell back to a fuzzy `q=` search and took the first
  hit: "R1" could return "R10" [NOTES "The lookup fix"].
- Pipeline stage 2 discarded the interfaces stage 1 fetched, and the merged
  `config_context` was never exposed [NOTES "Render context"].
- The fake NetBox was stricter than real NetBox (`address=` matching,
  `device_id=` on addresses), producing false failures [NOTES "The lookup
  fix"].

Later findings against this phase's mechanisms:

- D7: the commit said drag-and-drop reorder "still works, stored in
  source.json" [git d9e868d]; it fails on a NetBox list and the source.json
  route has no caller [OPEN_FINDINGS D7].
- C157, C160: the credential store and devices.csv had the settings file's
  erasure shape [OPEN_FINDINGS].
- B3: orphaned credential overrides [OPEN_FINDINGS B3].
- The default source filter `{"status": "active"}` combined with a
  ping-derived NetBox status could remove a device permanently from a NetBox
  list [docs/LESSONS.md#populations-by-property "The status write is a SELF-SEALING loop"]. No register ID
  located.
- A bare `load_saved_devices()` read a pre-lists file and returned zero rows
  [docs/LESSONS.md#survey-first-and-constrain-the-shape "`load_saved_devices()`'s no-argument default"]. No register ID
  located.

**4. How they were resolved**

- In-phase: all four fixed in the phase commit (capture previous addresses
  before persisting; exact lookup, tested with R1, R10, R100 and bare "R";
  the render context; the fake corrected) [NOTES; git d9e868d].
- Later: C157 and C160 fixed 2026-09-28; B3 closed by decision (report
  only); D7 scheduled to 7.4 [OPEN_FINDINGS]. The status filter default was
  removed and status dropped from updates [CLAUDE.md]. The no-argument form
  now resolves the active list, and a bare name raises `UnknownDeviceList`
  [CLAUDE.md].

**5. Numbers**

- Commits: 1. d9e868d, 2026-09-20 02:28:12 -0600 (25 files, +2765/-46)
  [git].
- Elapsed: 18 min 37 s after the Phase 0 follow-up commit [git]. Work time:
  not recoverable.
- Tests at close: 307 (243 + 64 new) [NOTES "Phase 1" Status; git d9e868d].
- Findings in phase: 4 [NOTES]. Later rows: listed above.
- Estimate: none recorded.

**6. Where it left the product**

A list could be sourced from NetBox, and every existing feature ran on it
through one dispatch function.


### Phase 2 — Golden config repository and version control

*Backfilled 2026-09-29.*

**1. What it was**

Turn golden configs into a version-controlled store: one write path, one
commit per save, timestamps in git as tags and trailers, identity through a
manifest, renames that keep history, and a one-time migration (lab objectives
1.1 and 1.4) [PLAN §6 "Phase 2"].

**2. How it was implemented**

- **One write path.** `nsot.repo.save_golden()` replaced six golden-write
  sites. One call is one commit, even for a nine-device Save All; an
  unchanged device makes no commit but is reported [git 4875e67].
- **Metadata in git.** The file keeps one stable header line. Commits carry
  `Source`, `Actor`, `Devices`, `Device-Id`, `Device-Name` trailers, and
  annotated tags `golden/<device>/<UTC>` and `baseline/<UTC>`. CI evidence is
  a git note [git 4875e67].
- **Manifest.** Devices key on `nb:<id>` or `uid:<uuid4>`. A rename is a
  `git mv` committed alone, so `git log --follow` survives it. Refresh
  records `pending_rename` and never commits; both names resolve while
  pending [NOTES "Renames"].
- **Normalisation.** The "duplicated" prefix lists were four different
  jobs, so `normalize.py` holds each, pinned to prior behaviour [NOTES "The
  plan was wrong"].
- **Migration** is dry-run by default, merges duplicates keeping the newest
  content, reports every merge and backs losers up [NOTES "Migration"].
- **Restore** queued per-device approvals and skipped stale devices by name
  [NOTES "Restore"].
- **Robustness.** Per-repo lock, stale `index.lock` detection, background
  post-commit hooks, tag retention [git 4875e67].

**3. Issues encountered**

No register IDs for in-phase or same-day findings.

In the phase commit [git 4875e67; NOTES "Three bugs"]: tag names collided
within one second; `git tag --format` does not expand `%x1f`, so the baseline
list was always empty; the migration was not idempotent (`last_seen` in the
manifest); Save All's validation trigger `has_staged_changes()` became
permanently false; the IPv4-only header regex (first found in the Phase 0 audit).

Same-day first runs against the live lab:

- Migration dry run: 18 devices and 0 merges for nine, because the two stores
  held one device in different formats [git 9f52b56].
- `already_migrated` was computed and read by no writer, and was true
  whenever `golden/` existed. A second run committed nine files and 18
  whitespace insertions in the lab repo [git 9cf3bad; NOTES "The unconsumed
  check"].
- Platform `""` for all nine manifest entries [git 9cf3bad].
- A `.gitignore` rule never reached an existing repo; the rename commit
  lacked the manifest [git 12e3c17].
- `save_golden` minted identity, giving s4 a second manifest entry
  [git b008b95]; six of nine CSV `device_uid`s named nothing [git 576cf89].
- Verification check 12 passed vacuously having compared nothing
  [git 2542170].

Later: C104 (readers took the working tree), C175 (writers staged whole
trees), C91 (a committing Save All took a baseline with a device skipped),
C83 (every subject said "baseline"), C23 (restore preview population), C25,
C161, C18 [OPEN_FINDINGS]. The golden enumerator still listed the legacy
directory [docs/ARCHITECTURE.md "One enumerator"].

**4. How they were resolved**

- In-phase: unique tags with a short-sha suffix; freshness moved to the
  gitignored cache; the trigger became "did this save commit" [NOTES "Three
  bugs"].
- Same day: union-find identity [git 9f52b56]; `.nsot/migrated.json` plus
  empty commits made impossible [git 9cf3bad]; platform from inventory via
  `sync_platforms()` [git 9cf3bad]; hygiene on every `git()` call and the
  manifest staged with renames [git 12e3c17]; minting unreachable from the
  resolver and a uid reconciler [git 576cf89].
- Restore was rerouted through the confirmed deploy path that evening
  [git c1aab4b].
- Later: C104, C175, C91, C83, C23 and C18 fixed; C25 scheduled to 7.4; C161
  deferred to Stage 9 [OPEN_FINDINGS].

**5. Numbers**

- Commits: 1 phase commit, 4875e67, 2026-09-20 12:50:32 -0600 (25 files,
  +3282/-87) [git]. Same-day fixes selected by touching Phase 2's
  migration, manifest or repo code: 9f52b56 (15:07:30) to 576cf89 (19:47:03)
  [git].
- Elapsed: 10 h 22 min 20 s after the Phase 1 commit [git]; this is a gap
  between commits, not work time.
- Tests at close: 385 (307 + 78 new) [NOTES "Phase 2" Status].
- Findings: 5 fixes named in the phase commit plus the plan's prefix-list
  claim [git 4875e67; NOTES]; 8 same-day, as listed [git]. Later rows:
  listed above.
- Estimate: none recorded.

**6. Where it left the product**

Golden configs lived in a per-list git repository with one write path,
identity-keyed history and tagged baselines.


#### Sources read (Phases 0, 1, 2)
- docs/NSOT_WRITEUP_NOTES.md: "Phase 0", "Phase 1", "Phase 2" and the
  sections after them to "The one that was caught".
- docs/NSOT_PLAN.md: header and §6 Phases 0 to 2; headings list.
- docs/ARCHITECTURE.md: "NetBox write safety", "Inventory sources", "Golden config
  repository", "Settings".
- docs/OPEN_FINDINGS.md: intro, section list, rows A3, B3, C8, C18, C23,
  C25, C59, C83, C91, C100, C104, C130, C131, C134, C135, C136, C149, C155,
  C157, C158, C160, C161, C171, C175, D7.
- docs/CHANGELOG.md as of git eac9c5e.
- git: log of the first 120 commits; commit messages and stats of eac9c5e,
  e7c3e66, d9e868d, 4875e67, 83b6fd3, 9f52b56, 9cf3bad, 6bf9bf0, 12e3c17,
  2542170, b008b95, 576cf89.

#### Could not recover (Phases 0, 1, 2)
- Start time of each phase: each landed as one commit, and the plan itself
  was first committed inside the Phase 0 commit (git eac9c5e), so git records
  only completion.
- Work time for Phases 1 and 2: the gaps between commits include
  non-working time, and nothing records hours.
- Estimates: NSOT_PLAN §6 records none for Phases 0 to 2.
- Lab-repo commits e014843 and 32dbab73: named in the notes and in
  git 2542170, but they are in the lab's config repository, not this one,
  so they cannot be checked here.
- Register IDs for in-phase findings: the register began 2026-09-25
  (git da4d479), five days after these phases.
- Test counts at the same-day fix commits (764 to 1099, git 9f52b56 to
  576cf89) include Phase 3 tests, so they are not Phase 2 counts.

**A note that applies to all five entries.** The open-findings register was
created on 2026-09-25 [git da4d479, 2026-09-25 00:31]. Every finding made
during Phase 3a, 3b, 3c, Stage 2 and Stage 3.3 predates it, so none of them has
a register ID. They are named below by the incident title in
NSOT_WRITEUP_NOTES.md (NOTES) or by the commit that fixed them. Register IDs
appear only for findings made later against the same code. Git times are local
(UTC−6), as git prints them; the documents' times appear to be UTC.

Phases 3a, 3b and 3c were built on one day. The three phase-named build
commits run from 13:23 to 14:52 on 2026-09-20, and the first-run corrections
run on to 21:37 the same evening [git 6f58123, 3be6550, 1704b49]. The
follow-up commits were sorted into the three phases by their subjects. That is
a judgement, so each entry lists them for a reader to recount.

### Phase 3a — Parsers, host_vars, and round-trip validation

*Backfilled 2026-09-29.*

**1. What it was**

Turn each device's running config into structured, per-device intent
(`host_vars` YAML), render it back through per-platform Jinja templates, and
prove the render reproduces the device [PLAN "Phase 3: Templatize existing
config"; lab objective 1.3]. It was read-only. Extractions went to a gitignored
staging area; 3b added the reviewed commit [git 6f58123].

**2. How it was implemented**

- One parser module per platform (`cisco_ios`, `cisco_iosxe`) on a shared
  base, and one interface-name table [git 6f58123].
- Secrets become `secret_refs`. A type-9 hash cannot be regenerated, so the
  store keeps the hash string, templates emit it verbatim, and `secret_kind:
  hash` stops rotation from touching it [NOTES "Phase 3a"].
- `roundtrip.py` compares hierarchically. Order matters by default; a
  five-entry unordered allowlist covers what the device treats as a set, plus
  interface bodies. Coverage (`modeled_coverage`) and fidelity are reported
  separately, and `unmodeled` counts against coverage [NOTES "Design decisions
  worth defending"].
- Unmodelled lines are kept whole in an `unmodeled` block and re-emitted.
  `strip_for_roundtrip()` removes only what a template cannot render
  [git 6f58123].
- A fixed-point test: extract, render, extract gives byte-identical YAML
  [NOTES "The fixed-point test"].
- The decision rule (model any construct on two or more devices, or any
  routing or redundancy protocol) is enforced by a test, not restated
  [git 0a1dcc5].
- Later the same day, the comparison became depth-aware (`sections.py`), and
  BGP address-families became their own model [git d7c8391, 4771a4c].

**3. Issues encountered** (none has a register ID; see the note above)

- **RIPv2's `version 2` stripped from both sides.** The volatile filter ate the
  nested line. The round trip still passed, and `strip_for_diff` had the same
  bug, so drift could never see RIPv2 become RIPv1. A pre-existing defect,
  found by an extraction-side test [NOTES "drift was blind to RIPv2 → RIPv1"].
- **Real configs changed the parser**: VRRPv3 nested three levels,
  `exit-address-family` was dropped, and the SNMP community leaked into YAML
  from `snmp-server host` [NOTES "Real configs changed the work"].
- **Two asymmetries the fixed-point test found**: a redundant `raw` list and a
  `lineno` in unmodelled entries [NOTES "The fixed-point test"].
- **The two-fixture figure was not the fleet's.** Two devices gave a 93.7% mean;
  the nine-device run found parser gaps (`snmp ifmib`, `ip sla`, and nine
  constructs to model) [git 0a1dcc5].
- **Three fixtures were derived, not transcribed**, and were wrong (r4, s2, s4)
  [git 071a130].
- **The template invented `control-plane`.** An empty-but-truthy default made
  an optional block mandatory; every fleet device had it, so only a minimal
  config showed it [NOTES "empty-but-truthy"].
- **The unmodelled path was exercised by nothing**, because the fleet was fully
  modelled [git 071a130].
- **Five unreproducible lines on all nine devices**: NMAS's own golden header
  and the IOS preamble [git ed42178; NOTES "the tool's own artifacts were never
  in the test corpus"].
- **The serialiser was not a fixed point over its own output**, so committed
  intent lost its `secret_refs` [git 606f89e, bbae24a]. Caught downstream in 3c
  (see 3c).
- **Coverage read 100% while certificate chains were counted nowhere**
  [git 0a7991d].
- **The metric could not see nesting.** r3, r4 and r5 rendered BGP networks and
  activations outside their address-families and scored 100%. A named test
  asserted the flattening. Found by asking what the extraction modelled
  (`address_families=0` beside 100%) [NOTES "The corpus had the right shape"].
  The fix introduced two regressions of its own (the global scope ordered, and
  an unknown config scoring 16.7%) [git d7c8391].
- **Later, 2026-09-22**: interface names were expanded inside `description`
  text (Stage 1.4) [git 447a72c; PLAN 1.4].

**4. How they were resolved**

All fixed. Volatile patterns anchor to column 0 unless allowlisted, with a test
over every tuple [git 0a1dcc5]. Optional blocks default to `None`, with a
parametrised test [git 071a130]. Fixtures were rewritten verbatim
[git 071a130]. The header and preamble are stripped [git ed42178], and fixtures now carry
NMAS's own artifacts [NOTES "the tool's own artifacts"]. The serialiser fixed point is asserted at
its own boundary [git bbae24a]. Coverage names what it did not examine
[git 0a7991d]. The depth-aware comparison and the address-family model fixed
the nesting, and the test was rewritten to assert membership [git d7c8391,
4771a4c]. Stage 1.4 fixed the parser and corrected committed intent in a
reviewed commit [PLAN 1.4; the commit, `2443892`, is in the list's config_repo
and not in this repository].

**5. Numbers**

- **Commits**: 3 by the rule "subject names Phase 3a or the pre-3b
  verification" [git 6f58123, 2026-09-20 13:23; 0a1dcc5, 13:36; 071a130,
  13:51]. Follow-ups the same day, sorted by subject: 8 [ed42178, 3169d68,
  606f89e, bbae24a, 0a7991d, d7c8391, 4771a4c, 1704b49, the last at 21:37].
- **Elapsed**: 28 minutes between the first and last phase-named commits; the
  previous phase's commit was at 12:50 [git 4875e67]. Not recoverable: working
  time, since git records only commit times.
- **Findings**: 12 items listed above (some hold more than one defect); 1 of
  them was found two days later.
- **Tests**: 507 [git 6f58123], 567 [0a1dcc5], 600 [071a130].
- **Acceptance**: s1 100.0% modelled, r1 92.2%, both 100.0% fidelity
  [git 6f58123]. Then all nine devices 100.0% and 100.0%, zero unmodelled
  [git 0a1dcc5]. Compared depth-aware, the figure for r3 and r4 fell from
  100.0 to 96.2 and r5's to 90.5 [git d7c8391, `nsot_metric_diff.py`], then all nine returned to 100.0%, with
  `merge_commands()` against each device's own golden empty [git 4771a4c].
- **Estimate versus actual**: none found in the sources read.
- **Duration of the wrong figure**: 7 h 49 min, 13:36 to 21:25 on 2026-09-20
  [git 0a1dcc5, d7c8391]. NOTES said "three weeks"; no calendar reading gives
  that, so NOTES was wrong and is corrected to git (2026-09-29).

**6. Where it left the product**

Every device's config could be parsed to intent and rendered back
byte-faithfully, with coverage stated honestly, but nothing yet committed or
deployed it.

### Phase 3b — The template library and the deploy gate

*Backfilled 2026-09-29.*

**1. What it was**

Give each network its own template library, let a person edit and preview a
template against captured config, and put a gate in front of any deploy: a
template must be approved, and a render must be provably deployable
[git 6735f97; docs/ARCHITECTURE.md "Template library and the deploy gate"]. Nothing in 3b
opened a socket [git 6735f97].

**2. How it was implemented**

- Templates are seeded by copy into `config_repo/templates/`, per platform,
  with per-device overrides in `bindings.yml`. The bound device list is
  computed from the manifest every time, never stored [git 6735f97].
- `RenderArtifact` is a frozen dataclass. `deployable` is a computed property
  with no backing field, and `build_artifact()` is the only constructor
  [git 6735f97].
- Unmodelled lines can be acknowledged (`unmodeled_ack`), but only by listing
  the exact lines, committed to git [git 6735f97].
- Previews and `intended/` are masked. Validation runs on the truthful render,
  held only as a local. `assert_no_mask()` guards the deploy path
  [git 6735f97].
- Approval is keyed on a fingerprint. Scheme 1 was template hash, bound
  devices and each device's host_vars [git 6735f97]. Scheme 2 dropped the
  host_vars [git 8a8613a]. The hash later covered the whole import closure
  [git a979220]. Revocation writes a tombstone with a reason [git 83a2335].
- Template commits use their own namespace and create no tags [git 6735f97].
  CodeMirror is vendored, not loaded from a CDN [git a386b5c].

**3. Issues encountered** (none has a register ID; see the note above)

- **Masked validation**: comparing a masked render with the real config would
  report every secret line as missing and invented [NOTES "masking applied to
  one side only"].
- **CodeMirror's mode path was wrong**, so the editor fell back to plain text
  silently [git a386b5c].
- **The seeded library was never committed**, so the first approval committed
  forty files under a one-file subject [git 12e3c17; NOTES "A commit subject
  that described one file while adding forty"]. The first fix keyed on this
  run's activity, not the repository's state, and did nothing on the live box;
  corrected in [git dbd0b07]. A status parser lost a character to `strip()` [git caff5bb].
- **The deploy gate asked about one device at a time**, so every template
  bound to more than one device could never be approved on the deploy path
  [git 5b2addb].
- **Approval validated one template tree and deploy rendered another**
  [git 866c817; NOTES "real checks positioned where they cannot fail", #2].
- **Scheme 1 revoked itself**: a deploy to s4 revoked the template for s1, s2
  and s3 [NOTES "The rule broken by its own author"].
- **The hash covered `base.j2` only**, not the shared `_common.j2`
  [git a979220].
- **Revocation deleted the record**, so a withdrawal looked like "never
  approved" [git 83a2335].
- **Later**: the preview diff was order- and whitespace-sensitive (Stage 1.3),
  masked lines showed as differences for ever (1.3b) [PLAN 1.3, 1.3b]; the
  preview read the legacy golden store [git 2751e62]; and `build_artifact()`
  defaulted `template_approved` to `False`, so a caller that never asked the
  store reported "not approved" [NOTES "A verdict about a store"; git
  063e337]. Scheme 2 was itself replaced: D11 and D2 [OPEN_FINDINGS D11, D2].

**4. How they were resolved**

All fixed. Validate the truthful render, display the masked one
[git 6735f97]. The asset test asserts every path resolves [git a386b5c].
Seeding commits itself, keyed on `git status --porcelain -uall` [git dbd0b07].
The gate hashes the whole bound set [git 5b2addb]. `template_root` travels on
the artifact [git 866c817]. Scheme 2 [git 8a8613a], the closure hash
[git a979220] and the tombstone [git 83a2335]. Stage 1.3 and 1.3b fixed the
preview [git 7ab6ac1, 61b72fc]. Scheme 3 replaced scheme 2 in P.5
[git 61b98a2, 2026-09-26 17:16].

**5. Numbers**

- **Commits**: 2 by the rule "subject names Phase 3b, or vendors its editor"
  [git 6735f97, 2026-09-20 14:08; a386b5c, 14:13]. Follow-ups the same day,
  sorted by subject: 11 [12e3c17 (item 3 of 3), d993bea, dbd0b07, be79b74,
  caff5bb, 5b2addb, 866c817, 8a8613a, 83a2335, a979220, 2159067, the last at
  21:32].
- **Elapsed**: 5 minutes between the phase-named commits; the last 3a commit
  was at 13:51 [git 071a130]. Not recoverable: working time.
- **Findings**: 8 on the day, plus 4 later and the two scheme-2 rows (D11, D2).
- **Tests**: 663 [git 6735f97], 672 [git a386b5c], 876 [git 866c817], 1175
  [git 83a2335], 1185 [git a979220].
- **Acceptance**: none recorded as such for 3b. The nearest measurement:
  after the evening's work, all nine devices had an approved template and
  100% coverage [git 1704b49].
- **Estimate versus actual**: none found in the sources read.

**6. Where it left the product**

A per-network template library existed, and no render could be deployable
unless the template reproduced the device and a person had approved it.

### Phase 3c — Deploy from template

*Backfilled 2026-09-29.*

**1. What it was**

Wire `PipelineRunner` to the interface so that committed intent, rendered
through an approved template, reaches a device: merge-only, confirmed by hash,
verified, rolled back on failure, and recorded as a golden. "The only part of
the NSoT work that reaches a device" [docs/ARCHITECTURE.md "Deploy from template";
git 3be6550].

**2. How it was implemented**

- The 3b contract, in order: refuse a non-deployable artifact, re-render with
  real secrets in memory, `assert_no_mask()`, then connect [git eac33c9].
- Merge-only, checked by provenance: every pushed line must appear in the
  intended config [git eac33c9; NOTES "assert_no_negation"].
- Transport per platform; settle windows per protocol (OSPF 45 s, BGP 60 s,
  RIP 90 s) with a "not yet converged" state; the pipeline's post-snapshot stage (its
  stage 7) captures the post-deploy config and its stage 8.5 saves it [git eac33c9].
- Batches run sequentially, with a circuit breaker on verify failures. Every
  device ends in exactly one outcome [git 3be6550].
- Built through the first runs: intent is committed, never inferred
  [git 081124c]; `merge_commands()` builds the exact program, and the
  confirmed list cannot be overwritten [git 839217c, 838b672];
  `assert_sendable()` [git c430bf7]; `error_pattern`, and a computed
  rollback [git e5423f9]; a rolled-back block with an explicit retry and
  Revert intent [git ddd0e2d to 0e7315b]; dangerous lines authorised at plan
  time [git 8d027fa]; one commit and a measured baseline per batch
  [git 067e28c, b3695a1]; re-apply of a baseline through the same path
  [git c1aab4b, 3357f19].

**3. Issues encountered** (none from the day has a register ID)

- **The pipeline's post-snapshot stage captured metrics, not config**: its
  stage 8.5 would have committed the pre-deploy config as the new golden
  [NOTES "The pipeline's post-snapshot stage captured metrics"].
- **`assert_no_negation` returned `None`** [NOTES].
- **RIP was never verified** [git 3be6550].
- **Intent derived from the capture**, so every diff was empty by construction
  [git 081124c].
- **The pipeline would have sent 83 lines for a 1-line preview**, and pipeline stage 2
  re-rendered over the confirmed list [git 839217c, 11d6a5a].
- **Missing secret refs** (the 3a serialiser defect) reached a plan as
  `<missing-secret:…>`; caught by `assert_no_mask()` four layers down, on a
  read-only plan [NOTES "defence in depth, measured"].
- **An em dash reached s4** as `description NSoT-managed b`, and rollback could
  not fire [git c430bf7; NOTES "checks positioned where they cannot fail" #4].
- **Identity minted** a second manifest entry for s4 [git b008b95].
- **Rejected lines read as success** [git e5423f9].
- **The rolled-back block took four wrong shapes** [NOTES "Method, not
  code"].
- **Dangerous lines were unrunnable** [git 8d027fa].
- **Rollback "restored" `interface Loopback0`** on s4 [git 178306d]; the
  broad key matched `ip mtu` to `ip address` [git c96fe77].
- **Failure capture over a desynced pooled session**, then a timeout after
  `write memory` [NOTES "Reading the evidence over the connection that just
  broke"; "Measuring before raising the number"].
- **A baseline tag claimed a whole network after 3 of 9 devices**
  [NOTES "A tag that claimed more than it measured"].
- **`_deploy_one()` deleted by a scripted edit** while 1133 tests passed
  [NOTES "A whole function deleted"].
- **Later, against this code**: the duplicated stanza header and a
  self-cancelling rollback, and a wizard that never sent `command_hashes`
  [git c9a9d90, e1eb453, 53b8112, 2026-09-24]; D4 [OPEN_FINDINGS D4]; the verify
  family C62, C64–C68, C108, C114, C115, C178; C63, C76, C78, C112, C118.

**4. How they were resolved**

The day's findings were all fixed the same day, by the commits cited. Two
structural changes carry the lessons: `Leaf` makes a header-as-setting
comparison a `TypeError` [git 756fc2b], and an AST test asserts every private
name a route calls is defined [git 3357f19], followed by a route-to-wire seam
test and a diff scan for removed definitions [git a060bd7]. The failure-read timeout
became a setting after measurement [git 0ec7579]. The later findings: fixed
(C62, C64–C68, C76, C108, C112, C114, C115, D4, and the 2026-09-24 three);
C118 closed by decision; C63 moved to Stage 8.8; C78's comparison deferred
pending measurement; C178 built and awaiting a real-device measurement
[OPEN_FINDINGS].

**5. Numbers**

- **Commits**: 2 by the rule "subject names Phase 3c" [git eac33c9,
  2026-09-20 14:29; 3be6550, 14:52]. Follow-ups the same day, sorted by
  subject: 33, from 7f53a50 (14:56) to 3402f1a (21:08); 6 of them build the
  re-apply (c1aab4b, 5ad2bc6, da8d7d4, 061158c, 7814ae0, 3357f19).
- **Elapsed**: 23 minutes between the phase-named commits; 6 h 16 min to the
  live smoke [git 3402f1a]. Not recoverable: working time.
- **Findings on the day**: 15 items listed above, some holding two related
  defects.
- **Tests**: 718 [git eac33c9], 756 [git 3be6550], 1133 when `_deploy_one`
  was found missing [git 3357f19].
- **Acceptance**: the live smoke on s3 through the route seam: 3 commands
  planned, 0 removal warnings, deployed, no rollback; the golden commit held
  `golden/s3.cfg` alone, and the baseline was correctly denied
  [git 3402f1a]. Its golden commit `092501f` is in the list's config_repo, not
  in this repository.
- **Estimate versus actual**: none found.

**6. Where it left the product**

A change to committed intent could be previewed as an exact program,
confirmed by hash, and sent merge-only to a device with a computed rollback.

### Stage 2 — Lifting the rcn-lab1 redeploy ban

*Backfilled 2026-09-29.*

**1. What it was**

On 2026-09-21 a reading of vrnetlab's launch script suggested that r1–r5
would not boot their own credential. The script applies its own `username
admin privilege 15 password admin` before the startup config, and IOS-XE
refuses a `secret` for a user that already has a password. A redeploy of the
production lab (rcn-lab1) was banned until that was measured and fixed
[git da5cb2f]. Stage 2 was to lift the ban by a successful redeploy, "not by
the four items being built" [PLAN "STAGE 2"].

**2. How it was implemented**

- **Measure on throwaway nodes, one question each.** Stage B: does r1's
  current startup file apply? Stage C: does a user-skip in the launch patch
  fix it? D2: has a vIOS ever booted a `secret 9` line? [NOTES "The redeploy:
  what a day and a half of measurement bought"].
- **Stage C's fixes, built and tested before anything was adopted**
  [git 1764926]:
  - `verify_startup_applies()` asks whether the startup file will apply,
    where `verify_startup_file()` only asked whether the hash was in it. It
    reads the launch script, so it passes only while the patch is in place.
  - The generator learned per-platform syntax: `DOMAIN_KEYWORD` and
    `GENERATES_SSH_KEY`.
  - `modules/breakglass.py`: a credential record that does not depend on
    `data/key.key` and can be verified without printing a value.
- **A patcher, not a hand-written diff**, which refuses a file that is not
  what stage B measured [git df312dd]. The operator applied it, since the lab
  host is shared [PLAN 2.1].
- **The runbook and a 27-box checklist were written before the redeploy**,
  and the checklist is kept for every future redeploy [git d03628d, e67647e;
  PLAN "STAGE 2"].

**3. Issues encountered** (none has a register ID; see the note above)

- **The hazard, confirmed on hardware**: `%CVAC-4-CLI_FAILURE`, the node
  healthy on `admin` [git df312dd; NOTES "Headline finding"].
- **`ip domain-name` was rejected on IOS-XE 17.6**, which spells it `ip domain
  name`. The node still booted healthy [NOTES "Stage C"].
- **An em dash in a comment hung a vIOS boot** [git 8b248d8].
- **The patcher refused a correct file** that used the combined import form
  [git fda8136].
- **Four controls that could not fail** [NOTES "Four controls that could not
  fail, in one stage"]:
  - a `--dry-run` that returned before the stage it was meant to test;
  - an `sshpass … || echo PASS` that passed when key exchange failed;
  - a count of `save_golden(` in source that matched a comment;
  - the applicability check itself, which searched for the helper's name and
    reported APPLIES for all five routers with the marker renamed
    [git 92efdc8].
- **A runbook step was a live rotation** on two devices, minutes before the
  redeploy it was meant to check [git fc9f3e7].
- **`nmas-check-credential` printed "failed at" on a success, and REFUSED for a
  login that had succeeded** [git 2f53e9e].
- **Item 0 was false**: switches losing SSH, reasoned from the probe configs
  rather than the real files [NOTES "Correct reasoning about the wrong
  object"].
- **A vIOS silently reloaded** during D2's first boot, after `Startup
  complete`, while its container stayed healthy [NOTES "The check that passed
  because it never asked"].
- **Queued from the session**: Q1 (a timeout read as REFUSED), Q2 (Baselines
  badge labels), Q3 (empty-command rejections on r3–r5 at boot)
  [PLAN "Queued from the Stage 2 session"].

**4. How they were resolved**

- The hazard: the user-skip. In stage C one changed input inverted the
  outcome: the file's credential accepted, `admin` refused [NOTES "Stage C"].
- Fixed: the generator [git 1764926], the ASCII rule over the whole bootstrap
  text [git 8b248d8], the patcher [git fda8136], the credential check (three
  verdicts, never a shell `ssh`) [git 8328e69, 2f53e9e], the applicability
  check (the call site, not the name; reports host, path and sha256)
  [git 92efdc8], and the runbook step [git fc9f3e7].
- Item 0 withdrawn as false [git 7eba257]. Uptime is read per device in the
  checklist (item 4.2) [PLAN "STAGE 2"].
- Q1 fixed [git 2a0eaf6]. Q2 became register row E1, scheduled in 7.5; Q3
  became E2, open [OPEN_FINDINGS E1, E2].
- What keeps the ban lifted is `verify_startup_applies()`, refusing such a
  line when a rotation would write it [git d358686].

**5. Numbers**

- **Commits**: 13 by the rule "between the ban and the lift, subject names a
  probe stage (B, C, D2), Stage 2, the ban, the patcher, the applicability
  check, or the checklist's credential check" [git da5cb2f, 2026-09-21 14:54,
  to d358686, 2026-09-22 18:14]: da5cb2f, df312dd, 1764926, a4c5c02, fda8136,
  d03628d, c7dfb29, 8328e69, e67647e, 2f53e9e, fc9f3e7, 92efdc8, d358686.
  Not counted: 8b248d8, 7eba257 (mixed), 2a0eaf6 (after the lift). Stage 1
  work shared the window.
- **Elapsed**: 27 h 20 min from the ban to the lift [git da5cb2f, d358686].
  NOTES said "four days"; the calendar span is two days (09-21 and 09-22),
  so NOTES was wrong and is corrected to git (2026-09-29).
- **Probe timings**: stage B 7m26s, stage C 7m15s, D2 2m03s to `Startup
  complete` [git df312dd; NOTES "Stage C"; git 8328e69].
- **Tests**: 1715 [git 8b248d8], 1775 [git 1764926], 2103 at the lift
  [git d358686].
- **Acceptance**: every checklist item passed. All nine `Startup complete`; no
  username line rejected; the skip fired exactly once per router; `secret 9`
  on all nine and `password 0` on none; NMAS's credential accepted on all
  nine; `admin/admin` refused on all five routers; Oxidized nine successes;
  drift 9/9 clean; the post-redeploy Save All (`758d1f56`, a config_repo
  commit) changed certificate bodies on r1–r5 and nothing else
  [git d358686].
- **Estimate versus actual**: none found.

**6. Where it left the product**

A redeploy of the production lab became a normal, checklisted operation, and
the next rotation cannot write a startup file that will not apply.

### Stage 3.3 — One enumerator, the drift checker's population, and re-enabling it

*Backfilled 2026-09-29.*

**1. What it was**

Retire the readers of the legacy `golden_configs/` store [PLAN 3.3, first
written in git 693a8cd, 2026-09-22 11:12]. On 2026-09-22 it grew: the drift
checker listed devices from that legacy directory, so a device onboarded after
the migration would never be checked, and the scheduler had been off since
2026-08-30. The finding was folded into 3.3 as a prerequisite for onboarding
r6 [git 7f79b87].

**2. How it was implemented**

- **3.3a, one enumerator.** `repo.list_goldens()` reads the manifest.
  `_list_golden_configs()` became a thin adapter with the same return shape,
  so fifteen call sites were fixed without being edited. `saved_at` is the
  commit time, and one `git log` serves the whole store [git 117fce1].
- **3.3b, the population is the inventory.** Every device lands in exactly one
  bucket (checked, no golden, stale, unreachable). Totals are checked against
  the inventory size, and the panel says "checked 7 of 9" with the others
  named [git 117fce1].
- **3.3c, scheduling.** State is per list. `_save_state()` merges.
  `set_disabled()` records who and when. `status()` reports disabled, idle or
  running [git 117fce1].
- **3.3d, the live-scan question answered "no".** `_scan_device` was deleted
  [git 117fce1].
- **3.3e, a retirement condition.** `legacy_only_goldens()`, `GET
  /golden/legacy_store` and a Golden-tab card [git 117fce1].
- **Re-enabling came last**, after 3.3a and 3.3b, at the operator's
  instruction [NOTES "What a silenced check looks like"].

**3. Issues encountered** (none has a register ID; see the note above)

- **Enumeration and content came from different stores.** 17 executable call
  sites across 9 modules asked the legacy directory which devices had a
  golden [git 117fce1]. The nine devices were covered only because their old
  files remained: "inherited, not designed" [NOTES "Coverage that was never
  designed"].
- **`event_monitor` fell back to another list's devices** for a NetBox list;
  `_check_empty_variables` had the same bug [PLAN 3.3b].
- **A device with no golden was a bare `return`** in drift [git 117fce1].
- **The silenced check recorded nothing**: switched off 2026-08-30 02:41,
  three minutes after a run that flagged all nine devices; no who or why; the
  panel blanked "Last run" [NOTES "What a silenced check looks like"].
- **Drift state was installation-wide**, and the scheduler's `finally`
  replaced the whole state, dropping `disabled` [NOTES, same section].
- **The removal checker could not be satisfied** by a correct deletion, and
  its fix had two bugs of its own (substring match, imports as `ast.alias`)
  [NOTES "The checker that could not be satisfied"].
- **One negative control could not fail** [git 117fce1].
- **Toggling the scheduler raised `TypeError`**, and the app's error handler
  turned every exception into a `302`, so the toggle silently reverted
  [NOTES "A crash delivered as a successful redirect"]. `/drift/settings`
  echoed its input, and the all-clean sentence omitted coverage [git 456897f].
- **A second, dead drift checker**, 172 lines in `agent_runner`
  [git 456897f].
- **`next_ts` was written after every run and read by nothing**, so the
  operator's test of editing it was invalid [NOTES "One file, three keys"].
  The test for its removal could not fail either [git f9dcd21].
- **Carried, not done**: `config_git.write_and_stage` [PLAN 3.3], and
  `detect_config_drift`, a third drift implementation in the AI tool layer
  [PLAN, Stage 8 notes]. Later register rows on this surface: C96 (the drift
  panel draws none of its last run), C176 and C183 (the legacy store's
  notice) [OPEN_FINDINGS].

**4. How they were resolved**

- Fixed: everything under 3.3a to 3.3e above [git 117fce1]; the handlers now
  redirect only a browser navigation and answer anything else with JSON and a
  real status [git 456897f]; the route reports what was stored
  [git 456897f]; the dead checker was removed [git 456897f]; `next_ts` is no
  longer written, and `status()` says the schedule is held in memory
  [git f9dcd21]. The removal checker parses instead of grepping
  [git 117fce1].
- Deferred: `write_and_stage` to the Git-tab retirement [PLAN 3.3]; it is still
  in `modules/config_git.py` today. `detect_config_drift` to Stage 8.2
  [docs/NSOT_PLAN.md "Known defects deferred"].
- Negative controls, each shown failing against reverted code: 7 of 14 on the
  enumerator, 10 of 11 on the population, 10 of 17 on scheduling
  [git 117fce1]; 13 of 15 on the routes [git 456897f].

**5. Numbers**

- **Commits**: 6 by the rule "subject names 3.3, the drift checker or its
  state, or a defect found in 3.3c" [git bf44a79, 2026-09-22 13:19, to 86ab370,
  2026-09-22 22:08]: bf44a79, 7f79b87, 117fce1, 456897f, f9dcd21, 86ab370.
  Not counted: the plan item [git 693a8cd] and a precursor that fixed one
  legacy reader on 2026-09-21 [git 2751e62].
- **Elapsed**: 8 h 49 min from the first 3.3 commit to the close, with the
  Stage 2 session in between; 2 h 21 min from the build commit to the close
  [git bf44a79, 117fce1, 86ab370]. Not recoverable: working time.
- **Scale of the main change**: 20 files, 1791 insertions, 310 deletions
  [git 117fce1].
- **Tests**: 2169 before [git 1de8ea5], 2231 [git 117fce1], 2246
  [git 456897f], 2253 [git f9dcd21].
- **Acceptance**: `scheduled 9 of 9` at 2026-09-23 04:03:14, fired from the
  in-memory schedule, 9/9 clean against committed goldens: the first scheduled
  drift check since 2026-08-30 02:38:48 [PLAN "STAGE 3.3 COMPLETE"; git
  86ab370]. The documents date the close 2026-09-23; git dates the commit
  2026-09-22 22:08 local.
- **Estimate versus actual**: none found.

**6. Where it left the product**

Drift detection ran on a schedule again, over the whole inventory, and said
how many devices it checked out of how many exist.


#### Sources read (Phases 3a to 3c, Stage 2, 3.3)

- docs/NSOT_WRITEUP_NOTES.md: "Phase 3a" and the defect sections after it,
  through "A whole function deleted, and 1133 tests passed", "Restoring the
  device without restoring the intent", "A baseline tag earned by
  measurement", "The corpus had the right shape"; "The same character,
  twice", "Headline finding", "Stage C", "Coverage that was never designed",
  "The check that passed because it never asked", "Correct reasoning about the
  wrong object", "Four controls that could not fail", "The redeploy";
  "Enumeration and content came from different stores" through "The run that
  closed the loop"; "A verdict about a store".
- docs/NSOT_PLAN.md: "Phase 3" and its 3c amendments; section 9, Stage 1, STAGE
  2, "Queued from the Stage 2 session", 3.3 and "STAGE 3.3 COMPLETE"; the
  Stage 8 note on `detect_config_drift`.
- docs/ARCHITECTURE.md: "Templatization (Phase 3a)", "Template library and the deploy gate
  (Phase 3b)", "Deploy from template (Phase 3c)", the rcn-lab1 paragraph, the
  drift entries.
- docs/OPEN_FINDINGS.md: rows C62–C68, C63, C76, C78, C96, C107, C108, C112,
  C114, C115, C118, C176, C178, C183, D2, D4, D11, E1, E2.
- docs/NSOT_WRITEUP.md: conventions, P.5, the verify-family pattern and "Where
  the product stood".
- docs/STAGE2_SESSION_CHECKLIST.md (header), docs/MERGE_COMMANDS_DUPLICATE_HEADER.md
  (header).
- Git: commit messages and stats from 4875e67 to 1704b49 (2026-09-20), from
  346702b to 86ab370 (2026-09-21 and 22), and 61b98a2, da4d479, c9a9d90,
  e1eb453, 53b8112.

#### Could not recover (Phases 3a to 3c, Stage 2, 3.3)

- Working time for any of the five items: git records commit times only.
- Estimates: none found for any of the five in the sources read.
- When Phase 3a work began, before its first commit at 2026-09-20 13:23.
- The times of the redeploy itself within the Stage 2 session: not recorded
  in the sources read.
- Three hashes cited from the documents are in a list's `config_repo` on the
  host, not in this repository, and were not verified: `758d1f56`,
  `092501f`, `2443892`.
- A per-phase acceptance statement for 3b: none was recorded.
- Commit counts for the follow-ups of 3a, 3b and 3c depend on sorting by
  subject, which is a judgement; the lists are given for recounting.

### Stage 4C — The onboarding wizard, proven on a throwaway probe

*Backfilled 2026-09-29.*

**1. What it was**

Stage 4 step C: build the onboarding wizard and prove it end to end on a throwaway C8000v (`bp-onboard-c`) with a management interface only and nothing existing touched, then prove the teardown: that the provenance-based NetBox Remove deletes exactly what NMAS created [NSOT_STAGE4C_PLAN.md header; NSOT_PLAN.md Stage 4]. The teardown was "the part that has never run" [STAGE4C_PROBE.md header].

**2. How it was implemented**

- A frozen `OnboardPlan` built only by `build_plan()`, with `onboardable` computed and every refusal listed at once (4C.1); a NetBox census by identity, `scripts/nmas-netbox-census` (4C.0); a random one-time bootstrap credential staged to survive a crash (4C.2); ordering in which "nothing committed" means no commit was created (4C.3); the wizard route and partial (4C.4); removal of vrnetlab's RW community with the nine RO communities kept (4C.5); immediate drift enrolment (4C.6); assembly of the real steps (4C.7) [NSOT_STAGE4C_PLAN.md §7].
- 4C.8 taught the bootstrap generator a management address on `10.255.0.0/24`, the segment the NMAS is L2-adjacent to via s3 `Vlan99`, with no routing protocol, loopback or route [NSOT_STAGE4C_PLAN.md §8.4].
- Onboarding became two phases. Phase 1 (credentials, commit, render) touches nothing external and leaves the device **pending** (manifest and git, not inventory). Phase 2 is seven steps, promotion last: verify, capture, rotate and record, remove RW, save golden, NetBox record, promote [CLAUDE.md; 0b9ba52]. NetBox creation moved from phase 1 to phase 2 [6f46272]. A pending banner with Verify and Abandon, and a bootstrap artefact re-derived from committed intent plus the staged credential [a5b28f2, 7e7c9d3].
- The probe ran every action through the GUI, with the shell only measuring [STAGE4C_PROBE.md, Method; 9d65904].

**3. Issues encountered** (no register IDs: the register was created afterwards, at da4d479, 2026-09-25 00:31; named incidents below)

- Build and wiring: `run_onboarding()` had no caller and `/onboard/create` returned 501 [a0b8ca8]; the bootstrap config could not reach the device it bootstraps (it pointed at the unreachable `clab-mgmt` VRF) [bb21bd0; NSOT_STAGE4C_PLAN.md §8.1-8.2]; `/onboard/create` sent `body: '{}'`, so Create had never succeeded; a render failure reported as `unsendable` [§8.9]; the probe topology bound no launch patch, the third time that line mattered [5075c88; CLAUDE.md]; a hand-rolled test driver that could not tell passed from never ran, and a node-vs-dukpy JavaScript check disagreement [f4a8489]; three copies of the field list [eccb333]; the target list inherited rather than chosen [98cbb41]; a template-approval gate that no first device of a network could satisfy [f57b83f]; the reserved Gi1 interface [d0ed3ac].
- Found by the probe, which the writeup counts as seven defects "live in code the suite passed" [NSOT_WRITEUP_NOTES.md, "What the Stage 4C probe found"]: phase 2 connecting with an empty password; the importer creating region, site and VRF and no device while reporting "Device onboarded"; a banner with no caller; banner actions dropping the list; the discarded bootstrap artefact; the settings file erasing itself; an empty peer allowlist trusting everyone [90a757b, 6f46272, ee8f99a, f3b3135, 7e7c9d3, 4f8a0f1, cd0696e].
- More in phase 2: the credential override written where nothing reads it [dfe71c2]; three discarded return values [483836d]; `rotate()`'s preflight keyed on proxies (a CSV row, a golden file) [5c31196]; a "promoted and unfinished" state reachable because promotion ran second [1eeeb61]; a device dict with no credentials [82fb977]; `failed_checks: []` beside a failure state, three causes (the `SELF_CONFIRMED` fingerprint, a discarded `reason`, one-field reporting) plus two from the controls [a3a42f6].
- Teardown: the census baseline was never taken, and `--compare` exited 1 for a missing baseline [80b75e5]. Remove then deleted two addresses NMAS did not create, `10.0.0.15/24` and `2001:db8::2/64` (ip-addresses 82 -> 80, total 229 -> 227) [1ff741c]. Diagnosis: the import's `_ensure_ip_address()` matched by address value and re-pointed r3's address to the probe's interface, so deleting that interface cascaded; "one NetBox object has been passed between six devices" [cd3e319; NSOT_WRITEUP_NOTES.md]. The repair then examined zero devices [caf001a]; NetBox could not hold five identical emulator addresses [b34bfdc]; a definition stranded below `__main__` [fddf79b]; the clean-up matched on a null VRF [3fe8f42].
- Sources conflict on the baseline: 80b75e5 says step 2's baseline was never taken; 1ff741c says the loss was "caught by the census by identity" against a baseline. Not recoverable: which baseline file the 82 -> 80 comparison used.

**4. How they were resolved**

- Fixed: nearly all of the above, each in the commit cited. The baseline became step 0a, and `--compare` gained exit 2 `UNPROVEN` [80b75e5]. Address lookup is keyed on the interface and refuses without one. A measured cascade map (`modules/netbox_cascade.py`) lists unmeasured types as unknown, never "takes nothing" [71a6df4]. `clab-mgmt` addresses are excluded from import by setting [b34bfdc]. `SELF_CONFIRMED` is recorded as a step [a3a42f6].
- Resolved later: onboarding revoking its platform's template approval (confirmed at b3c40cf, 2026-09-23 23:36, just after this range; register D2) was resolved by approval scheme 3 in P.5 [OPEN_FINDINGS.md D2].
- Deferred to later stages: the census compares identity, not assignment (A2, to 7.6), and nine of ten devices are outside Remove's provenance (A3, to 7.10) [OPEN_FINDINGS.md].
- Found false later: the "first golden is a true record" claim was false in effect until 2026-09-28, because the rotation committed its own golden before the RW removal (C147) [CLAUDE.md].

**5. Numbers**

- Commits: 51 [rule: `51bbe2c^..3fe8f42` is 56 commits; minus five Stage 7 commits by subject: f9a93c4, 2335119, e3b6a1c, 1068c94, 93c9260]. First 51bbe2c, 2026-09-23 13:00 (plan). Last 3fe8f42, 2026-09-23 23:06. The rule is ambiguous at the start: fe010cc (12:06, "Stage 4 decided") could also count.
- Elapsed: about 10 h 6 min [51bbe2c to 3fe8f42].
- Tests: 2443 passed at 8c5ac44 to 2,963 at 3fe8f42 [commit bodies]. Caveat: every "N passed" in 4C.8 before f4a8489 was harness-only [f4a8489], and the first real run was 2,638 passed / 6 failed [CLAUDE.md]. Per step: 4C.0 15, 4C.1 27, 4C.2 23, 4C.3 23, 4C.4 26, 4C.5 44, 4C.6 19, 4C.8 13 [NSOT_STAGE4C_PLAN.md §7].
- Acceptance: phase 2 ran clean on `bp-onboard-c`. Manifest `netbox_id 10`; a committed 6,907-byte golden with a device-generated `secret 9` and no `snmp-server` lines; `nmas-check-credential --expect` ACCEPTED, exit 0 [NSOT_WRITEUP_NOTES.md, "Step C proven"]. The teardown was not proven clean (above).
- Estimate versus actual: not recoverable; no estimate recorded in the 4C docs.

**6. Where it left the product**

NMAS could onboard a device in two phases (plan without touching anything, then reach, rotate, clean, record, promote), and NetBox removal previews had begun to report cascades.


### r6 phase 1 — A permanent tenth device, and making it survive a reboot

*Backfilled 2026-09-29.*

**1. What it was**

Onboard r6 as a permanent tenth device on `br-mgmt`, in its own containerlab lab, by the path the Stage 4C probe had walked. The one changed variable was that the device stays [R6_PHASE1.md header, §0]. The runbook named one gap to close first (restore previews iterating the ref, not the inventory) [git 40fcb8e]. It then set a deadline: r6's lab joins the persistence sync before phase 2, or the record states r6 is not reboot-safe [R6_PHASE1.md §0c]. Most of the work went into meeting that deadline [R6_PERSISTENCE.md header].

**2. How it was implemented**

- First, the restore preview and the Baselines panel took the inventory as their population ("9 of 10 — partial") [git 6c6a66a, ef6cfcc].
- A device → lab map. `clab_labs` in settings, with the old `clab_*` keys being the lab named `default`. `clab_lab` per device in the manifest, absent meaning `default`. One resolver, `clab_target_for()`, returns host, configs dir, launch patch and sync script together. `persist()` refuses if either path is missing [git 7caeefe, d346b12].
- The sync asks the NMAS and keeps no copy. `GET /clab/sync_targets` and `scripts/nmas-clab-targets` exit 2 on an unreachable NMAS, with no fallback directory [git 1f99024, d346b12]. The map gained the platform dialect as a column, checked by `assert_dialect()`, and an `oxidized_node` column [git 5ae94f9, 17753cd]. It also gained `--group`, `--reconcile` and `--stray` [git eb68227, 667bc92].
- Every verifier goes through the resolver. `nmas-check-startup-applies` asks presence (against the device's own golden) before applicability [git 667bc92, 3139da4].
- The sanitiser `oxidized-to-config.sh` was rewritten as a whole file with six hardcoded device lists removed. It then gained `ssh -n`, an iteration count, a `cmp -s` read-back, the diff on stdout, per-lab commit outcomes and a scoped `git init` recipe. The file was kept at `docs/patches/oxidized-to-config.sh.new` [git cf809fd, e6e1460, fdd0cc2, 7fcbf14, 709759a].

**3. Issues encountered** (no register IDs: the register began 2026-09-25; named by fixing commit)

- The restore preview left out a device the ref predates. So did the Baselines panel's count. A fourth reader, `routes/templatize.py`'s fleet report, drops a device through a bare `continue` [git 6c6a66a].
- Onboarding revokes its platform's approval at Create, and re-approving is refused until the device has a capture [git b3c40cf].
- The coverage fields were carried to the browser and drawn nowhere, in the commit that fixed coverage [git ef6cfcc]. This led to a sweep that every render helper is called [git 72c78c1].
- The Cloudflare edge served stale HTML, and it was misread as a rendering defect [git 4f54394].
- r6 was not reboot-safe. The worse half: fixing only `clab_configs_dir` would point the launch-patch guard at rcn-lab1's patch, and it would pass [git 7caeefe].
- An empty `launch_patch` fell back to the setting through the map itself [git d346b12].
- `clab_host` had been blanked by the 2026-09-23 settings erasure [git 5906b3b].
- The checker bypassed the map by omission and read `labs/lab/configs/r6.cfg`. `--stray` listed a local path [git 667bc92].
- "APPLIES" was printed green for a bootstrap credential [git 3139da4].
- The sanitiser keyed router versus switch on a hardcoded list, and any unknown device became a switch [git 5ae94f9]. There were six hardcoded lists, not four [git 17753cd].
- A proposal to build startup files from goldens was withdrawn [git 1289c07].
- Regenerated self-signed certificates read as drift on every C8000v [git 747e506].
- The hand-written patch was malformed [git cf809fd].
- `ssh` inside `while read` swallowed the destination list. r6 was not copied, and the script said "Startup-configs updated." and exited 0 [git 44978be].
- The full diff failed to show several times. The last cause was `less -R` [git 1716b0c, fdd0cc2, 7fcbf14].
- The sanitiser's commit never worked, and two states shared one message [git 1716b0c, fdd0cc2].
- The printed `NOT VERSIONED` recipe committed `clab-r6/.tls/ca/ca.key` [git 709759a].
- A correct "unchanged" line was read as a failure [git 53a1bef].
- In the tests: a truncating edit deleted tests (22 became 18) [git 667bc92]. Two tests matched their own prose [git d346b12, 3139da4]. `_reconcile` was placed below `__main__` [git eb68227].
- Registered later from this work:
  - C14: `clab-sync.service` failed 72 runs because `nmas-clab-targets` was not on systemd's PATH.
  - C15: a stranded sanitiser write.
  - C23: 6c6a66a's fix was in a function no route called.
  - C28: the settings erasure.
  - C50: an unknown lab resolves to rcn-lab1's paths.
  - D2: whether a pending device should bind.
  [OPEN_FINDINGS C14, C15, C23, C28, C50, D2]

**4. How they were resolved**

- Fixed in the commits cited, except the items below.
- Left open deliberately: whether a never-reached device should bind [git b3c40cf]. Resolved later by scheme 3 in P.5 [OPEN_FINDINGS D2].
- Recorded, not fixed: the templatize fourth reader [git 6c6a66a].
- Withdrawn: goldens as the startup source. The finding became a freshness comparison, scheduled next [git 1289c07, 53a1bef].
- The private key: `.git` removed and redone with an allowlist recipe. The key never left the host. `~/labs/lab`'s history was checked and holds no key [NOTES "A private key in git…"; git 53a1bef].
- Fixed later: C23 (P.3 step 5), C15 and C14's cause (2026-09-25). C28 was fixed as a job. C50 is open and latent [OPEN_FINDINGS].

**5. Numbers**

- **Commits:** 26. Rule: `40fcb8e^..53a1bef` holds 27, minus `edae32e` (Stage 7 §0b/§6c by subject). Six are onboarding preparation and its fallout (40fcb8e, 6c6a66a, b3c40cf, ef6cfcc, 72c78c1, 4f54394). Twenty are persistence (`7caeefe` through `53a1bef`, all in range after it) [git log].
- **First and last:** 40fcb8e, 2026-09-23 23:23:27 −0600. 53a1bef, 2026-09-24 13:44:27 −0600.
- **Elapsed:** 14 h 21 min. That includes 8 h 26 min with no commit, between 44978be (02:27:27) and e6e1460 (10:53:24) [git log].
- **Findings:** 0 register IDs at the time. 18 named findings plus 4 test-side ones (above). 6 were registered later.
- **Tests:** 2,963 before the range [git 3fe8f42], 2,972 [git 6c6a66a], 3,004 [git 7caeefe], 3,078 from cf809fd to 53a1bef [commit bodies]. Negative controls "shown failing": 3, 6, 5, 4, 2, 3 and 3 [git ef6cfcc, d346b12, 667bc92, 3139da4, 5ae94f9, eb68227, 747e506].
- **Estimate vs actual:** Not recoverable. The runbook set a deadline (before phase 2), not a time.
- **Acceptance:**
  - `r6.cfg` is the sanitised 74 lines, with `secret 9` present and `password 0` absent.
  - `nmas-check-startup-applies` reads SAFE, naming `labs/r6/patches/c8000v-launch-adopted.py@e483dd2475b5`.
  - The count and the read-back both report 10 of 10 [git 1716b0c].
  - `~/labs/r6` tracks exactly `.gitignore` and `configs/r6.cfg` [git 53a1bef].
  - The break-glass record holds ten, `complete: True`. `base.j2` is approved against six. There is a fleet baseline of ten [git 895f832; R6_PHASE1.md state].

**6. Where it left the product**

A device in its own containerlab lab is persisted through one lab map, and its reboot-safety is checked against its own startup file and launch patch.

#### Sources read (r6 phase 1)
- `git log` and `git show` (bodies and stats) for all 27 commits in `40fcb8e^..53a1bef`, and 3fe8f42 for the starting test count
- docs/R6_PHASE1.md (entire)
- docs/R6_PERSISTENCE.md (headings, header, §1–§2)
- docs/NSOT_WRITEUP_NOTES.md, from "The edge caches HTML…" through "Phase 1 closed…" (lines ~9025–10195), and "Step C proven" (~8340)
- docs/OPEN_FINDINGS.md rows C6, C14, C15, C23, C28, C50, D2
- CLAUDE.md paragraphs on the lab map, the clab sync map, the loop, per-lab repos and the private key
- docs/NSOT_PLAN.md: searched; it has no r6 phase-1 section
- All 27 hashes verified with `git cat-file -e`; all are in this repository

#### Could not recover (r6 phase 1)
- **r6's own onboarding figures.** R6_PHASE1.md's state block gives `netbox_id 10`, "verified at 03:42:21", a 6,907-byte golden and the tag `golden/bp-onboard-c/20260924T034213Z`. These are the 4C probe device bp-onboard-c's figures [NOTES "Step C proven" ~8340]. 03:42Z is before the runbook commit (23:23 −0600, which is 05:23Z). r6's real NetBox id, verify time and golden size are not recoverable. The onboarding happened before 00:20 −0600 on 09-24, when 4f54394 reports a ten-device baseline.
- **Contradiction:** R6_PHASE1.md's "What phase 1 does NOT establish" still says r6 does not survive a reboot. The state block, replaced at 53a1bef, says it is reboot-safe as measured.
- **Contradiction on the diff failures:** 1716b0c says "failed three times for three different reasons". fdd0cc2 says "five ruled out, four failures". The notes' tally has four rows, and row 3 is "(the same run…)", so three distinct causes. CLAUDE.md says "four failures, four causes".
- **Contradiction:** 6c6a66a says the restore confirm reads "N of M". C23 says that fix sat in a function no route called.
- When the operator installed the sanitiser on the clab host. C14's start (2026-09-24 08:40) is probably UTC, per the Conventions inference.
- Active working time inside the 14 h 21 min.

### The branch site: r6 and s3, the first configuration the tool authored

*Backfilled 2026-09-29.*

**1. What it was**

The first configuration NMAS **authored** rather than extracted: intent written by hand into git, rendered by an approved template, previewed, confirmed by hash, sent merge-only, verified and captured back [R6_BRANCH_SITE.md]. The planned form was an eBGP branch to r5, kept separate from onboarding [NSOT_PLAN.md Stage 4]. The acceptance was a device the tool did not touch: r1 learning r6's loopback.

**2. How it was implemented**

- Options A (move r6 into rcn-lab1), B (a shared bridge off s4) and C (OSPF over the management segment) were priced. C died because s3's half was a removal of `passive-interface Vlan99`, and the deploy path is merge-only [0ec41ee; R6_BRANCH_SITE.md §1].
- C′ copied what s3 already does for the NMAS's own /32: s3 gets `+ ip route 10.255.1.16 255.255.255.255 10.255.0.32` (redistributed into area 0); r6 gets `Loopback0 10.255.1.16/32` and a /16 static, with no OSPF [R6_BRANCH_SITE.md §1 C′].
- Two devices, two intent commits, two plans, deployed r6 first. s3-first would let r1 learn a route to an address nothing answers, making the acceptance vacuous [445eb4b; CLAUDE.md].
- The acceptance comparator was measured before deploying: the existing `10.255.1.10/32` external route on r1 [R6_BRANCH_SITE.md].

**3. Issues encountered** (no register IDs except where named; the table is R6_BRANCH_SITE.md's)

1. A duplicated stanza header for every new container (latent since the merge path was built).
2. A self-cancelling rollback for a created container (same age).
3. The provenance guard refused the correct rollback, and the pipeline dropped the device.
4. A created container was negated even if it never landed.
5. An empty pre-change snapshot made every section look created.
6. The capture-hash refusal named neither operand. Two wrong hypotheses were chased first [ddd387e, b40b4c9].
7. The deploy wizard never sent `command_hashes`.
8. `vs_intent` read the working tree.
9. `StrictUndefined` made a hand-authored interface dict unrenderable and never caught a misspelling.
10. `load_saved_devices()` with no argument returned an empty fleet, found in passing.

Two more, not in the table:
- A refusal folded in after the batch rendered "0 device(s) accounted for" beside its own row [73798ff].
- The `skipped_drifted` entry carried a whole device config, secrets included, later registered as B1 [OPEN_FINDINGS.md B1].

**4. How they were resolved**

- Fixed, all ten [R6_BRANCH_SITE.md]. At landing, six were fixed and three were queued [8c948bd]. The three were then fixed [c08e683, 53b8112, c7e4a9d].
- Key fixes: a creation is undone by one negation, children implied [e1eb453]; the refusal reports both hashes and which side moved [c7139f3, 53b8112]; absent interface keys are filled and misspelled ones refused [c08e683]; `vs_intent` reads HEAD, with "never committed" as a third state [c7e4a9d]; `_merge_refusals()` [73798ff].
- B1 was fixed 2026-09-27 [OPEN_FINDINGS.md].
- Deferred by decision: tightening `transport input` on r1-r5 (E3) [NSOT_PLAN.md]. The eBGP/B topology waits for the next redeploy [R6_BRANCH_SITE.md Recommendation].

**5. Numbers**

- Commits: 15 [rule: `60bcc63^..c7e4a9d`, all branch-site work]. First 60bcc63, 2026-09-24 14:31. Landed at 8c948bd, 2026-09-24 16:14. Last c7e4a9d, 2026-09-24 16:50.
- Elapsed: about 2 h 19 min [60bcc63 to c7e4a9d]; 1 h 43 min to landing.
- Findings: 10 in the table, plus the two above [R6_BRANCH_SITE.md; 73798ff; B1].
- Tests: 3,164 passed at 0ec41ee to 3,244 at c7e4a9d, 0 failed [commit bodies].
- Acceptance: r1 learned `10.255.1.16/32` as metric 20, type extern 2, from 10.255.1.23. This was identical in form to the baseline `10.255.1.10/32` and differed only in age (two minutes against 1d22h). s3 `Vl99` showed DR with 0/0 neighbours, and NMAS got an ICMP redirect from s3 pointing at `10.255.0.32` [R6_BRANCH_SITE.md].
- Estimate: none recorded.

**6. Where it left the product**

NMAS had configured a device from intent a person wrote, end to end, additive only.


### Phase 2 (DHCP): onboarding from a Kea reservation

*Backfilled 2026-09-29.*

**1. What it was**

Prove a device can be onboarded when the tool never writes its address: the device takes it from a Kea reservation, and the tool finds it. It was run on a throwaway (`bp-dhcp-a`), not r6, because on r6 it would have been re-addressing a managed device, and with no relay, which is phase 3 [PHASE2_DHCP.md §1, §9].

**2. How it was implemented**

- `address_source` is a stated source (`static` or `dhcp`), not an "address optional" flag. The plan requires a MAC and a reservation, whose check is three-state: `reserved`, `not_reserved`, and `unknown`, which also refuses [7f73ec4; PHASE2_DHCP.md §3a].
- Kea got a pool-less, reservations-only subnet on `10.255.0.0/24` [e90cfa5; §5]. The MAC was pinned in the containerlab topology so the reservation exists before first boot [§6].
- Phase 2 discovers the address from Kea's **lease**, never the reservation, and refuses naming both if they disagree [d17ad54; §9]. The lease's subnet id carries the prefix length to NetBox [421b8a7; §8].
- `test_server_reads_nothing_the_form_cannot_send.py` makes the form and server read one list [c4d0913; CLAUDE.md].

**3. Issues encountered**

- The ledger's 15 defects [PHASE2_DHCP.md §10]: Kea `ok` over `result: 1`; the Gi1 check blind to the extended link format; a probe subnet colliding with r6's lab; no address-source or MAC field in the wizard; completeness judged by the static shape; the pending row rendering `at —`; `verify_device()` reading an empty `mgmt_ip`; `run_phase_two()`'s local `""`; the override keyed on `""`, which fell back to `profile:default`; the failure omitting `credential_source`; the reveal running on `change` only; a torn-down device's address pre-filled; abandon missing the `reserved_address` key; a script unable to reach its imports; NetBox recording the lease as /32, a five-month-old defect.
- Also:
  - Kea served no subnet for the segment (a blocker) [§5].
  - Kea could be reloaded only by a restart: `config-reload` answered HTTP 403 for want of a credential [§7].
  - `domain` is read with no form field (register D1).
  - The `''` override key was left behind (register B3).
  - `_nb_patch` sits outside provenance, so NetBox updates were recorded nowhere [§11].

**4. How they were resolved**

- All 15 fixed [§10]. The ones not in the ledger:
  - The blocker was resolved by a reservations-only subnet [§5].
  - The reload gap was left as a missing credential, not built [§7].
  - D1 was deferred to 7.4 [OPEN_FINDINGS.md D1].
  - B3 was closed by the operator on 2026-09-28, report-only, with the `''` key cleared [OPEN_FINDINGS.md B3].
  - The §11 gap was closed by the modification record (§12) [4a89c94].
  - `netbox_allow_writes` stays on, by decision [37830dc; §11].
- Out of scope: reboot-safety and a relay path [§9].

**5. Numbers**

- Commits: 16 [rule: `8c7db67^..436b1af`], from 8c7db67 (2026-09-24 17:35) to 436b1af (2026-09-24 22:33). §11's decision adds 37830dc (23:00).
- Ledger: "9 commits fixed things found by running the tool (11 in the stage; two are probe authoring)", carrying 15 defects, "None of the 15 was caught by the suite" [§10]. The 11 match `b0521b2^..421b8a7` by count and by the test span; which two are "probe authoring" is not stated.
- Defect ages: 9 of 15 were written that day, 4 the day before, 1 four days earlier, and 1 five months earlier [§10].
- Tests: 3,276 to 3,360 [§10], matching b0521b2 and 421b8a7. Before that, 3,268 at 7f73ec4 [commit body]. `test_onboard_dhcp_source.py` has 23 tests [§3a].
- Elapsed: about 4 h 58 min [8c7db67 to 436b1af].
- Acceptance: `GigabitEthernet2 10.255.0.40 YES DHCP up/up`, bia `aabb.cc00.0240`. Kea leased 10.255.0.40 on subnet 255, and NMAS pinged it in 0.58 ms. The manifest, CSV, NetBox and Kea all agree on 10.255.0.40. The teardown census `--compare` exited 0 [§8, §9].
- Estimate: none recorded.

**6. Where it left the product**

The wizard could onboard a device whose address comes from a Kea reservation, and it records the address the device actually leased.


#### Sources read (4C, the branch site, Phase 2 (DHCP))
- docs/NSOT_STAGE4C_PLAN.md (§0, §1, §7, §8.1-8.9)
- docs/STAGE4C_PROBE.md (header, status 2026-09-24, step −1, 0a, closing)
- docs/NSOT_WRITEUP_NOTES.md (4C probe findings, phase 2 second failure, step C proven, Remove/cascade/import/repair/exclusion sections)
- docs/R6_BRANCH_SITE.md (status, defects, §0, §1 C′, recommendation)
- docs/PHASE2_DHCP.md (§1, §3a, §4, §7-§11)
- docs/NSOT_PLAN.md (Stage 4)
- docs/OPEN_FINDINGS.md (A2, A3, B1, B3, C41, D1, D2, E3, C147 via CLAUDE.md)
- CLAUDE.md (onboarding, branch site and DHCP paragraphs)
- git log 2026-09-22 to 2026-09-25, and bodies of the cited commits

#### Could not recover (4C, the branch site, Phase 2 (DHCP))
- Which census baseline the 4C teardown's 82 -> 80 comparison used: 80b75e5 says the baseline was never taken, and 1ff741c says the census caught the loss against one.
- Which two of Phase 2's 11 stage commits the ledger calls "probe authoring": the doc does not name them.
- Estimates for any of the three: none recorded in the docs read.
- 4C test counts before f4a8489 as real pytest results: 4C.8's counts were declared harness-only.
- r6 phase 1 (40fcb8e to 53a1bef), between 4C and the branch site, has its own entry above.

### Phase 4 (Mercury's records) — deploy receipts on the records database (open: the walk on the host)

*Written at the build's close, 2026-10-10 (UTC), under the Phase 7 operating mode. The walk on
the host comes at Phase 7's end, in the operator's order, and is added here then.*

1. **What it was.** The charter's "Mercury's own records" consolidates the audit trail into one
   PostgreSQL database. Receipts move first: they are the store with the R32 shape (several rows
   per handle, no lock) and the one History reads most [NSOT_PHASE4_RECORDS_POSTGRES.md section
   7]. The foundation (the container, host step 6a; the connection and its Test, board F2) was
   already built.
2. **How it was implemented.** `audit.receipt_lines` keeps the file's shape, one row per line
   with its hash and its place in the file, so `receipts._merged` runs unchanged on either
   backend. `receipts.write` and `read` switch on `records_store_receipts`, read at each call.
   `modules/records_migrate.py` is the one owner of the table. Its move is a person's operation
   on the Records database card, preview and bound confirm: copy, switch, copy again, check,
   read-only, switching back at once if the check fails. Its move back exports what was written
   since, then switches. The `records-check` reader runs the check every 300 s, and Needs
   attention draws a mismatch or a database that does not answer.
3. **Issues encountered.**
   - The suite's autouse fixture sends `receipts.path_for` to each test's own folder, while the
     first draft enumerated the files by a glob of its own: two owners of where receipts live.
   - The tests' first counts confused lines with receipts (6 lines merge to 5).
   - The card had claimed a Needs attention row that did not exist (C634).
   - The secret-storage check scans only the files (C635).
   - The first wake key for the reader, `goldens`, was a capture's too, which writes no receipt.
4. **How they were resolved.**
   - `receipts.files()` enumerates beside `path_for`, and the tests take `real_receipts_path`.
   - The counts were corrected.
   - The row was built (C634 closed); C635 is registered B.
   - The reader wakes on `deploy_job`, `device_state` and `settings`.
5. **Numbers.**
   - One commit [git: this commit].
   - 29 tests in `tests/test_records_receipts.py` against a real PostgreSQL 18, and seven
     controls, each failing its aimed tests.
   - The suite's population checks asked for nine declarations the build owed: a key in the
     vocabulary and the client's relays, a reader in the wakes table, a computed settings key, a
     POST body, the group's keys, a setting in SETTINGS.md, a words help link.
   - **Estimate versus actual:** no forecast was made. It is the first store moved, so it is the
     basis for the other stores' forecasts.
6. **Where it left the product.** Receipts can move to the records database and back from the
   card, with nothing lost either way. Nothing has moved on the host yet: that is the walk.

## Part I. Before Stage 7: the P-items

### P.1 — Switch syslog, and a heartbeat that makes silence a signal

*Backfilled 2026-09-29.*

**1. What it was**

The Loki card showed 0 switch log lines during a demo, read as "switch syslog
stopped around 2026-09-09". P.1 was carved out of Stage 5 as a pipeline defect
and scheduled before Stage 7 by the operator's decision, not by dependency
[NSOT_PLAN.md P.1; git 4b72661]. Its acceptance: switch lines queried from
Loki, any device change made through intent, and a signal when a device stops
logging, so the next outage is not found by a count of 0 [NSOT_PLAN.md P.1].

**2. How it was implemented**

Every hop was measured first (device buffer, device send counter, rsyslog
files, Alloy, logrotate, Loki). Nothing had stopped: every device had run
`logging trap critical` since 8 Sep, so almost nothing left the devices. s3's
one severity-2 line, present in Loki, was the positive control [NSOT_PLAN.md
P.1 "MEASURED"]. So P.1 became a decision plus a heartbeat, not a repair.

- **Decided:** trap level `notifications`, set in intent. An EEM applet
  (`event timer watchdog time 300` → syslog `NMAS-HEARTBEAT`). Trap level,
  host, source-interface and heartbeat are ONE template block, whole or absent.
  Onboarding gives every device the block. Grafana rules on Loki are generated
  from the inventory, with NoData = alerting [NSOT_PLAN.md "P.1 DECIDED"].
- **EEM proven first** on a throwaway lab of both platforms (vIOS-L2, C8000v),
  60 s watchdog, polled until three firings [NSOT_PLAN.md; git cff842f].
- **Modelled:** the parser, `_common.j2` and host_vars carry the block. It
  round-trips at 100% on r1 and s1 from device captures. Whole-or-absent is
  enforced where intent is authored, not at extraction [NSOT_PLAN.md "BUILT";
  git cf18ecb].
- **rsyslog** files every message by source address, with no addressing plan
  in the host file (`deploy/rsyslog/10-network-devices.conf`).
- **P.1b bulk intent** (`modules/nsot/bulk_intent.py`, `scripts/nmas-bulk-intent`):
  one compare-and-set change over schema paths, applied to seven devices as one
  commit, `7fd0ac0` [NSOT_PLAN.md P.1b; git 05498fb].
- **Rules** (`scripts/nmas-heartbeat-rules`): one rule per device, anchored on
  the device's own origin-id. Each window is measured from that device's Loki
  arrivals (C16). An hourly `--check` job is watched by `job_health`.
- **Deploy order:** s4, r2, then a batch of six, then s3, then r6, each checked
  before the next. r5 was retired rather than deleted (C11).

**3. Issues encountered**

- C6: a seeded template never learns its source changed; the shipped `_common.j2` reached no network by itself.
- D3: the template editor's confirmations did not say what happened; `_common.j2` could not be opened from the library.
- C9: the vIOS clock runs at about 75% speed (s4: 300.0 s device time = 391–404 s real).
- A4: NetBox records every device's platform as `ios`, written by NMAS's import.
- C10: the batch circuit breaker counts verify failures, not push failures.
- C11: deleting a device left it half-managed in five places; there was no retire.
- C12: P.1 is add-only; the deploy path cannot remove the applet.
- C13: rsyslog names r6 by address, because `/etc/hosts` lists only the original nine.
- C14: `clab-sync.service` failed 72 runs in a row and nothing said so.
- C15: a sanitiser write whose commit failed was stranded, reported as success.
- C16: the per-platform heartbeat window failed three of four switches.
- C17: NMAS's Loki and Grafana integrations were unconfigured on the host.
- C18: r5's retire commit (`3592113`) never pushed; CLI commits exited under their own push.
- C21 (after completion): the query counted any line naming the applet, including its own error.
- Unregistered: the EEM probe's wait loop matched `healthy` inside `unhealthy`; the rule generator read the interval as 0 and wrote 60 s windows; r6 had no logging config (onboarding gave none); the rsyslog filter filed only `10.255.1.` sources; the conf file's name sent the operator to an empty directory; bulk intent's first version reported only the first refusal reason [NSOT_PLAN.md P.1, P.1b].
- Surfaced later: C71 (the test fleet fixtures predate P.1), C151 (a new device has no rule until someone regenerates them).

**4. How they were resolved**

- Fixed: D3, C11 (built; acceptance on r5), C14 at its cause, C15, C16, C18, C21 (anchored on the exact `%HA_EM-\d-LOG` form), and every unregistered item (exact match; interval under 60 refused; onboarding baseline; new rsyslog conf; runbook names the path; all reasons reported) [OPEN_FINDINGS.md Closed].
- Closed on measurement: C17, 2026-09-28 (both URLs found set).
- Closed by decision: C12, the operator, 2026-09-28: accept add-only until Mode B.
- Decided, deferred to Stage 9 (minor): C9 (measure whether NTP can correct it), C13 (key everything on origin-id), C6 (two of six kinds answered), C71.
- Scheduled: C14's surfacing into 7.2; C10 into 7.4; A4 into 7.6. C151 closed in 7.2 step 8.

**5. Numbers**

- **Commits:** 19 by subject. Rule: the subject names P.1 or P.1b, the heartbeat or its window, EEM, or a P.1 step (r5's exit, step 4/5). The list: 4b72661, bfa9752, cff842f, fad2bbb, cf18ecb, 374ac27, 437809f, 050bda4, 03f69bf, 659d050, 05498fb, cab9fcf, 7af138f, 6120900, 4890fcd, 65e17d2, 97dedaf, df79525, 7d65203. Plus 17111e3 for C21 after completion. 4b72661, cff842f and fad2bbb are shared with P.2. The full range 4b72661..7d65203 holds 26 commits, including C6, C14 and C15 work [git log].
- **First and last:** 4b72661, 2026-09-25 10:07 −0600 (P.1 scheduled). 7d65203, 2026-09-25 16:06 −0600 ("P.1 complete").
- **Elapsed:** 5 h 59 min, interleaved with P.2.
- **Findings:** 14 registered IDs in its window (C6, D3, C9, A4, C10–C18, C21), 6 unregistered, 2 more later (C71, C151).
- **Estimate vs actual:** Not recoverable. No time estimate was written (searched NSOT_PLAN.md and NSOT_STAGE7_PLAN.md).
- **Acceptance:** s4's last heartbeat was 21:21:22. Its timer was removed at 21:22:27, and the alert fired at 21:40:00 with the other eight silent. That is 1,118 s after the last heartbeat, between the second and third missed heartbeat. It came 122 s past s4's 996 s window, and that latency is "not measured". Nine rules loaded (750 × 5, 797, 799, 996, 1286). Nine of nine managed devices were heartbeating [NSOT_PLAN.md "P.1 COMPLETE"].

**6. Where it left the product**

Every managed device logs at `notifications` from committed intent. Each sends
a heartbeat whose absence alerts per device, on a window measured from that
device's own clock.

### P.2 — NetBox backup with a tested restore

*Backfilled 2026-09-29.*

**1. What it was**

NetBox was the one store NMAS writes to with no restore path (register A1).
P.2 was scheduled before Stage 7 so that Stage 7 work could be recovered if it
damaged NetBox [NSOT_PLAN.md "What blocks what"]. Scope: a scheduled backup, a
restore tested against a scratch instance, the configuration secrets carried
encrypted, a copy off the host, version checks, and a visible failed or stale
backup [NSOT_PLAN.md P.2].

**2. How it was implemented**

- **Sized first:** netbox-docker, a 30 MB database, empty media volumes
  [NSOT_PLAN.md P.2].
- **`scripts/nmas-netbox-backup`**, hourly: `pg_dump` on an exported snapshot,
  the media volumes, `env/` and `configuration/`, and a manifest. The manifest
  holds image tags, versions, per-table row counts from the same snapshot, and
  a sha256 per file. Hourlies are kept about 26 h, dailies about 15 days
  [NETBOX_BACKUP.md].
- **`scripts/nmas-netbox-restore-test`** restores the newest backup into a
  scratch postgres. It compares every table's row count with the manifest,
  because the census alone would pass a restore that lost field values.
- **Encryption:** everything leaving the VM is gpg-encrypted to a public key.
  The env file holds the API token pepper, so it must travel with the dump,
  and so nothing goes to git.
- **Proxmox:** a push account restricted by `rrsync -wo`, forced in two places
  (the key's `command=` and a `ForceCommand` block). The runbook explains why
  these are two ways to lose one restriction, not two layers [NETBOX_BACKUP.md 2c].
- **Off-box:** dailies go to B2 via rclone. Each push is confirmed by listing
  the object at its exact size (C22).
- **Status:** `--status` names an unconfigured destination. A failed or stale
  restore test fails it.
- **Scope decision (the operator):** B5 (key escrow) and B6 (VM images) were
  done before P.2's steps [NSOT_PLAN.md P.2].

**3. Issues encountered**

- A1: nothing backed up NetBox (the item itself).
- B4: NetBox's env files were world-readable (0664).
- B5: `data/key.key` was a single copy.
- B6: no VM on the Proxmox host was imaged (`/etc/pve/jobs.cfg` did not exist).
- B7 (found on B6): the thin-provisioned pool's real allocation was not watched.
- B8: the backups' decryption key existed only on the operator's laptop.
- B9: the "write-only" B2 key could HIDE files, and the lifecycle deletes hidden versions a day later.
- B10: nothing checks that lock retention covers the lifecycle window.
- C22: rclone exited 0 after ten refused `401` retries; the push trusted exit codes.
- C19 (same commit, wider scope): secret stores the checker could not see. It now declares rclone.conf, the NetBox env files and the push key.
- Unregistered: the first live restore test failed because `docker exec` lacked `-i`, which the mocked seam could not show. `--status` exited 0 beside that FAIL. The push needed `--no-check-dest`. The claim "the B2 key cannot delete" was made (git c830467) and withdrawn (git a5b85ea). B9's lock retention was first written as 15 days, a day short [NETBOX_BACKUP.md; OPEN_FINDINGS.md B9].
- Later: C106 (4), 2026-09-27: the prune ran before the ship and by age alone, so a failed run left fewer backups. C144 and C145, 2026-09-28: the restore test never covered the encrypted copies; the key export would not import.

**4. How they were resolved**

- Closed on evidence: A1 (2026-09-26). B4 (chmod 600 by the operator; the backup writes 0600 regardless). B5 (escrowed in the break-glass record; a restored clone's key fingerprint matched). B6 (nightly vzdump to a separate disk, restore tested). B8 (2026-09-28: gpg-agent's key files copied to Proxmox, proven by an empty-keyring decrypt of a real B2 backup).
- Fixed: B7 (job_health watches the pool), C22 (confirm by listing), C19, C106 (4) (ship first, prune only what shipped), and every unregistered item.
- Deferred to Stage 9 by the operator's 2026-09-28 split: B9 as hardening. Its row says Object Lock is enabled "by the operator's account; not re-measured". B10 and C145 as minor.
- C144: the honesty half is done (the job-health row says the test covers the plain local copy only). A row for "last proven readable" is deferred to Stage 9.

**5. Numbers**

- **Commits:** 15 by subject (the subject names P.2, A1, B4, B8, B9/B10, the B2 key or off-box): 4b72661, bfa9752, cff842f, fad2bbb, 8cd2c2e, c830467, f15399f, 413c5c7, 363ccf1, a5b85ea, 8ffb840, fa7359d, 4ba1b50, 980a76e, 1a369ce.
- **Prerequisite commits (B5/B6/B7):** 8 more: 56121d9, 940396e, 51bbca5, c324792, 17111e3, 3ac6a9d, 4b3a624, bc6d20b.
- **Follow-ups:** bb1b6ce, 2c2abf5, 74d3d67.
- **Shared commits:** four are shared with P.1 (4b72661, bfa9752, cff842f, fad2bbb), and 17111e3 is shared with C21.
- **First and last:** 4b72661, 2026-09-25 10:07 −0600. 1a369ce, 2026-09-25 20:53 −0600 ("A1 closed").
- **Elapsed:** 10 h 46 min to A1's closure, and 2 d 14 h 34 min to B8's closure (74d3d67, 2026-09-28 00:41 −0600).
- **Findings:** 10 registered IDs in the window, 5 unregistered, and 3 later IDs.
- **Estimate vs actual:** Not recoverable. No time estimate was written.
- **Acceptance:** backup 3.4 s, 198 tables, 3,142 rows, dump 1.29 MB (first run). The installed restore test ran PASS, 198 tables and 3,143 rows identical, in 20 s. Three copies of 363,799 bytes. The NMAS answers `No secret key`, and the laptop decrypted the B2 copy. A broken Proxmox target read `failing` in `nmas-jobs` and recovered to `ok` [NETBOX_BACKUP.md; NSOT_PLAN.md "P.2 ACCEPTANCE STATUS"].
- **Recorded as not met:** the unattended twice-in-a-row watch (PENDING), the rrsync refusal half (not reported), and `--status` exit 0 (not reported).

**6. Where it left the product**

NetBox is backed up hourly with a restore tested nightly. Encrypted copies sit
on Proxmox and B2, readable only with a key that now has a proven second copy.

#### Sources read (P.1, P.2)

- docs/NSOT_PLAN.md: "Scope of what remains", "What blocks what", P.1 (measured, decided, built, steps, COMPLETE), P.1b, P.2 (sizing, acceptance, acceptance status, what has a copy).
- docs/OPEN_FINDINGS.md: rows A1, A4, B4–B10, C6, C9–C19, C21, C22, C71, C106, C144, C145, C151, D3; the 2026-09-28 re-triage legend.
- docs/NETBOX_BACKUP.md: header, sections 1, 2c, 4, 5, 6f, 6g, "What this does not give".
- CLAUDE.md (P.1/P.2 paragraphs); modules/job_health.py (restore-test row wording).
- git: `git log --date=iso` over 2026-09-24 to 2026-09-27; `--grep` on P.1/P.2/heartbeat/backup terms; `--name-only` for bfa9752^..1a369ce; `-S` for each register ID's first appearance; messages of c830467, 7d65203, bb1b6ce.
- docs/NSOT_WRITEUP_NOTES.md was searched and holds no P.1/P.2 material.

#### Could not recover (P.1, P.2)

- A time estimate for either item. None is written in NSOT_PLAN.md or NSOT_STAGE7_PLAN.md.
- Whether the operator regenerated and reinstalled the heartbeat rules after C21's fix (its row names this as an operator step, and no later record says it was done).
- Whether P.2's three unmet acceptance items (the unattended watch, the rrsync refusal half, `--status` exit 0) were ever observed. No later record was found.
- Whether B9's Object Lock is enabled as measured. The register records it only "by the operator's account; not re-measured".
- Whether NMAS's NetBox API token is v1 or v2. The plan records it as "not measured".
- The alert detection latency beyond the window (122 s). The plan states it is not measured.
- A single exact commit count for either item: commits interleave (P.1, P.2, B5/B6, C6, C14/C15 on one day). The counts above follow stated subject rules.

### P.3 — Every path that changes a device is guarded or gone

*Backfilled 2026-09-29.*

**1. What it was**

B12 found that of 19 mutating routes that reach a device, one checked identity, while CLAUDE.md said all did [NSOT_PLAN.md P.3]. Stage 7 would move these controls, and must not re-home a control whose guard does not exist. So P.3 made one statement true and mechanical: every route or socket event that can change a device, a secret, or the tool's gates either requires a person, or is removed [NSOT_PLAN.md P.3]. Scope: B12, B11, D5, D4, C23, the audit's direct-push cuts, the terminal's audit trail, and the agent's push, commit and self-modification tools. Decided by the operator on 2026-09-26 [NSOT_PLAN.md P.3].

**2. How it was implemented**

A step 0 came first: the operator rotated the Anthropic key, since B11 had exposed it for the route's whole life (since `e729267`, 2026-04-12), and then revoked the earlier keys (B17) [NSOT_PLAN.md P.3].

1. One gate table, `modules/route_gates.py`: every mutating endpoint and terminal event declared with a kind (`confirm`, `approve`, `reveal`, `publish_remote`, new `configure` and `break_glass`) or `not_device` with a reason. A `before_request` hook enforces it before input validation; an undeclared endpoint is refused and fails the suite. Routes record the verified actor [step 1].
2. Eight direct-push routes removed (404), with their UI. `/bulk_execute` refuses config mode by name (400); `/ai/chat` refuses `run_playbook_id` (410). Configure's Apply became "Check this form", which sends nothing [step 2].
3. D5: both "Restore Golden Config" buttons open the guarded restore preview at HEAD; both replay routes removed [step 3].
4. D4: the deploy wizard draws the program, one authorise box per dangerous line (re-plans so the hash covers it), and the attribution split; restore can authorise too [step 4].
5. C23: the inventory-population rule moved into `build_targets()`, which preview and apply both call; `restore.coverage()` gives the denominator; `plan_restore()` deleted [step 5].
6. B11: secrets are write-only (`*_set` flags); an empty secret field saves nothing; a sweep of 86 argument-free GETs with planted secrets [step 6].
7. Terminal audit: `data/terminal_audit.jsonl` (0600) records opened, open_failed, closed and refused; never keystrokes [step 7].
8. Agent: 73 tools became 49; 24 removed from list and dispatch; the three `execute_*` tools allow only read-only verbs; auto-continue removed [step 8].
9. CLAUDE.md states the enforced gate with its measurements and its limits [step 9].
10. D10: `Actor-Verified: access | host-shell | none`, written in one place, `repo.git()` [step 10].
11. B14: one stored copy of a credential; `scripts/nmas-credential-dedupe` for stored rows [step 11].
12. B15/B2: a rotation succeeds only on the checker's SAFE verdict (`startup_safety()`), leads with the danger, and records every exit in `data/rotation_audit.jsonl` [step 12].

**3. Issues encountered**

Scoped: B12, B11, D5, D4, C23 [NSOT_PLAN.md P.3]. Pre-existing and closed here: B2 [OPEN_FINDINGS.md B2]; D6 (`/configure/apply`'s docstring promised guards its body lacked) [OPEN_FINDINGS.md D6].

Found during P.3. The writeup counts eleven unscoped findings: B13, B14, B15, B16, C24, C27, C28, C29, C31, D10, D12 [NSOT_WRITEUP_NOTES.md "What P.3 cost and bought"]. Also registered in P.3 commits: C25, C26, D9, C30, B17 [git log -S on OPEN_FINDINGS.md].

- B13: opening the terminal through the tunnel to verify step 1 put 27 of s1's 32 password characters on screen; the rotation that would retire it refused (`not_already_type_9`) [OPEN_FINDINGS.md B13; NSOT_PLAN.md P.3].
- B14: every device stored its login password twice [OPEN_FINDINGS.md B14].
- B15: s1's rotation completed on the device and store, and the boot file kept the exposed password [OPEN_FINDINGS.md B15].
- B16: `/run_command/<ip>` ran any exec-mode command from an ungated GET; the gate table was keyed on HTTP method [OPEN_FINDINGS.md B16].
- B17: keys before the rotated one may still have been valid [OPEN_FINDINGS.md B17].
- C24: `/deploy/apply` silently dropped a confirmed device whose artifact could not be built [OPEN_FINDINGS.md C24].
- C25: one device without a manifest identity makes Save All commit nothing [OPEN_FINDINGS.md C25].
- C26: the suite wrote into the app log of the checkout it ran in [OPEN_FINDINGS.md C26].
- C27: the restore preview's confirm never showed the lines to be added [OPEN_FINDINGS.md C27].
- C28: after the 2026-09-23 erasure, nothing re-checked which guard-gating settings were empty on this install [OPEN_FINDINGS.md C28].
- C29: every HTTP error except 404 went out as a 500 [OPEN_FINDINGS.md C29].
- C30: the agent's prompt names 24 removed tools, 77 times [OPEN_FINDINGS.md C30].
- C31: `yang_push_script` empty with a dead script; "nothing to set" read like "somebody forgot" [OPEN_FINDINGS.md C31].
- D9: a freshness authorisation had no path a person can use [OPEN_FINDINGS.md D9].
- D10: every `Actor:` trailer before P.3 is a claim; 5 of 92 commits carried a verified identity [OPEN_FINDINGS.md D10].
- D12: a device's terminal was one shell shared by everyone who opened it [OPEN_FINDINGS.md D12].
- No ID: `dangerous`/`authorised` are stripped strings while `commands` keeps indentation, so exact comparison never marked a line [NSOT_PLAN.md P.3 step 4].
- No ID: acceptance item 1's floor (131) was stale after the cuts; the population was 121 [NSOT_PLAN.md P.3 acceptance].

**4. How they were resolved**

- B12, B11, D5, D4, C23: fixed in steps 1/9, 6, 3, 4 and 5 [OPEN_FINDINGS.md].
- B2, B15: fixed, step 12 [OPEN_FINDINGS.md B2, B15].
- B13: fixed out of sequence (`abea5ca`, `0ca267e`: send, read, decide; preflight fix); closed on two measured conditions: s1 rotated (`e1e8e49`, ACCEPTED) and break-glass record replaced. Stage-level evidence unrecoverable (a lost scrollback) [OPEN_FINDINGS.md B13].
- B14: code fixed (step 11); running the dedupe on the host was left as the operator's step [OPEN_FINDINGS.md B14]. Not recoverable whether it ran: no record found.
- B16: fixed; now a gated POST [OPEN_FINDINGS.md B16].
- B17: closed by the operator; revoked at Anthropic [OPEN_FINDINGS.md B17].
- C24, C27: fixed in steps 4 and 3 [OPEN_FINDINGS.md].
- C25: deferred to 7.4 (latent: 9 of 9 devices have an identity) [OPEN_FINDINGS.md C25].
- C26: fixed; conftest detaches the handler [OPEN_FINDINGS.md C26].
- C28: fixed as a job, `job_health.settings_rows()` [OPEN_FINDINGS.md C28].
- C29: fixed; HTTP errors keep their status [OPEN_FINDINGS.md C29].
- C30: deferred to Stage 8.5, the prompt rewrite [OPEN_FINDINGS.md C30].
- C31: decided and built (`settings_not_applicable`) [OPEN_FINDINGS.md C31].
- D6: the route was removed in `863d103` [git log -S '/configure/apply' -- app.py]; the register row still sits in an open section pointing at P.3 step 2 [OPEN_FINDINGS.md D6].
- D9: deferred to Stage 7.6 (latent) [OPEN_FINDINGS.md D9].
- D10: trailer built in step 10; the count and marks deferred to 7.5 [OPEN_FINDINGS.md D10].
- D12: decided by the operator: per-connection shells, built (`e6d31ec`) [OPEN_FINDINGS.md D12]. The terminal was later decided to be removed entirely (2026-09-27) [NSOT_FEATURE_AUDIT.md 3b].
- The unnumbered two: renderers compare trimmed text; the floor set to 121 and the correction stated [NSOT_PLAN.md P.3].

**5. Numbers**

- Commits: 20. Rule: every commit from `c5a34c1` (the first "P.3 step" commit) to `690fa90` ("P.3 complete") inclusive, 21 in all, minus `955d6ee` (authorization design, not P.3). 15 of the 20 name P.3 in the subject; the other five are B13 (3), C28 and D12 fixes inside the window [git log c5a34c1^..690fa90]. The plan text itself was `e437b4e` (2026-09-25 22:04), not counted.
- First: `c5a34c1`, 2026-09-25 22:34:32 -0600. Last build step: `5b087c4`, 2026-09-26 01:57:36 -0600. Accepted: `8401b88`, 12:03:56. Complete: `690fa90`, 2026-09-26 12:15:31 -0600 [git].
- Elapsed: 3 h 23 min for the twelve steps; 13 h 41 min to "complete", including an overnight gap before the acceptance run [computed from git dates].
- Estimate versus actual: Not recoverable: no estimate for P.3 was found in NSOT_PLAN.md, NSOT_STAGE7_PLAN.md or the writeup notes.
- Findings: 11 unscoped per the writeup; 16 new register IDs in the list above; 2 unnumbered.
- Suite: 3781 passed at step 1 [NSOT_PLAN.md step 1] to 3950 passed, 0 failed, 0 errors at `5b087c4` [NSOT_PLAN.md P.3].
- 55 definitions removed or moved, none still called [NSOT_PLAN.md acceptance table].
- Acceptance, at `5b087c4`: 121 mutating endpoints classified; all 87 gated endpoints answer 403 with no identity and no view reached; 206 targeted tests passed before and after eleven controls, each failing its targeted test [NSOT_PLAN.md P.3 acceptance run]. On the host at `9c4cf07`: 403 `no_header` on `/deploy/apply`, `/golden/restore/apply`, `/ai/approvals/<id>/approve` (400, 400 and 404 before) [OPEN_FINDINGS.md B12]. Through the tunnel: `c7711d6` and `2fb07db` carry `Actor-Verified: access` [NSOT_WRITEUP_NOTES.md].
- The terminal: an unauthenticated socket was refused and recorded [step 9]; a person opening it through the tunnel was "NOT REPORTED" [step 1].

**6. Where it left the product**

Every route and socket event that can change a device, a secret or a gate now needs a verified person or is gone, enforced by one table and measured over all 87 gated endpoints.

### P.4 — Cut Jenkins; GitHub Actions CI; nmas-deploy gating

*Backfilled 2026-09-29.*

**1. What it was**

Decided by the operator on 2026-09-26: remove Jenkins before Stage 7, so Stage 7 does not draw a tab it is about to delete [NSOT_PLAN.md P.4]. The design audit found nothing was configured and "no working path depends on it": `jenkins_url` empty, the `Jenkinsfile` could not run, the webhook accepted forged SUCCESS posts, and the deploy's `ci_gate` check 4 was fail-open and keyed on the active list [NSOT_CI.md §0]. The goals: remove Jenkins and its 19 agent tools; make `ci_gate` say what it checks; run repo CI on GitHub Actions; make `nmas-deploy` refuse a commit whose CI failed or is pending, with `--offline` for an air gap; version `nmas-deploy` in the repo [NSOT_PLAN.md P.4; NSOT_CI.md §6].

**2. How it was implemented**

- **Step 1a, app surface:** the tab, wizard, settings section, workflow switches and 14 routes (6 mutating, so the gate table's floor went from 121 to 115); Save All's validation pipeline; `event_monitor`'s sync; `agent_runner`'s Jenkins task; unused decrypted credentials in `PipelineContext` [NSOT_PLAN.md P.4].
- **Step 1b, agent:** the 19 CI tools (tool list 49 to 30) and the prompt's Jenkins section [NSOT_PLAN.md P.4].
- **Step 1c, modules:** `jenkins_runner`, `check_runner`, `jenkins_shell`, `pipeline_builder`, the `Jenkinsfile` and `configure.py`'s generators deleted. Settings keys stay (keys are never deleted); `data/jenkins_checks.json` is a retired store the secret checker names until deleted [NSOT_PLAN.md P.4].
- **Step 2:** `_stage_ci_gate` is a local dangerous-command check and says so [NSOT_PLAN.md P.4].
- **Step 3:** `.github/workflows/ci.yml` installs `requirements.lock` with `--no-deps` (the host's exact set); coverage reported, never gated. Built on branch `p4-ci`, merged after green [NSOT_PLAN.md P.4; git branch -a]. Why GitHub Actions and not Jenkins: the NMAS already has an executor with history (systemd timers plus `job_health`); Actions needs no server; air-gapped installs run the suite locally [NSOT_CI.md §3].
- **Step 4:** `scripts/nmas-deploy`, versioned (it had been 25 lines of bash on the host only). It gates on the target commit before HEAD moves; exits 0 to 5; "no run" is never a pass except a docs-only change matching the workflow's own `paths-ignore`; every run is a row in `data/deploy_audit.jsonl` [NSOT_PLAN.md P.4]. Two refinements after the operator's first live run: `GET /health` reports the commit the running process loaded, and the restart is confirmed by identity (MainPID changed, `/health` answers from it, target loaded), not by time; `paths-ignore` is read from the last green commit, and a workflow change is never ignorable [NSOT_PLAN.md P.4; git 3b5c6df, 1319890].

**3. Issues encountered**

- C40: CI run 1 failed at install; the host's package set is not pip-resolvable (netmiko 4.3.0 with textfsm 1.1.2), and Ubuntu ships packages with no dependency metadata [OPEN_FINDINGS.md C40; git a2c83d6].
- C42: the operator's `--offline` control run failed a test on the host that CI passed; the host's ext4 1 ms timestamp tick [OPEN_FINDINGS.md C42].
- C43: a test errored when its file ran alone [OPEN_FINDINGS.md C43; registered in c923a26].
- C44 (the operator's): a manual `git pull` bypasses the deploy gate and systemd loads it at the next restart [OPEN_FINDINGS.md C44].
- C45 (the operator's): the suite takes about 5 minutes on the host [OPEN_FINDINGS.md C45].
- C46: a test asked the live NMAS for its map on every host run [OPEN_FINDINGS.md C46].
- C32, C33, C34, C35, C36, C37: found by running the suite from a pristine checkout for the first time (5 failed, 19 errors) [git d0d696c]. The commit does not say P.4 prompted it; it sits in P.4's window. C39 (the repository is public) and C41 were also registered in the window [git b20a5c9, aebc613].
- C30 extended: 17 scattered CI-tool mentions remain in prompts [OPEN_FINDINGS.md C30].
- No ID: "deployed" was recorded with from == to, and a 200 from `/` would pass a process that never restarted [git 3b5c6df].
- No ID: `/health`'s psutil start time read 0.66 s before systemd's start [git 1319890].
- No ID: `paths-ignore` read from the target would let a commit widen it and wave itself through [git 1319890].
- No ID: the first red commit `003a93d` got no CI run, because its message contained GitHub's skip directive [git 7be2c93].
- No ID: `--offline` tested a `git archive` with no `.git`, so it could not pass on any commit; its exit 3 on the red commit was right for the wrong reason [git 7502759].

**4. How they were resolved**

- C40: install the lock `--no-deps`; the lock regenerated on the host from Python and dpkg metadata, 54 to 64 pins [git a2c83d6]. Dropping stale pins and `openai`/`groq` decided by the operator 2026-09-27, minor [OPEN_FINDINGS.md C40].
- C42: the control fixed (backdated, simulated ext4); the kernel gap accepted by the operator and the row closed 2026-09-28 [OPEN_FINDINGS.md C42].
- C43, C46, C32, C34, C36: fixed [OPEN_FINDINGS.md]. C35 settled as a pin defect, closed by the lock (C37) [OPEN_FINDINGS.md C35, C37].
- C44: deferred by the operator's decision 2026-09-27: a deploy clone only `nmas-deploy` moves, Stage 6 [OPEN_FINDINGS.md C44].
- C45: measured; the operator approved the fixes, built in `5eef2df` (store initialised once, xdist in CI) [OPEN_FINDINGS.md C45; git 5eef2df].
- C33: deferred, each route as it is rebuilt [OPEN_FINDINGS.md C33].
- C39: deferred for the lab by the operator (Stage 9) [OPEN_FINDINGS.md C39].
- C30: deferred to Stage 8.5 [OPEN_FINDINGS.md C30].
- The unnumbered items: fixed in `3b5c6df`, `1319890` and `7502759`; the skip-directive case was used as the no-run test and a second red commit `7be2c93` made [git].
- After P.4 closed, the gate itself produced more: C106 (refuse before moving what cannot finish), C124 (a cancelled run read as the verdict; caused C44's first real bypass), C142, C170, and `--wait` [OPEN_FINDINGS.md; git 76d0f7a, 4f92b96, 995498a, bad759a, 70e0ca4].

**5. Numbers**

- Commits: 13. Rule: in `d25e3ff^..f29d402` (25 commits), those whose subject names P.4, `nmas-deploy`, `/health` or a CI run: `d25e3ff`, `ca9842a`, `721933a`, `0999659`, `a2c83d6`, `700d8bb`, `3b5c6df`, `dc7c7b0`, `1319890`, `003a93d`, `7be2c93`, `7502759`, `f29d402` [git]. The other 12 are harness and finding commits; the boundary is a judgement.
- First: `d25e3ff`, 2026-09-26 12:28:08 -0600. Last: `f29d402`, 2026-09-26 16:53:27 -0600. Elapsed 4 h 25 min [git].
- Estimate versus actual: Not recoverable: no estimate for P.4 was found.
- Findings: 6 register IDs attributable to the CI and deploy work (C40, C42 to C46), plus 5 unnumbered; 8 more registered in the window with a weaker link.
- Removed: 146 definitions gone, none still called (`d25e3ff^..HEAD`) [NSOT_PLAN.md P.4 acceptance 1].
- Suite: 3950 at P.3's end to 4020 passed, 0 failed, 0 errors at `f29d402` [git f29d402].
- Acceptance (NSOT_CI.md §7): 1 MET; 2 MET; 3 MET with operands: pending and failed exit 1 on `7be2c93`; code with no run exit 2 on `003a93d`; docs-only exit 0 (`1319890 -> 13a5011`); green deploy `13a5011 -> 5eef2df`, pid 268370 -> 361070; `--offline` red `5055fe5` exit 3, "1 failed, 4004 passed in 287.81s" [NSOT_PLAN.md P.4]. 4 NOT YET OBSERVED; 5 not applicable yet; 6 carried by Stage 7 [NSOT_PLAN.md P.4]. Not recoverable: any later observation of item 4; none was found.
- Undecided inside P.4: scheduled protocol regression (N13) and config-repo checks (R5-R10) [NSOT_PLAN.md P.4].
- Later measurement: over ~28 h, 90 push runs, median 201 s push to green; 35 deploys refused while CI ran; the operator kept the gate and added `--wait` [NSOT_CI.md "CI's cost"].

**6. Where it left the product**

Jenkins is gone, and the host moves only to a commit GitHub Actions passed, confirmed by the identity of the restarted process.

#### Sources read (P.3, P.4)

- docs/NSOT_PLAN.md: P.3 (steps 1-12, acceptance, acceptance run) and P.4 (steps, acceptance)
- docs/OPEN_FINDINGS.md: rows B2, B11-B17, C1, C23-C46, C106, C124, C142, C170, D6, D9, D10, D12
- docs/NSOT_CI.md: §0, §3-§7, "CI's cost, measured"
- docs/NSOT_FEATURE_AUDIT.md: §0, §7 (decisions 2, 3, 3b)
- docs/NSOT_WRITEUP_NOTES.md: "What P.3 cost and bought"
- CLAUDE.md
- git: `git log --format='%h %ad %s' --date=iso` for 2026-09-25 to 2026-09-27; full messages of d0d696c, a2c83d6, b20a5c9, c923a26, 7502759, eb70788, 003a93d, 7be2c93, f29d402, 1319890, 3b5c6df; `git log -S` on OPEN_FINDINGS.md for each ID's first commit; `git log -S '/configure/apply' -- app.py`; `git branch -a`

#### Could not recover (P.3, P.4)

- An estimate for P.3 or P.4: none found in the plan documents.
- B13's stage-level evidence: the rotation CLI's output was in a terminal scrollback that no longer exists [OPEN_FINDINGS.md B13].
- Whether the operator ran `nmas-credential-dedupe` on the host (B14) and deleted `data/jenkins_checks.json` (P.4): both are recorded as the operator's steps, and no record of either being done was found.
- P.4 acceptance item 4: recorded NOT YET OBSERVED; no later observation found.
- Whether P.4 prompted the pristine-checkout run behind C32-C37: the commit (`d0d696c`) does not say.
- Exact commit boundaries: both selections are rules stated above, not a recorded list.

### P.5 — Template approval, scheme 3 (D11, D2)

*Backfilled 2026-09-29.*

**1. What it was**

Template approval under scheme 2 bound an approval to the template AND to the set
of devices bound to it. So approval was all-or-nothing per platform: one device
the template could not reproduce blocked deploys to every other device on its
platform, and every device that joined the set revoked the approval for all
[OPEN_FINDINGS.md D11; NSOT_FEATURE_AUDIT.md 8c]. P.5 made an approval a claim
about the template only: its closure hash and the person who approved it.
Per-device fidelity stays where it already ran, per plan [NSOT_PLAN.md P.5].

**2. How it was implemented**

- The premise was measured before any change. `RenderArtifact.template_report`
  is computed on every plan, from the capture's own parse, and
  `blocking_reasons` already refused a device with missing, invented or
  reordered lines, whatever approval said. So a device the template could not
  reproduce was already blocked alone, and the device-set half of scheme 2
  repeated that check as a property of the inventory [git 61b98a2].
- `approval.template_fingerprint()` is the hash of the template's whole import
  closure, with no device in it. Editing the template, or any macro file it
  imports, still revokes every approval over it [git 61b98a2].
- `approve()` needs at least one bound device to round-trip, not all of them.
  It records every device's result as evidence: validated; failed, with the
  reason; or not validated, for want of a capture [git 61b98a2].
- A scheme-2 record is not honoured silently. Moving to scheme 3 is an explicit
  re-approval [NSOT_PLAN.md P.5].
- The operator's addition: the badge states what an approval covers AND what it
  does not. `approval_status()` carries `covers` and `does_not_cover`, and the
  template library draws both, with the evidence and the approver
  [NSOT_PLAN.md P.5].
- The approve route records a bound device with no capture as "not validated"
  instead of answering 400. `nsot_reapprove_templates.py` does the same, and
  records the OS user as the actor instead of the literal "operator"
  [git 61b98a2].
- The deploy plan stopped building a full artifact for every bound device on
  every plan. That work fed a fingerprint that no longer reads devices
  [NSOT_PLAN.md P.5].

**3. Issues encountered**

- **D11**: approval was all-or-nothing per platform, and its device-set half
  duplicated the per-device gate. Registered 2026-09-25 [git 863d103].
- **D2**: whether a never-reached device should bind to a template was
  undecided, because binding took its platform's deploy path offline. First
  confirmed from the code on 2026-09-23: onboarding revoked the platform's
  approval at Create, not at Verify [git b3c40cf]. Registered with the
  register's creation [git da4d479].
- **Ten tests pinned scheme 2 as correct**, and the D2 tests pinned the
  revocation [git 61b98a2].
- **The migration refuses every deploy until a person re-approves.** Observed on
  the host after deploying P.5: every deploy refused until the operator
  re-approved both templates, with all nine devices round-tripping [docs/ARCHITECTURE.md,
  "Approval is the TEMPLATE"; git 8ff6698].
- **The concept table still described scheme 2.** The Stage 7 concept
  `approval-binds-a-set` asked the screen to state something false after P.5.
  No register ID [NSOT_STAGE7_PLAN.md, concept table].

**4. How they were resolved**

- **D11**: fixed by scheme 3, as above. Closed in the register [git 61b98a2].
- **D2**: resolved by scheme 3. A pending device is still bound, but no device
  is in the fingerprint, so onboarding revokes nothing. The approve route
  records a device with no capture as not validated [OPEN_FINDINGS.md D2].
- **The scheme-2 pins**: rewritten as scheme-3 claims; the D2 pins flipped, with
  the reason [git 61b98a2].
- **The migration refusal**: kept, by design. The operator's reading: an older
  fingerprint answered a different question, so honouring it would be a gate
  that passes because nobody migrated it [CLAUDE.md]. The re-approval was the
  operator's step [git 61b98a2, Not-Done trailer].
- **The concept**: renamed to `approval-binds-the-template` [NSOT_STAGE7_PLAN.md;
  git 91c81fd].

Five negative controls, run confined, each failed its target: every device
required again; the device set back in the fingerprint; a scheme-2 record
honoured; the badge without what it does not cover; the route refusing a device
with no capture [git 61b98a2].

**5. Numbers**

- **Commits**: 2 [git 61b98a2, 2026-09-26 17:16:52; git 8ff6698, 2026-09-26
  17:26:57]. Rule: commits whose subject names P.5 or the scheme-3 migration.
  The decision trail is 3 more commits and is not counted as build: D11
  registered [git 863d103, 2026-09-25 23:08:14]; the P.5 plan section, placement
  proposed [git 303f6c6, 2026-09-26 00:02:08]; placement approved
  [git 0ca267e, 2026-09-26 00:18:42].
- **Elapsed**: from D11's registration to the build commit, about 18 hours of
  wall time [git 863d103 → 61b98a2]. Not recoverable: working time on the
  build. The build is one commit, and the previous commit, 9 minutes earlier, is
  unrelated P.4 work [git f1bcb28].
- **Scale of change**: 13 files, 485 insertions, 412 deletions [git 61b98a2].
- **Findings**: 2 register rows closed (D2, D11). Register open count after:
  34 [git 61b98a2].
- **Estimate versus actual**: none recorded for P.5.
- **Acceptance**: full suite 4038 passed, 0 failed, 0 errors, confined on 4
  workers in 24 s and plain in 60 s [git 61b98a2]. Five controls fired, as
  above. On the host, deploys refused until re-approval, then passed with all
  nine devices round-tripping [CLAUDE.md]. The re-approval commit, `be60f59`, is in the list's `config_repo` on the host,
  not in the code repository, so it is cited from CLAUDE.md and not verified here.

**6. Where it left the product**

An approval now claims only that a person approved this template text, and a
device the template cannot reproduce is blocked alone at its own plan.

### P.6 — ZTP as a third address source (Lab 8)

*Backfilled 2026-09-29.*

**1. What it was**

Zero-touch provisioning of one new device, as a third onboarding address source
beside `static` and `dhcp`. A device boots with no configuration, gets an
address the tool reserved for it, fetches its bootstrap config from the tool,
and is then reached and finished by the unchanged phase 2. It covered course
Lab 8, and it measured ZTP's states on a throwaway, `bp-ztp-a`, before Stage 7
would draw them [NSOT_PLAN.md P.6; P6_ZTP.md §0, §6].

**2. How it was implemented**

The host was measured first: Kea 2.4.1 had no `reservation-*` commands, its
config file could not be written back by Kea, and nothing served TFTP
[P6_ZTP.md §1]. Six decisions followed. Their D-numbers are local to
P6_ZTP.md, not register IDs.

- **D1**: the ZTP subnet takes its reservations from an include fragment the
  tool owns. The writer (`modules/nsot/ztp.py`) takes a set of devices and
  returns per-device outcomes. It refuses conflicts and D4 hits, tests the
  candidate with `kea-dhcp4 -t`, swaps it in by rename, reloads, restores on
  failure, and reads back from the running server [git 1b7e639].
- **D2, D5, D6**: a read-only TFTP responder in the tool
  (`modules/nsot/ztp_responder.py`), with no write path. A systemd socket
  binds port 69, so the process holds no capability. It renders per request,
  keeps no copy, and serves only a pending ZTP device, at its reserved
  address, the file option 67 names, after writing a reveal row
  [git 7416cbf; P6_ZTP.md D2, D5, D6].
- **D3**: the server address is derived from Kea's serving interface, never
  read from a setting [P6_ZTP.md D3].
- **D4**: a reservation never carries a route or a resolver, enforced as a
  check at plan time and as a job-health row [P6_ZTP.md D4].

`ztp` became a stated source in `build_plan()`, with the reservation last among
phase 1's fallible steps [git 8ae4faa]. The pending row derives ZTP stages from
Kea and the responder's audit rows [git 4095240]. Abandon removes the
reservation first [git ba2e23f].

**3. Issues encountered**

Measurements [P6_ZTP.md §8; P6_ZTP_PROBE.md]:

- **M1 (2 runs).** The image's install overlay held a saved startup config, so
  removing vrnetlab's day-0 ISO was not enough. PnP defers to any startup
  config. After an erase, qemu's network answered Gi1 first, and AutoInstall
  stopped at that first lease. Unpredicted: PnP sent Cisco a HELLO carrying
  the device's UDI.
- **M2** had no separate run; M1 and M3 answered its questions.
- **M5 (1 run).** The include is live, and a `config-set`-only reservation
  vanishes at a restart.
- **M3 (2 runs).** Run 1 measured the old launch script, through a stale bind.
  Run 2 held: Kea's reservation answered and the node asked for exactly the
  named file by TFTP. It also broadcast DNS queries for `tools.cisco.com`
  (8 sent, 0 replies).
- **M4 (3 boots).** Boot 1: the responder crashed on systemd's dual-stack
  socket, hiding a second defect (the peer matched no reservation), and
  AutoInstall gave up after about 2.5 minutes. Boot 2: the config applied, but
  SSH was refused because no RSA key was generated, and the GUI overwrote
  Verify's diagnosis. Boot 3: phase 2 promoted with a 200 while the device
  had no startup config.

Register rows:

- **C48**: `tftp_server_ip` names an address the host lacks.
- **C49**: a reservation could vanish at Kea's restart.
- **C50**: an unknown lab name resolves to rcn-lab1's paths, silently.
- **C51**: a GET with a list name created that list [git 23f3fb6].
- **C52**: a ZTP render used the weaker `password 0` form.
- **C53**: the CLI rotation never saved the device; `s1`'s NVRAM booted the
  credential B13 exposed [git d91f494].
- **C54**: job health kept a rotation row for a departed device.
- **C57**: the persist step had never run in a real onboarding
  [git dc3dec8, registered just after].

Without an ID: Kea's AppArmor profile held a root `kea-dhcp4 -t` to the file's
mode bits [P6_ZTP_PROBE.md, D1]; `RESERVED_INTERFACES` is keyed on the platform
[P6_ZTP_PROBE.md §11 Q2]; three controls first proved nothing [git 7416cbf,
8ae4faa, ba2e23f]; three observations recorded and not explained
[P6_ZTP_PROBE.md]. The operator named the class: a rule keyed on the platform
when it was really about the deployment [git 87df56c].

**4. How they were resolved**

- **M1**: the patch boots the base disk; passthrough silences Gi1; the HELLO
  became D4 [git 944876c, f7388b3].
- **M3**: the patch reports which disk it boots [git b69f8d1]. TFTP was
  decided, and D4 gained a second condition: nothing on the segment answers
  DNS [git 365a143].
- **M4**: one peer normalisation for identity and reply [git 4146a8e]; an
  `asked_not_served` stage and a responder health row [git c1471f7]; the key
  generated and the diagnosis kept [git 5ca02db]. Boot 3 was mitigated by the
  operator's hand `write memory`, then fixed for every source: phase 2 saves
  and reads back the startup config before promotion [git f94c41e].
- **C48**: deferred. The operator decided to derive the address; the work is
  in 7.4 [OPEN_FINDINGS.md C48].
- **C49**: fixed by D1, shown by M5 [git 1380b9e].
- **C50**: open. Bucket B, critical: it blocks 7.3's rotate and retire
  [OPEN_FINDINGS.md C50].
- **C51**: fixed in Stage 7.0 [git 61f74b7].
- **C52**: fixed [git 77e909a].
- **C53**: fixed, and nine of nine then carried their credential
  [git d433c5c].
- **C54**: the operator withdrew the heartbeat member, and a teardown step was
  added [git 732c3bc]. The rotation row was fixed on 2026-09-28
  [git 185a4d3].
- **C57**: closed by R1 on 2026-09-28 [git c98f2b7].
- **`RESERVED_INTERFACES`**: deferred to a permanent device; no register row
  found [P6_ZTP_PROBE.md §11 Q2].
- **P-M4f** (a promoted device refused on a second request): left open and
  placed first in the teardown [git d162c0c]. Not recoverable: whether it
  ran.

**5. Numbers**

- **Commits**: 21 by subject [git 1bdab6c, 2026-09-26 13:20:00 → git 77e909a,
  2026-09-26 22:16:18]. Rule: the subject contains "P.6". Six commits whose
  bodies tie them to P.6 make 27, ending at git 732c3bc (22:41:39). The
  selection is ambiguous.
- **Elapsed**: 8 h 56 m from plan to close, including P.4 and P.5 work until
  17:16; 4 h 50 m from scoping to close [git 21d5b1f → 77e909a].
- **Runs**: 8 [P6_ZTP.md §8; git 77e909a].
- **Findings**: 7 rows opened (C48 to C54), plus C57. Open count 34 → 39
  [git 61b98a2, f94c41e]. The count at close is not stated.
- **Suite**: 4038 → 4273 passed [git 61b98a2, 77e909a]. Only P.6 commits lie
  between.
- **Estimate**: none recorded [NSOT_PLAN.md P.6].
- **Acceptance (Lab 8)**: a configless device was leased from a reservation
  the tool wrote, fetched its config from the tool (each fetch a reveal row),
  was reached, rotated, saved and read back, recorded in NetBox, promoted, and
  rebooted into its saved config [P6_ZTP.md §8]. Teardown was clean: census
  exit 0, the reservation removed and read back, r1's route to r6 unchanged
  [P6_ZTP_PROBE.md, teardown]. The caveat: the node had to be persuaded to
  ask. Lab 9 was not demonstrated within P.6 [P6_ZTP.md §8].

**6. Where it left the product**

The tool can reserve an address, serve a bootstrap config and onboard a
configless device end to end, and every onboarding now saves the device before
promotion.

#### Sources read (P.5, P.6)

- docs/NSOT_PLAN.md: P.5 and P.6 sections.
- docs/P6_ZTP.md: all, including §8's ledger.
- docs/P6_ZTP_PROBE.md: predictions and observations for M1, D1, M5, M3 and M4,
  the teardown result, §9, §10 and §11 Q2.
- docs/OPEN_FINDINGS.md: rows D2, D11, C48 to C54, C57.
- docs/NSOT_FEATURE_AUDIT.md §8c.
- docs/NSOT_STAGE7_PLAN.md: concept table, 7.4 and 7.6 rows, R2.
- docs/NSOT_WRITEUP_NOTES.md and docs/WRITEUP.md: searched; no P.5 or P.6
  content.
- CLAUDE.md.
- git: log over 2026-09-26 12:00 to 2026-09-28 03:00; bodies of 61b98a2,
  8ff6698, 1b7e639, 7416cbf, 8ae4faa, 4095240, ba2e23f, 23f3fb6, 4146a8e,
  c1471f7, 87df56c, f94c41e, d91f494, d433c5c, d162c0c and 77e909a; `-S`
  searches for register-row origins.

#### Could not recover (P.5, P.6)

- Working time on P.5's build: it is one commit, with unrelated work
  immediately before it.
- The host's re-approval commit `be60f59`: a `config_repo` commit on the host,
  cited from CLAUDE.md, not verified here.
- Whether P-M4f (a promoted device refused on a second request) was run, and
  its result.
- The register's open count at P.6's close: no commit states it.
- Whether the documents' 2026-09-27 dates are UTC by convention. They are
  consistent with UTC, but no convention is recorded.
- Any time or effort estimate for P.5 or P.6: none was found.

### P.9 — The monitoring profile, steps (a) to (c)

*Written 2026-10-01, when step (c) closed. Steps (a) and (b) closed on 2026-09-30 without an
entry; theirs is reconstructed from the plan, the register and git, and says where that ran
out. Step (d) is open.*

**1. What it was**

Every device, new and existing, carries what its integrations need (SNMP, syslog, NTP,
telemetry, LLDP), from ONE owner: a committed profile per network, derived from the connectors
the network uses. It came from r6 being called "unreachable" by an SNMP alert when its
configuration simply had no SNMP [NSOT_PLAN.md P.9; MONITORING_PROFILE.md §1].

**2. How it was implemented**

- **(a) The model** [git 38c64ef]: `profiles/monitoring.yml`, data in the parsers' `host_vars`
  shape; `profile.effective()` is the one merge (the device's own value wins, an empty value
  never overrides, an exclusion carries its reason), called by every render of intent; the
  deploy plan attributes `from_profile` lines apart.
- **(b) Existing devices** [git 39e49d2, 1954ce7]: PROPOSE (derived from the connectors, the
  fleet the cross-check, confirmed by hash and committed as the person) and APPLY (the deploy
  scoped to the profile's lines). Connectors got a home in Settings [git 3ffb4ac].
- **(c) New devices** [git bf13c4e and the adopt commit]: a device being onboarded or adopted
  has no full intent, so the program is computed from its CAPTURE
  (`profile_apply.for_capture`: its own parse rendered alone and with the profile). Onboarding's
  Verify became a preview and a confirm (the operator's decision 1): the preview reads the
  pending device and draws the RW removal and the profile program, masked, with a fingerprint;
  phase 2 recomputes it and sends nothing if it moved, then sends the profile after the RW
  removal and before the save, and reads it back. Adopt does the same from the capture its
  preview reads with the supplied credential.

**3. Issues it found** (register IDs)

- During (b) and its host run: C253 (LLDP and CDP read from a key no parser writes), C254
  (what an absent `cdp run`/`lldp run` means, unmeasured), C255 (SNMP never proposed: per-device
  fields compared), C256 (the topology renderer held outside the repository), C257 (host steps
  with no kind), C258 (connector settings file-only), C259 (Prometheus targets regenerated on
  inventory writes only), C260 (the Overview hid golden-versus-intent), C261 (profile screens
  misdescribing changes), C262 (r6's `cdp run`), and after staged run 8 C269 (r1 to r4 holding
  `cdp run` in their own intent) [OPEN_FINDINGS.md].
- During (c): a `to_send` row carried the community unmasked (caught by its own test before
  commit), and a measurement corrected an assumption: an unmodelled line counts as `unmodeled`,
  never as a render gap, so it is named and does not block.
- Outside its scope, found by its first apply on the host: C278 and C280, the publication gate
  holding four pushes for one more copy of an acknowledged community (r6 gained the fleet's
  community through the profile).

**4. How each was resolved**

C253, C255, C257 to C261 fixed the day they were found; C254 measured (staged runs) and
recorded per platform; C256 closed on measurement; C262 removed through Mode B on IOS-XE after
staged run 8; C269 scheduled as the operator's; C278 and C280 fixed [OPEN_FINDINGS.md].

**5. Numbers**

Commits (rule: subjects naming P.9, the profile or its findings, `git log --since=2026-09-30`):
13: twelve from 2f3a535 (2026-09-30 12:13, the design) to bf13c4e (2026-10-01 00:27), and the
adopt commit after it. Elapsed
about 13 hours, interleaved with the update button's runs, C270 to C280 and C271/C272. Findings
recorded: 11 in (a) and (b) (C253 to C262, C269), 2 outside its scope (C278, C280), none new
in (c). **Estimate versus actual: no forecast was made for P.9**, none in the plan, the profile
design or the register, so there is nothing to check; recorded so the next profile-sized item
gets one, from a finished stage of the same kind.

**6. Where it left the product**

A new device is monitored at promotion, through onboarding or adopt; an existing one by Apply
from its row. Not built: (d), the batch Apply from the fleet coverage view, and the profile's
IP SLA policy. SNMPv3 is the profile's next SNMP change (Stage 9).

*Not recoverable:* the minute-level split of (a) and (b)'s time between the profile and the
work interleaved with it on 2026-09-30.

**Step (d), in progress (added 2026-10-01, overnight, while the detail is in hand; the entry
closes with (d4)).** (d1) Monitoring > Coverage in v2 [git 2986b5c]. (d2) the batch Apply as a
v2 preview showing the rollout order (reorderable), one confirm, and a batch run as a job that
shows each device's step as it goes [git a6753de], its confirm clicked in a real browser
[git 460fe67]; building it made the deploy plan and apply one function each
(`routes.deploy.plan_devices`, `apply_batch`), called by the old routes and the job alike.
(d3) a device's Monitoring tab opens with what it is monitored by, with Apply where the profile
supplies a gap [git 3f27cb4]. Issues found: none new in (d2) or (d3); C290 (a running IP SLA
operation cannot be edited in place) was designed and built the same night as (d4)'s
prerequisite [git 1215d3e], its delete refused until staged run 9 measures it. Commits: 4 from
03:42 to 03:51 local (UTC-6) on 2026-10-01. Not recoverable: when (d2)'s build began (it
was written in a session summarised before its first commit, after C290's at 03:21). (d4), the profile's IP SLA policy, waits on staged run 9.

### P.9 — The monitoring profile, step (d): the fleet's Apply and the IP SLA policy

*Backfilled 2026-10-16 from git, the register and the plan. (d4)'s add path closed on
2026-10-01 at 7be9e90 and no entry was written then; the paragraph above stopped at (d3). The
change path (C290) is still open, and P.9's remainder is after cutover (the operator's decision
D3, 2026-10-15, docs/PHASE7_BURNDOWN.md section 1a).*

1. **What it was.** (d1) to (d3) are described above. (d4) is the profile's IP SLA policy. The
   operator split adding from changing (2026-10-01): a NEW probe is a new operation, merge-only,
   so it does not wait on staged run 9; changing a running probe is C290's re-create and still
   does [git 7be9e90].
2. **How it was implemented.**
   - `modules/nsot/ip_sla_policy.py` suggests probes from the profile's `ip_sla` policy. It has
     three forms: peers (from the adjacencies committed intent implies, one probe per shared
     network), the gateway (from the global static default), or none.
   - Each probe runs every 60 s by default. One probe every 10 s had cost s3 about 12% of its
     CPU.
   - A switch's path to a router is placed on the router. A path an existing probe already
     measures is skipped.
   - Each suggestion carries its expected CPU cost: measured on vIOS, "not measured" on IOS-XE.
   - The ticked suggestions are one intent commit (`Source: ip-sla`, as the person).
   - A deploy scope, `ip_sla`, sends only IP SLA lines and names the rest of intent as held back.
   - v2 drew it as Monitoring › IP SLA, linked from Coverage for the devices that run no probe
     [git 7be9e90].
3. **Issues encountered.** C297: a scoped plan never drew what its IP SLA re-create replaces. It
   was found in the function being edited. C290's re-create was (d4)'s prerequisite (a running
   operation cannot be edited in place). It was built the same night with its delete refused
   until measured [OPEN_FINDINGS C290, C297].
4. **How they were resolved.** C297 was fixed in the same commit, with a control that fails it
   alone. C290 stays open: staged run 9 measures the delete on s1 and r2, and the row closes
   when s3's golden reads `frequency 60`. C269 (`cdp run` in r1 to r4's own intent) stays the
   operator's two steps [OPEN_FINDINGS C269, C290].
5. **Numbers.**
   - Commits (rule: subjects naming "P.9 (d"): five, 2986b5c (01:50 local, UTC−6, 2026-10-01)
     to 7be9e90 (10:31). One of the five is the writeup's own (3e2973f). With 1215d3e (C290,
     03:21) and 460fe67 (the batch confirm clicked in a real browser, 03:46), which the paragraph
     above cites, the total is seven [git].
   - Tests, counted as `def test` functions in each file at the commit named:
     `tests/test_coverage_page.py` 10 at 2986b5c; `tests/test_profile_apply_v2.py` 28 at
     3f27cb4; `tests/test_ip_sla_policy.py` 32 at 7be9e90, one of them parametrised three ways,
     which is the commit's "34". (d4) had eleven controls, each failing only its aimed tests
     [git 7be9e90's message].
   - Findings: C297, found and fixed. None new in (d1) to (d3).
   - **Estimate versus actual:** no forecast was made for (d), so nothing is checked.
6. **Where it left the product.** A new IP SLA probe can be suggested, committed and sent from
   v2, and nothing is sent to a device that its preview did not draw. Changing a running probe is
   refused by name until staged run 9. The IP SLA page itself is to be replaced by the monitoring
   templates (P.12, C322; CUTOVER's redesign routes), and P.12 is also after cutover (D3).

### P.11 — Topology: a page of its own, NetworkX for analysis, the app for drawing

*Backfilled 2026-10-16 from git, the register, docs/TESTING.md and CUTOVER. Steps 1 and 2 closed
on 2026-10-10, each walked on the host, and no entry was written then. The operator's reviews
of the page ran to 2026-10-12. C882, from the operator's walk W1, was fixed on 2026-10-15. The
page's own walk is in W2. Time travel and the wall (board C) are not built: they are after
cutover (D3).*

1. **What it was.** The operator's requirement (2026-09-30): Topology is its own destination
   under OBSERVE.
   - NetworkX computes the graph on the server, and the app draws it natively.
   - The population is the inventory.
   - The topology service and today's Topology tab retire, so the graph has one owner.
   - The research (b217f12), the brief and the mockups (2e6c2ca) came first. The boards were
     approved on 2026-10-04 (UTC−6; ed57263) [NSOT_PLAN.md P.11; NSOT_TOPOLOGY_BRIEF.md].
2. **How it was implemented.**
   - **Step 1, the reader** [git 629c7a8]: `topology-graph`, every 60 s, builds one graph per
     layer per network.
     - The physical layer is the union of both ends' LLDP reports. A one-sided link is
       classified, never dropped.
     - OSPF, OSPFv3 and BGP come through the Neighbours tab's comparison.
     - The analyses: islands with why, articulation points and bridges (each naming what it
       cuts off), and betweenness. They took 1.1 s per layer at 900 devices and 1,355 links on
       the laptop.
     - It announces only on a change.
     - NetworkX joined the lock first [git f829171], after the operator answered the licence
       question (stop 3).
   - **Step 2, the page** [git b79e335]: `/v2/topology` is drawn on the server from the
     reader's stored value, never read per request. A person can mark an island expected, and
     the declaration is recorded (`modules/topology_expected.py`).
   - **After the operator's reviews:**
     - The page was rebuilt to boards TopoDesktop and TopoPhone (C649, C658).
     - RIP and RIPng come from a reader that asks only the devices whose intent configures them
       (C662).
     - Path… reads `show ip cef` hop by hop through the reads engine, as a job (C693, C694).
     - A shared layout is saved for everyone and recorded (C661). It is placed by a grid-variant
       spring layout (C670) and has a snap to grid (C691).
     - A drag is never redrawn under the pointer (C882, through a shared `static/js/nmas_drag.js`).
3. **Issues encountered** (twenty, all raised against the reader or the page):
   - C648: the first host run drew an empty BGP layer and every non-participant as an island.
   - C649: the page was built from the boards' written description and did not match them.
     That registered C650: nothing compared a built screen with its board.
   - C653: Mercury's host was drawn as a path between devices.
   - C654 and C655: the map was too busy and could not be arranged.
   - C656: a refused write still declared a change, and a result was wiped by its own page.
   - C658: still not the boards, with the differences recorded as "deviations" instead of
     fixed.
   - C659: a link was drawn across r5's icon.
   - C661: no arranging by people, and enforced bands.
   - C662: no RIP or RIPng.
   - C669: the page failed whole on the host ("KeyError: 0"), because the v2 layout store had
     taken today's page's file name.
   - C670: the spring layout took 32.8 s at 900 devices.
   - C671: LLDP is lost on s1's and s2's Gi0/2, an observation.
   - C687 and C688: two tooltips at once, and a held update's note outside its region.
   - C691: no snap to grid.
   - C693 and C694: Path… lit every equal-cost cabling path, not the path packets take, and
     could not reach r5.
   - C882: a drag jumped and saved a place the pointer never held.
   [OPEN_FINDINGS]
4. **How they were resolved.**
   - Fifteen were fixed and closed [OPEN_FINDINGS, Closed].
   - C691 is built but stays open until a drag with the switch on is walked on the host (W2).
   - C654 and C655 were built (a597479, b8f3f0f) and then **withdrawn by the operator** on
     seeing the result ("go back to the originally approved topology"). The page went back to
     board v34, and C656's rule was kept.
   - C671 stays a LAB observation. Its cause would be measured by changing a port, which is the
     operator's.
   - C650 became the fidelity records (`tests/test_board_fidelity.py`, docs/fidelity/), and
     stays open while signed-off screens remain unchecked.
5. **Numbers.**
   - Commits (rule: subjects naming P.11, Topology, or one of the findings above, from f829171
     at 11:33 local, UTC−6, on 2026-10-10 to 08e5382 at 01:15 on 2026-10-12, excluding 7.8's
     removal commits): 23. Steps 1 and 2 themselves are seven of them, 11:33 to 13:38 on
     2026-10-10, about 2 h. C882's fix (a45d899, 2026-10-15) is the 24th [git].
   - **Not recoverable:** the hours. The 23 commits interleave with Logs, DHCP and the 7.8
     removals.
   - Tests (`def test` functions):
     - at step 2's close (768bb5b): `tests/test_topology_graph.py` 23, `tests/test_topology_v2.py`
       12 (14 cases), `tests/test_topology_expected.py` 4;
     - at C882 (a45d899): 45 and 52;
     - `tests/test_rip_reader.py` 11.
   - Measured: the physical layer's 11 device pairs are exactly the lab's cabling. The layout at
     900 devices went from 32.8 s to 2.47 s (C670) [OPEN_FINDINGS C670; git 629c7a8].
   - **Estimate versus actual.** Section 11 of the plan (2026-10-02) put Topology among the
     "read-only screens over stored sources", forecast at 4 to 8 commits a screen.
     - Steps 1 and 2 took 7 commits, inside that forecast.
     - Matching the boards and the operator's requests took 16 more, about three times the upper
       end.
     - The forecast's kind was wrong for what Topology became: expected islands, a shared layout
       and a hop-by-hop trace that reads devices are writes and device reads.
6. **Where it left the product.** The fleet map is one reader and one page under OBSERVE. The
   topology service and today's Topology tab were removed (7.8, 2026-10-12), and Neighbours
   reads RIP through Topology's adjacency code (C735). The page is walked in W2.

**Added 2026-10-17: the page's walk.** The operator walked it in W2, steps 12 to 16, from about
22:36Z to 22:41Z on 2026-10-16 [CUTOVER row 70]:
- the map was drawn at desktop and phone width;
- the path trace from r1 to r3 was delivered;
- with Snap to grid on, rapid re-grabs landed on the grid, one layout row per drop and no jump.
  So C882's fix held, and C691 closed [OPEN_FINDINGS C691].

CUTOVER row 70 is closed. The walk found three C rows, each kept for after cutover:
- C1033: a trace held r1 for 53 s or more, and a second Trace press was refused by that hold
  instead of being told one was running;
- C1034: the Path… popover runs off the right edge;
- C1035: "Apart on purpose (1)" has nothing under it.

Point 4's "C691 … stays open until … W2" is resolved by that walk. Steps 1 and 2 are done. Board
C (time travel and the wall) is after cutover (D3), so P.11 is not closed.

### P.15 — Several people at once (open): the decided fixes

*Written 2026-10-02, when the last of the fixes the operator ordered closed (R5's per-device
receipts). P.15 stays open: the audit's other rows are scheduled by risk, and its multi-worker
half lands with 9.S.*

**1. What it was**

Every write path made safe against another person, another tab and, after 9.S, another
worker process. A read-only audit (CONCURRENCY_AUDIT.md, each finding checked by a second
reader) ranked the write paths; the operator ordered the high and medium ones that affect
today's single-process install fixed first: R1, R24, R25 (the list repository), R4 (the
approval queue), then R5, R13, R19, R20, R28, and R2 [NSOT_PLAN.md P.15; CONCURRENCY_AUDIT.md
section 1].

**2. How it was implemented**

- **The repository** (R1, R24, R25) [git a5e7a2f]: one `flock` across processes from the first
  write to the last tag; staging and commit refused outside it; a commit names its paths; a
  save compares HEAD; retire's undo puts back only its own paths.
- **The approval queue** (R4) [git 723e758]: one lock across processes, an atomic replace, an
  unreadable queue refusing every write, reads that write nothing.
- **R20** as register C326 [git acb0f49]: an approved revert closes as approved.
- **R2** [git c3a21a6]: the intent editor's save carries the blob the person opened and is
  refused under the repository lock, naming who moved it, when intent moved since.
- **R5** [git 5bb86cb and the per-device receipts commit]: Update, `nmas-deploy` and every
  restart refuse while a device is held; the two restart routes removed; an operation whose
  process ended is kept and drawn on Needs attention; each device's receipt row written as it
  finishes, commit pending, and completed after the batch's commit, drawn PENDING by every
  reader.
- **R13** [git a682b4b]: the template approvals record locked, refusing when unreadable, the
  gate counting what is committed.
- **R19** [git 43aa91c]: drift state locked and never emptied by an unreadable read; one drift
  run per list across processes.
- **R28** [git 2d029a5]: one run per reader at a time, and never an older value stored over a
  newer one.

Each has a test that runs the collision for real where it can (a second process, a child that
holds devices and dies), and every check was shown able to fail.

**3. Issues it found** (register IDs)

C345 (the approvals record's damaged copy and a write's temp file inside the repository, where
seeding staged them), found building R13 [OPEN_FINDINGS.md]. Caught by the fixes' own tests
before commit, never registered: R13's lock first placed inside `templates/`, and R19's run
lock resolved through the active list (which created a list) and then by a relative path
(which wrote into the checkout).

**4. How each was resolved**

C345 fixed with a test that seeding never stages either file [git 8f84711]. The two caught
before commit were moved: the approvals lock beside the repository, the drift run lock under
`DATA_DIR/drift_runs/<list>.lock`.

**5. Numbers**

Commits (rule: subjects naming P.15, a CONCURRENCY_AUDIT row or C326, since the audit's commit
b217f12 at 2026-10-01 23:10 UTC-6): 10, the audit and nine fixes, the last being the per-device
receipts. The fixes run from acb0f49 (2026-10-02 11:52 UTC-6) to that commit. Findings recorded:
1 (C345). **Estimate versus actual: no forecast was made** (none in the plan, the audit or the
register); recorded so the remaining rows get one, made from this finished batch: ten rows in
about one working day, interleaved with the sidebar badge and the sign-offs.

**6. Where it left the product**

In one process, two people or two tabs can no longer erase each other's intent, approvals,
drift state or reader values, or commit over each other; nothing restarts the app under a
running operation; and an operation cut off by a process exit leaves a receipt for each
device it finished and a Needs attention row for the rest. Not built: the per-device progress
step under `deploy_max_workers > 1`, the audit's other rows, and everything that needs more
than one worker (9.S).

*Not recoverable:* when each fix's build began; the commit times bound only its end.

### P.15 — Several people at once (open): the second batch, across processes

*Written 2026-10-04, when the batch's last commit (ede1557) passed CI (#388). P.15 stays
open.*

**1. What it was**

The away queue's item 3 (the operator, 2026-10-04): the audit's remaining rows that need no
screen, highest risk first, each with its control. They were R6 (the manifest), R3 (the list
registry), R11 (the SSH session budget), R12 (an approval covers what was validated), R14
(templates and bindings written whole), R15 (hash-checked writers under the repository lock)
and R16 (a confirm carries its hash) [CONCURRENCY_AUDIT.md section 1].

**2. How it was implemented**

- **R6, R3** [git c420bcd]: the manifest is written under the repository's cross-process lock
  (`manifest.lock`, `load_for_write`), atomically, its temporary file beside the repository.
  The list registry's four writers hold one `PathLock` and replace the file atomically. R3's
  per-session half is a decision (below).
- **R11** [git aceb188]: the per-device SSH session budget is held in `flock`ed slot files, so
  it holds across processes. A refusal names each holder and its pid.
- **R12, R14** [git d50085b]: an approval fingerprints the template before validation and
  refuses, naming both fingerprints, if it moved before the record is written. Templates and
  bindings are written atomically, and unreadable bindings refuse (409) instead of reading as
  empty.
- **R15, R16** [git ede1557]: bulk intent, the profile proposal and IP SLA policy each run
  compare-then-write under the repository lock. `apply_batch` and the restore's `run_targets`
  refuse a confirm with no command hash, rather than skipping the comparison.

Each fix has a test that runs the collision for real where it can: a second process holding
the lock or the slot, or a template moved between validation and record. Every check was shown
able to fail.

**3. Issues it found** (register IDs)

- C431: `test_scale`'s 50 ms bound refused one gate under the three-shard load.
- Not registered, recorded in the audit: R16's compare happens before the device hold. Measured
  narrower than the audit stated, because the pipeline's fresh capture catches a device that
  moved.

**4. How each was resolved**

- C431 is open (bucket C), with its measurement named.
- R16's ordering is recorded and not restructured.
- **Three halves are the operator's decisions, written with a recommendation each** in
  CONCURRENCY_AUDIT.md:
  - R3's per-session active list: option A, per session, is recommended. It is decided with P.8
    (NSOT_P8_DESIGN, section 5).
  - R12's client half.
  - R14's client half.

**5. Numbers**

- **Commits:** 4, from c420bcd (2026-10-03 21:19 UTC-6) to ede1557 (2026-10-04 01:10 UTC-6),
  interleaved with C406, the canvas boards and the topology brief.
- **Diff:** 33 files, +1,187 −204 [git show --stat].
- **Findings recorded:** 1 (C431).
- **Estimate against actual.** The first batch's forecast, made from that finished batch, was
  "ten rows in about one working day". This batch was seven rows (R3 half done) in four commits,
  inside one evening's session, shared with other work. The forecast held, with time to spare.
  This was the same kind of work (a cross-process guard on one store, each with its collision
  test), so the forecast stands for the audit's remaining medium rows: R17, R18, R21 to R23,
  R26, R27 and R38 to R41.

**6. Where it left the product**

Across worker processes, the manifest, the list registry, the SSH session budget, template
approvals and the hash-checked writers no longer lose or interleave writes, and no apply runs
without the hash its preview showed. Not built: R3's per-session half, the two client halves,
the remaining medium rows, and 9.S's multi-worker install itself.

*Not recoverable:* when each fix's build began; the commit times bound only its end.

### P.15 — Several people at once (open): the third batch, the remaining medium rows

*Written 2026-10-04, when the batch's last row (R26's code half, 4aa81be) was pushed. CI was
still running then: each push cancelled the run before it (#393 to #399), so the batch is
verified by its last run (#400), recorded in the next entry. P.15 stays open.*

**1. What it was**

The operator's order of 2026-10-04: "continue P.15's remaining medium rows", and take the
recommendations for R12's and R14's client halves unless either changes a screen. The rows
were R12 and R14 (client halves), R17, R18, R21, R22, R23, R26, R27, R38, R39, R40 and R41,
plus R30 (low), which the batch's first gate found live.

**2. How it was implemented**

One commit per row, each gated, each with a test that runs the collision for real where it can
(two processes, a held device, a held lock), and every check shown able to fail:
- **The template editor** sends what it opened and what it showed (R14, R12) [git e423eda].
- **Keys are created once** across processes (R30) [git e423eda].
- **Settings forms send only changed fields**, refused when moved (R17) [git effb66d].
- **The publication record** is locked; an unreadable one says so; one publisher pushes the
  HEAD it reads (R18) [git 72be597].
- **The Kea ZTP fragment** is locked from read to read-back (R22) [git 07da602].
- **A list is never deleted** under a running operation (R38) [git 23c2e8b].
- **Onboarding's Create and Abandon** hold the device (R23) [git b6f10bf].
- **The publication acknowledgement** covers only the values it showed (R41) [git d3d31b5].
- **One NetBox writer per list** (R21) [git b1f6914].
- **router.db and the lab sync** are written by one process at a time, with a host step
  (R40) [git b8f872c].
- **One hold key per list**, and a probe never refuses an acquire (R26) [git 4aa81be].

**3. Issues it found**

- **R30, found by the gate itself.** R3's three-process test, on a fresh store, had one child
  read a half-written `key.key`. Two processes that both find no key each write their own,
  and whatever the first encrypted is lost.
- **R17's change exposed two defects.** The NetBox write switch, sent alone, was dropped by a
  branch waiting for the URL. The modal never read the general block's answer, so a refusal
  there would have been silent.
- **R40's measurement found the sync already serialised on the host**, by a wrapper outside
  the repository. Its "skipping" exits 0, and the persist then fails closed at its next
  stage.
- **R26's control reproduced the audit's words exactly:** 15 of 300 acquires refused as "?
  by unknown, held for 497538 h".
- **Two gates refused on tests:** a session-key test matched a code comment as a substring,
  and the wizard tests stubbed the plan with no hostname.

**4. How each was resolved**

- R30 is fixed in its own commit's batch: one helper links a whole key into place.
- R17's two defects are fixed in R17's commit.
- The substring test was rewritten to parse.
- R27 (the holder strip, a new element) waits for a mockup. Its broadcast half waits for
  C435, found surveying its subscribers: Coverage re-ticks every row on `goldens`, so a
  broadcast on every write would reset a person's selection.
- R39 is a decision, with removing the terminal now recommended.
- R26's lease and release is a decision, with a lease on v2's refusal card recommended.
- R23's binding to its dry run waits for v2's onboarding screen.

**5. Numbers**

- **Commits:** 10, from e423eda (2026-10-04 11:56 UTC-6) to 4aa81be (12:56 UTC-6).
- **Size:** 73 files, +2,461 −303 [git show --stat].
- **Rows:** 12 fixed or half-fixed, with R30 among them.
- **Gate refusals:** 3 (R30's race, the substring test, the stubbed tests), each fixed
  forward before the commit.
- **Estimate against actual.** The second batch's forecast (from the first: "ten rows in
  about one working day") said these rows would take about a day. They took about an hour
  and a half from the operator's decisions to the last push, beside host-step updates and the
  operator's 14.11 to 14.14 reports. The forecast held, faster again. The kind is the same (a
  cross-process guard on one store), so its multiplier now overstates by about five times.
  The low rows (R31 to R37) are the same kind, and a forecast for them should start from this
  batch's pace, not the first.

**6. Where it left the product**

Every medium-risk write path in the audit now holds across processes, refuses by name, and
never reads an unreadable store as empty. The exceptions:
- the holder strip (R27), waiting for a mockup;
- the terminal (R39), a decision;
- a lease (R26), a decision;
- the multi-worker half (9.S).

*Not recoverable:* when each fix's build began. Several were drafted while the previous gate
ran, so the commit times bound only their ends.

### Side campaign note — the history store (C406), built; its host steps the operator's

*Written 2026-10-04 at the build (87a2343, CI #384). Not closed: the history datasource is set
by the operator's host step 14.14, and its first real long range follows that.* Measured first:
Thanos Query answered the same queries as Prometheus (one difference of 2.13e-16, summation
order). Built: a panel range longer than `metrics_live_retention_days` reads the datasource
`grafana_history_datasource_uid` names, with a wide step, and says "from the history store";
unset, such a range is refused naming the setting, never trimmed. Host steps written in full:
14.12 (Loki to 90 days), 14.13 (Thanos query auto-downsampling), 14.14 (the history datasource,
its uid read from the app's store, shown and confirmed). Numbers: one commit, 14 files, +389 −22,
one new test file (`tests/test_history_store.py`). No forecast was made; none is checked.

### P.7 and P.8

Decided on 2026-09-28, not built: P.7 (alert rules generated and tested, its own item before 8.6) and P.8 (per-list settings: two lists are two networks) [NSOT_PLAN.md P.7, P.8]. Entries are written when they close.

### P.21 — Credential expiry and health

*Written at close, 2026-10-03 (overnight), except the declared Grafana expiry's field, which waits on the operator's decision.*

1. **What it was.** No code read any credential's expiry or age against a threshold, and Grafana's probe counted a refused token as up (C354). The operator signed off a design: exposed expiries warned 30 and 7 days ahead, ages over 180 days warned, Grafana's expiry declared when its token is entered, a refusal a danger row at once, anything beyond a year listed with no row [NSOT_PLAN.md P.21].
2. **How it was implemented.** One reader, `credential-health`, hourly, metadata only: NetBox's token by the suffix NetBox shows, Proxmox's token record, the TLS handshake of the verified HTTPS service, Grafana's declared expiry, each device's last rotation, each SNMP community's `last_rotated`. Its value feeds a Needs attention source. Refusal is the integrations reader's: the shared request helper reads 401 and 403 as `refused`, and Grafana and Loki ask endpoints that need their credential.
3. **Issues encountered.** The declared Grafana expiry is a Settings field, and Settings has no v2 page, while the same night's rule forbids new capability on a v1 page; and a device's last SAVE is not its last rotation, which the age reader had to tell apart (C362's states made that possible).
4. **How they were resolved.** The setting exists, is documented as waiting on its screen, and is honoured when set; until then Grafana's token is listed as "no expiry declared" and a refusal still raises a danger row within a minute. The age reader counts only rotation rows.
5. **Numbers.** One commit [git: this commit]. 24 tests in `tests/test_credential_health.py` and 5 more in `tests/test_integration_health.py`; nine controls, each failing its aimed tests. Findings closed: C354. **Estimate versus actual:** no forecast was made; the reader pattern (the fifteenth) made it about half a device card's time.
6. **Where it left the product.** An expiring, expired, refused or old credential is in front of a person with where to renew it and where to put it, before it breaks a connection; 7.6's Credentials page draws its list from the same stored value.
7. **Its first real run (2026-10-03, the operator) found three reader defects and one wrong level, all passed by the suite.** NetBox 4.6 lists a v2 token by its key, never by any part of its secret, so the suffix match found nothing (C378). The pinned `cryptography` 41.0.7, on the host and in CI, has no `not_valid_after_utc` (C379). Proxmox's PVEAuditor token cannot read its own record, and it is not widened; its expiry is now declared, as Grafana's is (C380). An unread expiry was drawn as a Warning (C381). Every one passed because its test was built on a shape typed from memory. The tests were rebuilt on real captures (NetBox's list, Proxmox's 403, and a real TLS handshake in CI's venv), each failing as the host did before its fix. The two declared-expiry fields are on today's Settings as the first recorded exceptions to the no-new-v1 rule.

### Coverage's not-reporting reader (the first of Coverage's three steps)

*Written at close, 2026-10-03 (overnight). The grid and the combined deploy are separate steps.*

1. **What it was.** Coverage said only whether a template was CONFIGURED. Artboard A (signed off 2026-10-02) adds a fourth state: configured, but its data not arriving. The cell says for how long and links to where the cause is found, never to a redeploy [NSOT_GUI_BRIEF.md 14.3; NSOT_STAGE7_PLAN.md, the Coverage redraw].
2. **How it was implemented.** First the read-only measurement on the host. The SNMP jobs are per platform, and every target came from a generated file named in its `__meta_filepath`. Telemetry is labelled `source`. The device's name in a syslog line follows IOS's sequence number. The installed heartbeat rules hold a measured window for every device. Then one reader, `coverage-reporting`, every 60 s, one query per source for the fleet. It stores ARRIVALS only, and `monitoring_coverage` judges each configured cell from them. A failing or stale reader makes a cell unjudged, never "not reporting".
3. **Issues encountered.** The first two regular expressions for the device's name were wrong: they assumed the name followed the sequence number. A flat window of twice the heartbeat period would have flagged s3, which beats about 7 times an hour. One control passed, because in today's lines rsyslog's hostname field equals the device's name.
4. **How they were resolved.** The expression was measured against the anchored per-device query, and it agreed on every count over 24 h. The heartbeat is judged by each device's own alert window, so Coverage and the alert agree. The test gained C13's measured shape (an address in rsyslog's field), and the control then failed.
5. **Numbers.** One commit [git: this commit]. 23 tests in `tests/test_coverage_reporting.py`, on a real capture from the host; nine controls, each failing its aimed tests. Findings: C376 recorded (Loki's series limit at fleet scale). **Estimate versus actual:** no forecast was made; a reader of the 7.2 kind.
6. **Where it left the product.** Today's Coverage table shows a configured template whose data stopped as its own state, with its age and the tab to look at. The redrawn grid draws the same verdicts as icons.

### Coverage's grid and selection (the second of Coverage's three steps)

*Written at close, 2026-10-03 (overnight), and extended the same night by NTP and LLDP's columns. The combined deploy is the third step.*

1. **What it was.** Artboard A's grid: icons only, with the why on hover. Selection only through the row boxes, and a bar naming what is ticked, with Deploy missing templates and Clear [NSOT_GUI_BRIEF.md 14.3].
2. **How it was implemented.** The table was redrawn from `fleet()`'s states, with no new server state. The selection is an Alpine component in the CSP build, beside the batch Apply's, with its words a pure function. The ticked row is highlighted by the stylesheet's `:has`, with no script. Deploy missing templates opens the profile's batch preview until the combined deploy replaces it.
3. **Issues encountered.** The board draws IP SLA's ring as plain. The operator's decision of the same day says IP SLA is reached from its cells until it folds into the profile. The test fixture that installs the reader replaced the lab's settings, not wrapped them, and that turned a gap into "not used".
4. **How they were resolved.** IP SLA's ring is the link, its words on hover; this is named for the operator's review. The fixture wraps whatever is installed.
5. **Numbers.** One commit [git: this commit]. 7 tests in `tests/test_coverage_grid.py` (one in a real browser), and the old table's tests moved to the grid; six controls, each failing its aimed tests. Screenshots taken in light and dark.
6. **Where it left the product.** Coverage reads like the signed board: the answer first, one icon per cell across its seven templates, and a selection that says what a deploy would send to whom.
7. **NTP and LLDP (the second commit).** Their columns are the grid's alone, never Needs attention rows. An absent `lldp run` is LLDP off only where the platform's default is measured off (platform_defaults.json). On IOS-XE it is not measured, so r6's real golden reads unknown, never "not configured". Whether NTP synchronises and whether LLDP finds neighbours is not read yet, and the cells say so. A first draft let the reader's absence call them unknown; a test caught it. 5 more tests, five controls.
8. **The host's shape (C377, the operator on 87e86c7).** Ticking a box did nothing on the host. The served script and the CSP were the tested ones; the data was not. Every device there had nothing the profile could send, so all nine boxes were drawn disabled, against the signed "no box on a fully covered device". The real-browser test had always run on a fixture with one deployable device. It now runs on the host's shape too. It failed as the host did before the fix, and no box is drawn where nothing can be deployed.

### History as one timeline (C369; board D)

*Written at close, 2026-10-03.*

1. **What it was.** The sidebar's History read git commits only, and a device's History tab read every per-device record: two readers of one history. The operator found r2's persist, windows, exports and rotations on its tab and none of them on the page. Board D (signed off 2026-10-03) makes them one timeline with one reader. A device's tab is that timeline filtered to the device, and a check holds the two to the same rows [OPEN_FINDINGS C369].
2. **How it was implemented.** `history_sources.timeline()` is the one reader. Its 17 sources each read their store once for the fleet: the 14 per-device ones, plus three that belong to no device (other commits, baseline decisions, app updates). Every row carries every device it is about, `[]` for the fleet's own. Golden and intent read one git log each, with one read of renames. A device's view follows its file to find candidates; the commit's own files decide. Filters by device, person, kind (Commits a kind) and time are in the address. One drawing, `_timeline.html`, serves both screens.
3. **Issues encountered.** git 2.53 refuses `--follow` with `--full-diff`. A trailer's value ends with a newline, which cut the header short. `git log -- .` skips empty commits, and a measurement that changed no golden is one. The parity check failed three times on its first runs, each time on a real divergence: a device view narrowing a row to itself; `--follow` attributing r3's creation to s8, a false claim the old tab also made; and a rename the device's own log never sees.
4. **How they were resolved.** The device view takes two bounded reads instead of `--full-diff`. The header ends with its own separator. The trailer reads take no pathspec. Each row keeps its full device list, and inclusion is by membership. Renames come from one read of all renames, applied to every row by time in both views.
5. **Numbers.** One commit [git: this commit]. `tests/test_history_one_timeline.py` (4) is the check; `tests/test_history_v2.py` (28) was rebuilt from the Commits tab to the timeline; the browser layout test was moved to the timeline. Five controls, each failing its aimed tests. Screenshots in light, dark and 390 px. **Estimate versus actual:** no forecast was made. It ran longer than a 7.2-kind read-only screen, because the readers were merged.
6. **Where it left the product.** "What happened recently" is answered in one place, for the fleet or one device, and the two can no longer disagree.

### The break-glass record on Credentials (board 7)

*Written at close, 2026-10-03.*

1. **What it was.** The break-glass export lived in a modal on today's pages. The operator's revision of board 7 asked for four things: the browser confirms the download arrived intact; "Check a break-glass file" opens the copy a person keeps; an offline drill every 90 days; and all of it on v2 only. The placement review moved it to Source of truth › Credentials, because the record is fleet-wide (signed off 2026-10-03).
2. **How it was implemented.** Three commits on one page.
   - **The record's state** is read from job health's stored judgement, so no credential is decrypted per page view.
   - **A, the export,** draws the real preview and posts to the ONE export route.
   - **B:** the browser hashes the bytes it received against the server's sha256, and its verdict is recorded. `breakglass.currency` became the one judgement for job health's rows, the page and History.
   - **C** opens a kept file in memory and compares it by digest.
   - **D:** a CLI receipt is checked against a logged export, with a row once overdue.
   - **The openers:** every way in, today's included, opens Credentials.
3. **Issues encountered.**
   - The preview crashed on a credential the key could not open (C384).
   - A first version of the tests let a browser that echoed the server's sha256 pass, because every test download arrived intact.
   - Firefox under snap cannot read the test's /tmp for an upload.
   - htmx's out-of-band swap was needed so the record's card is never "none exported" above a finished export.
4. **How they were resolved.**
   - Undecryptable credentials are named and refused.
   - A real-browser test alters a byte in transit and expects Not intact.
   - The upload is written beside the browser's profile.
   - The intact answer redraws the record's card with it.
5. **Numbers.** Three commits. `tests/test_credentials_v2.py`: 38 tests, five in a real browser. Seventeen controls, each failing its aimed tests. Findings: C384 recorded and closed. **Estimate versus actual:** no forecast was made. It was the kind of 7.3's device cards, about a card per commit.
6. **Where it left the product.** The way back into the devices can be exported, confirmed intact, checked where it is kept, and drilled offline, from one page, with Needs attention saying when any of it lapses.
7. **Its first real run (2026-10-03, the operator) found that both buttons did nothing, and the suite had passed.**
   - **Why.** The record's card refreshes itself with `hx-select="#bg-record"`, and htmx passed that selection down to the Export and Check links inside it. Each answer was filtered to nothing and swapped in silently (C385). The host's log later showed the six clicks, each answered 200. Every browser test had opened the card by its address, which the server draws, and none clicked the button. It was the third time this shape had shipped (C338).
   - **The fix ended the class.** A structural check reads every v2 template: no request may inherit a selection, and every element that selects passes nothing down. The script makes any answer that cannot be drawn say "Couldn't load: <why>" in place (C388). That change also drew the refusal cards that answered 4xx and had been discarded the same way.
   - **The same run found three more defects.** The drill's heading and the line below it disagreed, because a relative age was drawn of a future time (C386). The drill command named a file the host cannot know (C387). A proxy injected scripts into the served pages (C389). The test browser had also been saving its downloads into the operator's Downloads, and every confined test process left a geckodriver running: 442 of them, holding 2.9 GB (C391, C392).
   - **The retry passed end to end.** The export downloaded intact; both kept files checked current, device by device; the drill was recorded, next due 2027-01-01.
   - **Numbers.** Six commits, 2a1e2b9 to 02506d4. Findings C385 to C393, all closed. Three new test files: `test_v2_swaps_never_silent.py`, `test_served_page_is_what_was_sent.py` and `test_home_untouched.py`. Eighteen controls, each failing its aimed tests.

## Part II. Stage 7

### 7.0 — The checks every later step is written against

*Backfilled 2026-09-29.*

**1. What it was.**
7.0 built the mechanical checks that the rest of Stage 7 would be measured by,
before any screen was rebuilt. There were four: every route reachable from a page
(or named as non-GUI, or allowlisted); every mutating route declaring what data it
invalidates, so panels re-fetch; "if a payload carries it, the screen shows it";
and the nine concepts taught where the action happens [NSOT_STAGE7_PLAN.md §8,
row 7.0]. Two register findings were gates that had to be fixed first: B1 and C51
[NSOT_STAGE7_PLAN.md "7.0 built"].

**2. How it was implemented.**
- **Reachability** (`tests/test_route_reachability.py`, with a shared reader,
  `tests/route_references.py`) reads the rendered pages and counts `url_for` in
  template source. It decides "read or write" per METHOD where one path mixes both
  [git 379b4d8; CLAUDE.md test table].
- **Invalidation** (`modules/invalidation.py`, client `static/js/nmas_invalidation.js`)
  gives each mutating route a list of data keys from a finite vocabulary. The
  response carries them in a header, and panels subscribed to a key re-fetch. A
  failed re-fetch marks the panel stale [git a8dce41; CLAUDE.md module map].
  This is the live-data contract's first half: it sees only changes a response
  announces. The server-sent half came in 7.2 (C58).
- **Payload to render** (`tests/test_payload_is_rendered.py`, `tests/payload_providers.py`,
  `tests/payload_render.py`) calls each declared route through the test client,
  records the keys of its real JSON, parses the shipped renderer for the keys it
  reads, and checks both directions, with floors and named anchors
  [git dca1071; NSOT_STAGE7_PLAN.md §5].
- **Nine concepts** (`tests/test_concepts_are_taught.py`) runs the shipped screen
  code in duktape against real payloads and asserts a visible, non-empty
  `data-concept` element, not text, which prose could match [NSOT_STAGE7_PLAN.md §4].
- Each check starts with a measured allowlist, pinned at a ceiling and compared
  exactly, so it can only shrink [NSOT_STAGE7_PLAN.md "7.0 built"].

**3. Issues encountered.**
Register rows introduced in 7.0's window (attributed by the commit that first adds
the row to OPEN_FINDINGS.md, `git log -S`):
- **C55**: `GET /monitoring/config` returned both SNMP communities in plaintext; the
  RW one was drawn nowhere. Found by the payload check [git dca1071; OPEN_FINDINGS.md C55].
- **C56**: four more GETs returned stored secrets, found when B11's sweep was
  re-planted over every store [git dc3dec8; OPEN_FINDINGS.md C56].
- **C57**: the ZTP phase-2 persist step had never carried a real onboarding.
  Registered in the same commit; acceptance 6's third case waits on it
  [git dc3dec8; NSOT_STAGE7_PLAN.md "7.0 built"].
- **C58**: response-keyed invalidation cannot see a change made after the
  response or on a schedule. Found reading the code behind acceptance 6
  [git 76f7ffa; OPEN_FINDINGS.md C58].
- Gates fixed at the start: **B1** (a drifted deploy returned the device's
  configuration) and **C51** (24 GETs created the list they were asked about)
  [git 9df50ed, 61f74b7; OPEN_FINDINGS.md B1, C51].

Found while building, not register rows [NSOT_STAGE7_PLAN.md "7.0 built"]: the
six `/netbox/query/*` routes had a claimed consumer and no caller; reachability
first split read/write per rule, and its control did not fail because
`/drift/settings` is two rules on one path; the invalidation hook keyed on the
endpoint alone, so a read or a refusal announced an invalidation; the concept
`approval-binds-a-set` described the retired approval scheme 2; one anchor named
`list_name` where the key is `list`; the GUI doc's route floors predated P.3 and
P.4's removals.

Defects in 7.0's own checks, found later in 7.1: **C87** (reachability counted
intent revert reached through a shared URL prefix), **C72** (fourteen empty record
collections in the payload fixtures), **C90** (a duplicate dict key hid a new
`RENDERS` entry) [OPEN_FINDINGS.md C72, C87, C90].

**4. How they were resolved.**
- B1, C51: fixed before the checks [git 9df50ed, 61f74b7].
- C55: fixed right after 7.0; communities are write-only on every route. The plan
  kept it out of 7.0 "because 7.0 changes no route's behaviour"
  [git dc3dec8; NSOT_STAGE7_PLAN.md "7.0 built"].
- C56: fixed before 7.1, as the operator decided [git 68d2739]. C57: closed on its
  marker by the operator's R1 run, 2026-09-28 [OPEN_FINDINGS.md C56, C57].
- C58: moved to 7.2; the server-sent announcement was built as 7.2 step 10, and
  some background jobs still do not announce [OPEN_FINDINGS.md C58].
- Hook keyed on method too [git 9264d97]; concept renamed
  `approval-binds-the-template`, and the harness now fails if the plan's table
  disagrees; `/netbox/query/*` to removal in 7.8; floors restated as 212 and 115
  [NSOT_STAGE7_PLAN.md "7.0 built"].
- C87 fixed [git c59eefd]; C90 fixed as a rule (`test_no_duplicate_dict_keys.py`)
  [git d987c02]; C72 open, bucket C/M [OPEN_FINDINGS.md C72].

**5. Numbers.**
- Commits: 5 core, `379b4d8` (2026-09-26 23:01:07 -0600) to `91c81fd` (23:32:19):
  the four "Stage 7.0 (n)" commits plus the hook fix `9264d97` the plan cites. With
  the two gates and acceptance 6's first run, 8 (`9df50ed` 22:44:08 to `76f7ffa`
  23:48:50). `dc3dec8` (C55's fix) is excluded: the plan puts it outside 7.0
  [git log; NSOT_STAGE7_PLAN.md "7.0 built"].
- Elapsed: 31 min for the core; 1 h 4 min with gates and the first acceptance run
  [git timestamps].
- Findings: register rows went from 92 to 96 across the window (C55 to C58)
  [row count at git 9df50ed^ and 76f7ffa].
- Measured at build: 212 routes, 218 (method, route) pairs, 54 unreachable;
  115 mutating endpoints, 32 data keys, 29 unsubscribed; 27 renderers, 118 carried
  and undrawn, 18 unreached reads; 4 concepts live, 5 pending
  [NSOT_STAGE7_PLAN.md "7.0 built" table].
- Estimate versus actual: Not recoverable: no estimate for 7.0 is recorded in the
  plan or the commit messages read.
- Acceptance: acceptance 6 (the three cases updating on the host without a reload)
  was NOT passed on its first run, 2026-09-27. The Remote card updated but could
  not be attributed (C58); the drift case could not test the mechanism; the device
  list after Verify was not measured [NSOT_STAGE7_PLAN.md "7.0 built"]. Not
  recoverable: any later passing run of acceptance 6; none is recorded in the plan
  or register.

**6. Where it left the product.**
Every later Stage 7 step had four shrinking allowlists to be measured against, and
the one mechanism for "the screen is now wrong" worked only for changes a response
announces.

### 7.1 — An operation, whole, from the interface

*Backfilled 2026-09-29.*

**1. What it was.**
7.1 began as "the preview-then-confirm component, retrofitted to deploy, restore,
onboarding, bulk intent and NetBox import/remove" [NSOT_STAGE7_PLAN.md §8, row
7.1]. It was reshaped mid-stage, when the operator stopped the first real restore
run (C70) because it needed a browser console, a fleet-wide Save All, the network
tab and an SSH session. The goal became: every operation that changes a device or
the record has one preview, one confirm, one result and one record, and none of
it requires a console [NSOT_STAGE7_PLAN.md "7.1 reshaped", "7.1 acceptance"].

**2. How it was implemented.**
- **The preview half.** `modules/preview_confirm.py` builds six parts (what, what
  will NOT happen, program, operands, gates, confirm), refusing a silent part
  (`PreviewIncomplete`); per-screen adapters (`deploy_preview()`,
  `restore_preview()`, `onboard_preview`, `netbox_import_preview`,
  `netbox_removal_preview`). One renderer, `static/js/nmas_preview_confirm.js`.
  Gates have five states; `at_apply` and `not_reached` are never drawn as pass
  [NSOT_STAGE7_PLAN.md "7.1, deploy retrofitted", "7.1 acceptance"].
- Because the server now builds what the screen draws, the payload check reads
  the adapter's source too, and gained anchors `preview`, `lines`,
  `from_this_edit` [NSOT_STAGE7_PLAN.md "7.1, deploy retrofitted"].
- **The receipt** (C60's first half, `modules/nsot/receipts.py`): one masked row
  per device per batch, written by deploy and restore after the golden commit,
  with the program's hash against the confirmed one, the checks that ran, and
  `follow_up: not_run` stated [git 639e192; OPEN_FINDINGS.md C60].
- **The result half.** `operation_result()` builds what happened from the receipt
  rows the apply just wrote, so the screen and the record are one computation.
  The level (colour) is computed on the server. `GET /deploy/receipts` and the
  Device page's Changes tab read it back [git a97de2d; NSOT_STAGE7_PLAN.md
  "Steps 2 and 3 BUILT"].
- **Capture as an operation** (C82, C89): preview reads each device now and shows
  its diff against the golden and its departure from committed intent; apply
  re-reads, refuses a moved hash, commits as the verified person
  (`Source: capture`). Save All became its fleet form; `/golden_configs/save_all`
  was removed. `save_golden()` writes a computed `Intent-Match:` trailer and takes
  a baseline only with coverage AND every capture matching
  [git 7910e09, e263ff6].
- **Scoped restore** (C80): the Device page's "Restore from…" and a Baselines
  re-apply whose device scope starts empty [git a5c1663].
- **Onboarding and NetBox** retrofits: Create drawn as "Partly done" and pending
  (C86); Remove drawn from a recorded row, `data/netbox_removals.jsonl` (C121);
  then both previews moved onto the component (C122) [git 48ff343, cd16440,
  7a3a66e, 9e1cba2]; Verify and Abandon drawn from an onboarding run record
  [git 763649e].
- **Constraints over lists**: `test_results_are_drawn.py` takes its population
  from the gate table; `GREEN_TOASTS` declares every green toast, found by parsing
  each `showToast(` call [NSOT_STAGE7_PLAN.md "7.1 reshaped", "onboarding and
  NetBox Remove retrofitted"].

**3. Issues encountered.**
Attribution: the plan counts every register row added across 7.1's commit span,
"69 C-rows (C60 to C128) and 2 E-rows", and names six as side work (C119, C120,
C123, C124, C125, C126) [NSOT_STAGE7_PLAN.md "The forecast, corrected"]. Each ID was
checked with `git log -S "| Cnn |"`: every row C60 to C128 first appears in a
commit between `ff6fc24` and `763649e`, and E6 and E7 in `d11955d` and `c776d5c`.
Many came from threads running beside 7.1's screens (the verify sweep, Stage 8
design, concurrency); they are grouped by theme here, with no claim that all came from 7.1's
own screens.

*The component, the result and the record*
- C60: deploy receipt built; follow-up window not.
- C72: fourteen empty record collections in the payload fixtures.
- C73: residue drawn with no section.
- C84: a restore's result was a toast.
- C85: NetBox import outcome persisted, drawn nowhere, sync card green when partial.
- C86: Create said "Device onboarded." after phase 1.
- C87: reachability counted intent revert reached.
- C88: device text interpolated into HTML unescaped.
- C90: a duplicate dict key hid a `RENDERS` entry.
- C96: drift panel drew none of its last run.
- C109: an unselectable target greyed with no reason.
- C121: NetBox Remove drew a partial removal green.
- C122: "retrofitted" meant results, not previews.
- C125: "25 pending" was the ceiling; the count was 23.
- C127: capture preview said lines "will be sent".
- C128: NetBox previews sent the whole dry run to the browser.

*Restore and its gates (found building the gates part, or running C70)*
- C70: the baseline re-apply path had never carried a real restore.
- C75: a restore could change a held credential (it was live).
- C76: the merge program compared lines as text.
- C77: both previews returned stored config verbatim.
- C78: "re-read at apply" re-read the stored capture, not the device.
- C79: a restore could add back a rotated-away secret.
- C80: a baseline could be re-applied only to the whole fleet.
- C81: approving a drift item committed as `ai-agent`.
- C82: no per-device golden capture existed.
- C83: every golden commit subject said "baseline".
- C107: `Intent-Match` compared the raw capture.
- C108: verify took its protocol list from the before-state.
- C110: a restore was recorded `Source: pipeline`.
- C111: two paths wrote identical rotation records.

*Capture and the record*
- C89: capture promoted any device state to golden, baseline and remote.
- C91: a committing Save All took a baseline with a device skipped.
- C104: the manual commit, and readers taking uncommitted files.
- E7: a baseline recorded configuration, not a working network.

*Around the operation (C70's run and after)*
- C92: the online dot was one probe, and one miss drew "offline".
- C93: s3 misses probes while forwarding for the fleet.
- C94: the lab host is unmonitored.
- C97: NMAS leaked SSH sessions and locked itself out of r2.
- C98: a restore and a deploy ran on r2 at once.
- C99: a fifty-second restore showed nothing while it ran.
- C101: paths wrote to a device without holding it.
- C102: pre-model GUI controls reach undescribable states.
- C103: the template preview reads a second capture store.
- C105: three actions implemented twice.

*Verify and device-text readers*
- C61: the read-only allowlist checked the first word only.
- C62: verify read one protocol per device.
- C63: the dangerous-line check is a list of forms.
- C64: the BGP check expected eight fields; IOS prints ten.
- C65: the RIP check read the "application" table.
- C66: the route check read the Networks column.
- C67: the canary accepted Loopback0.
- C68: any count above zero was "progress".
- C69: two BGP summary readers, one wrong.
- C71: fleet fixtures predate P.1.
- C74: BGP judged on IPv4 only.
- C112: a failed rollback drawn as "rolled back".
- C113: "verify never failed" meant it was blind.
- C114: verify passed a device losing its only neighbour.
- C115: the route check was skipped and drawn as compared.
- C116: verify checks only loss.
- C117: the rollback path had never run.
- C118: s4 carried a rollback block for four days.

*Secrets, NetBox, tooling*
- C95: NetBox held every device's credentials in `local_context_data`.
- C100: NMAS's NetBox token is the operator's own account.
- C106: CLIs that stop half-way.
- C119: CI failure unreadable from here.
- C120: stale bytecode ran a mutated control.
- C123: four CDN libraries (a duplicate of D8).
- C124: `nmas-deploy` read a cancelled run as the verdict.
- C126: an unconfigured topology service drawn red.
- E6: no device logs its own config changes.

**4. How they were resolved.**
From each row's status column [OPEN_FINDINGS.md, by ID], with the fixing commit
where the subject names it [git log].
- **Fixed inside 7.1's window:** C61 [eecc900]; C62, C64-C68 [a8019b4]; C69
  [b2924e3]; C73 for deploy [94c9cf1], restore half [f22f8a3]; C74 [dc14f3b];
  C75, C76, C77 [f22f8a3; C77's sweep 6f6b917]; C78's false sentences only; C81
  [8533cb4]; C80 [a5c1663]; C82, C89 [7910e09, e263ff6]; C83 [5cce8f6]; C84
  [a97de2d, closed by C70's re-run]; C85 [d987c02]; C86 [48ff343]; C87 [c59eefd];
  C90 as a scan rule [d987c02]; C91 [7910e09]; C97 [3df10e3]; C98 [11ac30c]; C99
  [76d0f7a]; C101 [c865b4b]; C104 [4370619, 912e3f1, 6b79ab6]; C107 [d17d650];
  C108-C110 [9b39b3a]; C111 [1f6fee9]; C112 [d214f24]; C114, C115, C120 [224bb8f];
  C119 cause found [71401fe]; C121 [cd16440]; C122, C127, C128 [7a3a66e, 9e1cba2];
  C124 [4f92b96]; C123 closed by vendoring [bdea261]; C125 [1bf9a11]; E7 [9f49a33].
  C70 passed on its browser re-run at `d17d650`.
- **Fixed after 7.1 met:** C79, with C140's reason mechanism [e669cbd]; C95
  closed on measurement, 2026-09-28 [f441983]; C96 in 7.2.
- **Decided or closed by decision (the operator):** C88, (a) retire screen by
  screen plus (c) a CSP, built [0f3c61e]; C116 registered and left; C118 renamed
  "blocked change"; C126, Topology tab absorbed into 7.3, removed in 7.8.
- **Moved to a stage:** C58 and C92's reader to 7.2 (built); C92's drawing, C102,
  C103, C105, C106 (3) and C117 to 7.3 (C117 as seed intent's acceptance run);
  C63 to Stage 8.8.
- **Deferred, open:** C60's follow-up window (blocks Stage 8); E6 (blocks 8.7);
  C100 (blocks A3, with 6.2); C78's comparison (UNKNOWN until E6); C93 (UNKNOWN,
  needs C94's metrics); C71, C72, C94, C113, rest of C106 (minor).
- **Deferred by decision, not a finding:** bulk intent's retrofit, to 7.4, by the
  operator: it is fleet-shaped and its CLI works [NSOT_STAGE7_PLAN.md "7.1, deploy
  retrofitted"].

**5. Numbers.**
- Commits: **69**, `ff6fc24` (2026-09-27 00:38:22 -0600) to `763649e`
  (2026-09-27 21:19:05 -0600) [NSOT_STAGE7_PLAN.md "The forecast, corrected";
  confirmed by `git rev-list --count ff6fc24^..763649e`]. Rule: every commit in
  that span, which is the plan's rule; only 18 carry "7.1" in the subject
  [git log]. `df17b55` repeats `ff6fc24`'s subject over four design documents
  (CLAUDE.md conventions).
- Elapsed: **20 h 41 min** of wall time [NSOT_STAGE7_PLAN.md "The forecast,
  corrected"], including a 6 h 26 min gap between the first two commits [git
  ff6fc24, df17b55].
- Findings: register **97 rows to 168**, 69 C-rows and 2 E-rows; about one per
  commit; at `763649e` about 47 closed, 8 decided, about 14 open (a text
  classification) [NSOT_STAGE7_PLAN.md "The forecast, corrected"; row counts
  confirmed at git ff6fc24^ and 763649e].
- Estimate versus actual: measured partway, "13 hours and 32 commits". Actual was
  2.2x the commits and 1.6x the hours. The plan's lesson: an estimate from an
  unfinished stage is made from the part that went to plan [NSOT_STAGE7_PLAN.md
  "7.1 reshaped", "The forecast, corrected"]. The plan also says 7.1 "tripled"
  [NSOT_STAGE7_PLAN.md "7.1 reshaped"]; Not recoverable: the original pre-7.1
  estimate that "tripled" refers to.
- Acceptance: MET 2026-09-28 on the laptop suite, 5025 passed, 0 errors. Results:
  9 of 38 gated actions drawn by the result component, 21 pending (each homed in a
  later stage), 8 with no GUI; previews: five screens on the component, only bulk
  intent pending. The result survey began at 33 of 41 not drawn
  [NSOT_STAGE7_PLAN.md "7.1 acceptance"].
- Stated limit: only restore had run on the host. R1 (onboarding) and R2a/R2b
  (NetBox) closed it on 2026-09-28; R2b deleted exactly the 8 predicted objects and
  the census compare passed at 235 objects [NSOT_STAGE7_PLAN.md "7.1's stated
  limit"].

**6. Where it left the product.**
Deploy, restore, capture, onboarding and NetBox import and remove each had one
preview, a hash-bound confirm, a server-levelled result built from the record the
apply wrote, and a place to read that record again, with no console needed.

#### Sources read (7.0, 7.1)
- docs/NSOT_STAGE7_PLAN.md: §4, §5, §8 table, "7.0 built", "7.1, deploy
  retrofitted", "7.1, restore retrofitted", "7.1 reshaped", "7.1, onboarding and
  NetBox Remove retrofitted", "7.1 acceptance", "7.1's stated limit", "The forecast,
  corrected", §10.
- docs/OPEN_FINDINGS.md: rows B1, C51-C128, E6, E7 (titles and status columns;
  full text for C55-C58, C70, C75, C77, C79, C84, C122, C125).
- docs/NSOT_WRITEUP_NOTES.md: section headings; no 7.0 or 7.1 section found.
- CLAUDE.md: module map and test table entries for the named modules and tests.
- git: `git log --format='%h %ad %s' --date=iso` around 2026-09-26 to 28;
  `git show --stat` for 379b4d8, a8dce41, 9264d97, dca1071, 91c81fd, 76f7ffa;
  `git log -S` per register ID; `git rev-list --count`; register row counts at
  9df50ed^, 91c81fd, 76f7ffa, ff6fc24^, 763649e.

#### Could not recover (7.0, 7.1)
- Any estimate for 7.0.
- A passing host run of 7.0's acceptance 6; the plan records only the first,
  failing run.
- The original 7.1 estimate behind "7.1 tripled"; only the partway "13 hours and
  32 commits" is recorded.
- Which of the 71 rows in 7.1's span came from 7.1's own screens versus side
  threads, beyond the six the plan names; the theme grouping above is this writeup's.
- Fixing commits for rows whose status names no commit and whose fix no commit
  subject names (for example C112's exact commit is inferred from its subject).

### 7.2 — Needs attention, the reader job, and the live-data contract

*Backfilled 2026-09-29.*

**1. What it was**

7.2 built the landing view that answers "what needs attention", plus a status bar on every page [NSOT_STAGE7_PLAN.md table row 7.2]. Needs attention had to draw every source in the plan's section 1a: job health, drift with coverage, freshness, firing Grafana alerts, the approvals queue, pending onboardings, rollback blocks, a failed deploy, and an unearned baseline. It also leaves an empty slot for Stage 8 triage [NSOT_STAGE7_PLAN.md §1a]. The page could do no per-device work to render (§0a). A source that could not be read had to be a row, never an absence. The stage also carried C92: replace the one-probe "online" dot with a reader that counts consecutive misses [NSOT_STAGE7_PLAN.md table row 7.2; OPEN_FINDINGS C92].

**2. How it was implemented**

*The row and the source contract (step 1).* `modules/attention.py` has one constructor, `row()`. It refuses a row with no what, cause or action. Each row carries what, devices, since, cause, operands, one action, a level the server decides, and an empty `triage` slot [NSOT_STAGE7_PLAN.md 7.2 step 1]. `source_result()` records when a source was read, how long the read took and what it looked at. An unreadable source, or an adapter that raises, becomes a row [git 71ed99e]. Step 2 added `value_at`: a stored source is dated by its value (for example, the drift run), not by the read [NSOT_STAGE7_PLAN.md 7.2 step 2]. Step 3 added the attach rule: a queued drift approval folds into its device's drift row, so one event is one row [NSOT_STAGE7_PLAN.md 7.2 step 3].

*The sources on stored data.* Five sources read stored data:
- drift: the last stored run, never a re-check (step 2);
- approvals: through a new `read_pending()` that writes nothing, and pending onboardings (step 3);
- rollback blocks: through the one classifier the listing already used (step 4);
- deploys and restores: each device's latest receipt, judged by the result screen's own `result_level` (step 5);
- repeated authorisations: the same line authorised three or more times on one device (step 7).

For the baseline source, the operator chose to make the decision durable first. `save_golden()` now writes `Baseline: earned` or `Baseline: denied: <reasons>` into the commit it judged, and the source reads the newest decision [NSOT_STAGE7_PLAN.md 7.2 steps 5–6]. Step 8 moved each job-health row family's remedy out of the detail text and into the row's `action` field [NSOT_STAGE7_PLAN.md 7.2 step 8].

*The reader job (step 9).* `modules/reader_job.py` is one background read of an outside service. It stores its value dated by the value; a failed read keeps the last good one; an exactly-full page is refused as partial; its liveness is a job-health row; it announces its data keys when it finishes; and registration refuses a reader that does not declare its endpoints, its interval's measurement, or its keys [git f310e42]. The rules are written in the module's docstring. There were ten at first; two more followed: "a check stays live; only a report is cached" and "a reader's promise is about how fast NMAS notices, not how fast the source notices the world" [git 20483d6]. Step 19 extended rule 9: a reader that announces only on change must also send a keepalive, and registration refuses one without it [git 33a8041].

*The readers.* Built in 7.2:
- **Job health** (step 11), every 300 s. The operator measured the landing view on the host: job health took 9,797 ms, 99.4% of the page [NSOT_STAGE7_PLAN.md 7.2 step 11]. Its stored rows exclude the `reader:*` rows, so a stopped reader cannot freeze a cache that says it is fine [git a9377dc].
- **Grafana alerts** (step 14), every 60 s, from three named endpoints. It tells condition, no data and error apart, groups incidents on the onset (start minus window, within 360 s), and flags an evaluator that answers but has stopped [NSOT_STAGE7_PLAN.md 7.2 step 14].
- **Freshness** (step 15), every 300 s. Before this, the index page ran one Oxidized fetch per device on every load. The sanitiser's gate stays a live read on purpose [NSOT_STAGE7_PLAN.md 7.2 step 15].
- **Integration health** (step 16), every 60 s. Its probes run in parallel. It feeds both the status bar and Needs attention [NSOT_STAGE7_PLAN.md 7.2 step 16].
- **CI verdict** (step 17). It loads `scripts/nmas-deploy` and calls that script's own `ci_verdict()`. `GET /health/version` composes the answer and computes none of it [NSOT_STAGE7_PLAN.md 7.2 step 17].
- **Reachability** (step 19, C92), every 5 s, every list: per device the last result, which probe answered, the miss count against `miss_threshold()` (3), and since when. It owns the `device_status_cache` every consumer already read; `ping_worker` is gone [NSOT_STAGE7_PLAN.md 7.2 step 19].

A seventh reader, baseline usability, came after 7.2 was declared built and reused the same pattern [git 9c1037d].

*The live-data contract (steps 10 and 13).* `invalidation.announce()` sends a background job's data keys over Socket.IO. The client is loaded once, in `base.html`. The server sends a heartbeat every 30 s. A page that misses 2.5 beats marks every subscribed panel as not updating, on the panel's own data. Every value carries `value_at` and `stale_after_seconds`, judged on a local 15 s tick that makes no request. A reconnect re-fetches every subscribed panel once. There is no data polling, except Needs attention's 60 s poll, which stays until every sender announces [NSOT_STAGE7_PLAN.md 7.2 steps 10, 13].

*Presentation.* With no rows, the page is one line that still makes the positive claim (step 12). The operator then set Stage 7's rule: the screen answers the question the person came with, the evidence one level down; it was applied to four panels [git ca899db]. The status bar's three items are integration health, the version with its CI verdict, and who you are, read live from `/identity/status` [NSOT_STAGE7_PLAN.md 7.2 steps 16–18].

**3. Issues encountered**

*How findings were attributed.* A row counts if it was first written inside the 7.2 commit selection (C164–C174, by `git log -S` on OPEN_FINDINGS.md), or if a 7.2 step closed or advanced it. Findings with no ID are listed separately.

New register rows during 7.2:
- C164 — nine of ten job-health row families had no action a person could take from the interface.
- C165 — Grafana's rules view and its Alertmanager seemed to disagree on what was firing.
- C166 — two Grafana rules had been in no-data for days, and nothing surfaced it.
- C167 — `prometheus_url` appeared empty while Grafana queried Prometheus.
- C168 — the hand-built Grafana rules had never been verified. The SNMP scrape targets are also a hand-kept list.
- C169 — the ZTP responder sent a refusal before recording it (found by the commit gate; side finding).
- C170 — `nmas-deploy` refused a docs-only commit with a message describing a search it never made (side finding).
- C171 — the NSoT git probe described one global repository, and five of its settings are read by nothing (found from the status bar).
- C172 — an unreadable `remote.json` reads as no remote (found building C171's probe).
- C173 — lists separate devices, but settings are global. Latent defects include the status bar and the Grafana source (P.8 scoping, the operator's).
- C174 — NetBox tenants against regions (a deferral recorded out of P.8).

Existing rows 7.2 closed or advanced: C96, C151, C140 (1), C58, C92, C159, C163, C144. C38 was assigned to 7.2 and not built.

Findings with no register ID [git bodies]:
- The payload check sampled each list through its first item only, so nine `EMPTY_IN_FIXTURE` declarations were false [git 694d303].
- An unearned baseline's reason had no durable record [NSOT_STAGE7_PLAN.md 7.2 step 5].
- C58's premise was false: the index page held no Socket.IO connection [git f310e42].
- The reader rows' `since` was an ISO string where every other row used epoch seconds, so the first failing reader would have crashed the source. The subscription scan also never read `static/js/nmas_*.js` [git a9377dc].
- The commit gate read the previous run's result file, so e986e66 was committed on "5330 passed" when its suite never ran [git 6fc7b59].
- A plan note quoted C17 as open, taken from CLAUDE.md's restatement a day after the register had closed it [git dd87620].

*Gate runs before 7.2.* R1 (onboarding a throwaway) and R2a/R2b (the NetBox window) are recorded as closing **7.1's** stated limit. They were scheduled before 7.2 and listed as 7.2 gates [NSOT_STAGE7_PLAN.md "7.1's stated limit"; NSOT_PLAN.md dependency notes]. They are not part of 7.2's close, so their findings are not counted here: C130, C131, C133–C135 (R2a); C146–C154 and the C57 closure (R1, R2b). The other gates, C17, E4 and C54, closed or were fixed before step 1 [git 711dc74, 185a4d3].

**4. How they were resolved**

- **C96** — fixed in step 2. The drift panel draws what a run found. The payload fixture now reaches a real drift run [OPEN_FINDINGS C96].
- **C151** — closed in step 8. The heartbeat check's row carries "regenerate the rules" as its action [OPEN_FINDINGS C151].
- **C164** — 7.2's half fixed in step 8 (every row family's remedy is its action). The other half, persist as a Device action, was decided by the operator for 7.3 [OPEN_FINDINGS C164].
- **C140 (1)** — built in step 7. Part (2), one home for authorising, waits for the restore preview's re-planning [OPEN_FINDINGS C140].
- **C58** — mechanism built in steps 10 and 13. The remaining senders (post-commit push, drift run, NetBox refresh, another browser) stay open. Needs attention keeps its 60 s poll until they announce [OPEN_FINDINGS C58; NSOT_STAGE7_PLAN.md "What does not exist yet"].
- **C92** — split by decision. The reader was built in step 19. Drawing the claim and its age on the dot is 7.3's [OPEN_FINDINGS C92].
- **C165** — closed as a defect in the measurement. Both instances were `DatasourceNoData`. The design consequence (three kinds of instance, and a reader names its endpoint) went into the Grafana reader [OPEN_FINDINGS C165].
- **C166** — closed on measurement. The syslog rule was miscoded. The operator applied the attribution fix, and it was read back through the ruler [OPEN_FINDINGS C166].
- **C167** — closed on measurement. `prometheus_url` was set and answered. The class of the finding is the status bar's [OPEN_FINDINGS C167].
- **C168** — surveyed on the host, then scheduled into P.7 by decision: rules generated and tested [OPEN_FINDINGS C168].
- **C169** — fixed the same turn: record, then send [OPEN_FINDINGS C169].
- **C170** — fixed. Each ancestor is asked about by SHA, with a bound of 10 [OPEN_FINDINGS C170].
- **C171** — probe half fixed. Retiring the dead fields is scheduled into 7.7 [OPEN_FINDINGS C171].
- **C172** — deferred, sorted C/M [OPEN_FINDINGS C172].
- **C173** — decided by the operator as P.8, placed after 7.2 and before P.7 and 7.3 [OPEN_FINDINGS C173].
- **C174** — deferred by the operator to Stage 9, with both sides of the argument recorded [OPEN_FINDINGS C174].
- **C159** — extended: the approval queue saves on every read. Needs attention reads through `read_pending()` instead. The row stays deferred to Stage 9 [OPEN_FINDINGS C159].
- **C163** — a second unexplained error was added. Targeted runs are now saved whole [git a9377dc].
- **C144** — re-sorted to Stage 9, because "placed in 7.2" named a stage it was not in [git dd87620].
- **C38** — not built. The register still schedules an adjacency row into 7.2, and no adjacency source exists in `attention.py`.
- **Unnumbered findings:** all fixed in the commit that found them [git 694d303, 2a51799, a9377dc, 6fc7b59, dd87620].

**5. Numbers**

- **Commits: 37** [git 71ed99e^..33a8041]. The selection rule is every commit from the first "7.2 step" commit to the one declaring "7.2 is built". Of those, 19 carry "7.2 step N". The other 18 are register, P.7 and P.8 decisions, and C166–C171 measurements interleaved in the same window. The selection is ambiguous, because the interleaved commits are not all 7.2 work.
  - First: 71ed99e, 2026-09-28 12:31:21 −0600 [git 71ed99e].
  - Last: 33a8041, 2026-09-28 16:34:04 −0600 [git 33a8041].
- **Elapsed: about 4 h 03 min** between those two commits [git].
- **Findings: 11 new register rows** (C164–C174) [OPEN_FINDINGS; git -S]. Eight existing rows were closed or advanced. Six findings have no ID.
- **Estimate against actual:** the plan predicted 40 to 70 commits over about a day, with 30 to 50 findings, "to be checked when it closes" [NSOT_STAGE7_PLAN.md "The forecast, corrected"]. No check is recorded. Measured here: 37 commits in about 4 hours, and 11 new rows plus six without an ID.
- **Suite:** 5239 passed at step 1 and 5450 passed at step 19 (laptop, parallel) [git 71ed99e, 33a8041].
- **Host measurements taken during the stage:**
  - job health 9,797 ms per page load before it became a reader [NSOT_STAGE7_PLAN.md 7.2 step 11];
  - ten integrations answered in 266 ms [step 16];
  - Grafana's endpoints answered in 35–150 ms [git f310e42];
  - C92's threshold came from 2,946 offline runs, 93% of which ended at the next probe [OPEN_FINDINGS C92].
- **Acceptance:** Not recoverable. The plan records "7.2 is built" (step 19), and no whole-stage host acceptance of Stage 7 acceptance item 7 is recorded in the plan or in later commits.

**6. Where it left the product**

The landing page drew every section 1a source from stored or cached values, each dated and judged against its own promise, and the status bar read from the same readers. The reachability reader's claim and the adjacency rows (C38) were left undrawn.

**Reopened 2026-09-29: 7.2 was declared built without one of its scheduled sources.** C38 (nothing alerts on a protocol adjacency) was decided on 2026-09-27 as a Needs attention row and scheduled into 7.2, and `33a8041` declared 7.2 built with no adjacency source in `modules/attention.py`. Nothing recorded the omission; the backfill found it by reading the scheduled rows against the code. It is the same shape as C122 ("retrofitted" meaning half of each retrofit) and D6 (a row left in Scheduled three days after its work was done): a status claim ahead of the thing it describes. **The source moved to 7.3** (the operator, 2026-09-29), to be built with the Device page's Neighbours section: both need the expected adjacency set derived from committed intent, compared against what the device reports, so it is built once with two consumers (the per-device view and a Needs attention row), the reader pattern again. Built for the row alone in 7.2, the expected-set logic would have been built a second time for the page. It sits beside C178, since both ask how many neighbours a device should have against how many it has.

#### Sources read (7.2)
- docs/NSOT_STAGE7_PLAN.md (row 7.2, §1a, 7.1's limit, the forecast, steps 1–19, the presentation rule, §10); docs/NSOT_PLAN.md (gate notes, Stage 9); docs/OPEN_FINDINGS.md (the rows cited, Count); docs/NSOT_WRITEUP_NOTES.md; CLAUDE.md
- git: `log --grep='7.2'`, `log 71ed99e^..33a8041`, commit bodies, `log -S` per row, files added under `modules/readers/`

#### Could not recover (7.2)
- A whole-stage host acceptance of 7.2. None is recorded.
- A check of the 7.2 forecast against actuals. The plan says it would be checked at close, and none is written.
- Which interleaved commits the operator counts as 7.2 work. The subject lines do not settle it.
- Whether C189 (the WebSocket ERROR "that began today") was caused by 7.2 step 10's Socket.IO client. The register does not name the cause, so it is not attributed here.

### 7.3 — The Device page (open)

7.3 is open. The entries below are its sub-tasks that have closed, each written when it closed, or backfilled in the same session and marked as such. Commit times are the committer's local time (UTC-6). Host times are UTC.

#### 7.3 step 1 — Seed intent (C148)

*Backfilled 2026-09-29.*

1. **What it was.** Onboarding left a device with only a bootstrap intent. A device with no full committed intent is `bootstrap`, and it cannot be deployed. So nothing onboarded could ever be deployed to. Seeding closes that path: a device's first full intent is parsed from its committed golden, once.
2. **How it was implemented.** `modules/nsot/seed.py` parses the committed golden (`HEAD`, never the working file) into host_vars. It previews the document against the intent committed now and binds the confirm to a hash of the document and the golden. At apply it parses again and makes one commit of exactly the seeded files (`Source: seed`, a `Seeded-From:` trailer naming the golden). Only absent or bootstrap-only intent is seeded. What the template does not model is named in the preview and never blocks here. It is the Device page's "Seed intent" (`static/js/nmas_seed.js`), and it replaced four extraction routes, which now answer 404 [CLAUDE.md module map; `tests/test_seed_intent.py` row].
3. **Issues encountered.** C148 was the finding it fixed: it blocked the central loop, and the first triage had filed it as 7.3 work [docs/NSOT_PLAN.md "Open findings register"]. Not recoverable in this entry: whether building it surfaced other findings. This entry was backfilled from the commit and the docs, not written at close.
4. **How they were resolved.** C148 fixed by `195fdbe`.
5. **Numbers.** One commit, `195fdbe`, 2026-09-28 16:53: 27 files, +1,155 −196, and a 374-line test file [git 195fdbe]. Not recoverable: an estimate.
6. **Where it left the product.** An onboarded device can reach deployable intent from the interface.

#### 7.3 — Retire from the Device page

*Built 2026-09-28 and 2026-09-29. Its real retirement came on 2026-10-04 (r5), through the v2 device page that replaced this screen; the run is recorded in that entry ("Restore, revert and retry, seed and retire on the v2 device page"). Its numbers stay partial.*

1. **What it was.** Retiring a device (C11) existed only as `nmas-retire` on the host. The Device page needed the same operation, previewed and confirmed, with one implementation behind both entry points.
2. **How it was implemented.** `modules/nsot/retire.py` holds the whole exit. `routes/retire.py` serves `/retire/preview` (gated `not_device`) and `/retire/apply` (gated `approve`), and `static/js/nmas_retire.js` is the client. The browser cannot reach the break-glass record, which lives on a laptop. So the screen trusts the EXPORT LOG (`breakglass_logged`) and states that basis and its limit. The log records what was written and cannot show the file still exists, and the CLI's stronger check is to OPEN the record. Each refusal is keyed (`refused_by`), and every key the plan can produce is a gate by name. The apply refuses a rotation made after the preview, and a reason changed after it [`tests/test_retire_screen.py` row; the operator's decision, 2026-09-28].
3. **Issues encountered.**
   - C185: no page reaches a retired device's record once the modal closes.
   - C186: retire's failure paths carry two older shapes (whole-tree `checkout`/`reset`, C175's shape on the failure path).
   - C187: the plan told the operator to re-approve every bound template, an approval scheme 3 no longer withdraws.
4. **How they were resolved.**
   - C187 fixed in the same work: the step was replaced by a Not-Done line.
   - C185 scheduled into 7.3.
   - C186 registered, not fixed, under the sweep's stopping rule.
   - Writes off with a credential held: decided by the operator 2026-09-29 as a refusal, and built.
5. **Numbers.** So far: the screen in one commit, `47f8ecf`, 2026-09-28 18:30; r5's gaps in `6ff6fd0`, 2026-09-29 01:19; the writes-off decision built the next morning [git]. Not recoverable: an estimate (none was written). Not yet run on the host.
   - **r5's gaps (overnight 2026-09-29)**, modelled on r5's retire commit (`3592113`). NetBox's stored credentials (C139) are masked FIRST, with the same implementation as `nmas-netbox-mask-context` (moved to `modules/netbox_context_mask.py`), and read back. The legacy file (C176) is deleted only when its content survives in the repository. The heartbeat rule and the scrape targets, which NMAS does not own, are read and named.
   - **The writes-off decision (the operator, 2026-09-29 morning): neither option as written.** Reads work with writes off, so the preview checks the device's NetBox context; a credential held there REFUSES the retirement, naming it (C139 recurring), and a context with nothing to mask proceeds and says so.
   - **A record of a wrong summary**: the morning's summary told the operator to do four r5 leftovers, and three were already done (the legacy file deleted two days earlier, NetBox masked when C95 closed, no r5 in the heartbeat rules). The retire flow READS each of those before naming it; the summary did not. Only the Prometheus scrape target remained.
6. **Where it left the product.** A device can leave management from the interface, and the screen says what its break-glass check did and did not establish.

#### 7.3 — Persist from the Device page (C164)

*Written at close, 2026-09-29: accepted on the host the same day.*

1. **What it was.** The remedy the worst Needs attention rows name (`not_safe_to_reboot`: the running config holds the only working credential) existed only as `nmas-persist-native` on the host. The operator put PERSIST in 7.3's Device actions (2026-09-28), the first action added because a row asked for it [NSOT_STAGE7_PLAN.md "7.3 gains PERSIST"; OPEN_FINDINGS C164].
2. **How it was implemented.** `modules/nsot/persist_op.py` plans (reading only the registry, the inventory and the hourly startup check's record) and applies: it recomputes the plan against the confirmed hash, holds the device (C98, C101), saves and reads back through `onboard.persist_on_device` (the one save implementation, so no new one), and records as the verified person where job health's rotation row reads it. `routes/persist.py` and `static/js/nmas_persist.js` give it the preview-confirm-result treatment retire has; the rotation and startup rows' actions now name Persist… beside the host command [git: this commit].
3. **Issues encountered.**
   - The Device page offered the save three ways: Save Device Config and Save to Startup, neither verified nor recorded, and Persist (C103).
   - C209 (from the acceptance screens): the preview counted two reads as lines, "(3 line(s))" over one line sent, while the result said "Sent to the device: write memory". C127's wording defect back in a new preview.
   - C208 (the operator's question): the preview's `driver: cisco_ios` for r2, an IOS-XE router. The inventory records r1 to r4 as `cisco_ios` and r6 as `cisco_xe`.
4. **How they were resolved.**
   - C103's save half closed by the operator's decision: Persist is the one save, and the other two buttons and routes are removed.
   - C209 fixed structurally: a captioned program must say what its count counts, and persist's program is exactly what is sent, one producer for preview and result.
   - C208 registered: measured to change no behaviour (one Netmiko class for both names on 4.3.0 and 4.6.0, and nothing branches on the driver); the preview now draws the driver and the dialect apart.
5. **Numbers.** Two commits, `90b5a25` and the afternoon's [git]. 16 tests; four controls fired (the hold, the hash check, the unit refusal, the unit drawn) [tests/test_persist_screen.py]. Not recoverable: an estimate (none was written). **Acceptance on the host, r2** (the operator): sent `write memory`; read back "the startup config carries username admin privilege 15 secret <redacted> <value>"; the result "r2 is persisted …"; the record written as the operator, via the Device page.
6. **Where it left the product.** A device whose boot copy lags its running credential can be persisted from its own page, with what was read back said.

#### 7.3 — Rotate from the Device page

*Closed 2026-09-29: ACCEPTED on the host, on r2, by the operator.*

1. **What it was.** Rotation, the riskiest operation in the tool, existed only as `nmas-rotate-credential` on the host. The operator asked for it on the Device page, "built assuming a fourth failure mode exists": three ways in three days for a rotation to leave a device unmanageable (B15, C53, C106) [NSOT_STAGE7_PLAN.md "7.3 gains rotate"].
2. **How it was implemented.** Step 1 first: the recovery path (C210, below). Step 2: `rotate_op` runs `credential_rotation`'s plan, rotate and persist as one operation, holding the device across both; the apply is a job (rotate plus persist can pass the 100 s edge limit), announced when it finishes; the job carries the person's verified identity into its thread; the result is `summarise()`'s danger-first sentence with each of the eight states' one action. Landed after C205 (the connect bound), C203 (persist holding the device) and C50 (an unknown lab refused), each of which it depends on.
3. **Issues encountered.**
   - C210: designing the screen found the fourth failure mode before it happened. The password is staged before the push, so a process that dies between the push and the record (an app restart; a deploy causes one) leaves the device on a password the inventory does not hold, and nothing read the staged file.
   - A commit made on a background thread read `Actor-Verified: none` although the gate had verified the person who confirmed it (found building the job; no row, fixed in the step that needed it).
   - C211: `stage_plaintext()` creates the file then chmods it (ciphertext, minor).
   - From the real run (the operator): C217, the job's own in-flight row stayed at "starting" and called the operation "may be stuck" beside the device's true row ("persisting"), in garbled words; C218, about four minutes in the containerlab boot-file chain drawn only as "persisting"; C219, the result's next step drawn under "What did not happen"; C220, the preview's live line masked twice.
   - Around the run: C221, the break-glass row read "current" for the operator's first export of the day, which was deleted on the host before it reached the laptop (the row tracked that an export was WRITTEN).
4. **How they were resolved.** C210 fixed as step 1 (`nmas-rotation-recover`, a job-health row per staged file nobody holds); the identity carried by `identity.carried()`; C211 registered; C217 to C220 registered, the in-flight pair (C217, C218) to ride with the next change to that component (the operator); C221 fixed the same evening.
5. **Numbers.** Two commits, `fe951e9` (2026-09-29 11:01, step 1) and `9fd5e06` (11:08, step 2), after `2b1ea78` (10:54, C205, which it depends on) [git; the build's working time is not recoverable from commit times]; 12 and 24 tests; six controls fired. Not recoverable: an estimate (none was written). **Acceptance on the host, r2** (the operator, the afternoon of 2026-09-29): "rotated, committed, saved on the device and read back from its own startup config, present in the startup file, that file applies on boot, and nmas-check-startup-applies reads SAFE"; the fresh login verified on the first try; commit `60d233984c2c` carries `Source: rotation`, `Actor: <operator>`, `Intent-Match: yes (1 of 1)` and `Actor-Verified: access`, the carried identity's first real run; every gate passed, the sudo-helper gate included, which was expected to fail. The baseline-decay row fired 21 s after the rotation, naming r2, as designed. The break-glass record was exported again and read `ok 9 of 9 device(s) current`, the laptop's verify showing r2's digest changed (`<redacted-1>` -> `<redacted-2>`) and the other eight identical.
6. **Where it left the product.** A device's credential is rotated from its page, end to end, recorded as the person who confirmed it, persisted and read back; the operation that broke four ways that week completed from the interface on its first real run, and no state it can reach, a process dying mid-way included, goes unnamed.

#### 7.3 — Revert and retry from the Device page

*Open: built 2026-09-29, awaiting a real run (C117's run engineers the rollback they answer).*

1. **What it was.** A rollback restores the device and leaves intent asserting the change that failed, so the next plan is blocked. The two ways out mean opposite things (revert: the change was wrong; retry: it was right and the failure was elsewhere), and both existed as routes with no screen [NSOT_STAGE7_PLAN.md "7.3 gains rotate and retire", which names them as intent operations].
2. **How it was implemented.** `modules/nsot/intent_ops.py`, on seed's model: preview, confirm by hash with the list carried, apply holding the device, the one component's result. Revert splits `hostvars.revert_intent_change()` into `plan_revert()` (computed, nothing written) and the write, so preview and apply are one computation; it commits `Source: revert` with `Reverts:`, and puts the file back on a failed commit (the helper moved to `hostvars.put_back_committed`, which seed uses too). Retry takes a reason in the shape of one (C140's rule) and counts earlier retries. One per-device classifier, `note_applicability()`, extracted from `rolled_back_notes()`. The client, `static/js/nmas_intent_ops.js`, serves both from two Device-page buttons.
3. **Issues encountered.**
   - C213: the retry log, the audit of every decision to re-send a failed change, was read with an unreadable file taken as empty and written back by truncating in place.
   - C214: the old revert route cleared the rollback block after ANY committed revert, so reverting an unrelated change lifted the block on a failed one.
   - C215 (found measuring seed for the operator's question, fixed here by the operator's decision): the deploy plan read the device row from the ACTIVE list and defaulted the platform on a miss; the same shape in the baseline judgement.
   - Paused mid-build by the operator's three questions about seed; `tests/payload_render.shipped()` found files through a hand-kept list that persist and rotate were missing from, resolved by location now.
4. **How they were resolved.** C213 and C214 fixed in the operation's own path; C215 fixed at both sites. Controls: each fix put back from a copy fails exactly its test.
5. **Numbers.** One commit with the rest of the evening's items [git]; 26 tests. Not recoverable: an estimate (none was written).
6. **Where it left the product.** A rollback's two ways out are on the Device page, each previewed, recorded and drawn, and the block lifts only by measurement or by a stated decision, never by a side effect.

#### 7.3 — Adopt: bringing a device the tool did not build into management

*Open: being built, 2026-09-29. Steps 1 (the account) and 2 (the preview and the apply) are built; the screen and the real run remain.*

1. **What it was.** A device the tool did not configure (brownfield) had no way in: onboarding assumes a device booted from the tool's own bootstrap. The operator decided the shape on 2026-09-29: onboarding's phase 2 without phase 1, reaching the device with the credential a person supplies, adding an account for the tool and never rotating the supplied one, no RW-community removal or other change, and a persist that first previews running against startup [NSOT_STAGE7_PLAN.md "ADOPT, for brownfield"].
2. **How it was implemented (so far).** `modules/nsot/adopt.add_tool_account()` reuses rotation's pieces unchanged (staging before the push, the held session, the fresh-login verify, the record) with a different program and a different undo: one setter line for an account the device does not have, and `no username <tool>` read back gone if the verify fails. Rotation's orchestrator was left untouched, because it is built around one existing account (its preflight, recheck and revert all read that account's line).
   Step 2 puts that account step inside a preview and an apply.
   - **`plan()`** reads the device with the supplied credential and sends nothing. It draws each gate by name, persist as running against startup, and NetBox's existing objects plus the import's own dry run over the capture. A dry run may now be handed the text it previews; a real import still reads only what is committed.
   - **`apply()`** holds the device and plans again, refusing a moved fingerprint. It then adds the account, persists with a read-back, mints the identity and commits the first golden (`Source: adopt`). It records what NetBox held BEFORE the import in a third record (`data/netbox_adopted.json`), never the created one, then imports and promotes last.
   - **Resume:** a stopped run resumes on the tool's own record: its account is on the device, its credential is stored for the address, and a fresh login proves it.
   - **Recovery:** the account step's staged password gets a sidecar (address, driver, account). `nmas-adopt-recover` settles it from that sidecar, and job health names that command for an adoption's staged file.
3. **Issues encountered (so far).** `nmas-rotation-recover` cannot settle an adoption's staged password: it works from an inventory row, and a device being adopted has none. The first failed-record message pointed at it; it now says the staged copy is the only one and where it is, and the apply will carry adopt's own recovery. Settling the operator's two points before step 2 found a gap in the new test itself: its scan used `glob("**")`, which skips hidden directories, so a supplied password staged into `.nsot/staging/` was invisible to it. Its own control (staging the supplied password on purpose) passed, which is how it was found; `os.walk` reads every directory, and the control now fails on the seven paths that open a session. The suite's other recursive globs read source directories with no hidden entries, and the one scan of written stores uses `pathlib.rglob`, which includes them.
   Step 2 found:
   - **The supplied credential and the golden.** A golden is the device's config verbatim, so a device that stores the supplied account as `password 0` (vrnetlab's `admin`/`admin`) or `password 7` would put the supplied credential into the repository and its remote. That contradicts the operator's rule that it is never written, and it is a decision the rule did not cover.
   - **C225.** Onboarding's NetBox record calls every device a router, and adopt widens that to any device.
   - **The plan's own wording.** Its remaining list still said "the supplied credential staged".
   - **`listref.resolve()` derives an unknown list**, so adopt refuses with `exists()` first, the write-path rule (C51).
   - **Harness seams.** The suite's shared store carried one test's recorded override into the next, and a second binding of the list-directory helper created a real list directory. Both were fixed in the test.
4. **How they were resolved.** The message corrected in the same step; recovery placed in the apply. Controls: the delete-then-set program, the absence check removed and the undo removed each fail their tests.
   - **Step 2's supplied credential: decided by the operator the same evening, and built.**
     - Every local credential the golden would carry reversibly (`username … password 0|7`, `enable password`) is refused by name; SNMP communities are the accepted exception.
     - The SUPPLIED account alone may be converted, by a named opt-in: it is re-sent as a secret with the same password, using rotation's program on the held session after the tool's own account is proven. A fresh login as the owner follows, and if that fails the original line is put back and proven.
     - "Telling the person to change it by hand" was rejected because it sends them to a console.
     - Building it found one more defect: the delete the conversion needs removes EVERY line of the account, an autocommand included. So an account with more than one line is refused.
     - The no-copy test's scan had read only the data directory, never the list's repository, whose objects are compressed. It now also reads the list's files and the whole history as text, with a control that finds a committed clear golden.
   - **C225:** registered.
   - **The plan's wording:** corrected.
   - **Controls:** the gate removed, adopted objects written as created, resume removed, job health's branch removed, the importer honouring text outside a dry run, and the fingerprint not compared. Each fails exactly its own test.
5. **Numbers.** Estimate at scoping: about 6 to 10 hours and 12 to 20 commits, most of it the real run's findings [NSOT_STAGE7_PLAN.md]. So far four commits (step 1, the settled points, step 2, the reversible-credential decision) and 74 tests in two files.
6. **Where it left the product.** Not yet: the preview and the apply exist and are reachable from no screen. Their routes and client come with the screen, in the redesign.

#### 7.3 — The break-glass export from the browser

*Open: built 2026-09-29, awaiting a real run.*

1. **What it was.** The re-export after r2's rotation took about ten manual steps across two machines, and the first attempt was lost: the laptop half ran on the host and its cleanup deleted the staged file before it was copied, after the export had been logged (C221). The operator asked for a button that does the host side and downloads the file through the browser. The re-export was needed because of C182 (2026-09-28): nothing had compared the record with the credentials in use, so a digest comparison, an export log and a job-health row were built, and that row named r2 as stale after its rotation [OPEN_FINDINGS C182].
2. **How it was implemented.** `modules/breakglass_export.py`, apart from the record format so that module stays independent of the application's stores: the passphrase twice and 12+ characters, refused before anything is built; the plan recomputed and bound to the preview's hash; the record sealed in memory, then OPENED with the passphrase and checked (every device, every credential by digest, the escrowed key, and the key opening what the live key opens); a reveal row, required before anything is sent; the export log with `via: browser` and the sha256. The route returns the sealed bytes beside the masked result; the page decodes them into a download. One client, three entry points (the rotate result's new next-step slot, Needs attention's break-glass row, the Settings page), opened by a data attribute that names the operation, never a function. The CLI now calls the same device and key readers.
3. **Issues encountered.** The first placement put the export code in `modules/breakglass.py`, and its test that the record module never reads the app's stores failed: the property it guards (a record opens during an outage without them) was real, so the export moved to its own module. C219 (the result component had no slot for a next step) was built as part of the entry points.
4. **How they were resolved.** The module split; C219 fixed. Controls: skipping the verify, dropping the passphrase scrub and ignoring the reveal record each fail exactly their tests.
5. **Numbers.** One commit [git]; 17 tests. Not recoverable: an estimate (none was written).
6. **Where it left the product.** The break-glass record is exported from the browser, verified by the server before it is sent, recorded as a reveal, and tracked by job health as "downloaded by X at T" with the instruction to verify the copy kept.

#### 7.3 — C223: every commit publishes, and "not pushed" is measured at the remote

*Closed 2026-09-29: accepted on the host by the operator. Abandon's commit `7a72258` was left unpushed until the deploy, so the fix was seen closing a real gap.*

1. **What it was.** A demo onboard-and-abandon of a throwaway `R10` left the abandon commit on the host while onboarding's commit, one step earlier on the same list and remote, was on GitHub. The GUI reported a clean abandon, and the Git tab read "Everything is committed". The operator asked for the cause confirmed, the class swept and made structural, and "N commit(s) not pushed" drawn from HEAD against the remote, not from the hook's own record.
2. **How it was implemented.** `repo.commit()` is the one commit in a list's repository, and it hands every commit to the post-commit hooks. `repo.publish()` is called directly only where a caller tags between committing and pushing. A reader (`remote-publication`) asks each list's remote for its branch with `git ls-remote` through the repository's own `origin`, every 120 s and after every commit, and one sentence (`describe()`) is drawn by the Git tab, the Remote card and a Needs attention row. On the same screen, per the presentation rule: Save All's rules moved behind "How this works", and the "Pipeline (before P.4)" column, filled only for commits older than P.4, was removed with the reader behind it.
3. **Issues encountered.**
   - C223 itself: abandon committed through git directly and never reached the push hook, confirmed from the code. The sweep found four more sites bypassing it: the rename commit, both migration commits, and the list repository's first commit.
   - A stale sentence: the Git tab still said "Commit here for `infra/` files" for the manual commit C104 had removed; its test pinned it.
   - The first measurement from the host: `ls-remote` took 0.99 s, and a second attempt got no answer before the tunnel session closed. So the reader has a bound, and a remote that does not answer reads as not asked, never as in sync.
   - C172 (an unreadable `remote.json` read as no remote) produces the same symptom from another cause; the reader asks through `origin`, so it is visible now, and the row names it.
4. **How they were resolved.** C223 fixed and closed pending the host run; the stale sentence removed and its test inverted; C172's symptom made visible, the record itself not fixed (its row says so). Controls: abandon put back to a direct commit fails the scan and the real-abandon test; `_commit_paths` without `publish()` fails the deferral rule; a reader calling an ancestor "in sync" fails four state tests. One control first broke the file's syntax, so its result was discarded and it was redone as the smallest change.
5. **Numbers.** Two commits, `0dd102b` and the follow-up [git]; 35 tests in two files. Not recoverable: an estimate (none was written). **Acceptance on the host** (the operator, after `0dd102b`'s deploy): Needs attention read "1 commit(s) on Default not pushed … (oldest: 7a72258, 52 min)", compared 7 s earlier; Push now at 21:52:21Z sent it, and GitHub's `main` read `7a72258`. Two defects from that run, fixed the same turn: the row's action sent the operator to the Git tab, and the Push now button is on the Devices tab's Remote card (the operator had to ask where it was); and a manual push did not re-read the remote, so the row could stand for a reader cycle after the push.
6. **Where it left the product.** A commit cannot skip the push hook without failing the suite, and whether the history is on the remote is a measured fact on the screens a person reads.

#### 7.3 step 2 — Mode B: removing a line the device has and intent lacks

*Written at close, 2026-09-29.*

1. **What it was.** Every deploy was merge-only and every restore additive, so the tool could not remove a line. A hand change became permanent in the record: it could be adopted into intent or left, never removed. It surfaced as C184. r2's `load-interval 30`, put on by hand for C70, blocked every baseline for two days. The only resolution the screen could name was the console, in a tool that had removed its terminal. The operator moved Mode B from "deferred" to early 7.3, with r2 as the acceptance.
2. **How it was implemented.**
   - **The computation (2a).** `modules/nsot/removal.py` offers removable units: residue leaves, and stanzas the target lacks. A person selects each unit, and there is never a "converge to intent". The program is the device's own line, negated verbatim in its stanza, or the positive form of a `no` line.
   - **Refusals (2a).** Each has its reason: IOS will not remove it, a physical interface, an account, the management path (the interface holding the tool's address, vty, ip ssh, aaa, static routes), or a named object still referenced.
   - **The measured gate (2a).** `no <line>` can remove more than the line. So a line is removable only where its SHAPE was measured, on its platform, to remove exactly itself. `scripts/nmas-removal-probe` makes that measurement, dry-run by default and never saving, and records it in `removal_measured.json`. Refusing by resemblance is safe and allowing by resemblance is not.
   - **The pipeline (2b).** One `with_removals()` builds the program for plan, apply and run, and each removal carries a reason in the confirm hash and the receipt. Verify reads each removal back gone. Rollback re-adds the device's own lines (`restore_program`), never a negation.
   - **The screen (2c).** Selection is BY ID (`unit_id`), because the plan is masked and a secret-position line's text could never be sent back. Each line shows when it was last rolled back, and why.
3. **Issues encountered.**
   - C191: the device-writer scan does not read `scripts/`, so the new probe script passed the suite unnamed.
   - C192: the probe's dry run printed an AS it would never use, and hid that the BGP shape changes the device's live process.
   - C193: the setting key reduces `no logging buffered` and `no logging console` to one key. Found when the probe's first real run (s4) could not undo its own change.
   - C194: the probe did not record whether its repair ran. So "the repair works" was read from a run it may never have touched.
   - C195: r3's run measured the probe, not the platform (IOS-XE displays ACLs normalised). A shape collision would also have let a destructive removal borrow a safe one's measurement.
   - C196: removing one entry from numbered ACL 97 is destructive or exact depending on which form is sent (IOS: the whole list goes).
   - C197: the acceptance run asked for one decision twice, and the receipt did not keep the removal's read-back.
   - Also measured, not a finding: `logging buffered` leaves the device off its default (`overrides_default`), so it was retired from the probe set.
4. **How they were resolved.**
   - C192, C194, C195 and C197 fixed.
   - C193 pinned by a test and registered (C); FIXED 2026-09-29 overnight (a `no` form keyed on its whole remainder, paired with its positive by prefix, in all three consumers; C200 and C201 registered from the same reading).
   - C196 open (UNKNOWN: does vIOS accept the list-form edit).
   - C191 registered.
   - The numbered-ACL global entry is refused on IOS, citing s4.
   - BGP is unmeasured by choice.
   - The platform record holds cisco_ios (s4) and cisco_iosxe (r3, 9 shapes exact).
5. **Numbers.**
   - Estimate, at costing (2026-09-28 18:35, `c92e8bf`): "about three days to build … so plan on about a week, and treat the three days as the part that goes to plan" [NSOT_STAGE7_PLAN.md, the Mode B bullet].
   - Actual: from costing to acceptance on the host, about 5.5 hours of continuous work. Costed at 00:35 UTC. r2's receipt at 05:53:33 UTC. `baseline/20260929T060249Z` earned at 06:02 UTC, the first earned baseline with a recorded decision.
   - 15 commits from `81007e7` (18:59) to `03aeabe` (00:09 09-29) [git; selection: the Mode B and removal-probe subjects between those shas, excluding `da6b687` (C190, a Save All button)].
   - 7 findings (C191 to C197).
   - Three probe runs on real devices (s4, r3, and r3 again) and one acceptance run, all by the operator.
   - Why the actual is so far under the estimate: the estimate was in days of ordinary work, and this was one continuous session with the operator running probes as each piece landed.
6. **Where it left the product.** The tool can remove a line it measured it can remove, with a reason, verified gone and undoable. The line it could not remove for two days is gone, and the network is at its committed intent.

#### 7.3 — C188: Save All's speed

*Written at close, 2026-09-29.*

1. **What it was.**
   - Starting point: a capture preview failed once in the browser while the app answered 200. Save All read nine devices one after another, twice, and the preview sat past Cloudflare's 100 s edge limit.
   - The operator's scope: concurrent reads with a bounded pool, and an asynchronous preview.
   - Measurement: before and after, per device and in total, naming the slowest.
2. **How it was implemented.**
   - Step 1: `_read_all` reads every device at once (a pool capped at 16), times each device, and names the slowest on the screen.
   - Step 2: the preview is a job (`modules/nsot/capture_job.py`). The POST answers 202 with its id, and the in-flight panel shows the reads. The job announces `capture_preview` (C58, declared in `invalidation.ANNOUNCERS`), and the modal reads the result by id, offering "Check now" while the live channel is down.
   - The apply stays a request, deliberately: after step 1 it takes about the slowest device's read.
   - After the host measurement, each read is split into connect, `show running-config` and disconnect, logged and drawn.
3. **Issues encountered.**
   - C198: the apply took a third of the preview's time for the same nine reads, and every device was faster.
   - C199: the concurrency sweep found 21 serial per-device loops, most with no stated reason.
   - Evidence on C93: s3 was slower under concurrency (23 to 24 s alone, 40.9 s beside eight others). That fits its forwarding every other device's session.
   - C204 (the operator's next Save All): s3's connect failed on the apply, and the result said only "s3 skipped" and the log "not reached", while the reason sat in a traceback under its address.
   - C205, C204's cause: nothing sets the SSH connect timeout, so it is Netmiko's 10 s, below s3's measured 13.7 s connect.
4. **How they were resolved.**
   - C188 closed on the host's measurement.
   - C198 answered by the next Save All and closed: connects were stable run to run, and `show running-config` varied 2 to 10 times on the same device, so the variance is device-side execution; its remaining question moved to C94. The operator's warm-pool guess was ruled out from the code: every capture opens a fresh temporary session (C97).
   - C204 fixed the same morning: the read keeps where and why it failed, the log line says it, and the result leads with it and with what to do. C205 registered (B), with a timeout from measurement recommended.
   - C199 registered: none converted under the stopping rule, and every direct device-layer loop is declared with its reason by a test.
   - Overnight 2026-09-29 (the operator's queue item 5), the read loops were converted through one helper, `modules/fanout.read_each` (`79f5e2b`): the freshness reader's fetches, the hourly startup check, Refresh Hostnames, `nmas-golden-state`, the pending ZTP rows and the heartbeat measurement. The rest carry stated reasons. Converting them found C202: the persistent pool opens every session under one lock, which is why three loops over pooled sessions stay sequential.
   - s3's resources stay in Stage 9 (C93, C94).
   - The operator's standing rule came out of it: reads across devices run concurrently, writes only where order does not matter, and a serial multi-device operation states why.
5. **Numbers.**
   - Three commits: `774f2df` (00:15), `5b75941` (00:27), `782fe05` (00:54), 2026-09-29 [git]; about 45 minutes.
   - Before and after, measured on the host by the operator:

     | | Before (serial) | After (concurrent) | Serial sum, after-run |
     |---|---|---|---|
     | Preview | 101 s | 40.9 s | 124.3 s |
     | Apply | 102 s | 13.7 s | 71.1 s |
   - The slowest device was s3 every time.
   - `baseline/20260929T063600Z` was earned, the second earned baseline, 30 minutes after the first.
   - Suite: 5,685, then 5,694, then 5,704.
   - The next Save All (the operator, 2026-09-29 morning): preview nine devices at once in 25.1 s (serial 102.7 s: connecting 50.9 s, reading 42.7 s), slowest s3 at a 13.7 s connect; the apply read 8 of 9 and took no baseline, s3's connect failing at 11.2 s (C204, C205).
6. **Where it left the product.** Save All is 2.5 times faster to preview and 7.4 times faster to apply, and no request waits on a device. The varying reads are device-side execution (C94's question now), and a device that cannot be read says why and what to do.

#### 7.3 — Capture on the v2 device page

*Written at close, 2026-10-02. **First real run, 2026-10-03, by the operator on r2**: the preview half exercised (the card in place of the tab, what will and will not happen, "None: r2's running configuration equals its golden", r2 at its committed intent, the checks split into pass and at confirm, and no confirm offered: "Nothing to confirm: r2 matches its golden"), correct. **The record half was not reached** (the result card, the commit link, the History entry), since nothing differed; the next real change exercises it, and no change was made to manufacture one.*

1. **What it was.** The first of the device page's actions on v2, from the mockup the operator signed off that day ("Device actions on v2": the preview in place of the tab, the result in place with its next steps, the refusal when the device moved, a check failing on a holder, the phone width; the read timings on hover). The order after it: persist, rotate, deploy with Mode B [tests/signed_off_screens.py; NSOT_STAGE7_PLAN.md].
2. **How it was implemented.**
   - One home: the JSON routes' job start and apply were lifted out as `routes.golden.start_capture_preview` and `apply_captures`, and the card calls those, so the v2 card and today's modal share one read, one hash check and one commit.
   - `modules/device_actions.py` turns the job's preview and the apply's outcome into one card; `templates/v2/_capture.html` draws every state (starting, reading, the preview, the result, each refusal).
   - The card starts its own read (a POST on load) and then listens for `capture_preview`, so the card that waits is the element that asked, which C347's catch-up keys on. The confirm is an htmx button, busy on itself through CSS, and the write carries its list.
   - The Actions menu takes the mockup's order; the rows not yet built still open today's page.
3. **Issues encountered.**
   - The verified-person check first read the preview's own confirm part, which is also false when nothing would be recorded, so a device equal to its golden showed a failing identity check. It is now decided when the card is drawn, from who is viewing.
   - The commit link named an endpoint that does not exist (500 on the result); the route tests caught it.
   - The POST secret sweep had never driven an HTML answer: the card's masked slot is `&lt;redacted:`, and the sweep only knew the JSON spelling. Its follower now reads a job id from an HTML answer.
   - C348: masking a secret that ends a quoted line swallows the quote's close and the separator (seen in the sweep's own output; bucket C).
   - The real-browser click-through failed in 3 of 12 cold runs: htmx binds a swapped control during its settle (about 20 ms), and the test clicked before that. Measured with the page's own htmx events.
4. **How they were resolved.** The check and the link fixed with tests; the sweep extended (the escaped mask, the HTML job id, the device route driven as r1); C348 recorded and left open (C: nothing exposed); the browser test clicks only once nothing settles, then eight cold runs clean.
5. **Numbers.** One commit [git: this commit]. 14 tests in `tests/test_device_capture_v2.py`, two of them in a real browser; fourteen controls, each failing its aimed tests. Findings recorded: 1 (C348). **Estimate versus actual: no forecast was made**; recorded so persist, rotate and Mode B on v2 get one from this, the same kind of work: one action ported to a card with its tests in one session.
6. **Where it left the product.** A device's golden can be recorded from its v2 page, with what it will and will not do, what it was checked against, and the result in place. Save All stays on today's page until 7.4.

#### 7.3 — Persist on the v2 device page

*Written at close, 2026-10-03. **First real run, 2026-10-03, by the operator on r2**: the preview, the busy state and the result correct ("persisted", read back). **One failure: the persist was not in r2's History tab**, readable now and not later. Fixed as a class (C359): History read 4 of the 14 per-device records the survey found and now reads all 14, and every gated operation declares which records History reads for it, so a new one without a reader fails the suite; 12 operations keep no per-device record (C360), and rotation rows name no list (C361). **Once in History, the persist read "rotated and persisted"** (the operator, the same day): the save had always written the rotation's states, so every save, five on the host, claimed a rotation. Fixed at the source (C362): a save records its own state, the five rows are corrected through `record_exceptions` and never rewritten, and the survey for operations wearing another's record found five more (C364 to C368). Fixing it showed History had never drawn a golden exception (C363). A record that claimed something false was only visible once it was drawn where a person reads it later.*

1. **What it was.** The second of the device page's actions on v2, in the signed order (capture, persist, rotate, deploy with Mode B), on the same card pattern as capture [tests/signed_off_screens.py; NSOT_STAGE7_PLAN.md].
2. **How it was implemented.** The card is drawn from the operation's own builders (`persist_op.plan`, `persist_preview`, `persist_result`) through a shared one-device helper in `modules/device_actions.py`, which the remaining cards will use; its confirm calls `persist_op.apply`, the same apply as `/persist/apply`. Persist's preview contacts no device, so the card needs no job and is drawn at once; the confirm is busy on itself while the device saves and reads back. The menu row draws the card in place; without script the page draws it.
3. **Issues encountered.** None new. The one test that failed on first run pinned the sent line without the builder's own words (`write memory (the device's own save)`).
4. **How they were resolved.** The test pins the builder's words.
5. **Numbers.** One commit [git: this commit]. 14 tests in `tests/test_device_persist_v2.py`, two in a real browser, run confined in the gate's suite; eight controls, each failing its aimed tests. Findings recorded: none. **Estimate versus actual:** capture's entry made no forecast but set the basis, one action ported in a session; persist, the same kind with a simpler operation (no job), took a fraction of that, so rotate (a job, and the held-device mockup) is forecast between the two.
6. **Where it left the product.** A device's running configuration can be saved to startup and proved from its v2 page, with the result in place. Rotate and deploy with Mode B are next.

#### 7.3 — Rotate on the v2 device page

*Written at close, 2026-10-03. **First real run, 2026-10-03, by the operator on r2: SUCCEEDED** (rotated, a fresh login, commit d9d8049, confirmed in the startup config; the host's record holds the rotation and its full persistence chain, eight stages passing, in 58 s). Four failures of the card around a correct operation: no stepper while it ran (C370), a terminal command in a browser's result (C371), an export link that opened today's device page by address and nothing on it (C372, with two more such dead ends found on the capture card and one on Needs attention), and a "still true" that contradicted the result above it (C373). Each fixed the same day; the v2 export waits on its mockup.*

1. **What it was.** The third device action on v2, on the card pattern, including the mockup's held-device artboard: refused while another operation holds the device, the card names the holder and "reads again when it finishes" [tests/signed_off_screens.py].
2. **How it was implemented.** The card asks for its own preview, whose plan reads the device's account line live; its confirm and `/rotate/apply` call one `rotate_op.confirm_and_start` (the plan computed again, a moved fingerprint refused, the job started with the verified person carried in); the card then waits for the job's `rotation` announcement. For the mockup's promise, `device_ops` announces `device_holds` on each release in the app's process, and a card refused for a hold (capture's and persist's too) asks `when-free`, which answers 204 until the device is free.
3. **Issues encountered.** C358, found by the real-browser test: an announcement made while a button's request was swapping the answer into another element was lost, because C347's catch-up remembered requests only by the requesting element; the "Rotating" card waited for ever.
4. **How they were resolved.** The client remembers a request under its target's id as well (C358, fixed the same turn). A hold released by a host script cannot announce (it has no emitter): the card says it reads again "if the tool runs it", and keeps Preview it again.
5. **Numbers.** One commit [git: this commit]. 15 tests in `tests/test_device_rotate_v2.py`, two in a real browser; nine controls, each failing its aimed tests. Findings: 1 (C358, fixed). **Estimate versus actual:** persist's entry forecast rotate between capture and persist; it took about capture's time, the hold announcement and C358 being the difference.
6. **Where it left the product.** A device's credential can be rotated, recorded and persisted from its v2 page, with the result and its one next step in place, and a card blocked by a hold clears itself when the hold ends. Deploy with Mode B is next.

#### 7.3 — Deploy with Mode B on the v2 device page

*Written at close, 2026-10-03 (overnight). It awaits its real run on the host, which sends a program to a device and so is the operator's.*

1. **What it was.** The last of the four device actions on v2 (canvas boards 5 and 6): the device's whole committed intent, merge-only, with a dangerous line's stated reason and the residue a person ticks for removal (Mode B), each reason in the hash; run as a job with the stepper; the result from its receipt, and a rolled-back verify's two ways out.
2. **How it was implemented.** Nothing new on the server's deploy path: the card draws THE plan (`plan_devices`) and its preview, planned again on each change of the form, and the confirm runs the batch apply's job (`deploy_job`) for one device with the whole intent. The stepper is the pipeline's ten declared stages; since the pipeline notes a stage as it starts and rotation notes a step once done, each job declares which (`JOB_STEPPERS`). The rollback's next steps open today's revert and retry tools through the index's openers (map entries, no new function).
3. **Issues encountered.** The deploy job named every job "monitoring profile apply" (C364's shape), which a whole-intent deploy would have inherited; a control showed the card's own "waiting on a reason" guard decided nothing the preview's check did not already decide.
4. **How they were resolved.** The job's kind follows its scope (`deploy`, `IP SLA send`, the profile apply). The redundant guard left the confirm's condition and stays for the wording, one owner for the decision.
5. **Numbers.** One commit [git: this commit]. 11 tests in `tests/test_device_deploy_v2.py`, one in a real browser, and a deploy-steps test in `test_job_stepper.py`; seven controls, six failing their aimed tests and one showing the redundancy above. **Estimate versus actual:** rotate's entry set the basis (about capture's time); deploy took about that again, less the server work it reused.
6. **Where it left the product.** All four device actions run on v2: capture, persist, rotate and deploy with Mode B, each a card in place of the tab, the job-backed ones with the stepper. Today's device page keeps restore, seed and retire until their cards.

#### 7.3 — Restore, revert and retry, seed and retire on the v2 device page

*Written at close, 2026-10-03 (evening). Each awaits its real run on the host; restore sends a program to a device and so is the operator's.*

1. **What it was.** The device page's remaining actions, from the canvas's boards 8 to 12, signed off by the operator with two changes (seed shows the device's own lines as such, never blocking; retire drops what is generated and names the rest with how each is removed) and built in the operator's order: restore as a job carrying its list (C396), revert and retry, seed, retire. With them every action under the device page's Actions runs on v2, and a retired device's address shows its record (C185).
2. **How it was implemented.** Each card draws the operation's own builders, as the first four did: restore the plan the legacy route uses (`restore_plan`, split out of it) and the deploy job; revert and retry `intent_ops`' previews and applies, offered only while a rollback block stands (`block_state`, one read); seed `seed.entry_for` and `seed.apply`; retire `retire.plan` and `retire.apply`, its watchers sorted into generated (dropped at their next regeneration, the scrape targets regenerated and read back after the commit) and surviving (each with how it is removed). Each confirm carries its list. The retired record is read from the retire commit's trailer. The route-reachability scan learned to read the menu's loop of rows, as it reads the panel grid.
3. **Issues encountered.**
   - Board 8 had drawn three "unmodelled" lines typed from memory; measured, all nine real configs were fully modelled. Checking the operator's question about those lines found C397: the device's self-signed trustpoint, named after its chassis and regenerated at boot, was parsed into intent, so a deploy after a regeneration would send a trustpoint and keypair the device no longer has.
   - Board 9 promised a restore could "keep intent and re-apply" a moment before onboarding, and that re-applying the golden now would put lines back; the code does neither (it leaves the device or un-onboards it, and the golden now sends nothing by construction).
   - Board 12 said Oxidized drops a retired device "at its next sync from the inventory"; nothing regenerates `router.db` (C398).
   - C395 recurred while gating restore: a child pytest started inside a worker took itself for a worker.
4. **How they were resolved.**
   - C397 fixed in the one place every parse, program, residue and round trip already goes through (`strip_for_roundtrip`), the device's own blocks declared as one shape; intent committed before it is never sent the trustpoint either.
   - Boards 9 and 12 redrawn or drawn true, and C398 recorded for the operator's decision.
   - C395 decided from the session's own configuration.
5. **Numbers.** Four commits (4c336be, d354cc2, cd0ffc7, 35b838c), the first three green in CI (#364 to #366) and the fourth running when this was written. Tests: 13 for restore, 19 for revert and retry, 10 for seed, 16 for C397, 12 for retire, each action with a real-browser path from the menu to the result. Controls: about 30, each failing its aimed tests. Findings: C395 recurred and fixed, C396 half fixed (the legacy route waits for cutover, by decision), C397 and C185 fixed, C398 recorded. **Estimate versus actual:** deploy's entry set the basis, about capture's time per action; the four took about that each, restore more (its job and history fixture) and seed less, plus C397's fix.
6. **Where it left the product.** Every device action runs on the v2 device page, each with its preview, its confirm carrying its list, and its result in place; a device that leaves has an address that says so. The combined deploy's arrival watch is next. It is a different kind of work (a watch after a batch), so this entry forecasts nothing for it.

**Retire's real run (added 2026-10-04).**
- The operator retired r5 from its v2 page, the first real run of the REMOVE mode and of the
  Oxidized helper's first write since C415.
- Finish read "<r5's address>'s row was removed … read back". Measured read-only afterwards, the
  helper kept three backups of `router.db`.
- Finish could not say that it had pruned the older ones. That was C430, fixed the same night
  (0ccbcc3): Finish now names how many it removed, or that removing them failed.
- Restore, revert and retry and seed still await their real runs.

#### 7.3 — Ask the device (C547), and Show commands (C548) on the same reads engine

*Backfilled 2026-10-16 from git, the register and docs/TESTING.md. The build closed on
2026-10-08 (UTC) in four commits numbered "1 of 4" to "4 of 4", so the two screens have one
entry. Show commands ran across devices on the host by 2026-10-13 (C548 closed 2026-10-15). Ask
the device was walked by the operator in W1 on 2026-10-16 (C547 closed).*

1. **What it was.** The device page's last tab, Ask the device, was drawn and did nothing, so
   `/run_command` could not retire (C547). Today's Bulk Operation had no v2 home, so
   `/bulk_execute` could not retire (C548). Both were raised by the operator on 2026-10-06. The
   design (docs/NSOT_READS.md, boards A to E with R1 to R5) was signed off on 2026-10-08. It
   gives one engine to two screens and, later, to the Stage 8 agent.
2. **How it was implemented.**
   - **The engine** [git 2999207], `modules/nsot/reads.py`. Each step is declared, and the
     manual names each one:
     - refuse first: every command passes the read-only allowlist whole, and `show tech-support`
       is refused across devices;
     - hold each device while it is read, and skip a held one by name;
     - read through the one sender;
     - mask with `redact_text`;
     - cap each answer, a cut one keeping the SHA-256 of the whole;
     - read concurrently, bounded per network;
     - record every run, refused ones included, as who, when and what.
   - Three network settings come from measurements: the cap (32 KiB), the workers (6) and the
     retention (30 days).
   - **Ask the device** [git 7d0eb12]: one card with one state at a time. A command is checked
     as it is typed. Run is a job, the card busy on itself and listening for `reads`. The answer
     is drawn in place, masked, with "Compare with the last answer".
   - **Show commands** [git 2bb5d83], under OBSERVE:
     - the devices are chosen by filter, and the run is bound to a fingerprint of the match, so
       900 names never travel in a form;
     - the answers are grouped by whole masked answer, the largest group first;
     - Compare shows two devices side by side;
     - saved sets are committed in the network's repository;
     - History has a Show commands kind.
   - **The agent's read tools** [git b4df3d8] ask the same engine "as the agent, for <person>".
     Their own sessions, retries and pool went.
3. **Issues encountered.**
   - The real-browser shot at phone width found the side-by-side answers running past the card,
     and two worded help links on one card.
   - The operator's first real run (2026-10-08) found four more:
     - C577: every device was compared with r1, a reference nobody chose.
     - C578: the first group was green and the others amber, so a differing answer read as
       failing.
     - C579: an empty answer was a blank box.
     - C580: OSPF's Dead Time put every device in a group of its own.
   - The walk W1 found C889 (Compare matches the typed text only) and C890 (one read reported
     0.41 s).
4. **How they were resolved.**
   - The two layout faults were fixed in the build commit.
   - C577 to C580 were fixed the same day on board C2 (eadc5d4, with boards F and G).
   - C889 is kept for after cutover, in Phase 8's input normalisation. C890 is UNKNOWN, its
     measurement named [OPEN_FINDINGS C889, C890].
   - Not done in the build:
     - `reads.expire` on a schedule, a decision;
     - per-platform normalisers, which wait on a measurement;
     - the heavy-command warning's device half, which waits on a CPU reader;
     - the agent's other device-reading tools.
5. **Numbers.**
   - Commits (rule: subjects naming C547 or C548 from 2026-10-07): four, 2999207 (21:19 local,
     UTC−6, 2026-10-07) to b4df3d8 (22:22), 63 minutes of commit time. eadc5d4 (C577 to C580)
     followed the next day. **Not recoverable:** when the build began before its first commit.
   - Tests (`def test` functions at b4df3d8): `tests/test_reads_engine.py` 15,
     `tests/test_ask_the_device.py` 11, `tests/test_show_commands.py` 14,
     `tests/test_agent_reads_through_the_engine.py` 3; 43 in all.
   - Controls, from the commit messages: the engine's five (refusal, hold, masking, cap and
     bound, failing 5, 2, 2, 1 and 1 tests), Ask's three, Show commands' four, and the agent's
     two.
   - Findings: C547 and C548 closed. C577 to C580 found and fixed. C889 and C890 open.
   - On the host, C548's condition was 21 runs across more than one device in the reads store,
     the newest 2026-10-13 across 5 devices [OPEN_FINDINGS C548].
   - **Estimate versus actual.** No forecast was made for this sub-task. Section 11 of the plan
     forecast "operations made whole on a screen" from 7.1, about 11 commits each. An engine and
     two screens took four commits, plus one revision.
6. **Where it left the product.** One engine answers every read-only question a person or the
   agent asks a device, refused, held, masked, capped and recorded the same way. Today's bulk
   commands left at 7.8 (2026-10-15). `/run_command` goes with today's device page (P7-22).

#### 7.3 — Reload (P.14): walked on r6 in W2, and quiet in W3

*Written 2026-10-17, the turn after W3's results were recorded (5c181256), from git, CUTOVER row
68 and the register. The build is in 7.D's six cutover blockers entry (below); this entry is its
real runs and what they found. Host times are UTC; commit times are local (UTC−6).*

1. **What it was.** P.14's plain form, decided 2026-10-01 (8ce8f973): a device boots the startup
   it holds, gated, from the device page's Actions. It was built 2026-10-10 as the sixth cutover
   blocker (4cf33e02). This sub-task is its first real runs on the host and the fixes they
   forced.
2. **How it was implemented.** As built:
   - a preview job reads the device and judges six gates by name: running against startup, its
     golden and intent, startup carrying Mercury's credential, the boot image, no holder, and the
     blast radius from committed intent and this host's subnets;
   - the run declares its planned-restart window before it sends anything, reloads, waits within
     the platform's measured bound, verifies the device runs what it ran, and records it (History's
     Reloads) [CUTOVER row 68].

   The walks then changed four things:
   - **The startup gate** (C881, 4e670a36): `roundtrip.startup_is_running` strips `show
     startup-config`'s "Using N out of M bytes" header, and reconciles certificate storage
     through the one device-owned definition. `dir nvram:` is read only when startup holds a
     pointer.
   - **A planned window is quiet** (C1025, 977006fa):
     - `GrafanaIntegration.put_silence` is Mercury's one Grafana write;
     - declaring a window sets two silences until its end plus `SETTLE_SECONDS`, 1140 (W2's
       measured 454 s for telemetry's no-data to clear, times 2.5);
     - inside the window Needs attention draws no row, and the header reads "restarting as
       planned".
   - **The restart is found, and the record committed** (C1026, C1027, 977006fa):
     - each restarts read also keeps the newest `sysUpTime` sample per device, so a restart
       between two reads is found;
     - the reload record is committed through `repo.commit()` (`Source: reload`).
   - **Grafana's writes are recorded and drawn** (fecab2f7): a silence is read back and expired
     by id, and drawn under History's "Grafana writes". A reload whose silence failed is never
     green. **Each alert is judged by its own device** (C1109, 5c181256), so another device's
     live alert no longer raises a restarting device's silenced ones.
3. **Issues encountered.**
   - **W1, section I (2026-10-16):** the reload was refused on r6 by C881 (A). Startup keeps a
     C8000v's PKI certificates as `nvram:` pointers, so "4 line(s) differ" followed a successful
     Persist [OPEN_FINDINGS C881].
   - **W2, steps 54 to 58, on r6** [CUTOVER row 68]:
     - the preview at about 00:05Z on 2026-10-17, every gate passing;
     - the reload pressed at about 00:06:47Z, its window declared before it, until 00:27:47Z;
     - the device answered after 452 s, and "Reloaded and verified" at about 00:14:26Z;
     - the host key was kept, which measured C941: a C8000v keeps its SSH host key across a
       reload.

     The walk found three B rows: C1025 (the window silenced nothing, so Needs attention raised
     CRITICAL "r6 is not answering" and Grafana fired four alerts); C1026 (no "Restarted as
     planned" on History); C1027 (the reload's record was never committed while the header said
     "in sync").
   - **Fixing them:** C1089 (UNKNOWN): Mercury's Grafana service account was a Viewer, and a
     silence needs an Editor. And C1088, C1090 and C1091 (C).
   - **W3, 2026-10-17, 05:16Z to 06:18Z on fecab2f79e:** r6 returned at 05:58:03Z, its restart
     in the record, planned, at 05:57. That explained C677's missing restart of 2026-10-09 as
     C1026's cause. But during the settle period Needs attention raised CRITICAL "2 alerts began
     together (1 of 2 silenced)", then "4 alerts (3 of 4 silenced)", until 06:05: C1109 (B). s3's
     live discards alert began within the same 360 s, and the hold was judged per onset group
     [OPEN_FINDINGS C1109, C677].
4. **How they were resolved.**
   - C881 was fixed and verified on r6 (4e670a36).
   - C1025 to C1027 were fixed (977006fa) and walked at W3's reload.
   - C1089 was measured: the operator raised the account to Editor. A silence was set, read back,
     expired and read again on the host at 04:13Z, after fecab2f7's deploy.
   - C1109 was fixed (5c181256). Its first real run is the next planned reload.
   - C941 and C677 were closed by measurement. C1018 was measured in W3, step 7: a Reload preview
     cancelled before it draws leaves no In progress entry.
   - C1088, C1090 and C1091 are C, after cutover.
5. **Numbers.**
   - Commits (rule: subjects naming Reload, P.14, or a finding above, from the build on): five.
     4cf33e02 (00:29 local, 2026-10-10), 4e670a36 (20:00, 2026-10-15), 977006fa (20:40,
     2026-10-16), fecab2f7 (22:04) and 5c181256 (00:37, 2026-10-17). Today's bulk reload left
     with 3c3b1c78, which is counted under 7.8.
   - Tests (`def test` functions): `tests/test_reload_v2.py` 24 at 4cf33e02 and at 6ce34f13;
     `tests/test_reload_certificate_storage.py` 15 at 4e670a36; `tests/test_planned_restart_quiet.py`
     24 at 977006fa, 32 at fecab2f7, 37 at 6ce34f13.
   - Measured on the host: r6 answered 452 s after the reload (W2); telemetry's no-data cleared
     within 454 s, the basis of the 1140 s settle margin.
   - Findings: C881, C941, C1025, C1026, C1027, C1089 and C1109, plus C1088, C1090 and C1091.
     That is ten for five commits, against section 11's "a finding per commit" for operations
     made whole.
   - **Estimate versus actual.**
     - The build's forecast was 2 to 3 h a blocker. It took about 1 h 40 min (the six blockers
       entry).
     - Section 11 forecast about 11 commits an operation, from 7.1. Reload took one commit to
       build and four to make its real runs right: five.
     - The findings rate matched the forecast's. They came from the walks, not the build.
6. **Where it left the product.** A reload on v2 is gated, declared before it acts, silent in
   Needs attention and Grafana through its window and settle period, found in the restart
   record, and committed. It was walked twice on r6. C1109's fix awaits its first real reload.

#### 7.3 — Where it stands, 2026-10-16 (not closed)

*Written 2026-10-16 for the burn-down's P7-09, from the plan's section 11, CUTOVER's rows and the
walk W1's record.* 7.3 does not close yet. **Corrected 2026-10-17:** the sentence below that
revert and retry have not run on the host is wrong. They ran on v2 on 2026-10-05 and 06
(docs/THROWAWAY_SESSION.md, Part 6: Retry lifted the block, sending nothing; Revert committed
93e788b, `Source: revert`). The sentence followed CUTOVER row 52, which still reads "revert and
retry not yet run"; the burn-down's W4 row reconciles it.
- **What section 11 listed as left:**
  - Ask the device: built and walked (above).
  - Reload (P.14): built 2026-10-10 as one of the six cutover blockers (7.D, below). In W1 it was
    refused on every C8000v by C881, which is fixed and verified on r6. Its walk is in W2
    (CUTOVER row 68).
  - Adopt's screen: built (board G, 2026-10-10), not run on the host. Its first real run is W3.
- **The real runs still owed:** revert and retry have not run on the host (W3, CUTOVER's seed,
  revert and retry row). Restore, seed, retire, capture, persist, rotate and deploy are walked
  (CUTOVER).
- **7.3 closes** when W2's reload and W3's adopt, revert and retry have run.

#### 7.3 — Where it stands, 2026-10-17 (not closed)

*Written 2026-10-17 from CUTOVER's rows, docs/walks/W4.md, the burn-down and the register.*
- **Done since 2026-10-16:**
  - Reload was walked in W2 and again, quiet, in W3 (the entry above).
  - C342's Drift row was built from its board (ef1ea30e, 2026-10-16).
- **Revert and retry:** run on v2 on 2026-10-05 and 06 (the correction above). W4, section L,
  runs them again on a fresh throwaway, to close CUTOVER row 52 on the same evidence as C148.
- **Left, all in W4** (its script written 2026-10-17, 6ce34f13; not yet walked):
  - adopt's first real run (section E, CUTOVER row 59);
  - C148's acceptance on v2 (sections I to L): onboard, seed, deploy, a deliberate break, its
    rollback, then retry and revert. C148 is one of the three cutover-blocking rows.
- C1122 (C), found writing W4: THROWAWAY_SESSION Part 5.3's break no longer breaks since C506.
  W4 breaks the change a different way.
- **7.3 closes** when W4's sections E and I to L pass.

#### 7.3 — Closed, 2026-10-18

*Written 2026-10-18 UTC from W4's sitting record, CUTOVER rows 52, 58 and 59 and the register's
C148.* W4 was walked on 2026-10-17 from 18:34 to 21:22 UTC, in the operator's browser, through
the v2 interface only; the host ran ac53abf2, then ee452313, e148d321 and 5015b602, each
deployed on the operator's word inside the sitting.
- **Section E, adopt's first real run (CUTOVER row 59):** a throwaway (s6) abandoned, then
  adopted under its first-boot login. Its NetBox preview first failed: the dry run sent its own
  placeholder ids to NetBox, which answers 400 (C1179); fixed with a test that failed first and
  deployed inside the sitting, after which every check passed and adopt completed.
- **Sections I to L, C148's acceptance:** a fresh throwaway (s5) fetched over ZTP and
  onboarded by Verify (~20:36Z); its intent seeded (100% round-trip), its template approved,
  BGP written and deployed (10 lines, verified, BGP Established); broken twice with
  `neighbor … shutdown`, each rolled back and restored (21:06:36Z); then retried and reverted.
  Every operation from the interface. C148, one of the three cutover-blocking rows, closed.
- **What the walk found** was fixed forward the same day, each with a test that failed first:
  the Create button never drawn (C1148), the result card's lines (C1149), every Verify refused
  (C1150), the pending causes in words (C1151), the NetBox dry run (C1179), the manifest left
  dirty by adopt and Verify (C1180); and after the sitting the Bs it raised (5c55845a,
  81258207, 00871987, 4f93b941, 1d772db7: onboarding, page and intent words, one owning
  network per Kea, ZTP's record in the Kea owner's repository).
- **Its v1 routes are removed** (P7-24 f60cd16e, P7-25 9bfc0eb4, 2026-10-17): today's persist,
  rotate, retire, seed, revert and retry JSON routes, the deploy and onboarding wizards and the
  pending banner, each tagged first.

7.3 is closed. Stage 7 has not finished, so no forecast is checked or made here.

### 7.4 — Devices › Save (C593; the first of 7.4's fleet actions)

1. **What it was.** Today's Devices page offered Save All, a whole-network capture that can earn a baseline. v2 had none (C593, raised by the operator walking C553). Board C ("one Save does both", approved 2026-10-04) made it one operation: each chosen device saves its running config to startup, the startup is read back, and the running config is recorded as its golden, one commit for the batch. Board A gave the Devices page a selection bar whose Actions carry it.
2. **How it was implemented.** It is built from two operations that exist, never a third copy: persist's device-side save and read-back (`onboard.persist_on_device`, its record `_record_native_persist`, its device checks and hash now shared as `persist_op.row_checks`) and capture's read and record (`routes.golden._capture_entry`, `repo.save_golden`). `modules/nsot/save_op.py` plans from stored records only (the inventory, the hourly startup check, the reachability reader, the holds) and runs as a job. Each device runs on its own worker, which holds it, saves it, reads it back and reads its running config, then releases it; one commit follows, `Source: save`. `modules/save_page.py` shapes the plan, running and result cards. The Devices page gained the bar and a Startup column; the manual gained a How it works page with its diagram and the Devices page's new sections.
3. **Issues found** (all in this build): the job thread's hold did not cover a worker's session, because `device_ops.may_write` is per thread, so the real save would have been refused (found by the test asserting the save was held); `save_golden` refuses a whole batch for one device the manifest lacks (C597); board C's lead count, "not saved: startup differs", is measured by nothing (C596); the running card would never have redrawn, because v2's client relayed no `save` key (found by the subscription check); a form with no `method` is read as a GET by the reachability check.
4. **How they were resolved.** Each worker holds its own device. Save leaves a device the manifest lacks out, by name, before anything is sent; C597 itself (Capture and today's Save All) is registered UNKNOWN, its measurement the operator's, since the agent's hook refuses that read. The summary draws only what is measured ("accounts in startup"), and C596 asks the operator for a capture of the two `!` header lines on r2 and s1. The relay was added. The form carries `method="post"`.
5. **Numbers.** One commit, the code and its records together. Tests: 27 in `tests/test_save_v2.py`, three in a real browser. Eight controls, each failing its aimed tests; the eighth was written because the seventh first passed (the job's own hash re-check had no test). The whole suite ran once before the gate, with six population checks failing on declarations this build owed. Findings: C593 closed, C596 and C597 added. **Estimate versus actual:** no forecast was made for this sub-task, and its time is Not recoverable (no start was recorded). It is the first fleet action, so it is the basis 7.4's next ones are forecast from.
6. **Where it left the product.** Devices › Save replaces today's Save All on v2, and a record without a save is offered only by the device page's Capture. Next are the C553 walk on v2 (the operator's) and the capture C596 needs. 7.4's other rows on board A (Edit intent for N, Apply the profile to N) are not drawn until their operations exist on v2.

**Added 2026-10-09: C601.** The operator found the whole network's Save took no baseline. It committed `Source: save`, and the baseline decision wants one only for `save_all` (or two changed goldens), so the claim in point 1 above was false as built; the tests had asserted the commit and every outcome and never a baseline. Fixed the same day: the whole network saved together is `Source: save_all`, judged by measurement as today's Save All is, and the result card says earned or why not.

### 7.4 — Several devices from the Devices list: Plan a deploy, Change a setting, Adopt (boards B, D and G)

*Written 2026-10-17 from git, CUTOVER's rows 42, 54 and 59, and the register. Built 2026-10-10 in
four commits within 73 minutes, after the six cutover blockers. Two were walked in W1.
Adopt's first real run is W4's.*

1. **What it was.** Three of 7.4's rows had no v2 screen. Boards B, D and G were signed off on
   2026-10-04 (canvas v32):
   - deploying several ticked devices opened today's wizard (the `deploy_plan` gap);
   - bulk intent was reached only by curl and `scripts/nmas-bulk-intent`;
   - adopting a device the tool did not build had a backend (7.3's adopt, steps 1 and 2) and no
     screen.
2. **How it was implemented.** Each screen is drawn over a core that already existed:
   - **Plan a deploy for the ticked devices** [git d8651d0a]: the batch Apply's page gains the
     scope `intent`, the whole committed intent. There is one rollout order, one confirm bound
     to every device's capture and command hashes, and the one deploy job, which stops after
     repeated failures. The Devices selection bar opens it. Mode B removals are not offered in a
     batch (merge-only, said on the page).
   - **Change a setting on (N)…** [git 8250677d]: the change is typed as settings (path, holds
     now, becomes).
     - The preview leads with counts, draws the refused devices with both operands, and groups
       the accepted by rendered effect, each device's intent diff inside.
     - The apply is one commit as a verified person, bound to the preview's hash, and offers
       Plan a deploy for exactly the changed devices.
     - `routes/templatize.bulk_plan_of` and `bulk_apply_of` are the one core for the JSON
       routes and the page.
   - **Adopt a device…** [git f09ac7c9, 83fbb5ad]:
     - the preview reads the device over the supplied login and sends nothing;
     - the confirm is a verified person's, bound to the preview's fingerprint, with the password
       typed again and never carried from the preview;
     - `adopt.apply` runs as a job on the one stepper;
     - the result finishes as board G does: Seed <device>'s intent…, then Export the
       break-glass record….
3. **Issues encountered.**
   - **Found building:**
     - C643 (A): Adopt's first card ended at "adopted", short of board G's finish.
     - C644 (A): Help's index still marked thirteen operations built on v2 as today's.
   - **Found by W1** (2026-10-16, CUTOVER rows 42 and 54):
     - C883 (B): Plan a deploy said "The batch is running…" before any confirm. A CSS rule
       overrode `hidden`, and C602's browser test had read the class.
     - C888 (C): Earlier and Later took about 6 s a press, and the rollout order was in no
       hash, so a device missing from `order` was silently not deployed.
     - C905 (R4): a request for drag and drop.
     - C887 and C891 (C), and C904 (R3): Change a setting should pick its path from a list.
   - **Found fixing C881 and C886:**
     - C913 (B): Adopt's persist preview showed C881's false differences on a C8000v.
     - C923 (B): Adopt's card drew no lines.
     - C930 (B): Adopt's sentence left out the monitoring profile's lines.
   [OPEN_FINDINGS, by ID]
4. **How they were resolved.**
   - C643 and C644 were fixed the same night (83fbb5ad).
   - C883, C888 and C905 were fixed together (12a1a310). One global `[hidden]` rule was added.
     The confirm now refuses any order that is not exactly the confirmed devices, each once,
     naming both sides, and the order is recorded in the job and the receipts. C883 was
     confirmed in W2, step 6.
   - C913 (7cd6b266), and C923 with C930 (f208e393), were fixed before Adopt's walk.
   - C887, C891 and C904 are kept for after cutover. Two board B deviations are logged in
     STANDING_APPROVAL_LOG (the order is in no hash; a grip the board does not draw).
5. **Numbers.**
   - Commits (rule: the build commits named above and the fixes that name their findings):
     - the build: four, d8651d0a (00:39 local, UTC−6, 2026-10-10) to 8250677d (01:52), 73
       minutes of commit time. 8250677d is shared with Templates › Coverage.
     - the fixes: three more, 12a1a310, 7cd6b266 (shared with C884 to C886) and f208e393, on
       2026-10-15.
   - Tests (`def test` functions at the commit): `tests/test_adopt_v2.py` 10 at f09ac7c9 and 11
     at 6ce34f13; `tests/test_bulk_intent_v2.py` 8 at 8250677d. The batch deploy's tests were
     added to `tests/test_devices_v2.py`. f09ac7c9's message counts Adopt's as 11, by case.
   - Walked on the host in W1:
     - steps 13 to 15: Change a setting on s1 and s2;
     - steps 13 to 18: one batch deploy to both, Done, verified [CUTOVER rows 42, 54].
     Adopt has not run on the host.
   - Findings: C643 and C644 in the build. C883, C887, C888, C891, C904 and C905 from W1. C913,
     C923 and C930 from later fixes.
   - **Estimate versus actual.** Section 11 forecast operations made whole on a screen at about
     11 commits each, from 7.1, and "between half and all" of that because most were whole on
     the server.
     - Measured: three operations in four build commits, and seven with the fixes the walk and
       later builds forced. That is about 2.3 commits an operation, under the forecast's low end
       of about 5.5.
     - The forecast's own reason holds: each screen drew a core that already ran. The 7.1
       multiplier, taken from operations being made whole on the server, overstates screens
       over finished cores.
6. **Where it left the product.** Several ticked devices are deployed, changed as settings, or
   adopted from the Devices list on v2, each through the core today's routes used. Adopt's first
   real run is W4's (section E).

#### 7.4 — Where it stands, 2026-10-17 (not closed)

*Written 2026-10-17 from section 8's 7.4 row, CUTOVER and the burn-down.* 7.4's row asks for nine
things. Each is built on v2:

| 7.4's row | Where it is written | Run on the host |
|---|---|---|
| The bounded list and selection | 7.D step 4, part one (2026-10-01); the selection bar with Save (C593) | yes |
| Batch deploy | the entry above; the batch Apply as P.9 (d2) | W1 |
| Bulk intent | the entry above | W1 |
| Save All | Devices › Save (C593, C601) | W1 (Save All earned `baseline/20261016T010219Z`, CUTOVER row 44) |
| Onboard (static, DHCP, ZTP by MAC) | 7.D's six cutover blockers | **no** (CUTOVER row 58: W4, sections C and I) |
| Adopt | the entry above | **no** (CUTOVER row 59: W4, section E) |
| Retire | 7.3 | yes (r5, 2026-10-04) |
| Networks | 7.D's six cutover blockers | W2 (CUTOVER row 62) |
| The inventory source | 7.D's six cutover blockers | W2 (CUTOVER row 61) |

- The pending device's page and Save's screen go to W4 for their board comparisons (C650; the
  burn-down).
- The 900-device screens and the inventory-source switch are 7.10, after cutover (D3).
- **7.4 closes** when W4 has run onboarding and adopt.

#### 7.4 — Closed, 2026-10-18

*Written 2026-10-18 UTC from the same record as 7.3's close.* The two rows the table above left
"no" were run in W4 on 2026-10-17:
- **Onboard** (CUTOVER row 58): static, s6 created through v2's Add device with its first-boot
  config revealed (section C), then abandoned from its pending page and adopted (E); ZTP by
  MAC, s5 fetched over ZTP and onboarded by Verify on its pending page (sections G and I).
- **Adopt** (CUTOVER row 59): section E, its first real run.
- The pending device's screen and Save's go to C650's records (7.D); the 900-device screens and
  the inventory-source switch stay 7.10's, after cutover (D3).

7.4 is closed. Stage 7 has not finished, so no forecast is checked or made here.

### 7.5 — History: the record, read and acted on in one place

*Written 2026-10-17 from git, CUTOVER, the register and the plan's sections 11 and 13. History's
parts closed over sixteen days without an entry of their own. Its one timeline (C369, board D)
and the break-glass record have entries in Part I. Remote set-up has its own entry, below.*

1. **What it was.** Section 8's 7.5 row: commits by actor and source, with how many carry a
   verified identity and the record's known misstatements drawn beside that claim; baselines
   with their reasons; re-applying one; the remote. Section 13 (the operator, 2026-10-04) added
   historical querying, History › Query, with mockups first. Today's Git tab, Baselines and
   Remote card were to retire behind it (P7-21).
2. **How it was implemented.**
   - **The page** [git 984a0d3c, 2026-10-01]:
     - the remote's one sentence and Verify and Push now, each busy on itself;
     - Commits from one bounded `git log`, filtered by git, each row saying who, how that was
       established, and what the commit earned, with a known record exception drawn beside it;
     - Baselines from the baseline-usability reader, with what each earned or why it was
       withdrawn.
   - **Every per-device record** declared and read [git 5f373de4, C359], then one timeline
     (C369) [git 7acf692e].
   - **Re-apply a baseline** [git ec1f11b3, 2026-10-10]: the page is the preview, through the one
     restore plan. The confirm starts a device Restore's job with exactly the devices it
     confirmed, each computed again.
   - **Reveal a version** [git 74b50a3d]: drawn unmasked in place for a person, recorded before
     the text is drawn. Later, one Reveals view for every reveal (C837) [git fcd1e4f6].
   - **The identity line** [git dbc423cf, ba4c158a, 2026-10-11]: "N of M commits in this window
     carry a verified identity", counted by each commit's `Actor-Verified` trailer, once per
     sha, with a filter keeping the others (board HistoryIdentity, under the Phase 7 mode).
   - **The Authorisations tab removed** [git 19010c2e, C708]: the Oxidized freshness gate it
     recorded had gone in Phase 3, and no network held a record.
   - **History › Query** (section 13; C667, steps 5a to 5f, 2026-10-11) [git 67d52bf7, 55793c01,
     c6725809, 7f56d12b, 2e45ab91, 482ad26d]:
     - the questions of boards A to C: syslog by device, metrics, CPU and memory, routing
       neighbour changes, restarts, telemetry rates;
     - each question's query editable;
     - saved views with pinning, shared by a network's people.
     The builders for asking your own came on 2026-10-15: logs (board F3) [git 1665062d] and
     metrics (board E3) [git cd0d499a].
   - **Remote set-up** (C631): its own entry, below.
3. **Issues encountered.** The main ones [OPEN_FINDINGS, by ID]:
   - The identity line's walk on the host (2026-10-11):
     - C685 (B): a Save All's commit was counted twice, once for each of its two History events;
     - C686 (B): three Save All commits of 2026-10-09 read as not verified. Save's job ran on a
       thread with no identity.
   - C708: a tab that could only ever say none.
   - C720: Ask your own did not fit half a screen.
   - Building F3 and E3: C817 to C822, C825 to C827 (Save refused every logs view, a 500 on a
     network without Loki, the brand word) and C828 to C831.
   - C837 (B): reveals were recorded and drawn nowhere.
   - C944, C945 and C957: History's words when a network has no repository yet.
   - **From W2**, the operator's B2, B6 and B8:
     - C1024: read-only operations recorded "unauthenticated";
     - C1028: a network's History drew another network's records;
     - C1030: the NetBox import was missing from History.
4. **How they were resolved.**
   - C685 was fixed: each commit is counted once. The walk then read 42 commits in 7 days, 38
     of them verified.
   - C686 was fixed in `capture_job.start`, which now carries the starting request's identity.
     The three commits stay as they are, and the line counts them as not verified, which they
     are.
   - C708, C720, C817 to C821, C825 to C827, C837, C944, C945 and C957 were fixed.
   - C1024, C1028 and C1030 were fixed (202ecb26, b9fe9c42, 24bf6922) and walked in W3.
   - Open: C822 and C828 (B; outside the burn-down's three cutover-blocking rows), and C829 to
     C831 (C).
5. **Numbers.**
   - Commits (rule: the commits named in point 2, Remote set-up's excluded, and the W2 fixes in
     point 4): 23. They run from 984a0d3c (21:44 local, UTC−6, 2026-10-01) to 24bf6922 (21:01,
     2026-10-16). c6725809, fcd1e4f6, 202ecb26 and 24bf6922 are shared with other work.
     **Not recoverable:** the hours. The commits interleave with everything else in those
     sixteen days.
   - Tests (`def test` functions):
     - `tests/test_history_v2.py`: 21 at 984a0d3c, 26 at 6ce34f13;
     - `tests/test_reapply_v2.py`: 8 at ec1f11b3 (its message counts 11, by case);
     - `tests/test_golden_reveal_v2.py`: 4 at 74b50a3d;
     - `tests/test_history_identity.py`: 5 at dbc423cf.
   - **Walked on the host:**
     - W1: the reveal (steps 7 and 8, CUTOVER row 46) and Re-apply (steps 40 and 41: all nine
       devices "already as the baseline holds it", row 45);
     - W2: saved views (steps 26 to 29, C667 closed), and the remote (rows 49 and 50);
     - W3: the remote (row 48 closed), and History as the network's own.
   - Fidelity records exist for History, its Query tab, the metric view and both Ask your own
     builders. Re-apply's page goes to Stage 7's tail (5e1413d0).
   - **Estimate versus actual.** Section 11 was written on 2026-10-02, after the page's first
     commit. It listed two items left for 7.5: C83's subjects and the remote's connect.
     - The connect took one commit (Remote set-up).
     - History › Query was required two days later and was never forecast, nor were the v2
       homes for Re-apply and the reveal.
     - So most of this entry's work had no forecast to check against.
6. **Where it left the product.** History is where the record is read (commits with their
   identity, baselines, reloads, NetBox, Grafana writes, reveals) and where it is acted on
   (Re-apply, reveal, the remote). Its Query tab answers the questions of section 13 from
   Prometheus and Loki.
   - **Left:** section 11's "C83's subjects". The register fixed C83's producers on 2026-09-27.
     History draws what each commit earned from its tag and decision trailer, not from its
     subject (984a0d3c). `modules/nsot/record_exceptions.py` lists no C83 entry for the older
     "golden: baseline" subjects (read 2026-10-17).
   - Whether that meets the row is not recorded, and no burn-down item carries it. P7-21 removes
     today's Git tab, Remote card and Baselines.

### 7.5 — History › Remote set-up… (C631)

*Backfilled 2026-10-16 from git and the register. Closed 2026-10-10 (UTC) in one commit. Not
run on the host: its walk is W2, because a real run writes to GitHub, which is the operator's
stop.*

1. **What it was.** The remote's set-up had been decided "STAYS, CLI only" through
   `scripts/nmas-remote`, a command that never existed. The cutover survey found it (C631). Its
   acts are gated on a verified person, which a host command cannot carry. Without a screen,
   after 7.8, connecting a remote, the write probe and acknowledging publication would have
   been requests made by hand.
2. **How it was implemented.** History's header opens a card, Remote set-up…
   (`routes/remote_v2.py`, `modules/remote_setup.py`). It calls the same `modules/nsot/remote.py`
   functions as today's routes:
   - Connect;
   - Run the write probe, each check drawn and masked;
   - What a first push publishes: counts and fingerprints, never a value, with a typed
     Acknowledge bound to what was shown;
   - Turn on automatic pushing, offered only after a push.
   The choice was logged in docs/STANDING_APPROVAL_LOG.md under the Phase 7 operating mode. It
   revises the operator's decision 8 of 2026-10-05 [git 3cbd74a].
3. **Issues encountered.**
   - C636: the set-up took its SSH alias, owner, repository, branch and key path as typed, and
     the alias reaches `ssh -T` and git's remote URL as an argument.
   - C637: History's header told a person to "see today's Git tab" for uncommitted paths.
4. **How they were resolved.**
   - C636 was fixed at the one home both entry points share. `remote.adopt` refuses a field that
     is not one token of its shape and writes nothing.
   - C637 was fixed: the header names the first five uncommitted paths and how many more
     [OPEN_FINDINGS C636, C637].
5. **Numbers.** One commit, 3cbd74a (21:26 local, UTC−6, 2026-10-09). 13 tests in
   `tests/test_remote_setup_v2.py`. Five controls, each failing its test: the typed words not
   compared, the shown fingerprints not passed, the name not escaped, auto-push offered before a
   push, and the old words back. Findings: C631, C636 and C637 closed. **Estimate versus
   actual:** no forecast was made. Against section 11's 7.1-based rate for operations made whole
   on a screen (about 11 commits each), it took one, over functions that already existed.
6. **Where it left the product.** Every remote act has a v2 home for a verified person. Today's
   connect route left at 7.8 (2026-10-15).

### OBSERVE — Logs (C652)

*Backfilled 2026-10-16 from git and the register. Closed 2026-10-10, walked on the host the same
day.*

1. **What it was.** The operator, 2026-10-10: the sidebar's Logs "should take you to the
   queryable logs as approved on the canvas mock up, not the app's own logs". The approved view
   is History › Query's board C, AskLogs ("Syslog by device"). Nothing drew it.
2. **How it was implemented.**
   - **Measured first, on the lab's Loki** (read-only): 3,054 lines in 24 h. Counts took 0.45 s
     for a day, 1.4 s for 7 days and 9.4 s for 30 days, and a 31-day query was refused. So a
     120-day view asked per request was not an option.
   - **A reader**, `logs-summary`, counts each UTC day once by device and mnemonic, with the
     heartbeats left out. It fills the past within the network's `logs_retention_days`, a
     setting declared for this.
   - **`/v2/logs`** draws the devices by line count. Its range says what the store can hold. A
     device opens to its filters, its trend and its lines from Loki, at most 30 days asked,
     masked.
   - Mercury's own log stays in Settings › Installation › Diagnostics [git e9d4fbe;
     OPEN_FINDINGS C652].
3. **Issues encountered.** The walk on the host found two:
   - the reader's first read took 71 s, of which the search for the store's first line took
     38.8 s, walking forward from 760 days back;
   - Newest showed each device's newest line of any severity in a table of errors.
4. **How they were resolved.**
   - The search walks back from now and stops at the first empty window: three queries for the
     lab [git e112246].
   - Newest follows the severity asked [git 65503e6].
   - The lab's Logs retention was set to 730 days through the settings write path.
5. **Numbers.**
   - Commits (rule: subjects naming C652): five, 2384c35 (15:27 local, UTC−6, 2026-10-10; the
     setting declared, in a commit shared with C649's walk) to d429392 (16:22): 55 minutes of
     commit time.
   - 14 tests in `tests/test_logs_v2.py`, on real captures of the lab's Loki. Four controls: three
     in the build and one in the first-line fix. The Newest fix's commit names no control.
   - docs/fidelity/logs.md compares the page with AskLogs region by region, with 7 deviations
     logged.
   - The walk drew 273 lines at error or worse from nine devices over 30 days.
   - **Estimate versus actual.** Section 11 forecast read-only screens over stored sources at 4
     to 8 commits each, and 8 to 16 h for about 8 of them, so 1 to 2 h a screen. Logs took four
     commits after the setting, in under an hour: the low end of the commits and under the
     hours.
6. **Where it left the product.** The sidebar's Logs is the queryable syslog by device, counted
   by a reader, never per request. The saved views of History › Query are not built.

### Source of truth — DHCP on v2 (C529: steps 1, 2, 3 and 5; open)

*Backfilled 2026-10-16 from git and the register. Built and walked on the host 2026-10-10 to 11
(UTC−6 commit times), with two one-time host steps run and passed. C529 stays open: the confirms
are a person's, in W2, and four NetBox parts are not built.*

1. **What it was.** DHCP had no v2 screen, and a reservation could only be made by hand on the
   host (the operator, 2026-10-06). The operator approved boards A to D (canvas v59) and
   decided:
   - DHCP moves to SOURCE OF TRUTH;
   - Mercury writes its own files, applied by `config-reload` and read back;
   - one careful host step moves every hand-written subnet into those files.
2. **How it was implemented.**
   - **Step 1** [git 4f9a699]: a reader asks each network's Kea through its Control Agent every
     five minutes, both families. The read-only page draws board A (Subnets, Leases,
     Reservations, Exclusions).
   - **Step 2** [git ae306de]: a reservation is added, changed and removed. Each is previewed
     against Kea, confirmed by hash as a verified person with a reason, and written to Mercury's
     file for its subnet. Kea's own check tests it, then it is reloaded, read back everywhere Kea
     holds reservations, and committed. A one-time host step gave each subnet its file.
   - **Step 5** [git 713126c]: the one-time host step that moved Kea's subnets into Mercury's
     files. It is proved by Kea's configuration, reservations and leases compared before and
     after, equal in both families.
   - **Step 3** [git 2fbff36, a62b6f8, 9f9017a]: board C's subnet edit, add and remove, and board
     D's exclusions and conflicts, through one write path.
   - **Measured first:** Kea's answer for an address a pool change strands. A throwaway
     kea-dhcp4 2.4.1 ran in a network namespace, with the live Kea untouched. The holder's
     renewals go unanswered until its lease expires, which with the lab's 365-day leases is up
     to a year. Board C's preview says so.
3. **Issues encountered.**
   - C660: the reader counted only a subnet's own reservations.
   - C680: step 2's Update-page check read the pre-move shape and asked again for a step that
     was done.
   - C681: each lab host start left another IPv6 lease. It was found while proving step 5.
   - Kea stores an empty IPv6 hostname as ".".
   - Beside the build, C679: `nmas-deploy --wait`'s bound was no longer from a measurement.
4. **How they were resolved.**
   - C660, C680 and C679 were fixed the same day. C681 closed on 2026-10-13, with the lab hosts'
     DHCP client pinned to its IAID.
   - The "." hostname is read as none.
   - Not built:
     - NetBox's virtual address beside intent's gateway;
     - NetBox's VLAN name for a new prefix;
     - NetBox's addresses as a conflict source;
     - a conflict's Needs attention row.
   [OPEN_FINDINGS C529, C660, C679, C680, C681]
5. **Numbers.**
   - Commits (rule: subjects naming C529 or C660 from 2026-10-10): 13, 4f9a699 (20:11 local,
     UTC−6, 2026-10-10) to 67b9f60 (14:45, 2026-10-11). Two of them are shared: 65f9f91 (the
     overnight morning report) and 787d9b3 (C679).
   - Host steps: step 2, 7 of 7 PASS (10:58 UTC, 2026-10-11); step 5, 9 of 9 PASS (19:49 UTC, CI
     #640).
   - **Not recoverable:** the hours. The span is about 18 h 34 min of wall time, overnight, and
     interleaved with Topology and 7.8.
   - Tests (`def test` functions at 67b9f60): `tests/test_dhcp_v2.py` 21,
     `tests/test_dhcp_reader.py` 9, `tests/test_dhcp_reservations.py` 26,
     `tests/test_dhcp_subnets.py` 29, `tests/test_dhcp_exclusions.py` 10; 95 in all.
   - Findings: C660, C679, C680 and C681, all closed.
   - **Estimate versus actual.** Section 11 counted DHCP among the read-only screens (4 to 8
     commits). Four days later the operator's decision of 2026-10-06 gave it writes and two host
     steps. It took 13 commits, about twice the upper end. The forecast was made of a different
     piece of work, and no re-forecast after the decision is recorded.
6. **Where it left the product.** Mercury owns every Kea subnet and reservation through its own
   files, each change previewed, confirmed, read back and recorded. The first real reservation
   and the confirms are the operator's (W2). Boards L and M (discovery and serial
   pre-provisioning) and the lease lifetimes (E19) followed as separate items.

**Added 2026-10-17.** The confirms were not in W2 or W3. They are W4's section D, on a test
subnet. Writing that section found C1121 (B): board C's confirm never carried the pool's
description, which the preview's hash includes, so every Add or Edit with a description typed
was refused as "moved since". No route test had posted that confirm.
- Fixed in 6ce34f13. A test now renders the real confirm form and posts its hidden fields back.
- The five DHCP test files hold 124 `def test` functions at 6ce34f13, against 95 at 67b9f60.
- C529 stays open until W4's section D passes.

### Monitoring on v2 — the fleet page

*Backfilled 2026-10-16 from git, the register and docs/TESTING.md. The page's own commits ran
2026-10-01 to 2026-10-05. It has no fidelity record yet (`monitoring.html` is in
`tests/test_board_fidelity.py`'s UNCHECKED).*

1. **What it was.** `/v2/monitoring` first opened on Coverage (P.9 (d1)), and Coverage's cells
   explained nothing (C286). The brief agreed that Monitoring opens on the fleet's dashboard.
2. **How it was implemented.**
   - **The fleet dashboard** [git 651acd2]: the page draws the dashboard that
     `grafana_fleet_dashboard_uid` names, through the device page's own renderer (one
     `panel_grid` macro), with a selector over every dashboard Grafana holds. Coverage is a tab
     beside it.
   - **Two tabs removed** [git ae26bbd]: IP SLA and Heartbeat were never in a mockup.
   - **One range control** [git be5932f]: one macro for the fleet page and a device's tab. A
     refused range is said at the control.
   - **Per network** (P.8 step 8, boards A to E) [git b2eaa2b, 2d2a7b3, 5db178b]: each page reads
     its own network's Grafana, carries the network in its address, and says when Grafana is not
     configured.
   - **The Profile tab** (C566) is the next entry. Today's Monitoring tab left at 7.8
     (2026-10-12).
3. **Issues encountered.**
   - C286.
   - C287: the dashboard roles had drifted a second time. The fleet tests used the original
     device dashboard.
   - C322: the Heartbeat tab measured inside its GET, 7.5 s, with nothing drawn busy.
   - C338: the 390 px sweep's findings.
   - C471: a per-network read of a reader not yet imported answered with Default's store.
4. **How they were resolved.**
   - C286, C287 and C471 were fixed.
   - The roles are now a standing section of CLAUDE.md, and the role tests use each role's real
     dashboard.
   - C322 (the heartbeat's re-measure) and C338 stay open [OPEN_FINDINGS].
5. **Numbers.**
   - Commits (rule: the six above that change the fleet page's behaviour): 651acd2 (02:32 local,
     UTC−6, 2026-10-01) to 5db178b (14:27, 2026-10-05). They interleave with other work, so the
     hours are **not recoverable**.
   - Tests: `tests/test_fleet_monitoring.py` 12 at 651acd2 and 19 at 2d2a7b3;
     `tests/test_readers_per_network.py` 18 at 2d2a7b3.
   - The fleet dashboard's key was absent on the host when read on 2026-10-01. Whether and when
     it was set there is **not recorded** in the sources read.
   - **Estimate versus actual:** no forecast was made.
6. **Where it left the product.** Monitoring opens on each network's fleet dashboard, drawn
   natively (criterion 8, met). Its board comparison is owed (C650).

### Monitoring › Profile — a profile change carried end to end on v2 (C566)

*Backfilled 2026-10-16 from git and the register. Built 2026-10-07 and walked on the host by the
operator the next day (UTC).*

1. **What it was.** v2 could not Propose the monitoring profile, could not bring a stale template
   to the shipped version, and Coverage had no column for the management section. A profile
   change therefore needed today's pages. The operator's rule: a v2 gap is built first. Boards A
   to C were signed off on 2026-10-07 (canvas v80).
2. **How it was implemented.**
   - **Board C** [git 11280e0]: Coverage's Mgmt sources column, and "not rendered" where the
     device's template drops a section, one judgement shared with the plan's "not sent".
   - **Board B** [git 0d45771]: Templates › Bring in the shipped version. It is previewed as each
     bound device's render with and without the shipped file, and confirmed only if both blobs
     are the previewed ones. Approvals are revoked, and the write is one path shared with
     today's editor.
   - **Board A** [git 882cba5]: Monitoring › Profile, with Propose bound to its hash.
   - **The row** [git 24d19cc]: Needs attention names a template that drops a profile section. A
     layout check keeps every table cell inside its card.
3. **Issues encountered.**
   - C565, the day's first: a section the template cannot render was reported as "nothing to
     send".
   - The walk found two more:
     - C568: Deploy missing templates refused every device, because an intent committed before
       a schema key existed did not render;
     - C569: after the deploy, Coverage and Back to Coverage opened today's page. A v2 failure was
       redirected to today's index.
   - **A rule broken:** 882cba5 was committed on top of CI #508's red run. 24d19cc is the forward
     fix, and C567 (the hang with no stack) was recorded.
4. **How they were resolved.**
   - C565, C568 and C569 were fixed the same day.
   - Measured after the walk, all nine goldens against the record taken before: r2 and s1 each
     gained exactly two lines, and the other seven were unchanged line for line [OPEN_FINDINGS
     C566].
5. **Numbers.**
   - Commits (rule: subjects naming C565, C566, C568 or C569): seven, 8f4b3ff (15:29 local, UTC−6,
     2026-10-07) to fb3cf65 (19:59), 4 h 30 min. The four board commits took 45 minutes
     (16:08 to 16:53).
   - Tests: `tests/test_monitoring_profile_v2.py` 5, `tests/test_template_bring.py` 10 at 24d19cc,
     and three more in `tests/test_profile_reaches_the_program.py`.
   - Controls, from the commit messages: 2, 4, 4 and 1.
   - Findings: C565, C566, C568 and C569 closed; C567 recorded.
   - **Estimate versus actual.** No forecast was made. Against section 11's rate for operations
     made whole on a screen (about 11 commits each), it took seven for two operations (Propose,
     Bring in), a column and a row.
6. **Where it left the product.** A profile change goes from Propose to the device on v2. The
   operator's walk proved it on r2 and s1.

### Stage 7 criterion 13 — every gated control drawn from `may` (C738)

*Backfilled 2026-10-16 from git and the register. Closed 2026-10-13 in one commit.*

1. **What it was.** Criterion 13 asks that every control is drawn from what its viewer may do.
   Surveyed by parse, 82 controls on v2 sent a mutating request to a person-gated route, across
   56 templates. 24 of those templates never consulted `may`, and the rest each wired it their
   own way (C738, the operator's overnight list, item 6).
2. **How it was implemented.** One Jinja global, `gate(kind)` (`preview_confirm.control_gate`),
   asks `identity.may`, the gate's own function, once per request and kind. A refused control is
   drawn disabled with its reason on it, never hidden. Every gated control carries the global with
   its route's own kind. The change was one scripted edit of 53 templates, each changed line
   reviewed as its original less the call. The fidelity records of the two board-built screens
   it touched (Topology, DHCP) were compared again [git 00a650e].
3. **Issues encountered.** The gate's first run caught two:
   - a test that pinned a button's exact tag;
   - an import of `markupsafe`, which the lock does not declare.
4. **How they were resolved.**
   - The call brings its own leading space, so a person's page is byte for byte what it was.
   - The global returns an `__html__` string, so no new import is needed.
5. **Numbers.**
   - One commit, 00a650e (01:09 local, UTC−6, 2026-10-13): 62 files, +273 −84.
   - 6 tests in `tests/test_controls_consult_may.py`, its scan with a floor of 80. Two controls
     (the save button without its gate, and with another kind) each fail the scan.
   - Findings: C738 closed.
   - **Estimate versus actual:** no forecast was made.
6. **Where it left the product.** No v2 control decides by itself whether its viewer may use it.
   Every person may in today's mode, so the refused state is drawn only for an unverified or
   service caller.

### 7.6 — Source of truth: Templates, NetBox and Credentials on v2

*Written 2026-10-17 from git, CUTOVER rows 56, 57 and 60, the register and the fidelity records
committed in 5e1413d0. Several parts have their own entries: DHCP (above); Templates › Bring in
the shipped version (Monitoring › Profile); template Edit…, Bindings…, Seed the library… and
NetBox's import and remove (7.D's six cutover blockers); the break-glass record and P.21 (Part
I). This entry is the rest, and the row as a whole.*

1. **What it was.** Section 8's 7.6 row covers four things. Its Templates boards A to C were
   approved on 2026-10-05 (canvas v47).
   - **Templates:** the approval badge saying what it covers and what it does not, revoke,
     bindings, coverage and seed status.
   - **NetBox.**
   - **Credentials.**
   - **Freshness authorisations.**
2. **How it was implemented.**
   - **Templates A to C** [git 58dee3f7, 2026-10-05]:
     - one code path, `modules/nsot/approve_op.py`, which today's routes delegate to;
     - the counts by state, each committed template with its imports, bound devices and
       approval;
     - Approve…, which runs the check on every bound device's captured configuration and names
       every failing line, with the device's own lines apart. Its confirm is bound to the
       fingerprint and to the check as read.
     - Revoke… with its reason.
     - Since then: the table re-reads when anyone approves, revokes, edits or binds, in any tab
       (C516) [git e76b87ec]. Edit…, Bindings… and Seed the library… (7e6efead, 2e89ffc6), and
       Coverage, as a job ranking what to model next (8250677d).
   - **NetBox** [git 65f87c33, 2026-10-09]: import and remove as preview jobs through one core
     with today's routes (`modules/netbox_ops.py`). The confirm may turn writes on (C619).
     Then:
     - Stop tracking instead…, with its own preview and confirm (C954) [git e63dbe57];
     - Remove offered only over an established reach (C932) [git 24bf6922];
     - Mercury's prefixes carry their site (C1010) [git 2f5bac88].
   - **Credentials:**
     - the break-glass record (board 7) and P.21's expiry and health (Part I);
     - Profiles [git 3c582e0f, 2026-10-10]: what each name covers in the resolver's order;
       Add, Edit and Delete, each a verified person's and recorded, never a value;
     - scheduled rotation per profile (C724) [git 8e8c799d, 2026-10-12], through the Rotate
       button's own path, one device at a time, never in the backup window.
   - **Freshness authorisations:** removed, not built. The Oxidized gate they recorded left in
     Phase 3 (C708, under 7.5).
3. **Issues encountered.**
   - C481 (found by the approval build): approval asked the fresh parse for an acknowledgement
     it never carries, so a device with any unmodelled line failed approval, whatever a person
     had acknowledged.
   - C502 and C509: a table's first column, and selects, running past their cards.
   - C645 (A): v2's Delete network did not name the networks taking their logins from it
     (found with Profiles).
   - Writing W2: C933 to C936, NetBox's import count, the write probe's remedy, the removal's
     choices, and a revoked template's edit.
   - W2 (the operator's B1 and B9):
     - C1023: the import showed nothing while it ran, and a second run started;
     - C932: Remove was offered over a `not_reached` reach.
   - C1097: Remove from NetBox is never offered on this lab until six types' cascades are
     measured.
   - Found removing today's NetBox tab [git f764fafd, 2026-10-17]: C1123 (B), v2's removal
     result did not show which objects NetBox refused, nor why.
   [OPEN_FINDINGS, by ID]
4. **How they were resolved.**
   - C481 was fixed in `approval.validate_template`, which now reads each device's committed
     acknowledgement.
   - Fixed, with their commits:
     - C502 and C509 (68cefa45);
     - C516 (e76b87ec) and C645 (3c582e0f);
     - C932 (24bf6922) and C933 to C936 (7981132c);
     - C1010 (2f5bac88);
     - C1023 (cef98d32, every form's submit button) and C1123 (f764fafd, with 7.8's removal).
   - C1097 was demoted to C by the operator: cutover does not need NetBox Remove, and Stop
     tracking covers it.
   - CUTOVER rows 56, 57 and 60 are walked and closed.
5. **Numbers.**
   - Commits (rule: the commits named in points 2 and 4, without cef98d32 and f764fafd, which
     belong to every v2 form and to 7.8): 13. They run from 58dee3f7 (16:02 local, UTC−6,
     2026-10-05) to 24bf6922 (21:01, 2026-10-16). 7981132c, 8250677d and 24bf6922 are shared.
     **Not recoverable:** the hours. The commits interleave.
   - Tests (`def test` functions at the commit):
     - `tests/test_templates_v2.py`: 12 at 58dee3f7;
     - `tests/test_template_edit_v2.py` 16, `tests/test_template_bindings_v2.py` 10 and
       `tests/test_template_seed_v2.py` 5;
     - `tests/test_netbox_v2.py`: 9 at 65f87c33, 28 at 6ce34f13;
     - `tests/test_credential_profiles_v2.py`: 10;
     - `tests/test_scheduled_rotation.py`: 28 at 8e8c799d.
   - **Walked on the host:**
     - Templates, W2 steps 38 and 41 to 50: `cisco_ios/base.j2` revoked and approved again;
       an edit committed, approved, removed and approved back to fingerprint 3036f36bcf76;
       Bindings… committed and undone; Seed the library… on the walk's network [CUTOVER rows 56,
       57].
     - NetBox, W2 steps 16 to 20: create 0, change 13, complete 9 of 9.
     - NetBox again in W3, steps 13 and 20 to 23: "NetBox already matches", confirmed once
       05:43:33Z to 05:45:25Z; Remove not offered, in words; Stop tracking previewed and not
       confirmed [CUTOVER row 60].
     - Credentials › Profiles was opened in W2's findability questions (question 20). No profile
       was changed on the host.
   - Fidelity: Templates 12 same, 8 deviations; NetBox 11 same, 9 deviations [git 5e1413d0].
   - **Estimate versus actual.** Section 11 split this row across both kinds:
     - the NetBox, Templates and Credentials views were "read-only screens", at 4 to 8 commits
       each;
     - the Source of truth writers were "operations made whole", at about 11 each.
     - Measured: Templates took seven commits for a view and five operations (approve, revoke,
       edit, bindings, seed the library), with Coverage. NetBox took four for import, remove and
       Stop tracking. Profiles took one for three operations, and scheduled rotation one.
     - Every part fell under its forecast. The findings came mostly from W2 and from writing its
       script, not from the builds.
6. **Where it left the product.** Every Source of truth task is on v2: templates approved,
   revoked, edited, bound, seeded and measured; NetBox imported, removed or stopped tracking;
   credentials profiled, rotated on a schedule and kept in a break-glass record. Today's NetBox
   tab left at 7.8 (f764fafd). Only DHCP's confirms (C529, W4) are unwalked.

### 7.7 — Settings: each network's own, and the installation's

*Written 2026-10-17 from git, the register, CUTOVER, and the fidelity record committed in
5e1413d0. Settings › Installation (boards F2 to F4) has its own entry under 7.D.*

1. **What it was.** Section 8's 7.7 row: the settings split; the settings held only in files,
   listed; diagnostics. P.8 gave each network its own settings, with Default as the layer the
   others inherit. Boards A to J were approved on 2026-10-05. Today's Settings modal and status
   bar were to retire behind it.
2. **How it was implemented.**
   - **A network's page** [git 837aa81c, 2026-10-05; P.8 step 7a]:
     - each card shows every field with where its value came from;
     - a secret is only "set" or "unset";
     - each group's three-way choice (inherit, its own, not applicable) is previewed key by key,
       confirmed against the preview's fingerprint, and recorded with how the actor was
       verified;
     - Default's cards count who takes their values.
   - **A card's Save and Test** [git fda0c4ee, 2026-10-08]:
     - only changed fields are written;
     - an empty secret keeps the stored one;
     - a group the network inherits is refused, naming its state;
     - the Test draws the service's own answer.
   - **The installation's settings** (F2 to F4, 2026-10-09; 7.D, below). The settings held only
     in files are now listed: Access and identity is read-only, with Record this decision;
     Platforms and roles has a preview, Test and a bound confirm. Diagnostics shows redaction,
     drift checks, what is in flight, and the app's log.
   - **The network picker and Delete this network** (board N, 2026-10-10): 7.D's six cutover
     blockers.
   - **What the modal's removal carried over** (C811, with 18605333, 2026-10-15):
     - each card carries what it drew and refuses a field another person moved since, naming
       both values (R17);
     - the NetBox Test asks with its own auth scheme (C468);
     - the top bar's integrations item says "stale" past its promise;
     - the Monitoring profile card gained its Test.
3. **Issues encountered.**
   - C811 (A for its first two parts): found removing today's modal, by rebasing its property
     tests onto v2.
   - C664 and C666: Installation's empty rows, and the drift check's Last without its age.
     C710: card grids not filling the width. C672: SETTINGS.md gave a false reason for keeping a
     deprecated key.
   - **From W2** (the operator's A1, B7, and a read):
     - C1022: a page's network was lost after its first render;
     - C1029: a deleted network's Settings page stayed live, with Save;
     - C1074: a read re-created a deleted network's folder.
   - From F2 to F4: C615 to C628 (the Installation entry).
   [OPEN_FINDINGS, by ID]
4. **How they were resolved.**
   - C811 was fixed with the modal's removal and walked in W2 (section H, steps 30 to 32).
   - C664, C666, C672 and C710 were fixed (d1d2dec5, f7218646, 065ae214).
   - C1022 (ed75c7ec), C1029 and C1074 (b9fe9c42) were fixed and walked in W3. A deleted
     network's Settings now answers 410, saying when, by whom, and where its data is.
   - Not built: board G's warning on a Default change, drawn as "later" in the fidelity record.
   - P.8 step 9, folding the per-list files, is after cutover (D3).
5. **Numbers.**
   - Commits (rule: the commits named in points 2 and 4, without F2 to F4's seven and without
     18605333, counted under 7.8): seven. They run from 837aa81c (14:22 local, UTC−6,
     2026-10-05) to b9fe9c42 (20:52, 2026-10-16). Four are shared with other work:
     - 837aa81c, with the lab runbook and the throwaway's records;
     - d1d2dec5, with Topology's card;
     - ed75c7ec and b9fe9c42, with every v2 page and History.
     With F2 to F4, 14. **Not recoverable:** the hours.
   - Tests (`def test` functions): `tests/test_settings_v2.py` 15 at 837aa81c and 25 at
     6ce34f13; `tests/test_installation_settings.py` 47 (the Installation entry).
   - **Walked on the host:**
     - W2, section H: C811's Save from two tabs;
     - W2, steps 33 to 40: a network created, chosen, its inventory source set and put back,
       deleted [CUTOVER rows 61, 62];
     - W3, steps 5, 8 to 15 and 38 to 43: a network's page as its own, and a deleted network
       read as deleted.
   - Fidelity: the network page, with the top bar's picker: 9 same, 13 deviations, 1 later.
     Installation's page goes to Stage 7's tail [git 5e1413d0].
   - **Estimate versus actual.**
     - Section 11 named P.8 as "no finished stage of its kind … stated as unknown", so there was
       no forecast for the network page to check.
     - Settings as an operation made whole was forecast at about 11 commits. The network page
       took two (the page, then Save and Test), and the installation's page seven.
6. **Where it left the product.** Every setting is on v2, a network's own or the installation's,
   each change previewed or bound to what it drew and recorded. Today's Settings modal and
   status bar left at 7.8 (2026-10-15). Board G's Default warning and P.8 step 9 are what is left
   of the row.

### 7.8 — The removals, 2026-10-11 to 18 (closed 2026-10-18)

*Backfilled 2026-10-16 from git, CUTOVER's "Removed at 7.8" and the register. 7.8 is open: today's
two pages (`/`, `/device/<ip>`) go last, by rule, once their walks clear (P7-20 to P7-27).*

1. **What it was.** 7.8 removes today's (v1) interface family by family, each only once its v2
   home is on screen. The survey (2026-10-11) ranked the families: no caller first, then the
   smallest change.
2. **How it was implemented.**
   - Each family left in its own commit and was named in CUTOVER's "Removed at 7.8" with that
     commit's date.
   - Each was proved before removal: nothing outside its own page and script named it. Each was
     checked after: its paths are absent from the url_map.
   - The families with data took a restore-point tag (`pre-remove/*`) and an archive host step
     whose read-back must match before anything is deleted (D16).
   - The tests that drove a property through a removed route were rebased onto the core or the
     v2 route that does it now.
   - The AI family went whole (D15, decided 2026-10-05), its shared pieces moved out first.
3. **Issues encountered.**
   - Found by the survey:
     - C683: the backup store was still read by v2's intent editor and bulk intent;
     - C684: CUTOVER said the pending-restart route had no caller, and one existed.
   - Found while removing:
     - C704: v2's Devices has no sortable columns, the operator's choice over drag-reorder;
     - C714: a CRITICAL row for the topology service, which was retired on purpose;
     - C632: two template routes still read the backup store;
     - C798: nothing cleared a finished bulk operation;
     - C783: code that the AI removal left with no caller;
     - C784: the README described an earlier product;
     - C781: the helpers moved out of the AI family were weakly tested (the nightly mutation
       run).
   - CI run #691 failed on c638aad. The renderer's removal left `deploy/topology/` empty, while
     CLAUDE.md still names that path. The gate had passed on the laptop, whose empty folder was
     still on disk. It was fixed forward (5cdd353): the path check asks git, not the disk.
4. **How they were resolved.**
   - C683 and C632 were fixed before Backups left.
   - C684, C714, C783 and C784 were fixed.
   - C798 was made moot by the removal.
   - C704 and C781 are open [OPEN_FINDINGS].
5. **Numbers.**
   - Commits (rule: subjects naming 7.8): 30, from 37623c4 (15:59 local, UTC−6, 2026-10-11) to
     1860533 (02:03, 2026-10-15). By day: 19 on 10-11 and 10-12, 6 on 10-13 (D16), and 5 on
     10-14 and 10-15 (today's pages, parts 1 to 4, and Backups).
   - Beside them: the AI family's removal (612e53e, with its two preparatory commits 4364e76 and
     356bbc4), C714's integration removal (c961204) and one fix forward. 35 in all.
   - Removed: the 29 entries of CUTOVER's "Removed at 7.8", plus Backups and the AI family, 31.
   - `KNOWN_UNREACHABLE` fell from 49 to 0 (`tests/test_route_reachability.py`).
   - Route decorators in `app.py` and `routes/` went from 475 (at 37623c4's parent) to 347 (at
     1860533). That is a net figure: v2 routes added in the same days are inside it. The AI
     family alone was 26.
   - **Not recoverable:** the hours. The commits interleave with DHCP, Topology and the
     overnight items.
   - **Estimate versus actual.** Section 11 forecast "about 35 commits for 17" families, from
     P.4's Jenkins cut, at about 2 commits a family.
     - The commit count landed on the forecast: 35.
     - The removals came to 31, not 17: the survey split the families more finely, and PLANNED
       families became removals as their v2 homes were built.
     - So about one commit per removal, half the forecast's rate. The two pages that remain are
       the largest single removal.
6. **Where it left the product.** What remains of today's interface is `templates/index.html`
   (its Devices, NetBox and Git tabs), `templates/device.html`, `base.html`, 14 partials and 13
   generated scripts (docs/PHASE7_BURNDOWN.md, "Where it stands").

**Added 2026-10-17: the burn-down's removals begin (7.8 stays open).** The burn-down orders the
rest as P7-20 to P7-27, each tagged first, walked, its ceilings lowered and the coverage ratchet
run. As of 5e1413d0:
- **P7-20 is done** (f764fafd, 01:17 local, UTC−6, 2026-10-17; restore tag
  `pre-remove/v1-netbox`). Today's NetBox tab went, with `/netbox/status` and all of
  `routes/netbox_safety.py`. Its v2 home had been walked and closed in W3 (CUTOVER row 60).
  - Rebasing the tests found C1123 (B): v2's removal result did not say which objects NetBox
    refused, nor why. Fixed in the same commit. C1124 (C) was opened.
  - The v1 ceilings fell: controls 43 to 36, handlers 31 to 26, functions 333 to 314, fields 20
    to 19, templates 17 to 15, scripts 33 to 31.
- **P7-21** (Git, the Remote card, Baselines): its restore tag `pre-remove/v1-git` is set on
  f764fafd. It had not been removed when this was written.
- **P7-22 to P7-27** are open. P7-24 and P7-25 wait on W4. P7-27 (`/`, `index.html`,
  `base.html`, vendored Bootstrap) is last, and closes criteria 1, 2 and 16.

The forecast check above now reads 36 commits, against "about 35", over 32 removals. 7.8's
closing entry is owed at P7-27.

#### 7.8 — Closed, 2026-10-18: the last of today's pages removed (P7-21 to P7-27)

*Written 2026-10-18 UTC, the turn 7.8 closed: P7-27 merged into main (4e631168) and deployed at 17:56:08 UTC (CI #931), its GET walk on the host 23 paths as expected (`/` 302 to `/v2/`, the old addresses 404, every v2 page 200).
The operator's walk of it (docs/walks/P7-27.md) follows; its findings, if any, are new rows.*

1. **What it was.** The burn-down's removals after P7-20: today's Git tab with its Remote card
   and Baselines (P7-21), the device page with `/run_command` and `/deploy/receipts` (P7-22),
   the template and intent editors (P7-23), the device actions' JSON (P7-24), the deploy and
   onboarding wizards with the pending banner (P7-25), network management (P7-26), and last the
   pages themselves (P7-27): `index.html`, `base.html`, the partials, the remaining scripts and
   the vendored Bootstrap; `/` answers 302 to `/v2/`.
2. **How it was implemented.** As before: each removal tagged first, its tests rebased onto the
   core or the v2 route that does the work now, its ceilings lowered, the coverage ratchet run.
   P7-27 was built overnight and gated on a branch, `p7-27`, because it removed four things v2
   could not yet do. The operator ordered those built first (C1274, C1160, C1269, C1232), and
   its first branch gate found two more (C1277, C1278). It was merged only after all were on
   main.
3. **Issues encountered** [OPEN_FINDINGS; git]:
   - The gaps cutover would have opened: v2 could not choose a profile's version (C1269), had
     no no-golden scope (C1232), drew no Grafana silence per alert (C1277), and its loops were
     held to no test data (C1274); the Inventory source card did not name what NetBox left out
     (C1160).
   - Moving the tests off today's renderers showed what v2's cards did not draw: verify's
     scope and the lines not read back (C1270), a source past its promise (C1271), green over a
     departing capture (C1273), and a rollback badge that said "Rolled back" over one that did
     not restore (C1268, an A).
   - The removed tests needed 31 `Test-Weakened:` trailers, each naming the register row and the
     reason, and the merge repeated them: the check reads the merge's diff against main.
4. **How they were resolved.** Each gap was built on main with a test that failed first,
   gated and pushed, before the merge; the A (C1268) was deployed the same morning (a09c6e4d).
   The branch was rebased by fast-forward onto main and re-gated; nothing pushed was rewritten.
5. **Numbers.**
   - The removal commits after the backfill's 36: P7-21 (8e064a55), P7-22 (b9025ea9), P7-23
     (aa3b3503), P7-24 (f60cd16e), P7-25 (9bfc0eb4), P7-26 (958aeaa4), P7-27 (e2f27b84), from
     2026-10-17 08:21 UTC to 2026-10-18 09:02 UTC: 7, so **43 commits for 39 removals**. Beside
     them, the walk's section D (078c1bd0) and the merge (4e631168).
   - P7-27 alone: 160 files, 1,646 lines added and 64,756 removed.
   - Route decorators in `app.py` and `routes/`: 360 before P7-20, 289 at the merge (net:
     v2 routes added in the same days are inside it).
   - The v1 ceilings (controls, handlers, functions, fields): 0, 0, 0, 0; `templates/` holds
     only `v2/`; `test_no_new_v1_capability` is "nothing outside templates/v2".
   - **Estimate versus actual.** Section 11 forecast "about 35 commits for 17" families. It
     came to 43 commits for 39 removals: the commit count about a fifth over, the removals more
     than twice, at about one commit per removal, half the forecast's rate, as the backfill
     found at 36.
   - **Not recoverable:** the hours; the commits interleave with the gaps and the walks.
6. **Where it left the product.** One interface: v2, under the strict policy, its libraries
   vendored. Today's pages are gone; their addresses answer 404, and `/` sends a person to v2
   keeping the network they named. Criteria 1, 2 and 16 of Stage 7 are met. CLAUDE.md's four
   lines that still describe today's pages as leaving are the operator's to paste
   (`<home>/Documents/nmas-reports/claude-md-p7-27-merge.py`).

### The Update operation — the app updates itself from v2

*Backfilled 2026-10-16 from git, the register and docs/TESTING.md. Built 2026-09-30 (the
operator's item 7 that day) and changed through 2026-10-15. One requirement is open: C549's
third, the confirm inside the root-owned updater, waits on the operator's reading of what the
page drew (docs/PHASE7_BURNDOWN.md section 1c).*

1. **What it was.** Needs attention knew the host was behind and sent a person to a terminal.
   The operation lets a person update the app from v2, holding no privilege in the app.
2. **How it was implemented.**
   - **The app writes only a request file** [git b27c786]. Its preview is the app-pushed
     reader's stored value, with six gates each refusing by name and the confirm bound to their
     hash.
   - **A root-owned updater** (`deploy/update/nmas-update`, started by a path unit) does the
     rest:
     - it reads the request without following a link;
     - it asks CI again through its own copy of the gate;
     - it runs git only as the service user;
     - it restarts the app, confirms it by identity, and rolls back a version that is not up
       within 120 s.
   - **One lock** is shared with `nmas-deploy` (C242).
   - **What C436 changed** (2026-10-04): the target is the newest commit CI passed, and the
     updater lands exactly the commit confirmed.
   - **C850** (2026-10-16): Update, Stop waiting and "It is done" moved onto the one confirm
     pattern.
3. **Issues encountered** [OPEN_FINDINGS]:
   - **First real runs:**
     - C243: the first run did nothing and said nothing. The button rendered disabled.
     - C244: Check again reported the request, not the check.
     - C246: the second run failed safely at checkout, because `runuser` was run by name.
     - C251: a host step the release needed was said nowhere a terminal deploy looks.
   - **After:**
     - C274: a wait for an older release was drawn above the button.
     - C279: Stop waiting was drawn with no wait in force.
     - C285: an update available read as a fault.
     - C346: one cause made two rows.
     - C418: a release CI failed was offered.
     - C436: during a work session nothing could ever be offered.
     - C472: the host-step ticks were lost on a redraw.
     - C505: two help links.
     - C545: the gate sees device holds only.
     - C549: an update read as vanished, which the records show succeeded.
     - C795: the page dropped the host steps its checks read done.
   - Measured beside them, C241: one restart took 574.7 s to confirm, with no cause recorded.
4. **How they were resolved.**
   - Every finding above was fixed, except three that are open: C241 (C, minor), C545 (C, measured
     2026-10-06) and C549 (UNKNOWN).
   - C472's Update half is fixed. Its row stays open for the other live regions it names.
   - C243's fix added a static wiring rule over every v2 component, and the first real-browser
     tests (`tests/browser.py`).
5. **Numbers.**
   - Commits (rule: commits touching `modules/update_op.py`, `deploy/update/`,
     `routes/update.py` or the Update page's templates): 29, b27c786 (14:40 local, UTC−6,
     2026-09-30) to 8e4d03e (20:19, 2026-10-15). Fourteen of them fell on 2026-09-30, and
     several are shared with other work [git].
   - Tests (`def test` functions):
     - `tests/test_update_button.py`: 38 at b27c786, 51 at 58ae274, 103 at 8e4d03e;
     - `tests/test_update_target.py`: 12 at 1f9230f (C436);
     - `tests/test_update_when_ci_passes.py` 39 and `tests/test_update_available.py` 7, at
       7981132.
   - Measured for the rollback's bound: 120 restarts, p90 10.2 s, slowest normal 38.9 s
     [git b27c786].
   - **Not recorded** in the sources read: which real run first completed an update.
   - **Estimate versus actual:** no forecast was made. It was the operator's item for the day,
     outside the plan's forecast.
6. **Where it left the product.** The host is updated from v2, to exactly the commit a person
   confirmed and CI passed, by a root-owned program the app cannot alter. The operator's
   reading of C549's confirm is still owed.

### 7.D — The GUI redesign (closed 2026-10-18)

7.D is open. Commit times are the committer's local time (UTC-6); the operator's decisions are dated in UTC, which is why a decision can read 2026-09-30 beside a commit of 09-29.

#### 7.D steps 1 to (c) — Research, brief, mockups and the stack costing

*Backfilled 2026-09-30, at the spike's close. These steps each closed at the operator's sign-off and no entry was written then: the rule "an entry is written in the turn its sub-task closes" was not applied to design steps, which is the gap this paragraph names.*

1. **What it was.** Redesigning the interface before building any more of it in the old layout: research on the existing pages, a design brief, mockups at desktop and phone width, and a costing of the stack against those mockups. The governing principle, the operator's: the frontend decides and the backend serves it; tests are a cost, never a veto [NSOT_STAGE7_PLAN 1g].
2. **How it was implemented.** Documents and mockups, no product code: the plan's requirements (`cdb48f5`), the research (`62ce209`), the brief and its five decisions (`84afd4c`, `741a973`), the integrated services and connector classification (`fcfab3b`), the services mockups (`91ad104`), the stack costing (`d24a509`) and the review of mockup version 7 (`c994fc6`). The mockups live on a canvas outside the repository (31 boards at version 9).
3. **Issues encountered.** C226, C227 and C228 (from the research's inventory: a dead Settings switch, Bootstrap loaded twice, a pointer to a removed button); C229 (the scrape targets hand-kept); C230 (the NMAS's Grafana token holds an Editor's permissions); C231 (the topology service's SVG served to the internet with no login); C100 advanced to its one-time steps. Beside them, the heredoc hook (`f46f0f6`), after a third slip.
4. **How they were resolved.** C226 to C228 fixed the same turn (`29fa733`); C229 scheduled into P.7, then pulled forward (below); C230 and C231 registered; the silence fetch built (`6a2897c`).
5. **Numbers.** Eight documentation commits from 18:55 to 22:15 on 09-29 (about 3 h 20 min), about 2,100 lines of brief and plan. Not recoverable: the time spent on the mockups separately from the documents.
6. **Where it left the product.** Unchanged for a person: every decision recorded, nothing built.

#### 7.D spike — The device page's Overview and Monitoring in option A

*Closed 2026-09-30 by the operator's review on desktop and phone: "it feels good", so option A (Jinja, htmx, Alpine's CSP build, uPlot, no build step) is approved for the redesign.*

1. **What it was.** One real screen built in the chosen stack before the rest of the redesign commits to it, judged first on what the operator judges (does it look like the mockup, do menus and live updates feel smooth, does it work on the phone) and then on page weight, the content security policy, lines of code and whether the tests catch a planted defect.
2. **How it was implemented.** `/v2/device/<name>`, beside today's page. `routes/device_v2.py` renders Jinja pages and fragments under a strict policy (`csp.STRICT_POLICY`: no inline script or style). `modules/device_page.py` reads every fact from a record the app already keeps; `modules/panels.py` is the pure panel logic; the grafana-dashboards reader stores every dashboard's model. `static/js/nmas_panels.js` draws each panel natively over uPlot, and `static/js/nmas_v2.js` relays the existing socket's announcements to htmx events. Libraries vendored by `scripts/nmas-vendor`, each tarball's sha512 checked against the registry.
3. **Issues encountered.**
   - C232, found building it: `rcn-lab1-snmp`'s device panels can show no device, because no SNMP series carries a `device` label. Measured further at the review: this Prometheus never had one (its oldest sample, 2026-08-30, is its install).
   - The review found four defects: the page drew the operator as `unauthenticated` (C233), the model was missing, the panels ignored the dashboard's layout, and a one-option selector read as broken.
   - Measured beside them: the inventory's `role` column says `router` for the four switches (C225 extended), r6's golden has no SNMP community, and retired r5 is still scraped.
4. **How they were resolved.**
   - C233 fixed the same turn (`identity.viewer()`, one path with `/identity/status`).
   - The model is read from the committed golden's own header, with its basis.
   - The panels placed by their own `gridPos`, with the dashboard's row headings.
   - The selector says "1 of 5 dashboards can show a single device" and lists the rest with why.
   - C232 fixed at the source: the scrape targets generated from the inventory with `device` and `role`, pulled forward from P.7 by the operator, with a job-health row comparing the running Prometheus. Its install is the operator's one-time step.
5. **Numbers.**
   - The spike commit `3a476b2`: 50 files, about 1,830 lines of program and 500 of tests, 8,600 insertions with the vendored libraries.
   - First load 192 KB compressed, 2 KB of it re-sent each load (today's `/`: 558 KB and 70 KB).
   - Ten planted defects, each caught by the test aimed at it (one only after a direct test was added).
   - No estimate was made, deliberately: no front-end build of this kind had finished to forecast from. This is the first, and the review fixes are its second commit.
   - Not recoverable: the build's start time. The backend was written in a session summarised before the first commit.
6. **Where it left the product.** Option A decided. One device page tab pair works in the new design with the operator's identity; the rest of the redesign builds on it. The device dashboards show data once the generated targets are installed.

#### 7.D step 4, part one — The Devices list and the device page's tabs (open: Ask the device)

*Written 2026-10-01 at about 10:45 UTC, overnight and without the operator, as the part closed short of one tab; the step stays open.*

1. **What it was.** The operator's item 5 for the night: the remaining step-4 work under the GUI brief, the Devices list and the device page's tabs. Under the night's rule (no session to any device beyond the app's own jobs, s3 being CPU-starved), every tab reads a store or a service the app already polls, never a device.
2. **How it was implemented.**
   - **Devices** [git f1863ba]: every device with status, address, platform and its intent state AS OF ITS LAST CAPTURE (the golden commit's `Intent-Match:` trailer), in a fixed number of reads (one bounded `git log`, one `ls-tree`), pending onboardings as rows.
   - **History** [git c752d89]: golden commits, intent commits and receipts as one timeline.
   - **Intent**, read-only [git fb5320d]: the document committed at HEAD, its last commit, the profile sections it inherits.
   - **Neighbours** [git 204f2e2], C38: the adjacencies the fleet's committed intent implies (OSPF by shared subnet under the network statements, passive interfaces excluded; OSPFv3; BGP's named neighbours), against Prometheus's `ospfNbrState`, `ospfv3NbrState` and `cbgpPeer2State`.
   - **Logs** [git 9428155]: the device's syslog from Loki, matched by origin-id, heartbeats folded by their exact form.
   - **NetBox** [git aa061be]: the record and who owns it by NMAS's provenance.
   - C38's second consumer [git f66e8ee]: a reader runs the Neighbours comparison fleet-wide and Needs attention names a down link once per pair, after two reads.
3. **Issues encountered.**
   - The passive-interface test could not fail at first: no fleet device had OSPF on s3's management segment, so the fixture could not exhibit it. A test now builds one from r1's intent.
   - The first prefix test for Logs (`r30`) could not fail either, since the substring stage already excluded it; it uses `br3`.
   - Measured beside them, from the night's captures: s3's heartbeats arrive about nine minutes apart for a five-minute timer and its own timestamps read Sep 27 (its slow clock, C93); NetBox holds `ios` for every device (A4, now drawn on the NetBox tab).
   - After the entry was first written: C291 (the Devices list linked a pending onboarding to a page that 404'd, mine from f1863ba) and C292 (three defects in the night's deploy-path code, P.9 (d2) and C290's: a v2 batch's golden commit recording `unauthenticated`, a rollback re-creating an IP SLA operation the push never reached, a refused device read as "not reached"), the second found by an independent review agent run over the night's two riskiest commits before any deploy.
4. **How they were resolved.** Both vacuous tests replaced and shown failing under a control; A4 drawn, its writer unchanged (7.6). C291 fixed by the pending page the brief already described [git 61a914a]; C292 fixed with six controls [git a924db5].
5. **Numbers.** Seven commits, f1863ba (03:59 local, UTC-6) to f66e8ee (04:42), then 61a914a (C291) and a924db5 (C292) by 05:04, about 45 minutes of commits after the Devices list's build began in the session before it. Every new check carries a control that fails only the test aimed at it (twelve controls across the seven). The fixtures are real answers captured read-only from the host (Prometheus, Loki, NetBox), the host's own addresses replaced. **No forecast was made for step 4**, so there is nothing to check; the page-per-tab rate here (one tab in 6 to 10 minutes of commit time, on a pattern the spike established) is the measurement the next forecast should start from. Not recoverable: when the Devices list's build began (the session was summarised before its first commit).
6. **Where it left the product.** The v2 device page draws every tab but Ask the device, which sends commands to a device and waits for a session with the operator awake. Needs attention names a down adjacency. None of it is deployed yet.

#### 7.D — Settings › Installation (boards F2 to F4)

*Written at close, 2026-10-10 (UTC), the turn its last tab was committed.*

1. **What it was.** The installation's own settings, the ones that hold for every network, lived only on today's Settings modal. Board F (P.8) gave them a v2 page of six tabs. F2 (the Records database card), F3 (the NetBox connection, Proxmox, Commit author and Server cards; the TFTP root retired, C616) and F4 (AI and workflow, Diagnostics, Access and identity, Platforms and roles) were each signed off before their build. F4's Platforms and roles carries the operator's validation: a driver is chosen from the drivers Mercury supports, Save previews the devices it moves, and Test opens one read-only session to one of them through the new driver.
2. **How it was implemented.** One page, `settings_installation.html`, with a tab per board section, each a fragment under the strict policy.
   - **The cards** (`modules/installation_settings.py`): Save writes what changed and records the field names, never values. Test draws the service's own answer. Replace stores a secret without drawing or recording it and tests at once. Turn off is NetBox writes' only control here.
   - **Diagnostics** (`modules/installation_diagnostics.py`): redaction measured by a canary through every log handler; one drift schedule, Check now, and the run's announcement; what is in flight across every network (`modules/in_flight.py`, now also the operations route's reader); the app's own log tail (`modules/app_log.py`, now also `/logs/server`'s).
   - **Access and identity** is read-only. Its one control, Record this decision, writes the value in force into the installation's settings record (C625).
   - **Platforms and roles** (`modules/platform_maps.py`): a preview from each NetBox network's last inventory, never a refresh; a Test through `reads.start` with a per-device driver override; a confirm bound to the preview's fingerprint.
3. **Issues encountered.**
   - A network card's save stored an installation secret sent to the Default network, then answered 404 (C615).
   - Nine texts sent a person to today's Settings > Integrations (C617). One of them was this build's own, claiming an editor that never existed.
   - `cf_access_jwks_ttl` 0 was read as 3600, while meaning "keep for ever" (C621).
   - The platform and role maps had no screen anywhere (C622). A new platform's dialect was stored as a template folder (C628).
   - Redaction's health was measured and drawn nowhere (C624). Ratifying a gate was only an app-log line (C625).
   - Mid-build, the laptop's /tmp ran out of inodes from the suite's leftover folders. Unrelated tests failed "No space left" (C627).
   - The revert's one-shot TFTP and the ZTP responder cannot share udp/69 (C618). Binding one address does not separate them, as measured in a network namespace.
4. **How they were resolved.**
   - C615 is refused before anything is written.
   - C617 is closed by a parsed scan of `modules/` and `routes/` with a planted case.
   - C621 is bounded to 300 s to a day, the reason on the field.
   - C622, C624, C625 and C628 were closed by the tabs that draw them.
   - C618's design 2 is signed off and waits for its build. C627 is registered UNKNOWN, to be measured for a week.
   - C619 (v2 cannot turn NetBox writes on), C620, C623 and C626 stay open, each placed in the register.
5. **Numbers.**
   - Seven build commits, 6dcd8c3 (12:58 UTC−6, 2026-10-09) to 441f977 (19:43), with three register commits among them. The C614 CI split and C615's fix also landed in that span, so its 6 h 45 min of commit time is not this page's alone.
   - 47 tests in `tests/test_installation_settings.py` (Condition 2 against a real PostgreSQL 18), and the six tabs in the browser layout test.
   - Eleven controls from F2 part 2 to F4, each failing its aimed test.
   - Findings: C615, C617, C621, C622, C624, C625 and C628 closed; C616, C618, C619, C620, C623, C626 and C627 open or waiting.
   - **Estimate versus actual:** no forecast was made. Measured here: F4's four tabs took 8, 42, 9 and 17 minutes of commit time after its sign-off commit (6a09233, 18:27), the longest the one with a new module and a Needs attention source. That rate is the basis for a forecast of the next settings-kind screen.
6. **Where it left the product.** Every installation setting is on v2: drawn, or read-only with its reason. `installation_settings` has left the cutover's gap list (`tests/todays_page_links.py`). None of it is deployed yet.

#### 7.D — The six cutover blockers (networks, NetBox, onboarding, Capture's reason, templates, Reload)

*Written at close, 2026-10-10 (UTC), the turn the sixth was committed. The six were one sub-task in the operator's order ("the six cutover blockers in dependency order"), so they have one entry.*

1. **What it was.** CUTOVER.md, re-measured against the route map (C630), named six things only today's pages could do. Each was built on v2 under the Phase 7 operating mode, its board drawn by the agent and counted as signed off, each decision logged in docs/STANDING_APPROVAL_LOG.md:
   - **Networks:** the top bar's picker, each verified person's own choice; create and delete (a deleted network's data moved aside, never erased); a network's inventory source.
   - **NetBox:** import and remove as preview jobs, the confirm bound to the preview's token and able to turn writes on (C619).
   - **Onboarding:** Add device (static, DHCP, ZTP by MAC), and a pending device's Verify, bootstrap config and Abandon.
   - **Capture's reason** for a shrink, and its What next by direction (C486).
   - **Templates:** Edit…, Bindings…, and Seed the library….
   - **Reload** (P.14's plain form).
2. **How it was implemented.**
   - **One core for today's routes and v2's.** Today's onboarding, NetBox and template code was taken out of its routes into functions both call (`routes/onboard.py`'s cores, `modules/netbox_ops.py`, `template_write.commit`), so v2 adds screens, not second implementations.
   - **Confirms bound to previews where today's were unbound.** Onboarding's Create, compared field by field with the reviewed plan (CONCURRENCY_AUDIT R36). Abandon's dry run, taken again under the device's hold. The template editor's base blob. Bindings' file and change. Seeding's library signature. Reload's read of the device.
   - **Reload's blast radius from records, not a probe.** Committed intent's subnets, and this host's own addresses.
3. **Issues encountered.**
   - A read that created a folder: the reload record's path resolved through `get_list_data_dir`, caught by the store-isolation teardown.
   - A preview race: NetBox's "importing" was written after its thread finished.
   - IOS-XE's `bootflash:x,12;` boot variable was parsed as a file name.
   - Reload's run refused itself, its busy check seeing its own hold.
   - A test that skipped whenever it ran (no banner block in the shipped template), rewritten to test.
   - Twice a gate run caught what the targeted runs had not: a 500 px overflow from a second row control, and a pinned signature.
   - Measured and not a finding: Approve…'s check does not leak a golden's secret, because the comparison masks it.
4. **How they were resolved.** Each defect was fixed in the commit that found it. A control for every new check, each failing its aimed test, with two tests rewritten when their controls passed: the VLAN rule's planted case lacked a device on the switch's own subnet, and the missing-image test also failed on the boot variable. C486, C619, C638, C639 and C640 were closed; C641 and C635 were registered.
5. **Numbers.**
   - **Commits:** ten build commits, from eda63ea (21:51 UTC−6, 2026-10-09) to Reload's, about 3 h of commit time across the six.
   - **Tests:** 126 new test functions in eleven files, three walking a real browser.
   - **Today's-page links:** the gaps fell from seven to four (`tests/todays_page_links.py`).
   - **Estimate versus actual:** the forecast was 2 to 3 h a blocker, from the F boards' rate. Measured: about 1 h each for networks, NetBox, onboarding and templates, 15 minutes for Capture's reason, and about 1 h 40 min for Reload, the only one with a new device-changing run. That is the basis for forecasting the nice-to-haves, which are screens of the same kind.
6. **Where it left the product.** Everything today's pages did that v2 must do before cutover is on v2. The four remaining today's-page links (Plan a deploy for several devices, Re-apply, Logs, DHCP) are nice-to-haves or C633. None of it is deployed yet, and none has run against a device or the real NetBox: the walk at the end of Phase 7 does that.

#### 7.D — Where it stands, 2026-10-16 (not closed)

*Written 2026-10-16 for the burn-down's P7-09, from the plan's section 11, the register and
`tests/test_board_fidelity.py`.* 7.D does not close yet.
- **Done:** the design of every screen built so far. Step 4's one open tab, Ask the device, is
  built and walked (7.3, above).
- **Left:**
  - **The board comparisons (C650, open).** 20 signed-off screens are still UNCHECKED in
    `tests/test_board_fidelity.py`. The ceiling is 20, down from 32 when W1's twelve were
    recorded on 2026-10-16. The burn-down compares them in the walk sittings, and moves the
    screens no walk touches to Stage 7's tail.
  - **C342's drift panel:** its mockup is still owed (C, open).
  - **The monitoring templates' mockups:** P.12, after cutover by D3.
- **7.D closes** when C650's walked screens are recorded and the remainder is placed in the
  tail. C342's mockup and P.12's go with whichever stage builds them.

#### 7.D — Where it stands, 2026-10-17 (not closed)

*Written 2026-10-17 from `tests/test_board_fidelity.py` as 5e1413d0 left it, the register and the
burn-down.*
- **C342's panel is built** (ef1ea30e, 2026-10-16), from board C342Drift, which the agent drew and
  which counts as signed off under the Phase 7 mode. The line above that its mockup is owed is
  superseded.
- **C650: W1 to W3 are recorded.**
  - W1's twelve screens were recorded on 2026-10-16.
  - W2 and W3's five were recorded on 2026-10-17 (5e1413d0): NetBox, Templates, a network's
    Settings, the batch Apply and the device's Logs tab. Their deviations are logged in
    STANDING_APPROVAL_LOG, and seven new board differences are C1125 (C).
  - `UNCHECKED` fell from 20 to 15, its ceiling 15. Four are W4's screens: Save, the pending
    device, a retired device and About.
  - The other eleven go to Stage 7's tail by the burn-down's rule: Monitoring, Help, the
    monitoring profile, Coverage and its deploy, Update, Installation, Re-apply, and the
    device's Monitoring, Neighbours and NetBox tabs.
- **P.12's mockups** are after cutover (D3).
- **7.D closes** when W4's four screens are recorded and the eleven are placed in the tail.

#### 7.D — Where it stands, 2026-10-18 (not closed)

*Written 2026-10-18 UTC.* W4 has run (2026-10-17), so its four screens (Save, the pending
device, a retired device and About) are recordable; their records wait on the sitting's
screenshots being matched to each board, and About's on one screenshot the operator takes
(C650). The eleven tail screens are unchanged. **7.D closes** when the four are recorded.

**Later the same day (2026-10-18, ~18:00 UTC):** three of the four are recorded, from local
board shots read beside W4's captures (be578a3c): Save against board C, 17 regions (9 same, 8
deviation); the pending page against `OnboardPanel` and board M, 16 regions (7 same, 9
deviation; board E's own page was built while the canvas was unreadable); the retired record
against `DevRetire`'s last card, 13 regions (7 same, 6 deviation). The comparison found seven
defects, each a C row (C1295 to C1301), none fixed under the fidelity hold. `UNCHECKED` fell from
15 to 12. **About** is the fourth: its record is taken from the screenshot the operator takes in
the P7-27 walk (step 12), and 7.D's closing entry is written the turn that record lands.

#### 7.D — Closed, 2026-10-18: the GUI redesign, compared with its boards

*Written 2026-10-18 UTC, the turn 7.D closed: About's record, from the operator's screenshot in
the P7-27 walk, was the last of the four W4 screens (C650 closed).*

1. **What it was.** The v2 interface, designed on boards and built screen by screen (7.D's steps
   above), then held to its boards: each signed-off screen compared region by region with what
   was built (C650, 2026-10-10 on).
2. **How it was implemented.** tests/test_board_fidelity.py requires a record per signed-off
   screen (each region's verdict: same, deviation with its approval-log line, or later) or the
   screen on `UNCHECKED`, a list that only shrinks; a changed template is refused until it is
   compared again. The records were written from the operator's walk captures (W1 to W4) and
   from shots of the boards and the page side by side (tests/test_board_shots.py).
3. **Issues encountered** [OPEN_FINDINGS; STANDING_APPROVAL_LOG]: the comparisons found
   deliberate differences, each logged with its reason, and defects, each a register row (56
   log lines carry "(a defect, register C650 follow-up)"); today's comparisons alone found
   C1295 to C1301 and, from the walk, the About footer that claimed what the code does not do
   (C1313, fixed).
4. **How they were resolved.** A deviation stays only with its reason in the log; the
   operator kept the six later ones of the P7-27 walk (R1 to R6) and asked for their boards to
   be redrawn to the built screens (C1312). Defects in fidelity-held templates are rows, fixed
   as their own changes.
5. **Numbers.** 39 screens signed off (`SIGNED_OFF`; 3 still unsigned, named); 28 records and
   3 shared components, from the first record (d720434a, 2026-10-10) to About (2026-10-18); 229
   approval-log lines name a fidelity record; `UNCHECKED` fell from 32 (2026-10-16) to 11, the
   screens no walk touched, which the burn-down sends to Stage 7's tail (C1302). **Not
   recoverable:** the hours, interleaved with the walks and the removals. No forecast was made
   for 7.D alone, so none is checked.
6. **Where it left the product.** A v2 screen that departs from its board says so, with the
   reason, in a place a test reads; a screen changed after its comparison cannot pass the suite
   until it is compared again.

#### Stage 7's forecast (section 11, 2026-10-02), checked as far as the record allows

*Written 2026-10-17. Stage 7 has not finished, so this checks a forecast for a stage still
running. It is not a basis for a new forecast, and none is made here.*

**The forecast.** Section 11 was written at 01859223 (16:27 local, UTC−6, 2026-10-02). It forecast
the rest of Stage 7, before P.8, by kind:
- operations made whole on a screen: 100 to 200 commits and 30 to 60 h;
- read-only screens: 30 to 60 commits and 8 to 16 h;
- 7.8's removals: about 35 commits for 17;
- in all, 165 to 295 commits and 90 to 230 findings.

**What happened, in total** [git; OPEN_FINDINGS]:
- From 01859223 to 6ce34f13 (01:09 local, 2026-10-17), 701 commits landed.
- The register's highest row went from C344 to C1122, so 778 new C rows.
- That is 2.4 times the forecast's top for commits, and 3.4 times for findings.

As section 11 said of its own 266, how many of these were Stage 7's is **not recoverable**
without a classification nobody recorded. The window also holds work the forecast excluded or
did not know of, each visible in commit subjects: P.8 (excluded by name), section 13's querying
(required 2026-10-04), Phase 3's Oxidized removal, Phase 4's receipts, mutation testing, Phase 8's
design, and the walks.

**What happened, by kind**, from the entries above that state a selection rule:

| Kind | Forecast | Measured |
|---|---|---|
| Operations made whole | about 11 commits each, at half to all of 7.1's cost | Save 1 (+1 fix); several-device deploy, Change a setting and Adopt 7 for three; the six cutover blockers 10 for six; Remote set-up 1; Monitoring › Profile 7 for two; Reload 5 (1 to build); Templates 7 for five with a view; credential profiles 1 for three. Every one under the low end |
| Read-only screens | 4 to 8 commits each | fleet Monitoring 6 and Logs 5, inside it. DHCP 13 and Topology 23, about two and three times the top, each having become writes and device reads after the forecast |
| 7.8's removals | about 35 for 17 | 36 so far for 32 removals, with P7-21 to P7-27 to come |
| Findings | a finding per commit for operations; one per two for read-only screens | most of these entries' findings came from the walks and from writing their scripts, not from the builds. W1 registered 27 (41c218bf), W2 53 (C1022 to C1074, 0e471e22), W3 12 (C1109 to C1120, 5c181256) |

**What it says.**
- 7.1's per-operation cost came from operations being made whole on the server. The screens
  built since drew cores that already ran, so the forecast's "half" was still too high for every
  operation measured. It ranged from about 1.1 times too high (Reload) to about 16 times
  (credential profiles).
- The findings moved from building to the walks. A forecast of build commits would have looked
  right while the findings, and the fixes they forced, came at the sittings.
- **Not recoverable:** the hours. No sub-task since 7.2 recorded a start, and the commits
  interleave.

#### Sources read (P.9 (d), P.11, and the Stage 7 entries backfilled 2026-10-16)

- `git log` subjects and bodies, with each entry's selection rule stated in it. Test counts are
  `def test` functions in each file at the commit named (`git show <sha>:<path>`), which
  undercounts parametrised cases.
- OPEN_FINDINGS.md: the rows named, open and closed. docs/TESTING.md: the test files' rows.
- docs/CUTOVER.md: the family rows and "Removed at 7.8".
- NSOT_STAGE7_PLAN.md: section 11, its rows and its forecast.
- docs/PHASE7_BURNDOWN.md: sections 1a to 1c.
- `tests/test_board_fidelity.py`.

#### Could not recover (the same entries)

- The hours of Topology, DHCP, the 7.8 removals and the fleet Monitoring page. Their commits
  interleave with each other and with the overnight items, and no start or stop was recorded
  per item.
- When the reads engine's build began, before its first commit.
- Whether and when the fleet dashboard's key was set on the host.
- Which real run of the Update button first completed an update.

#### Sources read (the entries written 2026-10-17)

- `git log` subjects and bodies to 6ce34f13, and on the main branch to 5e1413d0 (f764fafd,
  5e1413d0). Each entry states its selection rule.
- Test counts are `def test` functions at the commit named (`git show <sha>:<path>`). Where a
  commit message counts by case, the entry says so.
- docs/CUTOVER.md: rows 42 to 70.
- docs/OPEN_FINDINGS.md: the rows named, and its Count of 2026-10-17. The highest row number at
  01859223 and at 6ce34f13 was read from each version's file.
- docs/walks/W1.md to W4.md, and docs/walks/README.md.
- docs/THROWAWAY_SESSION.md: the parts table, and Part 6's measurements.
- docs/PHASE7_BURNDOWN.md: sections 1b and 2. docs/END_OF_SESSION.md, to 2026-10-17.
- NSOT_STAGE7_PLAN.md: section 8's rows 7.4 to 7.7, and section 11.
- `tests/test_board_fidelity.py` at 6ce34f13 and as 5e1413d0 describes it.
- `modules/nsot/record_exceptions.py`.
- docs/NSOT_WRITEUP_NOTES.md: no section after 2026-10-02, so nothing was drawn from it.

#### Could not recover (the entries written 2026-10-17)

- The hours of 7.5, 7.6 and 7.7, and of Stage 7 since section 11's forecast. No start or stop was
  recorded, and the commits interleave.
- How many of the 701 commits and 778 register rows since 01859223 are Stage 7's own.
- Whether History's drawing of each commit's earned tag meets section 11's "C83's subjects". No
  decision on it is recorded.
- Adopt's, onboarding's and C529's confirms on the host: not yet run (W4).

### Phase 7 — The burn-down to cutover (closed 2026-10-18)

*Written at the close, 2026-10-18 (UTC). Phase 7's operating mode began 2026-10-09. Its
burn-down (docs/PHASE7_BURNDOWN.md) began 2026-10-15 and is what this entry measures. Commit times
are the committer's local time (UTC−6).*

1. **What it was.** Phase 7 ran every item between the operator's "Phase 7 first" of 2026-10-15
   and cutover. Cutover means today's (v1) pages removed, with Stage 7's acceptance criteria met.
   - The work was walks by the operator (W1 to W4, and P7-27's), the agent's P7 items, host steps,
     and the register's A and B rows.
   - The agent deployed and self-signed boards under the operating mode. Each such decision is a
     line in docs/STANDING_APPROVAL_LOG.md.
2. **How it was implemented.**
   - The burn-down's first version (418ab3ce, 15:37 on 10-15) listed 18 P7 items.
   - v1 left in families: P7-20 (NetBox), P7-21 to P7-23 (the editors and handlers), P7-25 and P7-26,
     and P7-27, the last of today's pages. P7-27 was merged in 4e631168, deployed, and walked by
     the operator on 10-18, steps 1 to 12 PASS.
   - The fidelity records (C650) were made from walk screenshots and local board shots.
   - Every commit went through the gate. Every deploy waited for CI and was followed by a GET walk
     on the host.
3. **Issues encountered.**
   - The walks found defects in waves: W2's A1 and B1 to B9, W3's C1109, and the P7-27 walk's four
     fixes and seven questions.
   - The Lab 7 history audit (553 items, C1166 to C1178) found tests weakened to pass gates.
   - On the last evening, two Bs came from the operator's questions: C1315, an outside edit to the
     network's repository, and C1317, the lab's backup window hard-coded in the product. A
     third finding started as UNKNOWN: C1316, s3's heartbeat check naming the wrong cause.
4. **How they were resolved.**
   - Each walk's A and B items were fixed, deployed and walked again before the next walk.
   - The weakening audit became a standing rule and a commit-message check
     (`scripts/nmas-test-weakening-check`).
   - On the last evening:
     - C1316 was measured and fixed (0e02403b).
     - C1317 was fixed, its window now the installation's setting (7f715f4d).
     - C1315 was re-scoped by the operator: the repository on the host is the source of truth, a
       remote is optional, and the build is post-Phase 7.
     - C1192 was split, its record approved as the first job after the close.
     - C472, C822 and C828's deferrals were accepted with their costs on their rows.
5. **Numbers.**
   - **Time and commits:** from fcd1e4f6 (15:15 on 10-15) to the close: 148 commits.
   - **Tests:** `def test` functions grew from 9,260 to 9,927, counted with `git grep` at
     fcd1e4f6 and at the close.
   - **The register:** the highest row went from C849 to C1320, so 471 rows were opened in the
     burn-down's days. The open count went from 215 (2026-10-15) to 531 at the close, most of them
     C rows the walks found and the tail holds.
   - **The baseline 318cf42f** held 6 A and 19 B. At the close, 1 A is closed (C650) and 5 are
     deferred by the operator. Of the B, 3 are closed. 12 are deferred by the triage or by mutation
     being parked. C472, C822 and C828 are deferred with the operator's acceptance. C1192 is
     deferred as the first job after the close.
   - **Opened since that baseline:** 1 A and 17 B. 16 are closed. C1315 is re-ranked C and
     deferred; C1319 is deferred to Stage 7's tail.
   - **Forecast checked:** the burn-down sized its items (12 M, 2 M–L, 1 S–M, 2 S, 1 S with a
     walk; M is one to three agent-days) and gave no date. Read as sequential agent-days, those
     sizes come to about 20 to 45 days. The phase closed 3.3 days after the list was written. The
     sizes overstated the wall time by a wide margin: items ran in parallel and overnight, and
     some (P7-20, P7-23's editors) were removed rather than rebuilt.
     A forecast for the next phase's items should come from this phase's measured pace, not from
     the S/M/L table.
6. **Where it left the product.**
   - v2 is the only interface. `/` answers 302 to `/v2/`, and every v2 page answers 200 on the
     host.
   - The host ran af5571d3 (CI #950), walked 23 of 23, when the close was written.
   - The repository on the host is the source of truth, and Mercury works with no remote
     (docs/MERCURY_CHARTER.md; what still assumes a remote is in docs/REMOTE_OPTIONAL.md).
   - Approved next: C1192's record. Waiting for the operator: docs/BULK_ACTIONS.md's eight
     questions and C1312's six board redraws.

#### Sources read (the Phase 7 entry)

- `git rev-list --count fcd1e4f6..HEAD`; `git grep -c "def test_"` at fcd1e4f6 and HEAD.
- docs/OPEN_FINDINGS.md's Count at fcd1e4f6 and now; the highest row number in each.
- docs/PHASE7_BURNDOWN.md at 418ab3ce (its first version, the size column) and now.
- docs/PHASE7_CLOSE.md (the A and B accounting from 318cf42f).

#### Could not recover (the Phase 7 entry)

- The agent hours, as distinct from wall time: no start or stop was recorded per item.
- How many of the 471 rows opened were closed within the phase, by row: only the Closed table's
  dates hold that, and some rows closed the day they were opened.

### Core 1.0 — the first four capabilities: K1, K2, K11, K31 (reported 2026-10-19)

*Written at the operator's second stop-and-report point, 2026-10-19 (UTC): "after the first four
capabilities, with the time box re-forecast from their measured pace only". Core 1.0 is not
closed; this entry covers its first four items. Times are UTC.*

1. **What it was.** The first four capabilities of the operator's triage of 2026-10-18
   (docs/COMPLETION_INVENTORY.md section 6), in the operator's order:
   - **K1, ZTP for Labs 8 and 9** (M): C1252, the responder serving every network's
     reservations; then Lab 9's last step, a ZTP device's heartbeat in Loki.
   - **K2, troubleshooting for Lab 10, with C589** (M): adjacencies a device logged down.
   - **K11, monitoring automatic per network** (M): its first part came with K1; the remainder
     was C229, one set of Prometheus targets per owner.
   - **K31, records consolidated** (L): E18's record rows, then the stores into the records
     database.
2. **How it was implemented.**
   - K1 (1b66ad96): the responder reads every network's reservations; a network with no profile
     takes Default's (K11's inheritance). Lab 9's last step is written as the operator's walk
     W5 (f43ee57b), since its device is staged by a person.
   - K2 (63cc648d): one Needs attention row per adjacency a device logged down, acknowledged
     within its band. On the host it read 223 adjacency lines from 9 devices.
   - K11 (d244d7b1): one targets file, one record and one job-health row per Prometheus owner;
     two owners naming one directory are refused.
   - K31 in eleven commits:
     - part 1 (c9aeef2c): six E18 record rows, and a survey of the record stores;
     - part 2a (38c09beb): the migrator, its card and its reader made per store;
     - part 2b (13a95c7a to 9910d43f): the append-only records as line stores, one seam
       (`records_migrate.store_rows`, `store_append`), per network where the files are;
     - part 3 (37b4b3b6 to this commit): `modules/records_docs.py` for the stores rewritten in
       place (the approval queue, rollback blocks, retries, NetBox's three records), and the
       interrupted holds as the last line store.
   - 24 stores can now move to the records database, each by its own row's Move, each with a
     test against a real PostgreSQL and controls shown failing. Every commit was gated, pushed
     with CI green, deployed with `nmas-deploy --wait` and walked on the host (23 of 23 paths
     each time).
3. **Issues encountered.**
   - K2's first deploy deployed nothing and still exited 0. The deploy script now compares the
     host's HEAD with the commit, and the walk stops if they differ.
   - K31's survey found C1324 to C1329. Building it found C1330 (the readers' values) and C1331
     (Show commands' runs).
   - The survey's claim that `inventory_edit.apply` had no caller was wrong. The code read
     after it showed a host command calls it, and C1329 was corrected the same turn.
   - The readers' values were measured before they were moved, and not moved: a new connection
     costs a median of 25.8 ms on the host, and the values are read in 58 places.
4. **How they were resolved.**
   - Closed: C1252, C589, C229, C237, C360, C361, C364, C365, C368 and C1324.
   - Left open, each a C row: C1325 (update requests: two writers, no reader), C1327 (unparsable
     lines read two ways), C1328 (appends without a lock, fixed in part), C1329 (role edits on
     no screen), C1330 (the readers' values wait for a connection kept per process; a pool
     library is a new package licence, the operator's) and C1331 (Show commands' runs need a
     third store shape). C1326 stays UNKNOWN.
   - Kept on files by decision: the installation's own settings record, since it records the
     database's own Test and moves (docs/STANDING_APPROVAL_LOG.md).
   - K1's Lab 9 step waits for the operator's W5 sitting.
5. **Numbers.**
   - **Time and commits:** from the triage's commit (b7988607, 02:34) to this entry's commit:
     15 commits, this one included. At writing (05:34) the span was 3 h 00 min, gates, deploys
     and walks included.
   - **Tests:** `def test` functions went from 9,949 at b7988607 to 10,086 at this commit,
     counted with `grep` over `tests/*.py`.
   - **The register:** 531 open at the triage (A 3, B 14, UNKNOWN 50, C 464) and 531 at this
     commit (A 3, B 14, UNKNOWN 52, C 462). Ten were closed and ten opened (C1322 to C1331).
   - **Forecast checked.** The triage sized the four M, M, M and L: 14 h low, 31 h mid, 48 h high
     (S 1 to 2 h, M 2 to 8 h, L 8 to 24 h). They took about 3 h of wall time, a tenth of the mid
     figure and a fifth of the low one.
   - **The re-forecast from that pace only:** the must-have's mid figure less the four is
     276 − 31 = 245 h, and at a tenth that is about 25 h. The should-haves' 31 h would be about
     3 h. At this pace the box holds and the cut line holds.
   - **Why that figure is a floor, not a centre.** None of the four touched a device. Three were
     each one finding's fix on machinery that existed. K31 repeated one machinery over 24 stores.
     Still to come are:
     - board-drawn screens: K5, K6, K25, K27;
     - device operations with restarts and windows: K10, K19, K23;
     - the mutation pass in K32, one mutant at a time;
     - K3, which waits on a handout.
     Phase 7's sizes also overstated its wall time by a wide margin, so the error runs the same
     way twice. A forecast from the next four, which include a device item, would be the first
     made from the same kind of work.
6. **Where it left the product.**
   - Every network's ZTP reservations are served, and a network with no monitoring profile
     inherits Default's.
   - Needs attention names each adjacency a device logged down.
   - Each Prometheus owner has its own targets and its own health row.
   - 24 record stores can move to the records database one at a time, each checked every 5
     minutes once moved. None had been moved on the host when this was written (its records
     database configured, `records_db.stores()` empty).
   - The host ran 70de42fd when this was written. 38900ec7 and this commit were to be deployed
     next.

#### Sources read (the first four)

- `git log --format="%h %cI" b7988607..HEAD`; `grep -c "def test_"` over `tests/*.py` at
  b7988607 and in the working tree.
- docs/OPEN_FINDINGS.md's Count at b7988607 and now; the highest row number at b7988607.
- docs/COMPLETION_INVENTORY.md section 6: the sizes, the time box and the Landed table.
- The host: the records database's connection time (20 connections), the reader registry (25).

#### Could not recover (the first four)

- The agent hours per item, as distinct from wall time: no start time was recorded per item,
  so only the span of all four is measured.

### Phase 8 sprint, first sub-tasks — the AI gateway, Explain, rules, the intent patch, the hand check and the AI controls (closed 2026-10-25)

*Backfilled 2026-12-31 (C1704: the entry was owed the turn these closed, and was not written).
Sources: git on main, PHASE8_PLAN 15.12 and 15.13, docs/TIER_HAND_CHECK.md and the register's
rows. Times are UTC; the sprint's days are named as PHASE8_PLAN 15.12 named them. 8.1 (Ask in
words) ran in the same hours and is not covered here: it had not closed.*

1. **What it was.** The first day of the Phase 8 sprint (PHASE8_PLAN 15.12, then "Sun
   2026-10-25 to Sat 2026-10-31"; later made a condition, not a date). Six pieces closed:
   - **8.0, the AI gateway** (13.2): one way out to a hosted model, behind an admin's allowance
     with a recorded reason, a key the operator types, a cap per call and a cap per day, strict
     schemas, versioned prompts, the stricter egress mask (C1654) and an `ai_calls` record of
     every call. Settings' AI (hosted) card is 8.0b.
   - **P1, Explain** (15.9, card P1): first the alert evidence pack, with no AI; then one
     schema-bound call that explains an alert from its pack, every claim checked against it.
   - **P2, rules only** (card P2; 15.12: no AI this sprint): why the Intent check differs, line
     by line, by rule.
   - **C1471's intent patch:** a per-device intent patch fed to the intent editor's preview and
     commit, deterministic. It is feature 7's first piece; C1471 itself (Day 1 configuration)
     stays open.
   - **The irreversible tier's hand check:** the proof the operator required before Allow, the
     first hosted call. The tier's targeted mutation runs failed to measure; the operator ruled
     a hand check with a canary per function and a committed log, in place of a third run.
   - **15.13, the AI controls:** one AI mark on every control that needs a model, shown
     disabled with its reason when AI cannot answer, never hidden, with the path beside it that
     needs no AI kept usable.
2. **How it was implemented.**
   - **8.0** in five commits, 05:59 to 08:13 <!-- counted: 5e6d4386 (05:59:14Z) to e086407f (08:13:40Z), TZ=UTC git log --date=format-local -->:
     - 8.0a (5e6d4386): `modules/ai/` (gateway, a requests adapter with no SDK by the operator's
       ruling, profiles, schemas, prompts, calls, connection). `gateway.ask` refuses before
       anything is sent, one `ai_calls` row per refusal by kind: hosted AI not allowed, no key,
       an unknown model, an unregistered schema, a stored secret left after masking (its label
       named, never its value), a call whose worst case passes a cap (both operands named).
       Answers are validated strictly; a refusal, a `max_tokens` stop and a non-schema answer
       are each their own kind. Pydantic v2 was taken with the operator's licence approval.
     - Prompt caching (115365c8): the system prompt and a feature's shared context are the
       cached prefix; per-call content is not; each row records and prices the cache.
     - 8.0b (ffac52ba): Settings › Installation's AI (hosted) card: the key by Replace…, the
       caps, the allowance with a reason of 10 to 300 characters, and a Test that is one
       recorded call as the person who pressed it, never the integrations reader's minute
       probe.
     - The operator's exception (400f7f2d): 8.0 deploys before its tier run with hosted AI off,
       expiring at the first clean run.
     - Per-task pins (e086407f): each task's model, prompt bound and output bound; the per-call
       cap becomes the pinned model's worst case; a dated, read-only price table on the card.
   - **P1** in two commits: the evidence pack (a729389d, 06:50) and Explain (1d66eac5, 10:31)
     <!-- counted: TZ=UTC git log --date=format-local, the two commits' author times -->.
     - The pack: one per firing alert, built by the alerts reader and kept in a new records
       store, `evidence_packs`. Each section names its source, when it was read and its state.
       Every piece has a reference, every string is masked before a sha256 over the pack. The
       Intent check enters as its state only, never its lines (15.11). It is drawn on
       Monitoring › Alerts, built ahead of its board by the operator's ruling.
     - Explain: the pack's hash checked first; one capped call through the gateway; at most
       three hypotheses, each citing the pack. A reference that does not resolve, a
       `confirm_with` that is not an allowlisted read, an uncited hypothesis or a schema
       failure makes the whole answer "couldn't analyse", and nothing of it is shown (the
       card's kill criterion). It was built against planted answers: live cases waited for
       Allow.
   - **P2** (2ae727b0, 10:04): `modules/nsot/differs.py` classifies each differing line: the
     device's own certificate, a VTP switch's VLANs, a line the extractor does not model, a
     section reordered, or unexplained. A class explains a difference and never clears one.
     The tests run on five devices' real goldens <!-- counted: 2ae727b0's message names five devices' goldens -->
     and two real `show vtp status` answers, IPv6 beside IPv4.
   - **C1471** (53242bf8, 10:23): `modules/nsot/intent_patch.py`, a strict, frozen patch of 1 to
     64 operations on one device (descriptions, shutdown, VLANs, OSPF network statements).
     `apply` is pure; every refusal names both operands. The preview and the commit go through
     the intent editor's own `preview` and `commit`, so there is no second writer, and the
     deploy's plan, confirm by hash, apply and verify are unchanged.
   - **The hand check**, from the first void run to the CLAUDE.md lines, 07:39 to 17:00
     <!-- counted: aea2bb76 (07:39:39Z) to 45fbda76 (17:00:01Z) -->:
     - aea2bb76: run #62 could not measure the gateway (C1677); mutmut's copy now holds
       `prompts/` and `schemas/`, and a test holds every top-level entry copied or named.
     - 0163f124 and cfa0822b: each surviving mutant of run #63's functions, and every mutant of
       void run #64's, checked by hand against the aimed tests, and each killed by a test or by
       removing the dead code that made it unkillable.
     - b59ec5de: the log, docs/TIER_HAND_CHECK.md, taken at cfa0822b. For each function: the
       baseline, a canary (the body replaced by a `raise`), every mutant mutmut 3.8.0
       generates, the test that killed it, and the file restored byte for byte. The harness
       was shown able to fail first, on three controls (two named survivor sets and one void).
     - 45fbda76: the operator's lines in CLAUDE.md's mutation rule.
   - **15.13**: the rule recorded in an 8.1 commit (750c0550, 17:10) and built in fc1d1f7c
     (18:44), which also carries 8.1's prompt v4 <!-- counted: TZ=UTC git log --date=format-local -->.
     `modules/ai/controls.py` holds one registry and `readiness(task)`, which asks what the
     gateway asks, in its order, and only reads. `templates/v2/_ai.html` draws one mark and,
     while the control can answer, exactly `gate(kind)`; otherwise the control is disabled
     with its reason in place, and a person who may configure gets a link to the AI card. It
     is drawn on Ask in words, Explain and the AI card's Test. The intent change in words had
     no AI step yet and is registered as not drawn. Five decisions went to
     STANDING_APPROVAL_LOG <!-- counted: grep -c '^| 2026-10-25 | \*\*PHASE8_PLAN 15.13' docs/STANDING_APPROVAL_LOG.md -->.
   - Four pieces were built by agents and brought in by hand: the evidence pack, P2, the
     intent patch and the AI controls (their commit messages; three of them name a worktree).
3. **Issues encountered** [OPEN_FINDINGS; git]:
   - **The tier's runs measured nothing, three times.** #62 (15 functions, 967 mutants) ran 17
     of the gateway's tests not at all: they read `prompts/` and `schemas/`, two top-level
     folders 8.0a created, which mutmut's copy did not hold (C1677, B). #64's copy check passed
     its 850 s bound before reaching a test that fails only in the copy, and the clean run
     stopped on it (C1696, B). #66 stopped on a family of tests that ask git for the checkout
     (C1697, B). #63 measured, and left 440 survivors in its 18 functions.
   - **C1688 (A): the Intent check's difference lines carried secret values unmasked.** The
     rendered intent is hydrated with the network's real secrets, so a changed credential
     line's value reached the device page's Intent row, Reload's gate detail, the deploy and
     revert previews and Save All's baseline refusal. Found by P2's agent on a router's real
     configuration.
   - **C1685 (B): the agent's own read of the host's settings file printed the AI key's sealed
     token.** A raw `grep -A8` through `scripts/nmas-host` ran one line past the setting it
     wanted; the mask had no rule for a sealed value. Reported the same turn; the operator
     revoked the key and stored a new one, with hosted AI still not allowed.
   - **A price wrong before any call:** Sonnet 5.5's cache reads at 0.1x its input rate, the
     pricing page 0.05x (C1679). No call had run on Sonnet.
   - **What the pieces left unreachable or unmeasured:** a VLAN or OSPF network removal cannot
     reach a device, no removal shape being measured (C1691, B); `add_vlan` not refused on a
     router (C1692, UNKNOWN); hand-formatted intent cannot be patched (C1693, UNKNOWN); no
     OSPFv3 counterpart (C1694); no reader of a switch's VTP mode (C1689); P2's card names
     classes the check cannot reach (C1690); a retired device's packs not archived (C1673).
   - **What the screens drew wrongly:** the AI card drew the expected "ai off" Test answer as a
     red "Test failed" (C1678); a control pressed before htmx processed its form submitted it
     as a plain form and left the page (C1695); an AI control's state is not announced to
     other tabs (C1701); a key the installation's key cannot open reads as set (C1702); a
     card wraps badly at phone width (C1703).
   - **Gates refused, each met in the commit:** test_claude_md refused a quote of CLAUDE.md
     across an elision (400f7f2d); test_no_ip_literals refused a docstring's wildcard written as
     an address (53242bf8); 8.0b's first gate found a fidelity record to compare again, a pin
     on the wired keys, and a step constant the ratchet scan read as a ratchet's stem.
   - **Times written ahead of the clock:** the exception's ruling and C1678's and C1679's
     stamps, each first written with a time after the event's, corrected forward in e086407f.
   - **This entry itself (C1704):** the rule writes an entry the turn a sub-task closes, and
     none was written that day or through the night.
4. **How they were resolved.**
   - C1677: the copy list fixed (aea2bb76). C1696: a run whose clean run fails after a passed
     copy check sets the named test aside, records it and tries again, at most 5 times; closed
     (0163f124). C1697 waited for after the sprint, by the operator's ruling.
   - The tier's proof: run #65 (on 0163f124) proved 13 functions, 523 mutants run, 523
     killed; the hand check proved #64's 15, 858 of 858, every canary killed
     (docs/TIER_HAND_CHECK.md). With them every tier function was clean, none with an
     equivalent to rule, and b59ec5de reported the tier "clean for Allow". Allow is the
     operator's. The first live calls on record are 8.1's recorded cases (750c0550).
   - C1688 was fixed at the source in its own commit: `intent_match`'s result is masked once, so
     every reader gets masked lines.
   - C1685 was closed in 8.1's commit (0a3cb4c4): the mask now recognises a sealed token by its
     shape, and `scripts/nmas-config-read --settings` became the agent's one way to read the
     settings file.
   - C1679 was fixed in the price table's commit (e086407f).
   - The rest were registered, frozen by the sprint's first ruling unless they blocked a sprint
     feature. C1680 records the per-call cap's contract step (expand, then contract).
   - Closed in passing: C1657 (History cited nothing stably; the pack's references and hash
     close it) and 8.1's C1700 (Mercury's own answer to a question no metric matches, drawn
     with 15.13).
5. **Numbers.**
   - **Commits** (rule: the commits from 5e6d4386 to fc1d1f7c whose subject names 8.0, 8.0a,
     8.0b, P1, P2, C1471, the tier, 15.13 or the AI controls, with e086407f, 8.0's per-task
     pins): **15** of the span's 20 <!-- counted: git log --format=%h 7e4efab10..fc1d1f7c4 | wc -l gives 20; the 15 listed by hand -->.
     By piece: 8.0 5, P1 2, P2 1, C1471 1, the hand check 5, 15.13 1 <!-- counted: the 15 listed by hand -->.
     The other 5: four are 8.1's, one an unrelated CI finding (C1674). fc1d1f7c is shared
     with 8.1's prompt v4.
   - **Elapsed:** 12 h 45 min 23 s from 5e6d4386 (05:59:14) to fc1d1f7c (18:44:37), 8.1 and
     the gates, CI and deploys included <!-- counted: date -u arithmetic on the two author times -->.
     8.0's five commits spanned 2 h 14 min 26 s; the hand check's, 9 h 20 min 22 s; 15.13's,
     from its rule recorded to its build, 1 h 34 min 13 s <!-- counted: date -u arithmetic on the author times named in section 2 -->.
   - **Lines:** 10,507 added and 266 removed by the 15 commits; this includes the hand check's
     log and, in fc1d1f7c, 8.1's prompt v4 <!-- counted: git show --numstat --format= over the 15 commits, summed with awk -->.
   - **Tests:** 298 `def test_` functions added and 2 removed (two renamed for C1680, each with
     its `Test-Weakened:` trailer) <!-- counted: git show --format= <sha> -- 'tests/*.py' | grep -cE '^\+\s*(async )?def test_' per commit, summed; and '^-' -->.
     27 of the 298 are in fc1d1f7c, of which 15 are tests/test_ai_controls.py's; the rest
     there are 8.1's <!-- counted: the same grep per file of fc1d1f7c -->. 13 new test files <!-- counted: git show --name-status, status A, tests/test_*.py, over the 15 commits -->.
     Two commit messages count collected tests, which parametrize makes larger: test_differs.py
     40 (31 functions) and test_intent_patch.py 75 (50 functions) <!-- counted: the commit messages; the function counts by the same grep -->.
   - **Controls shown failing, where a commit counts them:** caching 3, 8.0b 3, the per-task
     pins 10, the evidence pack 10, Explain 8, P2 18, the intent patch 13, the AI controls 21
     <!-- counted: each commit message's list of controls -->.
   - **The tier:** #62, 15 functions and 967 mutants, void; #63, 18 functions and 440
     survivors; #64 void; #65, 13 functions, 523 of 523 killed; #66 void; the hand check, 15
     functions, 858 of 858 killed, 15 canaries killed, 3 harness controls <!-- counted: aea2bb76, 0163f124 and b59ec5de's messages; docs/TIER_HAND_CHECK.md's result table, summed -->.
     `gateway.ask` alone was 485 of the 858.
   - **The register:** rows C1673 to C1704 were opened in the span, 32 <!-- counted: the highest row id at 7e4efab1 (C1672) and at fc1d1f7c (C1704) -->.
     21 were registered by these 15 commits, two of them (C1675, C1676) the operator's findings
     on the rotation policy carried in aea2bb76; 19 are these pieces' own <!-- counted: git log --reverse -S'| C<n> |' 7e4efab10..fc1d1f7c4 -- docs/OPEN_FINDINGS.md, per id -->.
     Of the 19, three were closed the same day (C1679, C1688, C1696) <!-- counted: the Closed section at fc1d1f7c -->.
     The Count read 753 open at 05:2x and 779 at 18:1x; that figure covers the whole span,
     8.1 included <!-- counted: the first Count line of docs/OPEN_FINDINGS.md at 7e4efab1 and at fc1d1f7c -->.
   - **Estimate versus actual.** 15.12's day table, set "on the agent's estimate" at the
     sprint's start, placed 8.0 and the evidence pack on Sunday, Explain on Tuesday, the intent
     patch on Wednesday (feature 7's first piece) and P2 on Friday. All five landed on Sunday:
     the last of them, Explain, at 10:31. 8.0a's commit was at 23:59 on the Saturday evening
     in Denver (05:59 UTC). The table was not made from a rate: no Phase 8 stage had
     finished, so it had no stage of the same kind to come from. Its miss is the one recorded
     for Mode B (Part IV, "Rate measurements") and for Core 1.0's first four: bounded work
     sized as days of ordinary work, done in one continuous session. What the table counted as each
     item's whole is not what closed here: Explain's recorded cases, feature 7's AI step and
     the Saturday boards were not done.
   - **No forecast is made.** What remains of the sprint is measurement against recorded
     cases and the operator's walks, a different kind of work from these builds, and no stage
     of that kind had finished.
   - **Not recoverable:** the hours per piece. The commits interleave with 8.1's, and the agent
     work in worktrees has no recorded start.
6. **Where it left the product.**
   - One way out to a hosted model, refusing before anything is sent, each call and each
     refusal recorded; the key sealed and never drawn back; caps per task and per day; prices
     dated on the card.
   - Every firing alert has an evidence pack on Monitoring › Alerts, useful with AI off, and
     Explain draws only hypotheses whose every citation resolves into it.
   - The device page's Intent row says why each line differs, by class, and its lines, with
     every reader's, are masked at the source.
   - An intent change can be expressed as a per-device patch through the editor's own preview
     and commit; nothing yet draws it.
   - Every AI control wears one mark and says why it cannot answer, in place.
   - The tier's functions were proved clean for Allow, by run and by hand. Live work then went
     to measurement: 8.1's recorded cases from 17:10, and Explain's network context and
     prompt versions from 19:48 (382077e6, 553907ea), outside this entry.
   - Owed at close, each named in its commit's `Not-Done:`: the Alerts tab's and the AI
     card's boards and fidelity records (Saturday), Explain's recorded cases, feature 7's AI
     step and screen, C1680's contract step and C1697's fix.

#### Sources read (the first sub-tasks)

- `TZ=UTC git log --format='%h %ad %s' --date=format-local:... 7e4efab10..fc1d1f7c4` and each
  of the 15 commits' messages; `git show --numstat` and `--name-status` over them.
- docs/PHASE8_PLAN.md 15.12 as it stood at 5e6d4386 (the day table and the sprint's rulings),
  and 15.12 and 15.13 now.
- docs/TIER_HAND_CHECK.md, its first section ("2026-10-25: #64's 15 functions, at cfa0822b").
- docs/OPEN_FINDINGS.md at 7e4efab1, at fc1d1f7c and at HEAD: the Count, the rows C1673 to
  C1704, C1654, C1657 and C1471.
- docs/STANDING_APPROVAL_LOG.md's 2026-10-25 rows.
- docs/NSOT_WRITEUP_NOTES.md holds nothing of Phase 8.

#### Could not recover (the first sub-tasks)

- The hours per piece, as distinct from the span: no start time was recorded per piece.
- When the operator pressed Allow: no commit or row records it. The first live calls on
  record are 8.1's (750c0550, 17:10).
- When 8.0 was first deployed: 400f7f2d records the ruling, not the deploy. 750c0550, which
  holds every piece here but 15.13, was deployed at 17:21 (f174ddfa's message).

## Part III. Side campaigns

Threads that ran across stages rather than inside one: each started from one finding and followed its class. Their commits interleave with the stages', so each entry states the rule that selected them.

### Side campaign — Store hardening: from the settings erasure to one file-store module

*Backfilled 2026-09-29.*

**1. What it was**

It started on 2026-09-23. The onboarding wizard refused to create a device, the Cloudflare Access values were empty, and the cause turned out to be that `user_settings.json` had erased itself [4f8a0f1]. The same problem came back twice from other directions: a flaky settings test on 2026-09-25 (C20), and a credential override that disappeared on 2026-09-28 (C156, which led to C157). The campaign set out to find every store the program reads, modifies and writes back, and to establish whether a torn read or a concurrent writer could empty it. It gave most attention to stores whose loss cannot be rebuilt.

**2. How it was done**

- **The erasure.** It was a six-step chain [4f8a0f1]:
  - the save truncated the file in place;
  - a read landed in that window;
  - the unreadable file was read as `{}`;
  - the next write saved that `{}`;
  - the file then read as v0, and 107 defaults were seeded;
  - the blank peer allowlist trusted every peer.

  The fix separates *absent* from *unreadable*. An unreadable file raises `SettingsUnreadable` and is kept as `.corrupt-<ts>`; saves go through a temp file and `os.replace`; the posture panel draws the failure. `nmas-settings-diff` was added to recover which values somebody had chosen [a25bdba].
- **C20** added a temp file per write and `settings_lock()` (an RLock plus a cross-process `flock`) around all four read-modify-write sites. An AST scan requires the lock wherever a function both loads and saves [2a121ef].
- **C157** applied the same fix to the credential store [3a946bb]:
  - an unreadable store refuses on the write path and is preserved;
  - every write is logged with the key names it changes, never the values;
  - a save made outside the lock is refused.
- **`modules/filestore.py`** made that fix generic once [2449206]. It provides `PathLock`, `write_atomic` and `read_json_for_write`. The credential store, the NetBox created-object record, `rolled_back.json` and `devices.csv` all moved onto it.
- **The sweep.**
  - The first survey was static: 27 loaders that read an unreadable file as empty [3a946bb]. It was scoped by format (JSON), so it missed `devices.csv`.
  - The second survey listed every place the program writes a file, 85 of them. That is the population the property itself defines, and it found C160 [2449206; docs/LESSONS.md#the-sweep-stopping-rule "A SURVEY SCOPED BY FORMAT…"].
- **Controls.** Every fix has a control that removes the property and fails only its own test; 2449206 has eight [commit message]. The lost-update tests run the writers as separate processes.

**3. Issues encountered**

- **The erasure itself.** It has no register row; it is recorded in CLAUDE.md and NSOT_WRITEUP_NOTES. Its chain also exposed the fail-open peer allowlist [cd0696e].
- **Consequences recorded separately.** C7: the reseed froze every non-empty default. C28: settings that gate a guard were erased, and each was found only by the failure it caused [OPEN_FINDINGS].
- **C20.** The flaky test was caused by import-time binding. The real defect was a shared temp name plus unlocked writes, which corrupted the file. The shared temp name had arrived with the 09-23 fix itself [ca52ac1].
- **C156 (UNKNOWN).** An override left the credential store, and nothing records why.
- **C157.** The credential store had all three erasure ingredients: it read an unreadable file as empty, its lock worked within one process only, and it used one shared temp name. The 09-23 notes had said `credentials._save()` already had "the correct shape" [NSOT_WRITEUP_NOTES "The long fuse"].
- **C158.**
  - The created-object record could erase NetBox provenance for every list.
  - `rolled_back.json` was truncated in place with no lock, and a torn read lifted every rollback block.
- **C159.** The remaining stores in the sweep, where the loss is reconstructible or derived.
- **C160.** `devices.csv` had four problems:
  - it was truncated in place;
  - five read-modify-write paths held no lock;
  - Reorder dropped any device the order did not name;
  - Refresh Hostnames wrote back a copy that was minutes old.
- **Found while fixing the rest [2449206].**
  - C161: the migration backfill drops the `platform` column.
  - C162: a relative-path fixture put a lock file in the checkout root, and no guard noticed.
  - C163: one test error whose report was lost.
  - The new module's first test run hung, because lock depth was tracked per instance.

**4. How they were resolved**

- **Fixed:**
  - the erasure [4f8a0f1];
  - C20 [2a121ef];
  - C28, as a job-health row [b1fa4b0];
  - C157 [3a946bb];
  - C158 and C160, together, on filestore [2449206]. An unreadable rolled-back record now *blocks* every plan. Reorder keeps the devices it does not name, and Refresh applies only its renames.
  - The hang: lock depth is now tracked per (thread, path).
- **Deferred by the operator's stopping rule.** A sweep registers everything and fixes only its A items [2449206].
  - C159, C161 and C162 go to Stage 9.
  - C163 stays UNKNOWN until it recurs; the commit gate now keeps the whole run.
  - C7 is B and blocks 7.7.
  - C156 stays UNKNOWN; C157's write log answers it from now on.

**5. Numbers**

- **Commits.** Selection rule: a subject naming the erasure, C20, C157, C158 or C160. That gives 7 commits, 4f8a0f1 (2026-09-23 18:26 -0600) to 2449206 (2026-09-28 12:20 -0600): 4f8a0f1, a25bdba, 2a121ef, ca52ac1, f7a237f, 3a946bb and 2449206. The edge is ambiguous. With cd0696e (the peer allowlist), b1fa4b0 (C28) and 71ed99e (which recorded the survey lesson), the count is 10.
- **Elapsed time.** 4 d 17 h 54 min, in three bursts [commit dates]. The C157–C160 burst took 58 min.
- **Findings.** 4 fixed as primary (C20, C157, C158, C160). C28 fixed and C7 open as consequences. 5 registered and left (C156, C159, C161, C162, C163).
- **Measurements.**

  | Measurement | Value | Source |
  |---|---|---|
  | Defaults reseeded after the erasure | 107 | 4f8a0f1 |
  | C20 before the fix: two threads × 150 writes | file unreadable in 2 of 2 runs | 2a121ef |
  | C20 after the fix | 300 of 300 keys | 2a121ef |
  | C157 without the `flock`: two processes × 60 overrides | 76, 67 and 63 of 120 kept; **37–47% of writes lost** | 3a946bb |
  | Credential store at the time | 23 template secrets, 1 profile, 1 override | C157 row |
  | Surveys | 27 loaders, then 85 write sites | 3a946bb, 2449206 |
  | New tests | 4 + 12 (store integrity), 7 (settings concurrency) | counted |
  | Suite | 5197, then 5209 passed; 37 consecutive clean runs after the one error | 3a946bb, 2449206 |

**6. Where it left the product**

Every store whose loss is unrecoverable, or would lift a guard, now goes through one module. That module locks across processes, writes atomically and refuses to save over a file it could not read. The rest are named in C159.


### Side campaign — The Grafana rule audit: hand-built alert rules measured, and P.7 decided

*Backfilled 2026-09-29.*

**1. What it was**

On 2026-09-28 the operator was measuring a precondition for 8.6, the agent's triage reader. Grafana's rules view showed 16 rules, all inactive, while its Alertmanager held 2 active instances (C165) [05a0ccf]. Following that up exposed two rules that had been in no-data for days (C166). That led to the wider question of whether any hand-built rule had ever been verified (C168). The campaign set out to establish, rule by rule, whether each rule *could* fire on what the fleet produces, and whether it *had*.

**2. How it was done**

- **Read-only probes (3 to 6).** The operator ran them on the NMAS host, through NMAS's Grafana client and Grafana's datasource proxy [22cf328]. They collected:
  - each rule's expression, no-data setting and datasource;
  - the rule's own query over 24 h, then 7 days;
  - the syslog stream's labels, and its lines counted per IOS severity digit;
  - 30 days of state history.
- **The test for a rule.** A rule was judged by whether its query's extreme crosses its own threshold, not by whether it evaluates without error [796f2f7; NSOT_PLAN P.7].
- **Uncapped history.** After a capped read produced wrong verdicts, every history verdict was re-read one day per request. Any window that came back as a full page was split and read again [d99a260].
- **Rule fixes.** These are the operator's edits to rules NMAS does not own. They were specified in the register and dry-run first. The syslog fix refused to write unless every label named an inventory device [6ef9d8c].

**3. Issues encountered**

- **C165.** The two endpoints were not disagreeing. The control compared unlike counts (condition-firing instances against all active instances) [99ff600].
- **C166.**
  - `Interface down` had been in no-data since 2026-09-25T21:23:50Z, and `Critical syslog received` since 2026-09-27T08:40:50Z.
  - The syslog rule was not blind; it was miscoded. `|= "CRIT"` never matches IOS's severity digit.
  - The implementation's "never fired" was wrong. It had fired 9 times in 30 days, on mnemonic *names* containing CRIT.
  - The first attribution regex took IOS sequence numbers as devices, giving 11 "devices" [22cf328; 6ef9d8c; NSOT_PLAN P.7].
- **C167.** `prometheus_url` was empty while Grafana read Prometheus [5bb1cd7].
- **C168.** Of the seven hand-built rules [22cf328; OPEN_FINDINGS C168]:
  - gRPC is miscoded: a lost source's series vanishes, so its count never drops below 1;
  - `Interface down` reads a healthy network as no-data;
  - the syslog rule works by accident;
  - `IP SLA probe failing`, first read as never alerting, WORKS;
  - `Device unreachable` "never alerted" was false;
  - `Interface output discards` is noisy;
  - the syslog `host` label is the collector, so a syslog alert names no device.
- **Found outside the scope.**
  - The scrape targets are a hand-kept list: retired r5 is still polled, and r6 is polled by none [4ec7ffb].
  - A malformed register row passed every hygiene test [796f2f7].
  - C169: the ZTP responder sent a refusal before recording it. It was found by d99a260's own gate [d99a260].

**4. How they were resolved**

- **C165.** Closed as a measurement defect. A reader now names the endpoint it read and when [99ff600].
- **C166.** Closed after the operator's fix was read back. It alerts on severity 0–2 by the mnemonic's digit, takes the device from the origin-id, and treats no-data as OK; over 7 days it names r1, r3 and r4 [d99a260]. Severity 3 was deliberately left out (`SMART_LIC-3-COMM_FAILED` is expected under D4) [796f2f7].
- **C167.** Closed on measurement. `http://localhost:9090` is set, and NMAS's client counts 9 devices. The class goes to the 7.2 status bar [6ef9d8c].
- **gRPC and Interface down.** The operator's fixes read Normal [6ef9d8c].
- **C168.** Scheduled into **P.7**, decided 2026-09-28 and placed before 8.6 [4997141]. P.7 requires:
  - a generator per rule kind;
  - the expected set of members taken from the inventory;
  - one definition of "which device";
  - each rule shown able to cross its threshold on real data;
  - history read uncapped;
  - an expected alert rate per rule.

  Retire now names the scrape targets still polling a device it releases [6ff6fd0].
- **Also fixed.** The register-hygiene gap [796f2f7] and C169 [d99a260]. CLAUDE.md gained "A claim about ALL TIME needs a window that covers all time" [4997141; d99a260].

**5. Numbers**

- **Commits.** Selection rule: a subject naming C165–C168 or the P.7 decision. That gives 9 commits on 2026-09-28 (-0600), 05a0ccf (13:04) to 4ec7ffb (15:07): 05a0ccf, 99ff600, 5bb1cd7, 796f2f7, 22cf328, 4997141, 6ef9d8c, d99a260 and 4ec7ffb. The edge is ambiguous: 6991b32 (7.2 step 14) applies these rules in the reader, and 6ff6fd0 is 7.3 work; both are excluded.
- **Elapsed time.** 2 h 2 min 42 s in total. C166 was closed at 55 min [commit dates].
- **Findings.** C165–C168, plus C169 and the hygiene gap outside the scope.
- **Measurements.**
  - Syslog, 24 h: 3,155 lines, of which 1 was severity 2, 10 severity 3, 304 severity 4 and 2,828 severity 5; 0 contained "CRIT" in any case. 126 lines arrived in the last hour [OPEN_FINDINGS C166].
  - `host=nmas` on 3,151 of 3,151 lines [22cf328].
  - **Entered Alerting in 30 days, from the uncapped read** [d99a260]:

    | Rule | Alerts |
    |---|---|
    | `Device unreachable (SNMP)` | 38 |
    | `Interface output discards` | 229 in 2,305 transitions (the capped read showed 10) |
    | `Critical syslog received` | 9 |
    | `Interface down` | 6 |
    | `IP SLA probe failing` | 3 |
    | `gRPC telemetry stream lost` | 0 |
    | `Interface error rate elevated` | 0 |

  - gRPC: telemetry sources fell from 4 to 2 in 7 days, with 5 `Normal (MissingSeries)` recorded. It missed two incidents: 09-22 23:41 (about 20 minutes with every source silent) and 09-28 08:51–09:01 (r1 and r3) [OPEN_FINDINGS C168].
  - IP SLA: 73 failing runs in 7 days, across six probes [C168].
  - Nine polled addresses, of which eight resolve to devices [4ec7ffb].

**6. Where it left the product**

Three rules are fixed by the operator's hand. The requirement that a rule is verified by showing it can fire, not by showing it evaluates, is written into P.7, which is decided and not yet built.


#### Sources read (store hardening, the Grafana audit)
- `docs/OPEN_FINDINGS.md`: the preamble (the stopping rule); rows C7, C20, C21, C28, C156–C163, C165–C169.
- `CLAUDE.md`: the settings and store sections, filestore, "A SURVEY SCOPED BY FORMAT", "A lock's re-entrancy", "A claim about ALL TIME", and the test-table entries.
- `docs/NSOT_PLAN.md`: P.7.
- `docs/NSOT_WRITEUP_NOTES.md`: "The Access values were never set…", "An empty allowlist trusted everyone", "The long fuse".
- `git show` for these commits: cd0696e, 4f8a0f1, a25bdba, 2a121ef, ca52ac1, b1fa4b0, f7a237f, 3a946bb, 2449206, 71ed99e, 05a0ccf, 99ff600, 5bb1cd7, 796f2f7, 22cf328, 4997141, 6ef9d8c, d99a260, 4ec7ffb, 6991b32, 6ff6fd0.
- `git log --grep` for each ID, and `git log` of `modules/filestore.py` and the store-integrity test files. Test counts from `grep -c "def test_"`.

#### Could not recover (store hardening, the Grafana audit)
- **The date and time zone of the erasure's last settings write ("20:25:37").** The sources give the time only; CLAUDE.md calls it "the 2026-09-23 erasure".
- **Which writer truncated the settings file.** The chain was reconstructed from code and mtimes; no log of that write exists.
- **When and by what the hand-built Grafana rules were created.** They came from "earlier lab work", outside this repository.
- **The exact gRPC and Interface down expressions the operator applied.** They were edited in Grafana, and the commits record only that both read Normal.
- **Transition totals for rules other than `Interface output discards`.** They were not recorded.

### Side campaign — The verify family: the deploy's safety check, wrong in ten ways

*Backfilled 2026-09-29.*

**1. What it was**

Verify is the pipeline stage that decides whether a deploy or restore is rolled back. Over about two days it was found to pass, or to report a check it never made, in ten independent ways: C62, C64, C65, C66, C67, C68, C108, C114, C115 and C178 [OPEN_FINDINGS C178 row; NSOT_WRITEUP_NOTES "ten independent ways"]. None was found by reading the code for correctness. Each came from asking the same code a new question [f1277c5]. The rollback outcomes (C112) were fixed in the same campaign.

**2. How it was done**

- **Real captures.** A read-only probe on the NMAS host captured `show` output from r3, r1, s1 and s3. It ran from a `git archive` copy at `eecc900`, with bytecode off, through the pipeline's own reader, and redacted everything before it left the host [tests/fixtures/operational/README.md; fe61c33]. Each defect first got a strict expected-failure test built from a capture, checked with `--runxfail` to confirm it failed on its own assertion [fe61c33]. The fix commit removed the markers [a8019b4].
- **The rule.** "A parser's test is built from files in this directory, never from a sample typed into the test" [README]. A second sweep covered the other parsers (topology, NetBox cables) with 28 more captures, and the probe became a tool, `scripts/nmas-capture-output` [b2924e3].
- **Other questions.** A real restore (C70's re-run) found C108. The operator's questions "what counts as failure" and "what if the rollback fails" found C114, C115 and C112, and C114 was demonstrated through `_stage_verify` with the deploy path's own parameters [OPEN_FINDINGS C114]. Designing the rollback acceptance run (C117) found C178 [bc67b4f].
- **Controls.** Every fix carried mutation controls, each restored from a copy [a8019b4, d214f24, 224bb8f, 2abf4b7].

**3. Issues encountered**

- **C62**: verify read only the first routing protocol it found. Real coverage was 4 of 9 devices, vacuous on r3, r4, s1 and s2, and not applicable on r6 [fe61c33].
- **C64**: the BGP pattern expected eight fields, but IOS prints ten, so it counted nothing in either state. r3, r4 and r5 read bgp 0->0 in every recorded deploy [fe61c33].
- **C65**: RIP read the empty table of the `"application"` pseudo-protocol that both platforms print first [C65 row].
- **C66**: route retention read the Networks column (4 where r3 has 30) [C66 row].
- **C67**: the canary passed on any "up", and Loopback0 is always up [C67 row].
- **C68**: any count above zero counted as "progress", so a permanent partial loss read "not yet converged" and never failed. The C62 fix's own test found it [C68 row].
- **C69** (related): there were two `show ip bgp summary` readers; topology's was right and the deploy's was wrong [b2924e3].
- **C108**: the protocol list came from the BEFORE state. A restore of ` ipv6 ospf 1 area 0` on r2 reported "checked ospf, rip, ripng", without OSPFv3 [C108 row].
- **C112**: a failed rollback was drawn as "rolled back". A device with no pre-change file was recorded nowhere, and a sent undo was never read back [C112 row].
- **C113** (context): no failure in about 20 real verify runs on the host; mostly it could not fail [d214f24].
- **C114**: the neighbour tolerance was 1 (`drop <= 1`). In the demonstration, RIP 1->0 with routes 22->3 passed [C114 row].
- **C115**: `_deploy_one` passed `skip_route_check` on every deploy and restore, while the screen printed "routes 22 -> 22" as if it had compared them [C115 row].
- **C116**: verify checks only for loss, never for the change itself [C116 row].
- **C120**: found while fixing C114. A control's same-size edit survived its restore in bytecode [224bb8f].
- **C178**: `convergence.wait_for` returns at its first passing read, 10 s in, while IOS holds a BGP session for up to its 180 s hold time [C178 row]. The fix commit found it was worse than that: when the first post-push count matched, verify did not wait at all [2abf4b7].

**4. How they were resolved**

- **Fixed 2026-09-27 [a8019b4]:**
  - C62: every protocol is compared, with `checked_protocols` recorded per device.
  - C64: the ten-field row is read, and established sessions are counted apart from configured ones.
  - C65: the RIP section is read.
  - C66: the route count is networks plus subnets.
  - C67: the canary needs a non-loopback interface up/up.
  - C68: progress now means the count ROSE.
- **Fixed 2026-09-27, the rest:**
  - C69: one BGP reader [b2924e3].
  - C108: verify carries the target intent's protocols. A declared protocol still down is not passed and not rolled back [9b39b3a].
  - C112: six named rollback states, with a read-back over a fresh connection [d214f24].
  - C114: tolerance 0, the operator's decision.
  - C115: the route check runs, with a 90 s `routes` settle window (the operator's decision) [224bb8f].
- **Registered and left by decision:** C116 [224bb8f].
- **C178: BUILT 2026-09-29 overnight [2abf4b7].** Verify stamps each device's push time and reads BGP once more no earlier than the configured hold time after the push. A session gone by then, or an unreadable table, fails verify. The stated cost: up to 180 s longer for BGP devices (r3, r4). It is not closed. Two things remain: the operator's `show bgp all neighbors` capture, so the negotiated hold time can replace the configured bound, and C117's real-device loop [C178 row; 2abf4b7 Not-Done].

**5. Numbers**

- **Commits.** Rule: commits whose subject or body registers or fixes C62, C64–C68, C108, C112, C114, C115 or C178. That gives 10: d11955d, fe61c33, a8019b4, 9b39b3a, d214f24, 232d001, 224bb8f, bc67b4f, f1277c5, 2abf4b7 [git log --grep]. b2924e3 (C69, the one BGP reader) would make 11. Not counted: three commits that only added captures during other work (9f49a33, dc14f3b, 2083313), and commits that merely mention an ID (e.g. 5039740).
- **Elapsed.** From d11955d (2026-09-27 07:17:17) to 2abf4b7 (2026-09-29 01:34:55): about 42 h 18 min [git].
- **Findings.** 10 verify defects (above), plus C112, C69, C113, C116 and C120 found along the way.
- **Captures.** 81 capture files plus a README at HEAD [ls], added by five commits (24, 28, 24, 4, 2 added files; the first 24 may include the README).
- **Suite.** 4509 passed with 6 expected failures at fe61c33, then 4521 at a8019b4, and 5757 at 2abf4b7 [commit messages].
- **Controls fired.** Six at a8019b4 [a8019b4], and three at 2abf4b7 [2abf4b7].

**6. Where it left the product**

Verify now reads every declared protocol from real-shaped output. It waits out neighbour losses and route shrinks, and it says what each rollback achieved. Its last known gap, the BGP hold time, is built and still awaits confirmation on a real device.

### Side campaign — Mode B's probe: measuring which removals are safe

*Backfilled 2026-09-29.*

**1. What it was**

Mode B (removing a line the device has and intent lacks) was gated so that a line is removed only where `scripts/nmas-removal-probe` MEASURED, on the device's platform, that `no <line>` removes exactly that line. The operator's words: "ask the platform rather than reason about it" [cbeccc9]. The campaign built the probe, ran it on s4 (cisco_ios) and r3 (cisco_iosxe), and wrote `modules/nsot/removal_measured.json`.

**2. How it was done**

- For each shape in `removal.SHAPES`, the probe:
  - adds a scratch instance (`NMASPROBE` names, RFC 5737 addresses, Loopback199);
  - sends exactly what Mode B would send;
  - classifies the read-backs as exact, broader, different, incomplete or refused;
  - removes the scratch and puts back anything lost;
  - requires the device to be EQUIVALENT to its state before, or stops with NOT RESTORED as its first line.
- It changes only the running config, never saves, holds the device, and runs dry by default [cbeccc9].
- The operator ran it and shared the output files (`/dev/shm/removal-*.json` on the host). Records were merged from the probe's own output [6abe7e9, 5bd8230, 6ebc3e9, d9659d4].
- The gate is an allowlist. Until the first run, nothing was removable [cbeccc9].

**3. Issues encountered**

- **Dry run, C192.** The dry run printed `router bgp 65000`. At `--apply` the probe would have added a neighbour to r3's LIVE AS 65001 process, the one peering with r5. A device with no BGP recorded `failed`, a fact about the run posing as a fact about IOS [C192 row].
- **s4, first run.** The probe stopped with NOT RESTORED after `global.logging-buffered`. Removing `logging buffered 16001` left `no logging buffered`, so buffered logging was OFF, not at its default [6abe7e9].
- **C193.** The probe's repair used the residue calculation, whose setting key reduced `no logging buffered` and s4's own `no logging console` both to `logging`. The same key blinded Mode B's candidate list, the previews' "will NOT be removed" list and rollback's previous-value lookup [C193 row].
- **s4, second run.** `access-list 97 permit 192.0.2.1` removal also removed `permit 192.0.2.2` (broader). The route-map sequence, applet, prefix-list and named-ACL shapes were exact [5bd8230].
- **C194.** The probe did not record whether its repair sent anything. "No repair needed" was read from s4's second run and written in 5bd8230's message; neither was in the output [C194 row; b066324].
- **r3, first run, C195.** Both ACL shapes "did not land":
  - `plan_for()` dropped the read-back matching;
  - IOS-XE displays a numbered ACL as `ip access-list standard 97` / ` 10 permit X`.
  - The operator's point: in that form a numbered entry would have been classified as `named-acl.entry` and borrowed its safe measurement [C195 row].
- **C196.** One removal, two forms, two answers. The top-level form on IOS deleted the list, and the list form on IOS-XE removed one entry [C196 row].
- Found beside them: C200 (a rollback of a pushed `no` line can send `no no <line>`) and C201 (positive keys that share a keyword) [602f962]. C191 (the device-writer scan missed scripts) was registered when the probe passed the suite unnoticed [cbeccc9].

**4. How they were resolved**

- **C192: fixed before the run [ddf7713].** The live BGP shape runs only with `--allow-live-bgp`. A shape the run could not ask about is `unmeasured` and never enters the record, and neither does `failed`. A shape reads `exact` only if every example did. BGP stayed unmeasured by choice on both platforms [6ebc3e9, d9659d4].
- **logging buffered: classified `overrides_default` and retired from the probe, refused by name [6abe7e9].** s4 was restored without a reload by reading the default from s3, a sibling on the same image: `logging buffered 8192 debugging` [1964f7d].
- **C193:** the probe's repair was switched to a plain difference of the read-backs the same night [6abe7e9]. The key itself was FIXED 2026-09-29 [602f962]: a `no` form is keyed on its whole remainder and pairs with a unique positive by prefix, across all three consumers.
- **C194 and C195: fixed together [6ebc3e9].**
  - Each example records its restore.
  - The locator finds the displayed form.
  - `numbered-acl.list-entry` is its own shape.
  - Results are filed under the shape the device displays (`shown_as`).
  - A re-run proved no repair was needed [d9659d4].
- **C196: left refused.** Nothing needs it, and sending an undisplayed form would break the verbatim rule. It is UNKNOWN pending an IOS list-form exemplar [C196 row].
- **C200 and C201:** registered, not fixed, under the stopping rule [602f962].

**5. Numbers**

- **Commits.** Rule: path history of the probe and the record, plus `--grep` for the probe and C192–C196. That gives 11: cbeccc9, ddf7713, 6abe7e9, 319b593, 1964f7d, 5bd8230, b066324, d4ccd0a, 6ebc3e9, d9659d4, 602f962 [git].
- **Elapsed.** cbeccc9 (2026-09-28 20:53:57) to d9659d4 (23:13:52) is 2 h 20 min. Including the C193 key fix, 602f962 (2026-09-29 01:28:43), it is 4 h 35 min [git].
- **Runs.** Four device runs recorded: s4 twice and r3 twice [the four merge commits]. The dry run was also seen before r3 [C192 row].
- **Measurements** [removal_measured.json]:
  - **cisco_ios:** 8 exact (load-interval, description, snmp-server community, logging host, route-map sequence, applet, prefix-list entry, named-ACL entry), 1 broader (numbered ACL entry), 1 `overrides_default` (logging buffered).
  - **cisco_iosxe:** 9 exact: the same seven non-ACL shapes (load-interval, description, snmp-server community, logging host, route-map sequence, applet, prefix-list entry), plus the named-ACL entry and `numbered-acl.list-entry`. The top-level numbered form is recorded unmeasured with its reason (IOS-XE never displays it). BGP is unmeasured on both.
  - `removal.SHAPES` holds 11 shapes at HEAD [read-only import].
  - The snmp community was measured exact on IOS from three examples: plain, with an ACL, and with a view [6abe7e9].
- **Findings.** C191, C192, C193, C194, C195, C196, C200 and C201.
- **Suite.** 5616 passed at cbeccc9, then 5640 at d9659d4, and 5745 at 602f962 [commit messages].
- **Rules recorded in CLAUDE.md** [319b593, d4ccd0a]:
  - "Refusing by resemblance is safe; allowing by resemblance is not."
  - "A probe that continues past a failed restore measures its own damage."
  - "A clean result cannot prove a mechanism that was not exercised."

**6. Where it left the product**

Mode B can remove a line only in a shape measured exact on that platform. That unlocked r2's ` no load-interval 30` [6ebc3e9], and the numbered ACL entry that an unmeasured Mode B would have destroyed on IOS is refused by measurement.

#### Sources read (the verify family, Mode B's probe)
- `docs/OPEN_FINDINGS.md`: rows C62, C64–C68, C108, C112, C113, C114, C115, C116, C117, C178, C192–C196, C200, C201
- `docs/NSOT_WRITEUP_NOTES.md`: "The deploy's safety check was wrong in ten independent ways", "The line the tool could not remove"
- `docs/NSOT_STAGE7_PLAN.md`: Mode B's measured-gate and probe paragraphs (around lines 1750–1800 and 1920–1935)
- `CLAUDE.md` (in context): the verify, probe and resemblance rules
- `tests/fixtures/operational/README.md` and a listing of the directory
- `modules/nsot/removal_measured.json`; `removal.SHAPES`, via a read-only import (no bytecode written, checked)
- `git log` and `git show` for the 21 commits cited

#### Could not recover (the verify family, Mode B's probe)
- The exact number of verify runs before and after the fixes on the host: only C113's "about 20" is recorded. The run history lived in a rotating log and in per-device audit files that each run overwrites [d214f24].
- The date and time of the probe's dry run, and whether one was run on s4: the dry-run output is not committed; only C192's row records that the operator read it before r3.
- Whether s4's second run needed any repair past its teardowns: the probe did not record it then (C194). That is the point of the finding.
- C178's real-device outcome: it is awaiting the operator's capture and C117's run, so no result exists yet.
- Whether the first capture commit's 24 added files include the README: this was not separated, so "81 captures plus README" is taken from the directory at HEAD.

### Side campaign — Restore intent's first live runs: five runs to a restore on IOS

*Written 2026-12-07, the turn the fifth run restored the switch.*

**1. What it was**

Restore intent (RESTORE_OR_KEEP_DESIGN item 2, C4469) replaces a device's whole configuration by its rendered intent with `configure replace`, on the device's own timer. It was built, reviewed and hand-checked without touching a device [7f867f2c, 05715fb8, 4a05883e, f413cb92]. The campaign ran it on the switch s1 (vIOS-L2) from a harness in planned windows until it restored, fixing what each run showed before the next.

**2. How it was done**

- `scripts/nmas-restore-run` printed the preview and ran the operation, the device first at its intent, so any difference a run left was the file's, not the device's [3f642c8d].
- Each run was read from its record and the replace's own answer, counts and names only; a run that did not restore was a register row, fixed with controls, reviewed where it changed the device-write path, gated and deployed before the next.

**3. Issues encountered**

- **Run 1 (21:19 UTC), C4473.** The switch writes its flash in silence after the filename's answer; a 2 s quiet read cut the copy off, so the run stopped at the rollback file with nothing replaced [C4473 row].
- **Run 2 (22:10 UTC), C4474 and C4475.** "%The input file is not a valid config file": a file not led by the `version` line the device prints is refused whole [C4474, C4475 rows].
- **Run 3 (23:18 UTC), C4476 to C4478.** Five passes never converged and IOS aborted the rollback, which Mercury read as a failure needing rollback (C4476). Each pass removed the boot markers the device prints and cannot remove, and swapped its unnumbered ACL entries for the file's numbered ones (C4477); the first pass removed its three banners, which intent cannot hold and the comparison never sees (C4478).
- **Run 4 (01:40 UTC).** The markers and ACLs converged; the banners failed to apply in every pass from the printed `^C` delimiter. The switch's own archive copy, read with `more /binary`, holds the byte 0x03 for each delimiter.
- The reviews: C4477's two found H1 (device numbers reordering evaluation), M1, H-a, M-a, M-b and L-a, L-b; C4478's a HIGH (a banner cut at a bare `!`); the delimiter change's a MEDIUM (the preview's kept names lost).

**4. How they were resolved**

- C4473: the copy's answer read until the prompt returns [f60e7c86].
- C4474, C4475: the file led by the device's version line, a refused replace read as Not restored [4ff5437a]; C4476: an aborted replace read as refused [38f0f06a].
- C4477: the file in the device's own forms, where intent and the device agree (version line, boot markers, each access list numbered as the device numbers it, in intent's order) [c9d0b4a2].
- C4478: what the device holds and intent cannot is kept as it holds it, and the preview names it [92bc4d11].
- The banners: each kept banner's delimiter given as 0x03, shown as `^C` [012928e8].
- **Run 5 (02:20 UTC): RESTORED.** At intent on a new session, the timer confirmed, both files removed; "Total number of passes: 0"; the new saved config equal to the committed golden (receipt 7ddb77bab9234f25).

**5. Numbers**

- **Commits.** Rule: `git log -E --grep='C44(69|73|74|75|76|77|78)'` from the harness fix on: 7 (3f642c8d, f60e7c86, 4ff5437a, 38f0f06a, c9d0b4a2, 92bc4d11, 012928e8) [git].
- **Elapsed.** Run 1 at 2026-12-06 21:19 UTC to run 5 at 2026-12-07 02:20 UTC: 5 h 1 min, five runs, 51, 68, 142 and 40 minutes apart (run 3's three findings took three deploys) [run records; deploy times].
- **Findings.** C4473 to C4480: six fixed (C4473 to C4478), two registered C (C4479, C4480).
- **Still open.** The IOS-XE router's run (numbered entries, remarks) waits on its archive, which waits on the operator's first Approve (C4470); Keep device… and the incident card's buttons (items 3 and 4).

## Part IV. Across the stages

Collected from what the project already records, with citations in brackets. "CLAUDE.md" means its "Things to Keep in Mind" unless another section is named; "NOTES" is NSOT_WRITEUP_NOTES.md, "S7" NSOT_STAGE7_PLAN.md, "PLAN" NSOT_PLAN.md; register rows are cited by ID. *Backfilled 2026-09-29; kept current as stages close.*

### Patterns

#### 1. The proxy population

**Pattern.** A check's population is defined by something that usually
coincides with the property, not by the property itself, so it stops covering
the property when the proxy moves [docs/LESSONS.md#populations-by-property "A GATE TABLE KEYED ON HTTP METHOD
MISSES A GET THAT CHANGES A DEVICE"].

**Instances, in order** (the operator's list, 2026-09-26, extended since):
- The drift checker enumerated the legacy golden store, not the inventory
  (Phase 3.3, fixed 2026-09-23) [docs/LESSONS.md#populations-by-property "The drift check's population is the
  inventory"].
- The NetBox census compared identity (`id:display`), not assignment, so a
  moved address read as unchanged [CLAUDE.md, same list].
- Approval scheme 2 keyed on the bound device set, not the template (D11).
- The restore preview iterated the ref, not the inventory (C23, fixed by P.3
  step 5, 2026-09-26).
- The gate table was keyed on HTTP method, not on reaching a device (B16,
  2026-09-26).
- The agent's "read-only" tools meant "not config mode", not "cannot change
  anything" (P.3 step 8, the operator's sixth).
- B11's "no GET returns a secret" planted secrets only in stores it knew (C55,
  C56, 2026-09-27).
- C77: the same leak class in POSTs, missed because B11's population was GETs
  (2026-09-27).
- C121: "the false-green class is zero" was true of the list, false of the
  tool (2026-09-27).
- "The tool knows every change by construction" (8.7, 2026-09-27): changes
  through the tool standing in for changes to the device.
- The first store-hardening sweep listed JSON loaders and missed devices.csv
  (C160, 2026-09-28) [docs/LESSONS.md#the-sweep-stopping-rule "A SURVEY SCOPED BY FORMAT FINDS WHAT SHARES
  THE FORMAT"].

**Corollary** (the operator's): a proxy population is a dependency on
something staying true that nobody is watching.

**Mechanical answers.** One gate table, checked both ways with floors
(`modules/route_gates.py`, `tests/test_route_gates.py`); the GET and POST
secret sweeps with stores tied to the storage checker's secret classes
(`test_no_get_returns_a_stored_secret.py`,
`test_no_post_returns_a_stored_secret.py`); an allowlist for read-only
commands (`modules/readonly_commands.py`, C61); the drift population test
(`test_drift_population.py`); a declared-green toast scan
(`test_results_are_drawn.py`). The general rule: "Constrain the shape; do not
only enumerate the instances" [CLAUDE.md, the operator's naming, 2026-09-27].

#### 2. The verify family

**Pattern.** The deploy's verify, which decides rollback, passed or reported
a check it never made, ten separate ways [NOTES "The deploy's safety check
was wrong in ten independent ways"].

**Instances:** C62, C64, C65, C66, C67, C68, C108, C114, C115 and C178, each
with its cause and fix in the side campaign's entry ("The verify family:
the deploy's safety check, wrong in ten ways"), which is where they are
described; they are not repeated here. Measured effect before the fixes: on
eleven recorded deploys the routing check was real on four devices and
compared 0 with 0 on four [NOTES "The deploy's verify, against real
output"]. None was found by reading the code; each came from asking the same
code a new question. A sibling: two BGP summary readers, topology's right and
the deploy's wrong (C69).

**Mechanical answers.** Real captures in `tests/fixtures/operational/`;
`tests/test_pipeline_reads_real_output.py`, with strict expected failures
confirmed by `--runxfail`; one BGP reader, pinned by AST
(`test_other_readers_real_output.py`). Rule: "A CHECK THAT ACCEPTS THE FIRST
HEALTHY READING MUST WAIT OUT THE SUBJECT'S OWN SETTLING TIME" [CLAUDE.md,
C178].

#### 3. A check satisfied by something other than its property

Also named the vacuous pass and the control that passes.

**Pattern.** "A TEST THAT PASSES IN BOTH CASES SHOWS NOTHING" [CLAUDE.md, B9];
its inverse, "a gate that always REFUSES is the same defect as one that always
passes" [CLAUDE.md, P.4 step 4].

**Instances, in order:**
- "Real checks positioned where they cannot fail", six numbered:
  `assert_no_negation` returned `None`; approval validated a different
  template directory; `assert_merge_only` compared `intended` with itself;
  rollback's two conditions; `_restore_config` as a merge;
  `assert_rollback_provenance` saw only `no` lines [NOTES "A family of its
  own"].
- Four controls that could not fail, in Stage 2 (a dry run returning before
  the chain; an `ssh` failing at key exchange printing PASS; a count
  matching a comment; a marker substring) [NOTES "Four controls that could not
  fail, in one stage"].
- A hand-rolled harness in 4C.8 that silently skipped tests; the first genuine
  run was 2,638 passed and 6 failed [NOTES "The harness that could not tell
  'passed' from 'never ran'"].
- B9 (2026-09-26): `rclone delete` exited 0 without touching the file.
- `nmas-deploy --offline` could not pass on any commit, and its red result was
  read as the acceptance (P.4, 2026-09-26) [CLAUDE.md].
- C110 (2026-09-27): "no commit carries `Source: restore`" could not have come
  out otherwise; C111 the second half.
- The integration status "never probes" control passed on the error handling
  (2026-09-28) [docs/LESSONS.md#every-check-shown-able-to-fail "A CONTROL THAT WORKS BY BREAKING SOMETHING MUST
  CHECK THE BREAK WAS OBSERVED"].
- C120 (2026-09-27): a control's mutation survived in bytecode.
- C194 (2026-09-28/29): the removal probe did not record whether its repair
  ran [docs/LESSONS.md#every-check-shown-able-to-fail "A clean result cannot prove a mechanism that was not
  exercised"].
- A check whose NAME claims more than its code (2026-09-28): the daily
  restore test decrypts nothing, and its pass was read as proof the encrypted
  copies can be read (C144); `nmas-breakglass verify` proved the record opens
  and was claimed to settle whether it was current (C182); a backup key's
  export matched by hash on both hosts and could not be imported (B8)
  [docs/LESSONS.md#confirm-the-result "A CHECK THAT THE ARTEFACT ARRIVED CANNOT SEE WHETHER IT WORKS
  THERE"].
- C221 (2026-09-29): the break-glass row read "current" because an export
  was WRITTEN; the file had been deleted before it reached anywhere.

**Mechanical answers.** Floors on every scan (`_the_scan_finds_something`)
[docs/LESSONS.md#floors-and-independent-controls "An assertion over a set difference passes vacuously"]; about 180
built-in controls in 72 files, run every time, and about 330 one-off mutation
controls [TESTING.md "Negative controls"]; restore a mutation from a copy,
never git; `PYTHONDONTWRITEBYTECODE=1` in `scripts/nmas-test` (C120); a
control is valid only when the aimed tests fail, not by crashing [CLAUDE.md].

#### 4. Absent versus unreadable

**Pattern.** A reader that turns an unreadable store into an empty one lets
the next write persist the emptiness [docs/LESSONS.md#subsets-and-distinct-states "Absent and unreadable are
different facts, and collapsing them erased the settings file"].

**Instances:**
- The settings erasure, 2026-09-23: truncate in place, `{}` on unreadable,
  107 defaults reseeded, Cloudflare Access config blanked [docs/LESSONS.md#many-people-tabs-and-processes "Five
  defensible mechanisms composed into an invisible failure"].
- The NetBox modification record would have been erased the same way;
  "Absent and unreadable are different facts, for the third time in this
  project" [CLAUDE.md, §21].
- `/onboard/pending` must answer `ok: false`, not an empty list [docs/LESSONS.md#subsets-and-distinct-states "A
  banner that renders 'none pending' because the query FAILED"].
- C130 (2026-09-28): a failed NetBox read treated as "gone", so a preview
  forgot provenance.
- C157 (2026-09-28): the credential store.
- C158 (2026-09-28): the created-object record and `rolled_back.json`.
- C172 (open): `remote.json` unreadable read as no remote.

**Mechanical answers.** `SettingsUnreadable`; `.corrupt-<ts>` preserved;
`read_json_for_write` refuses (`modules/filestore.py`, C158); `_nb_read_by_id`
answers `ok`, `gone` or `unreadable` (C130).

#### 5. The store-hardening family

**Pattern.** A store the program read-modify-writes without a cross-process
lock, a per-write temp file and a refusal on unreadable can lose data or
lift a guard [CLAUDE.md `modules/filestore.py`].

**Instances:**
- C20 (2026-09-25): settings; a shared temp name and no lock left the file
  unreadable in 2 of 2 runs. It was introduced by `4f8a0f1`, the fix for the
  erasure [docs/ARCHITECTURE.md "Every read-modify-write of `user_settings.json` holds
  `config.settings_lock()`"].
- C157 (2026-09-28): the credential store had the three erasure ingredients;
  without the flock, 37 to 47% of writes were lost [CLAUDE.md, `test_
  credential_store_integrity.py` row].
- C158 (2026-09-28): the NetBox created-object record and `rolled_back.json`.
- C160 (2026-09-28): devices.csv, truncated in place, five paths with no lock;
  found only by listing all 85 write sites.
- C161: found inside C160's fix and left, the stopping rule's first
  application [OPEN_FINDINGS "The stopping rule for a sweep"].
- C213 (2026-09-29): the retry log, the audit of every decision to re-send a
  failed change, read an unreadable file as empty and wrote back by
  truncating in place; fixed when revert and retry reached the Device page.
- C159 (open, Stage 9): the approval queue saves on every read, the likely
  mechanism of a transient Needs attention row whose cause was not logged.

**Mechanical answers.** `PathLock`, `write_atomic`, `read_json_for_write`;
`test_settings_concurrency.py`, `test_credential_store_integrity.py`,
`test_store_integrity_c158_c160.py`. A side finding: re-entrancy belongs to
the path locked, not the lock object (C158) [CLAUDE.md].

#### 6. A fixture that cannot exhibit the case

**Pattern.** The assertions are exact, and the input can never reach them
[docs/LESSONS.md#fixtures-that-reach-the-case "A FIXTURE THAT CANNOT EXHIBIT THE CASE — a third variety"].

**Instances:**
- `TestMergeCommands.RUNNING` held every container, so the duplicate stanza
  header was unreachable (branch site, 2026-09-24).
- `FakeNetBox` had no foreign keys, so it could not cascade.
- `SourceFileLoader` hides a definition below the `__main__` guard.
- `nmas-seed-status`: tests used absolute paths, the host a relative one (C6).
- C64, C65 (2026-09-27): BGP and RIP samples typed from memory.
- The `/deploy/apply` payload provider only produced a refusal; the undrawn
  list rose 99 to 106 once it produced a deployed row [docs/LESSONS.md#fixtures-that-reach-the-case "A CHECK IS
  ONLY AS GOOD AS THE STATE ITS FIXTURE CAN REACH"].
- C72 (2026-09-27): fourteen empty record collections.
- C96 and C85: fixtures that never reached a drift run or a stored import.
- M4 (2026-09-27): tests built an AF_INET socket; systemd hands over a
  dual-stack IPv6 one.
- 7.1 step 5: a fixture that could not DISTINGUISH two states, r2's password
  equalling its account name [docs/LESSONS.md#fixtures-that-reach-the-case "A fixture can fail to DISTINGUISH
  two states"].

**Mechanical answers.** Parser tests from captures only; `EMPTY_IN_FIXTURE`
with a ceiling (C72); "build a renderer's test input from the route"; real
pieces allowed in a constructed arrangement [docs/LESSONS.md#fixtures-that-reach-the-case "A fixture sometimes
has to build a state the live fleet does not currently offer"].

#### 7. A gate keyed on something that moves for unrelated reasons

**Pattern.** The gate's key changes for reasons that are not the gate's
business, so it revokes or refuses what nobody changed [CLAUDE.md "A GATE
KEYED ON SOMETHING THAT MOVES..."].

**Instances:**
1. Phase 3c: gating deployability on intent drift (caught in design).
2. Approval scheme 1 hashed host_vars, so a deploy revoked its own approval.
3. Scheme 2 keyed on the bound device set, so onboarding revoked a platform's
   approval (D11, D2).
4. `not_already_type_9` refused every rotation after Stage 2 (B13,
   2026-09-26), found while a credential was exposed.

A related case: the onboarding approval gate that no first device could
satisfy (4C.8) [docs/LESSONS.md#populations-by-property "Template approval is an ADVISORY on the onboarding
path"].

**Mechanical answers.** Scheme 3: the template closure hash, per-device
fidelity in `blocking_reasons` (P.5, built 2026-09-26) [PLAN P.5]. The
signature to watch: "something was revoked, or refused, that nobody had
changed".

#### 8. Computed, carried, drawn nowhere

**Pattern.** The server computes a value, the payload carries it, and nothing
draws it [docs/LESSONS.md#a-stated-problem-is-a-hypothesis "The edge caches HTML and not JSON"; "four defects of the
shape" in one night].

**Instances:**
- The drift scheduler wrote `next_ts`, which nothing read (the "`next_ts`
  shape").
- The agent panel's three client guards (Phase 3.3).
- `loadOnboardPending` had no caller outside its own banner (4C).
- The DHCP review branch (Phase 2 DHCP, "for the fifth time").
- C85 (2026-09-27): the NetBox import's C8 fields in the stored summary,
  drawn nowhere.
- C96: the drift panel drew none of its last run.
- C138 (2026-09-28): drawn but unreadable (light text on near-white).

C138 marks the stated limit of the mechanised checks [OPEN_FINDINGS C138;
TESTING.md "What is NOT tested"].

**Mechanical answers.** Executing the shipped JavaScript in duktape against
real payloads (`test_agent_panel_renders.py`); `test_payload_is_rendered.py`
(7.0 (3)); `test_results_are_drawn.py` (7.1 step 1).

#### 9. "Success" meaning no exception reached the top

**Pattern.** `ok` or `success` recorded that the code did not crash, not that
the work happened [docs/NSOT_PLAN.md "'Success' must mean something happened"].

**Instances, as counted by CLAUDE.md:**
1. The background agent: 27 runs, zero tool calls, one `success: true` with
   nothing in it.
2. `bind_credentials_step`.
3. `_sync_list_to_netbox_impl` (`ok` with every device in `failed`).
4. The sanitiser's exit code.
5. Kea's envelope, `ok: True` around `{"result": 1}` ("Fifth instance").

The colour form arrived later: green on a partial success (C85, C121, Save
All, onboarding Create) [CLAUDE.md "Colour is part of the result"].

The exit-code cousin: "An exit code that cannot distinguish the case it is
used to check proves nothing about it", three instances (`rclone delete`,
`rclone copy`, systemd `Result=success` for a missing unit) [CLAUDE.md].

**Mechanical answers.** An agent run's `outcome` of `ok` / `failed` /
`interrupted` / `inconclusive`; Kea's `ok` decided from Kea's per-service
result; `FALSE_GREEN` and `GREEN_TOASTS` in `test_results_are_drawn.py`.

#### 10. A rule keyed on the platform when it was about the deployment

**Pattern.** A rule true of every device that existed when it was written
fails for the first device that arrives by another route [docs/LESSONS.md#nothing-lab-specific-in-the-product "A RULE
KEYED ON THE PLATFORM WHEN IT WAS REALLY ABOUT THE DEPLOYMENT", P.6,
2026-09-27].

**Instances:**
- `RESERVED_INTERFACES` refuses Gi1 on `cisco_iosxe`.
- `clab_target_for()` resolves an unknown lab to rcn-lab1 (C50).
- The SSH key was skipped for `cisco_iosxe` (M4).
- `VRNETLAB_INJECTS_USER` gave a ZTP render `password 0` (C52).

ZTP was the first route to break all four [P6_ZTP.md §8].

**Answer.** A search method, not a test: "anywhere the code asks WHAT a
device is to answer HOW it got here", and grep the justifications for
"vrnetlab". C52 is fixed with the form as a deployment property, pinned both
ways. No structural check is recorded.

#### 11. A status claim ahead of the thing it describes

A document or a status says a thing is done, built or scheduled, and the thing it describes is not in that state. Instances: C122 ("onboarding and NetBox Remove retrofitted" meant their results, not their previews, 2026-09-27); D6 (a register row left in Scheduled for three days after P.3 step 2 had removed the route it described, found 2026-09-29); C38 (7.2 declared built without one of its scheduled sources, found 2026-09-29). The two later ones were found by the writeup's backfill reading the scheduled rows against the code, which is what a stage close now does: acceptance item 14 requires the entry, and the entry lists the stage's findings and what became of them, so a scheduled source left unbuilt is named when the stage closes, not days later. The general rule it joins: a document asserting a property the code does not have stops the next person looking [CLAUDE.md].

#### 12. Further named families (brief)

- **Coverage inherited, not designed.** Found by adding one member: drift over
  the legacy store, clab-sync and r6, the sanitiser's hardcoded `ROUTERS`
  list [CLAUDE.md; NOTES "Coverage that was never designed, only
  inherited"].
- **A rule that never reaches what already exists.** Five instances, the
  `.gitignore` top-up the cleanest [NOTES "Five times"]. Answer: rules applied
  on access (`ensure_repo_hygiene()`).
- **Prose about code is not code; a pattern that can appear in English needs
  an anchor.** At least seven instances of a scan matching the text written
  to explain it [NOTES "A named pattern"; CLAUDE.md]. Answer: parse, never
  grep; `check_removed_definitions.py` tells a use from a mention.
- **Matching a name, a prefix or a mention.** C61, C87, C101 (twice), C103, and
  the one-home check keyed on spelling [docs/LESSONS.md#populations-by-property "When a check matches a
  NAME, a PREFIX or a MENTION"].
- **The seam.** "A test that constructs its own subject cannot notice that the
  caller does not", nine instances by Phase 2 DHCP [docs/LESSONS.md#walk-the-path-for-real "Running the
  tool is how defects are found"]. Answer:
  `test_server_reads_nothing_the_form_cannot_send.py`, the entry-point sweep,
  `assert_dialect()`.
- **A silently wrong record from a transformation.** `version 2` stripped both
  sides, an invented `control-plane`, masked validation, the pipeline's
  post-snapshot stage capturing metrics [NOTES "The pattern, now three deep"].
- **A method defect: a test written after the implementation encodes it.**
  Four in one week, on the rolled-back block and its revert [NOTES "Method,
  not code"].
- **Two places answer the same question.** Drift checkers, golden enumerators,
  BGP readers (C64, C69) [docs/LESSONS.md#one-owner-one-home "When two places answer the same question
  about a device"].
- **A preview runs the real code.** C130 and C134 [CLAUDE.md]. Answer:
  `TestNoPreviewWritesTheStore`.
- **The instrument is the variable.** `ugrep` file order (C20), bytecode
  (C120), a 420-character register dump (C106) [docs/LESSONS.md#a-stated-problem-is-a-hypothesis "An investigation's
  instrument can be the variable"].
- **A claim about all time from a short window.** Three instances; the first
  the operator's (2026-09-28), and the third, the same day, the implementation's own [docs/LESSONS.md#truncated-reads-and-whole-records "A claim about ALL TIME
  needs a window that covers all time"].
- **A bound nobody chose, or chosen "to be safe".** A suite wrapper waiting
  1500 s on a 121 s run and a 20 min CI job bound on 224 s jobs (2026-09-28);
  Netmiko's default 10 s connect timeout, set by nothing, below s3's measured
  13.7 s, so a device that was never failing was reported unreadable (C205,
  2026-09-29) [docs/LESSONS.md#bounds-from-measurement "A BOUND CHOSEN 'TO BE SAFE'"]. Answer: a bound is a
  small multiple of a measurement, written beside it, and a bound that fires
  names what was running.
- **A message describing a state that did not occur.** The sixth in one
  session was DHCP's `bootstrap_artifact` [docs/LESSONS.md#refusals-name-both-operands "COMPLETENESS IS JUDGED
  PER SOURCE"].

### Rate measurements

- **Findings per commit, 7.1.** 69 commits over 20 h 41 min (ff6fc24 to
  763649e). The register went from 97 rows to 168: 69 C-rows (C60 to C128) and
  2 E-rows. At least six came from side work. "Roughly one new finding per
  commit". "The rate did not fall as the stage went on." [S7 "The forecast,
  corrected (2026-09-28)"]
- **After 7.1.** R2a and the community branch: 21 commits over 2 h 34 min
  (763649e to 995498a), 14 rows (C129 to C142), "7.1's rate exactly". "The
  rate is a property of the WORK, not of a stage." [S7, same]
- **Findings per day.** 39 new on 2026-09-26, 43 on 2026-09-27; almost every
  one came from building and running [docs/LESSONS.md#writeup-entries-and-forecasts "In this project building is
  how surveying happens"].
- **Estimate against actual.** Measured partway through 7.1: "13 hours and 32
  commits", and the rest of Stage 7 "three to four more efforts that size"
  (about 110 commits). Actual 7.1: 2.2x the commits, 1.6x the hours, so the
  remainder was re-estimated at 200 to 280 commits. The operator's reading: an
  estimate from an unfinished stage is made from the part that went to plan
  [S7, same; CLAUDE.md].
- **7.2 prediction.** Made from the finished 7.1: 40 to 70 commits over about
  a day, 30 to 50 findings, "to be checked when it closes" [S7, same]. Nobody
  checked it when 7.2 closed. **Checked at backfill (2026-09-29)**: 37 commits
  in about 4 h 03 min, about 17 findings (11 new register rows plus six with
  no ID). Only 19 of the 37 were 7.2's own step commits; the rest were
  decisions and measurements made in the same window (see the 7.2 entry).
  **The operator's reading: the correction asked for after 7.1 overcorrected.**
  The rate assumption, about one finding per commit, held for 7.1 and not for
  7.2, because 7.2 read stores that 7.1 and that week's sweeps had already
  hardened. That is a result about where findings come from, not a forecasting
  failure. The prediction held the fact and read it the other way: "four of
  those were found this week in stores 7.2 draws from" was offered as a reason
  to expect findings in the sources [S7 "The forecast, corrected"].
  **An unchecked forecast is the base of the next one**, which is why closing a
  stage now includes checking its forecast against its actuals (acceptance
  item 14).
- **Mode B (7.3 step 2), 2026-09-28 to 29.** Estimated when costed at "about
  three days to build … plan on about a week". Actual, from costing to
  acceptance on the host: about 5.5 hours of continuous work, 15 commits and 7
  findings (C191 to C197), with four real runs by the operator (three probe
  runs and the acceptance) [the 7.3 entry]. The estimate was in days of
  ordinary work and the work was one continuous session, so the two are not
  like for like. **What it means for the method** (the operator, 2026-09-29):
  the "triple it" rule came from 7.1, a stage of unbounded screen work and
  first real runs. Applied to a well-bounded piece of work whose measurement
  campaign was already scoped, it produced a number about seven times too
  high. Forecasting from a finished stage is right; forecasting from a
  DIFFERENT KIND of stage is not.
- **C188 (7.3), 2026-09-29.** About 45 minutes, 3 commits, 2 new rows (C198,
  C199). The host measurement is the result: preview 101 s to 40.9 s, apply
  102 s to 13.7 s [the 7.3 entry].
- **Phase 2 (DHCP) ledger, 2026-09-24.** 9 commits fixed things found by
  running it, carrying 15 distinct defects; the suite caught none of the 15.
  Suite green throughout, 3,276 to 3,360 tests. 9 of 15 were written that
  day, 4 the day before, 1 four days earlier, 1 five months earlier. The suite
  caught three regressions by name while the fixes were made [docs/LESSONS.md#walk-the-path-for-real
  "Running the tool is how defects are found"; docs/PHASE2_DHCP.md §10].
- **Stage 4C probe.** Seven defects live in code the suite passed; the suite
  had "2,700+ tests" [NOTES "What the Stage 4C probe found"].
- **The branch site, 2026-09-24.** "Ten defects surfaced walking the deploy
  path end to end for the first time", suite green throughout [docs/LESSONS.md#walk-the-path-for-real "A
  path that has never carried anything fails on first use"].
- **P.3, 2026-09-26.** Scoped as five items; it found eleven more nobody had
  scoped [NOTES "What P.3 cost and bought"].
- **Verify.** Ten defects in two days (2026-09-27 and 28), none found by
  reading for correctness [NOTES "ten independent ways"].
- **"Three-for-three real runs."** S7 records it: "Three real runs, three sets
  of findings no test could reach (C70, R2a, R1): the rate has not dropped"
  (2026-09-28) [S7 "7.1's stated limit"].
  - **C70**, the restore. The first run found C82, C83, C84; the re-run
    (2026-09-27) found C108, C109, C110; and "the operation correct and its
    surroundings broken: C92, C97, C98, C99" [OPEN_FINDINGS C70].
  - **R2a**, the NetBox previews (2026-09-28). C130, C131, C133, C134, C135;
    25 of 39 import-preview lines were phantom [S7].
  - **R1**, onboarding on a throwaway (2026-09-28). C147, C148, C151, C152,
    C153, C154; closed C57; proved the reboot [S7 "R1's total"].
- **Register size over time** (counted from rows, each as recorded):
  - 59 open at 2026-09-27 [OPEN_FINDINGS "Count"].
  - 92 rows in the open sections before the 2026-09-28 triage, of which 31
    were already done [OPEN_FINDINGS "Triage"].
  - 61 open at 2026-09-28; 26 of 61 open rows were stage work [OPEN_FINDINGS
    rules].
  - 45, then 47 open at 2026-09-29, with 37 to 38 scheduled into stages
    [OPEN_FINDINGS "Count"].
- **Suite size and run time.**
  - Phase 0: 209. Phase 1: 307. Phase 2: 385. Phase 3a: 507 (all 2026-09-20)
    [NOTES Status lines].
  - "1133 tests passed" with a whole function deleted, and "1656 tests"
    parsing no JavaScript; dates Not recorded in those headings [NOTES].
  - 4C.8's first genuine run: 2,638 passed, 6 failed [NOTES].
  - Phase 2 DHCP: 3,276 to 3,360 [CLAUDE.md].
  - P.3, 2026-09-26: 3781 through 3950 passed at `5b087c4` [PLAN P.3].
  - TESTING.md, 2026-09-26: 3,942 tests in 137 files; CI about 4 minutes.
  - P.4 host `--offline`: 4004 passed plus one planted failure in 287.81 s
    [PLAN P.4].
  - 2026-09-28 laptop: 5025 passed, 42 s with `-n auto` on 24 cores against
    121 s serial; CI jobs 186 to 224 s [CLAUDE.md "Tests"].
  - 5344 passed on the tree of `e986e66` [docs/LESSONS.md#gate-results-from-this-run "A CHECK THAT READS A FILE
    SOME EARLIER RUN WROTE"].
  - The first pristine-checkout run gave 5 failures and 19 errors (found
    2026-09-26) [TESTING.md].

### Where the product stood

- **Phase 0, 2026-09-20.** Foundation, portability and safety: NetBox writes
  fail-closed behind a master switch and a one-shot token; no user-facing
  features; 209 tests [NOTES "Phase 0"; git `eac9c5e`, `e7c3e66`].
- **Phase 1, 2026-09-20.** A device list could be sourced from NetBox through
  the single dispatch point, and the GUI read inventory intent from NetBox;
  307 tests [NOTES "Phase 1"; git `d9e868d`].
- **Phase 2, 2026-09-20.** Golden configs lived in a per-list git repository,
  one write path, one call one commit; 385 tests [NOTES "Phase 2"; git
  `4875e67`]. Phase 2b's remote followed on 2026-09-20 and 21 [git
  `651ac82`, `710f7d8`].
- **Phase 3a, 2026-09-20.** Config parsed to host_vars and round-tripped; r1
  92.2% modelled and s1 100%, both 100% fidelity; 507 tests [NOTES "Phase
  3a"]. Later: 100% modelled on all nine under the depth-aware comparison
  [docs/ARCHITECTURE.md "Templatization"].
- **Phase 3b, 2026-09-20.** (No summary was recorded at the time: composed at
  backfill from CLAUDE.md's description and the commit date.) A per-network template library with an approval
  gate and a computed deployability gate; nothing in 3b opened a socket
  [docs/ARCHITECTURE.md "Template library and the deploy gate"; git `6735f97`].
- **Phase 3c, 2026-09-20.** (No summary was recorded at the time: composed at
  backfill, likewise.) Deploy from committed intent, merge-only, confirmed
  by hash: "The only part of the NSoT work that reaches a device" [docs/ARCHITECTURE.md
  "Deploy from template"; git `3be6550`].
- **Stage 2, 2026-09-22.** The rcn-lab1 redeploy ban lifted by a successful
  redeploy [PLAN "STAGE 2 ... COMPLETE"].
- **Stage 3.3, 2026-09-23.** The first scheduled drift run since 2026-08-30:
  9/9 clean against committed goldens [PLAN "STAGE 3.3 COMPLETE"].
- **Stage 4C, 2026-09-23.** "Half-run": the wizard had not yet proved
  end-to-end onboarding or Remove, and had found seven defects [NOTES "What
  the Stage 4C probe found"]. A later clean run proved onboarding end to end
  and left its teardown unprovable; its date is Not recorded [docs/LESSONS.md#absence-as-a-finding "A
  teardown that cannot be measured has not passed"].
- **The branch site, 2026-09-24.** "The first configuration this tool
  AUTHORED": two devices, intent written by hand, previewed, confirmed,
  merge-only, verified [docs/LESSONS.md#walk-the-path-for-real "The branch site landed"; git `8c948bd`].
- **Phase 2 DHCP, 2026-09-24.** Proven: a device the tool never addressed was
  found by its Kea lease, then reached, captured, rotated, cleaned, recorded
  and promoted [docs/LESSONS.md#from-things-to-keep-in-mind "PHASE 2 IS PROVEN"].
- **P.1, 2026-09-25.** Complete: switch syslog restored, nine devices
  heartbeating on per-device measured windows, a silenced s4 alerting alone
  [PLAN "P.1 COMPLETE"].
- **P.2, 2026-09-26.** A NetBox backup with a tested restore, "done except its
  unattended watch" [PLAN "P.2 ACCEPTANCE STATUS"; PLAN "Scope of what
  remains"].
- **P.3, 2026-09-26.** Complete: every device-changing path guarded or gone,
  one gate table, verified actors in commits; 3950 passed at `5b087c4` [PLAN
  "P.3 IS COMPLETE"].
- **P.4, 2026-09-26.** Jenkins removed; CI on GitHub Actions with the host's
  versions; `nmas-deploy` gates on the target commit. Acceptance items 1 to 3
  met; item 4 not yet observed [PLAN P.4 "ACCEPTANCE"].
- **P.5, 2026-09-26.** Built: approval is the template's closure hash and its
  approver; onboarding no longer revokes approvals [PLAN P.5].
- **P.6, 2026-09-27.** Complete: Lab 8 end to end; a configless device got its
  address from a reservation the tool wrote, fetched its config from the tool,
  and survived a reboot; teardown clean [PLAN P.6; P6_ZTP.md §8].
- **7.0, 2026-09-27.** Built, "awaiting the host check": reachability,
  invalidation, payload-to-render and nine-concept checks, each with an
  allowlist that only shrinks [S7 "7.0 built"]. The host check's result is Not
  recorded.
- **7.1, 2026-09-28.** Acceptance met on 5025 passing tests: every operation
  that changes a device or the record has one preview, one confirm, one result
  and one record, none needing a console. Its stated limit closed by R1 and
  R2b the same day [S7 "7.1 acceptance"; "7.1's stated limit"].
- **7.2, 2026-09-28.** "7.2 is built": Needs attention, the reader-job pattern
  (job health, Grafana, freshness, integration health, CI verdict,
  reachability) and the live-data contract [S7 "7.2 step 19"].
- **7.3 so far, 2026-09-28 to 29.** Accepted on the host:
  - Mode B removal (steps 2a to 2c): the acceptance run removed r2's
    `load-interval 30` and earned `baseline/20260929T060249Z`
    [NOTES "The line the tool could not remove"; git `03aeabe`];
  - Save All reading its devices at once, with the preview a job that
    announces its result (C188: preview 101 s to 40.9 s, apply 102 s to
    13.7 s, and a second earned baseline, `baseline/20260929T063600Z`);
  - Persist and Rotate from the Device page, both on r2 by the operator on
    2026-09-29, the rotation recorded as the person who confirmed it
    (`Actor-Verified: access`).

  Built and awaiting a real run: seed intent (step 1), retire, revert and
  retry, and the break-glass export from the browser. Not yet built: adopt,
  seed keeping declared blocks (C216), and the rest of 7.3 [the 7.3 entries;
  S7].

#### Sources read (cross-cutting)

- CLAUDE.md (project instructions, including "Things to Keep in Mind" and
  "Open findings register")
- docs/NSOT_WRITEUP_NOTES.md: phase status lines, the named-family sections,
  and the dated sections from P.3 onward
- docs/NSOT_STAGE7_PLAN.md: 7.0 built, 7.1 acceptance and stated limit, "The
  forecast, corrected", 7.2 steps, 7.3 status, "What does not exist yet"
- docs/NSOT_PLAN.md: Stage 2, Stage 3.3, "Scope of what remains", P.1, P.2
  acceptance status, P.3, P.4 acceptance, P.5, P.6
- docs/OPEN_FINDINGS.md: rules, triage, Count, and the rows cited above
- docs/TESTING.md
- docs/P6_ZTP.md §8
- read-only `git log` for commit dates and hashes
