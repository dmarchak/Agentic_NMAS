# CLAUDE.md — Agentic Network Management and Automation (NMAS)

**SESSION START: at the start of a session or after a compaction, re-read CLAUDE.md and the
open queue (docs/OPEN_FINDINGS.md's Count and open sections, and the plan item in progress)
before acting.**

<!-- phase7-mode: begin -->
## Phase 7 operating mode (in force)

**The operator's decision, 2026-10-09, for the rest of Phase 7** (the lab's Proxmox snapshots
and backups taken). Where a rule below makes something the operator's, this section governs. It
ends when the operator runs `scripts/host-steps/phase7-mode-off.sh`. **Extended to Core 1.0 (the
operator, 2026-10-18):** it stays in force until that script runs; the completion inventory's
triage and Core 1.0's sign-off are the operator's, never a recommended option the agent takes.

- **The agent runs deploys** (`nmas-deploy --wait`, CI green), host steps and host commands,
  sudo included, on the NMAS host and the lab host. A git write in a host's checkout stays
  refused (`scripts/hooks/claude-no-host-writes`, which reads the mode's flag). Proxmox stays
  read-only.
- **The agent runs device operations and walks through Mercury** (deploys, saves, restarts,
  redeploys), keeping the standing facts: nothing staged on s3, nothing in the nightly backup
  window (02:30 to 03:30 America/Denver), a planned-restart window declared before a restart.
- **Boards the agent draws count as signed off by the operator, and the agent takes its
  recommended option on a decision;** each is one line in `docs/STANDING_APPROVAL_LOG.md`.
- **Protected guards are outside this standing approval** (the operator, 2026-11-07): a change
  to red-green (`scripts/nmas-red-green`), the test-weakening check
  (`scripts/nmas-test-weakening-check`), the stage guard (`scripts/nmas-stage-guard`), the
  hooks (`scripts/hooks/`), `.github/workflows/ci.yml`, `tests/ratchet_lists.py` or
  `.claude/settings.json` needs the operator's words for that change, quoted in its
  `Approved-By:` (docs/TEST_INTEGRITY.md, D2); no board, recommendation or related decision
  stands in for them.
- Every commit passes the gate before it's pushed; CI runs on every push and doesn't block
  the next commit; a red CI is fixed forward before any new work is pushed, and nothing is
  deployed from a sha neither the gate nor GitHub's CI has passed (a gate green deploys at
  once; a GitHub red known at deploy time refuses, and one after it stops new work).
- **Still the operator's; the agent stops and asks:** (1) any secret value: the operator types
  secrets, and the agent never prints, stores or reads one; (2) anything outside the lab:
  Cloudflare, DNS, GitHub visibility, anything public; (3) the licence of anything shipped in
  Mercury or its release, and any copyleft licence on it (OS packages and development-only
  tools never shipped are approved whatever their licence, each listed in
  docs/THIRD_PARTY_DEV_TOOLS.md); (4) deleting or rotating backups or snapshots.
- Status to resume from, and anything waiting on the operator: `docs/END_OF_SESSION.md`.
<!-- phase7-mode: end -->

## Project

A Flask application that manages, automates and monitors Cisco IOS and IOS-XE devices, built by
[Author], being converted into a Network Source of Truth: intent and golden configs in git,
rendered through templates, previewed as an exact program, confirmed by hash, pushed merge-only,
verified, rolled back on failure, and recorded. Single host; identity comes from an access
proxy's verified assertion. **Stack:** Python 3.12+ (CI 3.12.3), Flask, Flask-SocketIO, Netmiko,
NetBox, Grafana/Prometheus/Loki, Kea. The v2 interface
(`templates/v2/`, vendored htmx and Alpine, strict CSP) is the interface; today's Bootstrap
pages were removed at cutover (7.8, P7-27). Jenkins was removed in P.4.

**Governing documents** (read the one for the area before starting work there):
[MERCURY_CHARTER](docs/MERCURY_CHARTER.md) (the governing definition: what Mercury is, its sources of truth; read it first, and where another document disagrees, the charter governs) ·
[NSOT_PLAN](docs/NSOT_PLAN.md) (the spec, P-items, Stages 8 and 9) ·
[NSOT_STAGE7_PLAN](docs/NSOT_STAGE7_PLAN.md) (the interface; tasks in
[NSOT_TASKS](docs/NSOT_TASKS.md), design in [NSOT_GUI_BRIEF](docs/NSOT_GUI_BRIEF.md), retirement
in [CUTOVER](docs/CUTOVER.md)) · [NSOT_STAGE10_PLAN](docs/NSOT_STAGE10_PLAN.md) (the release; 6.0
is the lab-specifics rule) · [OPEN_FINDINGS](docs/OPEN_FINDINGS.md) (the register; its *Count*
is the one statement of what is open) · [CONCURRENCY_AUDIT](docs/CONCURRENCY_AUDIT.md) (P.15) ·
[NSOT_AUTHORIZATION](docs/NSOT_AUTHORIZATION.md) · [SECRETS](docs/SECRETS.md) ·
[SETTINGS](docs/SETTINGS.md) · [UPDATE](docs/UPDATE.md) · [DEPLOY_LINUX](docs/DEPLOY_LINUX.md) ·
[NSOT_WRITEUP](docs/NSOT_WRITEUP.md) and its notebook [NSOT_WRITEUP_NOTES](docs/NSOT_WRITEUP_NOTES.md)
· the manual, `docs/manual/` (served at `/v2/help/<page>`).
**[docs/LESSONS.md](docs/LESSONS.md) holds the incident behind each rule below**, in one section per
rule; each rule's [why] link opens it. **Read it when a rule's reason matters, and before changing
or removing a rule.**
**Moved out of this file:** [ARCHITECTURE](docs/ARCHITECTURE.md) (the full module map and every
decision's narrative), [TESTING](docs/TESTING.md) (what the suite checks; the per-file table).

## Standing rules

Each rule ends with where it is enforced; `[not mechanised]` means only this file holds it.

### Working method

- **Sessions run until 02:30 Denver (the operator, 2026-11-24): never end a turn before 02:30
  America/Denver, and never stop to report, summarise or ask. Progress goes in the day's
  report file; a question goes in docs/handoff/OPERATOR.md, its plan item marked BLOCKED, and
  the next item is taken. At 02:30 stop at a clean point, update docs/handoff/latest.md and the
  day's report as the morning session's handoff, then end the turn. Cost: no progress shown in
  chat until the handoff. Prevents: work stopping for a report, or for an answer nobody is
  there to give.** [not mechanised]
- **Work resumes after the backup window without a message (the operator, 2026-12-22: "Work
  should always resume after the backup window unless there is an issue completely preventing
  progress without my intervention."): the session arms its own resume at 03:30 Denver, and
  anything that truly needs the operator goes in docs/handoff/OPERATOR.md. Cost: one scheduled
  resume per session. Prevents: a night's work stopping at the backup because the morning
  nudge cannot reach the session.** [not mechanised]
- **Every new finding is judged against the charter as CORE, LAB or FUTURE before any design work; only CORE is active.** [not mechanised]
- **Walk the path for real:** a path never run fails on first use, and the suite cannot say so.
  Every operation gets a real run on the host; watch what else moves. [not mechanised] [why](docs/LESSONS.md#walk-the-path-for-real)
- **Read-only measurement of lab services is the agent's to run**, through `scripts/nmas-host`,
  printing counts and names, never values. Writes, devices, Proxmox and the lab host are the
  operator's. [tests/test_nmas_host.py: no forwards, no ssh options]
- **The agent reads goldens, configs and backups only through `scripts/nmas-config-read`**, which
  prints every line masked by Mercury's `redact_text`; a search matches the raw line and prints the
  masked one. [hook: scripts/hooks/claude-no-raw-config-reads (.claude/settings.json);
  tests/test_claude_config_reads.py] [why](docs/LESSONS.md#the-agent-reads-configs-masked)
- **Search the register first, record a finding the turn it is raised with its bucket (A, B,
  UNKNOWN, C; the criterion applied), and move a fixed row to Closed the same turn. A row rides
  in the commit it belongs to; no register-only commit but at a session's end; a C row is
  recorded, not worked, until it is relevant (the operator, 2026-10-25).**
  [buckets and placement: tests/test_register_hygiene.py; search-first: not mechanised] [why](docs/LESSONS.md#record-findings-in-the-register)
- **Every new register row carries its bucket with its criterion (B names what it blocks,
  UNKNOWN its one measurement), its area (one of the triage's eight), "Phase 8: blocks
  <section>" or "Phase 8: after", and its evidence (a measurement, a code location, or the
  report that raised it), and names the nearest open rows it searched first (register rules
  1 and 2, the operator, 2026-10-28). Cost: one line and seconds of search per row.
  Prevents: rows that cannot be triaged without rereading them, and duplicates (998 rows
  took five agents to triage, and 43 merged).** [the bucket: tests/test_register_hygiene.py;
  the other fields and the search: not mechanised yet]
- **The register is triaged on the first working day of each month: the triage's sections 1
  to 6 regenerated by its kept scripts, proposals only, each applied only once the operator
  approves it (register rule 3, the operator, 2026-10-28). Cost: about an hour of the
  operator's reading a month. Prevents: overtaken rows accumulating (56 at the 2026-10-28
  triage).** [not mechanised]
- **Open A and B rows blocking Phase 8 are capped at 60: past it, new feature work waits and
  only findings are fixed (register rule 4 and decision 9, the operator, 2026-10-28). Cost:
  new work paused while it is crossed. Prevents: the register growing faster than it closes
  during a sprint.** [not mechanised]
- **Exception to the cap, until 2026-11-30 (the operator, 2026-11-07): past 60, work whose
  rows are tagged `Lab 9: blocks` or `Lab 10: blocks` continues; all other new feature work
  waits as the rule says. It ends on 2026-11-30 unless the operator renews it. Cost: Phase 8's
  rows may stay over the cap while the labs' work goes on. Prevents: two course labs, ahead
  of Phase 8 on the roadmap, stalling on a cap their rows are counted apart from.**
  [not mechanised]
- **Sweep stopping rule:** a sweep registers all it finds and fixes only the A items it found;
  the rest waits however cheap. Bound a sweep by a property-defined survey. [not mechanised] [why](docs/LESSONS.md#the-sweep-stopping-rule)
- **Survey before fixing, and let the survey move the fix; constrain the shape of a class rather
  than enumerate its members.** [not mechanised] [why](docs/LESSONS.md#survey-first-and-constrain-the-shape)
- **A stated problem is a hypothesis.** Ask the cheapest question that halves the space first;
  run the command a document names before calling it wrong; a tool's output is a claim. [not mechanised] [why](docs/LESSONS.md#a-stated-problem-is-a-hypothesis)
- **Severity is a claim about the world, measured;** an unmeasured one is UNKNOWN, naming the one
  measurement. [not mechanised] [why](docs/LESSONS.md#severity-is-measured)
- **A document asserting a property the code lacks stops the next person looking.** Read the code
  before writing the sentence; every rule here names its check, and every citation names a
  file and section that exist. [this file's rules and citations everywhere:
  tests/test_claude_md.py; the sentences themselves: not mechanised] [why](docs/LESSONS.md#documents-that-assert-what-code-lacks)
- **A writeup entry is written the turn its stage or sub-task closes**, numbers and forecast
  checked; forecast only from a finished stage of the same kind; publish once, at the end. [not mechanised] [why](docs/LESSONS.md#writeup-entries-and-forecasts)
- **Sequence by dependency and by whether it works, never "before a demo". The frontend decides;
  the backend is rewired to serve it, and test churn is a stated cost, never a veto.** A course lab's due date counts as a dependency (the operator, 2026-10-18): a
  Core 1.0 item a lab needs goes first; it never licenses demo-only work. [not mechanised]
- **A standing change given in a prompt amends the doc that states the rule, in the same
  commit; an exception names its expiry; every new process rule states its cost and the defect
  class it prevents (the operator, 2026-10-25).** [not mechanised]
- **Every feature states its industry need before it is built:** the problem network
  engineers have, how established commercial tools address it, and how Mercury meets or
  improves on it at enterprise scale; a feature without one is questioned first (the
  operator, 2026-10-25; MERCURY_CHARTER "The test for every feature", PHASE8_PLAN section 3's
  card). [not mechanised]
- **Never duplicate what already exists: every build report and every review states "Reused"
  (the existing functions, pipelines or modules the build uses for its purpose) and "New"
  (each piece written new, one line each on why nothing existing could serve); the review
  checks for duplicated purpose, two code paths doing one job ("two entry points share one
  code path"), and blocks on it; similar-looking code with different purposes is not a
  finding** (the operator, 2026-11-15). Cost: two short sections per report and a check per
  review. Prevents: a second code path for a job one already does, which drifts from the
  first. [not mechanised]

### Git, the gate and deploys

- **The gate:** `git add -A` → `scripts/nmas-stage-guard` → a snapshot worktree of the staged
  tree → the suite in CI's interpreter and command there (docs/TESTING.md, "CI's interpreter
  here"; a commit whose every path is under docs/ runs the doc set alone) → commit in the
  snapshot, the branch moved only if unmoved and only when the committed tree is the tested
  one; the working tree is never locked. Report each new file the guard lists.
  [hooks/pre-commit runs the guard; tests/test_stage_guard.py; tests/test_nmas_gate.py;
  tests/test_doc_tests.py; the order: not mechanised] [why](docs/LESSONS.md#the-gate-and-the-stage-guard)
- **A gate's result is this run's:** remove the result file first, chain with `&&`, never pipe a
  command whose exit code counts, never write a count before the run that makes it. [not mechanised] [why](docs/LESSONS.md#gate-results-from-this-run)
- **Gate `git commit -F` on the message file's first line naming THIS commit**, in a `case` that
  can stop it; a failed write leaves the previous message. [not mechanised] [why](docs/LESSONS.md#the-commit-message-file)
- **Push every commit and name the pushed sha; never rewrite pushed history** (correct with a
  forward commit). [not mechanised]
- **Never stack a commit on a RED CI; never wait idle for a green one.** Push, name the sha and
  start the next task while CI runs; when a run fails, stop new work and fix forward before
  anything else. Nothing unverified reaches the host: `nmas-deploy --wait` and the Update button
  refuse a commit neither the gate (its verdict a note on origin) nor GitHub's CI has passed,
  and one GitHub's CI has failed; a GitHub red on the sha the host runs is a Needs attention
  warning and a "CI disagrees with the deployed release" notice: stop, report it, then fix
  forward or roll back. [the host refusing it: tests/test_nmas_deploy.py,
  tests/test_update_when_ci_passes.py; the red after a deploy and its notice:
  tests/test_ci_agreement.py; the rest: not mechanised] [why](docs/LESSONS.md#no-commits-on-a-red-ci)
- **The deploy bar is a green verdict on the exact sha, from the gate or GitHub's CI, and the
  change's own tests; recovery is the safety net** (the operator, 2026-10-25, until Stage 10;
  the gate's verdict, 2026-11-11: "a sha whose GATE passed may be pushed and deployed at once;
  GitHub CI is a second check, not a requirement"): the gate runs everything CI runs, the
  container harness included, and records its verdict on origin; the host returns to the
  previous deployed release by `scripts/nmas-rollback <sha> --push` and Update, which deploys
  on the verdict of the deployed commit with the same tree (about 2.5 minutes). [the gate's
  harness step and its note: tests/test_nmas_gate.py; the verdict read, and the reused one:
  tests/test_nmas_deploy.py; the tree check: tests/test_nmas_rollback.py]
- **The agent deploys** through `nmas-deploy --wait` only: the gate or GitHub's CI green on the
  exact sha, then the smoke check and the preflight; never during a window or a recording; heal
  mode, devices, credentials and the kit stay the operator's. Never pull or write in the live
  checkout on the host. [nmas-deploy needs the gate's or CI's pass: tests/test_nmas_deploy.py;
  the agent: hook scripts/hooks/claude-no-host-writes, tests/test_claude_host_writes_hook.py]
- **Prose goes through the Edit and Write tools, never a heredoc into an interpreter.**
  [hook: scripts/hooks/claude-no-heredoc-interpreter (.claude/settings.json); tests/test_claude_heredoc_hook.py] [why](docs/LESSONS.md#text-through-file-tools)
- **A CLAUDE.md change is presented to the operator as its exact lines first; once they
  approve those lines, the agent makes the edit with the Edit or Write tool, never a shell
  write, and quotes the approval in the commit** (the operator, 2026-11-29: "I give you
  permission to make the claude.md edit directly this time and going forward but changes must
  be presented to me first for approval"). Cost: one approval per change, as before, without
  the operator's paste. Prevents: a CLAUDE.md line the operator never saw.
  [the file tools only: hook scripts/hooks/claude-no-claude-md-edits (.claude/settings.json);
  tests/test_claude_md_edit_hook.py; presented first: not mechanised]
- **A diff must not remove a definition something still calls.**
  [scripts/check_removed_definitions.py in hooks/pre-commit and CI; tests/test_check_removed_definitions.py] [why](docs/LESSONS.md#removed-definitions-still-called)
- **A commit touching a host-installed file** (`deploy/update/`, `scripts/nmas-deploy`, `scripts/nmas-oxidized-cred`,
  `deploy/systemd/`, `deploy/postgres/`, `deploy/controller/`) carries `Host-Step:`/`Host-Step-After:` or
  `Host-Step-None: <why>`; a step fills every value (no `<…>`), renders into a fresh `mktemp -d`
  folder, and installs files by name, never a glob.
  [scripts/nmas-host-step-check in hooks/commit-msg and CI; tests/test_host_step_check.py] [why](docs/LESSONS.md#host-steps-in-commits)
- **A commit records what it deliberately did not do** (`Not-Done:`, `Refused:`). [not mechanised] [why](docs/LESSONS.md#record-what-was-not-done)
- **Install the hooks:** `ln -sf ../../scripts/hooks/pre-commit .git/hooks/pre-commit`, and the
  same for `commit-msg`. [not mechanised: a clone's hooks are outside the repository; CI runs
  the same checks over every pushed range]
- **Commit through `scripts/nmas-gate`** (stage, stage guard, the suite in CI's interpreter with
  its result file cleared first, the verdict, the message's first line, commit, push): one
  program for the five rules above. [tests/test_nmas_gate.py]

- **When the laptop's free memory is under the gate's 2-worker threshold, don't wait and don't
  ask: commit to a `ci/` branch with `git commit -F` (the hooks run), push it, take GitHub CI on
  that exact sha as the verdict, then fast-forward main to it and deploy** (the operator,
  2026-11-12; the deploy bar's "gate or CI"). If main has moved since the push, rebase onto it:
  the new sha needs its own verdict (CI or a gate); nothing is deployed on a verdict for a
  different sha. What the local gate checks that CI does not: the publication denylist and the
  lab hosts comparison in tests/test_nothing_personal_is_published.py, which
  tests/skip_reasons.py lets CI skip (their files are local by design); so
  `scripts/nmas-pregate --message` runs first in the checkout, where those files are, and a
  change it cannot pass there waits for a local gate. Everything else the gate runs, CI runs
  too (the suite with its browser tests, root's files, the coverage ratchet, the container
  harness); a step the gate gains that CI lacks joins this list. Cost: CI's minutes in place of
  the laptop's. Prevents: gates waiting 45 minutes for memory an everyday desktop holds, and a
  deploy on another sha's verdict. **Since the adaptive waves (the operator, 2026-11-13), that
  threshold is the waves' floor, 11.7 GiB free:** from 29.0 GiB the gate runs its ten shards
  at once at 1 worker each (the operator, 2026-11-27, until a ten-shard peak is measured),
  from 11.7 GiB in three waves capped at 11.1 GiB (f, browser2, b; then g, a, e; then d,
  browser1, browser3, c; a failed wave stops the next), and under 11.7 GiB it refuses, naming this path. [the
  waves, their floor and the refusal: tests/test_nmas_gate.py (`TestTheAdaptiveWaves`); the
  rest: not mechanised]

### Publication (the repository is public, its history unrewritten)

- **Nothing personal or installation-specific is published.** Neutral voice (the operator, the
  tool; never "I" or "we"); placeholders `<operator>`, `<user>`, `<home>`, `<nmas-host>`,
  `<lab-host>`, `<hypervisor>`, `<tunnel-host>`, `<laptop>`, `<LAN>`, `<domain>`, `<repo>`,
  `<account>`, `[Author]`, `<redacted>`. Real values: `data/lab_hosts.json`,
  `data/publication_denylist.txt` (gitignored). New test addresses are 192.0.2.x; an excused line
  is one hash-keyed entry in `tests/publication_exemptions.py`.
  [tests/test_nothing_personal_is_published.py; scripts/nmas-stage-guard] [why](docs/LESSONS.md#nothing-personal-is-published)
- **The product is network-agnostic; nothing lab- or person-specific in it, from the moment it is
  written.** It is lab tooling (`lab/`), an optional integration off unless configured, or
  gitignored local configuration. A rule about how a device ARRIVED (containerlab, vrnetlab, ZTP)
  is never keyed on what it IS. [tests/test_lab_specifics.py, an exact inventory] [why](docs/LESSONS.md#nothing-lab-specific-in-the-product)
- **No personal-data connectors** (email, calendar, cloud files); ask the operator. [denied in
  .claude/settings.json; tests/test_claude_host_writes_hook.py] [why](docs/LESSONS.md#no-personal-data-connectors)
- **`deploy/systemd/` holds templates**, rendered by `scripts/nmas-render-units`. [tests/test_nmas_host.py]

### Product design and the interface

- **Needs attention: every row names something wrong AND an action, and says how it clears**
  (resolving, acknowledged, or time). A fact nobody acts on is its source's finding under What
  was checked, never a row. [tests/test_attention_rows_act.py; tests/test_acknowledge.py (`CLEARS`)]
- **A Needs attention row names one action, except a declared healing row, which names its
  running step, says no person is needed, and offers only Open** (the operator, 2026-11-11).
  Cost: one declared row kind and its test. Prevents: a heal in progress either hidden from
  the page or drawn as something a person must act on. [not mechanised yet: the healing row
  lands with the incident page's Healing card; tests/test_attention_rows_act.py then holds
  that only a declared healing row has no action]
- **The screen answers the person's question; the evidence is one level down.** A notice says
  what to do or does not appear; a stale or unreadable source is itself a row.
  [partly: tests/test_needs_attention.py] [why](docs/LESSONS.md#the-screen-answers-the-question)
- **No new screen or tab without a mockup and the operator's sign-off; a mockup draws every link
  and control the built screen will have.** [every v2 page and device tab named with its sign-off,
  the unsigned list only shrinking: tests/signed_off_screens.py, tests/test_signed_off_screens.py;
  that the mockup drew every control: not mechanised]
- **Nothing outside templates/v2: today's interface left at cutover (P7-27); no template,
  script, control or route outside v2 but the declared non-GUI endpoints.**
  [tests/test_no_new_v1_capability.py]
- **Instructions name only v2's screens and controls; today's (v1) pages are gone (P7-27).** If
  v2 cannot do what the operator needs, say so plainly and register it as a gap to build first,
  never a way around through a removed page or a terminal. No v2 link or Needs attention row
  names a removed page or control. [tests/test_v2_links_stay_on_v2.py; tests/todays_page_links.py;
  instructions: not mechanised]
- **Mercury is the one interface: every task a Mercury workflow creates, needs or leaves
  behind is completable in Mercury.** NetBox stays the source of truth underneath, and its UI
  stays for audit and break-glass, but having to open NetBox (or another service's own UI,
  or a host shell) to finish a job is a finding, registered under C1445 (the operator,
  2026-10-20). [not mechanised; a criterion of the usability review, C1438]
- **Mercury automates labour; people make decisions.** Every step an operator performs is
  either a DECISION only a person should make (approving a change by hash, giving a reason,
  declaring a window, the break-glass passphrase) or LABOUR, which carries a written
  justification for why Mercury cannot do it yet and the finding that removes it. Typing
  data Mercury could derive, copying files, running host scripts, pressing a button whose
  outcome is already approved, and cleaning up after Mercury's own operations are labour
  (the operator, 2026-10-20). [docs/MANUAL_STEPS.md: every operator step in the walks, host
  steps, runbooks and the manual, DECISION or LABOUR, each LABOUR row with its justification
  and finding; that every step named is in it: not mechanised yet (C1461); a criterion of
  the usability review, C1438]
- **An element carrying `hx-select` disinherits it; a v2 action that cannot draw its answer says
  "Couldn't load: <why>" in place.** [tests/test_v2_swaps_never_silent.py]
- **Built for large fleets: a screen listing devices or results leads with a summary (counts by
  outcome), groups and collapses, offers filter and search, and never draws one long expanded
  list; per-device detail opens on expand.** [no long expanded list at test_scale's 900
  devices, the gaps named and only shrinking: tests/test_large_fleets.py; the summary, grouping
  and search: not mechanised]
- **The manual covers every screen and operation:** a page per sidebar item and device tab, a How
  it works page per operation naming each step its code declares, a diagram on each in the flow
  of the text, "How does this work?" once per card or panel, in its header, opening the page
  for every operation the card offers (the operator, 2027-01-01: "One per card"; cost: an
  action's explanation is one scroll further, on its card's page; prevents: a screen crowded
  by a link beside every button, C4738), all clicked in a real browser. A v2
  screen is not done without them. [tests/test_manual.py; tests/test_manual_references.py;
  tests/test_v2_layout_in_a_browser.py]
- **A v2 control is busy on itself until the answer arrives (never a timer) and the result
  updates in place; no narration beside it, provenance on hover; no toast.**
  [no toast: tests/test_v2_pages.py; busy: tests/test_v2_busy_on_itself.py (every pressed control that posts, and the scripts' posting components), tests/test_update_button.py (Update, About)]
- **Every v2 page is under `csp.STRICT_POLICY`, draws the viewer through `identity.viewer()`, and
  colours by tokens with dark values; libraries are vendored, never a CDN.** [per-page tests, e.g.
  tests/test_device_v2.py; tests/test_v2_theme.py; tests/test_csp.py] [why](docs/LESSONS.md#strict-pages-and-vendored-libraries)
- **Every action ends in something readable now and later** (a result, a refusal with its reason,
  a wait naming who, a running step). Colour is part of the result: never green over a partial;
  lead with the state to act on. [tests/test_results_are_drawn.py; tests/test_in_flight.py] [why](docs/LESSONS.md#every-action-ends-readable)
- **Never let a wrong thing look like a working thing:** for each feature name the state in which
  it is wrong and looks right, and what makes it visible. [not mechanised] [why](docs/LESSONS.md#never-let-a-wrong-thing-look-right)
- **If the safe path is tedious, people route around it:** prefer measured or inherited defaults
  over settings, a few declarations over many, and defaults that work with nothing set; a new
  setting or declaration names why a measurement or an inherited default could not answer.
  [not mechanised] [why](docs/LESSONS.md#the-safe-path-must-not-be-tedious)
- **A refusal or guard names the comparison it made and both operands, never a guessed cause.**
  [not mechanised] [why](docs/LESSONS.md#refusals-name-both-operands)
- **A view showing a subset says so; absent and unreadable are different states.** [partly:
  tests/test_settings_file_integrity.py and per-panel tests] [why](docs/LESSONS.md#subsets-and-distinct-states)
- **A preview that knows the operation changes nothing says so at the confirm, and the button
  names the work it still does; one decision, one control; a removal says whether the data
  survives and where.** [not mechanised] [why](docs/LESSONS.md#previews-that-change-nothing)
- **A change leaves every screen showing the new state:** each mutating route declares what it
  invalidates, each job announces its keys, panels re-fetch and show their value's age; no polling.
  [tests/test_invalidation_map.py; tests/test_live_contract.py; tests/test_announce.py] [why](docs/LESSONS.md#every-screen-shows-the-new-state)
- **Every carried field is drawn; the server reads nothing the form cannot send; every route is
  reachable and every page request resolves.** [tests/test_v2_context_is_drawn.py;
  tests/test_server_reads_nothing_the_form_cannot_send.py; tests/test_route_reachability.py;
  tests/test_page_requests_resolve.py] [why](docs/LESSONS.md#every-carried-field-is-drawn)
- **Enterprise scale: no per-device work per request;** a per-device question is a job.
  [tests/test_scale.py; the fixed-read test in tests/test_devices_v2.py] [why](docs/LESSONS.md#enterprise-scale)
- **No page load or badge poll waits on Grafana, Loki, NetBox, a device or a computation: every
  page draws at once from data the background already holds, shows each source's age ("checked
  20 s ago"), and updates itself while open; there is no refresh button** (the operator,
  2026-11-12; C3166: Needs attention's badge queued from 1.6 s to 26 s during a heal, and a
  device's Logs tab waited 5 to 15 s on Loki). Each source refreshes on its own cadence, fast
  while viewed or alerting and slowly while idle; an event recomputes only the sources it
  touches, debounced, so a heal's step announcements cause one recompute; a fix made through
  Mercury still clears its row within seconds. **Display only:** the held values draw pages;
  the heal pipeline (detect, decide, guards, apply, verify, can't-fix), deploys and their
  before and after reads always read live. Cost: one background refresh per source, and
  the CPU and memory it adds on the host, stated. Prevents: a page as slow as its slowest
  source, a request storm whenever a heal announces, and a decision made on a page's stale
  copy. [the routes still waiting, named and only shrinking: tests/test_no_page_waits.py;
  display only: tests/test_attention_display_only.py, tests/test_heal_detect_read.py
  (`TestNoHealModuleReadsTheDisplayStore`)]
- **A board-built screen is compared with its board before it is called done:** the board
  and the page shot side by side (tests/test_board_shots.py) at the board's width, 1280
  and phone width, compared region by region in docs/fidelity/<screen>.md, every deviation
  a line in STANDING_APPROVAL_LOG.md. [tests/test_board_fidelity.py: a record per
  signed-off screen or the shrinking UNCHECKED list; a changed template refused until
  compared again]

### Operations and safety

- **A read that fails because its dependency is not answering yet is retried on a short
  backoff until the dependency answers, then runs at its interval; within a start grace
  measured from the dependency's own start (about 2.5x its measured start time) it is drawn as
  waiting for that dependency, never critical; past the grace it is a row as today** (the
  operator, 2026-11-05; C2568: NetBox's boot left netbox-secrets critical for its hourly
  interval). Cost: one backoff and one waiting state in the reader job. Prevents: a critical
  row about a dependency's boot that clears itself, which teaches people to ignore critical
  rows. [modules/reader_job.py rule 14; tests/test_reader_job.py (`TestTheBackoff`,
  `TestTheStartGrace`, `TestTheWaitOnScreen`)]
- **Every device-changing operation: preview (the exact program, masked) → confirm by hash as a
  verified person → apply holding the device → verify → rollback on failure → record** (commit and
  receipt), readable again. [every confirm- and approve-gated route declares its five stages,
  each resolved, the gaps named and only shrinking: modules/operation_stages.py,
  tests/test_operation_stages.py; the stages themselves: tests/test_preview_confirm.py,
  tests/test_deploy_receipts.py, tests/test_pipeline.py] [why](docs/LESSONS.md#the-device-operation-lifecycle)
- **What is confirmed is what is sent, byte for byte;** recomputed at apply and refused, naming
  what moved. [tests/test_deploy_contract.py; tests/test_deploy_plan_apply_seam.py] [why](docs/LESSONS.md#what-is-confirmed-is-what-is-sent)
- **Merge-only; a removal is Mode B** (a person selects each unit with a reason, and only a shape
  measured to remove exactly itself). **The one exception is Restore intent** (the operator,
  2026-11-29: "Make an exception for the restore"): a true replace of the device's
  configuration by its rendered intent, whose preview draws every line it removes and adds,
  masked, confirmed by hash as one decision, applied holding the device, verified at intent,
  rolled back by replacing the pre-change running configuration, and recorded; built only
  after its measurements on a real device (docs/RESTORE_OR_KEEP_DESIGN.md, item 2). Cost: one
  operation that removes lines without a per-unit choice. Prevents: a device far from intent
  left there because removing unit by unit is too long to finish. [tests/test_deploy_safety.py;
  tests/test_removal.py; Restore's exception: not mechanised yet] [why](docs/LESSONS.md#merge-only-and-mode-b)
- **A deploy or restore may add an account, never change one;** a dangerous line or re-added
  secret needs a stated reason, in the hash and the receipt.
  [tests/test_credential_never_changes_on_deploy.py; tests/test_authorised_lines.py] [why](docs/LESSONS.md#accounts-reasons-and-authorisations)
- **Verify scales to what the program touches** (management sections QUICK, the rest FULL), waits
  out settle windows and BGP's hold time; an unreadable read neither passes nor fails.
  [tests/test_verify_scope.py; tests/test_bgp_hold_watch.py; tests/test_verify_reads_reliably.py] [why](docs/LESSONS.md#verify-and-settle-windows)
- **Rollback undoes what LANDED and says what it achieved per device.** [tests/test_pipeline.py] [why](docs/LESSONS.md#rollback-undoes-what-landed)
- **A change to the path the tool reaches a device on needs a repair route independent of that
  path** (management address, vty, credential, route to the manager). [not mechanised] [why](docs/LESSONS.md#changing-the-path-to-the-device)
- **A statement about whether an action writes to a device cites the exact handler its control
  calls, end to end (the route the control posts, the operation it starts, each device command
  sent), and is checked against that action's own preview text; a module's docstring or a
  similar path is never the evidence** (the operator, 2026-10-28; C2029: a "read-only" answer
  from the wrong handler preceded a Save All that wrote startup on every device). [not mechanised] [why](docs/LESSONS.md#a-device-write-claim-cites-its-handler)
- **No terminal steps: a read goes through Mercury's read-only paths; anything else that touches a device is a Mercury operation or a measured probe, with preview and record.** Request text reaches a device only as an allowlisted read; a field spliced into a command is one token of its shape. [routes: tests/test_device_text_is_refused.py; instructions: not mechanised]
- **Every mutating route and socket event is declared in `modules/route_gates.py`**, gated before
  input, recording `identity.request_actor()`; reveal, approve and confirm need a person.
  [tests/test_route_gates.py; tests/test_identity.py] [why](docs/LESSONS.md#route-gates-and-verified-identity)
- **One operation per device across processes, refused by name, never queued; a session write
  needs the device held.** [tests/test_device_ops.py; tests/test_session_write_guard.py] [why](docs/LESSONS.md#one-operation-per-device)
- **Several people, tabs and worker processes are assumed:** a protection counts only across
  processes; a confirm is bound to what was previewed; a multi-writer store is locked and replaced
  atomically; an unreadable store refuses writes. [tests/test_repo_lock_across_processes.py,
  tests/test_approval_queue_store.py, tests/test_store_integrity_c158_c160.py,
  tests/test_settings_concurrency.py; open items: docs/CONCURRENCY_AUDIT.md] [why](docs/LESSONS.md#many-people-tabs-and-processes)
- **Reads across devices run concurrently (`fanout.read_each`); a serial loop states why;** the
  deploy batch is sequential for its circuit breaker, and a heal batch a person approved as one
  runs every device at once, each held, checked and verified on its own, with its own rollback; a
  rollout keeps one device first (the operator, 2026-11-16; one device first until then). [tests/test_device_loops_state_why.py] [why](docs/LESSONS.md#concurrent-reads-across-devices)
- **One owner per piece of state; one home per action** (one resolver, one table, one write path;
  two entry points share one code path). [tests/test_one_home_per_action.py (device effects);
  tests/test_platform_keying.py; tests/test_one_template_resolver.py; otherwise not mechanised] [why](docs/LESSONS.md#one-owner-one-home)
- **Readers take what is COMMITTED; a writer stages exactly its files; every commit goes through
  `repo.commit()` and publishes.** [tests/test_readers_use_what_is_committed.py;
  tests/test_commits_stage_what_they_wrote.py; tests/test_every_commit_publishes.py] [why](docs/LESSONS.md#readers-take-what-is-committed)
- **Stored data changes expand, then contract: a release adds the new shape and keeps the old
  readable; only a later release removes the old; a records store moves only when the running
  and the previous deployed release both carry its switch.** This is what keeps a rollback
  safe (the operator, 2026-10-25). [the deploy's previous-release read check: not mechanised
  yet, docs/TESTING.md, "The deploy bar"]
- **`Actor:` is who is accountable, `Actor-Verified:` how it was established, `Source:` a slug.**
  [tests/test_actor_verified_trailer.py; tests/test_no_second_commit_path.py]
- **A write path carries its list; only a read may derive the active one.**
  [tests/test_listref.py (four modules); tests/test_onboard_wizard_renders.py (onboarding)] [why](docs/LESSONS.md#write-paths-carry-their-list)
- **A read writes nothing and creates no list; a preview runs the real code, so every write that
  code makes is the preview's write too.**
  [tests/test_reads_write_nothing.py; tests/test_reads_create_no_list.py;
  `TestNoPreviewWritesTheStore` in tests/test_no_post_returns_a_stored_secret.py] [why](docs/LESSONS.md#reads-and-previews-write-nothing)
- **NetBox writes need the master switch and a declared authority;** NMAS deletes only what is
  tagged AND recorded as created; an update records its before; deleting a list never deletes
  NetBox objects. [tests/test_netbox_write_gate.py; tests/test_netbox_write_authority.py;
  tests/test_netbox_update_provenance.py; tests/test_list_delete_never_touches_netbox.py] [why](docs/LESSONS.md#netbox-writes-and-provenance)
- **Secrets are masked on the way OUT (goldens stay verbatim), audit records masked at rest, by
  position and by value; no credential value is printed, logged or returned.**
  [tests/test_no_get_returns_a_stored_secret.py, tests/test_no_post_returns_a_stored_secret.py,
  tests/test_provider_redaction.py] [why](docs/LESSONS.md#secrets-masked-on-the-way-out)
- **Secret files are owner-only from creation (`config.open_secure`); anything kept that holds a
  credential is tracked against the credentials held now.** [tests/test_secret_file_modes.py;
  tests/test_breakglass_currency.py; tests/test_golden_panel_says_what_to_do.py] [why](docs/LESSONS.md#secret-files-and-kept-credentials)
- **Refusing by resemblance is safe, allowing by resemblance is not:** read-only is the whole
  command on an allowlist; a removal shape is allowed only once measured.
  [tests/test_readonly_commands.py; tests/test_removal.py] [why](docs/LESSONS.md#refusing-and-allowing-by-resemblance)
- **Send, read, decide: a secret goes only in answer to the prompt asking for it; anything reaching
  a CLI is printable ASCII.** [tests/test_bootstrap_config.py] [why](docs/LESSONS.md#send-read-decide)
- **Stop a process by identity, never by pattern; no IPv4 literals in `modules/nsot/`,
  `modules/integrations/`, `routes/`.** [tests/test_no_pattern_kill.py; tests/test_no_ip_literals.py] [why](docs/LESSONS.md#identity-not-pattern)
- **A ZTP reservation carries no route or resolver, and nothing on the segment answers broadcast
  DNS** (a configless device phones Cisco). [tests/test_ztp_reservations.py] [why](docs/LESSONS.md#ztp-reservations-and-broadcast-dns)
- **Any operation that restarts devices declares its planned-restart window BEFORE it acts**
  (the tool's Reload, the lab redeploy script, anything else), through `POST /restarts/planned`;
  a window recorded after the restart it covers is only a CORRECTION, with its reason.
  [the late refusal and the correction: tests/test_restarts.py, tests/test_acknowledge.py;
  the Reload's window: tests/test_reload_v2.py; that every restarting operation declares one:
  not mechanised]
- **A temporary privilege grant names its exact commands, never `ALL`, and gets a register row
  when it is made, with its removal step and its check; the row closes only when that check
  passes (`sudo -n true` refused)** (the operator, 2026-10-28). Cost: one row per grant.
  Prevents: a passwordless root grant outliving the run it was for, tracked by nobody
  (C2008). [not mechanised]

### Measurement and testing

- **Never derive an event's time from a device's uptime** (slow vIOS clocks): a restart is the
  counter falling; an event's time is the syslog's receive time. [tests/test_restarts.py] [why](docs/LESSONS.md#device-clocks-and-event-times)
- **Proxmox task logs are in the hypervisor's local time, America/Denver, not UTC: UTC−6 under
  MDT, UTC−7 under MST;** convert by the zone at the logged date (`TZ=America/Denver date -d`),
  never by a fixed offset (C2613: "UTC−6" was wrong from 2026-11-01). [not mechanised]
- **Test data reaches every column and state a check photographs, clicks or asserts.** Fixtures are
  real captures with minimal edits, never typed from memory. [partly: tests/test_v2_layout_in_a_browser.py] [why](docs/LESSONS.md#fixtures-that-reach-the-case)
- **Every new check is shown able to fail:** remove the property, see the aimed tests fail (not
  crash), read WHICH failed, then discard the worktree it ran in; a passing control is a missing test.
  [no bytecode: `PYTHONDONTWRITEBYTECODE` in scripts/nmas-test; the rest not mechanised] [why](docs/LESSONS.md#every-check-shown-able-to-fail)
- **Control, canary and mutation runs never write to the working tree:** they run through
  `scripts/nmas-control`, in a throwaway worktree made from a snapshot of the current state
  (uncommitted and untracked edits included), removed afterwards. Never `git checkout`/
  `git restore` in the working tree, and never copy files onto it. Cost: seconds per run.
  Prevents: source overwritten by a restore (2026-10-26: two files named endpoints.py shared one
  backup) and edits discarded by a git restore. [mechanised: scripts/nmas-control; the hook
  refuses git restore/checkout --/reset --hard/clean/stash pop|apply, update-index
  --skip-worktree/--assume-unchanged and cp/mv/rsync/install onto tracked files]
- **A test may be deleted, skipped or loosened only with a registered row and a stated reason
  in the commit; a ceiling, allowlist, known-gap or excused list only goes down.** A commit that
  removes a test, adds a skip, xfail or `pragma: no cover`, weakens an assertion, or raises a
  ceiling names it in a `Test-Weakened: <test or list> — C<n>: <reason>` trailer, and C<n> is an
  open or closed row of the register. [scripts/nmas-test-weakening-check in hooks/commit-msg and CI (job a, every pushed commit), a
  test renamed and edited counted as deleted (the operator, 2026-10-18); the ratchets:
  tests/ratchet_lists.py, complete by a scan; tests/test_test_weakening_check.py; an assertion
  made weaker or a parametrize case removed: not mechanised; why: the Lab 7 history audit,
  2026-10-17 (553 items; C1166 to C1178)]
- **A failing test reports a real problem: fix the code, or show with evidence that the
  test's premise is wrong and correct the premise; never weaken, skip or delete a test to get
  through a gate. Every test holds one stated purpose.** [the operator, 2026-10-18, Lab 7
  closed; mechanised in part: scripts/nmas-test-weakening-check]
  [why](docs/LESSONS.md#lab-7s-lessons-kept)
- **New code that parses, formats, validates, compares, stores, connects to or serves an address
  is built and tested with an IPv6 case beside its IPv4 one, and adds no break site; a capability
  that cannot serve IPv6 says so by name on its screen and manual page, never failing silently**
  (IPv6 parity, the operator's decisions of 2026-10-17 and 2026-10-18: a feature that works only
  over IPv4 management is unfinished; the existing break sites are C1245's epic, before Stage
  10). [not mechanised; the audit, its burn-down and the rule's detail: docs/IPV6_PARITY.md]
- **No device is known to the product by name: a device enters only by onboarding (static,
  DHCP or ZTP) and leaves only by retirement, identified by its NetBox ID, its name a label.
  Retirement removes or archives every per-device artefact (intent, goldens, receipts, host
  keys, reservations, monitoring targets, credential overrides, policy device lists, Needs
  attention rows) and frees the name for a new device that inherits nothing** (the operator,
  2026-10-19). [no device name in the product but those its inventory declares:
  tests/test_device_names.py; retirement leaves nothing a same-name device inherits:
  tests/test_retire_leaves_nothing.py]
- **A scan has a floor on its population and a planted case it finds; a control's expectation
  comes by a path independent of the code it breaks.** [partly: many tests' floors; not required of new scans] [why](docs/LESSONS.md#floors-and-independent-controls)
- **An absence is a finding only if the store that would hold it was checked and shown able to
  find one; a lookup that misses is a fact about the query.** [not mechanised] [why](docs/LESSONS.md#absence-as-a-finding)
- **Define a population by the property, never a proxy;** list what it assumes stays true. A gate
  keyed on something that moves for other reasons, or one that always refuses, is broken.
  [not mechanised] [why](docs/LESSONS.md#populations-by-property)
- **Match code by parsing or anchoring, never as a substring of a file with prose about it.**
  [not mechanised] [why](docs/LESSONS.md#match-by-parsing-or-anchoring)
- **Confirm the RESULT, not the exit code; prove a copy by using it where it landed; a check of
  the code is not a check of the install.** [not mechanised] [why](docs/LESSONS.md#confirm-the-result)
- **Bounds are about 2.5x a measured time, written beside it; a firing bound names what ran; a poll
  that cannot ask says so; choose a library's default too.** [tests/test_suite_bound.py;
  tests/test_ssh_sessions.py] [why](docs/LESSONS.md#bounds-from-measurement)
- **Performance tests assert on work or growth, never wall-clock:** work counted (calls, rows,
  nodes visited) or a growth ratio (N against 10N); the 2.5x-a-measured-time rule above is for
  timeouts and process bounds, not for asserting speed (the operator, 2026-10-25; C1741: a
  laptop-measured bound refused by CI's runner). [tests/test_network_model.py (`TestScale`);
  docs/TESTING.md]
- **A read returning exactly its page size is truncated; a claim about all time needs a window that
  covers it; keep the whole record, then summarise.** [tests/test_reader_job.py (full pages)] [why](docs/LESSONS.md#truncated-reads-and-whole-records)
- **A stored answer is dated by its value and judged against its promise;** a failed read keeps the
  last good value. [tests/test_reader_job.py; tests/test_live_contract.py] [why](docs/LESSONS.md#stored-answers-and-their-promises)
- **A test run leaves the person's home untouched: a browser session keeps its downloads and
  profile in its own folder.** [tests/test_home_untouched.py]
- **No test touches a live network, device or store; no duplicate dict key or definition; every
  script reaches its imports.** [tests/test_network_guard.py; tests/test_harness_isolation.py;
  tests/test_no_duplicate_dict_keys.py; tests/test_no_duplicate_definitions.py;
  tests/test_script_entry_points.py] [why](docs/LESSONS.md#test-isolation-and-scans)
- **Coverage is counted by execution, per tier, and only ratchets up:** a function counts when a
  unit-tier test ran a line of its body (Flask-client tests are unit; a test that starts our
  code in a child or drives a browser is not); every module is placed by
  `tests/coverage_scope.py` or the tool fails; a fall below `tests/coverage_baseline.json`, a
  new automation module no unit test reaches, or a new test that asserts nothing fails CI; the
  baseline moves only by `scripts/nmas-coverage baseline`. [tests/test_nmas_coverage.py; the
  coverage job in .github/workflows/ci.yml]
- **Mutation is a weekly measurement (the operator, 2026-10-25): scheduled, outside the nightly
  backup window (02:30 to 03:30 America/Denver), its survivors registered, not worked, unless
  the operator directs a campaign; no other run is dispatched but a change to the irreversible
  tier (egress, masking, data off the host, and the code that writes, stores or masks secret
  values; docs/TESTING.md, "The deploy bar"), whose targeted run comes before its deploy. One
  mutant at a time, after a canary that must die; only an open VERDICT survivor turns a run
  red; an equivalent mutant is listed by hand with its reason, never chased with a test.**
  [tests/test_nmas_mutation.py
  (`TestTheWorkflow`: the weekly schedule and its window guard); tests/test_mutation_canary.py;
  the dispatch rule: not mechanised]
  **Until the sprint's condition is met (PHASE8_PLAN 15.12: both the SDN Lab 8 slice and
  Phase 8's AI scope at their done bars; the operator, 2026-10-27), the irreversible tier's
  proof is a hand check, not a run: the changed lines' mutants applied by hand, a must-die
  canary, and a committed log (docs/TIER_HAND_CHECK.md); workflow runs are the weekly
  measurement only. Stage 10 restores the run bar.** [not mechanised]

### AI cost safety (the operator, 2026-10-27; PHASE8_PLAN 18)

- **Every AI call names its trigger, and a background call runs only where its feature is on
  for that network.** A gateway call is `person` (a verified person's click, with their id) or
  `background` (a job's id); the gateway refuses a background call whose feature is off for its
  network, records the refusal, and makes no provider request. Background AI features are off
  by default per network; turning one on is an admin action, only in Settings › AI, that first
  shows a labelled estimate (calls a day, dollars a day and a month, from the measured cost per
  call) and records who, when and the estimate shown. Off is one click and stops new calls at
  once. No background AI feature ships before these rules are live. Cost: one field per call,
  one setting per feature. Prevents: spend no person started or approved. [not mechanised yet:
  C1843; the gateway's refusal is the irreversible tier's, its hand check logged in
  docs/TIER_HAND_CHECK.md]
- **A background AI feature calls the model only when deterministic code has found something,
  inside its own daily and monthly caps within the overall cap.** Each feature's trigger is
  stated in PHASE8_PLAN 18 (the SDN loop classifies only when a detection rule fires; incident
  narration once per incident; the digest once a day). Reaching a cap stops that feature and
  raises a Needs attention row, with warnings at 50% and 80%; Mercury never raises a cap.
  Cost: two caps per feature. Prevents: a loop spending on nothing, or past what was
  approved. [not mechanised yet: C1843]
- **AI spend is shown where people work, never only in Settings.** The toolbar chip ("AI $X
  today · N background on", or "AI off", never blank; amber at 50% and red at 80% of the day
  cap) opens the spend panel: today, the 7- and 30-day daily averages, month to date against the
  monthly cap with its projection, the viewer's own spend, and each background feature's
  trigger and estimate against actual with Turn off. Prices come from a dated table in code
  and screens say the provider bills; evaluation runs count against the caps under their run;
  a fresh install has AI off until an admin enters a key and accepts the cost terms. Cost: one
  chip and one panel. Prevents: spend found first on the provider's bill. [not mechanised
  yet: C1843]

## Module map (compact; full map in docs/ARCHITECTURE.md)

- **Legacy core:** `app.py` (routes, SocketIO; new routes go in `routes/`), `netbox_client.py`
  (three write chokepoints), `pipeline.py` (the 9-stage deploy every deploy and restore runs;
  it sends only a confirmed list).
- **Stores and safety:** `settings_schema.py`, `secrets_store.py`, `credentials.py`, `filestore.py`,
  `netbox_guard.py`, `netbox_authz.py`, `outbound.py`, `redact.py`, `identity.py`, `route_gates.py`,
  `csp.py`, `readonly_commands.py`, `connection.py` (`open_ssh`), `config_read.py`, `fanout.py`,
  `inventory/`, `integrations/`.
- **NSoT core, `modules/nsot/`:** `repo.py` (`save_golden`, `commit`, `RepoLock`), `manifest.py`,
  `hostvars.py`, `parsers/`, `roundtrip.py`, `normalize.py`, `templates_repo.py`, `approval.py`,
  `render_artifact.py`, `deploy.py`, `recreate.py`, `removal.py`, `verify_scope.py`, `restore.py`,
  `receipts.py`, `authorisation.py`, `device_ops.py`, `intent_match.py`, `golden_state.py`,
  `profile*.py`, `platform.py`, `listref.py`, `ztp*.py`, `onboard.py`,
  `credential_rotation.py`, and the operations `seed`, `intent_ops`, `persist_op`, `rotate_op`,
  `adopt`, `retire`.
- **Operations and screens:** `preview_confirm.py`, `invalidation.py`, `attention.py`,
  `acknowledgements.py`, `reader_job.py` + `readers/`, `capture_job.py`, `deploy_job.py`,
  `job_health.py`, `restarts.py`, `monitoring_coverage.py`, `prometheus_targets.py`,
  `update_op.py` (root-owned updater in `deploy/update/`), `manual.py`, and the v2 pages' data
  (`device_page.py`, `device_list.py`, `panels.py`, `neighbours.py`, `device_logs.py`,
  `device_netbox.py`, `history_sources.py`).
- **Interface:** `routes/` blueprints (`routes.register_blueprints(app)`), v2 in `routes/v2.py` and
  `routes/device_v2.py`, `templates/v2/`, `static/js/nmas_*.js`, `static/css/nmas-v2.css`. Legacy
  pages retired at cutover (7.8, P7-27); the break-glass terminal was removed (R39, 2026-10-05). `telnetlib.py`
  in the root is a Python 3.13+ shim.

## Key architecture (narratives in docs/ARCHITECTURE.md)

- **Per list:** `data/lists/{slug}/` holds `devices.csv` (Fernet-encrypted credentials) and
  `config_repo/` (`golden/`, `host_vars/`, `templates/`, `.nsot/`). `data/key.key` opens every
  secret: back it up.
- **Goldens:** `config_repo/golden/`, enumerated by `repo.list_goldens()`, written only by
  `save_golden()` (one call, one commit); `golden_configs/` is a read-only legacy fallback.
- **Intent** is committed `host_vars/<device>.yml`; secrets are refs keyed
  `credentials.template_secret_key()`. Identity is resolved, never minted by accident.
- **Tags:** `golden/<device>/<ts>`; `baseline/<ts>` earned by measurement, never by mode;
  `golden-state/<ts>` configured AND working. Template approval keys on the import closure.
- **Inventory:** `local` (CSV) or `netbox` per list; `load_saved_devices()` dispatches with no I/O.
  Credentials resolve: device override → designated list → role → site → default profile.
- **Settings:** `data/user_settings.json` only through `write_settings()` (undeclared keys refused)
  under `config.settings_lock()`; a version bump seeds only what it declares; `ratify()` records.
- **Identity:** a verified access assertion AND a trusted peer; no localhost exemption.
- **Redaction** on every log handler and on every response carrying config (the provider
  boundary left with the AI family; Phase 8's responder brings one back). The approval queue
  resolves nothing without a person.
- **Environment:** `NMAS_HOST`, `NMAS_PORT` (5000), `NMAS_HEADLESS=1`; deployment is
  headless Ubuntu (docs/DEPLOY_LINUX.md). Phase 8 brings AI back as a responder that proposes
  and never confirms (docs/PHASE8_PLAN.md).

## Running the App

```bash
pip install -r requirements.txt
python app.py                      # opens http://127.0.0.1:5000
NMAS_HEADLESS=1 python app.py      # headless (no browser)
```

Settings (API key, integrations, TFTP, server bind) are all configurable
from the UI Settings panel — no restart needed except for bind host/port.

## Reaching the lab hosts

The operator's decision, 2026-09-29. Each host has two paths: a LAN address,
and a hostname behind Cloudflare Zero Trust Access on the operator's `homelab`
tunnel. The laptop's `~/.ssh/config` routes those hostnames through
`ProxyCommand cloudflared access ssh --hostname %h`.

| Host | `nmas-host` name | Placeholder in the docs | User |
|---|---|---|---|
| the NMAS host | `nmas` | `<nmas-host>`, tunnel `ssh-nmas.<domain>` | `<user>` |
| the containerlab VM | `clab` | `<lab-host>`, tunnel `ssh-clab.<domain>` | `<user>` |
| Proxmox | `pve` | `<hypervisor>`, tunnel `ssh-pve.<domain>` | `root` |

**The real addresses, tunnel hostnames and users are in `data/lab_hosts.json`**, a
local file (`data/` is gitignored), because the repository is public
(2026-09-29). `scripts/nmas-host` reads it and refuses, naming the file, when it is
absent (exit 78); `nmas-host <host> --field <user|lan|tunnel>` prints one value,
asking nothing. The same file is read on the HOST by the clab sync
(`clab-startup-sync.sh`, `oxidized-to-config.sh` until Phase 3, for `NMAS_URL` and `CLAB`; it refuses without it) and
by `scripts/nmas-render-units` (the unit templates), so it must exist there too
(docs/DEPLOY_LINUX.md). Other placeholders in
the docs: `<operator>` (the operator's email), `<home>` (a home directory),
`<tunnel-host>` (cloudflared's LAN address), `<laptop>`, `<LAN>`, `<repo>` (the
NSoT config repository), `<account>` (the GitHub account).

- **One helper makes the choice, and every host read goes through it:
  `scripts/nmas-host <nmas|clab|pve> -- <command>`.** For scp and rsync,
  `--target` prints `user@address`. It tries a TCP connect to the LAN
  address's port 22 with a 3 s bound: the LAN if it answers (no token), else
  the tunnel. Deciding per command would be two ways of reaching one machine,
  and two owners of one fact. It also names the path it used on stderr
  ("via LAN" or "via tunnel"), so a failure is attributable. **Report the
  path with every host result.**
- **An expired Access token is a STOP, never a retry.** Only the operator can
  get a token, because getting one opens a browser. An expired token fails
  with `websocket: bad handshake` and
  `Connection closed by UNKNOWN port 65535`. `nmas-host` recognises it, exits
  75, and names the host and the operator's command,
  `cloudflared access login https://<host>`. Tell the operator which host,
  and do not loop and do not try to log in. A retry loop against an expired
  token is a wait that cannot observe what it waits for, the same defect as
  the `gh` poll that could never ask.
- **Reaching a host from further away widens nothing.** Host commands stay
  read-only. `nmas-deploy` is the operator's. No writes to `data/`, devices,
  NetBox, Grafana or the lab without the operator.
- **Hosts only, never devices.** Network devices are reachable only through
  the tool. Never open a tunnel path, a jump chain or a port forward that
  reaches a router or switch, because that would rebuild the terminal 7.8
  removes. `nmas-host` passes no ssh option through (an unknown flag is
  refused), and it runs every session with `ClearAllForwardings=yes`.
  `scripts/nmas-lab-tunnel` predates this rule and forwards to lab nodes,
  including a probe runbook's SSH forwards to device addresses (C212).
- **Proxmox is root.** `ssh-pve` is read-only unless the operator asks for a
  specific action there. Name any command before running it: `nmas-host`
  prints every command before it runs.

## Standing facts about this lab

- **No lab run, staged run, probe or deploy inside the nightly backup window, 02:30 to 03:30
  America/Denver:** the hypervisor schedules the job at 02:30 in its own zone, so in UTC it is
  08:30 to 09:30 under MDT (the second Sunday of March to the first Sunday of November) and
  09:30 to 10:30 under MST. Measured 2026-11-06 from the hypervisor's task list: 02:30 local
  every night either side of 2026-11-01; the last three ended 03:05, 03:06 and 03:07 local;
  33 to 37 minutes, grown from about 30 (2026-10-04 and 05), so the end is 60 minutes after
  the start, about 1.6 times the longest run (C2613). The backup loads the lab host, and
  snapshots the NMAS host: a measurement taken then measures the backup, and a deploy then
  races the snapshot. A guard states the window in its zone and converts at the instant it
  asks, never a UTC constant, and refuses when it cannot read the zone. [every guard, one
  window: tests/test_backup_window.py; deploys and Update check no window yet: not
  mechanised, C1681]
- **Staged runs and probes never run on s3:** it is CPU-starved and carries the management path
  for the fleet (C93). Use s1 for IOS and r2 for IOS-XE. [not mechanised]
- **A lab node is never restarted by containerlab (`restart`, `restart -n`) or docker
  (`restart`, `start`)** (the operator, 2026-10-19; C1372): it restarts only by a reload from
  its own CLI (Mercury's Reload) or by a full redeploy with the one redeploy command, each in a
  planned-restart window declared first (lab/REDEPLOY.md). [not mechanised]
- **The `homelab` Cloudflare tunnel is LOCALLY managed:** its ingress rules live in `/etc/cloudflared/config.yml` on the cloudflared LXC (`<tunnel-host>`), not in the Zero Trust dashboard. A public hostname is added or removed there, together with its CNAME and any Access application in the dashboard, and then cloudflared is restarted. Removed 2026-10-07: `oxidized.<domain>` and `topology.<domain>` (C143, C231). [not mechanised]
- **Every lab C8000v forwards at most about 10 Mbit/s:** each reports a throughput level of 10000 kbps, the unregistered C8000v default (measured on all five routers, 2026-10-09). A traffic-volume test through a router measures that limit, not the device: keep loads well under it and read any throughput figure against it (docs/NSOT_DRAINED_DESIGN.md section 10). [not mechanised]

**Grafana's dashboard ROLES (the operator, 2026-10-01; they had drifted twice).** Two roles,
each named by a setting, by UID, never hard-coded and never defaulted in code (both
settings default to empty, and the page says so):

| Role | Setting | This lab's dashboard | Where it is drawn |
|---|---|---|---|
| FLEET (the Monitoring page's default) | `grafana_fleet_dashboard_uid` | `rcn-lab-overview` ("RCN Lab — Monitoring, Telemetry, Alerting and Data Lake"); the key was ABSENT on the host when read on 2026-10-01 (it ships with the fleet page), so it is set in Settings once that release is deployed | `/v2/monitoring` |
| DEVICE (every device page) | `grafana_device_dashboard_uid` (variable `device`, value `hostname`) | `nmas-device`, built by `deploy/grafana/build_nmas_device.py`, imported in Grafana and set on the host (read 2026-10-01) | `/v2/device/<name>`, Monitoring tab |

**`rcn-lab1-snmp` is NEITHER.** It was the ORIGINAL device dashboard, replaced by
`nmas-device` on 2026-09-30. Its real model stays a FIXTURE
(`tests/fixtures/grafana/dashboards/`) for tests about panel FILTERING in general (8 panels,
4 selecting a device), named as such. A test that asserts a ROLE uses that role's real
dashboard: the fleet page `rcn-lab-overview`'s captured model, the device page
`nmas-device`'s. Before asserting what a role's dashboard is, read the host's settings.

## Tests

```bash
scripts/nmas-test         # the suite, confined to loopback (C46); args go to pytest
scripts/nmas-test -n auto # in parallel
pytest                    # unconfined; says so in its header
```

- **The gate runs CI's command in CI's interpreter** (`scripts/nmas-ci-env`, two workers,
  coverage; docs/TESTING.md). Failing CI runs: `scripts/nmas-ci-log` (never print its token).
- **Bounds:** `NMAS_TEST_TIMEOUT` names each process's test and stack when it fires (300 s by
  default, 740 s in the gate, 1470 s in CI's tests step); `faulthandler_timeout = 120`; CI's
  test jobs are bounded at 26 min (`timeout-minutes` in the workflow).
- **No live network, three layers** (C46): the test process refuses non-loopback connects, every
  child is refused by construction, and `scripts/nmas-test` runs in a loopback namespace
  (`network: CONFINED`). **No live store:** a temporary `NMAS_DATA_DIR`, and a run fails if the
  checkout's `data/` changes (C32); importing `app` starts nothing (C36).
- **Per-file coverage:** the table in docs/TESTING.md; add a row there for a new test file.

## Conventions

- New routes in `routes/`; `app.py` grows only by registration. New
  screens in `templates/v2/`, after a signed-off mockup.
- A new mutating route is declared in `modules/route_gates.py` and `modules/invalidation.py`.
  [tests/test_route_gates.py; tests/test_invalidation_map.py]
- A new setting is declared in the schema with a default reproducing prior behaviour, and is
  surfaced or documented in docs/SETTINGS.md. [tests/test_settings_write_path.py]
- Return `{"ok": bool, "error": str, ...}`; module-level `log = logging.getLogger(__name__)`;
  `pathlib`/`os.path`; every integration call logs and surfaces its failure. [not mechanised]
