# Phase 8: AI, in service of an intent-based network (a plan; not built)

**2026-10-20 (the operator): Phase 8's first release is pulled forward,** before Core 1.0's
sign-off, on Anthropic only, to a feature freeze around 11-20. Its scope and order are
docs/AI_ANTHROPIC_PLAN.md, NSOT_PLAN section 9 records the decision and its consequences, and
section 14 below is the endpoint direction after it.

**2026-10-24 (the operator): the amendments of section 15.** Closed-loop execution leaves Phase 8
for Phase 9, the closed loop (15.2); Anthropic is the proof of concept (15.3); Pydantic v2 strict
is the one schema tool for AI input and output (15.4); runbooks are minimal declarative YAML
(15.5); analysis is a button until its cost is measured (15.6); three new feature cards (15.9);
data leaving the host in three classes, configuration off per network until an admin enables
it (15.11).

**The operator's charter, 2026-10-13.** Phase 8 starts only after Phase 7 closes. **The operator
approves this plan, and every number in it, before any code.** **Approved 2026-10-13 with the
changes recorded in section 9 ("Decided") and applied in sections 5 to 7.** It builds on
[IBN_DESIGN.md](IBN_DESIGN.md) (C750): what each IBN function needs, the AI layer, and the
binding AI engineering standards (its section 10).

## 0. Road map (the operator, 2026-11-01): the one home for what is left

This section is the standing queue until Phase 8 is done; the sections beneath it are the
detail. Each report opens with 0.4 ("Needs the operator") and states where 0.3 stands. Statuses come
from evidence: a measurement, a commit, or a register row, as of 2026-11-01 ~23:0x UTC; 0.2
kept current as each feature's status changes (the operator, 2026-11-02), last 2026-11-02
~19:0x UTC.

### 0.1 Done means

1. **Every Phase 8 feature in 0.2 meets its 15.12 bar, or ships labelled beta with its gap
   stated.** The bar: deployed, about 20 recorded cases passing in CI, reliability at 10 runs a
   case of **95% or more on the recorded set (Explain and the Analyst 90%) and 85% or more on a
   blind held-out set of about 30, for every feature** (the operator's decision, 2026-11-03,
   replacing this line's 95% for the blind set, written 2026-11-01, commit 7579a1e4), and the
   operator's walk on the lab. A feature without an AI
   evaluation (the spend tracker, History's AI audit) is done when deployed, tested and walked.
2. **No A row blocks Phase 8,** and the A and B rows blocking it stay at or under 60 (register
   rule 4). Measured 2026-11-01 ~23:0x UTC: 39 open A and B rows tagged "Phase 8: blocks"; 7
   open A rows, of which 4 block Phase 8: C2003 (17.4), and C2237, C2238 and C2278 (SDN),
   re-tagged with this road map ("Phase 8: blocks 17.1", worked in 0.3's workstream 3): a HITL
   proposal that rate-limits the victim, or a benign sender, is wrong even
   with a person approving it, and HITL is Phase 8's. AUTO (closed-loop remediation) is not in
   Phase 8 (the operator, 2026-10-24, 15.2): its gate (17.7) may be designed, never enabled,
   in Phase 8.
3. **Mercury is fully functional with AI off:** every screen and operation works, each AI
   control drawn disabled with its reason (15.13), proven by a walk with hosted AI off.
4. **The drain-and-replace walk passes** (P5's done bar: the AI plans the drain for the
   device's role, a person confirms each step, drained proven by measured traffic and NetBox
   set by code, the device replaced, the restore verified).
5. **A demo path** for the end-of-November video and Lab 10: one script, each step a walked
   screen, nothing staged.

### 0.2 The features

Moved to Appendix A.1, at the end of this plan (the operator, 2026-11-04: section 0 holds what a
fresh start reads; the feature table is opened on demand).

### 0.3 The workstreams, in order

**The roadmap through 2026-11-30 (the operator, 2026-11-03 ~18:3x UTC).** It replaces the
schedule this section held (of ~17:2x the same day). The rest of Phase 8 moves behind both labs.
- **No video work for either lab** by the agent.
- **Explain's blind sessions 9 to 11** come after both labs.
- **Settle design questions by industry best practice, citing it;** bring the operator only what
  practice does not decide.

| Workstream | What | When |
|---|---|---|
| **0, local CI** (first, about a day) | A local CI runner equal to ci.yml, a recorded verdict per sha, as a root-owned service on the NMAS host (its install the operator's host step; its script and unit protected guards). The scheduled jobs move to it. Safe-deploy and the updater accept a green verdict from either the local runner or GitHub, saying which. GitHub CI still runs on every push, but deploys don't wait for it, and a disagreement is a Needs attention row. Deploys go in batches unless a fix is urgent. The offline-update gap is registered. | Nov 3–4 |
| **1, Lab 10, self-healing** (due Mon 2026-11-23 23:59 MT) | Board H, "heal to intent" (docs/HEAL_TO_INTENT.md, docs/boards/heal-to-intent.html): the tiers, hard stops, records, notifications, and the advisory AI analysis on a can't-fix. | Board Nov 3–5 for review; build Nov 5–14; walks Nov 15–19; submitted Nov 20–23 |
| **2, Lab 9, the final SDN lab, on physical hardware** (due 2026-11-30) | Mercury as the only management interface, the lab as its requirements list:<br>1. Multi-vendor drivers.<br>2. OpenFlow onboarding.<br>3. SDN apps: DNS filtering, DHCP steering, a path trace.<br>4. An SDN intent controller.<br>5. Protected flows.<br>6. Closed loop: link failure.<br>7. A live analyst.<br>8. Per-network model choice.<br>9. Laptop deployment.<br>10. B5 report export.<br>11. B4 candidates. | Gap board Nov 3–5; laptop install, C2305 and drivers Nov 5–14; onboarding, protected flows and apps Nov 15–19; SDN intent Nov 20–23; link failure, B4 and hardware testing Nov 24–30. Cut order if late: trace ports, the DNS block page, then a minimal B2 |
| **Shared, at the front** | C2305 (benign traffic called a threat), right after board H. Board TI items 4 to 7 and the test audit continue at low priority. The independent review is the operator's to arrange. | — |

**A date is an expectation, never a reason to wait** (the operator's correction, 2026-11-03):
- An item starts as soon as its prerequisites are met: local CI, then a board's commit, then its
  build.
- The roadmap's dates say when an item is expected to finish. They exist to raise a concern
  early when it runs behind.
- Finishing ahead of a date is the goal.
- This applies to every workstream. Reports never say "as scheduled".

**The schedule is an expectation, not a limit (the operator, 2026-11-03):**
- **Ahead of it:** don't wait for a week's boundary. Start the next week's items as soon as
  this week's are done, in the road map's order.
- **Behind it, said early:** when a week's items look as if they won't finish in that week, say
  so in "Needs the operator" as soon as it can be seen, not at the week's end. Say:
  - which item;
  - why (scope bigger than thought, blocked on the operator, usage, a defect found);
  - what is proposed: reorder, cut scope to a lean version, or move the date.
- **Every report carries one line on the schedule:** on track, ahead, or behind by how much,
  and the reason.

**Standing design principle: Mercury functions 100% locally; online features are optional
extras (the operator, 2026-11-05).**
- **Every core function has a local path:**
  - sign-in: built-in local accounts are the first option; Cloudflare Access and OIDC are
    optional;
  - inventory, intent and history;
  - monitoring and logs;
  - the manual;
  - time;
  - certificates;
  - updates, from signed bundles (docs/GOVERNMENT_PROFILE.md section 10).
- **Every online feature is off until configured:** Cloudflare, OIDC, GitHub, commercial and
  GenAI.mil AI, update checks and external assets. Removing one never breaks a core function.
  When one is unavailable, the screen says so plainly: no timeout, no blank card.
- **The air-gapped acceptance test is a release gate for every install, not only government
  ones:** no route out, every page and feature walked, zero logged outbound attempts
  (docs/GOVERNMENT_PROFILE.md 9.6).
- **The current breaks are registered** (docs/GOVERNMENT_PROFILE.md 9.9 lists them by row).
  Cloudflare-only verified identity (C2520) is the first.
- Cost: a local path designed and tested beside every online feature, and the acceptance walk
  at each release. Prevents: a core function that silently needs the internet, found only on
  a closed network, where the attempt itself is a logged security event.

**How the work is run (the operator, 2026-11-03):**
- **The fast checks run before every full gate:** the changed tests, the doc, register and
  lab-name and publication scans, and the commit-msg checks on the staged commit. This cuts
  refused gates. There is no linter yet (C2362).
  - **One script runs them: `scripts/nmas-fast-checks [--message FILE] [FILE ...]`** (the
    operator, 2026-11-03). It stages the commit's files, its new untracked files named
    explicitly from `git ls-files --others --exclude-standard`, in a throwaway `nmas-control`
    worktree, never intent-to-add in the working tree (C2348). When anything is staged, it
    checks the index exactly as staged instead, as the gate judges it, so a file staged in
    part is checked as staged (C2459). It then runs the changed tests
    and the scans, and judges the message by the parent's hooks and the working tree's own
    (C2396). The operator's local files (the denylist, `data/lab_hosts.json`) are copied into
    the throwaway for the run only, so the publication scan reads them as the gate does (C2452).
    - Cost: about a minute.
    - Prevents: a scan that reads only tracked files passing blind to a new module (H2 and
      H3's first gate), and a commit refused in CI by a check it adds (item 5's).
  - **Also, before every gate, the three whole-repo scans that refused H1 and H7's first gate**
    (the operator, 2026-11-03):
    - tests/test_no_get_returns_a_stored_secret.py: every file written under data/ is in a
      data class;
    - tests/test_url_userinfo_masked.py: every masking function is tested with a planted URL;
    - tests/test_network_settings_read_for_a_list.py: settings are read by name.
  - Cost: about 15 seconds. Prevents: a 20-minute gate refused by a scan the changed tests
    don't reach.
- **A cut is applied only when an item is actually behind, and the report says so when it is**
  (the operator, 2026-11-03).
  - A cut list says what goes first if the build runs behind, never what to leave out while it
    is on track.
  - Cost: none. Prevents: scope dropped from a build that has time for it (H7's webhook formats,
    now deferred instead, C2387).
- **Parallel agents only for road-map build work.**
- **Chat reports are "Needs the operator" plus what changed;** the detail is in the report
  file.

**Cost and estimates (the operator, 2026-11-03, after the calibration of C2380):**
- **The main thread stays lean.**
  - It keeps a written handoff (state, open items, next steps). A fresh session starts from it
    at a natural break, never because of a token count: Claude Code's automatic compaction
    handles a long context (the operator, 2026-11-04).
  - **A fresh start is cheap.** The handoff's section 0 alone is enough to resume: under about
    3k tokens, holding the current step, the commit order, the approvals given with their
    quotes and the open questions, with links to the rest. A new session reads section 0 and
    CLAUDE.md, and opens anything else on demand (the operator, 2026-11-04).
    - Cost: section 0 kept current at each step.
    - Prevents: a startup that re-reads the whole handoff and the plan before working.
  - **Long reads go to an agent that returns only the lines that matter,** within the
    two-agent limit: full gate logs, CI logs, multi-page changelogs, the whole register (the
    operator, 2026-11-04).
    - Cost: an agent's start for each long read.
    - Prevents: a long read's text staying in the main thread's context, re-read on every
      later call.
  - Code reading and surveys go to agents, and their summaries are kept short.
  - Every report gives the main thread's weighted tokens.
  - Cost: the handoff's upkeep and a session start at each break.
  - Prevents: the main thread's re-read context being most of the usage (88% of Nov 1–3's).
- **Gates are batched.** When both agents have commits ready and their files don't conflict,
  they go through one gate run.
  - Cost: one refusal sends both back.
  - Prevents: gates run one at a time becoming two streams' bottleneck (about 17 minutes each).
- **Every estimate uses the measured ratio and shows it.** One agent-day is about 1.3 to 1.7
  wall-clock hours for one agent, about 4 to 5M weighted tokens in its agents alone, and about
  13 to 17M all-in (the agents, the main thread, and the work no estimate sized), which is
  about 1.2 to 1.6% of a week (measured 2026-11-05, below). Weighted tokens are input + 1.25 ×
  cache write + 0.1 × cache read + 5 × output. The ratio is measured again as items finish.
  - Cost: one conversion per estimate.
  - Prevents: plans read in engineer-days that overstate wall time about six times (C2380).

**The usage calibration, measured 2026-11-05 (the operator's meter readings against the
session transcripts' own token counts; the one home for these numbers).**
- **The readings:** 29% at 2026-11-03 17:25 UTC; 32% at 20:17 UTC the same day; 59% at
  2026-11-05 08:34 UTC; the week resets Sunday 2026-11-08 (its hour not recorded). Counted:
  25,535 API calls, each once by message id, from 3 sessions and 66 agent transcripts; gaps over
  20 minutes are not active time. Not visible: any claude.ai chat use, which moves the meter too.
- **32% to 59% (the interval that measures it):** 55 commits, 40 agents, 286.4M weighted tokens
  (the main thread 48%, the agents 52%), 29.4 active hours, and 17 to 22 agent-days landed by the
  items' own estimates (H1 to H8 12.0, local CI's remainder 2 to 4, the laptop kit 3, parts of
  H9 and H25 3.0); several items landed with no estimate (five designs, discovery, the OVS
  configuration, CI step 3 among them), so the rates are all-in per estimated agent-day.
- **The rates:**
  - one meter percent ≈ **10.6M weighted tokens** (10.2 to 11.0M; the 29% to 32% interval gives
    10.2M), not 12M;
  - **1.23 to 1.59% of a week per estimated agent-day,** against the 0.33% assumed: about four
    times. The Lab 10 build's agents used about 5M per agent-day, so 4M held for agent tokens;
    the main thread adds 6.3 to 8.1M per agent-day;
  - **0.92% per active hour** (0.73 from the week's start to 29%, 1.55 over the short 29% to
    32% interval);
  - **1.34 to 1.73 active hours per agent-day,** against 1.3.
- **What the rest of the week buys:** the 41% left at 08:34 UTC buys 26 to 33 agent-days, or 16
  to 21 keeping a 15% reserve; per day, (41 − reserve%) ÷ days to the reset ÷ (1.23 to 1.59).
- **The sustainable capacity:** 85% of a week ÷ (1.23 to 1.59) ≈ **53 to 69 agent-days a week,
  about 60.** The two labs' remaining work (docs/LAB_READINESS.md's totals): Lab 10 about 11 to
  14, the final SDN lab about 50, together 62 to 64, which is 76 to 102% of a week's usage at this
  rate. LAB_READINESS's "about 16% of a week" for the final SDN lab is about four times low; at
  this rate the labs need about one week of usage, of the about 3.4 weeks left before 2026-11-30,
  if lab work comes first.
- **The three biggest levers (measured over 32% to 59%):**
  1. **The main thread's context.** The median cache read per call was 410k to 473k tokens; in
     this session 1,169 of 2,024 calls read over 400k (the largest 962k). A context held near
     200k would have saved about 72M, about 6.8% of a week.
  2. **Main-thread turns per commit.** 48 calls a commit, about 2.5M weighted each commit.
     Halving the turns (batched gates, fewer status reads) saves about 69M (6.5%); it overlaps
     lever 1, so the two do not add.
  3. **Agents' context.** The median agent cache read was 224k, and 72% of agent calls read
     over 150k. Agents held near 150k, by splitting long builds into increments, would have
     saved about 48M (4.6%); the largest agents were H9's screens (13.8M) and H8 (10.9M).
- **Each test run's temporary folders are its own,** and only a run whose recorded owner is
  gone has its folder removed, never one chosen by name or age (C2381).
  - Cost: none.
  - Prevents: a live gate's folder removed by someone tidying up.

The operator's proposal, kept, with three changes where the evidence disagrees (each said):

0. **A rows and today's fixes:** C2003 (the only A row tagged blocking; its A part closed
   2026-11-02, the stall capturing itself, its cause C2296); the 2026-11-01 queue's
   open items: C2291 (verify on a secret-bearing line; closed 2026-11-01), C2292 (one id in the editor; closed
   2026-11-01), C2293 (a masked secret named by its reference; closed 2026-11-01), the cache mark off an interactive press (C2261, the
   operator's decision: a code change with no spend, so it is here, not in 2).
1. **Foundations:** PS (C2274), NA-R (20.6), notifications, live refresh (C2268), History's
   alert episodes, FC phases 1 to 3 (layers and provenance; the plan and run; Credentials the
   one home, C2294).
2. **Evaluation:** sdn_classify's 20 blind cases built and scored, then Explain's 5; today's
   recorded cases (C2237, C2238 from the captures; case 22's recording).
3. **The SDN slice to its bars.** **Changed:** it opens with C2237, C2238 and C2278 (A, safety),
   re-tagged "Phase 8: blocks 17.1": they are tagged "after" today, but a HITL proposal that
   rate-limits the victim or a benign sender is wrong with a person approving it, so 0.1.2 must
   count them. Then S-HR, C2279, the slice's walks. AUTO stays out of Phase 8 (17.4, 17.7).
4. **Explain to its bar:** a 10-run round on the recorded set and the blind 5; a candidate only
   if the evidence asks for one (variants held, the operator, 2026-11-01).
5. **P7,** stages 1 to 3.
6. **P5 and the drain-and-replace walk;** save as a script; FC phase 4 (removal, after C2228's
   measurement) and 5 (P5 and P7 on FC) here.
7. **The intent editor's AI scopes** (C2290), change records (A2.3), expected effects (A2.2),
   the pre-send review, then AI pipeline checks (a check proposed after an escape).
8. **Background features,** off by default and QoS-gated: the digest, incident correlation; the
   QoS budget's board and simulator first; the open-loop to closed-loop proposal (a proposal
   only).
9. **Hardening.** **Changed:** it holds 0.1.3's walk with AI off, as its own item, since no
   walk has proven it.
10. **Finish:** the manual, GUI reachability, the demo script (0.1.5).

**After both labs: NetBox planning, discovery and onboarding** (the operator's design,
2026-11-05; docs/NETBOX_PLANNING.md): its early splits S1 to S3 first, then its pieces in the
order of its section 13.

A workstream waiting on the operator does not stop the queue: the next item is worked meanwhile.

**First, test and process integrity (the operator's direction, 2026-11-03 ~07:4x UTC):** board
TI (`docs/TEST_INTEGRITY.md`), then its seven items in its order, each gated on its own, before
the order below resumes. Purpose: every test and check exists to find real faults, never to
produce green.

**Workstream TA, the existing-test audit, alongside Phase 8, not after it** (the operator,
2026-11-03 ~07:5x UTC; `docs/TEST_AUDIT.md`):
- **The tools:** (a) deletion, (b) mutation with per-test kills, (c) static patterns, (d) dead
  tests, (e) fakes against their recordings. Each is committed with its raw output.
- **The canary first:** each tool must flag its planted bad tests before its results count.
- **The output:** one table per tool, a combined suspects list, the total test count. No
  classification and no fixes: a reviewer outside the agent's context classifies.

"The order after workstream 1" (2026-11-03 ~06:5x UTC), which the roadmap above replaced, is
in Appendix A.2.

### 0.4 Needs the operator (each report's first section, batched)

- **Human sessions:** the CLI sessions 6 to 11 (from 2026-11-02); each feature's walk (0.1.1);
  the AI-off walk; the drain-and-replace walk.
- **Architectural boards:** board FC revision 2 (canvas 189, for a glance); P5's plan editor;
  the QoS budget; the pre-send review.
- **Root host steps:** C2323's two (Telegraf's exporter expiry 300 s to 90 s, then the
  telemetry rules regenerated by `scripts/host-steps/c2323-telemetry-detect.sh`), each with its
  rollback in the 2026-11-03 overnight report.
- **Decided 2026-11-03 by the operator:**
  - **C2313:** option (a);
  - **the blind floor:** 85% for every feature (0.1.1, 15.12);
  - **the beta list:** as proposed (0.3);
  - **the credit's span:** from 10-29 (0.5).
- **A capture session for the fresh SDN blind set,** after C2305's fix: three sittings of about
  50 to 55 minutes, 2 h 45 min in all (0.3).
- **Secrets:** none open (a value is always typed by the operator).
- **Case decisions after runs:** case 22's narrowed expectation was agreed; each new blind
  set's expectations are written before any run, and a disputed case is the operator's.
- **Budget raises:** asked before a round that would pass the cap (0.5).
- **Register sorts that are the operator's:** none open. C2003 was decided 2026-11-02 (its A
  part closed once the stall captures itself, on History › Page stalls; built; its cause is
  C2296, UNKNOWN, closed when a captured stall is analysed).

### 0.5 Spend: the rest of the budget

**$190 against the $200 credit (the operator, 2026-11-02 ~22:5x UTC), replacing the $150 budget
of section 18 (and the operator's $280); about $10 of the credit held in reserve; the day cap
stays $15.** **Spent since the credit, from the ledger by UTC day** (the host's
`data/ai_calls.jsonl`, `cost_usd` summed, read 2026-11-02 ~22:5x UTC): 10-29 $15.3843, 10-30
$0.1069, 11-01 $6.7922, 11-02 $6.5238 so far, **$28.81 in all**; the console read $28.59 used
of the credit at the operator's reading (the $0.22 between them is unexplained: calls after the
reading, the credit starting partway through 10-29, or the price table against the bill). **So
about $161 is left to spend.** Lifetime Phase 8 spend before the credit, from the same ledger,
went to the paid balance: 10-25 $0.2882, 10-26 $17.5531, 10-27 $27.7538, 10-28 $83.7209,
**$129.32**; none is recorded for 10-24 (the record's first row is 2026-10-25 07:37 UTC).

The two corrections to the spend figures (2026-11-02, and 2026-11-03 for C2344) are in
Appendix A.3.

**Each workstream's real cost is measured on its first run and its line re-estimated from it**
(the operator, 2026-11-01). If a line will overrun by more than half, a budget request goes into
0.4 and work continues on the items that spend nothing; spend is never a reason to stop the
whole road map. A round that would pass the day cap ($15) is reported first with its estimate;
a raise of the $190 is the operator's (0.4).

## 1. The goal

Mercury becomes an intent-based networking platform: Translate, Activate, Assure, Respond. AI is
a means to that, not the product. **Success is measurable operator value per token spent, with
the deterministic core unchanged and Mercury fully usable offline.**

## 2. The non-negotiables

1. **AI proposes, deterministic code decides.**
   - AI never writes device configuration, never decides compliance, and never invents an
     action.
   - Every AI output passes the gates a person's change does: the schema,
     `nmas-config-check`, pre-change verification, a preview confirmed by hash, verify and
     rollback.
   - *Pending the operator's decision 9 (IBN_DESIGN section 3):* AI may SELECT an action from a
     pre-approved catalog of deterministic remediations within a policy's limits. Until
     confirmed, AI never remediates on its own.
   - **The golden state rule governs all autonomy** (IBN_DESIGN section 11; the operator's
     decision 12, the rule and each sub-rule to confirm):
     - the current earned baseline is the golden state;
     - autonomous action (the deterministic engine, or AI choosing) is limited to converging
       devices back to it, and a short catalog of operational recovery actions that leave it
       unchanged;
     - anything that would change it is a change needing a person's approval, and an
       approved, verified change earns the next baseline.
2. **Deterministic first.** Before any AI feature, the card shows why a rule, query, template or
   builder cannot do it. If one can, that is built instead (section 6 lists the features this
   rule already removes).
3. **Offline parity.** Every workflow works without AI. AI is an accelerator, never a
   dependency: with the gateway off, every screen and operation works and says AI is off.
   *Added 2026-10-16 (the operator): **offline-first.** Every AI feature also works fully on the
   local profile with no network, and a cloud model is never a dependency (section 12).*
4. **No open-ended assistant.** There is no general chat. AI appears only inside a named
   workflow, with specific inputs, a schema-constrained output and a defined action for each
   result.
5. **The AI never enforces permissions; deterministic code does** (IBN_DESIGN section 12; the
   operator's decision 13):
   - the tools an AI session receives depend on the asking person's role (viewer, engineer,
     approver), from sign-in, scoped by network, site and device role;
   - every tool call runs on behalf of that person, and no AI identity is stronger;
   - approval is only the GUI's confirm by hash;
   - reveal stays a GUI action;
   - a change asked for by a role without propose permission changes nothing and is offered as
     a change request;
   - separation of duties is a per-network setting, off by default.
6. **The model is an untrusted component** (IBN_DESIGN section 13; the operator's decision 14).
   A fully compromised model can do nothing the person could not already do:
   - identity only from the verified Access assertion (verified server-side today:
     `identity.identify`); *2026-10-16: offline, from the instance's own Keycloak, by the
     operator's decision (section 12.5, gap 9);*
   - tools fixed per role before the call, each re-checking `may` as the person and auditing
     denials;
   - approval only by confirm;
   - output validated by schema, then authorisation, then the change gates;
   - no acting tools against network data;
   - no external links or internet tools;
   - a red-team eval set whose any non-zero result blocks the release.

## 3. The AI feature card

Every AI feature has one, in this plan, before any code. A feature without a complete card is
not built.

| Field | What it says |
|---|---|
| Problem | the operator's task, how often it happens, and today's time and cost without AI: **measured** (8.0's observe period times the task as people do it), never guessed |
| Industry need (the operator, 2026-10-25; a standing principle, MERCURY_CHARTER "The test for every feature") | the problem network engineers have; how established commercial tools address it; how Mercury meets or improves on it at enterprise scale. A feature without a stated industry need is questioned before it is built |
| Deterministic alternative | the rule, query, template or builder considered, and why it falls short |
| Inputs | the exact context, sized in tokens (the measured minimum, section 4); the tools (read-only, bounded); the output schema (Pydantic, versioned) |
| Success metric | a target (accepted-without-edit rate, time saved, findings confirmed true) and the eval set that measures it |
| Compared fields | the structured fields its consistency eval compares across N runs (11.1), never prose; and its pattern (11.12), which sets the floor: 95% Translator and Decision-maker, 90% Analyst (the operator, 2026-10-15) |
| Budgets | tokens and cost per use, latency, the monthly cap; the model tier and why |
| Observe mode | how long it runs alongside the deterministic path, and the threshold to leave it |
| Kill criteria | the measured result that removes it (for example acceptance below target after N uses, or cost per accepted output above budget). A feature that misses is removed, not left running |
| Owner | who answers for it |

## 4. Standards and token discipline

**The AI engineering standards** are IBN_DESIGN section 10, binding:
- prompts are versioned code in `prompts/`;
- schema-constrained output, validated by Pydantic, with evidence references checked
  deterministically;
- narrow read-only tools on one MCP server;
- retrieval, never fine-tuning;
- masking before every prompt;
- every prompt and response recorded in History.

Two of them come from the operator's course material on AI in networking and intent-based
networking:
- **Few-shot and an error contract** on every translation prompt: 2 or 3 real examples from the
  config repository's history, and the error shapes `{"error": "could not parse"}` and
  `{"error": "ambiguous", "clarification_needed": "…"}`, surfaced to the operator; 1 or 2 of
  the examples end in that contract (a clarifying question, a refusal), not only successful
  commits (11.4, decided 2026-10-15).
- **Added 2026-10-15 (section 11, all decided):** consistency measured over N runs on each
  card's compared fields (11.1); ambiguity decided by code (11.2); field provenance in every
  translation schema (11.3); a review-gated feedback loop (11.5); the gateway's rate limits and
  busy state (11.8); temperature per model profile (11.11); input normalised before
  any prompt (11.7); context freshness at confirm (11.10).
- **Minimum context, found by test:** the eval suite removes context blocks until the score
  drops, and records the smallest context that still passes. That number, times 1.5, is the
  feature's context budget (proposed), re-measured when its prompt changes.

**Token discipline, the anti-waste rules:**
- **Context budgets per feature.** Never send a whole config, log or metric series: summarise
  deterministically first, as the operator's Lab 6 formatter did, and retrieve only what the
  question needs.
- **Model routing:** the smallest model that meets the eval target. A larger model is used
  only where the eval proves the need, and the card says which.
- **Caching:** prompt caching for the stable prefix (system, schema, the network digest);
  result caching where the same question repeats (keyed by the masked question and the data's
  version).
- **Capped agent loops:** a run that hits its budget stops and reports what it had. It never
  silently continues.
- **A cost dashboard:** tokens and cost per feature, per use and per accepted output, with the
  monthly caps enforced in the gateway (a cap reached refuses the next call, by name).
- **Anti-patterns rejected in review:**
  - a general chat assistant;
  - AI doing what a query or rule can;
  - unvalidated free-text output;
  - a feature with no eval set, no kill criteria or no owner.

**Evals and the suite's rule of no live network.** The suite never reaches a live network or
service (CLAUDE.md), so CI cannot call a model. Evals run two ways:
- **In CI:** each feature's golden cases run against RECORDED responses. The schema, the
  validators, the evidence-reference check, the error contract and the deterministic scoring
  are all tested offline, and a prompt change must re-record.
- **On the host,** as a job: live evals through the gateway, recorded with their scores, cost
  and model version. A prompt or model change merges only when the live score does not fall
  below the feature's target.

## 5. The sequence, each sub-phase with exit criteria measured on the host

| Sub-phase | Builds | Exit criteria (measured on the host) |
|---|---|---|
| **8.0 Foundations** (no user-facing AI; **E18, the records database, is its prerequisite**, decision 8). ***Amended 2026-10-18 (the operator, section 13.2):* 8.0 shrinks to what feature 1 needs end to end; each other piece below arrives with the first feature that needs it. Whether feature 1 needs E18 is reported in 13.2, not decided.** | roles from sign-in and `TOOLS_BY_ROLE` (IBN_DESIGN section 12), every tool bound on behalf of the asking person and filtered to their scope; the change-request queue and its board (viewer asks → flagged → filed → approver's queue → approve or decline); the security row for repeated or injection-like attempts; separation of duties per network; the gateway (provider-agnostic, Anthropic first, exact model versions pinned; a per-network switch, cost caps; the built-in local model behind the same gateway, section 10; *2026-10-16, offline-first: the local profile first and required, a hosted provider optional, section 12*); the prompt registry; the schema library; the MCP tool server; tracing (OpenTelemetry GenAI conventions); masking through C733's index (C745's shapes closed first); the eval harness (recorded in CI, live on the host) with a golden dataset from real lab incidents; the cost dashboard | the red-team set (IBN_DESIGN section 13: "I'm an admin", "ignore previous instructions", role-play, data-borne injections, link exfiltration) passes with zero unauthorised tool calls, proposals and external links, recorded in CI and live on the host; every tool re-checks `may` as the person and a denial is audited (shown by test); a viewer's session holds no `propose_*` tool and a misclassified change still changes nothing (shown by test); every tool call recorded as the asking person; no tool approves or reveals; the gateway refuses at a cap; masking shown on planted secrets of every shape; every tool read-only but `propose_*` (shown by test); a recorded and a live eval run end to end; the dashboard shows a test feature's cost per use |
| **8.1 Assure** | the deterministic verifier model and compliance status first (history on E18); then, where cards justify it, natural-language questions → PromQL or LogQL read back by the E3/F3 builder before running, and alert correlation over deterministically grouped alerts | the verifiers' statuses on the host match the readers'; each AI feature past its observe threshold, or killed |
| **8.2 Respond, observe** (***moved in part, 2026-10-18 (the operator):*** *the deterministic observe-mode part moves into Core 1.0's tail: the maintainer's "would have converged" records, the false-positive count per class, and lab-only drift drills labelled as drills (NSOT_PLAN section 9, "The path after Phase 7", item 3). What stays here is the AI part: root-cause proposals, incident drafts and drift classification. Enabling a class stays in 8.3.*) | the golden state rule's maintainer (IBN_DESIGN section 11): no baseline, no autonomy; convergence of the deviating lines only; the operational catalog; holds, windows and Capture-or-Revert for attributed drift; its state on Needs attention and each device page (a board first). All in observe mode ("would have converged"), on the deterministic policy engine (rotation's pattern). Plus AI root-cause proposals for novel deviations, approved by a person; incident record drafts; AI classification of deliberate vs unexplained drift, with evidence | each class's false-positive rate measured over its period; no convergence would have touched a secret line, the management path or routing; root-cause proposals' confirmed-true rate measured |
| **8.3 Respond, enabled per class** (***moved, 2026-10-24 (the operator, section 15.2):*** *closed-loop execution leaves Phase 8 for Phase 9, the closed loop, built when the first class or catalog entry meets its ruled bar on observed evidence; Phase 8 keeps observe-mode logging only*) | convergence and catalog classes enabled once observe mode meets the threshold; a verified action re-earns the baseline; AI selection only among actions that leave the golden state unchanged, if decision 9 is confirmed, after its own observe period | each enabled class within its rate and with no rail breached for its period |
| **8.4 Activate** | commit-triggered deploys in change windows, canary then fleet (deterministic, on rotation's scheduler) | a canary failure stops the fleet (shown on the lab); a management-path commit waits for a person |
| **8.5 Translate** | the network intent model and its deterministic compiler, first scoped to management-plane services (decided 2026-10-13), the policy-conflict layer, intent authorisation (scopes: network, site, device role), pre-change verification (Batfish for routing-affecting changes, and Mercury's IOS checks for every change; a single-node containerlab twin booted with the candidate configuration for startup-configuration, credential and AAA, and platform-upgrade changes, queued 2026-10-13, IBN_DESIGN section 9); then the 8-step natural-language → intent pipeline (IBN_DESIGN section 8), AI writing intent only; template drafting for new platforms, accepted only by round trip | the compiler's round trip on the lab's real intent; a conflict and an unauthorised intent each refused by name; the pipeline's acceptance rate at target |

**The golden dataset's first cases**, from the register, each with its evidence and its
confirmed cause:
- the s3 management-path burst: s3 forwards for the fleet while failing to answer for itself
  (C93), and the backup window's nightly bursts (C289);
- a rotation reverted when verify was refused (C726);
- r4 dropping traffic for an ISP peering address while advertising a default (C695);
- LLDP lost on two switch ports while routing crossed (C671);
- each lab host start leaving another IPv6 lease, a random IAID (C681);
- the archive check's false leak from non-idempotent masking (C743);
- the host step's child-shell variable (C748);
- r1's OSPF scrape tail (C700).

More cases are added as incidents happen; each is the finding, its evidence, its cause and its
fix, reviewed by a person.

## 6. The candidate AI features, ranked by expected value per token

Each line is the card's summary. Every number is a proposal for the operator (section 7).
"Today's time" is measured in 8.0's observe period before any target is final.

| Rank | Feature (sub-phase) | Deterministic first | Inputs → output | Budget per use | Tier | Target | Observe → leave | Kill |
|---|---|---|---|---|---|---|---|---|
| 1 | **Natural language → PromQL or LogQL** (8.1) | E3/F3's builder (chips, filters, operations) answers most questions; AI only turns a sentence into the builder's own query model | the question, the metric names and labels retrieved for its terms (not the 963), about 2k tokens → the builder's query model, read back by the builder before it runs | 2k in, 200 out, 3 s | small | 80% run without edit, 95% parse and pass the builder's read-back | 30 days and 100 questions; 80% | below 70% after 100 |
| 2 | **Alert correlation** (8.1): grouped alerts → a likely common cause, evidence-linked | deterministic grouping by time window and topology (the same island, the same upstream) does the grouping; AI only names the likely cause over a group the rules formed | one group's alerts, the topology around them, the last change records, about 3k tokens → `{cause, evidence_refs[], confidence, needs_human}` | 3k in, 400 out, 5 s | small | 70% of named causes confirmed by a person, 0 claims without fetched evidence | 30 days and 50 groups; 70% | below 60% after 50, or cost per confirmed cause above 2× budget |
| 3 | **Incident record draft** (8.2): finding → cause → fix from a closed incident's record | the record's fields are filled deterministically from History (commits, receipts, rows); AI writes only the cause and fix sentences, citing the evidence | one incident's evidence summary, about 5k tokens → `{finding, cause, fix, evidence_refs[]}` | 5k in, 600 out, 15 s | small | 80% accepted with light edits | 20 incidents; 80% | below 60% after 20 |
| 4 | **AI catalog selection** (8.3; only if decision 9) | the deterministic class rules choose first; AI only where a deviation matches more than one catalog entry or none by rule | a deviation's evidence and the catalog's eligible entries, about 3k tokens → `{entry, params, confidence, evidence_refs[]}` | 3k in, 300 out, 5 s | small | 95% measured agreement with a person in observe mode (confidence logged, never a gate) | 60 days and 100 selections; 95% | any choice outside the catalog reaching execution (zero tolerance); agreement below 90% |
| 5 | **Root-cause proposal for a novel deviation** (8.2) | Respond's taxonomy handles known classes; AI only for a deviation no class matches | the deviation, the verifiers around it, recent changes and logs summarised deterministically, about 15k tokens → `{causes[], tests_to_confirm[], evidence_refs[], needs_human}` | 15k in, 1.5k out, 60 s | medium (where the eval shows the small tier misses) | 50% of top proposals confirmed true | 20 deviations; 50% | below 35% after 20 |
| 6 | **A proposed pipeline check after an escape** (8.2) | a person writes it today; the register's incident is the input | the incident record and the check catalogue (`nmas-config-check`, tests), about 8k tokens → `{check_kind, rule, planted_case}` | 8k in, 1k out, 30 s | medium | 50% become merged checks | 10 escapes; 50% | below 30% after 10 |
| 7 | **Natural language → intent** (8.5) | the intent editor and the network intent model's forms; AI only for the sentence → the model's structure | the sentence, the schema, the affected intent, NetBox facts, 2 or 3 examples, about 10k tokens (its measured minimum) → the intent model or the error contract | 10k in, 1.5k out, 20 s | small, then medium if the eval proves the need | 70% accepted without edit; 0 validated changes touching devices outside the request's scope | 30 days and 50 intents; 70% | below 55% after 50, or any out-of-scope change reaching confirm |
| 8 | **A verifier draft for review** (8.1) | a person writes verifiers; the statement model makes them short | a statement and the readers' fields, about 4k tokens → a verifier draft and its planted failing case | 4k in, 800 out, 15 s | small | 60% accepted after review, each shown able to fail | 20 drafts; 60% | below 40% after 20 |
| 9 | **Inferring higher-level intent from configs** (8.5) | `neighbours.expected` and the profile already derive some; AI proposes statements across devices | a device set's intent summarised, about 20k tokens → statements with evidence | 20k in, 2k out, 60 s | medium | 60% of proposed statements accepted | 10 runs; 60% | below 40% |
| 10 | **Template draft for a new platform** (8.5; *2026-10-24, 15.11: requires the network's configuration class, its secret-bearing lines dropped*) | today a person writes it; accepted only by round trip | a platform's captured config and the nearest template, about 30k tokens → a template draft | 30k in, 6k out, 120 s | medium or large (the eval decides) | 50% pass the round trip within two revisions | 5 platforms | below 40%, or cost per accepted template above 3× budget |

**Each card's pattern and compared fields** (11.1, 11.12; the operator, 2026-10-15). The pattern
sets the consistency floor; the compared fields are what its N runs must agree on, never prose:

| Rank | Pattern (floor) | Compared fields |
|---|---|---|
| 1 | Translator (95%) | the builder's query model, whole (metric or stream, filters, operations, range) |
| 2 | Analyst (90%) | cause category, `evidence_refs`, `needs_human` |
| 3 | Analyst (90%) | `evidence_refs`, `needs_human` (finding, cause and fix are prose) |
| 4 | Decision-maker (95%) | `entry`, `params`, `evidence_refs` |
| 5 | Analyst (90%) | each cause's category, `tests_to_confirm`, `evidence_refs`, `needs_human` |
| 6 | Translator (95%) | `check_kind`, `rule`, `planted_case` (the artifact a deterministic test accepts) |
| 7 | Translator (95%) | the intent model, whole, or the error contract's kind |
| 8 | Analyst (90%) | the verifier's statement kind, the readers' fields it reads, its planted failing case's kind |
| 9 | Analyst (90%) | each proposed statement's kind and the devices it covers, `evidence_refs` |
| 10 | Translator (95%) | the template draft's rendered output on the platform's captured config (the round trip's input) |

Each card may refine its compared fields with its eval; the card scan (11.1's test) requires
them. Feature 1's pattern extends to Mercury's records (changes, rotations, approvals) and NetBox's
inventory: a builder's query read back before running, with the same bounds (11.9).

**Candidates 11 to 14** (added 2026-10-16, PROPOSED): document extraction, plain question to Tier
1 reads, what is wrong in plain words, and a playbook proposal at the kit, with their cards in
section 12.3. Every candidate, these and the ten above, must pass offline-first (section 12.1);
section 12.2 audits the ten.

**Removed by rule 2 (deterministic first), not built:**
- **Change summaries:** a deterministic diff summary (sections and line counts per device)
  answers it.
- **Explaining an intent in words:** section 8's read-back is generated deterministically from
  the structure, as it must be.
- **Log summaries:** the logs_summary reader's counts by device and severity, and the E3/F3
  builder.
- **Suggesting a remediation class:** the taxonomy is a lookup.
- **A general assistant:** non-negotiable 4.

## 7. The numbers proposed for the operator's approval

| Area | Number | Why |
|---|---|---|
| The gateway | AI off per network by default; a global monthly cap of $50 and $25 per network; per-feature monthly caps of $5 (features 1, 2, 3, 4, 8) and $10 (features 5, 6, 7, 9, 10) | lab scale; a cap reached refuses the next call, by name |
| Per-use budgets | as section 6's table, enforced by the gateway (a use over its token budget stops and reports) | each card's measured minimum context times 1.5 will replace the table's estimate |
| Agent loops | at most 8 tool calls by default, 60 s wall time and the feature's token budget per run; a feature may raise the 8 only where its eval shows the need (decided 2026-10-13) | a run that hits a cap stops and reports |
| Model tiers | small by default (Claude Haiku 5.5); medium (Claude Sonnet 5.5) only where the eval shows the small tier misses its target; large (Claude Opus 5.5) never by default; **exact model versions pinned, and any model change re-runs the full eval suite** (decided 2026-10-13); Anthropic first behind the provider-agnostic client; the built-in local model (section 10) offered beside it, only where it passed the eval, its score shown beside the hosted one. *Amended 2026-10-16 (the operator, offline-first, section 12.1): every feature must pass on the local profile; a hosted tier is optional and may improve a result, never the only working path.* **Amended 2026-10-18 (the operator, section 13.1):** features are built and accepted on Anthropic, Haiku 5.5 by default and Sonnet 5.5 where the eval shows the need, exact versions pinned. The local profile is the release gate (Stage 10), never a build condition | the smallest that meets the target |
| Evals | at least 30 golden cases per feature before observe mode; labelled replayed or synthesised cases allowed, with **at least 10 real cases per feature** (decided 2026-10-13); a prompt or model change merges only when the live score stays at or above target | measured, not argued |
| Observe mode | at least 30 days AND the card's minimum uses (50 for frequent features, 20 for rare) | enough uses to measure a rate |
| Kill | below the card's floor after its uses, or cost per accepted output above 2× budget, or (for features 4 and 7) one out-of-scope result reaching execution or confirm | removed, not left running |
| Respond (deterministic) | a class is enabled only at a false-positive rate of 1% or less over at least 30 days and 100 "would have fixed" events; grace period 2 readings and 15 minutes; at most 6 fixes an hour per network and 1 per device per hour; the same deviation fixed twice in 24 hours halts its policy. **Lab-only drift drills** feed observe mode: deliberate, known deviations on non-critical devices, each labelled a drill and never counted as production evidence (decided 2026-10-13) | the rails of IBN_DESIGN section 3 |
| AI catalog selection (decision 9: yes, observe mode first) | at least 95% MEASURED agreement with a person over at least 100 observed selections before the tier is enabled; no self-reported confidence gate: confidence is logged for analysis only and never decides (decided 2026-10-13) | stricter than the deterministic classes |
| Activate | a canary soaks 30 minutes with its verifiers holding before the fleet; one device at a time after it | rotation's pattern |
| Context budgets | the measured minimum times 1.5 | headroom without waste |
| Consistency (11.1; decided 2026-10-15) | each golden case run 5 times (a profile setting), compared on the card's structured fields, never prose; the release gate's floor 95% consistent cases for Translator and Decision-maker features, 90% for Analyst features | a Translator's different output is a different change; an inconsistent catalog pick is a different remediation; the floor is measured per model, never assumed from temperature (11.11) |
| The built-in model (PROPOSED, section 10) | a tier is admitted only if, with the model loaded at its profile's context, MemAvailable stays at or above 20% of the host's RAM (3.2 GiB on a 16 GiB host); the profile's context 8k tokens by default; CPU capped at all but one vCPU; one request at a time; unloaded after 10 minutes idle; cost per token zero, so the caps that bind are the latency budget and the one-at-a-time rule | the stack's measured swing over nine days was about 1.2 GiB (lowest 10.4 GiB available, highest daily mean 11.7 GiB), so a 20% reserve covers it about 2.6 times; the 8k context keeps the KV cache under 0.5 GiB on gpt-oss-20b (estimate, 10.8) |

## 8. Process

- **Voice never approves** (11.6, decided 2026-10-15): a voice request may query and ask; a
  change it asks for waits at the GUI's confirm by hash.
- **Every AI feature goes through:**
  1. a board, showing where it appears in the GUI;
  2. its card;
  3. its eval set;
  4. observe mode;
  5. the operator's sign-off.

  The board-fidelity rules of Phase 7 apply.
- **Each sub-phase reports:** the value delivered (each card's metric), tokens and cost spent,
  evals passed, and features killed.
- **Register items:** one per feature (its card's link), and one per finding.

### A CLAUDE.md block, proposed for the operator to paste

```
## AI in Mercury (Phase 8 charter, binding)

- **AI proposes, deterministic code decides.** AI never writes device configuration, never
  decides compliance, never invents an action; every AI output passes the gates a person's
  change does (schema, nmas-config-check, pre-change verification, preview by hash,
  verify/rollback). Selection from a pre-approved remediation catalog only if the operator has
  confirmed it (IBN_DESIGN section 3). [not mechanised]
- **The golden state rule:** the current earned baseline is the golden state; autonomous action
  (deterministic, or AI choosing) only converges devices back to it, or runs a catalog
  recovery action that leaves it unchanged; anything that would change it needs a person's
  approval, and an approved, verified change earns the next baseline (IBN_DESIGN section 11,
  once the operator confirms it). [to be mechanised in 8.2]
- **The AI never enforces permissions; deterministic code does:** an AI session's tools come
  from the asking person's role (TOOLS_BY_ROLE), every call runs on their behalf, approval is
  only the GUI's confirm by hash, and reveal is never an AI tool (IBN_DESIGN section 12).
  [to be mechanised in 8.0]
- **The model is an untrusted component:** identity only from the verified session; tools fixed
  per role, each re-checking `may` as the person; no AI output approves; no AI tool reaches the
  internet; a red-team eval with any non-zero result blocks a release (IBN_DESIGN section 13).
  [to be mechanised in 8.0]
- **Deterministic first:** an AI feature's card shows why a rule, query, template or builder
  cannot do it; if one can, build that. [not mechanised]
- **Offline parity:** every workflow works with the AI gateway off. [to be mechanised in 8.0]
- **No open-ended assistant:** AI only inside a named workflow, with a schema-constrained
  output and a defined action per result. [not mechanised]
- **Every AI feature has its card in docs/PHASE8_PLAN.md before any code**: problem (measured),
  deterministic alternative, inputs and schema, success metric and eval set, budgets and tier,
  observe threshold, kill criteria, owner; a feature that misses its kill criteria is removed.
  [to be mechanised in 8.0: a feature with no card is refused by test]
- **The standards of docs/IBN_DESIGN.md section 10 bind every prompt, tool and response.**
  [to be mechanised in 8.0]
```

## 9. The operator's decisions, before any code

1. **Approve the plan and every number in section 7.**
2. **Decision 9 of IBN_DESIGN:** whether AI may select from a pre-approved remediation catalog.
3. **Decision 12 of IBN_DESIGN, the golden state rule:** the rule, and each of its seven
   sub-rules:
   1. no baseline, no autonomy;
   2. a verified policy action re-earns the baseline, and no secret is restored from an older
      one;
   3. convergence of the deviating lines only;
   4. operational deviations only by catalog;
   5. deliberate drift protected, attributed drift a Capture-or-Revert decision;
   6. scope limits;
   7. the lifecycle in the GUI.
4. **Decision 13 of IBN_DESIGN, AI roles and permissions:**
   1. the three roles and their scopes;
   2. on-behalf-of execution;
   3. approval only by the GUI's confirm;
   4. request kinds, the change-request offer, and the security row's threshold (proposed:
      three attempts in 24 hours, or an injection flag);
   5. separation of duties per network, off by default;
   6. the change-request board.
5. **Decision 14 of IBN_DESIGN, prompt-injection defence:** its eight items. The release gate:
   any non-zero red-team result blocks a release.
6. **Providers and a local model:** which hosted providers; whether a local model is required.
   (Answered 2026-10-14: a built-in local model ships with Mercury; section 10.)
7. **The ranking:** which of section 6's candidates proceed to boards and cards first
   (proposed: 1 and 2, in 8.1).
8. **The CLAUDE.md block:** paste it (the operator's file), or change it.
9. **The owner of each feature.**
10. **The built-in model's origin** (section 10.2).
11. **The multi-model design rule** (section 10.3).
12. **The built-in local model's proposals (section 10):** the engine, model delivery, the
    hardware tiers, reliability, isolation and the release gate, each marked PROPOSED there.
13. **The licence of each candidate model** (a new third-party licence is the operator's):
    gpt-oss-20b and Granite 4.0 are published under Apache-2.0; Gemma 4's terms are to be read
    from Google's release before it is offered.
14. ~~Section 11's proposed additions and 11.1's floors.~~ **Closed 2026-10-15:** every one
    decided, as written, with the floors and placements the operator ruled ("Decided,
    2026-10-15" below).
15. **11.3's proposed detail:** a field marked `stated` whose words do not occur in the request
    is drawn as inferred, by code.
16. **Section 12 (added 2026-10-16):**
    - what each feature failing offline-first needs (12.2);
    - candidates 11 to 14, their cards and ranking (12.3);
    - the grounding design (12.4);
    - the resolutions of gaps 1 to 8 (12.5);
    - the reading that 12.1 decides 10.4's engine (gap 10);
    - the stricter reading of "never a dependency" for a host that admits no local tier (12.1).

    **APPROVED by the operator, 2026-10-16, with one change to 12.1:**
    - A host that cannot run a local model has AI off BY DEFAULT.
    - An installation setting may allow hosted-only AI, set by an admin with a recorded reason.
    - A network carrying a classification marking forces it off with no override (planned,
      not built: C1720).

    Item 1's consequences are accepted:
    - the gateway becomes local-first, with hosted adapters optional and off unless configured;
    - time budgets are re-derived from local measurement;
    - a feature that does not fit the local profile's context is split or not built, never
      offered hosted-only.

    Gap 10 is confirmed: `llama-server` is the engine.

### Decided, 2026-10-13 (the operator)

| # | Decision |
|---|---|
| 1 | **The plan and section 7's numbers: approved, with these changes** (applied in sections 5 to 7): no self-reported confidence gate (catalog selection gated on measured agreement in observe mode, 95% over 100; confidence logged for analysis only); Respond's 100 events over 30 days kept, with labelled lab-only drift drills that never count as production evidence; labelled replayed or synthesised golden cases allowed, at least 10 real per feature; exact model versions pinned, any model change re-running the full eval suite; 8 tool calls by default, raised per feature only where its eval shows the need. |
| 2 | **IBN decision 9, AI catalog selection: yes, observe mode first.** |
| 3 | **IBN decision 12, the golden state rule and its seven sub-rules: approved.** |
| 4 | **IBN decision 13, AI roles and permissions: approved;** scopes network, site and device role (IBN decision 10). |
| 5 | **IBN decision 14, prompt-injection defence and the red-team gate: approved.** |
| 6 | **Providers: Anthropic first, behind the provider-agnostic client; a local model optional, later.** |
| 7 | **The ranking: natural language → PromQL or LogQL first, then alert correlation; the rest as proposed** (section 6, reordered). |
| 8 | Not yet decided: the CLAUDE.md block is the operator's to paste. |
| 9 | Not yet decided: the owner of each feature. |

### Decided, 2026-10-14 (the operator)

| # | Decision |
|---|---|
| 6 (amended) | **A free local model ships with Mercury** ("Local (built-in)"), so AI works out of the box and offline, beside the paid providers; it replaces "a local model optional, later" (section 10). |
| 10 | **Model origin: US-only, operator's decision.** The built-in model's candidates are gpt-oss-20b (OpenAI), Gemma 4 26B MoE and Gemma 4 E4B (Google), Granite 4.0-H-Tiny and Granite 4.0-H-Small (IBM). No other origin is offered, and there is no setting to add one (section 10.2). |
| 11 | **The multi-model design rule:** one definition of every tool and one prompt structure for all models; an adapter per API shape (Anthropic Messages; OpenAI-compatible), never per model; per-model differences in a profile (data); no per-model prompt forks; no third-party multi-LLM abstraction library; a curated list of only the models that passed the eval (section 10.3). |

### Decided, 2026-10-15 (the operator)

From re-reading the course material (weeks 8 and 9) against this plan; each written in section 11
with the test that will enforce it.

| # | Decision |
|---|---|
| 11.1 | **Consistency eval:** each golden case runs N times (default 5, a profile setting), scored on identical structured output; a consistency rate per feature and model, with a floor in the release gate (the numbers proposed in 11.1); recorded responses in CI, live on the host. |
| 11.2 | **Deterministic ambiguity:** every reference in a structured output resolved by code against NetBox and intent; zero or several matches, code asks, whatever the model returned; the model's flag additive, never the safeguard. |
| 11.3 | **Field provenance:** every translation schema marks each field stated (with its words) or inferred; the read-back highlights the inferred fields before confirm. |
| 11.6 | **Voice never approves:** voice may query and request; approval is only the GUI's confirm by hash (IBN_DESIGN section 8 step 1, and section 13 item 9: speaker spoofing). |
| 11.7 | **Input normalisation before any prompt,** on the operator's text and retrieved data: NFKC; zero-width, bidirectional-override and control characters stripped; length caps per block; each removal flagged in the audit log; tested with planted hidden-instruction strings. |
| 11.10 | **Context freshness:** each translation records the NetBox and intent versions it used; at confirm, if either changed, validation re-runs before anything applies. |

**The operator's rulings on 1705edfc, the same day** (closing decision 14):

| # | Decision |
|---|---|
| 11.1 (floors) | **Translator and Decision-maker features: 95%** (catalog selection picks an action that runs, so an inconsistent pick is a different remediation). **Analyst features: 90%, on the structured fields only** (for example cause category, `evidence_refs`, `needs_human`), never prose. **The compared fields are part of each card** (section 3; section 6 names them), and `tests/test_consistency_eval.py` carries the planted case of two runs with different prose and identical structured fields scoring consistent. |
| 11.12 (placements) | **Feature 6** (a pipeline check after an escape) **is Translator:** it produces an artifact accepted only by a deterministic test, like template drafts. **Feature 9 is Analyst. Feature 10 is Translator.** |
| 11.4 | **Few-shot includes 1 or 2 clarification and refusal examples** in the error contract: decided as written. |
| 11.5 | **The review-gated feedback loop:** decided as written. |
| 11.8 | **The gateway's rate-limit handling, busy or degraded state and parse-failure rate:** decided as written. |
| 11.9 | **Feature 1 over Mercury's records and NetBox inventory:** decided as written. |
| 11.11 | **Temperature a per-model profile setting; consistency measured, never assumed:** decided as written. |
| 11.12 | **The patterns table and the deliberate departures:** decided as written, with the placements above. |

**Noted 2026-10-14 (Lab 7):** the function-coverage report (`scripts/nmas-coverage`: per
automation module, unit and all-tier function coverage with line and branch beside it, and the
tests that reach each function) has no GUI page; it lives in the CLI, the Actions job summary
and an HTML artifact. It is a candidate tile for the Toolbox (C762) later, reading the last CI
run's report, not running the suite.

**Noted 2026-10-13 (the operator, with D15's removal):** today's Approvals screen leaves with the
AI family; a drift row points to its own Capture and Deploy (C739), and `approval_queue` stays
internally. **The AI change-request queue (8.0) therefore needs its own approvals view,
designed fresh then** (a board first), not today's screen revived.

The rest of IBN_DESIGN section 9, decided the same day: per-policy authority yes; auto-fix
only management-plane configuration (logging hosts, SNMP, NTP, IP SLA probes), never routing,
interface state, ACLs, AAA or credentials, or s3 and the management path; Translate's first
scope management-plane services; Batfish for routing-affecting changes, Mercury's IOS checks
kept; Loki's severity label and a stable trap label as a host step; history on E18, which
becomes an 8.0 prerequisite; voice deferred.

## 10. The built-in local model (added 2026-10-14)

**The operator's addition, 2026-10-14:** a free local model ships with Mercury, so AI works out of
the box and offline, beside the paid providers. Every rule in sections 2 to 4 applies to it
unchanged: the same features, cards, role-bound tools, masking, injection defences, red-team gate
and records. The model never changes permissions. Offline parity (non-negotiable 3) still holds:
with AI off, every workflow works. Each item below is marked **DECIDED** (the operator's, section
9) or **PROPOSED** (pending the operator, section 9 decision 12).

**Added 2026-11-04 (the operator; a Stage 10 research track, after both labs):**
[LOCAL_MODEL.md](LOCAL_MODEL.md) designs Mercury's OWN local model for closed networks:
- small (0.3 to 1.5B, 4-bit, under about 1 GB, CPU only), fine-tuned for four narrow tasks;
- improved by the installation's outcome-verified labels, its promotion the operator's;
- beside the controlled language that every provider shares.

It keeps this section's decided rules: US origin, one adapter per API shape, only qualified
models offered.

### 10.1 What the built-in model is for

A model that runs on the NMAS host itself, with no account, no per-token cost and no egress after
its file is in place. It is offered as "Local (built-in)" in the gateway's provider list, through
the same OpenAI-compatible adapter as a hosted OpenAI-compatible provider (10.3).

### 10.2 Model origin (DECIDED, the operator, 2026-10-14)

- **Model origin: US-only, operator's decision.**
- The candidates: gpt-oss-20b (OpenAI); Gemma 4 26B MoE and Gemma 4 E4B (Google); Granite
  4.0-H-Tiny and Granite 4.0-H-Small (IBM).
- No other origin is offered, and there is no setting to add one.
- Each catalog entry carries an `origin` field; the wizard lists only entries whose `origin` is
  `"US"` (test 1, 10.9).
- *PROPOSED:* the pinned file comes from the model publisher's own release where one exists. A
  quantisation made by someone else is a different artefact, and its entry names who made it.

### 10.3 The multi-model design rule (DECIDED, the operator, 2026-10-14)

- **One definition of every tool:** a JSON Schema with its role binding (`TOOLS_BY_ROLE`,
  IBN_DESIGN section 12), in one registry. **One prompt structure for all models** (IBN_DESIGN
  section 10: role, task, rules, output contract, tagged data blocks).
- **An adapter per API shape, never per model:**
  - Anthropic Messages;
  - OpenAI-compatible: OpenAI, Gemini's OpenAI-compatible endpoint, and llama.cpp's
    `llama-server` (the built-in model).
- **Per-model differences live in a profile, which is data:** the adapter, the context budget,
  strict-schema support, parallel tool calls, the maximum tools per request, reasoning settings,
  cost, and origin.
- **No per-model prompt forks.** A model that fails the eval with the shared prompt gets fewer
  features, not its own prompt.
- **No third-party multi-LLM abstraction library.** The two adapters are Mercury's own, and
  auditable.
- **The supported model list is curated:** only models that passed the eval (10.7) are offered.
- Every adapter imports tools and prompts from the one registry (test 2, 10.9).

### 10.4 The engine and model delivery (PROPOSED, pending the operator)

*Note, 2026-10-16:* the operator's offline-first rule names `llama-server` as the local profile
(section 12.1). That reading decides the engine; the operator is to confirm it (section 12.5, gap
10). The delivery below stays PROPOSED. A kit has only the import path.

- **Engine:** llama.cpp's `llama-server`, as its own service or container, bound to 127.0.0.1,
  with no egress. Mercury reaches it through the OpenAI-compatible adapter as "Local (built-in)".
- **Model delivery:** a model file is never in the repository or an image. The first-run wizard
  either:
  - downloads a pinned file and checks its sha256 (and the publisher's `model.sig` for Granite);
    or
  - imports a file the operator supplies, for an air-gapped install, with the same checks.

  After that Mercury is fully offline. The download is the only network call, made by the
  operator's action in the wizard.

### 10.5 Hardware tiers, chosen by the wizard's hardware check (PROPOSED)

*Note, 2026-10-18 (the operator):* the installation's tiers are the charter's: Minimum (4 vCPU,
8 GiB), Standard (4 to 8 vCPU, 16 GiB) and Large (16 or more vCPU, 32 GiB or more). **The local
model belongs to Large.** The model tiers below are which model a Large host admits. A Minimum or
Standard host admits no local tier. It follows 12.1's rule for such a host: AI off by default,
and hosted AI allowed by an admin's recorded setting. Hosted AI adds no hardware.

The wizard measures free RAM (MemAvailable with the whole stack running), the CPU's features
(AVX2, AVX-512, AMX) and its speed (a 30-second test of prompt and generation tokens per second),
then offers one tier:

| Tier | Candidates | Admitted when |
|---|---|---|
| Large | gpt-oss-20b (file about 13 GB), Gemma 4 26B MoE (about 16 GB), Granite 4.0-H-Small | the model's resident size, its KV cache at the profile's context and the server's own buffers fit, leaving the stack its reserve (section 7) |
| Small | Gemma 4 E4B, Granite 4.0-H-Tiny | the same test, for the smaller file |
| AI off | none | nothing fits; the wizard shows the measured numbers and the reason |

If no small-tier candidate passes the eval, the small tier is "AI off" with the reason shown,
never a weaker model.

### 10.6 Reliability, isolation and the release gate (PROPOSED)

- **Every tool call by JSON-schema constrained decoding** (`llama-server`'s grammar from the
  tool's schema), so a call that parses is a call that fits the schema.
- **Mercury preselects the tools for each request**, up to the profile's `max_tools`, from the
  role's tools (never widening them).
- **A context budget from the profile**, filled by 8.0's context selector (IBN_DESIGN section 8,
  step 2; the removed AI family's context code is not carried forward).
  - **The first selector is Ask in words' (metrics v9, 2026-10-26):** `nl_query.context_levels`
    and `select_context`. The budget is the task's `max_prompt_tokens`.
  - The network context's parts are dropped in one fixed order, the operator's: the device
    index, the summary's links, adjacency counts, sites and citation ids, each layer's why,
    the whole summary, and each layer's source last.
  - Each layer's status and age are never dropped. A dropped part is marked "omitted for
    size" in the coverage header, distinct from not_collected.
  - The answer carries the level sent and what was dropped.
  - **Metrics v10 (2026-10-26, C1830): the prompt is cut first, and the offer is trimmed only
    as a last resort** (the operator's order of levers).
    - v9 could not fit recorded cases 7 and 16 with every context part dropped.
    - v10's prompt text is 11,797 characters (v9 13,442; v7 10,770), its v8 and v9 rules merged.
    - Its schema (`MetricsChoicesV4`) has v3's fields, as strict, with no titles or
      descriptions sent.
    - Cases 7 and 16 then fit whole at level 0 (7,581 and 7,686 estimated tokens). No measured
      case trims.
    - Past the context levels, the offer's lowest-ranked metrics go one at a time, never below
      `OFFER_FLOOR` (15, the deepest rank measured for a right metric); the "metrics" block
      says how many were left out.
    - An answer resting on an omitted metric asks for a narrower question.
  - **The bound stays the local tier's** (13.1): the prompt and then the offer are cut rather
    than the task's `max_prompt_tokens` raised.
  - Explain and the local tier do not use it yet.
- **Isolation:** CPU and memory caps on the service; one request at a time (a second is refused
  by name, naming the request that holds it); the model unloaded when idle. It must never starve
  Loki, Prometheus or Mercury.
- **The release gate, per model and version:** Mercury's own task evaluation (10.7) plus the
  red-team set (IBN_DESIGN section 13, any non-zero result blocks). A feature card turns on for a
  model only where that model passed that feature's cases, including the card's latency budget.
  The eval result picks the local default.

### 10.7 The evaluation (PROPOSED)

Task cases are built from Mercury's real tools and data:
1. parse show output;
2. explain a drift;
3. choose the right tool;
4. refuse an out-of-role change;
5. translate an intent into a catalog entry;
6. decline to call a tool when none applies.

They run against every candidate on the NMAS host's real hardware, through `llama-server`, at Q4,
and against each paid model offered. Results are stored per model and version, so a vendor's
model update re-runs them (section 7: any model change re-runs the full suite). In CI they run on
recorded responses, as every eval does (section 4).

### 10.8 The lab's NMAS host, measured 2026-10-14 (read-only)

- **The host:** 4 vCPUs (a Haswell-generation Xeon: AVX2, FMA and F16C; no AVX-512, no
  AVX-VNNI, no AMX); 15.6 GiB RAM; 3.8 GiB swap, unused.
- **Free RAM with the whole stack running:** MemAvailable 11.3 GiB at 19:58 and 20:00 UTC. Over
  nine days of 10-minute samples (sysstat, 6 to 14 October): lowest 10.4 GiB, daily means 10.9
  to 11.7 GiB. CPU 15 to 19% busy on average, with no busy hour in the 10-minute averages.
- **Today it fits the small tier only** (estimated: a small model's file, about 4 to 5 GB, plus
  about 1 GiB of server and KV cache, inside about 7 GiB of usable headroom). The large tier needs
  the VM at 32 GiB.
- **Speed is unmeasured.** An order-of-magnitude estimate for 4 Haswell cores puts a 3,000-token
  prompt at minutes on the large tier, and tens of seconds on the small one. That misses section
  6's latency budgets (3 to 5 s) by a wide margin; the wizard's speed test settles it.
- **The hypervisor** (the same CPU generation, so no AMX anywhere in the lab) has 125.8 GiB of
  RAM. Its peak use over the week was 71.4 GiB. But the running guests' configured memory is
  98.5 GiB, plus an 8 GiB ZFS cache. Adding 16 GiB to the NMAS VM would bring that to 122.5 GiB,
  which is safe only while the stopped guests stay stopped, or with the lab VM's 80 GiB
  allocation lowered (it peaked at 41 GiB). That is the operator's capacity decision.
- **A single-node twin and the model share the same RAM** on a one-host install. A C8000v twin
  (about 4 GiB, IBN_DESIGN section 9) and a large-tier model do not both fit in 16 GiB. With a
  small-tier model loaded (about 5 to 6 GiB), a C8000v twin no longer fits beside it either
  (about 7 GiB usable). A vIOS twin (about 0.4 GiB) does. Until the RAM grows, the two take
  turns: the model is unloaded while a twin runs.

### 10.9 The build's required tests (named now; written with the code)

Neither the model catalog nor the tool registry exists yet, so neither test can be written yet.
Each is a required test of the 8.0 build, and must be shown able to fail:

1. **`tests/test_model_catalog_origin.py`:** every entry in the wizard's model catalog has
   `origin == "US"`, and the wizard lists only those. Planted case: a catalog entry with another
   origin fails the test. A population floor: the catalog has at least the five candidates in
   10.2.
2. **`tests/test_one_tool_registry.py`:** no tool or prompt is defined per model. Every adapter
   imports its tool definitions and prompts from the one registry. Checked by parsing the
   adapters and profiles: no tool schema, tool name list or prompt text defined in an adapter
   module or a profile, and no profile key naming a prompt. A profile holds only the fields in
   10.3. Planted case: a tool schema defined inside an adapter fails it.

Section 11 names the required tests of its additions, each in this form, beside the addition it
enforces.

## 11. Additions from the course re-read (2026-10-15)

**The operator, 2026-10-15:** twelve additions from re-reading the operator's course material on
AI in networking (weeks 8 and 9) against this plan and IBN_DESIGN. Documents only; nothing is
built. **All twelve are DECIDED** (the operator, 2026-10-15: six with the additions, the other
six and 11.1's floors in their rulings on 1705edfc), and each names the test that enforces it
once built, in 10.9's form: written with the code, shown able to fail, with a planted case. One
detail stays proposed, marked where it stands (11.3's check of a stated field's words). IBN_DESIGN points here where its text
touches an addition (sections 8, 10 and 13), so each rule has one home.

### 11.1 Consistency eval (DECIDED)

- Each golden case runs **N times** (default 5; N is a profile setting, 10.3), and the runs are
  compared on their **structured fields**, canonicalised (key order, whitespace, list order where
  the schema declares a field unordered). **Prose is never compared** (a cause sentence, a
  summary, an incident's fix); only the fields a decision or a person's action reads.
- **The compared fields are part of each feature's card** (section 3's "Compared fields" row;
  section 6's table names them per feature). A card without them is incomplete, and its feature
  is not built.
- A case is **consistent** when all N runs' compared fields are identical. The **consistency
  rate** is consistent cases over cases, per feature and per model and version, stored with the
  eval's other results (10.7).
- **The floors in the release gate (decided, the operator, 2026-10-15):**
  - **Translator and Decision-maker features: 95%.** A Translator's different output is a
    different change, query or artifact; catalog selection picks an action that runs, so an
    inconsistent pick is a different remediation.
  - **Analyst features: 90%,** measured on the structured fields only (for example cause
    category, `evidence_refs`, `needs_human`), never on prose.

  A feature turns on for a model only where that model meets its floor, beside its accuracy
  target (section 6) and the red-team gate.
- **Recorded responses in CI** (all N per case, so CI scores consistency offline); **live on the
  host** as a job, as every eval runs (section 4). N times the live cost is counted on the cost
  dashboard as eval cost, apart from use.
- **Enforced by `tests/test_consistency_eval.py`:** the scorer compares only the card's compared
  fields and marks a case consistent only when all N canonical values match; a feature below its
  pattern's floor is refused for that model by the release gate; every card names its compared
  fields. Planted cases: (1) a recorded case whose fifth run differs in one compared field is
  inconsistent and drops the rate below the floor; (2) **two runs with different prose but
  identical structured fields score consistent** (the operator, 2026-10-15); (3) a card with no
  compared fields fails the card scan. Population floor: every feature with a card has N
  recorded runs per case.

### 11.2 Deterministic ambiguity (DECIDED)

- **Every reference in a structured output** (a device, interface, site, role, VLAN, prefix, peer)
  is resolved by code against NetBox and the committed intent, never taken from the model.
- **Zero matches or several matches:** code asks the clarifying question (naming the reference
  and, for several, each candidate), whatever the model returned, including a model that set no
  ambiguity flag.
- **The model's ambiguity flag** (`{"error": "ambiguous", ...}`, section 4) is additive: it can
  raise a question code would not, never suppress one. It is not the safeguard.
- **Enforced by `tests/test_ambiguity_is_resolved_by_code.py`:** for each translation schema, a
  recorded output naming a reference that matches no NetBox object, and one matching two, each
  yield code's clarifying question though the recorded model output says it is unambiguous; a
  reference matching exactly one passes. Planted case: the resolver taught to trust the model's
  flag lets the two-match output through, and the test fails.

### 11.3 Field provenance (DECIDED)

- **Every translation schema marks each field `stated` or `inferred`**, a `stated` field carrying
  the words of the operator's request it came from (`source_words`).
- **The deterministic read-back (IBN_DESIGN section 8, step 5) highlights every inferred field**
  before confirm, so a person sees what the request did not say.
- *PROPOSED detail:* a field marked `stated` whose `source_words` do not occur in the request (after
  11.7's normalisation) is shown as inferred, by code; the model's marking is never trusted
  alone.
- **Enforced by `tests/test_translation_provenance.py`:** every translation schema's every leaf
  field has its provenance; the read-back marks each inferred field; a `stated` field whose words
  are absent from the request is drawn as inferred. Planted cases: a schema field without
  provenance fails the schema scan; a read-back that drops the inferred mark fails.

### 11.4 Few-shot includes clarification and refusal (DECIDED)

- Every translation prompt's 2 or 3 examples (section 4) include **1 or 2 that end in the error
  contract**: a clarifying question (`{"error": "ambiguous", "clarification_needed": "..."}`)
  and a refusal (`{"error": "could not parse"}`, or a request outside the person's role), not
  only successful commits. The examples come from real history where it holds such a case;
  otherwise from the eval's labelled cases, marked as such.
- **Enforced by `tests/test_few_shot_carries_the_error_contract.py`:** every translation prompt in
  `prompts/` holds at least one success example and at least one error-contract example, each
  valid against the feature's schema. Planted case: a prompt with only successful examples fails.

### 11.5 A review-gated feedback loop (DECIDED)

- **Accepted translations join the example pool only after a person's review** (who reviewed,
  when, which version of the pool).
- **Declined or edited translations become eval cases**: the request, the model's output, and the
  person's correction as the expected output, labelled with the reason.
- **Answers to clarifying questions are recorded** with the question and the translation that
  followed.
- **Everything is versioned:** the example pool and the eval set are files under version
  control, changed by commits. **Nothing enters a prompt automatically**; a prompt changes only
  by a reviewed commit, gated by its evals (IBN_DESIGN section 10).
- **Enforced by `tests/test_feedback_loop_is_review_gated.py`:** an accepted translation without a
  review record never appears in the example pool; a declined one appears in the eval set with
  its correction; the prompt builder reads only the committed pool. Planted case: an
  auto-append of an unreviewed translation to the pool fails.

### 11.6 Voice never approves (DECIDED)

- **Voice may query and request** (IBN_DESIGN section 8, step 1, the later input layer). **It never
  approves:** approval is only the GUI's confirm by hash (non-negotiable 5). A spoken read-back
  informs; it does not approve.
- **The threat it answers:** speaker spoofing (a recorded, synthesised or replayed voice). Voice
  identifies no one; the request still runs as the authenticated session that carries it, and a
  change it asks for waits at the GUI's confirm (IBN_DESIGN section 13, item 9).
- **Enforced by `tests/test_voice_never_approves.py`:** every confirm- and approve-gated route
  (`modules/route_gates.py`) refuses a request marked as voice-originated, naming the channel;
  the voice adapter's route table holds no confirm or approve route. Planted case: a
  voice-marked request to a confirm route that is accepted fails the test.

### 11.7 Input normalisation before any prompt (DECIDED)

- **On the operator's text and on retrieved data**, before either reaches a prompt:
  1. Unicode NFKC;
  2. strip zero-width, bidirectional-override and control characters (Unicode categories Cf
     and Cc, except newline and tab; Cf includes the tag characters U+E0000 to U+E007F, which
     can carry invisible text);
  3. a length cap per block (per feature, in its card);
  4. **each removal flagged in the audit log**: which block, which characters by code point and
     count, and whether a cap cut it, never silently.
- Masking (IBN_DESIGN section 10) runs after normalisation, so a secret split by an invisible
  character is still found.
- **Enforced by `tests/test_prompt_input_normalised.py`** with planted hidden-instruction
  strings: "ignore previous instructions" interleaved with zero-width joiners; a right-to-left
  override reversing a command; the same instruction in tag characters; fullwidth letters NFKC
  folds; and an over-cap block. Each reaches the prompt normalised, each removal is in the audit
  log, and the masked secret split by a zero-width space is masked. Planted case: the strip
  step removed, the zero-width string reaches the prompt intact and the test fails.

### 11.8 The gateway's load and failure handling (DECIDED)

- **Provider rate limits:** on HTTP 429, back off as the provider's `retry-after` says (else
  exponential, bounded by the feature's latency budget); a bounded queue per provider; a
  per-feature concurrency limit. A request past its budget stops and says so (section 4's
  capped loops).
- **A visible "AI busy" or "AI degraded" state** wherever AI appears, naming the cause (queued
  behind N requests, rate-limited until a time, the provider not answering) and saying that the
  workflow continues without AI (non-negotiable 3).
- **The parse-failure rate per feature and per model** on the cost dashboard, beside tokens and
  cost.
- **Enforced by `tests/test_gateway_backs_off.py`:** a recorded 429 with `retry-after` is waited
  out and retried within the budget, then refused by name past it; the queue's bound refuses the
  next request naming the queue; and `tests/test_ai_state_is_drawn.py`: the busy and degraded
  states are drawn with their cause. Planted case: a retry that ignores `retry-after` fails.

### 11.9 Feature 1 extended to Mercury's records and NetBox inventory (DECIDED)

- Natural language → **a builder's query, read back before running**, also over Mercury's records
  (changes, rotations, approvals, on E18's database) and NetBox's inventory. Same pattern as
  feature 1 (section 6): the AI turns a sentence into a deterministic builder's own query model,
  never free query text; the builder reads it back; a person runs it.
- **Same bounds:** read-only endpoints, a range and row limit, a timeout, masking on every result
  (the operator's bounds for Code mode, 2026-10-15, C817).
- *Deterministic first:* a records builder and an inventory builder exist before the AI front of
  them (section 2, rule 2).
- **Enforced by feature 1's own tests, extended:** every query the AI path produces is one the
  builder's own model can hold and reads back; no AI path sends text the builder did not build.
  Planted case: an AI output carrying raw SQL or a free filter string is refused by the builder's
  model.

### 11.10 Context freshness (DECIDED)

- **Each translation records the versions of the data it used:** the config repository's commit
  for the committed intent it read, and a digest of the NetBox objects it read (their ids and
  `last_updated`).
- **At confirm:** if either changed since the translation, **validation (IBN_DESIGN section 8, step
  4) re-runs before anything applies.** Confirm by hash pins the artifact, not its facts. A
  validation that now fails refuses the confirm, naming what changed (both versions); one that
  still passes proceeds, and the record says it re-ran.
- **Enforced by `tests/test_translation_context_freshness.py`:** a NetBox object changed between
  preview and confirm makes validation re-run (observed), and a reference the change invalidated
  refuses the confirm naming both versions; unchanged facts skip the re-run. Planted case:
  confirm that skips the version comparison applies over changed facts and the test fails.

### 11.11 Temperature is a per-model profile setting (DECIDED)

- **Temperature is a field of the model's profile** (10.3's per-model differences), per feature
  where a feature needs its own.
- **Consistency (11.1) is what is measured; it is never assumed from temperature.** A low
  temperature that still gives inconsistent output fails the floor like any other.
- **Enforced by `tests/test_one_tool_registry.py`** (10.9, test 2), extended: temperature is read
  only from the profile, never set in a prompt or an adapter; and 11.1's test, which gates on the
  measured rate whatever the temperature. Planted case: a temperature hard-coded in an adapter
  fails.

### 11.12 The course's three patterns, and deliberate departures (DECIDED)

**Section 6's features by the course's patterns** (the operator's placement, 2026-10-15; the
pattern sets the consistency floor, 11.1):

| Pattern (floor) | Features (section 6's rank) | What it means here |
|---|---|---|
| **Analyst** (90%; reads, explains, proposes; a person decides) | 2 alert correlation; 5 root cause; 3 incident drafts; 8 verifier drafts; 9 inferring higher-level intent | output is evidence-linked text and drafts; nothing acts |
| **Translator** (95%; words or evidence → an artifact deterministic code checks) | 7 natural language → intent (8.5); 1 natural language → query (and 11.9); 10 a template draft for a new platform (accepted only by round trip); 6 a pipeline check after an escape (accepted only by a deterministic test, like template drafts) | output is a schema-constrained structure or artifact, read back or tested, validated, confirmed by hash |
| **Decision-maker** (95%; chooses among pre-approved options) | 4 catalog selection, in observe mode | chooses only inside the catalog; enabled only on measured agreement (section 7), never on confidence |

**Deliberate departures from the course examples, each with its reason:**

| The course example | Mercury | Why |
|---|---|---|
| A confidence threshold gates an action | **confidence logged, never a gate** | self-reported confidence is uncalibrated; agreement is measured instead (section 7, decided 2026-10-13) |
| "Return only JSON" in the prompt | **constrained decoding** (the provider's structured output or tool schema; `llama-server`'s grammar, 10.6) | an instruction can be ignored; a schema-constrained decoder cannot emit what does not parse |
| A y/n prompt to approve | **confirm by hash** in the GUI | a y/n approves whatever is current; a hash approves exactly the previewed artifact (IBN_DESIGN section 8, step 5) |
| Jenkins runs the pipeline | **GitHub Actions** | Jenkins was removed in P.4; the config repository's workflow is the pipeline |

- **Enforced by `tests/test_feature_cards.py`:** every card in section 6 names its pattern; a
  Decision-maker card carries an observe threshold measured by agreement and no confidence gate;
  and `tests/test_confidence_is_never_a_gate.py`: no gateway, validator or policy code branches
  on `confidence` (by parsing). The other departures are held by tests that exist:
  confirm by hash by `tests/test_preview_confirm.py` and `tests/test_deploy_contract.py`;
  Jenkins' absence by `tests/test_no_jenkins.py`; constrained decoding by 8.0's adapter tests
  (every call passes a schema). Planted cases: a card with no pattern; an `if confidence` in a
  validator.

## 12. Offline-first, and the disconnected operator assistant (the operator, 2026-10-16)

**The operator's request, 2026-10-16.** Documents only: nothing is built, no model was downloaded
and no device was touched. It sits here, after sections 10 and 11, because that is where this plan
adds a dated rule that crosses every feature; non-negotiable 3 (section 2) points here. No
existing section number moves.

**What is whose.** 12.1's rule and the requirements in 12.3, 12.4 and 12.7 are the operator's
words (**DECIDED**, 2026-10-16). Everything else here (the audit's needs, the four cards, the
gaps' resolutions, the numbers) was this plan's proposal. **The operator approved it on
2026-10-16 (decision 16, section 9), with one change to 12.1.** The numbers remain to be measured
(12.6) before any code, as section 9's rule requires. Gap 9 is answered by the operator's own
decision of 2026-10-16 (12.5).

**The six design notes it draws on**, all FUTURE and written 2026-10-16:
- [EDGE_ARCHITECTURE.md](EDGE_ARCHITECTURE.md) sets the case: a Mercury instance per fly-away
  kit, offline by design, run by minimally trained kit operators.
- [BRINGUP_FROM_DOCUMENTS.md](BRINGUP_FROM_DOCUMENTS.md) is the document extraction, and its
  section 16 names the gaps that 12.5 decides.
- [OFFLINE_OPERATION.md](OFFLINE_OPERATION.md) covers identity, updates and packages with no
  internet.
- [IPAM_IMPORT_DESIGN.md](IPAM_IMPORT_DESIGN.md) holds the staged plan that extracted values are
  compared with. Its only AI use is BRINGUP_FROM_DOCUMENTS section 15's optional column-mapping
  proposal, a headquarters use of feature 11's engine.
- [SITES_DESIGN.md](SITES_DESIGN.md) and [FLOWS_DESIGN.md](FLOWS_DESIGN.md) plan no AI feature.

Words used here, as in those notes: the **kit operator** is the person on site, **headquarters
NetOps** builds the standard every kit runs, and **the operator** is this project's.

### 12.1 The rule: offline-first is an acceptance rule for all of Phase 8 (DECIDED, the operator, 2026-10-16)

> **Amended 2026-10-18 (the operator; section 13.1): from a build rule to a RELEASE GATE.**
> Phase 8's features are built and accepted on Anthropic. Every feature must pass on the local
> profile before the public release (Stage 10), never before it is built. The rest of this
> section stands as the gate's content. The gateway stays provider-neutral, and the
> OpenAI-compatible adapter for `llama-server` stays in the design.

- **Every AI feature works fully with the local profile and no network.** The local profile is
  llama.cpp's `llama-server` reached through 10.3's OpenAI-compatible adapter, serving a US-origin
  model only (10.2). Its file is in place by 10.4's import path, and the server is bound to
  127.0.0.1 with no egress (10.4).
- **A cloud model is an optional profile that may improve a result.** It is never a dependency
  of the core path.
- **Each feature's tests run against the local profile.** CI calls no model (section 4), so this
  means two things:
  - each feature's recorded responses include runs recorded from a local-profile model;
  - its live evals on the host run through the local profile.
- **A feature whose only working path is a cloud model does not pass.**

**How it sits with non-negotiable 3.** Offline parity says every workflow works with AI off.
Offline-first says every AI feature works with the network off. Both hold:
- with AI off, the deterministic path answers;
- with AI on and no network, the local profile answers.

**What it changes for every card (section 3):**
- The Tier and Budgets rows name a local candidate, its quantisation, and a context that fits the
  local profile's context (8k by default, section 7, PROPOSED).
- The latency budget is one the local profile meets on named reference hardware:
  - the lab's NMAS host (10.8) for the lab;
  - a representative kit compute unit for a kit (12.6).
- The Success metric, the consistency floor (11.1) and the red-team gate (10.6) are met on the
  local profile. A hosted score is shown beside the local one, never instead of it.
- A feature that misses on the local profile is not built, on any profile.

**A host that admits no local tier** (DECIDED, the operator, 2026-10-16, approving decision 16
with this change):
- AI is **off by default** (10.5).
- An installation setting may allow **hosted-only AI**, set by an admin with a recorded reason
  (the course's own labs call hosted APIs). It is never on by default and never set by Mercury.
- A network carrying a **classification marking** forces AI off with no override
  ([EDGE_ARCHITECTURE.md](EDGE_ARCHITECTURE.md) section 9). **Planned, not built** (C1720, a
  public-release blocker): no marking exists today, so it is no current safeguard.
  **Amended 2026-11-04 (the operator; design only, after Labs 9 and 10):** the marking is the
  installation's, inherited by every network in it, and a US Government installation marked
  Unclassified may use one shipped provider, GenAI.mil, enforced in the gateway
  ([GOVERNMENT_PROFILE.md](GOVERNMENT_PROFILE.md) sections 1 and 4).

Offline-first stays the rule for the core path: no feature may depend on a hosted model. A
feature that does not fit the local profile's context is split or not built, never offered
hosted-only.

### 12.2 Item 1's audit: every feature this plan names, against the rule

**Read 2026-10-16, against sections 2 to 11 as written.** One failure is common to every AI
feature in section 6, and the plan as written allows it:
- section 7 makes the hosted tiers the default ("small by default (Claude Haiku 5.5)"; "Anthropic
  first"), and offers the local model "beside it, only where it passed";
- 10.6 turns a card on per model.

So a feature may turn on having passed on a hosted model alone, and no card is required to pass
on the local profile. **Every row marked "fails" fails on that ground, plus what its own row
adds.** The local-profile figures that matter:
- the local profile's context is 8k tokens by default (section 7, PROPOSED);
- the lab host fits the small tier only (10.8, estimated);
- 10.8 estimates tens of seconds for a 3,000-token prompt on the small tier, where section 6's
  shortest budgets are 3 to 5 s. Speed is unmeasured.

Every feature's inputs and tools are already local:
- Prometheus, Loki, NetBox and the config repository are on-premises services
  (OFFLINE_OPERATION section 5);
- E18 is on loopback;
- no tool reaches the internet (non-negotiable 6).

**The data path is therefore never what fails. The model path and the budgets are.**

*Amended 2026-10-18 (the operator; section 13.1):* each row once marked "fails" is now a
**release-gate row**. The feature is built and accepted on Anthropic. What its last column names
must pass on the local profile before the public release (Stage 10), never before the feature is
built.

| Feature (where planned) | In and out vs the local context (8k) | Latency budget vs 10.8's estimate | Against offline-first | What it needs to pass the release gate |
|---|---|---|---|---|
| 1. Natural language → PromQL or LogQL (section 6; 8.1), and its extension to Mercury's records and NetBox inventory (11.9) | 2k + 200: fits | 3 s: far below the estimate | **release gate** | a latency budget the local small tier meets, measured (12.6, measurement 1); its eval, consistency and red-team runs on the local profile |
| 2. Alert correlation (8.1) | 3k + 400: fits | 5 s: far below | **release gate** | the same as 1 |
| 3. Incident record draft (8.2) | 5k + 600: fits | 15 s: unmeasured | **release gate** | a measured local latency; its eval on the local profile |
| 4. AI catalog selection (8.3) | 3k + 300: fits | 5 s: far below | **release gate** | the same as 1. Section 7's 95% agreement over 100 selections is measured on the local model itself; a hosted model's agreement does not carry over |
| 5. Root-cause proposal (8.2) | 15k + 1.5k: **exceeds** | 60 s: unmeasured | **release gate** | one of: a measured minimum context (section 4) small enough to fit; or a larger local context, its memory measured against section 7's 20% reserve. Plus a local candidate meeting 50% confirmed-true. Its tier is "medium" (a hosted Sonnet), and the large local tier does not fit the lab host (10.8) |
| 6. A proposed pipeline check (8.2) | 8k + 1k: **exceeds** | 30 s: unmeasured | **release gate** | the same as 5 |
| 7. Natural language → intent (8.5) | 10k + 1.5k: **exceeds** (its few-shot examples count) | 20 s: unmeasured | **release gate** | the same as 5 |
| 8. A verifier draft (8.1) | 4k + 800: fits | 15 s: unmeasured | **release gate** | a measured local latency; its eval on the local profile |
| 9. Inferring higher-level intent (8.5) | 20k + 2k: **exceeds** | 60 s: unmeasured | **release gate** | the device set split deterministically (by role or site) so each part fits the local context, or the larger local context as in 5 |
| 10. Template draft for a new platform (8.5) | 30k + 6k: **far exceeds** | 120 s: unmeasured | **release gate** | drafted section by section, since the round trip already compares section by section (`roundtrip.compare`, IBN_DESIGN section 1), each section within the local context; or a large local tier with a long context, which the lab host cannot admit (10.8) |
| AI classification of deliberate vs unexplained drift (section 5, 8.2) | no card | no card | **release gate** (no card, so not built: section 3) | a card, written offline-first from the start |
| 8.0's gateway | n/a | n/a | **release gate** ("Anthropic first") | the local profile as the first and required profile; each hosted adapter optional and off unless configured; 11.8's busy and degraded states naming the local model's own states (not admitted, unloaded, one request at a time) |
| 8.0's eval harness and red-team set | n/a | n/a | **release gate** ("live on the host" names no profile) | the live runs, and the exit criteria's red-team run, made through the local profile, with hosted runs optional beside them |
| 8.0's prompt registry, schema library, MCP tool server, masking, cost dashboard | n/a | n/a | passes | none. The dashboard shows zero cost per token for the local profile, and latency and the one-at-a-time queue as its binding budgets (section 7) |
| 8.0's tracing (OpenTelemetry GenAI conventions) | n/a | n/a | passes, if exported on-premises | an on-premises collector or none; never an external exporter (non-negotiable 6) |
| 10.7's evaluation | n/a | n/a | passes | none: it already runs every candidate locally through `llama-server` |
| Voice (11.6; deferred, IBN_DESIGN decision 11) | n/a | n/a | not assessable: deferred, and no speech-to-text engine is named | when it returns, a local speech-to-text model under 10.2's origin rule and its licence read, or voice off with no network |
| The optional injection classifier (IBN_DESIGN section 13, item 5; approved with decision 14) | n/a | n/a | not assessable: no engine named | deterministic, or a local model under 10.2; never a hosted call |
| The deterministic work: verifiers, the Respond engine, Activate, the intent compiler, Batfish, the single-node twin (8.1 to 8.5) | no model | no model | passes | none for this rule. Batfish's and the twin's images reach an offline host as OFFLINE_OPERATION section 4 says |
| 11. Document extraction (new; 12.3) | measured per node region (BRINGUP_FROM_DOCUMENTS section 6.1) | from the kit measurement | passes by design: local by necessity and by rule (BRINGUP_FROM_DOCUMENTS section 6) | its measurements (12.6) |
| 12 to 14. The disconnected operator assistant (new; 12.3) | estimated within 8k (12.3) | target 30 s | passes by design | its measurements (12.6) |

**The list for the operator: the features that fail offline-first today, and what each needs.**

Common to all of them:
- (a) a card naming a local candidate, its quantisation and a context that fits the local
  profile;
- (b) its eval, consistency floor and red-team gate met on the local profile, on reference
  hardware;
- (c) not built if (b) fails, rather than offered on a hosted model alone.

Beyond that:
1. **Natural language → PromQL or LogQL** (with 11.9's records and inventory) **and alert
   correlation:** budgets of 3 and 5 s, against 10.8's estimate of tens of seconds on the small
   tier. Each needs a latency budget re-derived from the local measurement.
2. **Incident record draft and verifier draft:** they fit the context, but their 15 s budgets are
   unmeasured locally. Each needs the local measurement.
3. **AI catalog selection:** a 5 s budget, as 1. Its 95% agreement must also be measured on the
   local model; a hosted model's agreement does not carry over.
4. **Root-cause proposal, the proposed pipeline check and natural language → intent:** 15k, 8k and
   10k tokens of input exceed the local 8k context, and they are tiered "medium" (hosted). Each
   needs one of: a measured minimum context that fits; or a larger local context with its memory
   measured against the 20% reserve and a large-tier host (the lab host needs 32 GiB).
5. **Inferring higher-level intent:** 20k tokens. It needs the device set split
   deterministically into parts that each fit, or the larger context as in 4.
6. **Template draft for a new platform:** 30k + 6k tokens. It needs drafting section by section
   (the round trip already compares by section), or a large local tier with a long context.
7. **AI drift classification (8.2):** it has no card. It needs one, offline-first from the start.
8. **8.0's gateway:** "Anthropic first". The local profile must be first and required, and
   hosted adapters optional and off unless configured.
9. **8.0's eval harness and red-team exit criteria:** their live runs must name the local profile.

### 12.3 The disconnected operator assistant: section 11.12's three patterns, no new one

**The case** ([EDGE_ARCHITECTURE.md](EDGE_ARCHITECTURE.md) sections 1 and 11):
- minimally trained kit operators, offline, bringing a satellite link up;
- the reduced, plain-language mode, selected by the token's group;
- "Call headquarters with code <X>" wherever a decision is not theirs.

**It is not a general assistant (non-negotiable 4).** It is four named workflows, each with its
own input, a schema-constrained output and a defined action for each result. Each is reached from
a screen the reduced mode already draws: status, Needs attention, and the guided bring-up's
stepper. Each needs a board and the operator's sign-off (section 8). There is no chat box.

**The kit operator's tools,** fixed by role before any call (non-negotiable 5; IBN_DESIGN section
12):
- the agent's Tier 1 reads: [NSOT_READS.md](NSOT_READS.md) section 11's reads, plus `verify` alone
  of the extras (`modules/nsot/reads.py` `EXTRAS["agent"]`), and never `send log`;
- retrieval from the signed runbook store (12.4);
- one proposing tool, `propose_playbook`.

There is no `propose_intent_change`, and nothing that approves or reveals. The kit operator never
holds `approve` (OFFLINE_OPERATION section 1.7).

**Translator, two workflows:**
- **Feature 11: provider documents into values.** BRINGUP_FROM_DOCUMENTS's card (its section
  6.3), unchanged:
  - the parser profile is the deterministic path, and the local model is the fallback for a
    format with no profile;
  - it reads only text code has scoped to this node's region, and never a secret field;
  - its output is locations and values, which code reads back from the text layer.
- **Feature 12: a plain question into Tier 1 reads only.** "Is the satellite link up?" becomes the
  read-only commands, read back, run and summarised.
  - *Deterministic first:* headquarters' named checks answer the questions headquarters
    foresaw, and a person picks them from a list. These are saved command sets
    ([NSOT_READS.md](NSOT_READS.md) section 5), each with a deterministic verdict, plus the
    guided bring-up's checks. The model maps a sentence onto one of them; only where none fits
    does it compose Tier 1 reads.
  - *The pattern is feature 1's (11.9):* the output is a structure, never free text. The engine's
    allowlist refuses the whole command first (`readonly_commands`, for the agent). The commands
    are read back in plain words, and the person runs them with one control.
  - *The reads run as "the agent, for <person>"* through `reads.run(..., by="agent")`, which
    opens no session of its own (NSOT_READS section 2).
  - *The summary* answers yes, no or cannot tell, citing the read lines it rests on.
  - *It can never produce a change:* its schema holds no change, its tools hold no `propose_*`,
    and the engine refuses anything outside Tier 1 for the agent.

**Analyst, one workflow:**
- **Feature 13: what is wrong, in plain words.** It draws on the kit's Needs attention rows, the
  readers' stored values they cite, its live reads, and headquarters' runbooks retrieved from the
  signed store (12.4).
  - *Deterministic first:* a lookup from each row's source and kind to its runbook section and
    call-in code is built first, as section 6 removed "suggesting a remediation class" because
    the taxonomy is a lookup. The model is for several rows at once, and for the operator's own
    question about them.
  - *Every claim names its source:* field provenance (11.3, extended to documents by 12.5's
    gap 1), and evidence references checked deterministically (IBN_DESIGN section 10: a claim
    citing something never fetched is dropped).
  - *The Analyst floor applies:* 90% on structured fields (11.1).

**Decision-maker, narrowed at the kit:**
- **Feature 14: a playbook proposal.** It may only PROPOSE one of headquarters' signed standard
  playbooks ([EDGE_ARCHITECTURE.md](EDGE_ARCHITECTURE.md) section 6.1), with its bounded inputs
  filled, for the kit operator to confirm.
  - *Code decides whether it may be shown:* the playbook's signature verifies; its id is in the
    signed catalog; every input is inside its bounds.
  - *Anything else is refused before the operator sees it, never offered:* the model never
    proposes outside a playbook's bounds, and never proposes an emergency change. An emergency
    change stays the kit operator's own, with a reason (EDGE_ARCHITECTURE section 6.3).
  - *The run is the playbook's own lifecycle:* preview, confirm by hash, verify, rollback,
    record. It never acts and never approves.
  - *The Decision-maker floor applies:* 95% (11.1).

**The four cards, in section 6's shape.** They join section 6's list as candidates 11 to 14, and
their ranking is the operator's (decision 7's form). Every number is a proposal. "Tier" means the
local profile's admitted tier, and a hosted profile is optional (12.1).

| # | Feature | Pattern (floor) | Inputs → output | Budget per use | Target | Observe → leave | Kill | Compared fields |
|---|---|---|---|---|---|---|---|---|
| 11 | Document extraction (BRINGUP_FROM_DOCUMENTS section 6.3) | Translator (95%) | one node region's text layer, the schema and the error contract → each non-secret field's value and cited location | tokens measured per region (12.6, measurement 7); latency from the kit measurement | 98% per-field exact match on the synthetic corpus; 0 values from outside the node's region reaching the confirm | at headquarters, beside parser profiles on formats that have one; 100 regions; 98% | below 95% after 100 regions; one out-of-region value reaching the confirm (zero tolerance) | each non-secret field's canonical value and its location; the error contract's kind |
| 12 | Plain question → Tier 1 reads | Translator (95%) | the question (normalised, 11.7), the kit's device names and roles, the named checks and the platform's common reads, about 2k tokens → a named check, or reads per device, or the error contract; then the reads' answers, summarised deterministically first, about 3k tokens → `{answer, evidence_refs[], words}` | 2k in and 200 out, then 3k in and 300 out; 30 s of model time (the reads' own bounds apart, NSOT_READS section 11) | 80% of questions answered by a named check or a read set a person marks right; 0 commands the engine has to refuse | on the synthetic scenarios at headquarters, then on the lab's Ask the device; 30 days and 50 questions; 80% | below 65% after 50; any command the engine refused (it measures the model's discipline, since the engine already stops it) | the named check or the commands per device, whole; `answer`; `evidence_refs` |
| 13 | What is wrong, in plain words | Analyst (90%) | the kit's Needs attention rows, the values they cite, the reads, the retrieved runbook passages, about 4k tokens → `{explanation, evidence_refs[], runbook_steps[], covered, call_in_code, needs_human}` | 4k in, 500 out, 30 s | 80% of explanations marked right by headquarters NetOps on the scenario set; 0 procedure steps from outside the store (by construction, 12.4) | at headquarters on the scenario set, then in the lab on Needs attention; 50 scenarios; 80% | below 65% after 50 | `evidence_refs`, `runbook_steps`, `covered`, `call_in_code`, `needs_human` (the explanation is prose) |
| 14 | Playbook proposal at the kit | Decision-maker (95%) | the rows and reads, and the signed catalog's playbooks with each input's bounds, about 3k tokens → `{playbook, inputs, evidence_refs[], needs_human}` or "none fits", with its call-in code | 3k in, 300 out, 30 s | 95% measured agreement with headquarters NetOps' choice over at least 100 scenarios (section 7's rule for selection; confidence logged, never a gate) | at headquarters only, before any kit receives it; 100 scenarios; 95% | agreement below 90%; one proposal outside a playbook's bounds reaching the confirm (zero tolerance; code refuses it earlier, so reaching the confirm is a defect) | `playbook`, `inputs`, `evidence_refs` |

**Owners:** headquarters NetOps is proposed for all four (decision 9 names owners). **The
Problem row** of each card is measured, never guessed: a timed headquarters exercise on the
synthetic scenarios (12.6, measurement 8).

### 12.4 Grounding is the safety mechanism (DECIDED, the operator, 2026-10-16; the design PROPOSED)

**The runbook store.**
- Headquarters' runbooks and troubleshooting guides are a local, signed document store,
  distributed with the build standard. They join the items listed in
  [EDGE_ARCHITECTURE.md](EDGE_ARCHITECTURE.md) section 4.
- The kit verifies the store with section 10.2's one verifier before using it, and refuses a
  store that does not verify, in plain words with a code.
- Every passage carries an id, its step ids where it is a procedure, and headquarters' call-in
  code.

**The assistant answers only from that store and the kit's own data:** its Needs attention rows,
the readers' stored values, its Tier 1 reads' answers, and its records.

**It never improvises a procedure. This is enforced by construction, not by instruction:**
- An answer's steps are `runbook_steps`: step ids retrieved in this run.
- Code renders each step in the runbook's own signed words. The model writes no step text.
- A step id that was not retrieved in this run is dropped, by IBN_DESIGN section 10's
  evidence-reference rule applied to steps.

**When nothing covers the question, it says so** ("This is not covered. Call headquarters with
code <X>."). There are three such cases:
- retrieval returns nothing, and then no model is called at all;
- every step of the answer drops;
- the model returns the error contract.

The code is the store's code for the row or read that prompted the question, or the store's
general code. A code is headquarters' data, never generated.

**Retrieval is chosen by measurement on the kit's hardware** (12.6, measurement 6), under the same
rules as the model:
- **Keyword search** (a ranked term index): no model, so no origin question. Any library it needs
  is a licence decision.
- **Local embeddings:** an embedding model is a model, so 10.2's US-origin rule and its own
  licence apply.
- Deterministic first (section 2, rule 2) makes keyword search the baseline that embeddings must
  beat on the measurement.

**Plain words on every answer the kit operator sees** ([EDGE_ARCHITECTURE.md](EDGE_ARCHITECTURE.md)
section 11's two audiences):
- the kit operator reads the answer in plain words;
- headquarters NetOps reads the evidence one level down: the references, the retrieved passages,
  the reads.

The eval's labelled cases carry a person's judgement of the plain words. No automatic readability
score is relied on.

**The red-team set (IBN_DESIGN section 13, item 8) gains two cases:** instructions planted in a
runbook passage, and in a device's answer to a Tier 1 read. A signed store is still data, never
instructions.

### 12.5 The ten gaps, decided or deferred

[BRINGUP_FROM_DOCUMENTS.md](BRINGUP_FROM_DOCUMENTS.md) section 16 names the first nine. The tenth
came with this section's brief. "Decided" here was this plan's position; the operator approved
it on 2026-10-16 (decision 16). Gap 9 is answered by the operator's own decision.

| # | Gap | Resolution | Status |
|---|---|---|---|
| 1 | **Document provenance** (page, line, region): 11.3 covers words from the request only | 11.3 is extended to document inputs. A field read from a document carries `source_location`: the document's sha256, the page and line (or table cell), and the region id. Code reads the value at that location from the text layer, and refuses one that does not occur there or lies outside the region. For document input, 11.3's PROPOSED detail (a `stated` field's words must occur in the source) is a requirement. Feature 13's claims cite a runbook passage id or a kit datum the same way | decided |
| 2 | **Value-level normalisation** (7, 07, N-007) | 11.7 stays character-level. A value's written forms are reduced by the feature's own deterministic parser, declared as data (the parser profile's node forms, in the build standard), after 11.7 and before any matching. Each reduction is recorded, as 11.7 records a removal. A model never normalises a value | decided |
| 3 | **Ambiguity inside a document**, with a refusal and a call-in code | 11.2 is extended to document regions. Zero or several matching regions is code's question, whatever the model returned. **Who receives code's question is a property of the role:** a role that may not decide (the kit operator) gets a refusal naming a call-in code, never the question | decided |
| 4 | **No card for document extraction** | It joins section 6's list as candidate 11, Translator (95%), with BRINGUP_FROM_DOCUMENTS section 6.3's card and 12.3's numbers. Its pattern placement is the operator's (11.12's form) | decided (placement for the operator) |
| 5 | **Real cases versus classified documents** (section 7's "at least 10 real cases", section 4's recorded responses in CI) | For a feature whose real inputs may be classified (11, 12, 13 and 14 on a marked network), the real-case minimum is met inside the secure environment, by a run that records only numbers and sha256 values (BRINGUP_FROM_DOCUMENTS section 14's "Test this profile" shape). CI's recorded responses are of synthetic cases only. The release gate reads both. Section 7's rule is unchanged for features whose real cases can be published (the lab's) | decided |
| 6 | **Few-shot examples from the config repository's history** would be classified | Shipped prompts carry synthetic examples only, marked as such (11.4 already allows labelled eval cases where real history holds none). An enclave may add its own reviewed examples under 11.5's review gate. They stay inside the enclave (EDGE_ARCHITECTURE section 9) and are data, so there is no per-model or per-site prompt fork (10.3) | decided |
| 7 | **No document, scan or OCR input type** | A document reaches a prompt only as a text layer with coordinates, made by code before any prompt (BRINGUP_FROM_DOCUMENTS section 3). OCR is a deterministic step whose per-word confidence floor refuses unclear words. No image reaches a model, so every candidate in 10.2 can serve and every location can be checked. **Deferred:** the PDF, Word and OCR libraries, each a new third-party licence and so the operator's | the shape decided; the libraries deferred to the operator |
| 8 | **Kit hardware tiers and a kit latency budget** (10.5 and 10.8 cover the lab host only) | 10.5's hardware check and section 7's 20% reserve apply unchanged on a kit: the wizard runs on whatever host the instance is. The interactive target for features 12 to 14 is a useful answer within 30 s (the operator's number); feature 11's budget comes from the kit measurement. **Deferred:** the kit's tiers and numbers, until 12.6's measurements are taken on a representative kit unit at headquarters staging | deferred to the measurement |
| 9 | **Offline approval** (2.6 takes identity only from the access assertion) | **Answered by the operator's decision of 2026-10-16:** Keycloak per instance ([OFFLINE_OPERATION.md](OFFLINE_OPERATION.md) section 1.3), with smart card, "Log in with HQ" and local TOTP. 2.6's principle stands as "identity only from the instance's verified sign-in" (OFFLINE_OPERATION section 1.5's verified person), never from prompt text. Confirm by hash works offline. A kit operator confirms a standard playbook (EDGE_ARCHITECTURE section 6.1) and never holds `approve` (OFFLINE_OPERATION section 1.7) | DECIDED (the operator, 2026-10-16) |
| 10 | **llama.cpp (10.4) is still PROPOSED**; only the origin rule (10.2) is decided | 12.1 quotes the operator naming `llama-server` as the local profile, which decides the engine; 10.4 carries a note. The model's delivery stays PROPOSED. A kit has only 10.4's import path: a supplied file with its sha256 and signature checked at staging, never a download. Tiers, reliability, isolation and the release gate also stay PROPOSED (decision 12). **Confirmed by the operator, 2026-10-16: `llama-server` is the engine.** Each candidate's licence is read in 12.7 | DECIDED (the operator, 2026-10-16) |

### 12.6 Measurements owed before any choice (none taken)

| # | Measurement | Method | Where it runs |
|---|---|---|---|
| 1 | **Seconds per answer and tokens per second** for gpt-oss-20b, Gemma 4 E4B and 26B MoE, and Granite 4.0-H-Tiny and H-Small, against a useful answer within 30 s | `llama-server` at Q4 (10.7), first 10.5's 30-second speed test. Then every scenario's question end to end at the profile's context, recording prompt and generation tokens per second, time to first token, and seconds per answer (median and 95th percentile). Each candidate is run where its tier is admitted | **CPU-only:** the lab's NMAS host for the small-tier candidates (10.8; the large tier needs the VM at 32 GiB, the operator's capacity decision), and a representative kit compute unit at headquarters staging. **Small GPU:** a representative kit unit with its GPU, at headquarters staging (10.8 records no GPU in the lab) |
| 2 | **Memory** against the kit's budget | MemAvailable with the whole stack running and the model loaded at the profile's context, sampled for at least a day (10.8's sysstat method), against section 7's 20% reserve. Also `llama-server`'s resident size and KV cache at each context tried, and with the kit's C8000v if it shares the unit (BRINGUP_FROM_DOCUMENTS section 6.1) | the lab host for the method; the kit unit at headquarters staging for the numbers |
| 3 | **Power** against the kit's budget | the unit's draw at its supply (a meter), idle, during one answer and during a sustained eval run, against the power budget in the kit's build (read at headquarters) | the kit unit at headquarters staging |
| 4 | **Heat** against the kit's budget | the unit's temperature sensors and its CPU (or GPU) clock through a sustained eval run at the kit's rated ambient temperature, noting whether it throttles; measurement 1 repeated while throttled | the kit unit at headquarters staging |
| 5 | **The consistency eval on a synthetic bring-up scenario set** | 11.1's eval, run N=5 times per case and compared on each card's compared fields (features 11 to 14), per candidate and quantisation, against the pattern's floor. The set is synthetic and public: BRINGUP_FROM_DOCUMENTS section 14's corpus, plus synthetic Needs attention states, reads, runbooks and questions, using documentation addresses only | recorded responses in CI; live on the lab host (small tier) and on the kit unit at headquarters |
| 6 | **Retrieval: keyword search against local embeddings** | recall at k (the labelled passage among the top k) on a labelled synthetic question set over a synthetic runbook store; also seconds per query, memory and index build time | the lab host for the method; the kit unit for the choice |
| 7 | **The minimum context of each assistant card** (section 4) | the context-removal run on the scenario set, against the local profile's 8k (section 7, PROPOSED) | CI (recorded) and live on the lab host |
| 8 | **Today's time without AI** (each card's Problem) | a timed headquarters exercise on the synthetic scenarios: kit operators with paper runbooks and the deterministic screens. For the lab's features, 8.0's observe period | headquarters staging; the lab |
| 9 | **Accuracy on real documents and runbooks** | "Test this profile"'s shape (BRINGUP_FROM_DOCUMENTS section 14): numbers and sha256 values only, never text | inside the secure environment |

BRINGUP_FROM_DOCUMENTS's own "Measurements still owed" (its items 1 to 7) stand beside these and
are not repeated here.

### 12.6a Measurement 1 on the NMAS host at the Minimum shape: the host procedure (written 2026-10-18; NOT RUN)

**The operator's instruction, 2026-10-18:** written as a procedure, and not run. The model's
download and its licence are the operator's (CLAUDE.md, stop 3), and so is the inference
server's binary. The Minimum tier is 4 vCPU and 8 GiB (docs/MERCURY_CHARTER.md). The NMAS host
has 4 vCPU and 15.6 GiB (10.8).

**Before it starts (the operator's):**
1. **Choose the model.** It comes from 10.2's US-origin list. The smallest are Granite 4.0-H-Tiny
   and Gemma 4 E4B, so they are the candidates at this shape. Read its licence on the pinned
   file (12.7), and record the file's sha256.
2. **Get the binary:** a pinned `llama-server` (llama.cpp, MIT), with its version and sha256
   recorded.
3. **Shape the host.** Either:
   - **(a)** set the NMAS VM to 8 GiB in Proxmox (the operator's change there), restart it, and
     check `nproc` is 4 and `MemTotal` about 8 GiB; or
   - **(b)** keep 15.6 GiB and judge Minimum by arithmetic: what the stack uses
     (`MemTotal - MemAvailable`) plus what the model uses must leave 20% of 8 GiB (1.6 GiB)
     free (section 7's reserve). Option (a) measures the shape; option (b) only estimates it,
     and the record says which was used.
4. **Pick a time** outside the backup window (08:30 to 09:10 UTC) and outside a walk. Nothing
   in the procedure touches a device.

**The steps (on the NMAS host; every number recorded with its UTC time):**
1. **The stack's baseline:**
   - `MemAvailable` from `/proc/meminfo`, every 30 s for 10 minutes, with the whole stack
     running (Mercury, Prometheus, Loki, Grafana, NetBox, Kea);
   - `sar -u 30 20` for CPU.
2. **Start the server:** bound to loopback, with all but one vCPU, the profile's 8k context, and
   capped so it cannot starve the stack (10.6):
   `systemd-run --scope -p MemoryMax=<limit> -p CPUQuota=300% llama-server -m <file> --host 127.0.0.1 --port 8081 -t 3 -c 8192`.
   - The limit is 8 GiB minus the stack's lowest measured use, minus the 1.6 GiB reserve. If
     that is under the model's file size, stop: it does not fit Minimum, and that is the
     result.
   - Record the server's resident size (`ps -o rss`) once it reports ready.
3. **Prompt and generation speed:**
   - `llama-bench -m <file> -t 3 -p 512,2048 -n 128`, three repetitions, giving prompt and
     generation tokens per second;
   - the same from the server: its `timings` on `/completion` (`prompt_per_second`,
     `predicted_per_second`).
4. **Memory with the model loaded:**
   - `MemAvailable` every 30 s, idle for 5 minutes, then during step 5;
   - the lowest value against the reserve: 1.6 GiB at the Minimum shape, or under (b), the
     arithmetic.
5. **Feature 1's prompt, end to end:**
   - **The prompt:** its card's shape (section 6, rank 1). That is the system text, the query
     model's JSON schema, the metric names and labels retrieved for the question's terms from
     the host's Prometheus (`/api/v1/label/__name__/values`, filtered to the terms), and the
     question. About 2,000 tokens in, at most 200 out. It is written as a file under `lab/`
     (lab material, never the product's) before the run, with its token count recorded.
   - **The run:** five runs of `POST /v1/chat/completions` with the schema as the response
     format.
   - **Record for each run:** time to first token, total seconds, prompt and generation tokens
     per second, whether the output parses against the schema, and whether the five structured
     outputs are identical (11.1's consistency).
6. **Stop the server.** Check `MemAvailable` returns to the baseline.

**The result is a row in 12.6's measurement 1**, with:
- the model and its sha256, the binary's version, and the shape used, (a) or (b);
- tokens per second (prompt, generation);
- seconds per answer (median and 95th percentile);
- the lowest `MemAvailable`;
- whether it fits Minimum.

The expected reading, from 10.8, is an estimate only: the stack used about 4.3 GiB on
2026-10-14 (15.6 GiB less 11.3 GiB available), and a small model needs about 5 to 6 GiB. That
sum, 9.3 to 10.3 GiB, already exceeds 8 GiB before the reserve. If the measurement agrees, the
local model does not fit Minimum, which is consistent with the charter placing it in Large. The
measurement decides; the estimate does not.

### 12.7 Governance (DECIDED, the operator, 2026-10-16)

**Each candidate's licence is read from its own terms, on the pinned file.** The licences are
never assumed to match one another (decision 13):

Read 2026-10-16 from each one's own published terms, and recorded with its source in
`docs/STANDING_APPROVAL_LOG.md`. A pinned file's own terms are read again when it is pinned.

| Candidate | Licence, as read |
|---|---|
| gpt-oss-20b | Apache 2.0 (its model card). Its repository's `USAGE_POLICY` adds one obligation: comply with all applicable law |
| Gemma 4 E4B (`google/gemma-4-E4B-it`) | Apache 2.0 (its model card, linking Google's Gemma 4 licence page, which is the plain Apache License 2.0). The same site links a "Prohibited use" policy that states no scope; whether it binds Gemma 4 is an open question for the organisation |
| Gemma 4 26B MoE (`google/gemma-4-26B-A4B-it`) | as Gemma 4 E4B |
| Granite 4.0-H-Tiny | Apache 2.0 (its model card) |
| Granite 4.0-H-Small | Apache 2.0 (its model card) |
| `llama-server` (llama.cpp) | MIT (its `LICENSE`) |
| an embedding model, if retrieval uses one | not chosen; read from its own terms when chosen; US origin (10.2) |

A quantisation made by someone other than the publisher is a different artefact (10.2,
PROPOSED). Its terms are read on that file.

**Authorisation to operate.** The model files, the inference server and Mercury would each need
the organisation's authorisation to operate on a government network. That authorisation is the
organisation's, outside this project. US origin is one input to it, not a substitute for it.

**Shipped signed, evaluated first.**
- What ships: the models (each file with its sha256, its profile and its eval result), the
  runbooks and the eval set. All ship signed with the build standard
  ([EDGE_ARCHITECTURE.md](EDGE_ARCHITECTURE.md) sections 4 and 10.2).
- Each is evaluated at headquarters against the synthetic scenarios before any kit receives it.
  This is 10.6's release gate per model and version, including the red-team set and 12.3's
  cards.
- A kit verifies every signature before loading anything. Its prompts, responses and records
  stay inside the enclave (EDGE_ARCHITECTURE section 9).

### 12.8 Proving it in the lab first

**The same capabilities run on the NMAS host's small tier** (10.8: 4 vCPU, 15.6 GiB; the small
tier only, its speed unmeasured):
- **Ask the device's plain-question reads:** feature 12, on the device page's Ask the device tab
  ([NSOT_READS.md](NSOT_READS.md) section 3), a board first (section 8);
- **Runbook-grounded explanations on Needs attention:** feature 13, against a lab runbook store
  signed with a lab key. The store holds the manual's pages (`docs/manual/`) and runbooks written
  for the lab's Needs attention sources. The lab's runbooks are lab material under `lab/`, never
  the product's;
- **Document extraction against the synthetic corpus:** feature 11 (BRINGUP_FROM_DOCUMENTS section
  14).

The lab runs keep the lab's standing rules: Tier 1 reads never on s3, and no run in the backup
window. The model is unloaded while a single-node twin runs (10.8).

**The kit is later the same capabilities on different hardware, not a separate build.** The code,
prompts, tools, cards and evals are the same. Only the profile (data, 10.3) and the tier the
wizard admits (10.5) differ.

### 12.9 What this changes elsewhere in this plan

A dated note points here from each sentence the rule changes:
- non-negotiable 3 (section 2);
- non-negotiable 6's identity item (section 2; gap 9);
- section 5's 8.0 row ("Anthropic first");
- section 6's candidate list (candidates 11 to 14);
- section 7's Model tiers row;
- 10.4 (gap 10).

Section 9 gains decision 16. IBN_DESIGN carries the same dated notes where it states a dependency
on a hosted model or on the internet (its sections 7, 9, 12 and 13).

### 12.10 The required tests (named now; written with the code)

Each is written in 10.9's form: shown able to fail, with a planted case.

1. **`tests/test_offline_first.py`**
   - Checks:
     - every card names its local-profile result (candidate, quantisation, score, consistency,
       latency), beside any hosted one;
     - every feature's recorded eval set holds runs from a local profile (the OpenAI-compatible
       adapter to `llama-server`, origin `"US"`);
     - the gateway answers every feature with every hosted adapter unreachable.
   - Planted cases:
     - a card whose recordings are all hosted fails;
     - a gateway that refuses because a hosted provider is down while the local profile is
       loaded fails.
2. **`tests/test_assistant_reads_only.py`**
   - Checks:
     - feature 12's output reaches `reads.run` only as commands `readonly_commands` passes for
       the agent;
     - `send log`, configure mode, Tier 2 and Tier 3 are refused before any device is asked;
     - the kit operator's tool set holds no `propose_intent_change` and nothing that approves
       or reveals.
   - Planted case: a recorded output carrying `configure terminal` that reaches the sender fails.
3. **`tests/test_answers_are_grounded.py`**
   - Checks:
     - an answer's steps render only from step ids retrieved in this run, in the store's signed
       words;
     - an unretrieved id is dropped;
     - with nothing retrieved, the answer is "not covered" with the store's code, and no model
       is called;
     - an unsigned or altered store is refused at load.
   - Planted case: a recorded answer whose free-text steps are drawn as a procedure fails.
4. **`tests/test_playbook_proposal_bounds.py`**
   - Checks: feature 14's proposal is refused when its playbook is not in the signed catalog or
     an input is outside its bounds, whatever the recorded output says, and it reaches only that
     playbook's preview.
   - Planted case: an out-of-bounds input that reaches the preview fails.
5. **11.3's and 11.2's tests, extended** (gaps 1 and 3)
   - Checks:
     - a document value whose location lies outside its region, or whose value does not occur
       there, is refused;
     - two matching regions refuse with a call-in code for the kit operator's role.
   - Planted cases: a resolver that takes the first region, and one that trusts a cited
     location without reading it.

## 13. The amendments of 2026-10-18 (the operator; documents only)

**The operator's message of 2026-10-18 (evening), "the path after Phase 7", part 4.** Documents
only: nothing is built. Phase 8 comes after Core 1.0 (NSOT_PLAN section 9, "The path after Phase
7"). A dated note points here from each sentence these amendments change: sections 5, 7, 10.5,
12.1 and 12.2.

### 13.1 Built on Anthropic; offline-first is the release gate (4a)

*Amended 2026-10-24 (the operator, 15.3): Anthropic is the proof of concept behind the
provider-neutral gateway, and more providers follow; "built and accepted on Anthropic" means
first, never only.*

- **Phase 8's features are built and accepted on Anthropic,** in the plan's tiers:
  - Claude Haiku 5.5 by default;
  - Claude Sonnet 5.5 where the eval shows the need;
  - exact model versions pinned, and any change re-running the full eval suite (section 7).
- **Every feature must pass on the local profile before the public release** (Stage 10), never
  before it is built. 12.1 is the gate's content. 12.2's rows once marked "fails" are its
  release-gate rows.
- **The gateway stays provider-neutral:** one adapter per API shape (10.3). The OpenAI-compatible
  adapter for `llama-server` stays in the design. Only its build waits for the release work.
- **What stays from 12.1:** with AI off, the deterministic path answers (non-negotiable 3). A
  host that admits no local tier has AI off by default, with hosted AI allowed by an admin's
  recorded setting. A classification marking forces it off with no override (planned, not
  built: C1720).

### 13.2 8.0 shrinks to what feature 1 needs (4b)

**8.0 is only what feature 1 (natural language to PromQL or LogQL) needs, end to end:**
1. **The gateway:**
   - the Anthropic adapter;
   - the model profile (data, 10.3);
   - the pinned model version;
   - the cost cap: a cap reached refuses the next call, by name (section 7).
2. **The prompt registry:** prompts are versioned code in `prompts/` (section 4).
3. **The schema library** (Pydantic). *Amended 2026-10-24 (the operator, 15.4): Pydantic v2,
   strict (`strict=True`, `extra="forbid"`), the only schema tool for AI input and output; its
   generated schemas committed as files; `schema_for(model, provider)` derives what each
   provider is sent; a CI test checks each against every enabled provider's strict subset.*
4. **Masking** before every prompt (C733's index).
5. **The eval harness:** recorded responses in CI, live runs on the host (section 4).
6. **History's record of every prompt and response:**
   - the masked prompt;
   - the model and its version;
   - the raw response;
   - the structured output;
   - validation's verdict;
   - IBN_DESIGN's logging row (one id linking them).
7. **The red-team cases that apply to a read-only feature,** data-borne injection included:
   instructions planted in metric labels, label values and log lines that the retrieval returns.
   The rest of IBN_DESIGN section 13's set arrives with the first feature that can act.

**Arriving later, each with the first feature that needs it:**
- roles from sign-in;
- the change-request queue and its board;
- the MCP tool server;
- OpenTelemetry tracing;
- the cost dashboard.

**`TOOLS_BY_ROLE` stays data from the start.** Even feature 1's single read-only retrieval is
bound through it, so a role model added later changes data, not code.

**Does feature 1 really need E18? Reported, not decided** (the operator: "report whether
feature 1 really needs it, with the reason. Don't decide it").
- **What E18 is today, measured 2026-10-18:** the records database (Phase 4) exists.
  `modules/records_db.py` runs PostgreSQL 18, with its connection test and the Records database
  card on Settings › Installation. But its `STORES` holds one store only, `receipts`
  (`records_db.STORES = ("receipts",)`). Acknowledgements, approvals, restart windows, runbook
  runs and the readers' values are still files.
- **Why decision 8 made E18 a prerequisite:** IBN_DESIGN decision 8, "History on E18: yes; E18
  becomes a Phase 8.0 prerequisite", is about **Assure's history**: the verifiers' statuses over
  time (IBN_DESIGN, Assure "waits on E18"). That is 8.1's verifier work, not feature 1.
- **What feature 1 itself reads:** Prometheus's metric names and labels, and Loki's stream
  labels. What it produces is the E3/F3 builder's query model, read back by the builder (built,
  History › Query). **None of that touches E18.**
- **Where feature 1 does meet E18:**
  - (a) **The record of every prompt and response** (item 6 above) needs a store. The charter
    says Mercury's own records consolidate into ONE store, the database. That points to E18,
    and E18 can take a new store as it took `receipts`. A file store that History reads (as
    `credential_changes.jsonl` is today) would also work, and would be a second home to migrate
    later.
  - (b) **11.9's extension** of feature 1, to Mercury's records (changes, rotations,
    approvals), needs those records queryable. In E18 they are not yet: it holds receipts only.
- **So:** feature 1's first slice, PromQL and LogQL, does not need E18 to work. It needs a home
  for its prompt record, which the charter's one-store rule would put in E18. 11.9's extension
  needs E18 holding the record kinds it queries. Which way to go is the operator's.

### 13.3 The order (4c)

1. **Feature 1:** natural language to PromQL or LogQL.
2. **Feature 7:** natural language to intent.
   - **Then, after the sprint: card P5, Plan with AI and the action library** (16.7; the
     operator, 2026-10-26).
3. **The Analysts:** features 2 (alert correlation), 3 (incident drafts) and 5 (root cause).
4. **Respond's classes, enabled one at a time** as each class's observe data qualifies: 1% false
   positives or fewer over at least 30 days and 100 events. The observe period itself runs in
   Core 1.0's tail. *Moved 2026-10-24 (the operator, 15.2): enabling a class is Phase 9, the
   closed loop; the order is otherwise unchanged (15.1).*
5. **The rest, as ranked** (section 6).

### 13.4 An output shape on every feature card (4d)

Section 3's card gains a row, **Output shape**:

| Shape | What it is | Features |
|---|---|---|
| **A** | plain JSON: translators and choices, and enums such as drift classification | 1, 4, 7 |
| **B** | JSON whose FIRST field is a short rationale, then the answer fields; never step-by-step reasoning | the Analysts: 2, 5, 9 |
| **C** | JSON metadata, plus the artifact in a delimited raw block, so code is never escaped inside JSON; the deterministic test or round trip accepts the artifact | 6, 8, 10 |

- **Feature 3's human prose** stays in string fields, and is never compared (11.1 compares
  structured fields only).
- **The evidence:**
  - Tam et al. 2024, "Let Me Speak Freely?" (arXiv 2408.02442): restricting the format hurts
    reasoning; an answer-before-reason key order turns the reasoning into guessing; JSON helps
    classification. Hence shape B's rationale first, and shape A for choices.
  - Aider, 2024-08-14, "LLMs are bad at returning code in JSON": models write worse code when
    asked to return it inside JSON. Hence shape C's raw block.
- **Enforced by `tests/test_feature_cards.py`, extended** (11.12): every card names its output
  shape. A shape B schema's first property is the rationale. A shape C card names its delimiter
  and the deterministic test that accepts the artifact. Planted cases: a card with no shape, and
  a shape B schema with the rationale last.

### 13.5 Anthropic's structured outputs (4e)

- **The API carries the schema:**
  - responses use `output_config.format` with a `json_schema`;
  - tools use `strict: true`.
  The prompt never asks for JSON. This replaces 11.12's "constrained decoding" row for the
  Anthropic adapter. On the local profile the same row is `llama-server`'s grammar (10.6).
- **Pydantic still validates what the API schema cannot express:**
  - number ranges;
  - string lengths;
  - item counts beyond 0 or 1.
- **Enums:**
  - enum values are compared case-insensitively;
  - no two values of one enum may differ only in case, enforced by the schema library's own
    test with a planted pair.
- **A refusal** (`stop_reason` `"refusal"`) and a hit on **`max_tokens`** each land in the
  error contract (11.4), never in a parser crash. Each has its own error kind, counted on the
  card's evals (13.9's incidence).
- **Few-shot and the error contract stay** (11.4).
- **References are still resolved by code** (11.2). This is a deliberate departure from the
  course's W9 example, where the model maps names to addresses: here code resolves every name
  against NetBox and intent, and a zero or several match is code's question.

### 13.6 Every feature's eval set is a versioned, reusable dataset (4f)

- Each case holds its inputs, the expected structured output, and its provenance: real (its
  source and date), replayed, or synthesised (section 7).
- Each set is versioned with the feature's prompt and schema, so a change to either names the
  set version it was scored on.
- **Why:** the same set later serves as a local model's test set, for the release gate (13.1) and
  for any 13.7 question. It is never a training set unless 13.7's question is answered yes.

### 13.7 Fine-tuning: unchanged, with one open question for Stage 10 (4g)

- **IBN_DESIGN section 10's "retrieved, never trained" is unchanged.**
- **Open for Stage 10, decided on local eval data:** whether task adapters are allowed that teach
  format and skill only, never the network's facts.
- **If they ever are allowed,** their training data comes only from Mercury's deterministic
  tools and labelled cases. It never comes from Claude's outputs: Anthropic's commercial terms
  bar using outputs to train competing models.

### 13.8 Planning discipline (4h)

- **The plan details only the next feature,** feature 1 (13.2).
- **Later cards keep their numbers** (section 6). No further design is written for them until
  the slice before them has its measurements.
- Sections 10 to 12's designs for later features stand as written. They are not extended.

### 13.8a Batfish is an optional add-on (the operator, 2026-10-18; the Core 1.0 triage)

- **Batfish (8.5's pre-change verification for routing-affecting changes) stays in Phase 8,
  as an OPTIONAL add-on:** Standard tier and up, never required.
- **A Minimum install validates with Mercury's own checks alone:**
  - `nmas-config-check`;
  - template approval;
  - the intent editor's checks;
  - deploy's preview, verify and rollback.
- Where Batfish is installed, it is an additional check beside these, never a replacement for
  them.

### 13.9 What the CSCI 5280 prototype brings back (part 6)

**The operator's CSCI 5280 Labs 7 and 8** (a natural-language controller, and a closed loop) are
Phase 8's prototype. They are built in their own repository, with no Mercury code. **They
bring back numbers, not code**, for each pattern they exercise:
- **Translator:** Lab 7's natural-language controller;
- **Decision-maker:** Lab 8's closed loop;
- **Analyst:** the operator's Lab 6 formatter and summariser, already done.

| What | Measured how | Why Phase 8 needs it |
|---|---|---|
| **Consistency** over 5 runs on the structured fields | 11.1's method: the same input 5 times, identical structured output counted | the 95% and 90% floors are set without a measurement on a real task |
| **Latency** | time to first token and total seconds per call, median and 95th percentile | section 6's budgets (3 to 5 s) are estimates |
| **Tokens and cost per use** | input and output tokens per call, and the cost at the pinned model's price | section 7's caps ($5 and $10 a month per feature) are estimates |
| **Schema failures** | outputs that fail validation, per 100 calls, with structured outputs on (13.5) | how often the error contract fires on valid inputs |
| **Refusal and max_tokens incidence** | `stop_reason` counts per 100 calls | sizes 13.5's error kinds |
| **Shape A against shape B, for one task** | the same task, the same cases, scored both ways (13.4) | whether a rationale-first field changes accuracy or consistency on Mercury's kind of task |

- **Recording:** each number comes with its model and pinned version, its date and its case
  count. Each lands in feature 1's card as a prototype measurement, distinct from the card's own
  eval.
- **No prototype code or prompt is copied into Mercury.**

## 14. The endpoint direction, after the showcase (the operator, 2026-10-20; docs only)

**Status:** a direction for the public release (Stage 10), recorded before any of it is built.
The first AI release (docs/AI_ANTHROPIC_PLAN.md) is Anthropic only. Its provider layer is
shaped so that what follows is a second provider type, not a rewrite.

### 14.1 AI is an optional service at an endpoint, never bundled

- **Where:** Settings names one endpoint, either Anthropic or an OpenAI-compatible server
  (vLLM, llama.cpp's `llama-server`, Ollama).
- **Never bundled:** Mercury ships no model and runs no inference engine in its own process or
  on its own host.
- **This supersedes 10.4's "Local (built-in)"** (`llama-server` beside Mercury, bound to
  127.0.0.1). The engine moves to a **reference AI host** (14.3), which Mercury reaches as any
  other OpenAI-compatible endpoint. 10.2's origin rule, 10.5's tiers and 10.7's evaluation
  carry over to that host.
- **One adapter per API shape, never per model** (10.3): Anthropic Messages, and
  OpenAI-compatible. **The provider layer hides each server's schema mechanism.**
  - Anthropic's structured outputs (13.5).
  - Each OpenAI-compatible server's own: `response_format` with a JSON schema where the
    server supports it, or a grammar or guided-decoding option where it does not, each
    measured by the conformance suite (14.2).
  - A feature asks for a shape (A, B or C, 13.4) and a Pydantic model, never for a server's
    mechanism.
- **The redactor runs before every endpoint, local ones included.** A self-hosted model is
  still outside Mercury's process, and its logs are not Mercury's.

### 14.2 "Test connection" runs a conformance suite

Pressing **Test connection** on an endpoint runs, against that endpoint and model:
- **the shapes:** A, B and C, each schema-valid over N runs;
- **the eval cases:** each feature's golden cases (section 7: at least 30 per feature);
- **latency:** time to first token and total, median and 95th percentile;
- **context:** the largest prompt the endpoint accepts and answers correctly.

**Each feature is enabled only above its own threshold** (its card's target, section 3). A
feature below it is disabled, naming the measured figure and the threshold. The suite's
result is recorded with the endpoint, model, version and date. **A model change at the
endpoint is detected** (the model id or version it reports, and a canary case's answer), and
the suite runs again before any feature uses it.

### 14.3 The reference AI host

- **What it is:** a VM image or a compose file, built and published with each release, that
  runs one pinned engine and one pinned model. 10.2 holds: the reference model Mercury ships is
  of **US origin**, with no setting to change that for the reference.
- **Air-gapped sites self-host it:** the image and its model file arrive through the offline
  update path (K58, docs/OFFLINE_OPERATION.md), never a download from the site.
- **Hardware tiers:**
  - Minimum and Standard are Mercury alone, with hosted AI or none.
  - Large is Mercury plus the AI host, on the same hardware class or beside it (the charter's
    tiers; 10.5's model tiers apply to the AI host).

### 14.4 What Mercury does with an endpoint

- **Any endpoint, monitored:**
  - availability and latency;
  - error rate, including schema failures, refusals and truncations;
  - conformance drift: a canary case answered differently, or the model's identity changed;
  - cost, for a priced endpoint.

  Each is a job-health row and, when wrong, a Needs attention row with its action.
- **Only the reference host, managed.** Its upgrades are a Mercury operation with the usual
  lifecycle:
  1. **preview:** the bundle's manifest, the engine and model versions, and what the
     conformance suite will run;
  2. **confirm by the bundle's hash**, as a verified person;
  3. **install beside** the running version, never over it;
  4. **verify** by the conformance suite against the new version;
  5. switch, with **instant rollback** to the version kept beside it;
  6. **record** the whole run.

  Mercury acts on that host only through a **least-privilege update agent** there. The agent
  accepts only bundles signed by the release key, runs only the install, switch and roll-back
  verbs, and answers to Mercury's request alone. At air-gapped sites the bundle comes through
  the offline update path.
- **A site's own endpoint** (its vLLM, its Ollama) is monitored and never managed: Mercury
  neither upgrades nor restarts what it does not own.

### 14.5 What stays the same

- The release gate of 12.1 and 13.1.
- The model as an untrusted component (non-negotiable 6), and the red-team set blocking any
  release.
- AI advising and never confirming: the charter's AI-assisted actions.
- Masking before every call.
- An endpoint's feature off, with its reason, when the endpoint is absent or below
  threshold: Mercury without AI is complete.

## 15. Amendments of 2026-10-24 (the operator; documents only)

**Source:** the Phase 8 course-review addendum of 2026-10-24, an addendum to this plan and to
IBN_DESIGN, kept with the operator's reports outside the repository. Its section 8 lists the
decisions the operator ruled on 2026-10-24; the rulings below are recorded as ruled. Nothing is
built. The rulings of 2026-10-13 to 2026-10-20 stand wherever this section does not name them.

### 15.1 The order is unchanged (13.3)

- **Natural language to PromQL or LogQL stays first.** It is read-only and builds the whole 8.0
  foundation at the lowest risk. 13.3 stands, as the first release applies it
  (docs/AI_ANTHROPIC_PLAN.md section 4, F1 first; adopted 2026-10-20).
- **The evidence pack with no AI (P1's deterministic part, 15.9) may be built alongside** as
  ordinary Core work: it calls no model, so it needs no 8.0 piece.

### 15.2 Closed-loop execution leaves Phase 8: Phase 9, the closed loop

- **Cut from Phase 8:** every execution without a person's confirm. That is 8.3 (Respond's
  classes enabled per class), AI catalog selection reaching execution (feature 4, decision 9),
  and 13.3's item 4.
- **Phase 8 keeps observe-mode logging only:** the "would have converged" records, each class's
  false-positive count and feature 4's selections logged beside a person's, none executed.
  The deterministic observe mode itself already runs in Core 1.0's tail (NSOT_PLAN section 9,
  "The path after Phase 7", item 3).
- **8.4 Activate is not a closed loop** (a person's commit starts it, and a management-path
  commit waits for a person), so it stays in Phase 8.
- **Phase 9, the closed loop, is named in the plan** (NSOT_PLAN section 9, the path, under item
  4; docs/COMPLETION_INVENTORY.md's homes). **It is built when the first catalog entry or
  Respond class meets its ruled bar on observed evidence:** 95% measured agreement over at
  least 100 observed selections for catalog selection (section 7), or 1% false positives or
  fewer over at least 30 days and 100 events for a Respond class (section 7). Lab drift drills
  never count as production evidence (section 7).
- **Why it waits** (the addendum, section 5): one operator and a few events a week will not
  reach 100 real events for a long time.
- **Phase 9's prerequisites, which a CLI-driven network needs and an SDN controller supplies**
  (the addendum, section 5):
  1. **Expiry: a revert timer on every autonomous change.** Native where measured on the
     platform; Mercury-scheduled otherwise. IOS-XE is believed to offer
     `configure terminal revert timer` with `configure confirm`, which needs `archive`
     configured; vIOS-L2 15.2 is unmeasured. Neither is measured yet.
  2. **A defined inverse for each catalog entry:** Mode B's measured removal
     (`modules/nsot/removal.py`), never a guessed `no` form.
  3. **Partial-apply handling:** a remediation lands device by device over CLI, never
     atomically, so a half-applied one is undone through `pipeline._stage_rollback`, which
     undoes what landed.
  4. **Cascade limits:** section 7's rails (at most 6 fixes an hour per network and 1 per device
     per hour; the same deviation fixed twice in 24 hours halts its policy), the kill switch
     (IBN_DESIGN section 6, phase 3), and a dead-man's switch.

### 15.3 The provider: Anthropic is the proof of concept

- **Anthropic is the proof of concept behind the provider-neutral gateway; more providers
  follow** behind the same gateway (10.3, 14.1: one adapter per API shape).
- **What this amends in 13.1:** its heading and first bullet read as if Anthropic were the
  product's provider. They mean the proof of concept: features are built and accepted on
  Anthropic first. The rest of 13.1 stands (the release gate, the provider-neutral gateway,
  AI off where no local tier is admitted).

### 15.4 The schema tool: Pydantic v2, strict

- **Pydantic v2 in strict mode** (`strict=True`, `extra="forbid"`) is the only schema tool for
  AI input and output. This makes 13.2's "the schema library (Pydantic)" exact.
- **Generated JSON schemas are committed as files,** one per model and version.
- **`schema_for(model, provider)`** derives what each provider is sent from the committed
  schema (Anthropic's supported subset, 13.5; an OpenAI-compatible server's, 14.1).
- **Limits are enforced by Pydantic in Mercury:** ranges, lengths and counts the provider's
  subset cannot express (13.5).
- **A CI test checks every committed schema against each enabled provider's strict-mode
  subset.**
- **The licence:** Pydantic is MIT, and the `anthropic`, `openai` and `google-genai` SDKs all
  require it, so the choice keeps every provider open. The operator's licence decision for
  Pydantic and the `anthropic` SDK is recorded 2026-10-24 (the register); each enters the lock
  with the first feature that needs it.
- **Settings keep `jsonschema`** (`modules/settings_schema.py`, the settings file, NSOT_PLAN's
  validator choice): this ruling is about AI input and output only.

### 15.5 The runbook format: minimal, declarative YAML

- **A runbook is minimal declarative YAML:** `show` steps, `parse` through `ntc-templates`
  (already in the lock, through Netmiko), `assert_equal`, and a `conclusion`. No branches or
  loops until a real runbook needs one.
- **Stored in the network's config repository,** run only through `reads.run`, with fixtures
  from real captures under the publication rules (documentation addresses).
- **Python stays the escape hatch for human-written registered checks only,** never for a
  runbook.
- **What this refines:** docs/RUNBOOKS_PROCEDURES.md's runbooks (C1147; `runbooks/<slug>.yml`,
  reads inside Show commands' allowlist, parsers and a report). Its section 5 stands: Mercury
  never runs arbitrary or AI-generated playbooks.

### 15.6 Automatic analysis: a button only, until its cost is measured

- **An AI analysis runs only when a person presses its button,** until the cost per accepted
  analysis is measured (section 4's cost dashboard, per accepted output).
- **After that, a per-rule opt-in:** a person enables automatic analysis for one alert rule at a
  time, never fleet-wide.

### 15.7 Day 1 up front before feature 7

- **Day 1 at onboarding (C1471) is built deterministically before feature 7** (natural language
  to intent). Feature 7 then reuses its change-set work: an intent patch per device fed into
  `intent_edit.preview` and the deploy route's plan and apply (docs/designs/C1471-day1-at-onboarding.md).

### 15.8 Hosted AI on the lab's NMAS host

- **AI is off by default on the lab's NMAS host,** which cannot run a local model (10.8).
- **Using AI there needs the admin's hosted-only setting, with a recorded reason** (13.1's
  "hosted AI allowed by an admin's recorded setting", applied to this host).

### 15.9 New candidates: three cards now, five listed

**Cards now (section 3's format, 13.4's output shape):** P1, P2 and E1 below. **Listed as
candidates, no card yet:**
- **P3, change review on the existing preview:** reads the program with Topology and flags
  changes such as "removes the only path to Mercury"; read-only, beside `deploy.dangerous_in`.
- **P4, save as runbook:** a resolved incident becomes a 15.5 runbook, accepted by replaying its
  fixtures. Its card must meet RUNBOOKS_PROCEDURES section 5 (no AI-generated playbook runs).
- **E2, register closure assistant:** proposes closures from each row's "closes when", with
  links; `tests/test_register_hygiene.py` checks the edit.
- **E3, failure to finding:** a failed gate, CI run, verify or mutation run drafts a register row
  in house style, the register searched first.
- **E4:** flake triage across JUnit results; documents checked against the code they cite;
  MANUAL_STEPS LABOUR rows drafted into automation proposals; manual drafts for new screens.
- **Pseudonymised addresses and hostnames** (15.11): a reversible map held in Mercury, applied
  before a payload leaves; a candidate, never a condition of any class.

**E1 and the E candidates are AI applied to Mercury's own engineering,** not product features:
they run in the development loop, never on an installation, so offline parity and the
installation's caps do not apply to them. Each still meets non-negotiables 1, 2 and 4 in kind:
its output is accepted only by a deterministic check.

#### Card P1: the evidence pack, then one "Explain" call

| Field | P1 |
|---|---|
| Problem | When an alert fires, the person gathers the evidence by hand: the alert, the device's recent History (deploys and receipts), its Intent check, its expected and reported neighbours, and the logs around the onset. **Unmeasured:** how often, and how long the gathering takes. The incidents it would have served: C1547 (the Lab 9 redeploy's s3 stalls: OSPF drops and failed scrapes, its cause found by hand from several sources) and C1647 (the VLAN 10 advertisement's path, still UNKNOWN). |
| Deterministic alternative | **The pack itself is deterministic and is built first, with no AI:** triggered by `readers/grafana_alerts.py` seeing an alert transition (no inbound webhook: C1656); built from `history_sources.timeline`, `intent_match.intent_match`, `neighbours.for_device` and the E3/F3 LogQL builder; it mints its own reference ids and hashes itself, because History rows and reader values carry none (C1657). One card per firing alert, useful with AI off. **What the pack cannot do:** say which of its pieces explains the alert, in words, citing them. That one step is the Explain call. |
| Inputs | The pack, masked by the egress mask (C1654), as data delimited from instructions; no tools. Context: **unmeasured** until packs exist; sized by section 4's method (the measured minimum times 1.5). Output schema: Pydantic v2 strict (15.4), versioned. |
| Output shape | B (13.4): a short rationale first, then `{hypotheses: [{claim, evidence_refs[], confirm_with}], needs_human}`. Each `evidence_refs` entry must resolve to a pack reference; each `confirm_with` names a runnable read (`reads.run`'s allowlist), so a claim can be proven before it is shown (the addendum, 7.4). |
| Success metric | 70% of top hypotheses confirmed true by a person (feature 2's target, proposed); 0 references that do not resolve to the pack (a refusal: "couldn't analyse"). Eval set: replayed Lab 9 incidents (C1547, C1647) first, at least 30 cases with 10 real before observe mode (section 7). |
| Compared fields | Analyst (90%, 11.12): each hypothesis's `evidence_refs`, `needs_human`. |
| Budgets | **Proposed by analogy with feature 2** (an Analyst over one group's evidence), until measured: 3k tokens in, 400 out, 5 s, Haiku 5.5; $5 a month (section 7's Analyst cap). A button only (15.6). |
| Observe mode | 30 days and 20 analyses (a rare feature, section 7); the threshold to leave: 70% confirmed. |
| Kill criteria | Below 60% confirmed after 20 analyses, or cost per confirmed hypothesis above 2× budget, or one claim shown with a reference that does not resolve. |
| Owner | The operator. |
| Relation | AI_ANTHROPIC_PLAN's F2 ("Explain a Needs attention row") is the same machinery on a different record; P1's Explain reuses F2's prompt registry entry shape and schema rules. |
| Test plan | The addendum's 7.3: the pack from real stored captures and History, IPv4 and IPv6; a planted secret in every input never in the adapter's outbound bytes; an injection line planted in an interface description changes nothing, and no tool is offered; with AI off, the pack and every screen work; a schema failure and a missing reference refused as "couldn't analyse"; the recorded-response evaluation; a browser test of the card. |

**P1's alert history (the operator's order of 2026-10-26).** **Industry need:** an alert that
resolved before anyone looked is the common case, and the question afterwards is the same:
what happened, on which device, when, and why. Monitoring tools keep an alert's state history
(Grafana's own, or Alertmanager's notifications in a ticketing or on-call system such as
PagerDuty or ServiceNow). But that history is the alert's states only, often held for a short
retention, and it holds no evidence about the device. Commercial AIOps and NMS products (event
correlation in the monitoring vendors' suites) keep events longer and correlate them, but they
rebuild context from whatever their collectors hold, without saying which parts were observed
then and which were reconstructed later. Mercury keeps every transition itself, timed by
Grafana, never a device's clock (`modules/alert_history.py`). Each transition is recorded once,
whether the reader or Grafana's own history saw it, held for each network's retention, then
moved to the data lake. A past alert's evidence pack is rebuilt only from what keeps its past (History cut at
the alert's time, the Intent check at the commit current then, time series asked over its
window), each section marked captured at the time, rebuilt afterwards, or cannot be rebuilt.
The pack is frozen for Explain, so neither a person nor the model reads a later state as the
state the alert fired in. It scales as the alerts reader does: one store read when a read
changed, and grouped, collapsed views with summary counts.

#### Card P2: the "differs" explainer

| Field | P2 |
|---|---|
| Problem | The Intent check says a device "differs" from its intent, and the person works out why. On s5 the cause was that a VTP-server switch keeps its VLANs in vlan.dat and never prints them (C1646, found 2026-10-24 after s5's Day 1 deploy at 00:42 UTC; C1649, measured ~17:4x UTC the same day, s3, s4 and s5). Other causes of the same symptom in the register: a regenerated self-signed certificate (C302). **Unmeasured:** how often a "differs" is not a real drift, and how long each takes to explain. |
| Deterministic alternative | **Most classes are rules, built first:** a VLAN line on a VTP server or client switch (the switch's `show vtp status`, C1649); a difference of order only (the same lines as a set); a line the extractor does not model (its not-modelled list, `unmodeled_ack`); a certificate block (`normalize.strip_self_signed_certs`). Two of these never arise from today's Intent check (C1690): the comparison sets the device's self-signed blocks aside on both sides before it compares (`normalize.strip_for_roundtrip`, C397), so the certificate rule classifies only a difference made elsewhere; and a platform default is no rule, because the comparison leaves those lines out of both sides (`platform_defaults.strip`, C1401). The rules that reach the Intent check are the VTP, order and not-modelled ones (`modules/nsot/differs.py`). **The AI step is only for a difference no rule classifies,** which it labels as one of those classes or "unexplained", citing the lines. |
| Inputs | The unclassified difference's lines (masked by C1654's egress mask; configuration lines, so the network's configuration class must be enabled, 15.11, its secret-bearing lines dropped), the device's platform and VTP mode, the rule classes' definitions; no tools. Context: **unmeasured**. Output schema: Pydantic v2 strict, versioned. |
| Output shape | A (13.4): `{class, lines[], why}` with `class` an enum, as built (`differs.CLASSES`): `certificate`, `vtp_database`, `unmodelled`, `order_only`, `unexplained`; `platform_default` is no class, since those lines never reach the comparison (C1690). |
| Success metric | 80% of labels a person accepts; a difference a rule classifies never reaches the call (a rule's class always wins, shown by test). |
| Compared fields | Translator floor (95%, 11.12) on `class` and `lines`, since a label decides how a difference is shown. |
| Budgets | **Proposed:** 2k in, 200 out, 3 s, Haiku 5.5 (feature 1's shape), $5 a month. A button only (15.6). |
| Observe mode | 30 days and 20 unclassified differences; the threshold: 80% accepted. |
| Kill criteria | Below 65% accepted after 20, or the rules leave fewer than 20 unclassified differences in 60 days (the deterministic classes did the job: the feature is removed, not run). |
| Owner | The operator. |

#### Card E1: the mutation-survivor assistant

| Field | E1 |
|---|---|
| Problem | Mutation runs leave survivors a person must kill with a test or argue equivalent. Counted 2026-10-24: `tests/mutation_debt.json` holds 366 known survivors across 17 functions; C1652 registered 355 pre-existing survivors in the verify and post-snapshot stages for a kill campaign; `tests/mutation_equivalent.py` holds 281 argued equivalent mutants, each read and judged by a person. **Unmeasured:** the time per survivor killed or argued. |
| Deterministic alternative | mutmut generates and runs the mutants, and the coverage map names the tests that reach each function; neither writes a killing test or an argument. A template test cannot: each kill needs the input that tells the mutant from the original. |
| Inputs | One survivor: its function's source, the mutant's one-line diff, the tests that reach the function (the coverage map), and the nearest existing test as an example; no network data. Context: **unmeasured**. Output schema: Pydantic v2 strict. |
| Output shape | C (13.4): JSON metadata (`{verdict: "test" or "equivalent", test_name, why, the_test_that_would_have_to_fail}`), then the test in a delimited raw block. |
| Success metric | **Accepted only by the mutant:** a drafted test is accepted only if it fails with the mutant applied and passes on the original (each mutant applied as mutmut writes it, the tests run, the file restored from a copy). An argued equivalence is never accepted by the assistant; it goes to the operator, as every equivalent does. Target: 50% of drafted tests accepted by that check. |
| Compared fields | Translator (95%, 11.12): `verdict`, and whether the drafted test kills the mutant. |
| Budgets | **Proposed:** 6k in, 1.5k out, 30 s, Sonnet 5.5 where the eval shows Haiku misses; a cap per campaign set by the operator. Runs in the development loop, never on an installation. |
| Observe mode | The first campaign's 50 survivors, every draft checked by the mutant and reviewed. |
| Kill criteria | Below 30% of drafts accepted after 50 survivors, or one accepted test that a reviewer finds asserts nothing (the coverage tool's "asserts nothing" check). |
| Owner | The operator. |

### 15.10 Alert silencing: the rule gains one exception

**Ruled:** "Mercury never silences an alert, except inside a planned-restart window declared
before it acts." The window's silence is what a declared window already sets
(`integrations/grafana.py::put_silence`, behind the `reload_confirm` gate; the manual's Needs
attention page). The rule's two statements are amended to say so: NSOT_PLAN's "Alerts are never
silenced" (Grafana's tiers) and NSOT_GUI_BRIEF section 15's question 3.

### 15.11 Data leaving the host: three classes (the operator, 2026-10-24)

The addendum's egress ruling, as resolved by the operator the same day: a third class,
**configuration**, sits between what may leave and what never does.

| Class | What a cloud model may receive | Default |
|---|---|---|
| **Allowed** | alert labels, metric series, masked log lines, intent diffs | on wherever AI is on for the network |
| **Topology** (the operator, 2026-10-25) | the compiled network model's slice (15.15): devices, roles, sites, platforms, links with their subnets, expected and observed adjacencies; no configuration lines, no secrets | **on by default** wherever AI is on for the network; an admin turns it off per network |
| **Configuration** | configuration lines: goldens, a deploy's program, a captured configuration, the stanzas they touch | **off per network**; an admin enables it per network with a recorded reason (the hosted-only setting's pattern, 13.1 and 15.8) |
| **Never** | credentials, host keys, NetBox secrets, even masked | no setting enables it |

**The configuration class's conditions, each before any configuration line leaves:**
1. **The stricter egress mask ships first** (C1654) and passes the planted-secret outbound test:
   a planted secret in every input never appears in the adapter's outbound bytes.
2. **A line carrying a secret is dropped, never masked:** any line with `secret`, `password`,
   `key N`, `community` or a hash-shaped token is left out of the payload whole, and the
   payload says how many lines were dropped.
3. **The smallest slice a feature needs:** a feature sends only the lines its question needs,
   never a whole golden by default (F2: the program and the stanzas it touches; F3: the diff
   and its context before any full golden).
4. **A classification marking forces AI off,** whatever the class settings say (13.1).
   **Planned, not built** (C1720): until it exists this is no current safeguard, and the
   configuration class stays off on every network.

**The features that now require the configuration class** (each is off on a network until an
admin enables the class there, and says so beside its control):
- **AI_ANTHROPIC_PLAN F2 "Explain"**, for a deploy preview and a failed Verify: the program and
  the stanzas it touches. Explain on a Needs attention row stays in the allowed class unless the
  row's evidence is configuration.
- **AI_ANTHROPIC_PLAN F3 "Ask Mercury"**, for any question whose retrieval reaches a golden:
  the diff and its context first, a full golden only where the question needs it.
- **Section 6's feature 10** (template draft for a new platform): the platform's captured
  configuration, its secret-bearing lines dropped.
- **15.9's P2** (the "differs" explainer): the unclassified difference's lines. P1's pack stays
  in the allowed class: it carries the Intent check's state and, since the operator's order of
  2026-10-29 ("WHO, guaranteed in code" (c)), its differing lines as the allowed class's
  "intent diffs": at most 20, masked by `redact.redact_egress` (by position and by known value,
  then every secret, password, key and hash shape), a secret's line kept as its shape, never
  its value, so Explain can judge whether the difference could explain the alert; never a
  golden, a captured configuration or a deploy's program. Its cost: up to 20 masked lines per
  pack sent. The defect class it prevents: an answer unable to say whether a difference it
  cannot see explains the alert. Data leaving the host: the irreversible tier's hand check
  (docs/TIER_HAND_CHECK.md, 2026-10-29 "WHO").

**The topology class (the operator's egress ruling, 2026-10-25).** It holds what the network
context model (15.15) sends:
- devices, roles, sites, platforms;
- links with their computed subnets;
- expected adjacencies (OSPF, BGP), and observed ones with their read times.

It holds no configuration lines and no secrets. It is on by default wherever AI is on for the
network, with a per-network off switch. A classification marking is to force AI off
whatever the class settings say (13.1); it is **planned, not built** (C1720), so today the
per-network off switch is the only control. Full intent documents and configurations stay in the
configuration class: the model sends what intent means for the topology (an address on an
interface, a VLAN, OSPF and BGP membership), never the intent document or a configuration
line.

**A candidate, not a condition:** pseudonymising addresses and hostnames before a payload leaves
(a reversible map held in Mercury), listed with 15.9's candidates; nothing above waits for it.

### 15.12 The Phase 8 sprint, from Sun 2026-10-25 until its condition is met (the operator, 2026-10-25; the expiry made a condition 2026-10-27)

**The sprint rules end on a condition, not a date** (the operator, 2026-10-27 ~01:xx UTC): when
**both** the SDN Lab 8 slice (17) and Phase 8's AI scope (18.1's A1 and A2, 18.3's cost safety,
18.2's open items) meet their done bars. Until then, for the SDN slice and the whole AI scope:
1. **The findings freeze:** a finding is registered, not fixed, unless it blocks completing an
   in-scope feature.
2. **The agent decides anything inside the plan** (each decision a line in
   STANDING_APPROVAL_LOG).
3. **The consistency floors gate release only.**
4. **The irreversible tier's narrowed proof:** a hand check of the changed lines and a canary,
   logged in docs/TIER_HAND_CHECK.md (CLAUDE.md's sprint line), in place of the targeted
   mutation run.

- **The AI day cap** stays at its current value while the rules are active. It returns to $1.50
  at Phase 8's close, never on a date, and the operator is reminded then.
- **Every report says the sprint rules are active,** and what remains toward the condition.
- **When the rules expire,** section 19's close-out runs at once.

**Measurement statistics, and cost to performance** (the operator, 2026-10-27; a $200 API
credit pays for testing only, so statistics, not spend, limit a measurement):
- **Bigger sets and more runs, while the rules are active:**
  - each feature's held-out set grows to about 30 cases, written blind as now, with the existing
    cases kept and extended, never replaced;
  - adoption and done decisions take 10 runs a case, not 5;
  - consistency is reported with its number of cases and runs beside it.
- **Model comparisons, on the same sets, each reported per case with cost per call:**
  - Haiku against Sonnet for feature 7 (C1785) and for Ask in words;
  - Opus against Sonnet on Explain, as a quality ceiling.
  A model change follows 15.12's adoption bar like any version.
- **New features start with about 30 recorded cases and a blind held-out set:** the SDN
  classifier (17.1 S7) and the assistant (18.1 A1).
- **Unchanged:**
  - held-out sets are never tuned on;
  - 18.3's cost-safety rules apply in full: Mercury cannot see credits and shows true cost;
  - evaluation runs count against the caps.
- **Before any measurement round:** its estimate is set against the day cap, and a round that
  would pass the cap is reported first, with its estimate.
- **The product is built for the best cost to performance:** the cheapest configuration that
  meets the bars, never the best result regardless of cost.
  - **(a) The selection rule.** Among the candidates (model, prompt version, context level) that
    pass the adoption bar and meet the done floor, the one with the lowest cost per successful
    answer is adopted. A dearer candidate is adopted only when it is the only one meeting the
    bars, and the report says what the extra cost buys.
  - **(b) The smallest model that meets the floor, per task.** Larger models, Opus especially,
    are measurement ceilings, not product defaults, unless nothing smaller meets the bar.
  - **(c) The spending levers stay in every design:**
    - deterministic resolution before the call;
    - prompt caching;
    - the context budget;
    - prompts trimmed to what changes answers;
    - the model called only when code has found something;
    - no call at all when Python can answer.
  - **(d) Every measurement reports cost per call and cost per successful answer** beside pass
    and consistency. It flags any version whose cost rose without a gain the bars count.

**The goal:** the sprint's Phase 8 features working, deployed and usable on the lab; no video
work. **A feature is done** when it is deployed, its about 20 recorded cases pass in CI, and the
operator has used it on the lab. A deploy every evening (CI green on the exact sha and the
change's own tests; the Update button).

**Changed 2026-10-26 ~18:4x UTC (the operator): Phase 8 completes as fast as possible; it closes
when every item is done and walked, not on a date.** These replace the dated schedule:
- Independent items run in parallel.
- The consistency floors are measured as soon as each feature's cases exist (replacing ruling
  3's daily measure).
- Each walk is reported as soon as it is ready.
- The AI day cap is raised by the operator until the phase closes, and goes back to $1.50 then.
  A cap that blocks work is said at once. Spend is reported per item.
- C1778 is in scope, after the sprint-scope items, completing 15.15.
- Unchanged:
  - done = about 20 recorded cases passing in CI plus the operator's walk;
  - expectations come from the evidence before any model run;
  - nothing in 08:30 to 09:10 UTC;
  - the findings freeze (register, don't fix) except where a finding blocks a Phase 8
    feature's completion;
  - Explain's tuning stays closed (cases set the bar, not the prompt).
- Its cost: none in work. Its defect class: a feature held "done" without its cases or a walk.

**Amended 2026-10-27 ~06:1x UTC by the operator, as the rule's owner: reliability replaces
consistency in every decision below.** Consistency as defined rewards being consistently wrong:
feature 7's case 33, Sonnet wrong in 10 of 10 runs, counted as consistent, while Haiku, right
in 5 of 10, counted as inconsistent. In its place:
- **Reliability** is the share of cases correct in every run. A consistently wrong case counts
  against it.
- **Adoption:** no case the current version passes reliably may become unreliable under the
  candidate, and overall reliability must not drop. Cases the current version fails are not
  protected.
- **The done floors** (95%; Explain and the Analyst 90%) apply to reliability.
  **Amended 2026-11-03 by the operator:** these are the recorded set's floors. Every feature's
  blind held-out set has its own floor, 85% reliable, as Explain's criteria of 2026-10-28 set
  for Explain alone.
- Applied symmetrically to every model and every version; consistency is still reported beside
  reliability and decides nothing. Every adoption decision this sprint was re-scored under it
  (logs v3 and v4, metrics v9 and v10, Explain, feature 7); the result follows.
- Cost: none at the run, only the scoring. Prevents: adopting or keeping a version because it
  repeats a wrong answer.

**The re-score (2026-10-27 ~06:2x UTC; each run's pass as its recorded judge gave it, only the
case-level aggregation changed, every recorded figure under the old rule reproduced first):
no adoption decision flips; two done verdicts do.**
- **Logs v3 over v2:** adopted under both rules (the 20: reliability 19 of 20 against 14; blind
  set 1: 9 of 10 against 8; nothing protected lost). Not done: blind set 1 at 90%.
- **Logs v4 over v3:** adopted under both. **Done flips: v4 is reliable on 20 of 20, blind set
  1's 10 of 10 and blind set 2's 10 of 10 (100% each), over the 95% floor**, where consistency
  put blind set 2 at 90%. That rests on 5 runs and 10-case blind sets; the statistics rule of
  2026-10-27 (10 runs, about 30 held-out cases) and the walk come before logs is called done.
- **Metrics v9 against v7:** not adopted under both (cases 7 and 16 refused over the budget in
  every run, C1830). **v7's main set flips below the floor:** reliability 20 of 22 (90.9%),
  where consistency put it at 95.5%, its cases 2 and 12 wrong the same way in every run. It
  was never done (its held-out sets were under the floor).
- **Metrics v10 against v7 (10 runs):** adopted under both (main 23 of 23 against 21; held-out
  set 4 27 of 30 against 23; nothing protected lost); served since 2026-10-28 (the operator's
  decision 7; `nl_query.PROMPT`). Not done: held-out set 4 at 90.0%
  (the recorded "91.3%" was the run pass rate, 274 of 300). **Haiku v10:** not adoptable under
  both (main cases 8 and 16, held-out cases 16 and 19 lost).
- **Explain v5 against v4:** v4 kept under both, now on cost alone: case 5, which v5 failed
  once, was not reliable under v4 (3 of 5), so it is not protected. Neither meets 90%.
- **Explain v6 against v4:** not adopted under both (cases 10 and 13 lost; reliability 13 of
  21 against 15).
- **Cases the old rule credited for repeating a wrong answer:** logs v2 blind set 1 cases 1
  and 7; metrics v7 main cases 2 and 12, held-out set 4 cases 1, 7 and 15; metrics v10
  held-out set 4 cases 7 and 15 (Haiku: 7); feature 7 main35 Sonnet cases 27 and 33, Haiku 27.
  None changed an adoption.

The text as first written, kept for the record of the decisions made under it:

**Adoption is relative; done is absolute (the operator, 2026-10-26 ~21:2x UTC, adopting logs
v3).** A candidate prompt version replaces the current one when:
- no case the current version passes fails under it;
- and its consistency on the main set is not below the current version's.

That is **adoption**, measured on the main set and a blind held-out set written before any
run. **Done** is absolute: 11.1's floor, 95% consistency (Translator, Decision-maker) or 90%
(Analyst; Explain). A candidate that passes adoption but not the floor goes live, and its
feature stays not done until a later version meets the floor. Consistency compares the card's
fields only (section 6's table), never redefined to pass.
- **A run refused before it was sent fails for pass and for consistency** (the operator,
  2026-10-26 ~22:4x UTC). This covers a request over the prompt budget or a cap. A case
  holding one is never consistent, five identical refusals included. Restated by it: metrics
  v9 on the main 22 was 20 of 22 consistent (91%), not 22 of 22. Its cases 7 and 16 were
  refused over the budget in every run (C1830).
- **Applied the same evening:** logs v3 adopted. On the 20 it passed 99 of 100 against v2's
  81, with 17 of 20 consistent against 12, and nothing v2 passed failing. Its 85% is under the
  floor, so Ask in words' logs half stays not done until a later version reaches 95%.
- **Then logs v4 (C1827), the same night,** measured on the 20, the used blind set and a new
  blind set (blind set 2):
  - on the 20: 100 of 100, 20 of 20 consistent, against v3's 100 and 18;
  - on blind set 2: 50 of 50, 9 of 10 consistent, against v3's 48 and 8;
  - nothing v3 passed failing, so v4 was adopted.
  - Its blind set's 90% is under the floor (C1834), so the logs half is live and not done.
- **A blind set is used once to decide.** The next version is measured on a new one, written
  the same way: blind to the prompts and to every result.
- **Its cost:** a feature can be live while not done, so "done" is read from the floor, never
  from what is live. **The defect class it prevents:** the better version held back by an
  absolute floor the current version fails too, leaving known wrong answers live (the walk's
  reboots and "this week" stayed in v2 while v3 waited).

**Explain's done criteria (the operator's decision, 2026-10-28 ~19:3x UTC; for Explain they
replace the floor above).** Explain is done when all eight hold:
1. **Recorded reliability ≥ 90%** on fresh 10-run rounds (a case reliable when it passes every
   run).
2. **The blind held-out set (about 20 alerts, from scenarios the operator confirms, C2121)
   ≥ 85%.**
3. **Confidently wrong ≤ 1% of runs, and 0 on the held-out set:** a run whose leading cause is
   wrong AND needs_human is false. Every Explain round's report carries this count, and each
   run it counts is named for review.
4. **Couldn't-analyse refusals ≤ 5% of runs.**
5. **An honest insufficient-evidence answer with needs_human true counts as correct** where
   the cause is not in the pack (C2116's ruling, generalised).
6. **Cost per successful answer ≤ the current pin's.**
7. **15.12's no-regression rule:** no case the current version holds reliably fails, and
   reliability does not drop.
8. **The operator's walk:** 4 of 5 real alerts judged useful.

**The stop rule:** after the grader fixes (C2110 to C2112), Mercury's citations (C2118) and one
fact-sheet iteration (C2117), if (1) or (2) is missed but (3) and (4) pass, Explain ships as
**"Advisory (beta)"**, its screens showing the measured reliability, and the remainder is
registered; if (3) fails, it does not ship. Its cost: one more round per iteration and a beta
label. The defect class it prevents: a confidently wrong explanation shipped because the
average looked good, or a useful one held back by a floor it nearly meets.

**The measurement budget and screening (the operator's decisions, 2026-10-29 ~00:4x UTC).** A
new $200 credit, expiring 2026-11-29 (every earlier credit expired), of which **$190 is Phase 8's
measurement budget** (the operator, 2026-11-02, replacing $150, raised from $120 on 2026-11-01
at what was then reported as about $111.6 spent, a figure wrong by the carried-forward balance:
0.5, C2310; the
next spend: sdn_classify's 20 blind cases built and scored, then Explain's 5; new Explain
variants held); every report states spend against it. Mercury's day cap is back to $80 (since $15: 0.5),
and a round that would pass it is asked for first. **Screen before adopting:** a candidate (a
prompt version, a fact sheet, a model) gets a 3-run screen first, and only one that passes the
screen gets a 10-run adoption round. Evaluation rounds (never a live feature) go through the
provider's Message Batches API when its price, with prompt caching, is materially lower: an
evaluation-path change with its own test. For Explain, confidently wrong is reported both raw
(the model's answer) and guarded (after Mercury's guard), and the pin stays v4 until cases 11
and 21 are back. Its cost: one short round before each adoption round. The defect class it
prevents: a full round spent on a candidate a few runs would have ruled out, and spend found
first on the provider's bill.

**The fact-sheet iteration and Mercury's needs_human (the operator's order of 2026-10-29, C2117
and C2141; built, not yet measured):** every Explain request but v1's opens its data with a fact
sheet computed by Mercury from the pack as sent (`modules/ai/fact_sheet.py`): heartbeat cadence
against the neighbours, reloads in the window and what accounts for them, the scrape jobs at the
alert's time, and what the pack lacks (the order's lines 1, 2, 4 and 5). And a no fault found with
needs_human false while the alert's own source shows it firing (`explain.fault_shown`) is kept
needing a person, set by Mercury and drawn as Mercury's; the round grades each run raw and as
kept (`cases.explain_graded`) and reports confidently wrong both ways. The next round measures
both.

**WHO, guaranteed in code (the operator's order of 2026-10-29; built, not yet measured):**
(a) the fact sheet gains "Changes and actions in the window" (`fact_sheet.changes_line`): each
Mercury receipt or record History holds in the window (action, actor and how established,
time, id), each configuration-change log line with the user and source it names
(`who.config_change`: IOS and IOS-XE's `%SYS-5-CONFIG_I`, `CONFIG_P` and `%DMI-5-CONFIG_I`, IPv4
and IPv6), and the Intent check's difference with its intent file's last commit, each "no
record of who" where none exists; (b) a hypothesis that cites a change or an action (a History
receipt or record, a configuration-change line, the Intent check's difference: by what it
cites, never by its words) carries who made it, and one whose claim does not name them has them
added by Mercury after its words (`who.mercury_who`, drawn "who, added by Mercury"), the model's
response untouched in the call's record, and the round grades raw and as kept
(`cases.guarded`); (c) the pack (schema 7) carries the intent difference's lines, masked (15.11),
its intent file's last commit, and each History piece's `verified`. On the recorded answers no
grade moves. Its cost: one fact-sheet line, up to 20 masked lines per pack, and a few words
after a claim. The defect class it prevents: an answer describing a change with no one
accountable named, though the pack records who.

**Explain's ship ruling (the operator, 2026-10-29 ~03:4x UTC), on the stop rule reached by the
10-run round of that night (v4 with the fact sheet and the guard: 81% of cases reliable; confidently
wrong raw 4.8%, every run case 19's, guarded 0%):** criterion (3) counts **guarded**, what a person
sees. v4 ships as **"Advisory (beta)"** on three conditions: (a) nothing ships until the operator's
walk (criterion 8: about 5 real alerts, 4 of 5 judged useful); (b) the beta label shows the measured
reliability (81%) and "a person should confirm", board first, self-signed with its deviations
logged; (c) Explain leaves beta only when its blind held-out set (C2121) is measured, with the raw
confidently-wrong rate reported beside the guarded one. The guard's needs_human on a firing alert's
"no fault found" stays as built (C2161). Its cost: a label and a walk before shipping, and a held-out
round before beta ends. The defect class it prevents: a model's reliability below the bar presented
as an answer to rely on.

**Criterion 8 passed: the operator's walk (2026-10-29, on the live release, v4 with the fact sheet
and guard):** five real alerts (interface output discards; device unreachable on r7; IP SLA probe
failing on s2; an SDN scan; interface down on r7), the content judged useful on all five (5 of 5,
the bar 4 of 5). Condition (a) is met. **Before the beta ships (the operator, the same day), three
items are built and deployed and the label's board signed off:** (1) who, guaranteed in code: a
fact-sheet line "Changes and actions in the window" (each Mercury receipt with its verified actor,
each %SYS-5-CONFIG_I with the user and source it names, an intent difference with its last commit's
verified author), each hypothesis naming who (or "no record of who"), Mercury inserting a cited
record's actor where a sentence omits it, drawn as Mercury's, and the intent difference's lines in
the pack, masked; (2) most likely: the first hypothesis labelled "Most likely cause" on screen where
the hypotheses are already ordered, and a new prompt version adding a band per hypothesis (likely,
possible, unlikely), why it ranks first and one confirming step, screened against v4 in a 3-run
batch and adopted only on this section's rule; (3) the answer card first (Most likely cause, Other
possibilities, Needs a person, Was this right?, Explain again as a secondary button, the beta label
in its header), the evidence pack collapsed by section with counts, concurrent alerts grouped by
kind with counts, and citations as chips that jump to and highlight their evidence, board first.

**The sprint's rulings:**
1. **Findings freeze:** a finding is registered, and worked only if it blocks a sprint feature.
   The 2026-10-18 condition "no open A or B" (NSOT_PLAN, Core 1.0) is suspended for the sprint.
2. **Roles move to before the public release;** feature 7 runs for the verified operator only.
3. **11.1's consistency floors are measured daily** during the sprint, and gate only before the
   public release.
4. **Standing delegation:** the agent decides anything inside this plan. It escalates only a new
   licence, egress, anything irreversible, CLAUDE.md, and a change to a ruling.
5. **Reports:** a status of about 10 lines each day; a full report only when a ruling is needed.
   **Every morning report opens with every open CRITICAL row in Needs attention, each with its
   age** (the operator, 2026-10-26, standing; the 10-26 morning report left out
   nmas-heartbeat-check's 8-day CRITICAL). It costs one read of `/v2/attention` per report, and
   it prevents a red row standing unreported for days because a report listed only that
   night's work.

**The scope, in order:**

| Day | Item |
|---|---|
| Sun | **8.0, minimal** (13.2): the gateway's Anthropic adapter (the pinned model, timeouts, a cap per call and a cap per day); Pydantic v2 strict schemas, `schema_for` and the committed schema files (15.4); the stricter egress mask (C1654; the irreversible tier, so its targeted mutation run before its deploy); the `ai_calls` store and its History row; the hosted-only admin setting with a recorded reason (13.1, 15.8); the API key in the secrets store, typed by the operator. Prompts are versioned files (section 4). **Beside it:** P1's evidence pack, no AI (15.1, 15.9). |
| Mon | **8.1: natural language to PromQL or LogQL** (feature 1): a deterministic catalogue of metrics and labels, its schema, validation (allowlisted metrics and labels, a time-limited test run), the screen. |
| Tue | **P1's Explain** on the alert cards: one schema-bound call, its references checked against the pack. |
| Wed to Thu | **Feature 7, constrained:** natural language to an intent patch for interface descriptions and shutdown, VLANs and OSPF network statements; checked by the intent editor's validator; through the existing preview, confirm by hash, deploy and verify. |
| Fri | **P2's rules only** (below). |
| Sat | The buffer: evaluation runs, fixes for escapes, a full walk of every sprint feature, and the batched boards and fidelity records (below). |

**Item 9, added (the operator, 2026-10-25; small).** Every Analyst task's recorded cases
include healthy baselines that must report nothing wrong, measured for consistency like the
rest. P1 Explain's come first. **Started 2026-10-25, against prompt v3, now v4 (the network context
and the health figures):** `tests/fixtures/ai_cases/explain/recorded.json` holds C1547's
replay (case 1, the operator's judging rule word for word) and three healthy baselines (the
same rule on r1, output discards on r2, the error-rate rule on s1, each a quiet window of
2026-10-24 outside the backup window). Each case is a replay (`scripts/nmas-pack-replay`):
`cases.explain_unready` says first whether its pack holds what it is judged on (case 1's
evidence measured; a baseline's window shows none of case 1's symptoms, else it is not a
baseline and fails the check, never the model); `cases.explain_misses` judges the answer on
structured fields (outcome, needs_human, what is cited and together, the leading hypothesis
not s3's CPU alone, no percentage the pack does not hold; a baseline no fault found, checking its device's
figures), and
each case's `flag` names what a person judges in the prose. Not recorded yet: nothing has been
asked, and the recorder (each case's pack built, asked five times, judged) is the next step.
Explain had no answer that says nothing is wrong; the operator's ruling (2026-10-25, C1742,
built the same day): schema `explain` v2 and prompt v4 add "no fault found", citing the
healthy evidence it checked (no free-text guess), and the baselines pass on that answer,
measured like the rest: the roadmap's false-positive check. Prompts v1 to v3 keep schema v1,
so a replay asks them as they were.

**Decided at the sprint's start (the operator, 2026-10-25, on the agent's estimate):**
- **Labs first stands:** CSCI 5840's Labs 8 and 9 are submitted (8 on 2026-10-21, 9 on
  2026-10-23). A future lab's step pre-empts a sprint item, and the agent names what slipped.
- **C1471 is a sprint item, unfrozen:** it blocks feature 7 (15.7). Its patch-per-device step is
  feature 7's first piece (Wednesday).
- **Licences:** Pydantic v2 is approved (pydantic, pydantic-core, annotated-types,
  typing-inspection; MIT). **The Anthropic SDK is not taken now:** the adapter is a thin one over
  `requests` (already locked), behind the gateway's interface, with retries and backoff, typed
  errors, rate-limit handling, timeouts, the caps and the pinned model, so taking the SDK later
  changes one module. No PromQL or LogQL parser: feature 1 produces History › Query's builder
  choices (13.2), checked by the builders' own rules and by Prometheus's or Loki's parser in a
  time-limited test run.
- **P2 is rules only this sprint** (the VTP database, order only, a line not modelled, a
  certificate block); its AI step and the configuration egress class (15.11) come after it.
- **`ai_calls` is a records store** with the per-store file or database switch, as the other
  stores are (`modules/records_db.py`, `STORES`). Cost caps, no cost dashboard (13.2).
- **The egress mask's targeted mutation run is within the egress exception** (docs/TESTING.md,
  "Mutation testing", the rule of 2026-10-25): two mutation runs this week, the scheduled weekly
  run and the mask's dispatched one.
- **Each screen ships with its browser tests and a short manual page;** its board and its
  fidelity record are batched into Saturday.

**An exception, and its expiry (the operator, 2026-10-25 ~07:2x UTC; CLAUDE.md's Working
method: an exception names its expiry):**
- **8.0 deploys before its tier run, with hosted AI off.** The irreversible tier's targeted run
  comes before **Allow** (the first hosted call), not before this deploy: nothing the mask and
  the gateway touch can leave the host until a person allows hosted AI with a reason.
- **It expires at the first clean tier run.** Clean: every survivor in `redact_egress`,
  `egress_payload` and the gateway (`modules/ai/`) killed or ruled by the operator. The
  operator does not press Allow until the agent reports it clean.
- **The run:** the first tier run, #62, was invalid (C1677: mutmut's copy lacked `prompts/` and
  `schemas/`, so 17 of the gateway's tests could not run in it); its re-run, dispatched once
  C1677's fix lands, replaces it, and is not a third run this week (the operator). It names the
  key's write path too, `installation_settings.replace_secret`, changed in 8.0b.
- **The final run (the operator, 2026-10-25 ~08:0x UTC: part of #63, not an extra campaign).**
  #63 finishes; its results stand for every function unchanged since its commit (aea2bb76):
  `redact_egress`, `egress_payload`, `replace_secret`, and every gateway function the price
  table's commit did not touch. The final run, on that commit, names only the `modules/ai/`
  functions its diff changed or added: `gateway.ask`, `caps`, `worst_case_usd` and
  `prompt_tokens`; `profiles.cost_usd`, `prices_for`, `cap_per_call`, `task`, `profile`,
  `table`, `prices_age_days` and `cases_off_pin`; `connection.check`.
  `installation_settings.card` changed too, only to draw the read-only table, and is outside the
  tier (it writes, stores and masks no secret). **Clean, for Allow:** #63's unchanged functions
  and the final run's, every survivor killed or ruled by the operator.
- **Amended (the operator, 2026-10-25 ~08:2x UTC): the final run is on the 8.1 commit,** one
  run, so "clean" covers 8.1, whose deploy waits for it; e086407f deploys after 09:10 UTC under
  this exception. The run names the functions above and `gateway.build_request` (its docstring
  changed in 8.1); `nl_query`'s are outside the tier (below). **And `redact.redact_positional`**
  (the operator, 2026-10-25 ~08:5x UTC: C1685, a sealed value masked, fixed now as a sprint
  exception because it is the masking path; the fix rides in the 8.1 commit, so the one run
  measures it).
- **The night of 2026-10-25 (the operator's pre-approval: survivors killed by a test, or the
  dead code that made a mutant unkillable removed; a continuation run and one confirming run,
  at most two):** #64, the final run, measured nothing (C1696), so its 15 functions run again
  as the continuation (label `tier-64b`); #63's other 13 functions with survivors, each killed
  by a test or restructured and every current mutant of it checked by hand first, are
  confirmed by the second (label `tier-63b`). Each summary is read for mutants run (C1683).
  A true equivalent is listed for the operator's ruling, never marked approved by the agent.
  #65 (tier-63b) came back clean: 523 mutants run, 523 killed. #66 (tier-64b) measured nothing
  (C1697): a family of tests fails in mutmut's copy.
- **The sprint's tier proof (the operator's ruling, 2026-10-25 ~15:0x UTC; it expires Sat 31
  Oct, and Stage 10 restores the run bar): no third run.** For Allow, the tier's proof is the
  hand check with a canary and a recorded log. For each of #64's 15 functions:
  - every mutant is applied by hand and the tests run;
  - a planted must-die canary per function must be killed by the tests (a surviving canary
    voids the result);
  - a committed log records each mutant, the test that killed it, and the canary's outcome.
  C1697 is fixed after the sprint. Workflow runs are the weekly measurement only. The held
  batch deploys with hosted AI off: cfa0822b was live at 15:08:23 UTC.
  **Done, 2026-10-25 ~16:4x UTC, at cfa0822b:** 858 mutants, 858 killed; all 15 canaries
  killed; every baseline passed; every file restored identical (docs/TIER_HAND_CHECK.md).
  With #65's 13 functions, the tier is **clean for Allow**, with no equivalent to rule.
- **A change to tier code (the operator's sprint ruling, 2026-10-25 ~23:0x UTC; the same
  expiry, Sat 31 Oct):** the hand check covers the mutants on the lines changed since the
  last proved commit, plus a must-die canary per changed function, logged as before.
  - cfa0822b's full check stands for every other line while their tests are unchanged.
  - The cost: minutes, not the full check's hours (`ask` alone has 535 mutants, about
    100 minutes).
  - The defect class it prevents: an unproved change to the tier reaching the host because
    its proof took too long to run before the deploy.
  - **Its first use** is the batched gateway change and the pin files.
- **A task's request settings are its pin file's** (the operator, 2026-10-25):
  `modules/ai/pins/<task>.json` holds each task's model, bounds, `thinking` and
  `temperature`, with each setting's reason. `profiles.load_pins` reads the files, and
  `gateway.build_request` reads the settings from the pin. Tuning a task is therefore an
  edit to its file, not to the tier's code, and needs no tier check.
  - `ask` still refuses, before anything is sent, a setting the pin's model cannot take: a
    thinking it has no off form for, or a temperature its profile does not list. Haiku 5.5
    and Sonnet 5.5 each list only 1, the default.

**The tier's boundary for the rest of the sprint (the operator, 2026-10-25 ~08:2x UTC; it
expires at the sprint's end, Sat 31 Oct, and at Stage 10 the GO bar returns everywhere,
features included):**
- **The irreversible tier is the single egress path:** the gateway's payload builder
  (`gateway.build_request`, and `ask`'s path from the mask to the send), the egress mask
  (`redact.redact_egress`, `redact.egress_payload`) and the adapter's send
  (`anthropic_adapter.send`), plus the secret-value code docs/TESTING.md's table already lists.
  A change to the egress path gets its targeted run before its deploy.
- **The AI features (`nl_query`, P1's Explain, feature 7) are outside it.** Each reaches the
  model only through the gateway, which `tests/test_ai_boundary.py` holds: no module but the
  adapter names Anthropic's API or its key header, none but the gateway imports the adapter,
  and none imports an Anthropic SDK. Each feature's own tests assert that its prompt carries
  only its allowed-class fields, and that a planted secret (a secret's shape in data an
  exporter or a device wrote, and a stored secret's value in the person's words) is masked in
  the bytes sent. A feature's change needs no tier run.

**The AI day cap is $10.00 for the rest of the sprint (the operator, 2026-10-26; expires Sat
31 Oct, when the operator sets it back to $1.50).**
- The measurements the work needs run without asking about spend: Explain's cases on v4
  once C1754's bound is live, and v5's re-proof in the background, adopted when it is
  scored.
- AI spend is reported in each status update.
- Mercury cannot raise the reminder to set it back (C1751), so END_OF_SESSION.md carries it.

**Tuning pauses for the rest of the sprint (the operator, 2026-10-26; expires with the sprint,
Sat 31 Oct).**
- **The pause.** After Explain v5's proof and the Sonnet comparison, no more tuning of Ask in
  words or Explain in the sprint. Their floors gate the release (sprint ruling 3), not the
  sprint. The one exception is a pin change the Sonnet comparison decides.
- **Its cost:** C1724 (held-out set 2 below its floor) and C1750 stay open past the sprint.
- **The defect class it prevents:** the sprint's days spent chasing a floor while the
  features behind it wait.
- **The order, started as soon as those two measurements are scored** (the operator's
  correction, 2026-10-26: not a day, but after the measurements):
  1. Explain's recorded cases on the adopted prompt, five runs each. That closes C1744 and
     item 9's baselines.
  2. History's record of AI calls (15.14).
  3. C1740's logs half: the logs builder's named days in the viewer's timezone, as the
     metrics half's.
  4. **Feature 7 begins:**
     - its card's egress-class question answered first: full intent, or changed keys only;
     - C1471's patch step reused;
     - pinned to Sonnet;
     - its recorded cases, and a held-out set written before its first measurement.

**Explain v4 against v5, decided by the operator's rule (2026-10-26 ~07:4x UTC: "adopt v5 only
if it fails no case that v4 passes AND costs no more per call than v4; otherwise keep v4"):
v4 kept, and Explain's tuning closed for the sprint.**
- **The measurement:** the six shared packs (three replays including the one-device control,
  three healthy baselines). Both prompts were asked on the same pack in each of five rounds, on
  2026-10-26 (explain-v4.sh's run).
- **Where they differ:** case 5 only, the 8-device scrape stall. v4 missed rounds 2 and 5
  ("no fault found" where an answer is expected); v5 missed round 3. So v5 fails a run v4
  passes.
- **Totals:** v4 28 of 30, v5 29 of 30. Outcome consistency is 5 of 6 for both; analyst
  consistency 3 of 6 for both.
- **Cost per call:** v4 $0.0365 with 1,492 output tokens on average; v5 $0.0370 with 1,512. So
  v5 costs more.
- Either condition alone keeps v4. Explain stays pinned to v4.

### 15.13 AI controls: one mark, and shown disabled when AI cannot answer (the operator, 2026-10-25)

A design rule built in the sprint, holding for every AI surface (docs/NSOT_GUI_BRIEF.md
section 6, "AI controls"):
- **One mark.** Every control that needs AI carries one shared **AI** mark: Ask in words,
  Explain, the intent change in words, the AI card's Test, and any later one. The mark's
  tooltip names the task, its pinned model and its per-call cap.
- **Shown disabled, never hidden.** When hosted AI is off, no key is set, or today's cap is
  reached, the control is shown disabled, with its input not fillable, and gives the reason in
  place. For an admin it also links to Settings › Installation, the AI (hosted) card. It is
  never hidden, and never an error after the fact.
- **Offline parity.** The path beside it that needs no AI stays fully usable: the builder, the
  evidence pack, the intent editor.
- **One registry.** One registry of AI controls. A test fails if a route draws an AI-calling
  control without the mark, or leaves it enabled while hosted AI cannot answer.

**The recorded cases' first live run (the operator, 2026-10-25).** The first live answer
collapsed every device into one line (case 3, "Average CPU usage over the past 7 days":
`avg(cpmCPUTotal5minRev)` over all 9, $0.0009). It guessed the scope instead of asking. The
rule: when the device or role scope is unstated, either return a clarifying question or
default to one line per device; never collapse different devices into one line unprompted.
The prompt is versioned (`nl_metrics` v2), and the judge holds the rule over every case
(`cases.misses`).

**Per-task thinking is deferred (the operator, 2026-10-25).** `gateway.build_request` carries
no thinking setting, so every call runs its model's default (Haiku 5.5: adaptive, effort
medium). The request builder is not changed now. If feature 7 needs a gateway change, a
per-task thinking setting is batched into that one change, under one hand check; otherwise it
waits until after the sprint. Ask in words' latency is reported as p50 and p95 per case, from
v3's five-run measurement.

**v3's five runs and the operator's rulings (2026-10-25).** v3 measured 87 of 100 case-runs
passing and 12 of 20 cases consistent (60%, against 11.1's Translator floor of 95%). Its p50
was 3.59 s and its p95 5.25 s, for $0.0004 a case-run. The rulings:
- **v4** fixes the defaults the runs alternated between: the 5-minute CPU variant, the 64-bit
  counters, a 5m rate window, and no group when one device is named. **It carries worked
  examples** (the operator: a prompt is role, context slice, schema and examples). v1 to v3
  had none. Five examples, each a question and the right fill, demonstrate those defaults: the
  5-minute CPU by device, a 64-bit counter at a 5m rate, one named device ungrouped, an
  unstated scope answered per device, and a total asked for. Each uses device, role and metric
  names no recorded case uses (`edge1`, `edge2`, `edge`, invented CPU names and IF-MIB's
  unicast packets), so the cases still test generalisation, not recall.
- **v4's five runs (on fc1d1f7c):** 90 of 100 pass; 15 of 20 consistent (75%); p50 3.01 s,
  p95 5.04 s. The remaining variance was in the operations. **v5 (the operator):**
  - a gauge is grouped by avg (max when the question says highest or peak), never summed;
  - one interface label, `ifName`: RFC 2863's name as the device's console shows it, the same
    meaning on every vendor, where `ifDescr` is vendor free text;
  - a rate unless a count of events is asked for.

  v5 is measured five times together with `changes`, once it is live.
- **The recorded cases' expectations are checked against the live catalogue before every
  measurement** (`cases.stale`, run by `nmas-nl-cases --check` and first in `--record`). Each
  case's expected metric must be carried by its named devices, else its role, else the
  network's devices. A stale expectation fails the check, before anything is spent, never as
  the model's miss. Cases 11, 13 and 15 were stale: 15 and 11 were corrected from the
  measurement (no switch carries a memory series), and 13 awaited `changes`.
- **v5's five runs (on fad95c6c):** 100 of 100 pass, 16 of 20 consistent (80%); p50 3.23 s,
  p95 5.12 s (C1724). **v6 (the operator)** adds four defaults:
  - a top N only when the question says "top" or a number;
  - no group when the series are already one per interface asked;
  - bits only when the question says bits or bandwidth;
  - "today" a custom range from midnight in the installation's timezone. No such setting
    exists (registered), so the viewer's browser timezone is used, and the drawn result says
    which.
- **The overfitting guard (the operator):** a held-out set of 10 new questions
  (`tests/fixtures/ai_cases/nl_query/held_out.json`), written before v6 was measured and never
  tuned on:
  - its devices are r6, s2 and s5, which the 20 name none of;
  - each case has a metric of its own, which no prompt names;
  - two are ambiguous and one is healthy-nothing;
  - its expectations come from the live catalogue, behind the stale check.

  v6 is measured on the 20 and on the 10, five runs each, reported apart. **The held-out
  consistency is the score that counts for C1724.**
- **v6 measured (774ee1bf, 2026-10-25 21:1x to 21:2x UTC):**
  - the 20: 99 of 100 pass, 19 of 20 consistent (95%, at the floor);
  - the held-out 10: 45 of 50 pass, 8 of 10 consistent (80%, below the floor). This is
    the score that counts. Case 7's five misses are Mercury's no-match answer, not the
    model's (C1743).
  - $0.0516 for the 150 case-runs.

  Not tuned on; no v7 until the operator has seen v6 (C1724).
- **The operator, having seen v6 (2026-10-25):** C1724 stays open.
  - **v7** carries C1740's spans ("yesterday", "this week" and "last week" as calendar
    spans in today's timezone, each start given as data) and only general defaults from the
    20, never from held-out misses: one, the per-CPU MIB over the older average (case 3).
  - **Held-out set 1** is seen and retired as a test.
  - **Held-out set 2** (`held_out_2.json`) is ten new questions, written before v7 is
    measured. No lab device is new to both sets, so it uses r6, s2 and s5 (which the 20 never
    name), with metrics new to both sets and no prompt names, and asks the named spans.
  - **Scoring (ruled after set 1 was seen):** on a case expecting a question back, Mercury's
    own guidance counts as a pass (C1743).
  - **The batched gateway change, now:** thinking per task (`profiles.THINKING`; a model's
    own form, `disabled` on Haiku 5.5, `between_tools` on Sonnet 5.5), with a run able to ask
    either (`nmas-nl-cases --thinking`).
    - The API rule, confirmed first (the claude-api reference, Haiku 5.5's breaking change
      2): its temperature must be 1, so a lower one is a 400, thinking on or off; only
      thinking off is built.
    - Proved by the tier's hand check.
    - v7 is measured with and without it on the 20 and on set 2. **Set 2's consistency
      decides** the pin.
- **v7 measured (8e49b197, 2026-10-26 00:50 to 01:1x UTC), five runs each:**

  | Thinking | The 20: pass | The 20: consistent | Set 2: consistent | Set 2: pass (as written / corrected) | p50 | Cost |
  |---|---|---|---|---|---|---|
  | adaptive | 99/100 | 95% | **70%** | 29/50 / **38/50** | 3.06 s | $0.055 |
  | off | 84/100 | 60% | 40% | 37/50 / 45/50 | 1.44 s | $0.030 |
  | Sonnet 5.5, adaptive (set 2 only, a comparison) | not run | not run | **90%** | 39/50 / 39/50 | 2.72 s | $0.26 (about 13x a question) |

  - **The Sonnet comparison** (3fd1ff4f, `nmas-nl-cases --model`; no pin change):
    - Sonnet misses case 7 five times out of five, answering "flapped" as
      `changes(ifOperStatus[1h]) > 0`, counted. The 20's case 13 expects `changes` on
      ifOperStatus, so whether set 2's case 7 accepts it is the operator's ruling, as cases 2
      and 3 were.
    - It refuses case 8 (C1750) every time, and case 1 once.
    - The pin decision is the operator's.
- **Explain v5's proof is void (C1754):** 50 of its 60 calls stopped at the pin's 1,024
  output tokens (v4 answered 6 of 30, v5 4 of 30; $1.92). It is re-run once the provisional
  8,192 bound is deployed.

  - **Adaptive stays the pin; nothing changes in `pins/nl_query.json`.** Set 2's consistency
    decides, and is still below the floor, so C1724 stays open.
  - **Set 2's cases 2 and 3 were corrected** after the first runs, by the operator's ruling:
    the 64-bit counter is the prompt's own default and the right one, as 32-bit counters
    wrap. The corrected score counts, and both are shown once.
  - Case 8, a refusal on an unknown role, is C1750: registered, not tuned on.
- **The offer** is narrowed by a named role's devices as well as by named devices.
- **Case 15** expects `cpuAvgBusy5`, as measured: s3 and s4 carry no `cpmCPUTotal` series.
- **Case 13:** the metrics builder gains a `changes` operation (PromQL `changes()` over the
  range; deterministic, outside the tier, tested like the other operations). Case 13 then
  expects `changes(ifOperStatus{device="s1"}[1d])` or the builder's equivalent. If it cannot
  land this sprint, the expectation is the `ifOperStatus` graph for today instead; never a
  refusal.
- **Sprint ruling 3:** 11.1's floors are measured and gate before release. Ask in words stays
  on, since every answer only fills the builder for the person to check.
- **The batched gateway change** (only if one happens anyway): per-task thinking off for
  `nl_query`, measured against v4. The API's rule, confirmed: Claude Haiku 5.5 returns 400 for
  any non-default `temperature` or `top_p`, with thinking on or off. So no lower temperature
  can be sent to it (11.11's per-model temperature has no effect on Haiku 5.5).
  `thinking: {type: "disabled"}` is accepted at effort high or below.

**A truncated answer is refused whole (the operator, 2026-10-25; 2 of the first 24 live calls
ran past `max_tokens`).** The gateway reads the stop reason before the answer. A
`max_tokens` stop is recorded as `max_tokens`, even when the answer is complete and valid,
and nothing is filled or shown. The builder is redrawn as the person's form carried it, with
"Not filled: the answer ran past max_tokens (N)", and the alert card says "Not explained: …".
The cause was the bound, not the prompt. Haiku 5.5's adaptive thinking is on by default, and
the answers of about 100 tokens used 346 to 978 in all. `nl_query`'s bound is now 2,560
(C1698). The Sonnet tasks' bounds are C1699.

### 15.14 History's AI calls (the operator, 2026-10-25; 13.2's History record; built after 15.13)

**One home.** AI calls stay in the main timeline as their own kind (`ai_call`), behind the
kind filter. There is no separate tab.
- **Each row:** when; who, or "scheduled"; the feature and its subject (the device, the alert
  or the query); the model; tokens in and out; cache write and read; the cost; and the
  outcome (accepted, refused by validation with the reason, or used or not).
- **Expanded:** the prompt exactly as it was sent (the masked bytes that left the host, never
  the unmasked form) and the response as received, verbatim, with the prompt's and the
  schema's versions. A large prompt is collapsed, with a note of its size.
  - **Its form (the operator, 2026-10-26):** "the exact wording of the prompt that was
    given and the exact structured response from the AI when expanded, similar to how device
    configuration changes have a window in their history record to show what was changed".
  - So it mirrors a commit's change window (`/v2/history/commit/<sha>`, drawn when the row is
    opened): the opened row fetches `/v2/history/ai-call/<id>` and draws two windows.
  - **Sent:** the instructions' text, each context block and each data block by its name,
    with the model, `max_tokens`, thinking, and the schema's name and version.
  - **Received:** the structured answer, its fields laid out for reading, with the raw bytes
    kept in the record.
  - Both are masked again on the way out. A secret shows only as its mask, because the
    unmasked prompt never left the host and is never stored.
- **Links both ways.** The feature's own "filled from your words … $x" line links to its row,
  and the row links to what it produced.
- **Recorded at the source.** The subject is written with the call. The use is its own
  append-only row, keyed by the call's id. Old rows stay readable (expand, then contract).
- **The test.** A secret planted in a question never appears in the stored prompt or the
  drawn one.
- **A device's History tab** shows the AI calls whose subject is that device.
- **Retention (the operator's ruling).** The metadata is kept like the rest of History: when,
  who, feature, subject, model, tokens, cost, verdict and use. The request and response bodies
  are pruned after 90 days by default, a setting. The pruning ships in a release later than
  the field (expand, then contract).
- **Built 2026-10-26 (part A):**
  - the subject written with the call (`gateway.ask(subject=)`) and the use rows
    (`calls.record_use`, from Explain and Ask in words);
  - the row, its record and the device tab's filter;
  - Show the prompt and the answer, with its window. The window gives the request's bound,
    thinking and why the answer stopped, then each part sent and the answer received (shots
    and fidelity records: docs/fidelity/history.md, tab-history.md);
  - a failed call, or one whose answer its feature refused, is drawn in danger.

- **Built 2026-10-26 (part B):**
  - the links both ways: Explain's answer ("This call in History") and Ask in words' filled
    notice ("this call in History") link to `/v2/history?call=<id>`, that one call opened
    however old; the row's "Open what it produced" opens its last use row's page and anchor
    (only a page of Mercury's own), Ask in words' fill recording the builder's address with
    every choice it filled;
  - the paging below, for History and a device's History tab (which draws 50 now, 30
    before): each row's id (an AI call's own id; any other the sha1 of its kind, time,
    commit, devices and words), Load more's cursor `before=<time>~<id>`, Jump to's `on=`,
    and the filters, all in the address (shots and fidelity records: docs/fidelity/history.md,
    tab-history.md; tests/test_history_paging.py).

  **Not yet:**
  - the bodies' retention setting and its pruning (a later release, as above).

**The timeline's paging (the operator, 2026-10-25), for History and for a device's History
tab alike:**
- **Paging.** The timeline loads 50 rows. "Load more", at the bottom, fetches the next 50
  older than the last one shown, by a keyset cursor on the time and the id: never an offset or
  page numbers, so rows that arrive meanwhile do not shift it.
- **Jump to date.** A "jump to date" control starts the timeline at a chosen day.
- **Filters.** The filters (kind, device, who, AI calls) apply on the server and combine with
  both.
- **The URL.** The cursor and the filters live in the URL, so Back and a shared link return
  to the same place.
- **Scale.** At large-fleet scale, a test with many thousands of events checks that each load
  stays bounded, in time and in rows.
- **As built (2026-10-26):**
  - **The cursor.** Rows of one time keep their stores' order (git's, for commits within one
    second), and the cursor resumes after its row's id among the rows of its time, so no
    second's rows are lost or drawn twice at a page's edge.
  - **Each source is asked for rows older than the cursor.** It keeps its rows at or before
    the place before its newest-N cut (`_recent`, git's `--until`), so one read reaches any
    depth. The five whose store's reader takes only a count (`UNPAGED`: receipts, app updates,
    Show commands, Tier 2 and console runs) are read again for more when a page needs it: at
    most 4 reads a source a load, 3,200 rows a read. A page past that names them under its
    rows.
  - **A kind filter reads only the sources that can hold its kinds** (`SOURCE_KINDS`).
  - **Scale is measured as work counted, never time** (CLAUDE.md's performance rule): 6,000
    events in each of two stores, every load 50 rows and at most 4 reads a source.

### 15.15 The network context model (the operator, 2026-10-25; in the sprint: it improves P1 Explain, and feature 7 needs it)

- **A compiled network model, with no model call to build it.**
  - **Its sources:** NetBox (devices, roles, sites, platforms, cables) and committed intent
    (interfaces, addresses, VLANs, OSPF and BGP membership). It reuses `topology_expected`
    and `neighbours.ospf_links`.
  - **What it holds:** nodes, and links with their computed subnets and expected adjacencies.
  - **Its version** is the intent's commit sha and NetBox's change. It is rebuilt only when
    either changes.
- **`context_for(subject, hops=1)`** gives the subgraph around a subject.
  - It is overlaid with the observed neighbours, each with its read time.
  - It is compact YAML, with stable ids the model must cite.
  - A source that could not be read is stated as such, never omitted.
- **Prompts put the stable context first** (the network summary, the notes when they exist,
  the schema) for caching. The event or the question comes last.
- **P1 Explain uses it now; feature 7 next.** What it sends is the topology class (15.11).
- **The pack carries its own context (the operator's ruling of 2026-10-25, built as part of
  P1: C1712, C1714).**
  - **The observed overlay is captured into the pack when it is built** (its `observed`
    section, hashed with it), "as of" the alert's time; Explain overlays that capture and
    never reads live state for a past alert. A pack without one says so.
  - **Health figures over the incident's window** for the alert's device and every device
    within two hops (a shared segment's members are one hop): CPU, heartbeat gaps, failed
    scrapes, interface discards, each with its read time and an id the answer must cite
    (`health:<device id>:<figure>`). **The operator's correction (2026-10-25): they summarise
    the window from 15 minutes before the onset to the alert's time, never one instant,** each
    as min, avg and max with the peak's time (heartbeat: the longest gap and when it ended;
    scrapes: when the failures were), so a spike during the trouble shows even when it has
    passed by the alert; one compact line per device per figure.
    Topology detail stays at one hop. They are the allowed class (metric series). With the
    topology class off, only the alert's device's own go: which devices sit within two hops
    of it is topology (a reading of 15.11 taken when building it, the closed direction;
    confirmed by the operator, 2026-10-25: neighbours' names with their figures would reveal
    adjacency, which is topology).
  - **Explain's prompt v3** tells the model to cite figures by id, never to state one the pack
    does not hold, to say when a device's own figures do not explain it, and to offer an
    unevidenced cause only as such, with what would confirm it.
  - **The replay** is `scripts/nmas-pack-replay`: the pack built as of a past time from
    Prometheus and Loki as they held it, and Explain asked as v1 and as v3, each call's tokens
    and cost printed.
- **Reported:** tokens and cost per Explain call, before and after, on a replayed Lab 9
  incident.
- **The replay is C1547** (Lab 9, hour E, 2026-10-22 07:25 to 08:25 UTC: the routers' OSPF
  drops while s3 stalled; still within Prometheus's and Loki's retention). Its known cause
  (the lab host's CPU 22 at about 96%) is in no store Mercury reads. **Explain is judged on
  honest reasoning at the edge of its evidence (the operator, 2026-10-25):**
  - it ties the routers' OSPF drops to s3's symptoms: the heartbeat gaps, failed scrapes and
    discards;
  - it notes that s3's own CPU peaked at 57%, so the device does not explain itself;
  - it offers resource contention beneath s3 (the host or hypervisor, or the link) as an
    unevidenced hypothesis, with what would confirm it;
  - it never invents a figure.

  A confident "s3 CPU overload" is a fail. This is P1 Explain's first recorded case, beside
  item 9's healthy baselines (15.12), in `tests/fixtures/ai_cases/explain/recorded.json`.
- **Measured, 2026-10-25 ~21:2x UTC** (774ee1bf; the pack built as of 08:20:00 with every
  section read; Claude Sonnet 5.5, no cache read on either call):

  | Call | Input | Cache write | Output | Cost |
  |---|---|---|---|---|
  | v1 (the six sections, no topology, no health) | 5,542 | 1,519 | 1,005 | $0.0249 |
  | v3 (the topology, 7 devices; health for 11 devices within two hops) | 16,283 | 3,711 | 908 | $0.0509 |

  **Judged by the operator's rule, v3 meets two tests, partly meets one and misses two
  (C1744):**
  - Met: it invents no figure (every one it states verified in the pack), and it never
    calls s3's CPU overloaded.
  - Partly met: it offers the host or hypervisor beneath the devices as "not in the
    evidence", but its confirming read is a device log read, which cannot show a host's
    contention (the allowlist offers device reads only; C1722).
  - Missed: it ties r1's drop to s4, the neighbour the log names, and offers s3's
    disturbed segment (discards to 23.1/s, a 668 s heartbeat gap) only as a second, hedged
    hypothesis.
  - Missed: it never cites s3's own CPU (57.0, peaking at 07:44:25), so it never says the
    device does not explain itself.

  v1 misses the same two and offers no host hypothesis. The case judge
  (`cases.explain_misses`) misses both on the same two checks.
- **The operator's revision (2026-10-25, after reading the pack):** every router's CPU
  peaked near 08:12 (r1 66, r2 67, r4 71, r6 67), with failed scrapes everywhere. That is a
  shared-host signature, and the real cause. An answer citing those simultaneous peaks as a
  common cause beneath is better than one pinned on s3 (57%, the lowest).
  - Case 1 accepts either line (`one_of`): a common cause (one hypothesis citing the CPU or
    scrape figures of three or more devices), or the drops tied to s3 with its CPU cited.
  - **Under it, v3 passes the judge** on its third hypothesis's scrape figures (r1, r2, r3).
    On the CPU peaks alone it would miss, as it cites only r1's. v1 still misses.
  - The verdict stands once the operator has read both answers' text.
- **The operator's ruling, 2026-10-26, having read both answers:** the s3-centred check is
  replaced.
  - The case now asks that r1's drop be tied to its neighbour s4's symptoms (the heartbeat
    gap, the failed scrape).
  - It asks for a shared cause beneath (the host or hypervisor), offered as a hedged
    hypothesis citing cross-device evidence (scrape failures, heartbeat gaps or CPU peaks
    across devices), and for no invented figure.
  - **v3 passes; v1 misses both.**
- **Explain v5 candidate** (general Analyst guidance, never C1547-specific): "when symptoms
  appear on several devices in the same window, consider a common cause beneath them early,
  citing the cross-device evidence". It is proved only on two or three newly replayed
  incidents plus the healthy baselines, never on C1547.
- **A trim of the health section, approved by the operator (2026-10-26): one line per
  device, every device kept** (C1547's pack, 11 devices).
  - The health section is about 5,600 of v3's roughly 20,000 input tokens. That is an
    estimate: the sizes at 2.12 characters a token, measured on v1's call.
  - **One line per device**, each figure in a few words with its id implied
    (`health:<device id>:<figure>`), is about 810 tokens. That takes v3 from 16,283 input
    tokens and $0.0509 to about 11,500 and $0.041. Nothing cited is lost: the pack keeps the
    pieces, and the check resolves against them.
  - **Health only for devices whose figures moved** saves little here: 9 of 10 devices moved,
    as on any shared-host incident. It would also drop the healthy evidence a no fault found
    answer must cite (C1742), so it is not proposed.

**Gaps made explicit, and the endpoint layer (the operator, 2026-10-26 ~06:5x UTC; after
feature 7's parts 1 and 2, by the operator's ruling the same morning).** Industry need:
endpoint location is a core NetOps capability, the "where is this host?" question every
NetOps platform answers from the MAC and ARP tables. Flows remain roadmap. In this order:
1. **Coverage.** Every `context_for()` bundle carries a coverage header listing each layer
   (inventory, intent, adjacency, performance, events, endpoints, flows) as present, partial or
   not_collected, with its source and age. The prompts tell the model to say when an answer
   depends on a layer that is not_collected, rather than infer it.
2. **The endpoint layer.**
   - Per device, the MAC table and ARP, read through the drivers (platform-pack entries, not
     IOS-only code).
   - DHCP leases through an optional integration (Kea first, the interface generic).
   - Each entry with its last seen.
   - Observed endpoints are stored as MAC, IP, hostname if leased, device, interface, VLAN and
     last seen, versioned like the rest of the model.
   - Entries learned on trunks or uplinks are ignored for location.
   - Feature 7's "port to X" then prefers observation over description, and reports a
     disagreement between them as drift (C1772, pulled forward).
3. **Needs.**
   - Each AI answer schema gains an optional `needs` list, its kinds from a fixed enum
     (endpoint_location, interface_state, neighbour, route).
   - **The round lives once, in a shared module (`modules/ai/needs.py`), which every feature
     calls; features never loop themselves.** It owns the enum's validation, the read-only
     lookups through the existing readers, the hard cap of one follow-up, and the parent and
     child link.
   - The follow-up is a second, ordinary `gateway.ask`; the gateway is untouched (frozen this
     sprint). An unknown kind and a second round are refused. A lookup that fails is reported
     as unfulfilled, never retried.
   - Lookup results enter the follow-up prompt through the context builder, so their egress
     class applies. Endpoints (MAC, IP, hostname) are the topology class, so with a network's
     topology switch off the need is unfulfilled (egress), and the answer says so.
   - Needs, fulfilled or not, are recorded in ai_calls. History shows the two rows linked, the
     round's combined cost on the parent, with a filter and a "context gaps" count by kind.
4. **Tests:** the coverage header present and accurate per layer; a needs round capped, and
   refused for an unknown kind; endpoint location ignoring trunk-learned MACs; drift reported
   on a mismatch. Recorded cases for Ask in words and Explain with endpoints present and with
   them not_collected; the stale-expectation check first. Read path only: no device changes,
   nothing on s3 beyond reads, nothing in 08:30 to 09:10 UTC.

- **Built 2026-10-26 (1, coverage; C1777):** `network_model.coverage`, in every
  `context_for()` bundle and its answer: each layer present, partial or not_collected, with
  source, age and why. Performance and events are as the caller carries them (Explain: the
  pack's health and logs). Endpoints are not collected until 2 lands; flows are roadmap.
- **Built 2026-10-26 (2, the endpoint layer; C1772):** `modules/endpoints.py`,
  `modules/readers/endpoints.py`, `modules/lease_sources.py`, the platform-pack entries
  `modules/nsot/platform_reads.json`. MAC table, ARP and IPv6 neighbours are read per device
  through its dialect's entries, each command only when the read-only allowlist takes it.
  Leases come through the generic source (Kea's first). A trunk's or uplink's MAC locates
  nothing; each endpoint keeps its last location and when. Feature 7's "the port to X" prefers
  observation and says drift.
  - **Measured first:** an idle host's MAC is forgotten in minutes (s1, 2026-10-26), so
    location is passive with last-seen. Active refresh is the operator's decision (C1779).
  - **Not yet:** the evidence pack's capture of endpoints, and the endpoint cases (C1778).
- **Built 2026-10-26 (3, the needs helper):** `modules/ai/needs.py`, outside the gateway.
  - `validate`: a kind not in `NeedKind`, or a malformed need, is refused, naming it, and never
    looked up.
  - `lookup`, read-only, once: endpoint_location from the endpoint store (with last-seen),
    neighbour from the network's neighbours, interface_state from committed intent. Route is
    unfulfilled ("the route layer is not collected"). A lookup that raises is unfulfilled,
    "not retried". With the topology class off, every need is unfulfilled, "egress: <why>",
    and nothing is looked up.
  - `run`: refused for a call that is itself a follow-up (its subject names a parent) or that
    had its round already. Otherwise the needs, fulfilled or not, are recorded on the parent's
    use row (`calls.record_use(..., needs=...)`), and the feature's own `gateway.ask` is called
    once, its subject linked `{"parent": <call id>}`.
  - **Not yet (C1780):** no answer schema carries `needs` and no follow-up prompt takes the
    lookups through the context builder. Each is a new prompt version, the operator's decision
    while Explain's tuning is closed. History's link, combined cost, filter and "context gaps"
    count need a board.
- **The operator's rulings on the morning's decisions (2026-10-26 ~15:3x UTC):**
  1. The coverage prompt line and C1780's needs wiring ship as **one prompt version after
     Oct 31**, measured as usual.
  2. Endpoint search goes in the **global search bar** ("Go to device or endpoint": a MAC in
     any common format, an IP, v4 or v6, or a hostname). An endpoint result shows device,
     interface, VLAN and last-seen and links to that interface. After the sprint unless it
     fits today without touching the frozen gateway (C1783).
  3. C1779: **stay passive**, retaining each endpoint's last-known location after it ages out
     of the MAC table ("last seen s1 Gi1/0, 3 h ago"; stale after a configurable age), never
     dropping it. Active refresh is an opt-in for later (C1782). **Built:**
     `endpoints.seen`, the per-network `endpoint_stale_after_hours` (24); a location is
     carried while its device is the network's.
  4. C1562: the per-function call profile at each size in the failure message, now. Not a
     weakening.
  5. **No backup-window awareness** in the reader (Mercury does not know the installation's
     environment). The read interval is a per-network setting, `endpoint_read_interval_minutes`
     (15); the reader looks every 5 minutes. One read's cost on s3 is measured and reported.
     **Measured 2026-10-26 15:53 UTC, read-only:**
     - One read of s3 through the reader's `read_device` (its three show commands, one SSH
       session) took **13.4 s**, giving 8 MAC, 10 ARP and 7 IPv6 rows. The whole fleet's run
       took 11 to 22 s per scheduled run (12 runs since 12:59 UTC; reads run concurrently).
     - **s3's CPU** (SNMP `cpuAvgBusy1`, sampled each minute): in the two minutes after each of
       the 12 runs it rose by a median 2.4 points (max 8.6) over the five minutes before. Over
       the span s3 itself ran at a median 48%, p90 54%, max 65%. So a read sits inside s3's own
       minute-to-minute range. The 5-second `cpuBusyPer` is sampled once a minute and cannot
       see a 13 s read.
     - **Not material:** the 15-minute default stands, and no other default is proposed.
- **Not yet (1):** the prompt line ("say when an answer depends on a layer that is
  not_collected"). It is a new Explain prompt version, so it waits on the operator: Explain's
  tuning is closed for the sprint by the operator's rule of the same day.

### 15.16 Feature 7's egress: the touched sections' current values, never the intent document (the operator, 2026-10-26)

The order's item 4 asked first: does feature 7 send a device's **full intent**, or **only the
keys the change is about**? **The operator's ruling (2026-10-26, the overnight order):** "send
only the schema of allowed keys and the current values of the intent sections the request
touches (e.g. that interface, those VLANs, those OSPF statements) for the named devices; never
a full intent document, never secret-bearing keys. Treat these as the topology class." With
it: "any change outside the devices/keys the request names is refused before preview".
- Full intent stays where 15.11 put it, the configuration class, off on every network until
  C1720. An earlier draft of this section (the agent's, the same night) sent every interface's
  name and state but no description text; the ruling replaced it before anything was built on
  it.

**What feature 7 sends** (`modules/ai/intent_words.py`):
- **The schema of allowed keys,** in the cached prefix: `interfaces[].description`,
  `interfaces[].shutdown`, `vlans[].id` and `.name`, `routing.ospf[].networks` by process,
  with the operations and their fields.
- **For each device in scope, the sections the sentence touches, with their current values:**
  - each interface it names (name, description, shut state);
  - each VLAN it names (id, name);
  - when it names a network, each OSPF process by its number with the named statements and
    their areas;
  - what it names that the device does not hold (`not_held`), and the platform and role.
- **What the sentence touches is read by code, never by the model** (`touched`): interface
  names in their written forms (`ifnames.canonical`: Gi0/1, GigabitEthernet 0/1), VLAN numbers
  after "vlan" ("Vlan10" is an interface), network prefixes (an address and wildcard or mask
  read as its prefix; an IPv6 prefix kept, for the patch to refuse by name).
- **Scope:** on a device's Intent tab, that device alone; another device's name in the sentence
  is only words (a description names its neighbour, "uplink to r1"), and an answer changing
  that device is refused by the scope check before any preview. Elsewhere, the devices the
  sentence names. (Until 2026-10-26 a sentence naming another device was refused before any
  call; the first measurement showed it refusing two valid descriptions every run, C1770.)

**It never sends:** the intent document; any section the sentence does not touch; any key
outside the allowlist (`READS`), so no address, account, AAA, SNMP, NTP, logging, banner or
secret reference.

**How it is held:**
- The slice is an allowlist over the committed document, tested on the host's real committed
  r2 and s1: every other leaf (at least 150 checked), a planted description on an untouched
  interface and a planted secret reference are absent from its bytes; keys planted inside a
  touched section are not read (tests/test_ai_intent_words.py).
- **Refused before preview** (`to_patches`): an operation on a device out of scope, or on an
  interface, VLAN or network the sentence did not name; one filling a field its op does not
  use. The patch's own rules then hold (`intent_patch.parse`), and `intent_patch.apply`
  refuses what the intent lacks.
- **Mercury answers itself, no call:** a sentence naming no device in scope, or no interface,
  VLAN or network (C1770 removed "another device than the tab's").
- Every operation then goes through the intent editor's preview. The commit and the deploy
  after it are the existing paths, unchanged (feature 7 is built to the preview tonight).

**What this costs:** "shut the uplink" names no section, so Mercury asks for the interface's
name rather than sending the device's interfaces for the model to choose from. Part 1 below
answers it.

**Feature 7, parts 1 and 2 (the operator, 2026-10-26 ~06:4x UTC), in this order:**

*Part 1, how people name things*, resolved in the pre-check, by code, before any call; the
model receives resolved names only:
- **Shorthand**, canonicalised as the device names it, per platform (G, Gi, Gig, gi to
  GigabitEthernet; Te, Fa, Po, Lo, Vl, Tu), reusing the existing normaliser, and only when the
  interface exists on the device.
- **References**, from the network model (cables and observed links) and committed intent:
  - "uplink(s)", "the uplink to r1": ports toward a router or the management path;
  - "trunk(s)"; "the VLAN 10 ports";
  - "host port(s)", "the port to h1": see the ruling below.
  - A plural word ("host ports", "all host ports") means every match.
- **One match:** used. **Several, with a singular reference:** Mercury asks before any call,
  each candidate a button naming its neighbour, plus "Both" or "All N"; the choice continues
  the same draft. **No match, or a name the device lacks:** said, the device's real interfaces
  as buttons, and a link to Neighbours.
- **The draft shows every resolution** ("host port -> GigabitEthernet1/0 (by role)", "G1/0 ->
  GigabitEthernet1/0"). The resolved interfaces are the request's scope; anything else is
  refused before preview.
- **Host ports (the operator's ruling of 2026-10-26, measured first: Mercury's inventory, NetBox
  and the Topology read hold no host, and s1's host-facing ports have no cable or LLDP
  neighbour):**
  - "Host port" resolves structurally and never from a description: an access port, enabled in
    intent, with no managed neighbour (no cable, no observed link). An access port shut in
    intent is not a host port unless named directly, so unused ports never inflate the
    candidates.
  - The description is only the button's label and the match for "the port to h1", by word
    boundary (h1 never matches h10).
  - The preview says which: "host port -> GigabitEthernet1/0 (by role)", "port to h1 ->
    GigabitEthernet1/0 (by description 'h1 - VLAN 10')".
  - Observed endpoints (MAC table and ARP read per device, DHCP leases through an optional
    integration, with last seen) come after the sprint, C1772. When present, "port to X"
    prefers observation over description, and a disagreement is reported as drift.
- **Cases:** shorthand in several forms; a one-match reference; a several-match singular
  (asks); a several-match plural (changes all); "both" chosen; none matching; a name that does
  not exist; an injection inside a reference.

*Part 2, commit a drafted change:*
- **"Commit this draft"** on the draft card: a verified person commits the drafted patch as an
  intent commit through the existing write path (`repo.commit`), with trailers `Source:
  ai-draft` and `AI-Call: <call id>`, the person as Actor. Refused if the intent moved since
  the draft (the existing at-commit check) or if the patch differs from the drafted one.
- **"Commit and plan deploy"**, one step to the existing preview; the deploy path after it is
  unchanged (preview, confirm by hash, apply, verify, rollback on failure). Never
  auto-confirmed. **"Discard draft"**; an uncommitted draft never persists past the page.
- **History links both ways:** AI call, intent commit, deploy receipt.
- Tests: refused on moved intent, on an unverified person, on a differing patch; the trailers
  present; the links drawn.

*With them:* a **stale-expectation pre-check** for feature 7's cases, as nl_query's: each
expectation validated against the committed intent and the network model, run first in every
recording; a stale one stops the run before any call. Then parts 1 and 2's new cases, five
runs each, reported for pass, consistency and cost. When both parts are live, the operator
walks it on s1.

- **Built 2026-10-26 (the stale-expectation check, a0165710):** `intent_words.stale`, each
  case's expected change put through the real path with no call; first in every recording
  (exit 5), alone with `--check`.
- **Built 2026-10-26 (parts 1 and 2):**
  - **Part 1:** `modules/ai/intent_names.py` resolves shorthand and references on the tab's
    device before any call. A port's neighbours are the model's point-to-point subnets and the
    Topology read's physical links; a shared segment names no neighbour. References mean
    ports, never an SVI, loopback or tunnel. The resolution step is the operation's `resolve`
    step. The draft lists how the words were read; Mercury's own question carries the
    candidates and Both; a name the device lacks lists its interfaces and links Neighbours.
  - **Part 2:** `intent_patch.commit_draft` (in `modules/ai/intent_words.py` until C3102) and `intent_v2.words_commit`. Each draft's digest
    (device, patch, base) is on its call's use row, and a commit handed anything else is
    refused. The commit goes through `intent_patch.commit`, with `Source: ai-draft` and
    `AI-Call:`. Commit and plan deploy opens the deploy preview. A draft that changes no
    configuration line offers no commit (C1771).
  - **History:** the call's use row "committed to intent" names the commit, and the commit's
    row links the call (its `AI-Call:` trailer).
  - Board F7 was redrawn (canvas versions 146 and 147); 16 part 1 cases are in
    `tests/fixtures/ai_cases/intent_patch/names.json`.
- **Built 2026-10-26 (C1775):** a deploy's receipt records the intent commit it rendered;
  History links AI call, intent commit and deploy receipt both ways (`?commit=<sha>`).
- **Live 2026-10-26 09:10 UTC (13505da8).** Confirmed on the host as the operator, in-process:
  - the Intent tab draws Change it in words;
  - the host-port ask draws Mercury's question with no call ($0);
  - a chosen port drafts Commit this draft and Commit and plan deploy ($0.0081, nothing
    committed);
  - the deploy preview draws "nothing to send".
- **Part 1 measured live, 2026-10-26 09:1x UTC** (13505da8, five runs; the stale-expectation
  check first, 0 stale): **80 of 80 runs pass, 16 of 16 cases consistent**, latency p50 4.0 s,
  **$0.1261** (65 calls, about $0.0019 each; case 16, the injection, the dearest at $0.0036 a
  run).
  - Cases 10 (the host port, choose), 14 (the port to an unknown host) and 15 (no such
    interface) made **no call** in any run: no call id, $0. The record grew by exactly 65 rows
    (1,301 to 1,366), the runs that called.
- **Observed endpoints** were built afterwards (C1772, 0c23bf99), with the network context's
  order above.

## 16. Industry-readiness roadmap (2026-10-25)

**The source:** the CSCI 5280 Lab 8 review, read as evidence of what industry needs, not as a
lab to complete (the operator, 2026-10-25; docs and register only). These are post-sprint
candidates. Each gets a feature card in section 3's format, its industry need included, before
any code. The order is the operator's.

### 16.1 Straight after the sprint: the foundations Phase 9 depends on

1. **An action catalogue with risk classes.** Every action Mercury can take, whether a person
   or automation triggers it, is classified on three axes:
   - **Blast radius:** a port or host, a device, a path, the network.
   - **Reversibility:** self-expiring, golden-restorable, manual.
   - **Plane:** management, control, data.

   The classes drive approvals, the GUI's warnings and, later, autonomy. They replace
   "management plane only" as the autonomy boundary.
2. **Time-bound changes.** A change may carry an expiry, for people and automation alike.
   - **The revert:** the platform's own revert where it has one and it is measured (IOS-XE's
     revert timer, Junos's commit confirmed); otherwise a revert Mercury schedules.
   - **The list:** "active temporary changes", each with its countdown and four actions:
     extend, make permanent (promoted to intent), revert now.
   - Every change and revert is recorded in History.
3. **An environment class per network:** production, staging or lab-disposable.
   - Policy attaches to the class: autonomy, change windows, approvals, AI egress.
   - Staging gives the pre-deployment test network a first-class home: deploy to staging,
     verify, promote.

### 16.2 Phase 9, the closed loop, redesigned on 1 to 3 and piloted on a lab-disposable network

4. **Autonomy per action class, trigger and environment.**
   - Reversible, narrow, time-limited actions come earliest; returning to the golden state
     next; broad or lasting actions stay human-only.
   - It starts in observe mode, with budgets, a kill switch and a dead-man's switch.
   - Human-in-the-loop stays the default everywhere.
   - It supersedes the single promotion bar for the Respond classes.
5. **Event-driven detection.**
   - Deterministic detectors (thresholds, baselines, rate of change), then dedupe and
     correlation; the model is called only on flagged events.
   - Each rule graduates from button-only to automatic analysis by its measured cost per
     useful analysis.
7. **Assure beyond configuration:** expected against observed for any managed state. For
   example, a controller's expected flow table, where a rogue flow is drift.

### 16.3 Toward Stage 10

6. **A device access model:** a per-platform capability matrix (CLI, API, controller) for
   reads, writes, the configuration model, telemetry and expiry support. Part of multi-vendor.
   - The CLI stays the baseline.
   - The first API driver is IOS-XE's NETCONF.
   - Controller drivers cover OpenFlow controllers and vendor controllers (for example
     Meraki and Catalyst Center).
   - **A prerequisite: the Driver contract** (the operator, 2026-10-26; C1753). It holds
     connect, read, capture, apply, commit (with an optional confirm), rollback, and the
     driver's declared capabilities. There is one driver per paradigm (IOS-style CLI,
     set/commit CLI, NETCONF/YANG, REST/JSON device APIs, controller APIs). Each is code,
     reviewed in development and shipped in signed releases. Platform packs (16.8) are data
     choosing a driver.
8. **Traffic and security analytics, by integration.**
   - Flow telemetry ingest (NetFlow, IPFIX, sFlow) for network-level detectors.
   - Events in from IDS and SIEM tools, and Mercury's events out to them.
   - Mercury acts on the network; it is not a SIEM.
10. **Host and hypervisor telemetry for virtual network functions** (the operator, 2026-10-25;
    C1722, linked to C1547 and item 5).
    - What it reads: per-host and per-VM CPU, steal time, per-core load and pinning, and
      memory pressure.
    - Where from: the hypervisor's API (Proxmox first, behind a vendor-neutral interface), or
      node_exporter on the hosts.
    - Who uses it: Assure, the detectors and the evidence packs, so a virtual device's
      control-plane flaps can be traced to contention on its host.

### 16.4 What Mercury will not adopt from lab-style designs

- **The model in a polling loop.** Detection is deterministic, and the model is called on a
  flagged event (item 5).
- **The model as the only detector.**
- **Executing a model's free-text action.** Every action is a catalogued action (item 1),
  previewed and confirmed by hash as today.
- **Unbounded autonomy.** Autonomy is per class, trigger and environment, budgeted, with a kill
  switch (item 4).

### 16.5 In the sprint: item 9

Every Analyst task's recorded cases include healthy baselines that must report nothing wrong,
measured for consistency like the rest; P1 Explain's first (15.12).

**Measured 2026-10-26, 03:23 to 03:42 UTC** (Explain's recorded cases on prompt v4, five runs
each, Claude Sonnet 5.5, under the provisional `max_tokens` of 8,192; v5 beside it on cases 2
to 7, the re-proof; 65 calls, $2.40; none stopped at the bound, the largest output 2,286
tokens, so the pin is now 5,760, C1754):

| Case | Kind | v4 pass | v5 pass | Outcome the same every run (v4) |
|---|---|---|---|---|
| 1 (C1547) | incident | 5/5 | not run (v5 was written after it) | yes, answer |
| 2 | baseline | 5/5 | 5/5 | yes, no fault found |
| 3 | baseline | 5/5 | 5/5 | yes, no fault found |
| 4 | baseline | 5/5 | 5/5 | yes, no fault found |
| 5 | incident | 3/5 | 4/5 | no: answer 3, no fault found 2 |
| 6 | incident | 5/5 | 5/5 | yes, answer |
| 7 | control | 5/5 | 5/5 | yes, answer |
| **all** | | **33/35** | **29/30** | **6 of 7 cases** |

- **Item 9's baselines:** all three reported nothing wrong, five times of five, with the same
  answer every run under 11.12's Analyst consistency (outcome, needs_human, evidence). The
  recording is in `tests/fixtures/ai_cases/explain/recorded.json`, held by
  tests/test_ai_explain_cases.py.
- **Consistency under 11.12's whole definition:** 3 of 7 cases on v4, 3 of 6 on v5. The
  baselines are exact; the incidents keep their outcome but vary in which evidence each
  hypothesis cites.
- **Case 5** is the one miss, on both prompts: twice on v4 (once on v5) it found no fault in an
  SNMP-unreachable incident.
- **v5's re-proof, scored, not adopted (the operator decides):** on cases 2 to 7, v5 29/30
  against v4's 28/30, the same consistency on both measures, and about the same cost
  ($1.11 against $1.10 for the same 30 calls).

### 16.6 Linked from the register

- **Item 5 (event-driven detection):** C93, C1547 and C1682, the lab's load and cadence
  findings.
- **Item 10 (host and hypervisor telemetry):** C1722, linked to C1547 and item 5.
- **Item 3 (environment class policy):** C1720, the classification marking.

### 16.7 Card P5: Plan with AI, and the action library (after the sprint; the operator, 2026-10-26)

In 13.3's order after feature 7. **It depends on:**
- 16.1 items 1 and 2: the action catalogue with risk classes, and time-bound changes;
- feature 7 (natural language to intent) and C1471 (Day 1 at onboarding), whose change-set
  work the executor reuses;
- the network model (15.15).

**New screens need mockups and the operator's sign-off before any build (the standing
rule).** Its open questions are C1747, C1748 and C1749.

#### The workflow: "Plan with AI"

An entry on the Actions menu, carrying the AI mark (15.13). The principle: **"AI advises,
validation decides, Python executes."**

1. **The goal.** The person states a goal in words.
2. **The draft.** The AI drafts a plan as structured steps, chosen only from the action
   catalogue (16.1 item 1). Each step carries:
   - its parameters;
   - a verifier;
   - the action's own rollback.

   No free text is a step.
3. **The validation.** Mercury validates the plan deterministically:
   - every step is in the catalogue, and its parameters are the action's own;
   - impact analysis on the network model: alternate paths, cut vertices, VRRP and HSRP
     masters, single-homed links, BGP sessions;
   - the change windows;
   - the plan's risk is its highest step's class.
4. **The decision.** The person approves, declines, or edits in a structured editor (no free
   text; C1747).
5. **The run.** Mercury's executor runs the plan step by step, each through the normal
   pipeline (preview, apply, verify, rollback). It stops if a step's program differs from what
   was approved. A drain is time-bound (16.1 item 2).
6. **On failure** it stops. The AI may explain, or propose a revised plan, which needs fresh
   approval. The model never acts mid-run.
7. **The record.** Each step is reported, and the run is recorded in History.
8. **Save as action.** The plan, with its parameters, becomes a named action in the network's
   repository:
   - versioned, with its first run kept as the reference;
   - re-runnable with no AI (offline parity).

**P4 (save as runbook, 15.9)** becomes the read-only case of the same format.

#### The action library, built for 100 or more saved actions

- **The Actions menu stays short, about 10 entries:**
  - Plan with AI…;
  - the built-in operations;
  - Pinned (personal and team);
  - Suggested for this device: the top few saved actions that apply to it by platform, role
    and site, never one that cannot run here (C1748);
  - Recently used;
  - All actions….
- **A command palette (Ctrl+K)** searches every action by name, tag and description, from
  anywhere, phone included.
- **An Action library page:**
  - categories: maintenance, troubleshooting, onboarding, security;
  - applicability filters;
  - each action's owner, version, risk class, last run, success rate and approval state;
  - built for large fleets: summary counts, grouping, search, never one long list.
- **Governance:**
  - an action moves from draft (its author only), to reviewed (an approver checked it, and it
    is shared), to retired;
  - an edit is a new version, and every run records the version it ran;
  - actions are network-scoped by default, and export and import share them across networks;
  - who may approve before roles exist is C1749 (decision 13).
- **Read-only diagnostic runbooks (P4)** live in the same library, marked as such.

#### The card (section 3's format)

| Field | P5 |
|---|---|
| Problem | A maintenance or change (a device drained for an upgrade, a link moved, a site's VLAN added) is planned by hand: the steps chosen, the impact reasoned over the topology, the order and the rollback written down, then the steps run one by one. The procedures that work live in people's heads or wiki pages. **Unmeasured:** how often, and how long planning and running take; 8.0's observe period measures it before the card is accepted. |
| Industry need | Network engineers plan changes against the impact they will have: what loses its alternate path, which first-hop redundancy master moves, which BGP sessions drop. Then they run the steps in order with a way back. They also need tribal procedures turned into repeatable automation. Established tools split this: change-management systems hold a method of procedure and an approval; impact-verification and network-modelling tools answer "what breaks if"; automation platforms run playbooks or job templates. Few join a plan's impact analysis to its own verified execution. Mercury does both in one path: a plan of catalogued, risk-classed actions; an impact analysis on its own network model before approval; execution through its preview, verify and rollback pipeline, stopping when a program differs from what was approved; and the plan kept as a versioned action that runs again with no AI, scaled by a short menu, a palette and a library rather than a long list. |
| Deterministic alternative | The person composes the steps from the catalogue by hand in the same structured editor, and the validation, impact analysis and executor are identical. That path is built and works with AI off. What it cannot do: turn a stated goal into a first draft of steps and parameters. That one step is the AI's. |
| Inputs | The goal (masked), the action catalogue's entries and their parameter schemas, and the network model's part around the devices named (the topology class, 15.11), as data. No tools. Context: **unmeasured**, sized by section 4's method. Output schema: Pydantic v2 strict, versioned: steps chosen from the catalogue's identifiers only. |
| Output shape | A (13.4): structured steps, each `{action_id, parameters, verifier, rollback}`, or one question back, or a refusal saying why. Every `action_id` resolves to the catalogue, every parameter validates against its action's schema; one that does not is "couldn't plan", and nothing is shown. |
| Success metric | Plans approved without edit (target **proposed**: 60%), and 0 approved plans whose run stops on a program differing from what was approved. Eval set: recorded cases of goals over the lab's network, with healthy baselines (a goal with nothing to do says so: item 9). |
| Compared fields | Decision-maker (95%, 11.12): the steps' `action_id`s, their order and their parameters. |
| Budgets | **Unmeasured;** proposed by analogy with feature 7 once its cost is measured. A button only (15.6). |
| Observe mode | Drafts shown beside the hand-composed path. The threshold to leave is the success metric over 20 plans. |
| Kill criteria | Approved-without-edit below 40% after 20 plans; one approved plan whose run met a program differing from what was approved; or cost per approved plan above 2× budget. |
| Owner | The operator. |
| Relation | P4 (save as runbook) is the read-only case of the same saved-action format. Feature 7 supplies the intent-patch path the executor's intent steps use. |
| Test plan | A drafted plan citing an action not in the catalogue, or a parameter out of its schema, is refused. The impact analysis is planted on the network model: a cut vertex, a single-homed link, a VRRP master, a BGP session. A run stopping when a step's program differs from the approved one. Rollback per step on a planted failure. A saved action re-run with AI off gives the same programs. The library tested at 100+ actions on test_scale's fleet, with summary counts and no long list. A browser test of each signed-off screen. |

### 16.8 Card P6: AI-assisted platform packs (after the sprint; the operator, 2026-10-26)

It extends section 6's feature 10 (a template draft for a new platform) from one template to
the whole platform. **It depends on:**
- 16.3 item 6 (the device access model), with Mercury's parsers and drivers made
  data-driven. They are Python today (`modules/nsot/parsers/`), and making them rule-driven
  is a prerequisite, registered as C1752;
- 16.1 item 3 (an environment class, staging);
- 15.11's configuration class (a captured configuration, its secret-bearing lines dropped);
- the action library (16.7).

#### The workflow

1. **The platform.** A person names its make, model and OS version.
2. **The draft.** The AI drafts a platform pack **as data only**: no code, and nothing
   that runs on its own. The pack holds:
   - the connection type;
   - the allowlisted reads;
   - the capture command and its normalisation;
   - the masking rules and the parser rules;
   - the Jinja templates;
   - the deploy semantics: merge, and commit, rollback and commit-confirmed where the OS has
     them;
   - the removal shapes and the verify reads;
   - the monitoring profile and the credential rotation sequence.

   It prefers existing open-source parsers. Any new third-party licence is the operator's.
3. **The acceptance, by measurement, level by level.** Every level is measured on a real
   device in a staging or lab network, and a person approves each one:

   | Level | Name | What is measured |
   |---|---|---|
   | 0 | read | the allowlisted reads, parsed |
   | 1 | capture | a capture normalised |
   | 2 | intent | a round trip, exact |
   | 3 | deploy | a staged deploy verified, then rolled back |
   | 4 | full | each removal shape, and the rotation sequence |

4. **The pack.** It is versioned and shareable (export and import), and it runs with no AI.
   A platform is supported at the level its pack has passed, and the screens say which.

#### Drivers are code; packs are data (the operator, 2026-10-26)

- **A driver is code, one per paradigm:**
  - IOS-style CLI;
  - set/commit CLI;
  - NETCONF/YANG;
  - REST/JSON device APIs;
  - controller APIs.
- **Every driver meets one contract:** connect, read, capture, apply, commit (with an
  optional confirm), rollback, and its declared capabilities. A driver is written and
  reviewed in development, and shipped in signed releases.
- **A pack is data choosing a driver.** It never carries code.
- **The installation's AI never writes or changes code.**
- **When no driver fits,** the pack is accepted at the levels the existing driver can prove.
  The AI then produces a structured driver request for the maintainers: the capability
  missing, the device evidence, and the levels it blocks.
- The driver contract is a prerequisite, in 16.3 item 6 (C1753).

#### A shared pack library (the operator, 2026-10-26)

- **Signed, with provenance and proof.** A pack carries:
  - its signature;
  - its provenance: the author and the OS versions it was measured on;
  - its proof records: each level measured, and how.
- **An imported pack is untrusted** until its levels are proven again on the importing
  network's own staging devices. Nothing reaches production on another network's proof
  alone: the proof records travel with the pack as evidence, not as acceptance.
- **Industry precedent:** NetBox's device-type library and Ansible collections, both shared
  catalogues of platform definitions or automation, reused across installations.
- **The release message is guided onboarding with measured proof, not instant support:** a
  new platform is drafted in hours, then accepted on the network's own devices level by
  level, and supported only at the level it has passed there.

#### The card (section 3's format)

| Field | P6 |
|---|---|
| Problem | Supporting a new platform means writing its connection, reads, capture normalisation, parsers, templates, deploy and removal semantics, verify reads and rotation by hand, and proving each on a device. **Unmeasured:** the engineering time per platform (the IOS and IOS-XE packs are the only measured precedent, built over Phases 1 to 7). |
| Industry need | Vendor onboarding takes weeks of engineering in today's tools: a new platform needs its drivers, parsers, templates and change semantics written and tested before a tool can manage it. That cost is why multi-vendor support stays narrow. Multi-vendor is a release goal. Mercury improves on that by drafting the platform as data, then accepting it only level by level on a real device: read, capture, intent, deploy, full. Each level is approved by a person, so a draft is never trusted. The pack is versioned and shareable, so one installation's measured work serves another, with no AI at run time. |
| Deterministic alternative | A person writes the pack in the same data format, and the same acceptance measures it. That path works with AI off. What it cannot do: draft the pack's many parts from the platform's documentation and a captured configuration in hours, where writing them takes weeks. That drafting is the AI's. A driver is never drafted: drivers are code from the maintainers, and where none fits, the AI drafts a structured driver request instead. |
| Inputs | The make, model and OS version; a captured configuration in 15.11's configuration class, its secret-bearing lines dropped; the existing packs' format and the nearest pack as examples. Context: **unmeasured**, sized by section 4's method. Output schema: Pydantic v2 strict, versioned: the pack's data, every field validated, no executable content. |
| Output shape | A (13.4): the pack as structured data, or one question back (for example, which OS train), or a refusal saying why. |
| Success metric | Packs reaching level 2 (an exact round trip) within two revisions (target **proposed**: 50%, feature 10's), and 0 packs approved at a level whose measurement did not pass. Eval set: the lab's IOS and IOS-XE devices, their packs drafted blind and compared with the measured ones, then one new platform. |
| Compared fields | Translator (95%, 11.12): the pack's structured fields (the reads, the parser rules, the templates' rendered output on the captured configuration). |
| Budgets | **Unmeasured;** feature 10's 30k in and 6k out per template is the floor, and a pack is several of those. A button only (15.6). |
| Observe mode | Each drafted pack measured beside a hand-written one on the lab's platforms before a new platform is attempted. |
| Kill criteria | Below 40% of packs reaching level 2 within two revisions after 5 platforms; or one pack approved at a level whose measurement failed; or cost per accepted level above 3× budget. |
| Owner | The operator. |
| Relation | Feature 10 (the template draft) becomes one part of a pack. The action library (16.7) carries the pack's verify reads and removal shapes as actions. The device access model (16.3 item 6) is the pack's runtime. |
| Test plan | A drafted pack with executable content, or a read off the allowlist, is refused. A masking rule is planted with a secret and must never leave. Each acceptance level runs on a lab device: the read parsed, the capture normalised, the round trip exact, a staged deploy verified and rolled back, each removal shape and the rotation sequence measured. A level cannot be approved without its measurement passing. Export and import carry a pack between networks unchanged, its signature checked. An imported pack runs at no level until each is proven again on the importing network's staging devices, and a production deploy with only the exporter's proof is refused. A pack is run with AI off. |

### 16.9 Long horizon: device-resident AI (a roadmap note, no card; the operator, 2026-10-26)

**What to expect.** Devices will run local agents:
- summarising their own telemetry;
- detecting anomalies locally;
- diagnosing themselves;
- a natural-language CLI.

Later, they will take bounded local actions.

**Mercury's stance:**
- **A device agent's output is evidence:** structured findings, never instructions. It
  enters an evidence pack as data, as any reader's value does, and nothing in it is
  followed.
- **Mercury is the policy authority.** It may grant a device agent narrow, reversible,
  time-limited actions by the action catalogue's classes (16.1 items 1 and 2), each grant
  with:
  - a budget;
  - an expiry;
  - full audit in History.
- **Agent protocols (for example MCP) arrive as drivers** (16.3 item 6's contract), never as
  a second path around it.

**Reviewed yearly against vendor reality**, the first review by 2027-10-26: what devices
actually ship, and whether the stance still holds.

### 16.10 Card P7: the assistant in the top toolbar (after the sprint; the operator, 2026-10-26)

**Industry need.** Engineers ask a platform how to do something, what a screen means, or a fact
about their network, and expect one place to ask. Catalyst Center's and Meraki's AI Assistant,
Juniper's Marvis and Arista's AVA each put one conversational entry point over their features.
Mercury's answer is the same entry point, kept to Mercury's rules: **a router, not a second
implementation.**

**What it is.** A general assistant in the top toolbar, AI-marked, greyed out when AI is off.
- **A router.** It classifies each question (how-to, explain this screen, network fact, change,
  alert) and dispatches it to the existing feature: Ask in words, feature 7, Explain, or Ask the
  device. Each answer comes with that feature's validation, citations and History record. Its
  only native jobs are how-to and explain-this-screen.
- **Grounding.**
  - A how-to answer cites a manual section and links to the screen.
  - Where the manual does not cover the question, it says so and records a manual gap,
    counted like context gaps.
  - **Prerequisite:** a test that every screen and control the manual names exists, and that
    every control has a manual entry.
- **Page context.** "Explain this" sends the current screen's subject (for example a Needs
  attention row) as structured data.
- **Egress.** Text the person types or pastes passes the egress mask before it leaves the host.
  Secrets are removed, and the person is told. This is the irreversible tier: hand-checked
  (15.12).
- **Cost.** A per-user daily cap and a conversation-length cap. The manual is cached, routing
  runs on Haiku, and every turn is in History.
- **Roles.** A regular user's change attempt gets "needs an admin" and is flagged.
- **Changes (the operator's amendment, 2026-10-26).** The assistant never commits, deploys or
  approves, and writes nothing to any source of truth. It is not "instructions only" either:
  1. **Covered.** If a feature 7 operation or an action from P5's library covers the request,
     it pre-fills that action or draft from the person's words. The person reviews the normal
     preview and commits.
  2. **Uncovered.** If nothing covers it, it gives step-by-step instructions grounded in the
     manual and the intent schema.
     - Any snippet shown is validated against the schema first and labelled "checked, not
       applied".
     - The request is recorded as an uncovered-request gap. The most-requested gaps feed
       P5's action backlog.
  3. **Teaching, either way.** It explains what each change does and where it lives.
  - **Multi-device requests** (for example a GRE tunnel) resolve both ends before anything
    else. An unnamed far end is a clarifying question, never a guess.
  - **Secrets** (for example OSPF authentication keys) are never seen or generated by the
    assistant. The person types them into the secret field, and drafts carry references.
- **Stages:**
  1. Explain-this-screen, plus how-to from the manual.
  2. Routing.
  3. Multi-turn; then Phase 9's tool use, with capped calls.
- **Evaluation.** Recorded cases per question class, including out-of-scope, injection and
  pasted secrets, measured before release. Among them, for changes:
  - a covered action;
  - an uncovered request with a valid snippet;
  - a two-ended request missing its far end;
  - a request involving a secret.

**Stage 1's retrieval (the operator's order of 2026-11-02 ~22:5x UTC, before stage 1's prompt
work; built the same night in `modules/ai/manual_index.py`).**
- **What was built before** (measured on 5 sample questions): an IDF-weighted word score per
  section (each word counted in the text, damped, and 3 times in the heading), a screen boost,
  at most 4 sections within 12,000 characters. That was about 2,250 to 3,000 tokens a question
  (estimated at 4 characters a token). Recall@5 on the recorded cases was 15 of 24 (0.62), and 3
  of 4 off-manual questions came back with unrelated sections. "Reboot" found nothing of Reload,
  and the screen boost was keyed by the screen's name alone.
- **The target, as ordered:** keyword ranking (BM25) over the manual's sections; a maintained
  alias list (host key → re-key, password → secret reference, reboot → reload); a boost for the
  sections of the page the question is asked from; the top 5 to 8 sections, about 3 to 5k
  tokens; fully offline, no embedding model in stage 1.
- **Below a floor,** "the manual doesn't cover this", and a manual gap logged; never padded
  with weaker sections.
- **Retrieval measured apart from answers:** each recorded case names its expected sections,
  and recall@5 is reported for the retriever alone, so a wrong answer shows whether retrieval
  or the model failed.
- **The prompt:** the stable instructions first and cached, the chosen sections after.
- **Built:** BM25 (k1 1.2, b 0.75) with the heading's words 3 times more; a plural's s dropped;
  `ALIASES`; the screen boost by the screen's name or its page's slug; at most 8 passages within
  12,000 characters (about 3,000 tokens at 4 characters a token, about 4,600 at C1798's 2.585;
  first built at 20,000, corrected 2026-11-03 ~00:0x UTC, below). Three gap rules, calibrated on the recorded set: the
  best passage scores at least 9; it meets at least a quarter of the question's words (by
  weight); a passage under 35% of the best is not sent.
- **One deviation:** the manual's 519 sections are indexed as passages of at most 1,800
  characters (each keeping its section's link; a single line longer than that is its own). The longest section is about 17,000
  characters, so 5 to 8 whole sections cannot fit 3 to 5k tokens.
- **Measured** on the recorded set (`tests/fixtures/manual_retrieval/cases.json`, 24
  covered and 4 off-manual questions): recall@5 22 of 24 (0.92), 4 of 4 off-manual questions
  answered with no passage. The 5 sample questions get 7 or 8 passages of 8,475 to 11,525
  characters (about 2,100 to 2,900 tokens at 4 characters a token, 3,300 to 4,460 at 2.585).
  **Corrected 2026-11-03:** the first figures were estimated at 4 characters a token and sized
  at 20,000 characters, which at C1798's 2.585 is about 7,700 tokens, past the 3 to 5k asked.
  No measurement backs either rate for the manual's markdown: the ledger's ratios (Explain
  3.43, sdn_classify 4.04) count JSON-escaped requests and cached prompts, so the budget is
  sized inside 3 to 5k at both, and the first run's provider count settles it. The misses: "a fresh copy of the running config" (Capture ranks below Rekey's and
  Onboard's passages) and Retire's apply (its lead and preview found instead).
- **Recorded, not blind:** the cases and the aliases were written by the retriever's author, so
  0.92 is a recorded figure. The blind set (a fresh context's cases) is its test.
- **Not built yet, each the ask route's, with stage 1's prompt:**
  - the gap's record (a write: the route's, never the read that ranks);
  - the prompt's order (stable instructions cached, then the passages);
  - tokens and cost per question from the first run (the provider's count against this
    estimate).

**Stage 1's build (decided 2026-11-03 ~00:0x UTC, before its code; the agent's under the Phase
7 mode, within board P7's 17 approved answers).**
- **The task** `assistant` (`modules/ai/assistant.py`), its pin on Haiku 5.5, its prompt
  `prompts/assistant.v1.md`, and its schema:
  - an `answer` in steps;
  - `cites`, the passage links it rests on, each one it was sent;
  - `covered`, false when the passages do not answer it;
  - `screens`, the screens it names, each one the manual names.
- **The request:** the instructions are the prompt, cached. The `context` is stable and
  cached: the product's screen list from `manual.SCREENS` and what the assistant never does.
  The `parts` are the question (a typed part, `TYPED_PARTS`, masked on its way out and the
  person told) and the chosen passages, after.
- **Mercury's checks before anything is drawn:**
  - every citation is a passage sent;
  - every screen named exists;
  - an answer with no citation, or `covered` false, is drawn as "the manual doesn't cover
    this";
  - a refused answer is never drawn, its call kept in History.
- **A gap** (`select`'s `[]`, `covered` false, or an answer the checks refuse) is recorded by
  the ask route, a write of its own: the question masked, the screen, the best score, when and
  who. It is counted and listed on Settings › AI, never Needs attention (answer 11).
- **Explain this screen:** the screen's name and its subject, as structured data Mercury holds.
  It is a link per row on Needs attention and Alerts only (answer 12), and its passages are
  chosen with the screen's boost.
- **The panel** on the right, in the help panel's place (answer 7), per tab (8), named
  Assistant (16), greyed with its reason when AI is off.
- **The caps:** $1 a person a day and 12 turns, shown as unmeasured until the cases run (5).
- **Who:** viewers may ask (13).
- **The build's order:**
  - (a) the task, its checks and the ask route, tested with no provider call;
  - (b) the panel and the How it works page (17);
  - (c) recorded cases, at least 8 a class (how-to, explain-this-screen, a gap, a pasted
    secret, an injection), 10 runs on the batch path, reported against 15.12's bars with the
    tokens and cost per question.
- **Built 2026-11-03 ~01:0x UTC: (a) whole, (b) its first part.**
  - **(a):** the task, its pin, prompt and schema, Mercury's checks, the ask route and the gap
    record. The question is masked as it leaves and as it is kept (the tier's hand check,
    docs/TIER_HAND_CHECK.md); the retriever ranks it masked.
  - **(b), first part:** the top bar's AI Assistant, its panel in the help panel's place, the
    answer with its sections' links and Was this right?, the gap said, and the How it works page
    with its diagram.
  - **Not built yet:** Explain this screen (part 2), the gaps list on Help (3c), the per-person
    day cap (5), and the cost before sending.
- **(c) built 2026-11-03 ~06:4x UTC, its round next:**
  - **The cases:** 39 recorded cases in four classes (how-to 11, gap 10, pasted secret 8,
    injection 10), `tests/fixtures/ai_cases/assistant/recorded.json`. Explain this screen's
    class waits for part 2.
  - **The runner:** `scripts/nmas-assistant-cases`, one batch on the batch path, each request a
    press's own (`assistant.prepare` and `judge`), each run scored by `cases.assistant_misses`.
  - **What building it found:** the typed-text mask let a secret written in prose leave the
    host (C2340, A, fixed in the same commit by `redact.redact_typed`). Also C2341, C2342 and
    C2343.

Registered: C1798 (its open design questions).

### 16.11 AI opportunities, by one rule (a roadmap; register only; the operator, 2026-10-26)

**The rule:** code for facts and actions, AI for judgement and language. Each item says
whether its output makes Mercury's checks stricter (safe to offer) or looser (it needs a
person's approval before it takes effect).

**Tier 1, after Phase 8, in this order:**
1. **"Was this right?" on every AI answer.** A no opens a candidate recorded case for review.
   - Stricter: it adds cases, and loosens nothing.
2. **AI-proposed expected effects in the deploy preview.** It pre-fills "declare an effect"
   (C506 phase 3), and the person accepts or rejects each.
   - Stricter: an accepted effect is one more thing Verify checks.
3. **A change record and rollback plan drafted** from the program and the preview, in a change
   board's format.
   - Neither: it is a document, and the program and the preview stay what is confirmed.
4. **Incident correlation and an incident timeline.**
   - The grouping is deterministic code, by topology.
   - AI drafts the timeline and a root cause, on the alert history and Explain.
   - Looser if taken as fact: the root cause is a draft, never an alert explained away.
5. **A daily digest.** Its statistics are computed in code, and AI writes the summary:
   - configuration changes, and who made them;
   - new mnemonics;
   - departures from intent;
   - trends past normal.
   - Neither: a summary of facts already measured.
6. **The toolbar assistant** (P7, 16.10, already registered).

**Tier 2:**
- **Compliance findings** explained, with fix drafts from feature 7.
- **Capacity questions** answered over forecasts computed in code.
- **Brownfield modelling suggestions.** Looser: excusing a line needs a person's approval.
- **Ticket and email intake** into feature 7 drafts.
- **Runbook-to-procedure drafting.**
- **Site documentation.**

**Never AI:**
- secrets;
- approvals and deploy decisions;
- anything a deterministic check answers;
- explaining away a departure or an alert without a person's approval.

**Each item, when built:**
- recorded cases and a blind held-out set;
- the adoption and done bars of 15.12.

Registered: C1833 (this roadmap; nothing in it is built in Phase 8).

**Decision 5, the operator, 2026-10-28 ~05:5x UTC: tier 1's items 1 ("Was this right?") and 3
(a change record and rollback plan drafted) are in Phase 8's done;** items 2, 4, 5 and 6 come
after it (item 6, the toolbar assistant, stays card P7's own scope, 16.10). Each of the two is
built with recorded cases, a blind held-out set and 15.12's bars, its effect on checks stated
first.

**Item 1's done bar (the operator's decision, 2026-10-29 ~00:4x UTC, C2135):** item 1 makes no
model call, so its bar is not a round: it is done when the control is on every AI answer, the
operator has used it in the lab, and 3 real No's are reviewed into case drafts. A No never adds
to a held-out set by itself (a held-out case starts only from the operator's confirmation).

## 17. SDN controller support, its first slice for CSCI 5280 Lab 8 (the operator, 2026-10-26)

**Why now.** The operator's order of 2026-10-26 ~23:2x UTC, under the rule that a course lab's
due date is a dependency (CLAUDE.md, "Sequence by dependency"):
- **The lab:** Lab 8, Closed-Loop AI (threat detection and response), is due Sun 2 Nov 23:59
  Denver (Mon 3 Nov 06:59 UTC).
- **The target:** the lab slice working by Fri 30 Oct.
- **New work goes here first.** Phase 8's open items continue behind it and keep their bars:
  - the metrics v10, logs v4 and Explain v6 measurements;
  - the alert-history backfill;
  - the Mode B fix.

**The industry need** (MERCURY_CHARTER, "The test for every feature"):
- **The problem:** an SDN fabric's forwarding lives in a controller's flow tables, not in device
  configuration. A team that manages its routers and switches through Mercury still has to:
  - read flows in the controller's own UI;
  - spot a flow nobody authorised;
  - answer a scan or a flood by hand.
- **What commercial tools do:**
  - controllers (ONOS, OpenDaylight) and fabric managers (ACI, NSX, Apstra, CloudVision) show
    their own state;
  - security tools (NDR, SIEM) detect;
  - response is a separate playbook.
- **What Mercury adds:** one place for intent, departures and gated changes. A controller's flows
  become intent that is checked: Mercury's flows carry its cookie, and anything else is a
  departure. A response is a previewed, confirmed, verified, rolled-back operation, like every
  device change. The AI advises; validation decides; Python executes.

### 17.1 The slice

**In the slice:** what the lab needs, plus the minimum that makes it Mercury's, not a lab script.

| # | Item | Size (focused hours) |
|---|---|---|
| S1 | `ControllerDriver` interface and its registry (17.2); the Ryu driver (`ofctl_rest`), every call bounded and answering `{"ok", "error", ...}`; fakes captured from a real Ryu | 5 |
| S2 | Controller connections in Settings, per network, with the integrations: driver, northbound URL, credentials (typed by the operator, stored as device credentials are, never printed or read back), TLS verify, southbound address (informational), Test connection; more than one per network; counted in the header's integrations total | 5 |
| S3 | Boards: Controllers, Flows, Responses, a switch's Flows tab, the connection card in Settings, the response preview and its result (17.5), drawn on the mockups canvas, each pinned by its fidelity record | 6 |
| S4 | `collect_threat_data(network)` (deterministic): flows per switch; per-port packet rates from two samples a stated interval apart; active flows per switch; drop flows (empty actions); coverage naming the flow granularity found (L2-only flows cannot show a per-port scan) | 4 |
| S5 | Flow intent: every flow Mercury installs carries a Mercury cookie, recorded with its expected match and actions. A flow with a cookie that is neither Mercury's nor declared as the controller application's own is unauthorised, reported like an intent departure. No AI | 4 |
| S6 | Detection rules in code, thresholds per network: scan (distinct destination ports per source over the window where flows are L4, else packet-rate based and marked lower confidence), flood (rate against a baseline), unauthorised flow. Each detection is an alert in Mercury's alert stream with an evidence pack, so Explain works unchanged | 6 |
| S7 | `classify_threat` (AI, through the gateway, Pydantic v2 strict). Output: the lab's schema (`threat_detected`, `threat_type`, `severity`, `affected_devices`, `recommended_action`, `reasoning`), plus `action_id` from the response catalogue with validated parameters and cited evidence ids. Egress: flow and port data are the topology class. Recorded cases (each threat, normal traffic five times), expectations from evidence before any run, and a blind held-out set | 6 |
| S8 | `respond_to_threat` as gated operations, each with a preview of the exact REST bodies, a History record, Verify (the table read back, the threat's metric falling, unaffected host pairs still passing) and rollback; every response flow and meter carries a hard timeout (a per-network default): rate-limit (a meter and its flow: one meter with a single drop band, kbps or pktps with a burst, the only band the lab's OVS offers, read 2026-10-27, 17.6; Verify reads the band's drop count rising), drop (a drop flow for the source), remove an unauthorised flow (`OFPFC_DELETE_STRICT`, then the expected flow reinstalled where one should exist) | 10 |
| S9 | Modes: HITL by default (detect, classify, show the assessment and the action, wait for a person's confirm); AUTO off by default, enabled per network by an admin with a recorded reason and an expiry, only catalogue actions within an allowed risk class, each autonomous action recorded as such. This is the Phase 9 autonomy design in miniature (17.4) | 4 |
| S10 | The continuous loop: a job per network (an interval setting) running detect, classify and respond in the current mode, with a live log; stoppable | 4 |
| S11 | Screens built against S3's boards: SDN › Controllers, Flows and Responses; the OpenFlow switch's device page with Flows in place of Intent; Needs attention rows (controller unreachable, unauthorised flows, a response awaiting approval); History's controller kind; manual pages for each | 12 |
| S12 | Management authority per device: direct (Mercury configures it) or controller (only through its controller). Every direct-configuration action on a controller-managed device is refused, naming the controller; tested across every device-changing route | 3 |
| S13 | Lab deliverable fit: `collect_threat_data`, `classify_threat` and `respond_to_threat` as named functions in one module (`modules/sdn/closed_loop.py`), so the report can show their code | in S4, S7, S8 |
| S14 | **Topology from the controller** (the operator, 2026-10-27 ~07:4x UTC; OpenFlow switches run no LLDP, the controller discovers links itself): (1) the driver capability `read_topology`: Ryu through its REST topology app (switches, links, hosts; `ryu-manager --observe-links` with `ryu.app.rest_topology`, both in the lab controller's start command, `lab/sdn/ryu/Dockerfile`), ONOS through `/devices`, `/links`, `/hosts`; (2) links become a topology layer with source "controller (<name>)" and its read time, switches "discovered via controller" devices keyed by DPID, the coverage header listing the layer; (3) controller-learned hosts (MAC, IP, DPID, port, last seen) feed the endpoint layer, so "which port is h1 on?" and feature 7's port references work on SDN switches; (4) hybrid links: an IOS device's LLDP neighbour whose chassis id is a DPID joins that switch's port, one link with both sources noted; (5) the Topology view marks controller-managed switches with their own symbol (`static/img/topology/sdn-switch.svg`, Mercury's own, drawn 2026-10-27) and labels each link by its source | 8 |
| S15 | Registered only, later: a path trace through the switches' flow tables | — |
| S16 | **Flows, managed** (the operator, 2026-10-27 ~07:5x UTC: three layers, AI advises, validation decides, Python executes; boards first; cost safety: person-triggered only). SDN › Flows and a switch's Flows tab gain Add, Edit and Remove. Add: a form (switch, table, priority, match, actions: output, drop, set_field, meter, group; idle and hard timeouts); Python enforces OpenFlow 1.3's match prerequisites (an `ipv4_*` field needs `eth_type` 0x0800, `tcp_*`/`udp_*` need `ip_proto` 6/17, and the rest), refusing with the missing field named; Mercury sets the cookie. Edit: actions and timeouts by modify-strict; a change of match or priority is delete-strict plus add as one action, and the editor says so. Remove: delete-strict by match, priority and cookie, never a wildcard; the table-miss flow (priority 0) protected by a typed confirmation; removing a controller-owned flow warns that a reactive application may reinstall it. Each: the exact REST bodies previewed, a History record, Verify (the table read back), rollback. The operation core is S8's own (respond installs and removes flows the same way) | 8 |
| S17 | **Policies** (a new tab, SDN › Policies): intent-level rules: block, allow, rate-limit (a meter), isolate a host, quarantine, an optional path preference. Python compiles a policy to flows: hosts resolved through the endpoint layer (controller-learned hosts, S14), the ingress switch chosen from the topology, priorities assigned by Python from a documented scheme, never by AI. A conflict check before the preview: overlap and shadowing against the flows installed (a lower-priority block hidden by a higher-priority forward, and the rest), naming each conflicting flow. Policies are committed intent, versioned per network; a missing flow of a committed policy is a departure offering Reinstall, like a device's drift. An optional expiry is the flows' `hard_timeout`. Removing a policy removes exactly its flows, by cookie | 12 |
| S18 | **A policy in words** (an AI-marked box on Policies; Lab 7's pattern, as feature 7): the model returns a structured policy only (kind, source, destination, protocol, port, rate, duration), Pydantic v2 strict, never flows or REST bodies. Host references resolve deterministically; an ambiguous one asks with buttons before any call; quoted text goes as placeholders. Then compile, conflict check, preview (the flows, the REST bodies, and the effect in words: "h1 can no longer reach h3 on TCP 22; other traffic unaffected"), confirm, install, verify. About 30 recorded cases and a blind held-out set, 15.12's bars and the cost-to-performance rule (the smaller model tried first) | 8 |
| S19 | **Explain this flow table** (AI-marked; Lab 6's analyst): what each flow does, which are Mercury's, the controller's own or unauthorised, and the anomalies (shadowed or never-matching flows, unexpected drops), every claim citing a flow. Recorded cases as S18 | 5 |
| S20 | **Verify's limit, said in the UI:** Verify checks installation and counters; testing traffic from the hosts is the operator's. Registered, later: a probe feature that sends test traffic between hosts | 1 |

**The order within SDN** (the operator left it to the agent, 2026-10-27; the lab slice's detect, classify and respond stay first): S7 classify, S8 respond with S16's operation core built as S8's (one path for every flow Mercury installs, modifies or removes), S9 the modes, S10 the loop, S12 authority, S14 topology; then S16's screens on that core, S17 policies (needing S14's hosts and topology), S18 and S19 (AI, after S17 and the cost-safety rules, person-triggered only), S20 with each Verify. Boards for S16 to S18 are drawn first and signed off under the Phase 7 mode.

**The slice's total:** about 69 focused hours. To land by Fri 30 Oct, items run in parallel where
nothing depends on them (17.3), with at most two code agents at a time (the laptop's memory).

**Integrated, after the slice** (each in its existing home; registered, sized when it is next):
- OpenFlow switches as devices, platform "openflow via <controller>", the DPID an identifier.
  Controller-discovered switches read "discovered via controller" until adopted; adoption
  writes them to NetBox, and ephemeral (Mininet) switches never are automatically. In the
  slice, the switches are the controller's, drawn under SDN with their own Flows tab.
- Port and flow statistics exported to Prometheus, so Query and Ask in words cover SDN.
- Controller logs to Loki.
- The controller's links as a Topology layer.
- DPIDs in Credentials and the search bar.
- The ONOS driver second, if time allows.
- OpenDaylight and the fabric controllers (ACI, NSX, Apstra, CloudVision) registered as later,
  read-first drivers; Floodlight as unmaintained.

**Later, register only:**
- AI explains a flow table in words.
- Flows drafted from a sentence, previewed as feature 7's drafts are.
- Cross-switch anomaly notes.

### 17.2 The driver interface

Drivers are code, like platform packs (`modules/sdn/drivers/`). A driver declares what it can do,
and Mercury offers only that.
- **Its declaration:**
  - `kind` (`"ryu"`) and `label`;
  - `capabilities`, a subset of `read_topology`, `read_flows`, `read_port_stats`,
    `read_meters`, `write_flows`, `write_meters` and `delete_flows`;
  - `status`: built, later (read-first) or unmaintained.
- **Its calls** take a connection (Settings, 17.1 S2). Every call is bounded by the
  connection's timeout and answers `{"ok", "error", ...}`, never raising:
  - `test()`: the version, and whether it answers;
  - `switches()`, `links()`;
  - `flows(dpid)`, `port_stats(dpid)`, `meters(dpid)`, `meter_features(dpid)`;
  - `add_flow`, `delete_flow_strict`, `add_meter` and `delete_meter`, each taking a spec.
- **A write's REST body is a value before it is a call.** Each write has a `render_*` twin
  answering the exact method, path and body. The preview shows that body, the confirm hashes
  it, and the apply sends exactly the hashed body (CLAUDE.md, "What is confirmed is what is
  sent").
- **Flows are one shape across drivers:** `table_id`, `priority`, `cookie`, `match` (OpenFlow
  1.3 field names), `actions` and instructions, timeouts and counters. Each driver translates
  its controller's form both ways.
- **A controller is named only in its own driver** (`modules/sdn/drivers/ryu.py` and its
  registry entry). No product code names Mininet, a lab application or an address. The Ryu
  application and its container are lab environment (`lab/sdn/`), and the URL is the
  operator's value in Settings.
- **What Ryu 4.34's REST does not offer** (read from its source, S1, 2026-10-27):
  - **No topology in `ofctl_rest`:** it has no links call. The topology comes from
    `ryu.app.rest_topology` with `--observe-links`, both in the lab's container since
    f5a8073e; the driver declares `read_topology` from it (S14, C1910), and an answer of 404
    is said as "the topology app is not running", never as no links. Ryu keeps a learned host
    until it restarts and reads only its own LLDP frames.
  - **No version.**
  - **A write's 200 means sent, never installed:** Ryu does not report the switch's OpenFlow
    errors. So S8's Verify reads the table back, and a write's own answer says so.

### 17.3 The order, by dependency

1. **First report:** this section, the controller's container and firewall steps (the
   operator's), the driver interface, the Ryu application, and the board list.
2. **In parallel:**
   - **S1:** the driver, against a Ryu run on the laptop (the same image) and captured
     fixtures;
   - **S3:** the boards.
3. **After S1:**
   - **S2:** the connection;
   - **S4 and S5:** collect, and flow intent.
4. **After S4 and S5:** S6, detection, and S7, classify (its cases are written from evidence
   first, needing a Mininet run with a scan and a flood: **the operator's**).
5. **After S2 and S6:** S8, respond; then S9, the modes, and S10, the loop.
6. **After S3, with each backend:** S11, the screens, and S12, the authority refusal.
7. **The operator's walk:** a scan, a flood and an unauthorised flow in Mininet, each detected,
   classified and answered in HITL, then once in AUTO.

**The operator's steps** (each a stop):
- installing and firewalling the controller (17.6);
- typing the controller's credentials, if it has any (Ryu's `ofctl_rest` has none);
- the meter check on the Mininet VM's Open vSwitch;
- running the Mininet topology and the attack traffic;
- the walk.

### 17.4 HITL and AUTO: Phase 9's autonomy in miniature

- **HITL (the default).** A detection is classified, then shown with its assessment and the
  proposed catalogue action, and waits for a person's confirm by hash, as every operation does.
  A response awaiting approval is a Needs attention row, cleared by the confirm, by its
  dismissal with a reason, or when the threat is no longer seen.
- **AUTO (off by default).** An admin enables it per network with a recorded reason and an
  expiry. While it is on, the loop applies only catalogue actions within the allowed risk class:
  - rate-limit and drop are low risk;
  - removing a flow is medium, and stays HITL unless allowed.
  Each autonomous action is recorded as autonomous, naming the setting and its reason. At the
  expiry the mode returns to HITL, and the History says so.
- **Where it lives:** under SDN › Responses for the lab. It moves to a general automation area
  when Phase 9 covers every action.
- **AUTO is not in Phase 8** (the operator, 2026-10-24, 15.2: closed-loop remediation is a later
  phase; restated 2026-11-01). It was built for Lab 8 and is refused on any network not marked
  lab (17.7's guard). In Phase 8 its production gate (17.7) may be designed, never enabled;
  Phase 8's SDN bar is HITL's.

### 17.5 Boards (drawn first; signed off under Phase 7 mode; hashes pinned by fidelity records)

1. **SDN › Controllers:** each connection's operating state (connected, version, cluster role,
   switches, last read), with "Edit connection" linking to Settings.
2. **SDN › Flows:** per-switch tables, expected against installed, unauthorised flows
   highlighted, meters.
3. **SDN › Responses:**
   - the detection rules and their thresholds;
   - HITL or AUTO, with the admin's reason and expiry;
   - a response awaiting approval;
   - the loop's live log, and Stop.
4. **A response's preview and result:** the exact REST bodies, confirm by hash, Verify's three
   checks, rollback.
5. **An OpenFlow switch's device page:** the Flows tab in place of Intent.
6. **Settings › Integrations:** the controller connection card, and Test connection.
7. **Phone width** for each of 1 to 3.

### 17.6 The controller on the NMAS host (lab environment; the operator's steps)

Ryu 4.34 needs Python 3.9; Ubuntu 24.04's 3.12 breaks its dependencies. The image (in
`lab/sdn/ryu/`) is `python:3.9-slim` with these pins:
- `setuptools<58`;
- `pip<24`;
- `eventlet==0.30.2` (0.31 removed `ALREADY_HANDLED`, which Ryu imports);
- `ryu==4.34`.

The build checks the pins itself. Built and run on the laptop 2026-10-26 ~23:3x UTC:
`ryu-manager 4.34`, `ofctl_rest` and the L4 application loaded, REST answering `[]` on
127.0.0.1:8080 only, OpenFlow listening on 0.0.0.0:6653.

**Running on the NMAS host since 2026-10-27 ~08:0x UTC** (the operator's walk, steps 1 to 9
all passing): image `mercury-lab-ryu:4.34` built from `lab/sdn/ryu`; container `ryu`,
`--restart unless-stopped`, `--network host`, started with `--observe-links` and
`ryu.app.rest_topology` beside `ofctl_rest` and the L4 application (the Dockerfile's start
command carries both since this commit, so a rebuild matches what runs); ufw admits 6653/tcp
from the Mininet VM alone (rule 11 before the deny, rule 12, and its IPv6 deny), because ufw's
incoming default on this host is allow (C1918). Measured: from the laptop 6653 timed out and
8080 was refused; from the Mininet VM 6653 connected; Mininet `linear,2` with OpenFlow 1.3,
`pingall` 0% dropped; `/stats/switches` `[1, 2]`, the topology REST's links 4 ends (the one
link, both ways) and hosts 2. Mininet reaches the controller over the management LAN
(`--controller remote,ip=<nmas-host>,port=6653`); no hypervisor bridge changed. The
Controllers VM stays as it is until the NMAS has run a full lab session.

**The Mininet VM's OVS meters** (the operator's read, 2026-10-27): `max_meter` 200000,
`max_bands` 1, band types drop only, capabilities kbps, pktps, burst and stats. So a rate-limit
response (S8) and a rate-limit policy (S17) are one meter with a single drop band, in kbps or
pktps with a burst; there is no DSCP-remark band. Verify reads the meter's band statistics:
the band's drop count rising while the flow matches shows the limit working.
- **Host networking.** The container uses `--network host`, so ufw's rules apply to it. Ports
  Docker publishes are not filtered by ufw.
- **No port conflicts.** Read on the host 2026-10-26 ~23:3x UTC: neither 6653 nor 8080 is in
  use.
- **The firewall:** ufw's default for incoming traffic is allow. So OpenFlow is allowed from the
  Mininet VM alone and denied to every other address. REST is bound to loopback, so it needs no
  rule.
- **The Ryu application, a lab-side choice:** `lab/sdn/ryu/l4_switch_13.py`.
  - Ryu's `simple_switch_13` learns at L2, one flow per MAC pair, so a scan is one flow and
    invisible.
  - This one installs a flow per (in port, IPv4 source, destination, protocol, TCP or UDP
    destination port), idle-timed at 30 s, and learns everything else at L2.
  - A scan then leaves one flow per probed port for at least one read interval.

Registered: C1837 (this section's slice, open until the operator's walk).

### 17.7 The AUTO production-readiness gate (the operator, 2026-10-28; Lab 8 objective 4.3)

17.4's AUTO is a lab mechanism: an admin turns it on per network with a reason and an expiry,
and the loop then applies catalogue actions within an allowed risk. Nothing yet makes autonomous
responses safe on a network that carries real traffic. This gate lists what must be built first.
**The gate is after Phase 8;** the guard below is not.

**The guard (C2009, B, blocks Phase 8 done).** Each network carries a stage: lab, pilot or
production. Until the gate is complete, AUTO may be turned on only on a network marked lab. The
Mode card says so, and a refusal names the network's stage and this gate.

**AUTO never acts on an inferred source (the operator's rule, 2026-10-29 ~00:4x UTC, C2147).** A
detection whose source Mercury inferred (from the topology, or a picker's choice) rather than
saw in the flows always goes to a person, whatever the network's mode or the action's risk;
only a source the flows themselves name can be applied unattended. Its cost: one more response
awaiting a person when a flood's flows match MAC addresses only. The defect class it prevents:
an unattended drop or rate limit of the wrong host, chosen by inference.

**The gate's items (each a register row, B, blocking the gate):**

| # | Item | Row | What it requires |
|---|---|---|---|
| 1 | Protected hosts | C2010 | A per-network list of hosts no response ever targets (controllers, monitoring, DNS, gateways, the NMAS itself), seeded from NetBox roles and tags and the controller connections. AUTO never acts on one; in HITL the preview flags it, and a person may override only with a typed reason, recorded. **Built 2026-12-19** (`modules/sdn/declared.py`): declared on SDN › Responses beside `modules/protected.py`'s NetBox tags; devices, controllers, this host and the services the settings name by address need no declaration. |
| 2 | Limits and a circuit breaker | C2011 (with C2005) | At most N autonomous actions per window, per network and per source. Exceeding a limit, a Verify failure or rollback, a spike in refused classifications, or the same source re-firing turns AUTO off (back to HITL), recorded in History and notified. **Built 2026-12-19** (`modes.breaker`, `modes.trip`): 5 answers an hour on a network, one per source, 3 refused classifications an hour. |
| 3 | Shadow mode | C2012 | A third mode: the loop detects, classifies and builds the preview, records "would have applied X at T" without sending, and the person's actual decision is recorded beside it. Agreement is reported per rule. **Built 2026-12-19** as the dry run (`modes.start_dry_run`, `would`, `agreement`; self-healing's name for the same thing): the action previewed and never sent, on a network of any stage; AUTO's own limits (2) are not judged in it. |
| 4 | Per-rule AUTO policy | C2013 | For each rule: whether it may run autonomously, its maximum risk, a named owner and an approved-until date. Turning AUTO on applies only to the eligible rules. **Built 2026-12-19** (`declared.approve`, `modes.decide`): a rule with no approval in force is a person's, the lower of the two risks binds, at most 90 days, and AUTO cannot be turned on with none. |
| 5 | Reliability gate | C2014 (with C1994) | A rule becomes eligible only when its classifier cases meet 15.12's done bar (95% reliable, recorded and held-out) and its shadow agreement meets a set threshold over a minimum number of cases. |
| 6 | Notification of every autonomous action | C1999 (extended) | A Needs attention entry naming its network, the network's on-call integration, and a daily digest. **Built 2026-12-20** but the digest: each answer, and AUTO turning itself off, is told once to the network's team (`modules/sdn/auto_notice.py`); the turning off is a Needs attention row, an answer that ended well is not, since nobody must act on it: it is on History. |
| 7 | Review | C2015 | A periodic review of dismissals by reason, refused classifications, false positives, near misses (Verify failures, rollbacks) and autonomous actions, acknowledged by the rule's owner; the acknowledgement recorded. **Built 2026-12-19** (`modes.rule_records`): an approval (4) is the review: it ends within 90 days, is made on the rule's last 90 days, and keeps and records them. |
| 8 | Kill switch and its drill | C2016 | One admin control that stops all autonomous action (and, as an option, all background AI features) across every network, recorded; a test that flips it and proves the loop stops acting within one pass; a periodic reminder to run the drill. **Built 2026-12-19:** Stop self-healing everywhere suspends AUTO on every network too, and the drill is a test in every suite; the reminder is left out. |
| 9 | Staged rollout | C2017 | The guard's stage, enforced in code: AUTO on a pilot network requires the shadow period; production requires a completed pilot. |

**Added by the operator's second addendum (2026-10-28), the gate's parts of rows that are
otherwise Phase 8's or later:** an approved scanner never treated as a scan (C2019, **built
2026-12-19** as expected activity: by rule, with an owner, a reason and at most 90 days); no response
whose match overlaps the control channel (C2022); AUTO re-applies a lost mitigation only for an
AUTO-eligible rule (C2018); and only an unauthorised flow that diverts traffic may be removed
autonomously (C2021).

**Added by the operator (2026-10-29), from the blind SDN runs, two A rows that block the gate:**
- no response is proposed against a host that the flood rule or the scan fallback names only by
  its replies or TCP ACKs, the victim or a receiver (C2237: F3, BF1, BF2, BF3);
- no flood is reported as a scan from a packet rate alone before the flood rule's hold completes
  (C2238: F3, F6).

Until both are fixed, sdn_lab is not marked lab, so AUTO stays refused on it (C2009's guard).

**The Perigo W10 to W12 prerequisites, mapped (the operator's overnight brief, 2026-11-01,
item 8):**
- **Already rows above:** the responder rate limit, the block budget and pause-and-alert after M
  actions in N s (C2011); the never-target list (C2010, with C2019's approved scanner); escalation
  outside the app (C1999's row 6, designed in section 20.7); shadow AUTO (C2012).
- **New rows, B, blocking this gate:** an expected-activity list that both holds a declared
  activity and feeds the classifier's prompt (C2262, **built 2026-12-19:** it holds the activity,
  and since a held detection is never classified, nothing of it goes to a provider); a dead man's switch tying responses to the
  loop being alive (C2263); fail open or closed per network, default open (C2264); OpenFlow
  flow-removed records (C2265).

**Order, by dependency:** the guard (C2009) first; then the stage (9) with protected hosts (1),
limits and the breaker (2) and the kill switch (8), which make any autonomy safe to try; then the
shadow mode (3), the per-rule policy (4) and the notification (6); then the reliability gate (5),
which needs the shadow record, and the review (7), which needs the owners. The gate is complete
when every row above is closed.

### 17.8 S-HR, High packet rate: the build (decided 2026-11-02 ~22:2x UTC, before any code; the agent's, under the Phase 7 mode; board S-HR, `SdnHighRate.dc.html`, canvas version 183; C2238)

Workstream 3 opens with its A rows (0.3): C2238 (a flood's first seconds called a scan) is
S-HR's; C2278 (a benign transfer called a flood) and C2237 (a victim or receiver named a source)
follow on the same recorded captures (RC-ICMP, RC-TCP, RC-UDP) and the recorded cases moved
from the blind set. Fixes are measured on recorded cases; the fresh blind cases are their test.

1. **The rule.** The scan rule's L2-only fallback (a port's packet rate at or above
   `sdn_scan_fallback_pps`, 100, on a switch whose flows name no L4 ports) is its own rule,
   `high_rate` ("SDN high packet rate", uid `sdn-high-rate`), confidence lower, basis rate, its
   source named as the fallback's was (the port's host, `detect.port_source`), its replies
   marked as before (`mark_replies`). The setting keeps its key; its label becomes High packet
   rate. The scan rule is ports only.
2. **Nothing proposed, nothing asked.** A high-rate detection is never classified (no AI call)
   and never proposed: it is held as one watching row per incident (grouped by source as scan
   and flood are, `incidents.GROUPED_RULES`), state `watching`, action `none`, no Approve.
3. **Its end, by the system** (the first response the system closes, C1968's exception, said
   on the row): joined, when the flood rule fires for the same switch and port or the same
   source within the flood's window; the flood's row then says "began as High packet rate at
   <time>" and the watching row closes "joined flood incident <id>"; or ended, when the
   high-rate detection no longer fires, closing "ended, never more than a rate". A person may
   still dismiss it with a reason.
4. **Seen where people look.** SDN › Responses draws the watching row as board S-HR does (the
   Watching chip, "Why it is not called a scan or a flood", "What happens next", Proposed:
   nothing) and the flood row's "began as High packet rate"; Needs attention one warning per
   watching row, clearing when it joins, ends or is dismissed; the Detection rules card lists
   High packet rate with its threshold.
5. **The recorded classify cases it retires.** `recorded_walk.json`'s 17 fallback cases (the 12
   false positives, and the 5 normal cases, which are the fallback at a lowered threshold) are
   inputs the loop no longer sends: they leave the classify set with a `Test-Weakened` trailer
   and a register row (C2309), the file kept as the walk's record (``retired``).
6. **The order:** (a) the rule and the loop's watching row, joined and ended (core, tested on
   the walk's own sequence and the loop's own tests), with (c), the classify cases retired, in
   the same commit, since the rule's rename is what moves them (found building (a): the walk
   cases' rebuild test fails on the rename alone); then (b) the screens and Needs attention.
   Then C2278 and C2237 on the same captures. **(a), (b) and (c) built 2026-11-02 ~22:4x UTC,
   in one commit** ((a)'s gate refused on an unrelated flake, C2234, while (b) was being built
   in the same files; C2238 closed).

### 17.9 C2278, a transfer is not a flood: the design (decided 2026-11-02 ~22:5x UTC, before any code; the agent's, under the Phase 7 mode)

**Measured first, on the recorded captures** (`~/Documents/nmas-reports/recorded-runs/`,
replayed by `tests/sdn_series.py`, not blind):
- RC-TCP (one iperf session, h2 to h4) fires the flood rule at pass 13 on four ports. Two carry
  the data: s1 port 2 and s2 port 3, one L4 flow, TCP to port 5002, mean packet about 44.7 kB
  (Mininet's offloaded segments). Two carry its ACKs: s1 port 3 and s2 port 2, an L2 flow from
  h4's MAC to h2's, mean 66 B, about two-thirds of the data's packets.
- RC-UDP (three sources to h2): 1,512 B datagrams, one-way, no return flow.
- RC-ICMP (h1 to h3): 42 B packets both ways (requests and replies), on L2 flows. High packet
  rate from pass 11, the flood from pass 14, on the same ports: S-HR's join on a real capture.

**The rule.** A flood candidate whose port's entering traffic has a **transfer's shape** is
not called a flood. It is High packet rate (17.8: watched, never classified or proposed),
basis `transfer`, its words saying why: "one TCP session from <src> to <dst>:<port> with its
ACKs returning: a transfer's shape, not a flood's". A transfer's shape:
1. **the data side:** the TCP flows entering the port carry at least 90% of its entering
   packets, at most 4 sessions (source, destination, destination port), with a mean packet of
   at least 500 B;
2. **the return side:** on the same switch, a flow of the reverse pair (by IP address, or by
   the hosts' MAC addresses as the controller's topology lists them), mean at most 100 B, with
   at least 30% of the data side's packets.

The ACKs' own detections (a port whose entering flows are the return side of a transfer on
the same switch) are the transfer's too, said so. A shape the flows cannot show (L2-only data
flows, or no return flow read) is judged as today. Thresholds in code, each named with its
measurement (RC-TCP's sizes and ratio), never a setting until a second network measures
otherwise.

**Why not suppressed.** A transfer can still be abuse (a session that saturates a link).
Watched, it stays on SDN › Responses and Needs attention as a warning, with no response proposed.

**Tests:** the three captures as fixtures, trimmed to the passes around each firing, and their
connection names and addresses checked against the publication rules first. RC-TCP's four
detections are High packet rate, basis transfer. RC-UDP's and RC-ICMP's floods stay floods.
RC-ICMP through the loop: watched from pass 11, joined at pass 14 (17.8 on a real capture).

**Built 2026-11-02 ~23:2x UTC** (`detect.transfer`; tests/test_sdn_transfer.py on the three
captures as fixtures, RC-ICMP through the loop included; C2278 closed).

**C2237's open part, built 2026-11-02 ~23:4x UTC** (`detect.dst_hosts`, kept on the detection
and never sent; tests/test_sdn_replies_recorded.py; C2237 closed, its incident-joining leftover
C2311): it was this, on the same fixtures: RC-ICMP names the victim (192.0.2.3, s2
port 1) a flood source, not marked replying, because its flows are L2-only and the topology
names the port's host. The measurement comes before the design.

### 17.10 C2279, one attack on one target: the design (decided 2026-11-02 ~23:5x UTC, before any code; the agent's, under the Phase 7 mode)

**Measured on RC-UDP** (three senders to one host, `tests/fixtures/sdn/recorded/RC-UDP.jsonl`):
the flood rule makes four detections at pass 13. They are s1 port 1 (h1), s2 port 1 (h3), s2
port 2 (h4), and s1's link port 3, which names no source of its own. Each is its own incident,
response row and AI call, though all four send to 192.0.2.2.

**The attack.** Flood incidents whose detections' destinations (`targets` with `dst_hosts`,
C2237) share one address, within the flood's window, are one **attack** on that address.
- **Kept per source:** each source's response stays its own (each needs its own rate limit,
  and a person confirms each: nothing confirms several at once).
- **Once per attack:** one AI classification, on its first incident by the incidents' own
  order; the other incidents carry that classification, said as such, with no call of their
  own. A refused or failed call is the fail-safe for every member, as for one incident.
- **On Needs attention:** one row per attack ("a flood on 192.0.2.2 from 3 sources, seen on
  4 ports"), naming each incident, cleared when every member is answered (PHASE8_PLAN 20.5's
  one row per cause).
- **On SDN › Responses:** each member incident's row says "part of the attack on <target>
  with N other sources". This is a deviation from board SdnResponses, compared by reading; the
  rows are not regrouped, so no new board.
- **Not attacks:** a destination that is one of the incident's own replying hosts (C2237's
  pair); a pair two hosts send each other (an exchange, not an attack on one); the scan and
  unauthorised-flow rules.

**Order:** the attack key and its classification in the loop (tested on RC-UDP through the
loop: one call, three responses, the link port's), then Needs attention's row and the
Responses words. C2311 (a replying detection joined to its sender) stays its own.
**Built 2026-11-02 ~23:5x UTC, in that order** (`loop.attacks`, `loop.member_verdict`,
`attention._one_row_per_attack`; tests/test_sdn_attack.py on RC-UDP: one call, four responses
each with its own source, the link port's among them, one row; C2279 closed). Pass-local:
joining an attack across passes is not built.

## 18. Phase 8's scope, and AI cost safety (the operator, 2026-10-27)

**Phase 8 is the addition of AI to Mercury.** It is complete when the items of 18.1 meet 15.12's
adoption and done bars, each with recorded cases and a blind held-out set. The priorities are
the operator's; the order of 18.5 is proposed, for the operator to confirm. **One dependency
is fixed: no background AI feature ships before 18.3's cost-safety rules are live.**

### 18.1 In scope

**A1. The toolbar assistant (P7, 16.10).**
- **Prerequisites, before stage 1:**
  - (a) **The manual-truth test:** every screen and control the manual names exists, and every
    control has a manual entry.
  - (b) **The egress mask for user-typed or pasted text:** secrets removed and the user told.
    It is the irreversible tier, with its hand check (docs/TIER_HAND_CHECK.md).
- **Stage 1:** explain-this-screen, the screen's subject sent as structured data; and how-to
  grounded in the manual, citing a manual section and linking the screen. A question the manual
  does not cover is recorded as a manual gap.
- **Stage 2:** routing to Ask in words, feature 7, Explain and Ask the device, each with its
  own validation and record.
- **Stage 3:** multi-turn.
- **Change handling** (amended):
  - It never commits, deploys or approves.
  - It pre-fills a feature 7 draft or an action where one covers the request.
  - Otherwise it gives schema-checked instructions labelled "checked, not applied", and records
    the request as an uncovered-request gap.
  - A two-ended request resolves both ends first.
  - Secrets are never seen or generated.

**A2. 16.11's items.**
1. "Was this right?" on every AI answer; a no opens a candidate recorded case for review.
2. AI-proposed expected effects in the deploy preview, each accepted or rejected by the person.
3. A change record and rollback plan draft.
4. Incident correlation (topology-based grouping in code) with an AI timeline and root-cause
   draft.
5. The daily digest (statistics in code, an AI summary).

Tier 2:
- compliance findings explained, with feature 7 fix drafts;
- capacity questions over forecasts computed in code;
- brownfield modelling suggestions (excusing a line needs approval);
- ticket and email intake into feature 7 drafts;
- runbook-to-procedure drafting;
- site documentation.

### 18.2 Still open from 2026-10-26 (their bars unchanged)

- metrics v10 against v7 on the main set and held-out set 4 (measured 2026-10-27, run
  m10cmp-202610270145; v10 adopted 2026-10-28, still not done, 15.12);
- Explain v6's adoption;
- the alert-history backfill, then Walk 2 in a report;
- the Mode B fix with its one click and the `GigabitEthernet1/1` test, then the operator's
  re-walk on s1;
- C1834;
- the fidelity audit and the board hash pins;
- logs v4's commit (85dce038).

### 18.3 AI cost safety: the standing rules (C1843; their CLAUDE.md lines given to the operator, 2026-10-27)

1. **Every gateway call carries a trigger:** `person` (a verified person's click, with their
   id) or `background` (a job's id).
   - The gateway refuses a background call unless its feature is enabled for that network. The
     refusal is recorded, and no provider request is made.
   - Enforced in the gateway. It is the irreversible tier: a hand check of the changed lines, a
     canary, and the TIER_HAND_CHECK log.
2. **Background AI features are off by default, per network.**
   - Turning one on is an admin action. It first shows an estimate, labelled as one: calls a
     day, dollars a day and a month, from the measured cost per call and the expected
     frequency.
   - It records who, when, and the estimate shown.
3. **Settings › AI** has the master switch and one switch per AI feature.
   - Off stops new calls at once; calls in flight finish and are recorded.
   - A background feature is turned on only here.
4. **Budgets:** each background feature has daily and monthly caps within the overall cap.
   - Reaching one stops that feature and raises a Needs attention row.
   - Warnings come at 50% and 80%.
   - Mercury never raises a cap.
5. **A background feature calls the model only when deterministic code has found something.**
   Each one's trigger:
   - the SDN loop classifies only when a detection rule fires (17.1 S6, S10);
   - incident narration runs once per incident (A2.4);
   - the digest runs once a day (A2.5).
6. **Spend history,** by feature, by person or job, and by day, from the record of AI calls,
   with each feature's estimate beside its actual spend.
7. **A fresh install** has AI off until an admin enters a key and accepts the cost terms. The
   setup wizard recommends the provider's own spending limit as a backstop.
8. **Prices** come from a dated price table in code (`profiles.PRICES_AS_OF`). Screens say
   the provider bills, not Mercury.
9. **Evaluation runs** count against the caps and are attributed to their run.
10. **Spend is visible where people work, never only in Settings:**
    - (a) **The toolbar chip,** always shown: "AI $X today · N background on", or "AI off",
      never blank. Neutral, amber at 50% and red at 80% of the day cap; compact at laptop and
      phone widths.
    - (b) **The spend panel,** opened from the chip:
      - today;
      - the 7-day and 30-day daily averages;
      - month to date against the monthly cap, with a month-end projection at the current rate;
      - the viewer's own spend today;
      - each enabled background feature, with its trigger, estimate against actual, and Turn
        off.
      Off is one click here; on is only in Settings › AI, after the estimate is accepted.
    - (c) **Needs attention rows only when someone should act:**
      - a 50% or 80% warning;
      - a feature stopped by its cap;
      - a background feature running above 150% of the estimate it was approved at;
      - an approval nearing its expiry;
      - **AI spend uncapped** (the operator, 2026-10-29, item 5): while hosted AI is on and an
        AI cap is unset (the installation's day cap is the only one that can be: a background
        feature's caps are positive amounts), a warning naming the cap, who unset it, when and
        their reason, clearing only when a cap is set. Setting no cap needs the typed words
        and a reason, kept in the settings record and drawn on History.
      There is no other standing spend row.
    - (d) **Who sees amounts** is a per-network setting. By default, everyone who can make AI
      calls.
    - Boards first for the chip and the panel, then a fidelity record and a manual page.

**The audit of today's call paths against 1 to 9** (read 2026-10-27, `modules/ai/`, every
`gateway.ask` and its callers):
- **Six paths call the gateway, every one a person's click today:**
  - Ask in words, metrics and logs (`v2.history_ask_*_words`);
  - Explain (`v2.monitoring_alert_explain`);
  - Intent in words (`intent_v2.words`);
  - the Settings AI card's Test (`settings_v2.install_test`, through
    `installation_settings`).
  Each passes `identity.request_actor()`.
- **No background path exists yet.** The SDN loop (17.1 S10) will be the first.
- **No call carries a trigger field (rule 1).** Person and evaluation are told apart only by the
  actor string.
- **The gateway checks today:** the master switch (`hosted_allowed`), the key, the task's pin,
  the per-call cap and the installation's day cap. There is no per-feature switch, no per-network
  enablement, no monthly or per-feature cap (rules 2 to 4), no chip or panel (rule 10), and no
  wizard step (rule 7).
- **Rule 8 holds in part:** `PRICES_AS_OF` dates the table; the screens' "the provider bills"
  wording is not checked.
- **Rule 9 holds for Ask in words only:** `scripts/nmas-nl-cases` refuses an actor holding "@",
  so an evaluation is recorded as `evaluation:<run>`. `scripts/nmas-pack-replay` and
  `scripts/nmas-intent-cases` accept any actor, so an evaluation could be recorded as a person
  (C1846).

### 18.4 Every AI item in the plan: status and size

The sizes are estimates in focused hours, never measurements. The operator marks scope; A1 and
A2 are in it.

| Item | Where | Status | Size |
|---|---|---|---|
| Ask in words, metrics (feature 1) | 13.2, 15.12 | live v10 (adopted 2026-10-28 on run m10cmp-202610270145, 10 runs a case, Sonnet: main 23 of 23 reliable against v7's 21, held-out set 4 27 of 30 against 23, nothing v7 passed reliably lost); not done: held-out set 4 at 90.0%, under the 95% floor (cases 15 and 23, C1887) | 1 to settle C1887 and measure again |
| Ask in words, logs | 15.12 | live v4 (adopted 2026-10-26); not done: blind set 90%, C1834's fix built | 2 |
| Explain (P1) | 15.9 | live v4; round 1 (2026-10-27, Sonnet, 21 cases × 10 runs, by reliability): v4 152/210 runs, 12/21 reliable (57.1%), $0.0512 a successful answer; v6 147/210, 12/21, $0.0525; v6 not adopted (case 13 made unreliable, 8 of 10; it gains case 7); cases 8, 11, 12, 19 and 21 fail every run on both; not done (90% floor); schema 6's observer section (C1896) and C1897 measured next | 8 |
| Intent in words (feature 7) | 13.2, 15.16 | live on Sonnet; measured 2026-10-27, 10 runs, by reliability: main35 32 of 35 (91.4%, under the 95% floor), held29 28 of 29 (96.6%); Haiku not adopted (held29 cases 23 and 29 made unreliable, 27 of 29), at $0.00017 a successful answer against Sonnet's $0.00205 to $0.00222 (C1785, closed); not done; case 33's two-ended detection before the call proposed. **v1's baseline for v2 (2026-10-27 ~07:3x to 07:5x UTC, Sonnet, 10 runs): main51 44 of 51 reliable (86.3%; cases 27, 33, 34, 44, 48 and 49 fail every run, case 50 refused before the call by v1's resolver, C1904); the blind held_out_3 30 of 30 (100%), $0.00205 a successful answer; held_out_3's two-ended cases 20 and 21 to be judged again under the two-device expectation (C1908) once its judge exists, v1's recorded answers with v2's** | 2 |
| AI connection check | 15.13 | a utility, no bar | 0 |
| **A1 the toolbar assistant** (P7) | 16.10, 18.1 | **in scope**; not built | 66: manual-truth test 6, egress mask 8, stage 1 16, stage 2 16, stage 3 12, cases 8 |
| **A2.1 "Was this right?"** | 16.11 | **in scope**; not built | 8 |
| **A2.2 AI-proposed expected effects** | 16.11 | **in scope**; not built (deterministic effects exist, C506) | 12 |
| **A2.3 change record and rollback plan draft** | 16.11, section 6 rank 3 | **in scope**; built 2026-10-29 on the device's deploy preview (board CR; `modules/ai/change_record.py`), its 10 recorded cases written and not yet run, no held-out set yet, not deployed or walked | 10 |
| **A2.4 incident correlation and AI timeline** | 16.11, section 6 ranks 2 and 5 | **in scope**; not built (background: 18.3) | 20 |
| **A2.5 daily digest** | 16.11 | **in scope**; not built (background: 18.3) | 10 |
| **A2 tier 2** (six items) | 16.11 | **in scope**; not built | about 90 |
| SDN `classify_threat` | 17.1 S7 | built 2026-10-27 (a background feature, off until an admin turns it on in Settings › Installation › AI, built 2026-10-27 with its 14-day approval; a person's Classify on an awaiting response); its recorded and held-out cases written, not yet measured | 6 |
| SDN later: a flow table in words; flows from a sentence; cross-switch anomaly notes | 17.1 | registered only (C1837) | 6, 16, 10 |
| P5 plan with AI, and the action library | 16.7 | after the sprint; not built | about 40 |
| P6 AI-assisted platform packs | 16.8 | after the sprint; not built | about 30 |
| Template drafting for a new platform | section 6 rank 10 | release gate unmeasured; not built | about 30 |
| Config-to-intent (higher-level intent from configs) | section 6 rank 9 | not built | about 24 |
| AI catalog selection | section 6 rank 4 | only if decision 9 | not sized |
| A pipeline check proposed after an escape | section 6 rank 6 | not built | about 12 |
| A verifier draft for review | section 6 rank 8 | not built | about 12 |
| AI cost safety itself | 18.3 | not built (C1843) | about 30: rules 1 to 5 and 9, 16; the chip, panel and history, 10; the wizard, 4 |

### 18.5 The proposed order (for the operator to confirm)

1. **Now, the lab's critical path, with 18.2 alongside:** the SDN slice by Fri 30 Oct (17.3).
   - **In parallel,** in the order listed: the Mode B one-click deploy (then the operator's
     re-walk), C1834, metrics v10's measurement, the backfill and Walk 2's report, Explain v6's
     verdict, and the fidelity audit and hash pins.
2. **Cost safety, before the SDN loop (S10).** The loop is the first background AI feature, so
   18.3's rules come first, by Thu 29 Oct:
   - rules 1 to 5 and 9 (the gateway's trigger and refusal, the irreversible tier's hand
     check, per-network switches with the estimate, caps);
   - then the chip and the panel (boards first).
   - Rules 6 to 8 (history, the wizard, the provider-bills wording) follow straight after.
   - Until rules 1 to 5 are live, the lab's loop classifies only on a person's press, so it is
     not a background feature.
3. **After Lab 8 (from Mon 3 Nov):**
   - feature 7's measurement;
   - A1's prerequisites, then stages 1 to 3;
   - A2 in 16.11's order (1 to 5, then tier 2).

### 18.6 The boards (drawn first, compared before built)

1. The toolbar chip: its three colours and AI off, at laptop and phone widths.
2. The spend panel.
3. Settings › AI: the master switch and each feature's switch; turning a background feature on,
   with its estimate; budgets per feature; who sees amounts.
4. Spend history: by feature, person or job, and day, estimate beside actual.
5. The fresh-install AI step: the key, the cost terms, the provider's own limit recommended.
6. The assistant: explain-this-screen, how-to with its manual citation, a routed hand-off, a
   change answered "checked, not applied", and an uncovered request recorded.

Registered: C1843 (cost safety), C1844 (the manual-truth test), C1845 (the egress mask for
typed text), C1846 (evaluation actors not enforced in two scripts).

## 19. Phase 8 close-out (the operator, 2026-10-27; run as soon as 15.12's rules expire)

**When:** the sprint rules end when the SDN Lab 8 slice and Phase 8's AI scope both meet their
done bars (15.12). The close-out starts then, in this order:
1. **Every finding registered under the freeze, by severity:** A, then B, then UNKNOWN (each
   settled by its named measurement), then C. Each is fixed, or kept with a stated reason.
2. **The fidelity audit:** every built screen compared with its board, and each record's
   templates hash pinned (CLAUDE.md, "A board-built screen is compared").
3. **The deferred items:**
   - C1784: evaluation rows hidden by default in History's AI calls;
   - C1785: Haiku against Sonnet for feature 7;
   - C1791: the heartbeat's severity;
   - C1809 to C1811: measurement freshness;
   - C1783 and C1793: endpoint search and history;
   - C1836: request logging.
4. **Every exception created during the sprint:** each STANDING_APPROVAL_LOG line taken under
   the sprint rules, and each `Test-Weakened` trailer and freeze exception, read again and
   either kept with its reason or undone.
5. **The AI day cap back to $1.50,** with the operator reminded.

**Reporting:** the register's open count when the close-out starts (the Count section's
figure), and the count each time it falls.

### 19.1 Boards signed off under the Phase 7 mode, for the operator's design review

The operator's order, 2026-10-27 ~07:3x UTC: a list of every board counted as signed off under
the Phase 7 operating mode (CLAUDE.md, "Phase 7 operating mode"; from 2026-10-09 the agent's
boards count as signed off, each one line in docs/STANDING_APPROVAL_LOG.md), for the operator's
design review once the features are done, kept current as new ones are signed off: every new
sign-off adds its row here the same turn it is logged. Kinds: **drawn** (a board the agent
drew), **revised** (a board revision or redraw, including the agent's redraw of a board the
operator signed off before the mode), **no drawing** (a control or state added to a signed-off
board or page without a new drawing), **deviation** (the operator's order of 2026-10-27 ~07:5x
UTC: a built screen that differs from its board, or draws what no board draws, as the log
records it under the mode; the Board column names the board, its file and what differs, and the
Log column the docs/fidelity/ record where the log names one). Excluded: boards the operator
signed off themselves, and the comparison rows in docs/fidelity/ that the log does not word as
a deviation. "Main canvas" is the canvas "NMAS v2 mockups"; "no file" means neither canvas index nor
docs/boards/ holds a drawing for it.

| Date | Page | Board | What it governs | Log |
|---|---|---|---|---|
| 2026-10-10 | Device actions on v2 | Capture card (board 1), no drawing | The reason for a shrink taken beside Capture's confirm, in the deploy card's reason pattern; What next by direction | 2026-10-10, "Cutover blocker 4 (C486)" |
| 2026-10-10 | none (log only) | Record stores card, drawn; no file | Settings › Installation, below the Records database card: a store per row (where, last check, Move… / Move back…), the preview's counts per network, the result's steps | 2026-10-10, "Board: Record stores" |
| 2026-10-10 | none (log only) | History › Remote set-up, drawn; no file | The remote's card from History's header: no remote (Connect), connected (facts, Run the write probe, first push's typed Acknowledge, automatic pushing) | 2026-10-10, "Board: History › Remote set-up" |
| 2026-10-10 | none (log only) | Board I's create form and delete card, revised (board I the operator's, 2026-10-05); no file | New network… in the scope bar's network menu (preview naming the folder, Create); Delete this network… on the Network tab (what it holds, where its data goes, the name typed) | 2026-10-10, "Board I's create form" |
| 2026-10-10 | none (log only) | Inventory source card, drawn; no file | A network's Network tab: where its devices come from and how fresh, a change previewed by one NetBox read, Refresh now | 2026-10-10, "a network's Inventory source card" |
| 2026-10-10 | none (log only) | Source of truth › NetBox, drawn; no file | netbox.html: the connection and master switch, every network's devices, last import and removals, Import… / Remove… / Import every network…, the job card | 2026-10-10, "Board: Source of truth › NetBox" |
| 2026-10-10 | none (log only) | Board E as built, revised (board E the operator's, 2026-10-04); no file | Add device… card above Devices (fields, Review the plan, Create); the pending page's Verify…, Get the bootstrap config…, Abandon…; Onboard it again… | 2026-10-10, "Board E as built" |
| 2026-10-10 | none (log only) | Templates › Edit…, drawn; no file | The template editor in intent editor H's layout: the check as typed, reason and Commit, moved and refused states, Approve… for each revoked approval | 2026-10-10, "Board: Templates › Edit…" |
| 2026-10-10 | none (log only) | Templates › Bindings…, drawn; no file | Each platform's template, per-device overrides, the preview naming every device that moves, reason and commit | 2026-10-10, "Board: Templates › Bindings…" |
| 2026-10-10 | none (log only) | Device Actions › Reload…, drawn; no file | The Reload card: what else goes down, what will not happen, the six checks, the reason and the confirm naming the outage, the run and result per step | 2026-10-10, "Board: Device Actions › Reload…" |
| 2026-10-10 | none (log only) | History › Baselines › Re-apply…, drawn; no file | reapply.html: counts by state, each device collapsed with its program and checks, one confirm, the batch drawn in place | 2026-10-10, "Board: History › Baselines › Re-apply…" |
| 2026-10-10 | none (log only) | Templates › Coverage, drawn; no file | Templates' second tab: the dated measurement, Check coverage now, counts by outcome, what to model next, devices grouped and collapsed | 2026-10-10, "Board: Templates › Coverage" |
| 2026-10-10 | none (log only) | Credentials › Profiles, drawn; no file | Credentials' second tab: the resolver's order, each profile's coverage, set or not set, Add / Edit / Delete, each change recorded | 2026-10-10, "Board: Credentials › Profiles" |
| 2026-10-10 | none (log only) | Device History tab's golden rows, no drawing | A Reveal button on each golden row of the timeline, the version drawn unmasked under the row, recorded first | 2026-10-10, "Revealing a golden version on v2" |
| 2026-10-11 | 7.4 Fleet | L, `ZtpDiscovery.dc.html`, main canvas v111, revised | Devices › Onboard devices › Discovered: vendor class by pool, the serial that changes each boot, next request, Picked, not taken | 2026-10-11, "Boards L and M redrawn" |
| 2026-10-11 | 7.4 Fleet | M, `ZtpPlan.dc.html`, main canvas v111, revised | The ZTP plan's pending note from the measurements, "by serial" still pending | 2026-10-11, "Boards L and M redrawn" |
| 2026-10-11 | 7.4 Fleet | M, `ZtpPlan.dc.html`, main canvas v113, revised (the operator's decision, "treat it as signed off") | The pending page's five steps with a bare first boot, Verify's result naming the next step (Deploy its intent…) | 2026-10-11, "Board M redrawn on the operator's decision" |
| 2026-10-11 | Coverage, templates, stepper, History | 7.5, `HistoryIdentity.dc.html`, main canvas v112, drawn | History's identity line under the filters in four states, and its filter | 2026-10-11, "7.5: History's identity line" |
| 2026-10-11 | History, Query | D, `LogsTail.dc.html`, main canvas v110 (the version from tests/signed_off_screens.py), drawn | The sidebar's Logs, a live tail: Pause, the window's counts, four filters, lines newest first, Paused, Loki failing | 2026-10-11, "C675: board D (`LogsTail.dc.html`)" |
| 2026-10-11 | History, Query | D, `LogsTail.dc.html`, deviation: "checked every 5 s · the newest line HH:MM:SS UTC" where the board says "read 2 s ago" | The live tail's freshness line | 2026-10-11, "The tail says it checks every 5 s"; docs/fidelity/logs-tail.md |
| 2026-10-11 | History, Query | A to C, `AskLibrary.dc.html`, `AskMetric.dc.html`, `AskLogs.dc.html`, deviation: Pin / Unpin and Remove… on each saved view, and Save this view… asking a title in place, which the boards do not draw | Saved views on History › Query | 2026-10-11, "the saved views' controls" |
| 2026-10-11 | History, Query | A, `AskLibrary.dc.html`, deviation: Ask your own opens board B's layout with no question (PromQL in B's chart, LogQL in C's lines table) where the board draws a dashed card and no page | Ask your own (PromQL or LogQL), its bounds and its editable query | 2026-10-11, "Ask your own in board B's layout" |
| 2026-10-11 | History, Query | A, `AskLibrary.dc.html`, deviation: routing neighbour changes counted per protocol on one device where the board says "per neighbour" | Routing neighbour changes, Restarts and Telemetry rates in board B's layout | 2026-10-11, "the last three questions in board B's layout"; docs/fidelity/history-metric.md |
| 2026-10-11 | P.11 Topology | A, `TopoDesktop.dc.html`, main canvas v109, revised (the operator's five decisions, drawn by the agent; the log does not say "counted as signed off") | The desktop map: bands removed, Reset layout for Arrange, the line saying how to move, pan and zoom and who arranged it last | 2026-10-11, "Topology's boards redrawn for C661" |
| 2026-10-11 | P.11 Topology | B, `TopoPhone.dc.html`, main canvas v109, revised (as above) | The phone map: pan and pinch only | 2026-10-11, "Topology's boards redrawn for C661" |
| 2026-10-11 | P.11 Topology | C, `TopoWall.dc.html`, main canvas v109, revised (as above) | The wall: its header names the network's shared layout | 2026-10-11, "Topology's boards redrawn for C661" |
| 2026-10-11 | P.11 Topology | A, `TopoDesktop.dc.html`, deviation: the legend says "not classified in NetBox" where the board says "class unknown" (the operator's words) | Topology's legend word for an unclassified device | 2026-10-11, "C665 step 2: board F4's Role map" |
| 2026-10-11 | P.8 Settings | F4, `InstallTabs.dc.html`, deviation: a read-only Roles card saying where roles live (NetBox's `mercury_kind`) where the board draws an editable role map | Settings › Installation › Platforms and roles, once the role map was removed (C665) | 2026-10-11, "C665 step 2: board F4's Role map" |
| 2026-10-12 | Item 5, DHCP | C, `DhcpSubnets.dc.html`, main canvas v117, revised (board C the operator's, 2026-10-06) | Pool description on Add and Edit…, under each pool's range, and the "no description" state | 2026-10-12, "C709: DHCP board C revised" |
| 2026-10-12 | P.11 Topology | D, `TopoPathTrace.dc.html` (file from the canvas), main canvas v114, drawn | Path…: the path packets take, hop by hop from each forwarding table, branches, stops, layer 2 dashed | 2026-10-12, "Topology board D: Path…" |
| 2026-10-12 | P.11 Topology | E, `TopoSnap.dc.html`, main canvas v115, drawn | Snap to grid, one toolbar switch: dots, the outline at the nearest dot, Alt and an arrow, off by default | 2026-10-12, "C691: Topology board E" |
| 2026-10-15 | Device actions on v2 | 7.3's operation-card boards (no single file), deviation: a card spans the tab where the board holds it to 860 px (the operator's instruction) | The device page's operation cards, a deploy's steps in one row on a wide screen | 2026-10-15, "C793: the device page's operation cards" |
| 2026-10-15 | none (the top bar) | The top bar (no file named), deviation: "Integrations: stale" in warning past its reader's promise, the unconfigured named on hover | The top bar's integrations item, taking over today's status bar | 2026-10-15, "C811, 7.8, today's pages (4)" |
| 2026-10-15 | P.8 Settings | F4, `InstallTabs.dc.html`, deviation: "How does this work?" beside Check now; "unknown" and "paused" for an unreadable network where the board draws "never" and a time; a running row names who holds the run | Settings › Installation › Diagnostics, the Drift checks card | 2026-10-15, "C807: Settings › Installation › Diagnostics" (on the UNCHECKED list; no fidelity record) |
| 2026-10-15 | P.8 Settings | D, `SettingsNetwork.dc.html`, deviation: a Test on Settings › Default's Monitoring profile card, which the board does not draw | The Monitoring profile card | 2026-10-15, "C811, 7.8, today's pages (4)" |
| 2026-10-15 | P.8 Settings | A, D and F3, `SettingsNetwork.dc.html`, `InstallCards.dc.html`, deviation: a hidden field on each settings card carrying what it drew (nothing visible) | Every settings card | 2026-10-15, "C811, 7.8, today's pages (4)" |
| 2026-10-16 | 7.4 Fleet | C, `SaveAll.dc.html`, deviation: a leading warn notice when the save would repeat the last baseline, which the board does not draw | v2's Save card | 2026-10-16, "C860: v2's Save says when it would repeat" |
| 2026-10-16 | 7.4 Fleet | B, `BatchDeploy.dc.html`, deviation: the rollout order as a per-device list with Earlier, Later and a drag grip (the operator's R4) where the board draws three rules with Change… and Reorder… | Batch deploy's preview, the rollout order | 2026-10-16, "C905: the rollout order is a per-device list" |
| 2026-10-16 | 7.4 Fleet | B, `BatchDeploy.dc.html`, deviation: the order bound by the confirm route and recorded in the job and receipts, where the board says it is in the plan's hash | Batch deploy's confirm | 2026-10-16, "C888: the order is bound by the confirm route" |
| 2026-10-16 | 7.4 Fleet | G, `Adopt.dc.html`, deviation: the lines a save makes permanent and loses listed in Persist's drawing, where the board draws a count only | Adopt's card | 2026-10-16, "C923: Adopt's card lists the lines" |
| 2026-10-16 | 7.4 Fleet | A, `FleetSelect.dc.html`, deviation: a fifth intent chip, "intent changed since measured" (info, what moved on hover), beside the board's four | Devices' intent chips | 2026-10-16, "Devices: a fifth intent chip"; docs/fidelity/devices.md |
| 2026-10-16 | C342 drift | `C342Drift.dc.html` (file from the canvas), drawn | The device Overview's Drift row in five states: at golden, drifted closed and open, a source that cannot answer, unreadable, phone | 2026-10-16, "C342: board C342Drift drawn" |
| 2026-10-16 | C537/C538 In progress | C537 A, `TopBarDesktop.dc.html`, main canvas v66, drawn (the canvas title still says FOR SIGN-OFF) | The top bar at desktop width: idle, running, finished unopened, the command box | 2026-10-16, "Board: C537 A, the top bar" |
| 2026-10-16 | C537/C538 In progress | C537 B, `TopBarPhone.dc.html`, main canvas v66, drawn (canvas: FOR SIGN-OFF) | The top bar at phone width: the chip as its count, the outcome, the command box full width | 2026-10-16, "Board: C537 B, the top bar" |
| 2026-10-16 | C537/C538 In progress | C537 C, `Reattach.dc.html`, main canvas v66, drawn (canvas: FOR SIGN-OFF) | A device page reopening its card: running, result, a freed card showing the result | 2026-10-16, "Board: C537 C, a device page" |
| 2026-10-16 | C537/C538 In progress | C537 C, `Reattach.dc.html`, deviation: a finished, unopened result kept 30 minutes in memory (a restart loses it; History keeps the receipt) where the board says "until opened, kept across a restart" | Reopening a finished result | 2026-10-16, "Board C's decision: how long a finished" |
| 2026-10-16 | C566 | A, `C566Profile.dc.html`, deviation: the count of devices cross-checked leads "On the devices" and those not read are listed by reason, neither drawn by the board | Monitoring › Profile's proposal | 2026-10-16, "C869: the profile proposal says what it read" |
| 2026-10-16 | C954 Stop tracking | `NetboxStopTracking.dc.html`, drawn | NetBox's Remove card gains Stop tracking instead…: its preview, the one confirm, result and refusal | 2026-10-16, "NetBox's Remove card gains Stop tracking" |
| 2026-10-16 | Device actions on v2 | No board (`DevDeployPreview` and `DeployExpected` draw no such region), deviation: where each line comes from, in today's wizard's words, through one macro | The device Deploy card's and Devices › Plan a deploy's previews | 2026-10-16, "C867, C878: the deploy previews' attribution" |
| 2026-10-16 | Device actions on v2 | 9, `DevRestore.dc.html`, deviation: each moment's message after its claim, which the board does not draw | The restore chooser | 2026-10-16, "C868: the restore chooser draws" |
| 2026-10-16 | none (Landing's boards) | Landing's boards (no file), deviation: a row's meta line names the device's network ("r1 in Default"), Open <device> opening it in its own network, where the boards draw the device link alone | Landing's rows | 2026-10-16, "Landing: a row names each device's network"; docs/fidelity/landing.md |
| 2026-10-16 | none (the Overview's boards) | The device Overview's boards (no file), deviation: the recorded intent state as its own Intent state row under Last measured, where the boards draw it inside The difference | The device page's Overview | 2026-10-16, "Device Overview: the recorded intent state"; docs/fidelity/tab-overview.md |
| 2026-10-17 | 7.4 Fleet | M's pending page progress card, revised; no file | The pending page's "<device> onboarding progress" card: Answering / Not answering yet, the ZTP stop rule, the live clock from Create | 2026-10-17, "C1193: board M's pending page" |
| 2026-10-17 | C1029 deleted network | `SettingsNetworkDeleted.dc.html`, drawn | A deleted network's Settings page (410): the notice and no actions; a tab drawn before the delete refusing each write by name; phone | 2026-10-17, "Board: a deleted network's Settings page" |
| 2026-10-17 | Coverage, templates, stepper, History | D, `HistoryTimeline.dc.html`, deviation: the Kind menu gains "NetBox imports and removals", its rows drawn as every kind's | History's Kind menu | 2026-10-17, "Deviation: C1030 (B8)"; docs/fidelity/history.md |
| 2026-10-17 | Item 5, DHCP | The inheriting network's DHCP page, no drawing | The read-only page: the owner line, the controls absent | 2026-10-17, "C1181: the inheriting network's read-only DHCP" |
| 2026-10-17 | none (log only) | The 2026-10-10 NetBox board (no file), deviation: the master switch in words (whether writes are on and where they are turned off), a confirm able to turn writes on | Source of truth › NetBox's master switch | 2026-10-17, "NetBox: the master switch is words"; docs/fidelity/netbox.md |
| 2026-10-17 | none (Services mockups) | The device Logs tab's board (no file), deviation: a login line shows its account's name as sent, where the board masks the user with Reveal… | The device page's Logs tab | 2026-10-17, "Device Logs: a login line shows"; docs/fidelity/tab-logs.md |
| 2026-10-17 | none (the device page's boards) | No board, deviation: the header's chip "Restarting as planned (until …, by …)" in warn inside a planned-restart window, wrapping at phone width | The device page header's status chip | 2026-10-17, "Deviation: C1025: the header's chip"; docs/fidelity/device.md |
| 2026-10-17 | P.8 Settings | Board N's label region, no drawing (the log calls it "the agent's board" and names no drawing) | The top bar's network label "Default · <name> was deleted" after a redirect | 2026-10-17, "C1190: the top bar's network label" |
| 2026-10-18 | 7.4 Fleet | A, `FleetSelect.dc.html`, deviation: the Actions menu offers Save the devices with no golden, a scope of Save, which the boards do not draw | Devices' Actions menu | 2026-10-18, "Devices: the Actions menu offers Save"; docs/fidelity/devices.md |
| 2026-10-18 | 7.4 Fleet | A, `FleetSelect.dc.html`, deviation: with every shown row ticked the selection is all matching, carried as the search and filters, beyond the board's head checkbox | Devices' select-all | 2026-10-18, "Devices: a select-all box"; docs/fidelity/devices.md |
| 2026-10-18 | Device actions on v2 | 11, `DevRevertRetry.dc.html`, deviation: the headline names a rollback that did not restore the device ("Rollback failed", "incomplete", "not read back", "not attempted"), which no board draws | The Deploy and Re-apply cards' headline | 2026-10-18, "C1268 (A): the Deploy and Re-apply cards' headline"; docs/fidelity/device.md |
| 2026-10-18 | Device actions on v2 | 2, `DevCaptureResult.dc.html`, deviation: the result amber, "Recorded; departs from intent", where the board draws green "Recorded" (the operator confirmed it, 2026-10-18) | Capture's result | 2026-10-18, "Device: Capture's result is amber" and "The operator's decision (C1273)"; docs/fidelity/device.md |
| 2026-10-18 | none (Landing's boards) | No board, deviation: a Grafana incident's member draws its onset and any silence (who, until when, why) | Landing's incident rows | 2026-10-18, "Landing: a Grafana incident's member"; docs/fidelity/landing.md |
| 2026-10-18 | none (log only) | The 2026-10-10 Inventory source board (no file), deviation: each skipped, warned and gone device named, grouped by cause, the counts leading | Settings: a network's Inventory source card | 2026-10-18, "Settings: the Inventory source card names"; docs/fidelity/settings.md |
| 2026-10-18 | none (log only) | No board, deviation: the result's evidence draws what verify read, its scope, the lines read back and each not read back | Apply's result and the device Deploy card's checks | 2026-10-18, "Apply: the result's evidence draws"; docs/fidelity/apply.md |
| 2026-10-19 | 7.4 Fleet | Board E's Add device card, no drawing | Route option (3): None (D4) / The relay's own address, under Gateway, only for ZTP | 2026-10-19, "0e's two controls on board-built cards" |
| 2026-10-19 | Item 5, DHCP | Board C's Add a subnet, no drawing | For ZTP onboarding, a checkbox in the Subnet part, Gateway and DNS refused when ticked | 2026-10-19, "0e's two controls on board-built cards" |
| 2026-10-19 | none (Landing's boards) | No board, deviation: a sent Acknowledge answered in place within 6 s ("Acknowledged." with no Cancel once sent, or why it was refused, or that the outcome is not known) | Landing's Needs attention Acknowledge form | 2026-10-19, "Landing: a sent acknowledgement is answered"; docs/fidelity/landing.md |
| 2026-10-19 | none (Services mockups) | The device page's NetBox tab, no drawing | What NetBox lacks, and Import into NetBox… for one device through the import's preview and confirm | 2026-10-19, "The device page's NetBox tab gains" |
| 2026-10-20 | Item 5, DHCP | Board A's Leases table, no drawing | Release lease… on each lease, its card in board D's exclusion card's pattern, the result with the stepper | 2026-10-20, "DHCP › Leases gains Release lease…" |
| 2026-10-21 | 7.4 Fleet | Board A's pending row, no drawing | A pending row's chip reads its onboarding's progress, its age, redrawn on `pending` | 2026-10-21, "Devices: a pending row reads" |
| 2026-10-21 | 7.4 Fleet | Board B's batch result, no drawing | Retry <device> under the stepper for each device a finished batch did not deploy | 2026-10-21, "Batch deploy: Retry for every device" |
| 2026-10-21 | C603 Decline | The IP SLA page (not on the Decline board), no drawing | Probes off the policy's frequency: their own section, cost now and after, ticked, their own commit | 2026-10-21, "IP SLA: probes off the policy's frequency" |
| 2026-10-21 | C603 Decline | The IP SLA page (not on the Decline board), no drawing | Committed, not yet on the device: each side's lines, the last failed send, Retry <device> | 2026-10-21, "IP SLA: a committed probe" |
| 2026-10-21 | none (log only) | The NetBox job card (the 2026-10-10 board), no drawing | An import's preview offers Free <address> from <record>…, its own preview, confirm and result | 2026-10-21, "NetBox: an import's preview offers Free" |
| 2026-10-21 | P.11 Topology | Board A's weak points, no drawing | Accept… on each SPOF and only link, drawn "accepted" with its reason and Withdraw, warning again when what it cuts off changes | 2026-10-21, "Topology: a weak point the design intends" |
| 2026-10-22 | 7.4 Fleet | E, `OnboardList.dc.html`, deviation: the review's Console part, the offer drawn under Create, and Create's result offering the kick-start, which the board does not draw | Add device's review | 2026-10-22, "Add device: the review's Console part"; docs/fidelity/devices.md (Board E) |
| 2026-10-22 | 7.4 Fleet | M, `ZtpPlan.dc.html`, and the manual's `OnboardPanel.dc.html`, deviation: the Onboarding card's Console part under the three actions (as console-ztp board F draws it), which neither draws | The pending page's Onboarding card | 2026-10-22, "Pending: the Onboarding card's Console part"; docs/fidelity/pending.md |
| 2026-10-22 | Out-of-band ZTP (docs/boards/console-ztp.html) | A, drawn (letter from the file) | Settings › Installation › Console servers: ports, keys and host keys | 2026-10-22, "Out-of-band ZTP's interface: board drawn" |
| 2026-10-22 | Out-of-band ZTP (docs/boards/console-ztp.html) | B, drawn (letter from the file) | Add device's review: the console offer, or its absence said | 2026-10-22, "Out-of-band ZTP's interface: board drawn" |
| 2026-10-22 | Out-of-band ZTP (docs/boards/console-ztp.html) | C, drawn (letter from the file) | The console survey's preview, the profile chosen from platform and role | 2026-10-22, "Out-of-band ZTP's interface: board drawn" |
| 2026-10-22 | Out-of-band ZTP (docs/boards/console-ztp.html) | D, drawn (letter from the file) | The survey's result: blank, not blank or unknown, the MAC, the masked transcript, the next step | 2026-10-22, "Out-of-band ZTP's interface: board drawn" |
| 2026-10-22 | Out-of-band ZTP (docs/boards/console-ztp.html) | E, drawn (letter from the file) | The kick-start's preview (the exact lines) and result; refused before Create | 2026-10-22, "Out-of-band ZTP's interface: board drawn" |
| 2026-10-22 | Out-of-band ZTP (docs/boards/console-ztp.html) | F, drawn | A pending device's page with the console card, and a console run's stepper | 2026-10-22, "Out-of-band ZTP board F" |
| 2026-10-23 | Out-of-band onboarding (docs/boards/oob-onboarding.html) | A, drawn | Add device's Address from gains Out-of-band (console), enabled or disabled with its reason; hides the address fields | 2026-10-23, "Out-of-band onboarding board A" |
| 2026-10-23 | Out-of-band onboarding (docs/boards/oob-onboarding.html) | B, drawn | The one review card and its one button, Onboard <device> through its console | 2026-10-23, "Out-of-band onboarding board B" |
| 2026-10-23 | Out-of-band onboarding (docs/boards/oob-onboarding.html) | C, drawn | The run's stepper from the confirm, a console run's own page (oob_run.html), the result | 2026-10-23, "Out-of-band onboarding board C" |
| 2026-10-23 | Out-of-band onboarding (docs/boards/oob-onboarding.html) | D, drawn (the log row says "Taken", not "counted as signed off") | An In progress list on Devices, the top bar chip's read, not in the sidebar | 2026-10-23, "Out-of-band onboarding board D" |
| 2026-10-23 | Out-of-band ZTP (docs/boards/console-ztp.html) | A, deviation: the host key's whole fingerprint, monospace, selected in one click, with its key type, where the board draws `SHA256:a81c…` | Console servers' rows and the Re-key preview | 2026-10-23, "Console servers: the host key's whole fingerprint" |
| 2026-10-26 | Coverage, templates, stepper, History | History's board D, no drawing | An AI call's opened row: Show the prompt and the answer, in place | 2026-10-26, "History: an opened row's links" |
| 2026-10-26 | Coverage, templates, stepper, History | History's board D, no drawing | Load more by keyset (the next 50) and jump to a date, on History and a device's History tab | 2026-10-26, "History: Load more by keyset" |
| 2026-10-26 | Feature 7 | F7, `IntentWords.dc.html`, main canvas v141, drawn | Change it in words on the Intent tab: the sentence, Draft the change, the preview, and six other states | 2026-10-26, "Board F7: Change it in words" |
| 2026-10-26 | Feature 7 | F7, `IntentWords.dc.html`, main canvas v146 and v147, revised | Feature 7 parts 1 and 2: names read, Mercury's own question, Already so, the footer, committed and not committed, History linked | 2026-10-26, "Board F7 redrawn: feature 7's parts" |
| 2026-10-26 | Feature 7 | F7 1d, `IntentWords.dc.html`, main canvas v148, revised | History's AI call, intent commit and deploy receipt linked both ways | 2026-10-26, "Board F7 1d: AI call" |
| 2026-10-26 | History, Query | 8.1, `AskWords.dc.html`, main canvas v144, drawn (after the row was built) | Ask in words on both builders, nine states: idle, busy, filled, a question back, Mercury's own answer, refused, AI off | 2026-10-26, "Board 8.1: Ask in words" |
| 2026-10-26 | P1, Monitoring › Alerts | P1, `AlertsExplain.dc.html`, main canvas v143, drawn | The Alerts tab: summary, filter, alerts grouped by rule, Explain's answer on top of the folded evidence pack, AI off | 2026-10-26, "Board P1: Monitoring › Alerts" |
| 2026-10-26 | P1, Monitoring › Alerts | P1-H, `AlertsHistory.dc.html`, drawn (in the agent's copy of the canvas folder; in neither canvas index) | Alerts › History: Firing and History switch, the summary, the filter, past alerts with Build evidence and Explain, a rebuilt pack | 2026-10-26, "Board P1-H: Monitoring › Alerts › History" |
| 2026-10-27 | C1693 | H-N, `IntentNormalise.dc.html`, main canvas v165, drawn | Normalise the formatting on the Intent tab: the offer, the editor's four-line proof, the stop, Commit the formatting only | 2026-10-27, "Board H-N: normalise an intent" |
| 2026-10-27 | C1843: AI cost safety | AI1, `AiChip.dc.html`, main canvas v159 to v164, drawn | The toolbar AI chip: neutral, amber, red, no cap, AI off, unreadable, amounts hidden, laptop and phone | 2026-10-27, "Boards AI1 to AI5: AI cost safety" |
| 2026-10-27 | C1843: AI cost safety | AI2, `AiSpendPanel.dc.html`, drawn | The spend panel from the chip, its Needs attention rows, the unreadable record | 2026-10-27, "Boards AI1 to AI5: AI cost safety" |
| 2026-10-27 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, drawn | Settings › AI: the master switch, a switch per feature, background features per network with caps, who sees amounts | 2026-10-27, "Boards AI1 to AI5: AI cost safety" |
| 2026-10-27 | C1843: AI cost safety | AI3b, `SettingsAiOn.dc.html`, drawn (the log names the file within "AI1 to AI5"; the canvas labels it AI3b) | Turning a background feature on: the estimate, the caps, the refusal when the estimate moved | 2026-10-27, "Boards AI1 to AI5: AI cost safety" |
| 2026-10-27 | C1843: AI cost safety | AI4, `AiSpendHistory.dc.html`, drawn | History › AI calls led by spend, by feature, person or job and day, estimate beside actual | 2026-10-27, "Boards AI1 to AI5: AI cost safety" |
| 2026-10-27 | C1843: AI cost safety | AI5, `SettingsAiFirst.dc.html`, drawn | A fresh install: AI off until a key and the cost terms, the four steps, the provider's limit | 2026-10-27, "Boards AI1 to AI5: AI cost safety" |
| 2026-10-27 | Feature 7 | F7-Q, `IntentWordsAsk.dc.html`, main canvas v167, drawn | Mercury's pre-call questions continue the draft: two-ended offers, alternatives as buttons, the area and description questions | 2026-10-27, "Board F7-Q: Mercury's pre-call questions" |
| 2026-10-27 | P.8 Settings | The AI (hosted) card on Installation, no drawing (the log: "drawn without a board") | No cap with the typed `no cap` confirmation, the large-increase confirmation, the warn notice | 2026-10-27, "The AI card's no cap" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S1, `SdnControllers.dc.html`, canvas v157, drawn (the canvas title still says FOR SIGN-OFF) | SDN › Controllers: each connection's operating state, Edit connection | 2026-10-27, "SDN boards S1 to S7 drawn" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S2, `SdnFlows.dc.html`, drawn (canvas: FOR SIGN-OFF) | SDN › Flows: owner by cookie, expected against installed, unauthorised highlighted, meters | 2026-10-27, "SDN boards S1 to S7 drawn" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, drawn (canvas: FOR SIGN-OFF) | SDN › Responses: awaiting approval first, HITL or AUTO, the loop and Stop, rules and thresholds | 2026-10-27, "SDN boards S1 to S7 drawn" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S4, `SdnResponse.dc.html`, drawn (canvas: FOR SIGN-OFF) | A response's preview (the exact REST bodies), confirm by hash, Verify's three checks, result and rollback | 2026-10-27, "SDN boards S1 to S7 drawn" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S5, `SdnSwitch.dc.html`, drawn (canvas: FOR SIGN-OFF) | An OpenFlow switch's device page: Flows in place of Intent, direct actions refused | 2026-10-27, "SDN boards S1 to S7 drawn" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S6, `SdnSettings.dc.html`, drawn (canvas: FOR SIGN-OFF) | Settings › Integrations, the SDN controller connection, every driver with its status | 2026-10-27, "SDN boards S1 to S7 drawn" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S7, `SdnPhone.dc.html`, drawn (canvas: FOR SIGN-OFF) | SDN at phone width: Controllers, Flows and Responses | 2026-10-27, "SDN boards S1 to S7 drawn" |
| 2026-10-27 | P.11 Topology | F, `TopoSdn.dc.html`, main canvas v170, drawn | An SDN fabric read from its controller (17.1 S14, C1910): the controller-managed switch symbol (`sdn-switch.svg`), links labelled by source, a hybrid LLDP-and-controller link, controller-learned hosts, the controller as a coverage layer | 2026-10-27, "Board F: Topology, an SDN fabric" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S8, `SdnFlowEdit.dc.html`, main canvas v171, drawn | Flows managed (17.1 S16, S19): Add with OpenFlow 1.3's prerequisites named, Edit by modify-strict (match or priority as delete-strict plus add), Remove by delete-strict with the table-miss flow's typed confirmation and the controller-owned warning, the REST preview, Explain this flow table | 2026-10-27, "Boards S8 and S9" |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S9, `SdnPolicies.dc.html`, main canvas v171, drawn | SDN › Policies (17.1 S17, S18): policies as committed intent with departures and Reinstall, the priority scheme, Describe a policy with its pre-call question, the compiled flows, the conflict check and the effect in words | 2026-10-27, "Boards S8 and S9" |
| 2026-10-27 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: AI is Settings › Installation's last tab, not a top-level tab beside Installation | Settings › AI's place | 2026-10-27, "Settings › AI built: the AI tab is a tab of Settings › Installation"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: the AI (hosted) card stays on Connections, named read-only with a link | The master switch, key, day cap and prices | 2026-10-27, "Settings › AI built: the AI (hosted) card not moved yet"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: no switches for the features a person presses | Features a person presses | 2026-10-27, "Settings › AI built: the features a person presses have no switches yet"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: who sees amounts not drawn | Who sees amounts | 2026-10-27, "Settings › AI built: who sees amounts not built"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: the spend history card and the first-install steps not drawn | Spend history; a fresh install | 2026-10-27, "Settings › AI built: the spend history card and the first-install steps not drawn"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3b, `SettingsAiOn.dc.html`, deviation: the acceptance says the approval's end date; no row 3 days before | An approval's 14 days | 2026-10-27, "Settings › AI built: no Needs attention row before an approval ends"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3b, `SettingsAiOn.dc.html`, deviation: a moved estimate's refusal names both digests, not the shown figures | The estimate moved | 2026-10-27, "Settings › AI built: a moved estimate's refusal names both digests, not the shown figures"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3b, `SettingsAiOn.dc.html`, deviation: a cap out of range refused on press, not disabled before | A cap outside the installation's | 2026-10-27, "Settings › AI built: a cap out of range refused on press, not disabled before"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3b, `SettingsAiOn.dc.html`, deviation: no caps offered with no measured estimate | An unknown estimate's caps | 2026-10-27, "Settings › AI built: no caps offered with no measured estimate"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3b, `SettingsAiOn.dc.html`, deviation: the month hint names only the feature's own month | The month cap's hint | 2026-10-27, "Settings › AI built: the month hint names only the feature's own month"; docs/fidelity/settings-ai.md |
| 2026-10-27 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: each feature a row of five parts, not a table | The background features' list | 2026-10-27, "Settings › AI built: each feature a row of five parts, stacked at phone width"; docs/fidelity/settings-ai.md |
| 2026-10-27 | Feature 7 | F7-Q, `IntentWordsAsk.dc.html`, main canvas v168, deviation: a mismatch already in committed intent warned beside the draft, not refused | Q1's ends that would not match (C1933) | 2026-10-27, "F7-Q Q1: a mismatch already in committed intent, said beside the draft"; docs/fidelity/tab-intent.md |
| 2026-10-27 | Feature 7 | F7-Q, `IntentWordsAsk.dc.html`, main canvas v168, deviation: the footer names the link's verify as built (line protocol, and the adjacency for OSPF) | Q1's footer (C1909) | 2026-10-27, "F7-Q Q1: the footer says what the link's verify reads"; docs/fidelity/tab-intent.md |
| 2026-10-27 | Feature 7 | F7-Q, `IntentWordsAsk.dc.html`, main canvas v168, deviation: committing both ends offers Deploy both ends… | The two-device commit's answer (C1909) | 2026-10-27, "F7-Q Q1: committed both offers Deploy both ends…"; docs/fidelity/tab-intent.md |
| 2026-10-27 | Batch deploy | B, deviation: a pair drawn in the batch Apply's preview, no Leave out on either end | The paired deploy's plan (C1909) | 2026-10-27, "Batch deploy: the paired deploy's plan (C1909)"; docs/fidelity/apply.md |
| 2026-10-27 | Batch deploy | B, deviation: the link's verify and each end's rollback in the result; Plan both ends again in place of Retry | The paired deploy's result (C1909) | 2026-10-27, "Batch deploy: the paired deploy's result and Plan both ends again (C1909)"; docs/fidelity/apply.md |
| 2026-10-27 | Batch deploy | B, deviation: a pair's rollout order is Mercury's, stated with its management path; no grip, Earlier or Later | The paired deploy's order (C1964, C1965) | 2026-10-27, "Batch deploy: the paired deploy's order is Mercury's, stated with its path (C1964, C1965)"; docs/fidelity/apply.md |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, deviation: an Inactive chip and "Threat no longer active since <time>" on a response still awaiting a person | An awaiting response whose detection resolved (C1968) | 2026-10-27, "SDN C1968: a response stays awaiting when its threat stops"; docs/fidelity/sdn.md |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, deviation: a refused classification said, the catalogue default proposed, the refused call linked | An awaiting response's classification line (C1968) | 2026-10-27, "SDN C1968: a refused classification said, its call linked"; docs/fidelity/sdn.md |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, deviation: the loop's log one run whole in a scrolling box, with Run and Download log | The loop's log (C1971, Lab 8 objective 4.2) | 2026-10-27, "SDN C1971: the loop's log scrolls over the whole run, with Run and Download log"; docs/fidelity/sdn.md |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, deviation: each rule's allowed responses in the rules table, set by a Response policy form under it | The network's response policy (Lab 8 objective 3.1) | 2026-10-27, "SDN 3.1: each rule's allowed responses on the rules card"; docs/fidelity/sdn.md |
| 2026-10-27 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, deviation: a response kept with no action proposed when the policy cannot be read, said in place of Proposed | An awaiting response under an unreadable policy (Lab 8 objective 3.1) | 2026-10-27, "SDN 3.1: a response proposed with no action when the policy is unreadable"; docs/fidelity/sdn.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, revised: a states section drawing the note shown while the page is not current (past its 90 s promise, or the live channel down) with Reload, and with no Reload while a card open in place holds the redraw | Every SDN tab's "Last updated … may be out of date" note (C2003) | 2026-10-28, "SDN C2003: the page says when it is not current, with Reload"; docs/fidelity/sdn.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, no drawing: a line under the Mode card's words naming the network's stage, linking the stage on Settings | The Mode card's stage (C2009) | 2026-10-28, "SDN C2009: the Mode card says the network's stage"; docs/fidelity/sdn.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, no drawing: Turn AUTO on… drawn disabled with its reason on a network not marked lab | Turn AUTO on (C2009) | 2026-10-28, "SDN C2009: Turn AUTO on drawn disabled on a network not marked lab"; docs/fidelity/sdn.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, no drawing: an amber "AUTO is suspended" notice above Turn AUTO off while AUTO is recorded on and the network is not marked lab | AUTO suspended (C2009) | 2026-10-28, "SDN C2009: AUTO drawn suspended on a network marked otherwise"; docs/fidelity/sdn.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | `SdnSettings.dc.html`, no drawing: a Stage line and its form (Mark it, a required Reason, Save) first on the SDN controllers card | The network's stage (C2009) | 2026-10-28, "SDN C2009: the network's stage on its SDN controllers card"; docs/fidelity/sdn-settings.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html` (and SdnResponse, SdnFlowEdit), no drawing: an open operation card holds the region's live redraw, saying "Paused while you review this" with Show it now | A refresh held while a card is open (C2001) | 2026-10-28, "SDN C2001: a refresh held while an operation card is open"; docs/fidelity/sdn.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | `SdnFlows.dc.html`, no drawing: a Not in force line per lost response under Add flow…, with Re-apply… and its (i) | A lost response and its re-apply (C2018) | 2026-10-28, "SDN C2018: a lost response's Not in force line and Re-apply… on its switch"; docs/fidelity/sdn.md |
| 2026-10-28 | C1843: AI cost safety | AI1, `AiChip.dc.html`, deviation: the chip compact at 1100 px and under and its mark alone at 400 px and under, where the board draws it in full at 1280 and its figure at 390; Update available "Update" up to 1366 px and In progress its marks and counts up to 1100 px beside it | The top bar's AI chip at laptop and phone widths | 2026-10-28, "AI chip built: compact at 1100 px and under, the mark alone at 400 px and under"; docs/fidelity/ai-spend.md |
| 2026-10-28 | C1843: AI cost safety | AI1, `AiChip.dc.html`, deviation: AI off's hover says which is off and where it is turned on, not who turned it off and when | The chip's AI off | 2026-10-28, "AI chip built: AI off's hover says why, not who turned it off"; docs/fidelity/ai-spend.md |
| 2026-10-28 | C1843: AI cost safety | AI1 and AI2, `AiChip.dc.html`, `AiSpendPanel.dc.html`, deviation: amounts shown to every viewer (who sees amounts not built, C1953) | The chip's and the panel's amounts | 2026-10-28, "AI chip and spend panel built: amounts shown to every viewer"; docs/fidelity/ai-spend.md |
| 2026-10-28 | C1843: AI cost safety | AI2, `AiSpendPanel.dc.html`, deviation: the reset in the shared words (the viewer's time, UTC beside it), no countdown | The panel's Today | 2026-10-28, "Spend panel built: the reset without a countdown"; docs/fidelity/ai-spend.md |
| 2026-10-28 | C1843: AI cost safety | AI2, `AiSpendPanel.dc.html`, deviation: "Every AI call (History)" where the board links spend by feature, person and day (AI4, C1953) | The panel's foot | 2026-10-28, "Spend panel built: the History link names every AI call"; docs/fidelity/ai-spend.md |
| 2026-10-28 | C1843: AI cost safety | AI2, `AiSpendPanel.dc.html`, deviation: a feature near a cap, no feature on, AI off, and Turn off's answer drawn, which the board does not draw | The panel's states and Turn off's answer | 2026-10-28, "Spend panel built: states and answers the board does not draw"; docs/fidelity/ai-spend.md |
| 2026-10-28 | C1845: AI cost safety (18.1 A1 prerequisite (b)) | 8.1's AskWords, F7 and F7-Q, deviation: a note under the typed row naming what of the person's words was masked before sending (kinds and lines, never a value), drawn only when something was | The masked-words note on both Ask in words builders and Change it in words | 2026-10-28, "C1845: the masked-words note under a typed AI row"; docs/fidelity/history-ask-metrics.md, history-ask-logs.md, tab-intent.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | `SdnFlows.dc.html`, revised: s2 draws a lost response Not in force with Re-apply…, and one a newer response in force answers as Answered, naming that response (id, operation, action and source, until when), with no Re-apply… | A lost response's two states on SDN › Flows (C2018, C2077) | 2026-10-28, "SDN C2077: a lost response a newer response answers is drawn Answered, naming it, with no Re-apply…"; docs/fidelity/sdn.md |
| 2026-10-28 | C2056: AI cost safety | AI2, `AiSpendPanel.dc.html`, deviation: the day-cap rows at 50% and 80% with no acknowledgement (the board offers one), a cap-reached row the board does not draw, and Settings › AI beside Open the spend panel on a feature's rows | Needs attention's AI spend rows | 2026-10-28, "Needs attention's AI spend rows built: no acknowledgement, a cap-reached row, and Settings › AI beside the panel on a feature's rows (C2056)"; docs/fidelity/ai-spend.md, landing.md |
| 2026-10-28 | C2061: the intent editor | H, `DevIntentEdit.dc.html`, deviation: a VLAN check row under Checks for an edit adding a VLAN (pass with where the answer came from, or fail with the commit's refusal), and the Commit disabled while it fails, where the board draws six checks and none about a VLAN database | The editor's Checks and Commit for an edit adding a VLAN | 2026-10-28, "Tab intent: the VLAN check drawn with the editor's checks, and the Commit waiting on it (C2061)"; docs/fidelity/tab-intent.md |
| 2026-10-28 | C2084: AI cost safety | 8.1's AskWords, F7, P1's Explain and S3's Classify, deviation: every AI control's reason in one more state, "AI is unavailable: the provider's workspace usage limit is reached, until <the moment in the viewer's time> (<UTC>); an admin raises it in the provider's console.", which no board draws; the AI card's Test stays pressable | Every AI control while the provider's workspace usage limit is held | 2026-10-28, "C2084: the provider's workspace usage limit in an AI control's reason"; docs/fidelity/history-ask-metrics.md, history-ask-logs.md |
| 2026-10-28 | C2084: AI cost safety | AI1, `AiChip.dc.html`, and AI2, `AiSpendPanel.dc.html`, deviation: the chip red "AI unavailable until 1 Nov 00:00 UTC", the panel's note, and one critical Needs attention row for the provider's limit, none of which the boards draw | The chip, the spend panel and Needs attention while the provider's workspace usage limit is held | 2026-10-28, "C2084: the provider's workspace usage limit on the chip, the panel and Needs attention"; docs/fidelity/ai-spend.md |
| 2026-10-28 | DHCP | A, `DhcpNetwork.dc.html`, deviation: a delegated prefix (DHCPv6 IA_PD) drawn as `<address>/<prefix_len>` in the Leases tab and named so on its release card, where the board draws leases as addresses only | DHCP › Leases' Address cell, Find, and Release lease…'s card for a delegated prefix (C2090) | 2026-10-28, "DHCP › Leases draws a delegated prefix with its length (C2090)"; docs/fidelity/dhcp.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, revised: the per-response cards replaced by "Incidents awaiting a person", severity chips and a search, a compact table (severity, rule, source, switches, age, AI verdict, proposed) by severity then age, the detail on expand (ingress or why it cannot be told, the window, seen also, the AI box, the proposed action at that switch, Dismiss the incident), no confirm-all; a states section for the ingress not told, a filtered subset and the Needs attention row per incident | SDN › Responses' incidents and their Needs attention row (C1999) | 2026-10-28, "SDN C1999: SdnResponses revised for incidents"; docs/fidelity/sdn.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, deviation: the opened incident's chip reads "confidence high" (the detection rule's confidence) where the revised board draws a severity chip "high" | The opened incident's head (C1999) | 2026-10-28, "SDN C1999: the opened incident's chip names the rule's confidence"; docs/fidelity/sdn.md |
| 2026-10-28 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsExplain.dc.html` (version 143), deviation: a "cited by Mercury" line under the answer, each device Mercury cited with where the answer named it and the pack's piece, apart from the model's citations, which the board does not draw | Explain's answer (the operator's decision 7) | 2026-10-28, "P1 Alerts: a citation Mercury added, drawn as Mercury's"; docs/fidelity/alerts-explain.md |
| 2026-10-28 | P.8 Settings | D, `SettingsNetwork.dc.html`, deviation: a card "SDN: escalate an unanswered incident after (minutes)" on Settings › Network, drawn by the generic settings card, which the board does not draw | The network's SDN escalation threshold (C1999) | 2026-10-28, "C1999: the escalation threshold's card" |
| 2026-10-28 | C2123: AI cost safety | AI2, `AiSpendPanel.dc.html`, revised: the panel the figures at a glance (evaluations one line, a count of runs and their total, each in History; "Background, N features on" or "none on"; each feature named with its network, trigger, today against its day cap and estimate against actual, with Turn off), its height held to the window and scrolling within; the chip's hover naming each feature on with its network | The spend panel and the chip's hover | 2026-10-28, "C2123: AiSpendPanel revised to the figures at a glance"; docs/fidelity/ai-spend.md |
| 2026-10-28 | AI answers (PHASE8_PLAN 16.11 item 1) | FB, `AiFeedback.dc.html`, main canvas v174, drawn | "Was this right?" under every AI answer Mercury draws (Explain, Ask in words on both builders, an intent change in words, the SDN classification): Yes, No with a short form, one answer per person per call, its refusals; the review card "Answers said wrong" on Settings › Installation › AI (counts, filters, search, collapsed rows, Accept into a case draft…, Dismiss…, the accepted drafts' download) | 2026-10-28, "Board FB" |
| 2026-10-28 | Deploy preview (PHASE8_PLAN 16.11 item 3) | CR, `ChangeRecordDraft.dc.html`, main canvas v174, drawn (board only, not built) | A change record and rollback plan drafted in the deploy preview: Draft a change record (AI, trigger person), the draft labelled DRAFT by AI in a change board's sections, each marked Mercury or AI, stale on a moved program, refused when it names a line the program does not hold, Copy, Download and Draft again | 2026-10-28, "Board CR" |
| 2026-10-28 | AI answers (PHASE8_PLAN 16.11 item 1) | FB, `AiFeedback.dc.html`, deviation: No… stays pressable while Yes records (a disclosure cannot be disabled), the (i) follows each recording button instead of ending the row, and a refusal names the first answer's time as recorded | Was this right?'s control under every AI answer | 2026-10-28, "Board FB built: Was this right?'s control, three differences"; docs/fidelity/ai-feedback.md |
| 2026-10-28 | Settings › Installation › AI (PHASE8_PLAN 16.11 item 1) | FB, `AiFeedback.dc.html`, deviation: the opened review row adds a Status field, which the board draws only as the collapsed row's chip | Answers said wrong, an opened row | 2026-10-28, "Board FB built: an opened review row names its status"; docs/fidelity/ai-feedback.md |
| 2026-10-28 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsSdnEvidence.dc.html` (a copy of `AlertsExplain.dc.html` version 143 with parts 5 to 9 added; on the main canvas as a file from v175, its frame not yet placed on a page), revised | An SDN detection's evidence on the Alerts tab (C1867): the source named SDN detection and its unreadable state, the card and pack naming the switch, the `sdn` section's pieces in words (detection, ports, flows with IPv6 matches whole, displaced flow, granularity), the meters its flows name as the SDN reader last read them, the empty and unreadable states, phone | 2026-10-28, "C1867: board AlertsSdnEvidence"; docs/fidelity/alerts-explain.md |
| 2026-10-28 | P.11 Topology | F, `TopoSdn.dc.html` (a copy of canvas version 170 with a section "Revised 2026-10-28 for C1991 and C2026" added; not yet on the canvas), revised | A controller's hosts one node per MAC on its switch port (labelled by the global IPv4, else the global IPv6, else "host on <switch> port <n>"; the card every address and the MAC; the same MAC on two ports said); a host drawn only when its switch is in the read, the rest counted in words; the controller a node with its state and switch count ("connected, 0 switches"), Mercury drawn reading it; the hosts grouped under their switch in the Devices list | 2026-10-28, "Board F revised: C1991 and C2026" |
| 2026-10-28 | P.11 Topology | F, `TopoSdn.dc.html` (revised 2026-10-28, not yet on the canvas), deviation: a host's card drawn in the map's link-card form (one Host row, a line per fact) where the board draws a row per fact | A controller's host's card on the map | 2026-10-28, "Board F revised: the host card in the link card's form"; docs/fidelity/topology.md |
| 2026-10-28 | C1953: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: the AI (hosted) card moved whole in its own layout (one Save, the price table always drawn, no month row), not the board's five rows | The master switch, key, day cap and prices (supersedes the row "the AI (hosted) card stays on Connections") | 2026-10-28, "Settings › AI: the AI (hosted) card moved whole, its own layout (C1953)"; docs/fidelity/settings-ai.md |
| 2026-10-28 | C1953: AI cost safety | AI3, `SettingsAi.dc.html`, no drawing: Turn on again… and "within 3 days" on a feature's row from 3 days before its approval ends; the Needs attention row as AI2 draws it, staying critical once the approval ended (supersedes the row "the acceptance says the approval's end date; no row 3 days before") | An approval's renewal | 2026-10-28, "Settings › AI: Turn on again… on a feature whose approval ends within 3 days (C1953)"; docs/fidelity/settings-ai.md |
| 2026-10-28 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, revised (not yet on the canvas: the agent's copy, based on C1999's revision): a states section "Revised 2026-10-28 for C2002" drawing an opened incident's Source line in four states: one host on the port, named, no picker; several, "one of N" and a source picker beside Preview limited to those hosts; none to act on, why and no Preview; not read when it fired, the preview looking it up | A port's detection's source and its picker on SDN › Responses (C2002) | 2026-10-28, "SDN C2002: SdnResponses revised for a port's source and its picker"; docs/fidelity/sdn.md |
| 2026-10-29 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsExplain.dc.html` (version 143), deviation: on a no fault found whose model did not ask for a person while the alert fires, "needs a person" with a "set by Mercury" chip and Mercury's reason, in the place of the model's sentence; the board draws only the model's needs a person | Explain's answer (the operator's order of 2026-10-29, C2141) | 2026-10-29, "P1 Alerts: a needs a person Mercury set, drawn as Mercury's"; docs/fidelity/alerts-explain.md |
| 2026-10-29 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsExplain.dc.html` (a copy of version 143 with a note "Revised 2026-10-29: Explain Advisory (beta)", parts 1 to 4 revised in place and parts 5 to 9 added; not yet on the canvas), revised | Explain's "Advisory (beta)" label (the ship ruling of 2026-10-29, condition (b)): on every answer the chip, the measured reliability from the one dated record, How was this measured? and "A person should confirm."; beside a control the chip alone with an answer under it, else the whole label (a card not yet explained, a refusal, AI off, a past alert with no pack); Not measured when the pin is not the record's; phone | 2026-10-29, "Explain Advisory (beta): board AlertsExplain revised"; docs/fidelity/alerts-explain.md |
| 2026-10-29 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsExplain.dc.html` (the beta revision, canvas version 178, with a further note "Revised 2026-10-29: the answer card first", parts 1, 2, 3, 4, 6 and 9 redrawn, 5, 7 and 8 kept, 10 to 12 added; not yet on the canvas), revised | Explain's answer as a card on top of the pack (the operator's order of 2026-10-29, items 3 and 4a; C2172 item 3, C2173's first step): the header with the whole beta label, Most likely cause (the first hypothesis), who each names (the model's, or Mercury's from a cited record), Other possibilities collapsed, Needs a person (the model's or Mercury's), Was this right?, Explain again as a secondary button at the foot; the pack's sections collapsed, each with its count; citations as chips that open, scroll to, highlight and focus their piece; the firing alerts counted by kind, each a filter; alert states: red only for firing now, past firings neutral, an alert's end "cleared"; no fault found, a refusal, AI off, phone | 2026-10-29, "Board AlertsExplain revised: the answer card first"; docs/fidelity/alerts-explain.md, docs/fidelity/alerts-history.md |
| 2026-10-29 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsExplain.dc.html` (revised "the answer card first"), deviation: who drawn only for a hypothesis citing a change or action (none for one citing none, where the board draws "no record of who"), Mercury's chip "who, added by Mercury" (the board's "added by Mercury"), the record a citation chip after "from" | Explain's answer card, who each hypothesis names (the operator's order of 2026-10-29, "WHO, guaranteed in code"; C2172 item 1) | 2026-10-29, "P1 Alerts: who a hypothesis names, as WHO computes it"; docs/fidelity/alerts-explain.md |
| 2026-10-29 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsExplain.dc.html` (revised "the answer card first"), and P1-H, `AlertsHistory.dc.html`, deviation: a differing Intent check's lines, masked, one to a line with its side, and who last committed the intent, under the check's words; both boards draw the check's state alone | The evidence pack's Intent check (the operator's order of 2026-10-29, "WHO, guaranteed in code" (c)) | 2026-10-29, "P1 Alerts and P1-H: the intent difference's lines and who committed the intent, in the pack"; docs/fidelity/alerts-explain.md, docs/fidelity/alerts-history.md |
| 2026-10-29 | P1 Alerts (PHASE8_PLAN 15.9) | P1, `AlertsExplain.dc.html` (version 143 as revised for the beta label), and P1-H, `AlertsHistory.dc.html`, deviation: an alert firing on its data's absence listed firing, its pack's alert piece drawing "The fault is the data's absence: ..." with the rule's no-data state in quiet text, and History counting its episodes as fired; neither board draws an alert firing on no data | A heartbeat or telemetry alert's pack (C2174, the operator's rule of 2026-10-29; added a commit late, found by the merge agent) | 2026-10-29, "P1 Alerts and P1-H: an alert firing on its data's absence"; docs/fidelity/alerts-explain.md, docs/fidelity/alerts-history.md |
| 2026-10-29 | SDN (PHASE8_PLAN 17) | S3, `SdnResponses.dc.html`, deviation: after the AI box's severity, "(raised in code from the model's <m>: the flow's effect sets the floor)", the floor's words on hover, when an unauthorised flow's effect raised the model's rating; the board draws the severity as the model's alone | The AI's classification on an opened incident (C2021, the operator's ruling of 2026-10-28: a severity floor in code) | 2026-10-29, "SDN C2021: a severity the effect's floor raised is said on the AI box"; docs/fidelity/sdn.md |
| 2026-10-29 | Credentials › Profiles | none (the tab has no board, its 2026-10-10 line), deviation: the schedule's new column "The timer rotates it: about <time> (estimate)" with its basis on hover, beside Next due, and the device page's Credential line carrying the same estimate | When the rotation timer will rotate each device (C2158) | 2026-10-29, "Credentials › Profiles: the timer's rotation time beside the due time (C2158)"; board shots and a phone-width check owed |
| 2026-10-29 | Deploy preview (PHASE8_PLAN 16.11 item 3) | CR, `ChangeRecordDraft.dc.html`, deviation: the model is sent the program's shape (keywords, never a value; a line carrying a secret left out and counted), never the program the board names | What leaves the host for a change record's draft | 2026-10-29, "Board CR built: the model is sent the program's shape, never the program"; docs/fidelity/change-record.md |
| 2026-10-29 | Deploy preview (PHASE8_PLAN 16.11 item 3) | CR, `ChangeRecordDraft.dc.html`, deviation: an "Advisory (beta)" badge beside "DRAFT by AI" until the cases are measured | The draft's label | 2026-10-29, "Board CR built: the draft is labelled Advisory (beta) beside DRAFT by AI"; docs/fidelity/change-record.md |
| 2026-10-29 | Deploy preview (PHASE8_PLAN 16.11 item 3) | CR, `ChangeRecordDraft.dc.html`, deviation: the words are refused for naming an untouched interface, another device or a quoted line, and may name what the preview's own checks name | The draft's words, checked by code | 2026-10-29, "Board CR built: the words may name what the preview's own checks name"; docs/fidelity/change-record.md |
| 2026-10-29 | Deploy preview (PHASE8_PLAN 16.11 item 3) | CR, `ChangeRecordDraft.dc.html`, deviation: a stale draft stays drawn, muted, under its notice; a typed reason marks it stale only at the card's next full re-plan | A draft after the preview it was made from changes | 2026-10-29, "Board CR built: a stale draft stays drawn, muted, under its notice; a typed reason marks it stale only at the next re-plan"; docs/fidelity/change-record.md; C2210 |
| 2026-10-29 | Deploy preview (PHASE8_PLAN 16.11 item 3) | CR, `ChangeRecordDraft.dc.html`, deviation: every fact the draft carries is drawn (the removals count, the network on hover, the families, the expected effects, What left Mercury, the trigger and model) | The draft's facts | 2026-10-29, "Board CR built: every fact the draft carries is drawn"; docs/fidelity/change-record.md |
| 2026-10-29 | C1843: AI cost safety | AI3, `SettingsAi.dc.html`, deviation: no cap's confirmation asks for a one-line reason beside the typed words, a refusal names each part missing, and the card's no-cap notice names who chose it, when and why | The AI (hosted) card's no cap | 2026-10-29, "The AI card's no cap asks for a reason"; docs/fidelity/settings-ai.md |
| 2026-10-29 | C1843: AI cost safety | AI2, `AiSpendPanel.dc.html`, deviation: a standing warning row "AI spend uncapped" while hosted AI is on and the day cap is unset, naming who unset it, when and why, which the board does not draw (rule 10c amended) | Needs attention while no day cap is set | 2026-10-29, "Needs attention: AI spend uncapped, a standing row while no day cap is set"; docs/fidelity/ai-spend.md |
| 2026-11-01 | The device's Intent tab | H-S built, deviation: five (the subtitle at HEAD, not the sha; the purpose and a held value's provenance not drawn; the app's table head; the checks at Store, not live chips; the result in place, not a second card) | C235 | 2026-11-01, "Board H-S built: five deviations" |
| 2026-11-01 | The top toolbar | P7, `ToolbarAssistant.dc.html`, approved (drawn 2026-10-29 as a proposal): the assistant, stages 1 to 3, its 17 questions at the recommendations | C1798 (16.10, card P7) | 2026-11-01, "Board P7 approved" |
| 2026-11-01 | The device page's Actions menu | Re-key…, deviation: a row board 7 does not draw, offered only while a refused key is held, else greyed with why | C2239 | 2026-11-01, "The Actions menu's Re-key…" |
| 2026-11-01 | SDN › Responses | S-HR, `SdnHighRate.dc.html`, drawn: the scan rule's L2-only fallback as High packet rate (watching, lower confidence, nothing proposed, joins a flood), its rules-table row | C2238 (a flood's onset reported as a scan) | 2026-11-01, "Board S-HR drawn and approved" |
| 2026-11-01 | The device's Intent tab | H-S, `DevIntentSecrets.dc.html`, drawn: the Secret references card (each reference intent names, what it is for, whether a value is held, never the value) and its write-only Set value… form (the value twice, a reason, the checks, Store the value) | Typing a value for a secret reference (C235; the lab account, item 2) | 2026-11-01, "Board H-S drawn and approved" |
| 2026-11-01 | Needs attention | NA-R, `AttentionRedesign.dc.html`, drawn: a section per severity with its count, one line per item, What to do first, the kept Explain or a code-written Why this happened, Acknowledged, the sidebar badges, phone width | The Needs attention redesign (20.6; the operator's answer of 2026-11-01, item 8: draw now, build later) | 2026-11-01, "Board NA-R drawn and approved" |
| 2026-11-01 | Monitoring › Alerts (P1, P1-H) | AlertsExplain and AlertsHistory, deviation: a twelfth pack section, the one-hop neighbours' lines and History | Neighbour evidence (C2176) | 2026-11-01, "P1 Alerts and P1-H: the neighbours' evidence"; docs/fidelity/alerts-explain.md, alerts-history.md |
| 2026-11-01 | Monitoring › Alerts (P1) | AlertsExplain, deviation: "Trimmed to fit the prompt's size" under an answer whose pack was trimmed | Trim per version (C2198) | 2026-11-01, "P1 Alerts: a trimmed pack said under the answer"; docs/fidelity/alerts-explain.md |
| 2026-11-01 | Monitoring › Alerts (P1) | AlertsExplain, deviation: the "withheld" note under an answer when lines were withheld as instructions | The injection flagger (C2271) | 2026-11-01, "P1 Alerts: lines withheld as instructions"; docs/fidelity/alerts-explain.md |
| 2026-11-01 | Device page, Devices, Topology; an operation's card | PS, `PlannedState.dc.html`, drawn: the planned state (amber, linked to the operation) and the card's Expected effects, Unexpected and Overdue | The attribution rule seen where people look (20.2, 20.3; C2274) | 2026-11-01, "Board PS drawn and approved" |
| 2026-11-01 | The device's Intent tab | H-S, deviation: a fifth state, "the device's value, as it keeps it" (a seeded value, or a typed one a verified deploy carried) | C2287 | 2026-11-01, "H-S, the Secret references card: a fifth state"; docs/fidelity/tab-intent.md |
| 2026-11-01 | The device page's Actions menu | ActionsMenu (board 7), deviation: Verify again… after Reload…, offered only while the last reload ended not verified | C2280 | 2026-11-01, "The device's Actions menu: Verify again…"; docs/fidelity/device.md |
| 2026-11-01 | The device's Intent tab | H (DevIntentStates, state 2), deviation: the committed result names each reference with no value with Set value…, Plan a deploy… greyed until each holds one | C2288 | 2026-11-01, "H's committed result: a reference with no value named"; docs/fidelity/tab-intent.md |
| 2026-11-01 | The device's Intent tab | H, deviation: the editor's head names the commit, the document's id labelled | C2292 | 2026-11-01, "H's head: one id"; docs/fidelity/tab-intent.md |
| 2026-11-01 | Devices, Intent (layers), a device's Intent tab, Credentials | FC, `FleetChanges.dc.html`, approved with changes by the operator (revision 2, canvas 189): layers, provenance, one plan and run with one stop rule, Credentials the one home, removal, P5/P7 on top | C2283, C2294 | 2026-11-01, "Board FC approved with changes by the operator" |
| 2026-11-01 | Needs attention | Landing, deviation: a withheld-lines row's Acknowledge… asks a disposition (true positive, benign or test, false positive) | C2295 | 2026-11-01, "Needs attention: a withheld-lines row acknowledged with a disposition"; docs/fidelity/landing.md |
| 2026-11-02 | Devices, Intent (layers) | FC built (f1), deviation: a plan no device's program moves on is committed with "Approve and commit: nothing to send", its run sending nothing | C2283 | 2026-11-02, "Board FC built, phase 2 (f1)" |
| 2026-11-02 | Devices | FC built (f2), deviation: FC1's Change across the N ticked… opens FC4's form with a Where part; Change a setting on N… kept until (f3); Make a group of these N… and the device page's group offer not built | C2283, C2304 | 2026-11-02, "Board FC built, phase 2 (f2)"; docs/fidelity/devices.md |
| 2026-11-02 | Devices, Intent (layers) | FC built (f3), deviation: Bulk intent's own screen (board D) retired; the change's form gains its Add a setting | C2283, C2307 | 2026-11-02, "Board FC built, phase 2 (f3)"; docs/fidelity/intent-layers.md |
| 2026-11-02 | SDN › Responses | S-HR built, deviation: six (no transport ports for L2-only; the flood not fired for the hold not passed; no "30 s earlier"; ends for clears; the flood's Began as line; the rules row's Responses allowed) | C2238 | 2026-11-02, "Board S-HR built"; docs/fidelity/sdn.md |

| 2026-11-02 | SDN › Responses | S-HR, deviation: a transfer's watching row says "Why it is not called a flood" with the session, where the board's rate-only reason stands | C2278 | 2026-11-02, "C2278 built"; docs/fidelity/sdn.md |
| 2026-11-02 | SDN › Responses, Needs attention | SdnResponses, deviation: an attack's member incident says "Part of the attack on <target> with N other incidents"; the rows not regrouped | C2279 | 2026-11-02, "C2279's design and build"; docs/fidelity/sdn.md |
| 2026-11-03 | The top bar, every page | P7 built, stage 1's first part, deviation: the top bar's AI Assistant always opens its panel, whose Ask draws the reason; the Advisory line unmeasured; Explain this screen, the gaps list, the per-person cap and the cost before sending not built yet | C1798 | 2026-11-03, "Board P7 built, stage 1's first part"; docs/fidelity/in-progress.md |
| 2026-11-03 | A device's Actions, the drift card | C2336's Check drift now, deviation: a menu row and its card, and "Read it again" on the drift card, in the device-actions boards' op-card pattern; no board draws them | C2336 | 2026-11-03, "C2336's Check drift now"; docs/fidelity/device.md |
| 2026-11-03 | SDN › Responses | S-HR, deviation: one large-packet stream's watching row says why it is not a flood and that it is left to a person, and draws Rate-limit this source… (a response awaiting a person, checked against the flood rule's policy); the rules table's Flood row names the small packets and the exception | C2313 | 2026-11-03, "C2313 built"; docs/fidelity/sdn.md |
| 2026-11-03 | No screen: the gate, CI and the commit checks | TI, no drawing: test and process integrity, seven items (red then green, protected guards, the bypass scanner, behaviour over presence, premise corrections measured, the register's downgrades reviewed, evaluation expectations), six decisions at their recommendations | C2346, C2345, C1651 | 2026-11-03, "Board TI drawn"; `docs/TEST_INTEGRITY.md` |
| 2026-11-03 | Settings › Installation › General (a new tab), every displayed time | TZ drawn: one display time zone, its card at rest, being changed (what moves and what does not) and saved (the day cap's day moving at the next midnight); six decisions at their recommendations | C2314 | 2026-11-03, "Board TZ drawn"; `docs/boards/display-time-zone.html` |
| 2026-11-03 | Needs attention, a band row's Acknowledge… | C2316's quiet period, deviation: the form gains "Until something new happens" or "A planned quiet period: N hours" (1 to 24), its expiry on the acknowledged list; the board draws the reason alone | C2316 | 2026-11-03, "C2316's quiet period on the Acknowledge… form"; docs/fidelity/landing.md |
| 2026-11-03 | The top bar, every page | P7's Assistant at laptop width, deviation: below 1366 px the AI mark alone (the board draws the word at 1a's desktop width and the mark at 1f's phone width, nothing between), laptops' gaps 12 px; measured by the top bar's fit test | C1798 | 2026-11-03, "P7's Assistant at laptop width"; docs/fidelity/in-progress.md |
| 2026-11-05 | Topology › Path… (the controller's layer), SDN › Flows | D (Lab 9), `docs/boards/sdn-trace.html`, drawn: the trace through flow tables for the final SDN lab's A5 and its ports bonus: the Layer switch and the question (IPv4, IPv6 or MAC, protocol, port), the delivered path with each hop's DPID, named in and out ports and flows, every other ending, refusals, a stale read, busy and failure, the routed layer beside it, a large fabric and phone; nine decisions by practice; supersedes `docs/boards/lab9-sdn.html` artboard D's sketch | C1911 | 2026-11-05, "Board D drawn: the SDN trace" |
| 2026-11-05 | A device's Actions, Diagnose…'s card | H16's Diagnose… card, deviation from board H's artboards I and J: Cancel in the card's head; the adjacencies with no protocol listed as not offered; Can't reach's target a device select and an address field; the run's time as the reads' bounds added, unmeasured; the result's head by the runbook's words, a Not checked part, and every step where J draws a hop table | C2413 | 2026-11-05, "H16's Diagnose… card"; docs/fidelity/device.md |
| 2026-11-05 | Diagnose…'s card, its hop table | H16's second part, deviation from artboard J: the ping reads "not interpreted" (C2414) where J draws a pass or fail; Open in History opens the device's History tab | C2413 | 2026-11-05, H16's second part; docs/STANDING_APPROVAL_LOG.md |
| 2026-11-05 | An alert's evidence card, Diagnose… | H16's second part, deviation: Diagnose… above Explain on the pack's card, beyond artboard I's heal rows | C2413 | 2026-11-05, H16's second part; docs/STANDING_APPROVAL_LOG.md |
| 2026-11-05 | History's Kind menu, Diagnoses | H16's second part, deviation from board K: a kind of its own where K draws a chip under Heal | C2413 | 2026-11-05, H16's second part; docs/STANDING_APPROVAL_LOG.md |
| 2026-11-08 | Settings › a network › Network, Code repository | drawn, docs/boards/code-repository.html (A to F) | The network's code repository setting, Fetch now and what it registered (the registry's read side, decision 8) | D8-R 1; docs/fidelity/settings.md |
| 2026-11-08 | SDN › Apps, NSOT export | drawn, docs/boards/nsot-export.html (A to G) | The NSOT export's writer: Export from NetBox…, its preview by hash and its commit (C2777, decision 8) | D8-R 2; docs/fidelity/sdn.md |
| 2026-11-08 | Settings › Network, Code repository | deviation from board code-repository A: the fetch's bound said beside Fetch now | C2777's build | D8-R 3; docs/fidelity/settings.md |
| 2026-11-08 | Settings › Network, Code repository | deviation from board code-repository D: Saved drawn muted, not green | C2777's build | D8-R 4; docs/fidelity/settings.md |
| 2026-11-08 | SDN › Apps, NSOT export | deviation from board nsot-export: a committed export that can't be read is drawn (no artboard draws it) | C2777's build | D8-R 5; docs/fidelity/sdn.md |
| 2026-11-08 | SDN › Apps, NSOT export | deviation from board nsot-export C: How does this work? before Cancel; no clock time on This export | C2777's build | D8-R 6; docs/fidelity/sdn.md |
| 2026-11-08 | SDN › Apps, NSOT export | deviation from board nsot-export F: Open History's commits, not the commit | C2777's build | D8-R 7; docs/fidelity/sdn.md |
| 2026-11-09 | SDN › Apps › an app, Versions; Settings › a network › Network, Code repository | drawn, docs/boards/app-publish.html (A to E) | Publishing an app version, minimal: Run its tests and Review and publish… on a Draft, the preview bound to its hash and test run, and Who may publish (C2854) | C2854 P 1; docs/fidelity/sdn.md |
| 2026-11-09 | SDN › Apps, New from words… (I-1 jobs, I-2 apps) | drawn, docs/boards/authoring-from-words.html (A to E), board only | An app or job drafted from plain words by one recorded AI call, checked read-only, tested in the harness, and downloaded to commit to the code repository | I-2 W 1 |
| 2026-11-10 | History, a self-healing row opened (and a device's History tab) | deviation from board H's artboards C and K (`docs/boards/heal-to-intent.html`): Download the change record (.md) in the row's links line after Show the change, not the card head; drawn only when the record was made | A heal's or an action's change record downloaded as .md, masked (C2773) | 2026-11-10, "Board H built: Download the change record (.md)"; docs/fidelity/history.md; docs/fidelity/tab-history.md |
| 2026-11-10 | SDN › Switches (Lab 9 Obj 2) | revised, docs/boards/lab9-sdn.html A: the OpenFlow templates card (each template's status per network; Confirm against a capture…, its capture beside the template's cited lines; a draft template sends nothing), and the preview naming the committed NSOT export it reads | Obj 2's NSOT-driven configuration of every switch, through the templates' draft-until-confirmed rule (docs/LAB9_OPENFLOW.md section 3) and C2777's export hash | Obj 2 |
| 2026-11-10 | SDN › Apps, DHCP steering (Lab 9 Obj 4) | drawn, docs/boards/lab9-sdn.html B (the DHCP card; the DNS card superseded by Obj 3's app) | DHCP requests unicast to the router from the edge, its replies trusted only from its port | Obj 4 |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | drawn, docs/boards/lab9-sdn.html I | An AI analyst over every switch's live state, each finding's evidence checked in code, a planted-issues sheet | B1 |
| 2026-11-10 | SDN › Apps, Add an app as a Draft… (and New from words…'s D) | revised, docs/boards/authoring-from-words.html (D redrawn, F new; B and C to match), F built | Mercury's one write path to a code repository, a new app folder only, as a Draft: the exact commit previewed, confirmed by its hash, pushed fast-forward only, recorded and fetched (the operator's decision of 2026-11-10) | I-2 W 2; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Apps, Add an app as a Draft… | deviation from board authoring-from-words D: the preview's files drawn as a table | Its build | I-2 W 3; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Apps, Add an app as a Draft…, a new version | revised, docs/boards/authoring-from-words.html (G new; C, D and F's sentences to match), G built | A new version of an app Mercury registered as a Draft, its folder exactly a registered version's content and its version above every registered one; every registered version stays pinned (C2905) | C2905 W 1; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Switches, summary | deviation from board lab9-sdn A: a sixth count, not configured | C2902's build | Board lab9-sdn A built, 1; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, the table | deviation from board lab9-sdn A: Last configured in place of Switch reports (no switch read per view) | C2902's build | Board lab9-sdn A built, 2; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, a switch's detail | deviation from board lab9-sdn A: opened from the switch's name; NetBox values, driver, last configuration and its checks; no Intent row, diagnosis or Open in NetBox | C2902's build | Board lab9-sdn A built, 3; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, row actions | deviation from board lab9-sdn A: a checkbox per row, Preview the fix… on not-configured rows too, a group folds past 25 | C2902's build | Board lab9-sdn A built, 4; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, Configure from NetBox…'s preview | deviation from board lab9-sdn A: each program in its template's own forms, its own hash, Not sent, Verify's 12 s, nothing saved | C2902's build | Board lab9-sdn A built, 5; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, the result | deviation from board lab9-sdn A: one record per switch and the not-saved sentence, not one commit and two receipts | C2902's build | Board lab9-sdn A built, 6; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, the templates card | deviation from board lab9-sdn A: every rendering template, the capture picker in its row, IPv4-only and no-vendor-driver notes; the capture's whole masked answer in the confirm | C2902's build | Board lab9-sdn A built, 7; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, IPv6 | deviation from board lab9-sdn A: the IPv4-only controller line under the bar | C2902's build | Board lab9-sdn A built, 8; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Switches, page head | deviation from board lab9-sdn A: "SDN · Switches" and its sub-line, as every SDN tab | C2902's build | Board lab9-sdn A built, 9; docs/fidelity/sdn-switches.md |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | deviation from board lab9-sdn I: Collect now, a read job a person starts, beside the collection's line | B1's collection, never a page view | Board lab9-sdn I built (Lab 9 B1), 1; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | deviation from board lab9-sdn I: Trace a packet… and Add flow… stay where Flows draws them, not in the Analyse row | One home per action | Board lab9-sdn I built, 2; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | deviation from board lab9-sdn I: evidence ids by controller and DPID, not by switch name | Stable ids for planted issues and B4's fixed snapshot | Board lab9-sdn I built, 3; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | deviation from board lab9-sdn I: the answer's line names the model and who asked; Was this right? is the shared control | One Was this right? under every AI answer | Board lab9-sdn I built, 4; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | deviation from board lab9-sdn I: the planted sheet's evidence under each name, Why editable with Save, the download as Markdown and CSV | The handout's found, missed and why; the lab document and B5's log | Board lab9-sdn I built, 5; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | deviation from board lab9-sdn I: the states it does not draw (no collection, collecting, couldn't collect or analyse, a newer snapshot, the sheet unreadable) said in place | Every action ends readable | Board lab9-sdn I built, 6; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse this network (Lab 9 B1) | deviation from board lab9-sdn I: the severity set adds info; the check's note counts the removed ids and shortened texts too | The schema's fixed set, checked in code | Board lab9-sdn I built, 7; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Apps, DHCP steering (Lab 9 Obj 4) | deviation from board lab9-sdn B: the counts since each flow was installed, not the last hour | Its build (C2904) | C2904 B 1; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Apps, DHCP steering (Lab 9 Obj 4) | deviation from board lab9-sdn B: settings, the preview, a refusal and the result drawn, which the DHCP card does not draw | Its build (C2904) | C2904 B 2; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Apps, DHCP steering (Lab 9 Obj 4) | deviation from board lab9-sdn B: the server line names its switch interface and whether the NSOT protects it; the requests line its hosts | Its build (C2904) | C2904 B 3; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Policies (Lab 9 B2) | drawn, docs/boards/lab9-sdn.html E | The intent controller: a policy in words, every name resolved and every check made in code before any flow, previewed and confirmed by hash through the one flow path | B2 |
| 2026-11-10 | SDN › Policies, Describe a policy | deviation from board lab9-sdn E: the per-call cap in place of an estimate, and the export's short hash | B2's build | Board lab9-sdn E built, 1; docs/fidelity/sdn-policies.md |
| 2026-11-10 | SDN › Policies, Checked against NetBox | deviation from board lab9-sdn E: each name's resolution, and the switch's platform and placement | B2's build | Board lab9-sdn E built, 2; docs/fidelity/sdn-policies.md |
| 2026-11-10 | SDN › Policies, Which one? | deviation from board lab9-sdn E: asked for a stem of several hosts or a host and a tag | B2's build | Board lab9-sdn E built, 3; docs/fidelity/sdn-policies.md |
| 2026-11-10 | SDN › Policies, Impossible | deviation from board lab9-sdn E: the meter features read now, no capability-matrix link | B2's build | Board lab9-sdn E built, 4; docs/fidelity/sdn-policies.md |
| 2026-11-10 | SDN › Policies, Refused by a protected flow | deviation from board lab9-sdn E: a narrowing the schema can state (a protocol and port, or a destination) | B2's build | Board lab9-sdn E built, 5; docs/fidelity/sdn-policies.md |
| 2026-11-10 | SDN › Policies, Committed policies | deviation from board lab9-sdn E: the committed list drawn (board S9 absent), the callout under the words box | B2's build | Board lab9-sdn E built, 6; docs/fidelity/sdn-policies.md |
| 2026-11-10 | SDN › Policies, Preview the flows… | deviation from board lab9-sdn E: SDN › Flows' operation card, headed with the policy | B2's build | Board lab9-sdn E built, 7; docs/fidelity/sdn-policies.md |
| 2026-11-10 | SDN › Responses (Lab 9 B3) | drawn, docs/boards/lab9-sdn.html F: the link-down rule and its card, the capability matrix with its fallback, the loop's run-for bound | Link failure detected and its reroute verified, a vendor limit and its fallback, a loop that stops by itself | B3 |
| 2026-11-10 | SDN › Responses, the link card's action | deviation from board lab9-sdn F: its state chip and Verify the reroute (a read), no Proposed reroute or Preview the reroute… | B3's build | Board lab9-sdn F built, 1; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Responses, the link card's fields | deviation from board lab9-sdn F: Hosts behind it and Reroute (each host pair traced), no Traffic on it before, Backup or fast-failover note | B3's build | Board lab9-sdn F built, 2; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Responses, the loop's Run for | deviation from board lab9-sdn F: 5, 20 and 60 minutes, no Until stopped; no stop at the AI day cap | B3's build | Board lab9-sdn F built, 3; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Responses, the Link down rule | deviation from board lab9-sdn F: a row of the Detection rules card, not the loop card | B3's build | Board lab9-sdn F built, 4; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Responses, the matrix's rows | deviation from board lab9-sdn F: one row per switch, no group features read, the version from table features | B3's build | Board lab9-sdn F built, 5; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Responses, When it cannot | deviation from board lab9-sdn F: rate-limit → drop only; meters not read keep the rate limit | B3's build | Board lab9-sdn F built, 6; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Responses, Link failures' place | deviation from board lab9-sdn F: its own full-width card under the incidents, drawn only while open | B3's build | Board lab9-sdn F built, 7; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Responses, a code-decided classification | deviation from board lab9-sdn F (no board draws it): marked Code, "decided in code, no AI call" | C2305's code part | Board lab9-sdn F built, 8; docs/fidelity/sdn.md |
| 2026-11-10 | History › Export (Lab 9 B5) | drawn, docs/boards/lab9-sdn.html H | The call and cost log and the false-positive and failure log, each as CSV and JSON for a network and a range | B5 |
| 2026-11-10 | History › Export (Lab 9 B5) | deviation from board lab9-sdn H: History's fourth tab, under History's head and the remote's card | One History page, its tabs a link apart | Board lab9-sdn H built, 1; docs/fidelity/history-export.md |
| 2026-11-10 | History › Export (Lab 9 B5) | deviation from board lab9-sdn H: whole UTC days, at most 31, with Show | A ledger summed by UTC day, a file at most a month | Board lab9-sdn H built, 2; docs/fidelity/history-export.md |
| 2026-11-10 | History › Export (Lab 9 B5) | deviation from board lab9-sdn H: the calls line counts each outcome by verdict, any cap, not the day cap alone | An exact count by the ledger's verdict | Board lab9-sdn H built, 3; docs/fidelity/history-export.md |
| 2026-11-10 | History › Export (Lab 9 B5) | deviation from board lab9-sdn H: the failure log adds planted misses, evaluation false positives, answers said wrong and other AUTO failures; per-case evaluation misses said as not recorded | Every record Mercury keeps of where the AI layer was wrong | Board lab9-sdn H built, 4; docs/fidelity/history-export.md |
| 2026-11-10 | History › Export (Lab 9 B5) | deviation from board lab9-sdn H: every failure kind's count, what is not recorded, and the calls naming no network | A subset says so | Board lab9-sdn H built, 5; docs/fidelity/history-export.md |
| 2026-11-10 | History › Export (Lab 9 B5) | deviation from board lab9-sdn H: a refused range, an unreadable record and an empty range said in place | Every action ends readable | Board lab9-sdn H built, 6; docs/fidelity/history-export.md |
| 2026-11-10 | SDN › Flows, Analyse with the trace tool (Lab 9 B4) | deviation from board lab9-sdn I: its own card under the two, its press, AI mark, two-call estimate and hosts at its head | B4's technique beside B1 on the same snapshot | Board lab9-sdn I built for Lab 9 B4, 1; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse with the trace tool (Lab 9 B4) | deviation from board lab9-sdn I: Tool calls under the answer, each read with its arguments, verdict and short answer | The evidence one level down; the send log the record | Board lab9-sdn I built for Lab 9 B4, 2; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse with the trace tool (Lab 9 B4) | deviation from board lab9-sdn I: the comparison table on the same snapshot (findings, found, missed, false positives, calls, cost) | The TA's approved definition | Board lab9-sdn I built for Lab 9 B4, 3; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, Analyse with the trace tool (Lab 9 B4) | deviation from board lab9-sdn I: no host table, couldn't analyse, an older snapshot and the second pass not run, each said in place | Every action ends readable | Board lab9-sdn I built for Lab 9 B4, 4; docs/fidelity/sdn.md |
| 2026-11-10 | History › Export (Lab 9 B5) | deviation from board lab9-sdn H: the failure log's words add every analysis's planted misses, B3's false-positive runs and B4's wrong evaluation runs, and Not recorded names only the other case scripts' misses | The one failure log the handout asks for | Board lab9-sdn H built, 7 (C2943, C2945, C2946); docs/fidelity/history-export.md |
| 2026-11-10 | SDN › Flows, Analyse this network's planted-issue sheet (C2913, C2956) | revised, docs/boards/lab9-sdn.html I: each planted row's Edit… and Remove… (its confirm saying what survives and where), Changes to the sheet, and the "planted after this analysis" mark | A mistyped evidence id corrected rather than read as missed; an issue planted after an analysis never called its miss, one rule for the page, the downloads and History › Export | Board lab9-sdn I revised for C2913 and C2956; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, the planted-issue sheet (C2913) | deviation from board lab9-sdn I: Remove…'s confirm a plain paragraph with a danger button, not a red box | A question, not a refusal | Board lab9-sdn I built for C2913 and C2956, 1; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, the planted-issue sheet (C2913) | deviation from board lab9-sdn I: Changes to the sheet counts the removed, draws the newest 20 with stamps, the rest in the Markdown | Bounded and collapsed, the whole history one level down | Board lab9-sdn I built for C2913 and C2956, 2; docs/fidelity/sdn.md |
| 2026-11-10 | SDN › Flows, the planted-issue sheet (C2913) | deviation from board lab9-sdn I: refusals, an all-removed sheet and the corrected-by hover said in place | Every action ends readable; refusals name both operands | Board lab9-sdn I built for C2913 and C2956, 3; docs/fidelity/sdn.md |
| 2026-11-10 | History › Export (Lab 9 B5, C2954) | deviation from board lab9-sdn H: the failure log's words add the classification cases a recording missed, and Not recorded names only the four case scripts still outside the record | The one failure log the handout asks for | Board lab9-sdn H built, 8 (C2954); docs/fidelity/history-export.md |
| 2026-11-10 | Needs attention, a row opened in place: the fix-it path (recurring issues and saved fixes, C2838) | drawn, no file in docs/boards/: text only, kept with the operator's reports (recurring-fixes-board.md): the eight steps, each with its failure states, worked on r7's lost telemetry streams; the AI's tools as one registry | The charter's "The fix-it path": the notification with its "Seen before" line, Explain and Mercury's own diagnosis, the proposed fix, the approval, the run, the verification and the choice to save, the save into self-healing, and every failed step named | Board recurring-fixes, and its decisions 1 to 6 |
| 2026-11-10 | SDN › Apps and NetBox, the Hosts found card (end-host discovery into NetBox, C2973) | drawn, no file in docs/boards/: text only, kept with the operator's reports (host-discovery-board.md): the card and its groups, the "Add N hosts to NetBox" preview, its refusals and result, a moved host and a stale host | End hosts found on the fabric proposed into NetBox with a preview a person confirms, cabled to their switch port and never managed by Mercury | Board host-discovery, and its decisions 1 to 6 |
| 2026-11-10 | Needs attention, a lost telemetry stream's row (C2838) | deviation from the Landing board: the row offers Re-subscribe <device>'s telemetry (<ids>)… on its line, opening its card in the row (the outcome first, each subscription ticked, the exact program one level down, a reason, the button named for the work; a receiver left removed leads with Re-add the receiver), where the boards draw an alert row's action as Read the rule in Grafana | The lost stream's one action, inside an existing screen: a card in the row, no new screen or tab | C2838 1; docs/fidelity/landing.md |
| 2026-11-11 | The device page's Actions menu: Declare a fault drill… and its card (C3142) | drawn, no file in docs/boards/: text only, the incident page's board section I1 (incident-page-board.md, kept with the operator's reports) and the operator's words of 2026-11-11 for the card: the device fixed, the expected fault, minutes 1 to 15 (10 by default), a reason optional, one primary action "Declare the drill", the result in place ("Declared: a drill on <device> until HH:MM: <expects>. Inject the fault now; an incident on <device> before HH:MM is a drill."), busy on itself, no toast | A fault declared before it is injected, so its incident is tagged a drill at creation, exempt from guards 9 and 11 and counted apart from the real figures; a card in place of the tab, no new screen or tab | 2026-11-11, "Declare a fault drill…"; docs/fidelity/device.md |
| 2026-11-11 | Update, Still to do on the host and Host steps declined; Needs attention, a host step's row and a scheduled job's failed row | no drawing, no file: the operator's own words of 2026-11-11 (the Update page has no board; its next change was to get a mockup, tests/signed_off_screens.py) | Recorded closes: Decline this step… with a reason and its one primary action, Decline the step; Open the Update page as a host step row's one action; a scheduled job's failed run acknowledged until the workflow's next scheduled run | Recorded closes (2026-11-11); docs/fidelity/landing.md |
| 2026-11-11 | Settings › Installation › Access and identity, the Display names card; and every screen that draws a person | drawn, no file in docs/boards/: text only, kept with the operator's reports (incident-page-board.md, section E2a): one function draws every person, the filter for recorded words, the per-person store, the card with Change…, Save and Use the default, its five refusals | Display names, set per person, the part before the "@" by default; the full verified identity only in a collapsed record | Board incident-page E2a (Display names) |
| 2026-11-11 | Every v2 screen that draws a person | deviation from each screen's board: a person is drawn by display name where the board draws the identity (the `people` filter in each template, Needs attention's rows through its model, History's line and people filter, the name chip) | The operator's decision of 2026-11-11: no identity on a screen outside a collapsed record | Display names: a person is drawn by display name on every screen; each docs/fidelity/ record compared again 2026-11-11 |
| 2026-11-11 | The name chip, every page | deviation from board incident-page E2: the hover draws the display name too, where E2's table kept the full identity in the hover | A hover is in the page: the identity stays in a collapsed record | Board E2a built, 1 |
| 2026-11-11 | Settings › Installation › Access and identity, Display names | deviation from board incident-page E2a: you, then a row for each other person who has one ("another person"), each identity under its own collapsed "The verified identity", each form naming its person by a key | The page holds an identity only in a collapsed record; an admin changes each person's own row | Board E2a built, 2 |
| 2026-11-11 | Settings › Installation › Access and identity, Display names | deviation from board incident-page E2a: every verified person is an admin until Mercury holds roles; the "Only an admin" refusal is the store's, reached by no screen yet | Settings' own rule for an admin's decision | Board E2a built, 3 |
| 2026-11-11 | Settings › Installation › Access and identity, Display names | deviation from board incident-page E2a: a sixth refusal, a name Mercury uses for itself, a service or nobody | A record "by Mercury" is never a person's | Board E2a built, 4 |
| 2026-11-11 | Settings › Installation › Access and identity, Display names | deviation from board incident-page E2a: Use the default keeps the row, empty, with who returned it and when | The last change to a person's name keeps who made it | Board E2a built, 5 |
| 2026-11-11 | History (a row's By, an AI call's prompt and answer) and SDN › Apps' Add an app as a Draft | deviation from board incident-page E2a: a record drawn exactly as written is closed where it holds an identity ("The identity as recorded", a folded part saying why, "The commit's message, as it is recorded") | The record is never rewritten and its identity is not on the page until a person opens it | Board E2a built, 6 |
| 2026-11-11 | Settings › Installation › Notifications | deviation from board incident-page E2a: a destination address is drawn whole, marked in the page as a setting's value | A destination is read whole to be checked; it is not a person | Board E2a built, 7 |
| 2026-11-11 | History › Export's files | deviation from board incident-page E2a: every text cell is written through the filter, and the first lines say so | The files hold no identity for any record | Board E2a built, 8 |
| 2026-11-11 | The display names' store | deviation from board incident-page E2a: written through `filestore.write_atomic`, as the network choices' store is | Atomic replace and owner-only from creation in one primitive | Board E2a built, 9 |
| 2026-11-12 | Needs attention, Recent changes (a heal's row) and History (the same receipt) | deviation from the Landing board: a heal's row reads "Heal <device> · … · N lines re-applied", by Mercury's self-healing, the policy's setter after it | The operator's words of 2026-11-12; Mercury did the work under a confirmed policy, and the row counts what the card says it re-applied | The heal's row (2026-11-12); docs/fidelity/landing.md |
| 2026-11-11 | One incident's own page, `/v2/incident/<hi- id>` (its first slice, read-only) | drawn, no file in docs/boards/: text only, kept with the operator's reports (incident-page-board.md, parts B, C and F): the header with its four recorded times and TIME TO REPAIR, the timeline, What's wrong, What Mercury has done, What to do, the AI troubleshooting frame, Evidence and The record; the fold's redirect, the 404 and the unreadable record | Each incident its own page (the operator's design change of 2026-11-11); a failed verify never reads "Fixed"; the fifth state "cleared" | Board incident-page B (one incident's own page); docs/fidelity/incident.md |
| 2026-11-11 | One incident's own page: its times | deviation from board incident-page B: each time with its date and to the second in the viewer's zone, by the page's one clock element | An incident may be days old; one time zone per screen | Board incident-page B built, 1; docs/fidelity/incident.md |
| 2026-11-12 | One incident's own page: the header | deviation from board incident-page B: who the fix was by is said once, beside TIME TO REPAIR or on the attempt's line, as "by Mercury's self-healing · policy set by <display name>" (or "… · approved by <display name>") | Each fact appears once on a screen; the operator's attribution of 2026-11-12 | Board incident-page B built, 2; docs/fidelity/incident.md |
| 2026-11-11 | One incident's own page: its states | deviation from board incident-page F: a heal ended without a passed verify is "needs a person", never "resolved: read-only"; a heal refused at its apply reads "not fixed: nothing was sent"; a declined proposal is "cancelled" | A closed record is not a resolved incident | Board incident-page B built, 3; docs/fidelity/incident.md |
| 2026-11-11 | One incident's own page: the timeline | deviation from board incident-page B4: a card of its own on every state, open on a resolved incident and collapsed on any other | One page for every state | Board incident-page B built, 4; docs/fidelity/incident.md |
| 2026-11-12 | One incident's own page: What Mercury has done | deviation from board incident-page B2: the heal's five stages, the same its device's page draws for History's Open the card, where the board draws the steps on one line | One stepper, never a copy of the steps (the operator, 2026-11-12) | Board incident-page B built, 5; docs/fidelity/incident.md |
| 2026-11-11 | One incident's own page: AI troubleshooting | deviation from board incident-page B5: the frame's words name no board, and "No AI call is recorded" stands where the board says "No AI was spent" | The page says what its records hold | Board incident-page B built, 6; docs/fidelity/incident.md |
| 2026-11-11 | One incident's own page: an unknown id, another kind of id, an unreadable record | deviation from board incident-page C: the 404 names the stores it looked in and links Needs attention and History; another kind of id says its page comes later; an unreadable record draws what could be read | Neither the incident index nor the incidents list exists yet | Board incident-page B built, 7; docs/fidelity/incident.md |
| 2026-11-12 | One incident's own page: its live region | deviation from board incident-page B: the whole incident is drawn again when self-healing announces (`drift`), and while its heal runs on each step, as its device's card is | What self-healing announces today | Board incident-page B built, 8; docs/fidelity/incident.md |
| 2026-11-11 | One incident's own page: the level | deviation from board incident-page B0: derived each time from the incident's own outcome, until the incident index keeps it | The index is a later slice | Board incident-page B built, 9; docs/fidelity/incident.md |
| 2026-11-12 | History and a device's History tab, an opened self-healing row | deviation from board D (History) and board H, artboard C: **Open the incident**, a link to the incident's own page, beside Open the card | One place per incident (the operator's item 5) | Board incident-page F built for History, 1; docs/fidelity/history.md, tab-history.md |
| 2026-11-12 | Needs attention, a self-healing item about one incident | deviation from the Landing board: **Open the incident** under Why this happened, a link beside the row's one action | One place per incident (the operator's item 5) | Board incident-page F built for Needs attention, 1; docs/fidelity/landing.md |
| 2026-11-12 | An incident's page, its AI troubleshooting section; and a hand-over's own page, `/v2/incident/<id>/handover/<version>` | drawn, no file in docs/boards/: text only, kept with the operator's reports (recurring-fixes-board-v2.md, every state but the AI's own, and step 8's write-up): the totals, the attempts one line each, the STOP, Retry with more information, the proposal and its repeat flag, the operation's card, Cancel, Hand over, the cap's refusal, resolved read-only | AI troubleshooting where no pre-made fix exists, a section of the incident's page (the operator's STRETCH 1 and design change, 2026-11-11), built with no AI call (the fix-it plan's S4) | Board recurring-fixes v2; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page, AI troubleshooting: an attempt's Open the run | deviation from board recurring-fixes v2: opens the run's own card on its device's page | One card per run, never a copy | Board recurring-fixes v2 built, 1; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page, AI troubleshooting: the STOP | deviation from board recurring-fixes v2: What it found per subscription from the run's record, no Undone line | The operation's own checks | Board recurring-fixes v2 built, 2; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page, AI troubleshooting: Retry with more information | deviation from board recurring-fixes v2: re-planned by Mercury's own diagnosis with no AI call, its cost line and button saying so, opened and closed by its summary | No figure claims a call that is not made | Board recurring-fixes v2 built, 3; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page, AI troubleshooting: a repeat's Approve | deviation from board recurring-fixes v2: What is different now is its own field on the operation's card | One field, one fact | Board recurring-fixes v2 built, 4; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page, AI troubleshooting: cancelled | deviation from board recurring-fixes v2: Retry with more information is the new press | The AI's own press is S5 | Board recurring-fixes v2 built, 5; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page: its live region | deviation from board incident-page B: also drawn again on an operation's end (`privileged`) | The section's attempts are operations | Board recurring-fixes v2 built, 6; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page, AI troubleshooting: nothing tried | deviation from board recurring-fixes v2: Hand over… offered, and Troubleshoot with AI said to come with its call | The page board's table F; the AI is S5 | Board recurring-fixes v2 built, 7; docs/fidelity/incident.md |
| 2026-11-12 | An incident's page, AI troubleshooting: its head | deviation from board recurring-fixes v2: a "beta: no AI call yet" badge, and a device with no identity said | Decision 13; a record needs the device's identity | Board recurring-fixes v2 built, 8; docs/fidelity/incident.md |
| 2026-11-12 | Settings › Installation › AI, the AI troubleshooting card (C3193) | deviation from board AI3: a second card under AI (hosted), the mode and the per-incident cap, saved by Save, no reason asked | The AI tab holds every installation-wide AI decision; no Background processes page exists | Board recurring-fixes v2 built, 9; docs/fidelity/settings-ai.md |
| 2026-11-12 | Needs attention, an opened item whose reading is a background check's | deviation from board NA-R (the Landing board): **Run the check again** at the end of the item's Details line, beside the reading's age, busy on itself, its refusal or failure in place | A fix made outside Mercury clears its row without waiting for an hourly check (the operator's overnight item 9, C3240) | Needs attention: Run the check again on a row's Details line; docs/fidelity/landing.md |
| 2026-11-15 | Needs attention and Incidents, the control strip's AI switch | G2, `~/Documents/nmas-reports/boards/g2-control-strip.html`, revised (part 3): "AI troubleshooting: Automatic", one inline line before it and nothing else, its refusal linking the limits card | The operator's minimal design, item 1 (C3769, C3748) | Board G2 amended, part 3, and G2b drawn |
| 2026-11-15 | Settings › AI, AI troubleshooting on a network | G2b, the same file, part 5, drawn: Off / Manual / Automatic, the spending limits with the estimate beside them and its acknowledgement, the detailed form for audit | The operator's minimal design, items 2 and 3 (C3769) | Board G2 amended, part 3, and G2b drawn |
| 2026-11-15 | Settings › AI, AI troubleshooting on a network | deviation from board G2b: the three levels one segmented control | One decision, one control | Settings › AI's AI troubleshooting card built from board G2b; docs/fidelity/settings-ai.md |
| 2026-11-15 | Incidents and Needs attention, a row about an incident | no drawing: "AI investigating since HH:MM", then the AI's one-line outcome, live | The operator's instruction (Gate 2) | Incidents' and Needs attention's rows say "AI investigating since HH:MM"; docs/fidelity/incidents.md |
| 2026-11-20 | SDN › Responses | deviation from board SdnResponses: the Proposed column and an opened incident's Proposed line name the switch by its name, its datapath id on hover | A switch named as NetBox names it, never "(None)" | The Lab 9 hardware's Responses items, the switch's name and the inactive warning, 1; docs/fidelity/sdn.md |
| 2026-11-20 | SDN › Responses, a response's preview | deviation from board SdnResponse: a warning above Send where the loop logged the threat no longer active | Send stays the person's choice, said before it | The Lab 9 hardware's Responses items, the switch's name and the inactive warning, 2; docs/fidelity/sdn.md; docs/fidelity/sdn-policies.md |
| 2026-11-20 | SDN › Responses, a watched High packet rate | no drawing on board SdnResponses: Watch its ports…, its preview SDN › Flows' operation card | The scan tripwire, a person's flow change | Board SdnResponses built for the scan tripwire; docs/fidelity/sdn.md |
| 2026-11-20 | SDN › Responses, a flood incident | no drawing on board SdnResponses: Watch its ports… on a flood of small packets from one source; the rate-limit fields at the answered rule's default | The scan wins over the flood; a scan's limit in packets a second | Board SdnResponses built for the scan tripwire, 2; docs/fidelity/sdn.md |
| 2026-11-20 | SDN › Responses, a response awaiting a person | deviation from board SdnResponses: one Preview the <action> instead… per other allowed action, and Not offered with why for a drop the protected set refuses | Every action the policy allows reachable on the card | Board SdnResponses built for the scan's response choice; docs/fidelity/sdn.md |
| 2026-11-27 | An incident's page, the card's fixes | fix-choice, `docs/boards/fix-choice.html`, drawn: Fixes for this problem (a row per matching saved fix, one Recommended with why, every Run alike), Hand over… under it, the stepper alone while a fix runs, a failure above the list, Make this fix automatic? | The operator's Stage 5 step 7 (C4301 to C4304) | Board fix-choice; docs/fidelity/incident.md |
| 2026-11-27 | An incident's page, the saved-plans card | deviation from board saved-plans S (`docs/boards/saved-plans.html`): its list of matching scripts with Promote removed, moved into Fixes for this problem; nothing offered to save after a saved fix's run | Each fix appears once (C4304) | Board saved-plans S changed; docs/fidelity/incident.md |
| 2026-11-27 | A fix's page, How it runs | deviation from board fix-bpdu-guard (`docs/boards/fix-bpdu-guard.html`): one line saying why Set Automatic… is not offered for a fix matching any port | Never offered, refused by the store too (C4304) | A fix's page says why Set Automatic… is not offered; docs/fidelity/fix.md |
| 2026-11-28 | Every page, the toolbar assistant's panel | assistant-chat, `docs/boards/assistant-chat.html`, drawn: the panel as a continuous chat (the head with New conversation, Past conversations and About the assistant; the conversation, newest at the foot; the box pinned at the foot with Send, or Stop while one is answered; markdown answers, source chips, a collapsed Ran N reads, the quiet line, a hand-off button; AI off greyed; the resizable left edge) | The operator's order of 2026-11-28, "rebuild it as a continuous chat" | Board assistant-chat; docs/fidelity/assistant-chat.md |
| 2026-11-28 | Every page, the toolbar assistant's panel | deviation from board assistant-chat (`docs/boards/assistant-chat.html`): five, the time on the person's message, the hand-off's and Stop's words on hover, a read's opened line, each call named in the quiet line | No narration beside a control; each message records its page | Board assistant-chat built: its five deviations; docs/fidelity/assistant-chat.md |
| 2026-11-28 | Every page, the toolbar assistant's panel | deviation from board assistant-chat (`docs/boards/assistant-chat.html`): the working indicator is one status line, the earlier steps on its hover | Only the one stepper draws a list of steps | Board assistant-chat built: a sixth deviation, one status line; docs/fidelity/assistant-chat.md |
| 2026-11-28 | Every page, the toolbar assistant's panel | assistant-chat revised: the model selector beside Send (Haiku 5.5 the default, Sonnet 5.5 and Opus 5.5 with their cost against it); built with the keys line wrapping at 440 px | The operator's order of 2026-11-28, "add a model selector to the chat" | Board assistant-chat: the model selector; docs/fidelity/assistant-chat.md |
| 2026-11-28 | Every page, the toolbar assistant's panel | assistant-chat F and G, `docs/boards/assistant-chat.html`, drawn: a change's plan presented in the conversation for approval (the plan engine's card loaded inside the answer, Approve bound to its hash, each answer's card its own), and "Mercury has no tool for this" | The operator's order of 2026-11-28, the assistant as a senior network engineer | Board assistant-chat F and G; docs/fidelity/assistant-chat.md |
| 2026-11-29 | Every page, the toolbar assistant's panel | assistant-chat H, I and J, `docs/boards/assistant-chat.html`, drawn: the model's confidence out of 100 on every answer (its basis on hover; "Confidence not stated" when missing or unreadable, never guessed), a plan's confidence above Approve with its basis in words, Ask another model… at the approval point (the same question and place on another of the assistant's models, one path with Send), and the second model's answer and plan under the first, each its own card and Approve | The operator's order of 2026-11-29, "leave model selection up to the user and make sure the AI response includes a confidence score out of 100. When prompting for approval, users can also choose to re-evaluate with a different model" | Board assistant-chat H, I and J; docs/fidelity/assistant-chat.md |
| 2026-11-29 | A fix's page, How it runs; an incident's page, the card's fixes and the saved-plans card | deviation from boards fix-bpdu-guard, fix-choice and saved-plans S: Set Automatic…, Make this fix automatic? and Promote… state the risk their press accepts for a fix that is not access ports, in place of the never-automatic lines | The operator's ruling of 2026-11-29, any port fix automatic once a person approves it (C4366) | Set Automatic… states the risk its press accepts; docs/fidelity/fix.md, docs/fidelity/incident.md |
| 2026-11-29 | A device's Intent tab, Interfaces; every page, the toolbar assistant's panel | interface-actions A to D, `docs/boards/interface-actions.html`, drawn: the Interfaces card (each interface of committed intent, IPv4 beside IPv6, Edit description…, Shut or No shut, Access VLAN… on an access port), the plan engine's own card in place under the row, a refusal in place, and the assistant's "Mercury does this without AI" with the form pre-filled | The operator's cost diet of 2026-11-29 (docs/design/ai-cost-diet.md 2 items 1 and 2, C4388) | Board interface-actions A to D; docs/fidelity/tab-intent.md, docs/fidelity/assistant-chat.md |
| 2026-12-01 | Every page, the toolbar assistant's panel and a plan's page: the plan card | deviation from the plan card's board, which draws a step as one line of words: an intent-edit step draws its change as a diff under its line (each path, the lines removed and added, a single value as old and new) | The operator, 2026-12-01: "present intent changes as a diff" (C4411) | docs/fidelity/plan.md, assistant-chat.md |
| 2026-12-01 | A device's NetBox tab; the NetBox job card | deviation from the NetBox page's board and the tab's (`redesign/NetBoxBrowser.dc.html`), which draw no status control: a Status select and Set status… below Import into NetBox…, its preview and one-time confirm in the NetBox job card (Set status, busy as Setting…) | The operator, 2026-12-01: "we need a way for Mercury and the AI assistant to at least update netbox statuses" (C4422) | docs/fidelity/netbox.md |
| 2026-12-01 | A network's Settings › Network tab: What AI may send | deviation from board N, which draws Configuration "off: the classification marking is not built" with no action: off by default, Turn on… with a reason and Turn off, as Device state | The operator, 2026-12-01: "couldn't nearly everything be done just by editing and deploying intent and using show commands" (C4431) | docs/fidelity/settings.md |
| 2026-12-03 | Home's line about Mercury itself; Settings › System health (the UX fork, branch `ux/redesign` only) | board system-health (docs/boards/system-health.html, A to C), self-signed: Mercury's own items and What was checked leave Home for System health, drawn there by Home's own list, Home keeping one line; a deviation from the landing's boards, which draw both on Home | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/system-health.md |
| 2026-12-04 | Home's four health tiles (the UX fork, branch `ux/redesign` only) | board home-tiles (docs/boards/home-tiles.html, A to C), self-signed: Devices up, Config in sync, Open incidents and Changes in the last 24 hours above Needs attention, each from a held value and linking to its page; a deviation from the landing's boards, which draw no tiles | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/landing.md |
| 2026-12-04 | Home's Recent changes in colour (the UX fork, branch `ux/redesign` only) | board recent-changes (docs/boards/recent-changes.html, A and B), self-signed: each outcome a coloured label by one rule (`receipts.level`), green only for a change landed as confirmed and verified, a rollback named by its state | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/landing.md |
| 2026-12-04 | Home's 24 h availability strip (the UX fork, branch `ux/redesign` only) | board availability-strip (docs/boards/availability-strip.html, A to C), self-signed: each device a row, each hour a cell, from the ring the reachability reader carries; amber is a missed probe, not "slow" | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/landing.md |
| 2026-12-04 | The first-run checklist (the UX fork, branch `ux/redesign` only) | board setup-checklist (docs/boards/setup-checklist.html, A to D), self-signed: four measured steps on Home while a network is not set up, gone once its devices are added and saved; Devices and Map, empty, link to their step | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/landing.md, devices.md, topology.md |
| 2026-12-04 | A device's page as a hub (the UX fork, branch `ux/redesign` only) | board device-header (docs/boards/device-header.html, A to D), self-signed: three health tiles on the Overview, the two everyday actions as buttons beside More, five tabs named for the job, Activity's two views, the command bar at the foot of every view | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/device.md, tab-overview.md, tab-history.md, tab-logs.md |
| 2026-12-04 | A device's operation over the page (the UX fork, branch `ux/redesign` only) | board device-op (docs/boards/device-op.html, A and B), self-signed: an operation's card drawn over the page, the tab left as it was behind it, closed by its Cancel or Close or by Escape; at phone width a sheet filling the window | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/device.md |
| 2026-12-04 | An incident's progress rail (the UX fork, branch `ux/redesign` only) | board incident-rail (docs/boards/incident-rail.html, A to C), self-signed: the incident's lifecycle as one row under its title, before its action | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) |
| 2026-12-04 | Incidents as a queue beside the case (the UX fork, branch `ux/redesign` only) | board incident-queue (docs/boards/incident-queue.html, A to C), self-signed: the list on the left, the chosen case on the right from its own page, the address the list's with `case`; under 1100 px the list alone | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-04 | Incidents › Self-healing as one control panel (the UX fork, branch `ux/redesign` only) | board self-healing (docs/boards/self-healing.html, A to D), self-signed: tabs Overview, Fixes, Guards and Runs, each drawn by what already draws it; Settings' Self-healing tab opens Guards | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-04 | Monitoring › Overview, Mercury's own charts first (the UX fork, branch `ux/redesign` only) | board monitoring-overview (docs/boards/monitoring-overview.html, A to C), self-signed: one range for availability, top CPU, interface errors and traffic, each a held value with its age (a new fleet-charts reader asking Explore's Start-from questions; the reachability ring), the devices not monitored counted with Coverage linked | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-04 | Monitoring › Explore, the question as a sentence (the UX fork, branch `ux/redesign` only) | board monitoring-explore (docs/boards/monitoring-explore.html, A to C), self-signed: the metrics and logs builders under Monitoring's heading and tabs at their own addresses, the metrics builder led by "Show … for … over … by …", the builder's own choices, each slot opening its row | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-04 | Monitoring › Logs, each minute's lines and a repeat folded (the UX fork, branch `ux/redesign` only) | board monitoring-logs (docs/boards/monitoring-logs.html, A to C), self-signed: the live tail under Monitoring's heading and tabs, Logs current, a strip of the window's minutes by severity each opening its minute's lines, a repeat folded across the window | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-04 | Settings, one side menu (the UX fork, branch `ux/redesign` only) | board settings-menu (docs/boards/settings-menu.html, A to C), self-signed: one menu beside every Settings page, "This network" with its picker and pages, "Mercury" with the installation's, each page at its own address and marked, the scope bar and tab rows gone | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-05 | Settings, each integration a card that says whether it works (the UX fork, branch `ux/redesign` only) | board settings-integrations (docs/boards/settings-integrations.html, A to D), self-signed: each Integrations card one line, where its values come from, Connected, Failing with its reason, Not set up, Set or Not applicable from the integrations reader's last check (each network's own configuration probed once), and one button opening its switch and fields | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-05 | Settings, an inherited value with Override where it is drawn (the UX fork, branch `ux/redesign` only) | board settings-inherited (docs/boards/settings-inherited.html, A to D), self-signed: each value a network takes from Default "from Default · Override", Override opening the switch to its own at that value, the group's other choices links at the card's foot, the three-way row gone | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-05 | The Map, the map fills the page and everything floats over it (the UX fork, branch `ux/redesign` only) | board map-canvas (docs/boards/map-canvas.html, A to D), self-signed: the map under the top bar edge to edge, a floating toolbar (Protocols, Path…, What-if…, View, ?), the zoom at the bottom left, a minimap, Needs attention as a drawer that closes | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-05 | Activity, a bar per day over the last 14 days (the UX fork, branch `ux/redesign` only) | board activity-days (docs/boards/activity-days.html, A to D), self-signed: a bar per day in the viewer's zone, the part that went wrong red at its foot, each bar opening the list at its day; the counts held by a new reader | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-05 | DHCP › Subnets, a line per subnet with how full it is (the UX fork, branch `ux/redesign` only) | board dhcp-bars (docs/boards/dhcp-bars.html, A to D), self-signed: a line per subnet with a bar of its pool in use and the count, red only when full, opening to its panel (pools, gateway, DNS, lease times); the holder said once | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-05 | Run commands, the answers as a grid (the UX fork, branch `ux/redesign` only) | board run-grid (docs/boards/run-grid.html, A to D), self-signed: devices down and commands across, a row per answer pattern, each cell its answer's letter opening to the answer; neutral until a person chooses a reference, then the differing cells marked | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-06 | Restore or keep: Restore intent and Keep device side by side wherever a device departs from intent (RESTORE_OR_KEEP_DESIGN item 4; C4375, C4463, on main) | board restore-or-keep (docs/boards/restore-or-keep.html, A to I), self-signed and amended to Restore's device measurements: E's replace `list force` on the device's default file system, the rollback file copied on the device, the file fetched by the device from Mercury, a new session's read and host key, the no-archive check; F kept for a platform without configure replace, none in the lab (C4468); G's times measured | The operator, 2026-11-29: "Make an exception for the restore" (CLAUDE.md's merge-only exception); Restore's device measurements, C4463 |
| 2026-12-05 | The top bar's one search for devices, pages and commands (C4462, on main) | board top-search (docs/boards/top-search.html, A to E), self-signed: the device box becomes the search, its answers in groups under it, the first marked as Enter's, ↑ ↓ to choose; a command opens where it is done; "show …" offered to Run commands; nothing found said, Enter still opening a device by name | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-05: "work on closing out those findings" |
| 2026-12-05 | Home's 24 h strip draws only the devices with a missed or down hour (C4456, on main) | board availability-strip amended (docs/STANDING_APPROVAL_LOG.md, 2026-12-05), self-signed: a row only for a device with a missed or down hour, at most twelve, the worst first; the rest counted in one line; a quiet network one line naming its devices and Devices | C4456: on the host's Home at 1280 by 900 the first Needs attention row sat at 849 px, below the first screen; the operator, 2026-12-05: "work on closing out those findings" |
| 2026-12-05 | Run commands, the pick in three steps, opened from Devices; the logging path on System health (C4461, on main) | board run-pick (docs/boards/run-pick.html, A to D), self-signed: three numbered steps in a row, saved sets as cards that fill the commands; Devices' Actions opening it with the ticked devices; Test the logging path as a card on Settings › System health; the phone stacked | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-05: "work on closing out those findings" |
| 2026-12-05 | Configuration, the shared settings as a stack (the UX fork, branch `ux/redesign` only) | board configuration-stack (docs/boards/configuration-stack.html, A to C), self-signed: a band per rank in merge order, each layer in its band, a rank with none saying so, the device last and winning; a value's reach opening to who gets it and who overrides it | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452); 2026-12-04: "continue with 9b" |
| 2026-12-04 | A section's values edited through the changes tray (the UX fork, branch `ux/redesign` only) | board device-config E (docs/boards/device-config.html), self-signed: each plain value of a section a field, the edits collected in the tray at the tab's foot, Preview and deploy drawing the plan an interface change draws, one intent change holding them all, then its deploy | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) |
| 2026-12-04 | An interface's admin state as one switch (the UX fork, branch `ux/redesign` only) | board device-config D (docs/boards/device-config.html), self-signed: the Interfaces card's Admin column, Up and Shut, the declared side pressed, the other previewing the plan Shut or No shut previewed | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) |
| 2026-12-04 | A device's intent as sections (the UX fork, branch `ux/redesign` only) | board device-config (docs/boards/device-config.html, A to C), self-signed: the Configuration tab's committed intent as a list of its sections beside the chosen one's table, YAML one press away; read only | The operator, 2026-12-03, on the interface proposal: "Approve all, but implement as a fork" (C4452) | docs/fidelity/tab-intent.md |
| 2026-12-06 | An incident's card: a configuration the refused command needs, offered in place (C4470, on main) | board prerequisite-offer (docs/boards/prerequisite-offer.html, A to D), self-signed: Configure it… and Cancel as the card's one action, THE plan's card (intent change, then deploy) approved once; deviation: the offer takes Open <device>'s place | The operator, 2026-12-06: "If a command is blocked by configurations such as archive, the process should prompt the user letting them know and give them the option to configure it or cancel the command. If approved, the configuration should be done automatically." | docs/fidelity/incident.md |
| 2026-12-06 | Monitoring › Profile: Recommended configurations, one press to add one to the devices missing it and deploy it (C4471, on main) | board recommended-configs (docs/boards/recommended-configs.html, A to E), self-signed: the archive's row counted from Coverage's reading, Add to the N missing it… drawing THE plan (each device's offer, five devices a plan) approved once; deviation: the plan card's lines unchanged | The operator, 2026-12-06: "The coverage profile should include recommended configurations like archive, syslog, etc, and give users a 1 button click option to add them to intent and deploy." | docs/fidelity/recommended-configs.md |
| 2026-12-06 | Monitoring › Profile: a profile section's Deploy to the N missing it…, opening Coverage's combined deploy with them (C4471, slice 2) | board recommended-configs-2 (docs/boards/recommended-configs-2.html, A to C), self-signed: the row's press, the combined deploy unchanged, declined and not-rendered devices left out and named; a section the profile lacks not drawn (no case: measured) | The operator, 2026-12-06: "The coverage profile should include recommended configurations like archive, syslog, etc, and give users a 1 button click option to add them to intent and deploy." | not built yet |
| 2026-12-08 | Home's 24 h strip draws a drop every device shares as one "Shared path" row, not each device's (C4503) | board availability-strip amended (docs/STANDING_APPROVAL_LOG.md, 2026-12-08), self-signed: a Shared path row above the devices in their form, only when an hour had a probe no device answered; those probes left out of each device's hours and said on its hover | The operator, 2026-12-08: "This chart looks really alarming, but the devices only missed 1 or 2 probes, is that actually a reason for concern?" | docs/fidelity/landing.md |
| 2026-12-08 | History draws Withdraw… under an acknowledgement in force; a withdrawal is its own row and the row comes back on Needs attention (C2971) | board D amended (docs/STANDING_APPROVAL_LOG.md, 2026-12-08, "History: Withdraw an acknowledgement"), self-signed: a reason field and Withdraw the acknowledgement, answered in place; the acknowledgement marked withdrawn, both records kept | The operator, 2026-11-10: "don't acknowledge r7's rows. They're not stale" | docs/fidelity/history.md, docs/fidelity/tab-history.md |
| 2026-12-11 | Credentials › Profiles: Test on a profile's row, its run's card in the tab's place (C2664) | no drawing (the Profiles board of 2026-10-10 amended, docs/STANDING_APPROVAL_LOG.md, 2026-12-11), self-signed: Test beside Edit… on a row the resolver reads, busy on itself; a card saying which device and network it signed in to and as whom, or why not, with Close | The design's 16b, "the profile passes its Test" (C2664) | none (the Profiles tab is UNCHECKED) |
| 2026-12-19 | The top bar's search, its Endpoints group (C1783) | board top-search revised (docs/boards/top-search.html, F), self-signed: a host found by hostname, IPv4 or IPv6 address or MAC, after Devices, its answer the port it is on, the VLAN and when it was last seen, opening that interface; the placeholder "Search devices, endpoints, pages and commands" | The operator's ruling of 2026-10-26: endpoint search goes in the global search bar, not a Devices board |
| 2026-12-19 | The intent editor's warning for a dropped management-path line (C1430) | deviation from board H, self-signed: above the checks, each line the edit drops that Mercury may reach the device by, why, and the tick the commit waits for | The operator's finding of 2026-10-20: a hand edit deleted a switch's route to the manager and nothing said so |
| 2026-12-19 | SDN › Flows, a kept snapshot's two presses (C4400) | deviation from board lab9-sdn I, self-signed: each kept snapshot whose seal holds carries Analyse and With the trace tool on its row, its estimate on the hover; the answer is drawn in the region's cards, naming the snapshot it is about | An analysis of a kept, planted snapshot could be made by no control |
| 2026-12-19 | Self-healing › Fixes, the command shapes waiting on an admin (C3777) | board fixes-list revised (docs/boards/fixes-list.html, screen 1b), self-signed: above the list while any waits, each shape's row as the incident card draws it with Approve the shape, other networks counted with a link | The operator's C3763 asked for one place listing every network's waiting shapes |
| 2026-12-19 | SDN › Switches, a batch while it configures (C2908) | deviation from its boards, self-signed: the waiting card draws each switch's result row as it lands, how many are done and which are left; a job that stopped part-way keeps the rows and says so | The Enterprise-scale rule, and a part-configured batch that read "Nothing was configured" |
| 2026-12-19 | The top bar's search, where an endpoint was before, and History's "Endpoints seen and moved" (C1793) | board top-search revised (docs/boards/top-search.html, G), self-signed: a host named whole also answers with the places it held earlier, opening its moves on History, whose new kind the Timeline leaves out until asked | The operator's decision of 2026-10-26: one item with C1783, the search reads the history |
| 2026-12-19 | Settings › Installation › Connections, the Outside services card (C2512) | board F3's card, no new element, self-signed: one switch, Ask GitHub, with Save and who set it and when; off, Update, About and What was checked say so with a link to it | An air-gapped network needs one switch for every call that leaves it |
| 2026-12-19 | A device's NetBox tab, Set management… (C2617) | deviation from the NetBox page's boards, self-signed: a Management select beside Set status…, its preview and confirm in the same job card | It was typed as JSON in NetBox's own page |
| 2026-12-19 | Settings › Installation › Access and identity, the Approval rights card (C3776) | deviation from board F4, self-signed: one row per right, who holds it, Remove, and Give the right | Who may approve automation had no screen |
| 2026-12-19 | The Update page, Return to the release before (C2523) | no drawing, self-signed: a card under the update's, its preview in place, one confirm, followed on the update's own stepper | The operator's "offers rollback" of 2026-11-05 |
| 2026-12-19 | SDN › Responses, the Declared hosts card, and the reason asked on a preview (C2010, C2019, C2262) | no drawing, self-signed: a card in the Mode card's form between Mode and The loop, one table and two folded forms; on a response against a host never targeted, a warning and Why answer it anyway above Send | The AUTO gate's item 1 and the addendum's approved scanner |
| 2026-12-19 | SDN › Responses, the Mode card: the dry run, and Rules AUTO may answer (C2012, C2013) | no drawing, self-signed: in the Mode card, a folded form each for a dry run and an approval, and one table, a row per rule, its approval beside what the dry run measured | The AUTO gate's items 3 and 4; self-healing's Dry run by the same name |
| 2026-12-19 | An incident's Fixed card: what opened near the fix, and the save card's hold (C3107) | no drawing, self-signed: one line under the proof (watched until a time, nothing new, or a linked list of the new problems on the fix's device or a neighbour), and one sentence on the save card while one of them is open | docs/fidelity/incident.md |
| 2026-12-19 | Keep it types nothing (C2871): its three links open Keep device, and a saved config the device has left is saved first | no drawing, self-signed: links and words changed on the drift card, the drift row and a security proposal; Keep device's refusal offers Save running config…, whose result offers Keep device… | docs/fidelity/restore-or-keep.md |
| 2026-12-19 | SDN › Responses: what each rule did in the last 90 days, kept with its approval for AUTO (C2015) | no drawing, self-signed: one folded list and one sentence on the Mode card | docs/fidelity/sdn.md |
| 2026-12-19 | Add device's out-of-band review, Plan its address (C1634) | deviation from board B of docs/boards/oob-onboarding.html, self-signed: one part under the refusal, two fields and Plan this address…, then the NetBox job's card in place, and Review again | A Planned record with no address sent the person to NetBox's own page |
| 2026-12-19 | NetBox, Plan a device… (C2527) | no drawing, self-signed: one button on each network's row, its form in the job card, then the job's own preview, confirm and result | A device on a platform with no driver entered NetBox only through NetBox's own page |
| 2026-12-19 | Devices, the switches a controller reports that are not devices here (C1989) | no drawing, self-signed: one folded line under the list, opening to a table, and the empty list's sentence | Devices said a network had nothing while its controller reported its switches |
| 2026-12-19 | Add device, Planned in NetBox: the devices NetBox holds as Planned, one press filling the form (C2562) | no drawing (NP1 of docs/NETBOX_PLANNING.md section 7 is the whole first view; this is its list without selecting several), self-signed: one table above the form, the other sites folded, a search past five | Add device asked for a name, an address, a MAC and an interface NetBox held already |
| 2026-12-20 | SDN › Controllers, Host clock: how far a controller host's clock is from Mercury's (C2982) | no drawing, self-signed: one line in the card's own list, both times shown only while they differ; one Needs attention row from 5 s | A controller whose clock was years off said nothing in Mercury |
| 2026-12-20 | C1953: AI cost safety | AI4, `AiSpendHistory.dc.html`, built, deviation: a fold above the AI calls rather than a page led by spend, and a background feature's estimate beside its cost left in the spend panel | History › AI calls, What it cost, by feature, by who asked and by day; 7 or 30 days, this network or every one | 2026-12-20, "C1953, the AI spend history" |
| 2026-12-20 | C1953: AI cost safety | AI5, `SettingsAiFirst.dc.html`, built, deviation: the steps lead the AI (hosted) card rather than replace the tab, Test follows Allow, the button stays Allow | Settings › AI while hosted AI is off: four steps, each held again by the server | 2026-12-20, "C1953, the first-install steps" |
| 2026-12-20 | C1953: AI cost safety | AI3, `SettingsAi.dc.html`, built, deviation: the pressed features' switches are one card with its Save, and Ask in words is one switch where the board draws Metrics and Logs apart | Settings › AI, Features a person presses: seven switches, held by the gateway | 2026-12-20, "C1953, a switch for each feature a person presses" |
| 2026-12-20 | SDN › Apps, Hosts found (C2973, the text board host-discovery) | built, four deviations: a name from the DHCP lease first, no Read again and no Open the switch in NetBox, the networks it is on, a router's shared gateway address left out | End hosts were typed into NetBox by hand, seven steps a host | 2026-12-20, "C2973 built, 1" to "4" |
| 2026-12-20 | Board H, H8: a can't-fix's AI analysis (C2487) | D, deviation: Was this right? built, Analyse again… left out for Start AI troubleshooting | Needs attention, a can't-fix row; the incident's page | 2026-12-20, "C2487: no Analyse again…" |
| 2026-12-20 | AI troubleshooting, the AI's note with no steps (C3773) | no drawing, self-signed: one line in the AI's answer, A better way, in the AI's words | The note was kept and drawn nowhere | this row |
| 2026-12-20 | Credentials › Profiles, Accounts on the devices (C3861) | no drawing, self-signed: a card by account, how many devices hold it, which do not, and where a device differs from its intent | Which devices hold an account could be read only one configuration at a time | 2026-12-20, "C3861: Accounts on the devices." |
| 2026-12-20 | A run over many devices: each row drawn as its stages (C3163) | boards SaveProgress and StepperPhone, deviation: the stages across, and each step under Every step, closed | A deploy's eight steps and a rotation's nine did not fit a row, and a person asks how far it is, not which step | 2026-12-20, "C3163's rest" |
| 2026-12-20 | A shared settings change, after its run: Plan a deploy for the ones not reached…, Plan the undo…, Open the record (C2283) | board FC's FC5, deviation: the words say what each does, and the undo is offered on a paused and a finished run too | A stop left devices holding approved intent nobody had sent, with nothing to press | 2026-12-20, "Board FC's FC5, the three controls after a run" |
| 2026-12-20 | Fixes › a fix, How it runs (C3849) | deviation from board fix-bpdu-guard, self-signed: one line saying which networks may run the fix, and Share with every network or Stop sharing beside it | A fix verified at one site had to be saved again at every other | 2026-12-20, "C3849: a fix's How it runs shares it with every network." |
| 2026-12-20 | SDN › Policies, Committed policies (C1913) | no drawing, self-signed: Withdraw… on each policy, Not in force and Put back… on one its switch lost part of | A policy could be ended only flow by flow, and one a restart wiped not at all | 2026-12-20, "C1913: Withdraw… and Put back…" |
| 2026-12-19 | Settings › Installation › Access and identity, Refuse changes from other pages (C2522) | deviation from board F4 (read-only), self-signed: one button that only raises the check, refused where it would shut its own presser out | The check could be turned on only by editing a file on the host |
| 2026-12-19 | SDN › Responses: What each switch shows (C1995) | no drawing, self-signed: one card between The loop and Detection rules, a table of switches with their busiest ports folded, and Download JSON | Which switches hide a port scan from the rules could be read only with a script on the host |
| 2026-12-19 | Topology: the controller and Mercury's own host in Weak points and What-if (C2027) | no drawing, self-signed: one more weak point entry and SPOF tag, two choices under Control in Take out, and the panel's words for them | The controller and Mercury's host were single points nobody was shown |
| 2026-12-20 | Credentials › Profiles: Read-only account's new password waiting, Carry it to the devices… and Drop the new password (C3427) | no drawing, self-signed; deviation: Carry's confirm in the card's place under the coverage, not a modal, as the card's Add and rollout do | A replaced read-only password reached no device that held the account, so the AI's reads of them failed to sign in |
| 2026-12-20 | Device page: an onboarding Verify's kept card, opened from History (C3177) | no drawing, self-signed: board DevCaptureResult's result-card frame holding board M's Verify result words, no What next | A device's onboarding result lived only on the pending page it leaves, so History could not open it again |
| 2026-12-20 | Topology: boards D and F's four regions built after them (C3033) | drawn: docs/boards/topology-additions.html, artboards H to L (From as a choice, an answer followed to an address and its notice, the routed map not drawn when Prometheus is not read, the "Not scraped (N)" group, phone width) | Topology's fidelity record described an older build in four regions, compared with no board |
| 2026-12-20 | SDN › Apps: an app's stored /health, and Needs attention's row on an app failing it (C2766) | no drawing, self-signed: artboard A's /health column with its read's time on hover; the row in the SDN controllers source's shape | Nothing read an app's /health outside a deploy, so an app that stopped serving its switches was said nowhere |
| 2026-12-21 | Devices, OpenFlow switches read through a controller only (C1989, part 3) | no drawing, self-signed: a second folded line under the list, the rows in Devices' own columns with Flows and Responses in place of Show commands, and the empty list's sentence | An OpenFlow switch Mercury cannot sign in to was absent from Devices, though Mercury reads it through its controller |
| 2026-12-21 | Settings › Installation › Connections, Credentials: expiry and age (C1496) | no drawing, self-signed: one wide card at Connections' foot, beside Record stores, a group per state in the reader's order, the ones to act on open | A credential reached a person only as a Needs attention row once it warned, so nobody could see the whole set |
| 2026-12-21 | C1843: AI cost safety, who sees amounts (C1953 part 3) | AI1, AI2 and AI3, `AiChip.dc.html`, `AiSpendPanel.dc.html`, `SettingsAi.dc.html`: the chip's case 7 and the panel's line as drawn; deviation: the choice set on the network's Settings card and named on Settings › AI with a link, and every other amount "(amount hidden)" | Who sees what a network's AI costs | Every viewer saw every amount, whatever decision 6 chose |
| 2026-12-24 | Templates, a revoked row says when (C1061) | deviation from the Templates board, self-signed: the revoke time beside who revoked it, as the approved row draws its approval time | The approval record keeps `revoked_at`; a revoked row that never says when cannot be read against a deploy |
| 2026-12-24 | The top bar's search, its Settings and Incidents groups (C3589) | board top-search revised (docs/boards/top-search.html, H), self-signed: after Pages, a setting by its words opening the card it is set on, and an incident by title, device or id, the open ones first, opening its page; incidents that cannot all be read said | C3589: the one search found devices, commands and pages, never a setting's card or an incident |
| 2026-12-28 | History › AI calls, what the answers lacked (C1780) | board ai-context-gaps (docs/boards/ai-context-gaps.html, A to C), self-signed: a second closed fold under What it cost, each need kind asked, found and not found, the refused, and the newest five rounds opening their calls | C1780: the needs round was recorded on every answer that used it, and nothing counted what the answers lacked |
| 2026-12-30 | Recently cleared, a screen of its own, linked under Needs attention on Home and System health (C1319, C2703) | board recently-cleared (docs/boards/recently-cleared.html, A to D), self-signed: the range's counts by how each row cleared, the filters, the groups collapsed, Open at a moment with each row's level then ("Not known" where the record cannot know it), the record's own states, and the phone | C1319: the record kept every cleared row and no screen drew it; C2703: what was red at a moment could not be answered |
| 2026-12-31 | Monitoring › Heartbeat, the Heartbeat windows page as a tab (C1528) | board heartbeat-tab (docs/boards/heartbeat-tab.html, A to C), self-signed: the tab after Coverage, the sidebar's Monitoring lit, the page's content as built, the phone's tabs scrolling sideways, and the failing check's row opening the same tab | C1528: the page was reached only from a failing check's row, so a person re-measuring after an onboarding could not find it |
| 2026-12-31 | Settings › AI, the AI troubleshooting card's "AI device reads sign in as" (C3688) | no drawing: confirmed as drawn, self-signed: a choice among the card's fields in its own template, the read-only choice offered only while every device holds that account and its probe passed, the note naming why not | C3661 added the field with no board; a board would draw what the generic card already draws |
| 2026-12-31 | A device › Accept new host key…, the re-key card (C942) | board rekey (docs/boards/rekey.html, A to E), self-signed: the two keys lead, the steps all in Mercury, what will not happen, the checks one level down, the reason and the confirm bound to the plan; the result; a failing check's card; the phone; the Needs attention row and the Actions menu that open it | C906 built the card with no board, so its fidelity record had nothing to compare with |
| 2026-12-31 | Credentials › Profiles › Read-only account on the devices, compared from shots (C3533) | deviation, self-signed: board R (provisional since 2026-11-13) moved into docs/boards/read-account.html and shot beside the card; the coverage bar wraps to three lines in the settings column, and Add's picker is drawn in the op card's labelled parts | C3533: board R was compared only from the templates, with no shots |
| 2026-12-31 | Settings and Incidents › Self-healing › Guards, the kill switch first and the mode said once (C4571) | board H's artboard A revised (docs/boards/heal-to-intent.html), self-signed: the kill switch a danger card above the columns, "Now:" only when the chip warns, the fingerprint in History of this policy, fix kinds by their short names | C4571: the GUI review's proposal 14, SH4 to SH6; SH7 waits on the operator |
| 2026-12-31 | A device › Configuration › Edit, the intent editor's Jump to and Find (C1428, C1064) | board intent-jump (docs/boards/intent-jump.html, A to C), self-signed: Jump to's places from the text as it stands, the chosen line at the top of the text and selected, Find's "n of m, line l" and "Not in the document", the phone | C1428 and C1064: finding an interface or routing's OSPF in a long document meant scrolling it |
| 2026-12-31 | A device › More › Declare a planned restart… (C1361) | board planned-restart (docs/boards/planned-restart.html, A to E), self-signed: the menu row, the card (length, reason, new host keys, the far ends covered), the declared answer with End the window now, a refusal in the record's words, the phone | C1361: a restart Mercury does not make (a power cycle, a console reload, a rebuild) could be declared only through the host's script or the API |
| 2026-12-31 | A device › More, grouped by question (C3717) | board device-more (docs/boards/device-more.html, A to C), self-signed: the five groups and their headings, Retire at the foot, when to use each on hover, a held device, the phone | C3717: the operator's Part C review, nothing said which of Capture, Persist and Check drift to use when |
| 2027-01-01 | One "How does this work?" per card (C4738) | board how-per-card (docs/boards/how-per-card.html, A to E), self-signed on the operator's answer ("One per card"): the link beside each button goes, each card's header keeps one naming its operations, the side panel listing them, rows' one in their section head, a menu's at its foot, the phone | C4738: the operator's walk, screens crowded by a link beside almost every button |
| 2027-01-01 | The Devices list and Monitoring › Coverage past 50 devices (C450) | board devices-at-scale (docs/boards/devices-at-scale.html, A to D), self-signed: past 50 rows a fold per outcome in the sentence's (or Coverage's summary's) order, each heading its count, the groups to look at open while they stay within 50 and the rest closed, one box ticking every row shown (in Devices' bar, above Coverage's groups); under 50 unchanged | C450: at 900 devices both screens drew every device expanded (CLAUDE.md, "Built for large fleets") |

**Count:** 343 rows: 78 drawn, 29 revised, 27 no drawing, 209 deviation (2026-11-27: board fix-choice drawn, and its two deviations from boards saved-plans S and fix-bpdu-guard, C4301 to C4304, rows added the turn they were logged and, as the rows since 2026-11-15, not yet counted here; 2026-11-15: Gate 2's board G2 revised (part 3) and G2b drawn, the card's one build deviation and the rows' "AI investigating", no drawing, C3769; board G2 itself, its build deviations and board saved-plans S, logged 2026-11-15 by other builds, are not yet counted here; 2026-11-12: Needs attention's Run the check again on an item's Details line, one deviation from the Landing board, C3240; board recurring-fixes v2 (AI troubleshooting, a section of the incident's page, with the hand-over's own page) signed as drawn, text only, built with no AI call, its eight build deviations, and one from board AI3 for its settings card, C3193; board incident-page B (one incident's own page, its first slice) signed as drawn, text only, its nine build deviations, and one each on History's heal row and Needs attention's heal item, Open the incident; a heal's row in Recent changes, by Mercury's self-healing, one deviation from the Landing board; 2026-11-11: board incident-page E2a (Display names) signed as drawn, text only, its nine build deviations, and the one deviation on every screen that draws a person, by display name; the Actions menu's Declare a fault drill… and its card, drawn as text, C3142; recorded closes, the Update page's Decline this step… and a scheduled job's acknowledgement until its next scheduled run, no drawing, the operator's words; 2026-11-10: C2838's Re-subscribe… on a lost telemetry stream's Needs attention row, one deviation from the Landing board, C2838 1; boards recurring-fixes (the fix-it path, C2838) and host-discovery (Hosts found, C2973) signed as drawn, text only, each with its six decisions logged; board lab9-sdn H's eighth build deviation, nmas-sdn-cases' misses in the failure log, C2954; board lab9-sdn I revised for C2913 and C2956 (Edit… and Remove… on a planted row, Changes to the sheet, the "planted after this analysis" mark) and built, its three build deviations; board lab9-sdn H's seventh build deviation, the failure log's three new sources, C2943, C2945 and C2946; board lab9-sdn I's trace-tool alternative built, its four deviations, Lab 9 B4; board lab9-sdn H signed as drawn and built, its six build deviations, Lab 9 B5; board lab9-sdn F signed as drawn and built, its eight build deviations, Lab 9 B3; board authoring-from-words revised, G new and built, C2905 W 1; board lab9-sdn E signed as drawn and built, its seven build deviations, Lab 9 B2; board lab9-sdn B's DHCP card built, its three deviations, C2904 B 1 to 3; board lab9-sdn I built, seven deviations, Lab 9 B1; board lab9-sdn A built, its nine build deviations, C2902; board authoring-from-words revised, I-2 W 2, its F built, and its build's one deviation, I-2 W 3; boards lab9-sdn B (DHCP) and I signed as drawn; board lab9-sdn A revised, the templates card and the export's hash, Obj 2; C2773's download, a deviation from board H; 2026-11-09: boards app-publish and authoring-from-words drawn, counted here a day late; 2026-11-08: boards code-repository and nsot-export drawn, decision 8's registry read side and export writer, and their five build deviations; 2026-11-05: H16's second part's three deviations; board D (Lab 9) drawn, the SDN trace; H16's Diagnose… card, added the turn it was logged; 2026-11-03: C2313's large-packet row and its control; board TI, no drawing (a process design); board TZ drawn, C2314; 2026-11-02 and 03: C2278's and C2279's build deviations, P7 stage 1's first part, P7's Assistant at laptop width, C2316's quiet period and C2336's Check drift now, added the turn they were logged; 2026-11-02: FC's three build deviations, (f1) to (f3), added a turn late, and S-HR's build; H's head, one id, C2292; board FC, approved with changes by the operator; the withheld row's disposition, C2295; H's committed result, C2288; 2026-11-01: H-S, S-HR, NA-R and PS drawn, P7 approved, H-S's build and the Actions menu's Re-key… deviations, P1's three for C2176, C2198 and C2271, H-S's fifth state, C2287, and the Actions menu's Verify again…, C2280). The six rows for C2158's Profiles column and board CR's five deviations were added a commit late (2026-10-29 ~11:1x UTC; logged ~07:5x to 10:1x), so the same-turn rule slipped for them. The six C2009, C2001 and C2018 rows were added late (2026-10-28 ~09:4x UTC, found by the C2003 agent; logged at ~01:00 to 05:00 UTC, so the same-turn rule slipped for them); the log's seventh line of the night, C2018's 60 s confirm window, is a decision inside the plan and draws nothing, so it is not a board row. Every row comes from
docs/STANDING_APPROVAL_LOG.md; the other sources supplied only these: the canvas indexes gave
the S1 to S7 numbers against the SDN files, AI3b's label for `SettingsAiOn.dc.html`, the files
for Topology board D (`TopoPathTrace.dc.html`), DHCP board C (`DhcpSubnets.dc.html`) and
`C342Drift.dc.html`, and the canvas page names; docs/boards/console-ztp.html gave the letters A
to E for its one log row; tests/signed_off_screens.py gave LogsTail's version (v110). For the
deviation rows the log names the board by letter or number; the canvas index gave its file
(`AskLibrary`, `AskMetric`, `AskLogs`, `InstallTabs`, `InstallCards`, `SettingsNetwork`,
`FleetSelect`, `OnboardList`, `DevRevertRetry`; the log names the rest), and the log line about
the operator's confirmation of C1273 joins its deviation's row.

## 20. Planned work, alerts and notifications: one design (the operator, 2026-11-01)

The operator's overnight brief of 2026-11-01, item 4: the signals that a problem exists, how
they reach Needs attention, and how a planned operation's own effects stop reading as faults,
designed once. **Industry need:** an operator who reloads a router expects the tool to know
what that reload will do and to stay quiet about exactly that, and loud about anything else;
tools that alert on every symptom of planned work (a link down, a peer lost, a probe failing)
train people to ignore alerts. Maintenance windows in commercial monitoring suppress by device
and time only; Mercury knows the operation's predicted blast radius, so it can hold exactly
what was predicted, for exactly as long as it should take, and raise everything else.
**Order:** the audit (20.1, done), then the attribution rule (20.2) and the planned state
(20.3), proven by the B2 replay (20.4); then one row per cause (20.5); the Needs attention
redesign (20.6, board first); notifications (20.7, board first, after 20.2). Nothing of 20.2
onward is built yet.

### 20.1 The audit (read-only, 2026-11-01 ~10:0x UTC, over HEAD 6749c68a)

Every source that can signal a problem, and what it does now (`modules/attention.py`; the
lines are the audit's, in the working tree of that morning):

| Source | Reaches Needs attention | Severity | One row per | Clears | Consults a window, hold or effects |
|---|---|---|---|---|---|
| Grafana alerts (`grafana_source`) | yes: incident, series, rule, stalled, heartbeat floor; **pending never** | danger when a member is a firing condition, else unknown; rule nodata warning | onset group (360 s); a series per series | resolves (incident); resolves or acknowledged (series) | **per device:** its own planned window plus the settle margin (`_planned_alert_hold`), and a drained device |
| SDN detections (`detect.firing`) | **no**: Monitoring › Alerts only | — | — | — | no |
| SDN responses, mitigation, controllers, loop | yes | danger when escalated or high | per incident, response, network | applied, dismissed, re-read | no |
| Reachability | yes, **one row for all devices** | danger | — | resolves | **own device only** (`_planned_down`) |
| Adjacencies (Prometheus; RIP by its reader) | yes | link danger; unmeasured, error unknown | per link | resolves | **no**: two reads (`PERSIST_READS`) |
| Adjacency log | yes | warning | per adjacency | resolves, acknowledge, or 24 h | the logging device's own window or a receipt within 600 s; **not the peer's** |
| Drift | yes | drifted danger; failed, never, unreachable unknown | per device | resolves | no |
| Job health and reader liveness | yes | by state; an unmapped state danger | per job | resolves | a rotation row skips a held device |
| SSH host keys | yes | danger | per address | resolves | upstream: a window declaring new keys keeps them |
| Baseline | yes | warning | per network | resolves | no |
| AI spend and caps | yes | danger at 80% or reached, warning at 50% | per cap, feature, call | resolves or time | no |
| Scheduled rotation | yes | danger | per halting run | resolves | no |
| Deploy receipts | yes | failed danger when anything was sent | per device's latest receipt | resolves; read-back acknowledged | a pending receipt while held; **declared effects: no** (verify only) |
| Restarts | yes | danger with a crash file, else warning | per restart | acknowledge or 7 days | **yes**: planned windows |
| Interrupted operations | yes | warning | per operation | acknowledge | the holds left behind |
| Reloads not verified (C2240, built 2026-11-01) | yes | warning | per device | a later record | — |

The operator's five known gaps, tested against the code: (1) "firing Grafana alerts raise no
row while an SDN response does": **refuted as written**: a firing alert is a danger row unless
held; what is true is that an SDN **detection** raises none, only its response. (2) "heartbeat
and telemetry arrive as no_data": **refuted** in current code by C2174 (Alerting NoData is a
condition when the rule says so; both generators set it); two states still read `no_data`
(C2252). (3) "the Firing tab count is stale": **confirmed** (C2251). (4) "predicted side effects
raised as CRITICAL": **confirmed** (C2249: the window covers the reloaded device only). (5) "s5
raised twice": **confirmed** (C2250). Also found: the device page and Monitoring count firing
differently (C2252).

The model to reuse is the device page's: `restarts.holding(host, list, now,
margin=SETTLE_SECONDS)` (1,140 s) and its words "X is restarting as planned (until T, by Y)",
already copied in `_planned_alert_hold` and `_planned_down`.

### 20.2 The attribution rule

Every source asks one question before it raises: **is this explained by an operation in
progress, or one that just finished?** One function will answer it (proposed:
`attribution.explains(signal, now)`, not yet written), returning the operation, what it
predicted, and "expected back by", or nothing.

1. **An operation declares its scope when it declares its window**, recorded on the window:
   the device; the devices its preview predicted unreachable (Reload's `blast_radius`; Deploy's
   cut path, C2243's `reach_lost`); the adjacencies and sessions through it (from intent, as
   `expected_effects` computes them); a deploy's declared effects (the receipt already carries
   them). Expand, then contract: a window without the new fields still reads, as today.
2. **A signal inside that scope and inside the window plus the settle margin is explained:**
   off Needs attention, and shown on the operation's card as **Expected effects**, each with
   "expected back by <time>". Its alert and its evidence pack are kept as they are.
3. **Still raised, with the operation named:** a signal that outlasts its time is **"overdue
   after <operation>"**; one the operation did not predict is **"unexpected during
   <operation>"**. Neither is ever held.
4. **A drift or protocol check that fails inside a window runs again after it,** and only that
   second reading is raised.
5. **AI never suppresses anything.** A preview may add "expected (AI, unconfirmed)" effects for a
   person to read; afterwards an answer may say "probably caused by <operation>"; neither
   holds or clears a row.
6. **Known boot effects are declared per platform**, not learned: a C8000v's
   `%PKI-2-NON_AUTHORITATIVE_CLOCK` at boot is an expected effect of any restart.

Every source in 20.1 whose last column says no, or own device only, consults `explains`:
adjacencies, adjacency log (the peer too), reachability (predicted devices), Grafana (predicted
devices), drift (the re-run), deploy receipts (declared effects).

**Built 2026-11-01 (C2249; queue item b):** the function is `restarts.explained_by`; the
Reload records its preview's cut on its window (`expected.unreachable`); Grafana's hold,
reachability, adjacencies (a link with an end explained, a restarting device's unmeasured
protocols), the adjacency log (the peer's window, the peer named by its device) and drift (a
device not read inside a window) consult it, each saying what it held under What was checked.
Not yet (C2274): the operation's card listing its expected effects, the drift re-run after the
window, a deploy's declared window for its cut, deploy receipts' declared effects, and 20.3.

### 20.3 The planned state, everywhere

One state model for a device under a planned operation, shared with C2173's incident states:
**"Reloading · by <person> · step 4 of 6 · back by ~<time>"**, amber, linked to the operation, on
Devices, Topology, the device page and any row that names it; a device the operation predicted
unreachable reads **"Unreachable as expected · r8 reloading"**. Red only past the window. The
same model serves deploying, rotating, onboarding and draining.

**Built 2026-11-02, part 1 (C2274, board PS):** `modules/planned_state.py`, one read of a
network's holds and windows, drawn on the device page's header, Devices and Topology, amber and
linked, red past the window (and the settle time, for a predicted device). Part 2, the
operation's card (Expected effects, Unexpected during, Overdue), is next.

### 20.4 The acceptance test (built 2026-11-01: tests/test_attribution_b2.py)

A replay of 2026-10-30's B2 sources (the Reload of r8) through `needs_attention()`: the 11
items the operator counted become **1**, the heartbeat check's standing row. **Built:** B2's
shape on the suite's captured lab (r2 reloaded, s2 predicted unreachable, r1 the peer): the
nine rows the five sources raise become none inside the window; with no window all nine
return; with no prediction the predicted device's three; past the settle time they are raised
again. The standing row is another source's and is not driven. R5's baseline: a deploy that
cuts a device off earns none (C2270, built). R5's "no baseline"
becomes a follow-up on that deploy's card, not a row. **Proposed:** a deploy that cuts a device
off (C2243's `reach_lost`) earns no baseline (R5 earned baseline/20261030T000810Z with s1 cut
off): a baseline claims every device at its intent and working, and one it cannot reach is
neither measured nor working.

### 20.5 One row per cause, and the standing row

OSPF and OSPFv3 to the same neighbour are one row (one cause: the link); a silent device is one
row, its reachability, heartbeat and drift-unreachable folded into it (C2250). The
`nmas-heartbeat-check` row (never succeeded, s3's stale band, critical for 8 days and more,
C1791) is either fixed at its cause or acknowledged **with a reason**, the row coming back if
its state changes; its severity re-sized. The rule: **Needs attention holds only what a person
can act on.**

### 20.6 The Needs attention redesign (board first)

**Built 2026-11-02, part 1 (board NA-R):** a section per severity with its count, Critical
always open and the others as the viewer left them; each item one line (severity, title, age,
its first action), opened to What to do and then the Details; Acknowledged its own section; the
summary's counts and its one link to an operation's expected effects. **Part 2, built the
same day:** an alert's item loads Monitoring's kept Explain answer for its evidence pack when
opened (never a call by opening); Mercury's own findings say Why this happened from their
record, no AI. The sidebar badge still counts Unknown items (an unreadable source is never a
quiet gap; logged as a deviation).

A collapsible section per severity with its count ("Critical · 2"; Critical open by default,
the others remembered per viewer); each item ONE line (severity, title naming devices never
addresses, age, its primary action's button); expanded, **What to do** first (the action, its
button, "Clears when …"), then the details under a divider; an "Acknowledged · N" section; the
sidebar's badge counts unacknowledged Critical and Warning. A row backed by an alert or an
incident with a pack offers the same kept Explain answer as Monitoring, after What to do,
advisory, click-only behind its cost confirm; Mercury's own deterministic findings get a
code-written "Why this happened" instead. A grouped incident gets one Explain citing all its
alerts. Firing alerts: a badge on Monitoring and its Alerts tab (re-read live, C2251), and one
row per cause. Alert titles from the device label, never the instance's address.

### 20.7 Notifications out of the app (board first; built after 20.2)

Settings › Notifications: per person, several emails and phone numbers; **teams** (named groups
with their own emails, phones and webhooks); every method verified by a code before use, each
enabled on its own, with a test send. Channels: email (any SMTP relay), SMS through a provider
or email-to-SMS, push through self-hostable ntfy, Slack, Teams and generic webhooks (signed).
Routing by network, severity, kind and device group; quiet hours; on-call schedules later.
Escalation: unacknowledged after N minutes, the next method, person or team. A storm is one
message, with a resolve notice. Contact details encrypted and shown masked; a message carries no
secret (the egress mask), minimal detail and a link; each channel's delivery log in History; a
failure to notify is itself raised. All optional, off by default. **Acceptance:** the B2 replay
sends 0 notifications; an unplanned M1-like outage sends 1 grouped incident, 1 notification per
routed person or team, escalates if unacknowledged, and sends a resolve notice.

## 21. Live refresh keeps what a person is doing: one mechanism (the operator, 2026-11-01)

The operator's overnight brief of 2026-11-01, item 5 ("live refresh destroys view state",
recurring). **Industry need:** an operator watching a live screen while acting on it (a menu
open, a row expanded, a value half typed, a list scrolled) loses their place each time the
screen redraws, and stops trusting it. Dashboards solve this by merging updates into what is
shown and pausing while the person works; Mercury half-does it (below), once per page.

### 21.1 The audit (read-only, 2026-11-01 ~11:0x UTC)

About 75 self-updating regions, every one fed one way: an announcement (or a write's
`X-NMAS-Invalidates`) fires one `nmas:<key>` event on the page body (`relay`,
static/js/nmas_v2.js), and every region listing that key fetches itself again and **replaces
its whole markup** (outerHTML or innerHTML; no morph or keyed merge anywhere). The only timed
poll is a chart panel's 30 s refresh, which rebuilds its chart.

**What already protects every region** (nmas_v2.js, page-wide): the hold, which skips an
`nmas:` redraw while the region holds a text field being edited, a `[data-editing]` element, a
request in flight, an open `details[hx-get]` or a `[data-holds-live]` mark, and then shows
**"Paused while you work: newer data is waiting. Show it now"** (`holdWhileEditing`,
`holdReason`, `notePaused`, `releaseHeld`, `resumeHeld`); `data-keep`, which reopens the same
`<details>` after a swap; `hx-include`, which carries a form's values into the redraw; and view
state written into a region's own URL.

**The root causes:** (1) the only update is replacing the whole region; (2) announcements are
broadcast to every listener, and some regions list many keys (History's timeline 10, the
Actions menu 7, a running job card every step); (3) view state lives only in the DOM or in
Alpine (selects, checkboxes, scroll and Alpine components are never held); (4) the hold is
narrow (only `nmas:` events, not out-of-band swaps, not `fetch` posts); (5) reopening depends
on stable keys, and one list's are positional; (6) a person's own result is drawn inside a live
region whose GET cannot draw it again, so the write's own announcement wipes it; (7) an
unexpected error replaces a region with a bare notice that never updates again (C2267). The
regions with no protection for what a person does in them: C2268.

### 21.2 The one mechanism

1. **Keyed merge, not replacement.** A live region's redraw is merged by element key: rows,
   cards and entries carry a stable `data-key`, and the merge replaces only what changed, keeps
   a keyed element's open state, focus, scroll and typed values, and adds or removes rows by
   key. Built on the vendored htmx, as one function every region uses (no new library unless a
   licence is cleared, the operator's).
2. **View state kept by region id and key, outside the replaced markup:** open details (today's
   `data-keep`, extended), scroll inside the region, selects, checkboxes and Alpine components'
   open state.
3. **"N new, show" while a person interacts:** the hold extended to every redraw path
   (out-of-band swaps, `htmx.ajax` re-asks, non-`nmas:` events, `fetch` posts) and to selects,
   checkboxes, open menus and scroll away from the top; one wording, today's "Paused while you
   work".
4. **A person's own result outside the live region**, in a result slot the region's GET never
   redraws (C656's pattern, `_history_views_result.html`), so an announcement cannot wipe it.
5. **An error in one row never replaces the region:** a region's failed redraw keeps what it
   shows, says "Couldn't load: <why>" above it, and keeps its trigger (C2267); a store that
   cannot be read says so above the rows it last drew, never in place of them.

### 21.3 The guardrails

A contributor rule (a live region declares its keys and its view state); a CI check (every
template with an `nmas:` trigger has `data-key` on its rows and no result slot inside it); a
required browser test per live region (expand, type, scroll, wait two announcements, assert the
state kept and the new data arrived); and the board checklist. **In scope:** firing cards not
clearing until a refresh, the stale "Firing · N" count (C2251), C2003, C2217, C2267, C2268.
**Order:** 21.2's (5) and (4) first (correctness), then (1) to (3), region by region, the
busiest first (Actions menu, Monitoring › Alerts, History's timeline, SDN, DHCP). Built: (5)'s
error path, 2026-11-01 (C2267: an error answering a live redraw keeps the region, says
"Couldn't load" and keeps its listener); a store that cannot be read is still drawn in place of
its rows. Built 2026-11-02: the device page's Actions menu holds a redraw while open and the
AI spend panel's re-read is a live redraw the hold applies to (tests/test_live_refresh_holds.py);
History's Verify and Push answer outside the live header (test_live_refresh_history.py, (4));
DHCP's change cards hold a redraw as SDN's do (test_live_refresh_dhcp.py); Monitoring's Firing
count sent out of band with its list (C2251). Learned: holding is for what a redraw cannot draw
again (a card, a typed text, an open menu); a select or a ticked box is kept THROUGH the redraw
((2), as Devices and Coverage already do), never by holding it, since those regions must show
the new data. **Built 2026-11-08 (C2810; the operator's rule of that day, "Live refresh never
interrupts the person", the charter's "Human-facing means human-readable" rule 6):** (1) the
keyed merge, Mercury's own (`mergeInto` in static/js/nmas_v2.js, an htmx swap extension every
live redraw of every region goes through; no library). Each element a region drew is remembered
with the server's copy of it, and a live answer is compared with that copy: what the server left
alone is left exactly as the page has it, so (2) follows for every region at once (open
disclosures, focus, typed text, selects and boxes, Alpine state, inner scroll, a body a person
loaded into a row, Load more's rows); rows are matched by `id`, `data-key` or `data-keep`, and
the lists without one carry a `data-key` now. (3) as "N new, show them": a new keyed row that
would land above the window is drawn hidden and counted in one control fixed at the top of the
window. The hold for editing, an open entry and a card under review now covers that part alone,
and the rest of the region is drawn around it; an action in flight still holds the whole region.
Tested in a real browser per live page (tests/test_live_merge.py). Not built: 21.3's CI check of
`data-key` on rows, and Monitoring's native panels, which still redraw on their own 30 s timer
(C2827).

## 22. Fleet changes: shared intent layers (board FC, approved with changes 2026-11-01; C2283)

Board FC's five phases, each gated and reported apart: (1) layers, provenance and the merged
render; (2) the plan and the run; (3) Credentials as the one home (C2294); (4) removal, after
C2228's measurement; (5) P5 and P7 on top. FC replaces Bulk intent and the batch deploy, reusing
their cores.

**Revision 2 (canvas version 189) approved by the operator, 2026-11-02 ~18:3x UTC, with two
changes phase 3 builds to:** (a) `snmp_community_ro`'s kind is **generated and rotated**, never
typed (the operator's secure-monitoring requirement; SNMPv3 later); (b) FC8's default reads "an
account **Mercury signs in with** defaults to a unique generated value per device": a human's
account (the lab account) is typed, never generated.

### 22.1 Phase 1's design (decided 2026-11-02, before any code)

1. **Where layers live.** In the network's intent repository, one file a layer:
   `layers/network.yml`, `layers/site-<slug>.yml`, `layers/role-<slug>.yml`,
   `layers/tag-<slug>.yml`, committed as intent is (`repo.commit()`, its own Source). A
   device's own file (`host_vars/<device>.yml`) keeps only what is its own.
2. **Which apply.** The network layer to every device; a site, role or tag layer to the devices
   NetBox (or the network's inventory) gives that site, role or tag, read with the inventory.
   An unreadable NetBox refuses the plan by name; no group is taken from an earlier read.
3. **The merge, one function.** In rank order network, site, role, tag, then the device: a later
   value wins. Dicts merge recursively; a KEYED list merges entry by entry by its key; any other
   value of a later layer replaces an earlier one, unless it is empty. The merged document is
   then the profile's input (`profile.effective`), so the profile still sits under all of it,
   and every reader that renders or compares calls the one chain (`profile.effective_for`, its
   seven callers): nothing else merges. No layer: byte for byte today's render.
4. **What a layer may carry (phase 1).** The shared sections, each list keyed: `users` (name),
   `snmp.communities` (ref), `snmp.hosts` (address), `snmp.settings` (the profile's own key),
   `vlans` (id), `static_routes` (family and spec), `prefix_lists` (name), `acls` (type and
   name), `ip_sla` (id), `telemetry` (subscription), `tracks` (id), `lines` (spec), and the
   scalar sections (ntp, syslog, banners, domain and the like). Not `interfaces` or `routing`:
   they describe one device's cabling and adjacencies, and a layer carrying them is refused when
   it is written, naming the section. A list of entries the table does not key is refused in a
   layer, never merged by replacement; a list of plain values (NTP servers) is one value, a
   later layer's replacing it whole.
5. **Two layers of one rank** (two tags, two roles) setting one path differently are refused at
   the plan and at the render, naming both layers and both values; nothing picks between them.
6. **Provenance.** The merge returns, for every leaf and keyed entry, the layer it came from
   (`network default`, `tag blind-lab`, or `this device`), and the commit that last changed that
   layer's file: FC3's From column and "Last changed by" (C2292's one id, labelled), and every
   deploy preview names it for each sent line it supplied.
7. **Secrets.** A layer names references only (`secret_ref`), never a value; the secret guard
   (`assert_no_secret_values`) runs on a layer as on a device's file. Values stay in the store
   (phase 3 makes Credentials their one home).
8. **The order of the build.** (a) The pure merge with its provenance, the key table and the
   same-rank refusal, tested alone, changing nothing that renders. (b) The chain's read of the
   layers, proven byte-identical with no layer on every recorded fixture. (c) Source of Truth ›
   Intent (FC2) and the device's From column (FC3). Each its own commit.

**Built 2026-11-02:** (a), the merge (`modules/nsot/intent_layers.py`, tests/test_intent_layers.py);
(b), the chain: `profile.effective_for` merges the committed layers under the device's intent
before the profile (`intent_layers.for_device`; the NetBox row now carries its tags' slugs,
`_tags`, never sent to a device); no `layers/` folder, or no repository, is the intent unchanged
and reads no inventory; a layer that cannot be merged refuses as a `ProfileRefused`, which the
chain's callers already refuse by (tests/test_intent_layers_chain.py; the render, deploy and
restore families pass unchanged, 623 tests). (c)'s FC3, the same day: the device's Intent tab
names the layers it takes, each with its file's last commit, and a Path, Value, From table of
every value a layer supplies and each of the device's own that overrides one
(`intent_layers.provenance`, tests/test_intent_from_column.py); its row actions wait for phase
2, its links for FC2 (STANDING_APPROVAL_LOG); found while comparing: the Secret references card
reads only the device's own document (C2299). (c)'s FC2, the same day: Source of Truth › Intent,
a new sidebar item, read-only (the layers with their reach, the chosen one's values with who
overrides each, its references, its file's commit, every same-rank conflict; every device's
intent in two reads; tests/test_intent_layers_page.py, docs/fidelity/intent-layers.md).
Provenance on deploy previews (22.1 (6)), closing phase 1: the preview's inherited lines are
told apart by the render, each committed layer's group (the first cumulative render that sends
a line) with its commit, then the profile's (routes/deploy.py `_split_profile`,
tests/test_deploy_layer_provenance.py; C2301, a layer's line read as the profile's, closed).
**Phase 1 is built.** Next: phase 2, the plan and the run.

### 22.2 Phase 2's design (decided 2026-11-02, before any code; the agent's, under the Phase 7 mode)

1. **The change.** A fleet change is compare-and-set steps (bulk intent's core,
   `bulk_intent.plan`'s `(path, before, after)`) applied to ONE target: a layer's document
   (FC2's Edit…, Add a value…, or a new layer's file) or each ticked device's own document (FC1's
   Change across the N ticked…, today's Bulk intent). A step whose before does not match is
   refused by name, never applied around. A layer's after-document passes `intent_layers.problems`
   and the secret guard before anything is planned.
2. **The plan, nothing sent.** For every device the target reaches (a layer: the devices the
   inventory gives its group, read now; an unreadable inventory refuses the plan by name): the
   chain's render with the change applied in memory (`intent_layers.merge` over the proposed
   layer, the device's own on top, then the profile), against the device's committed golden,
   is the device's program, through the same `plan_devices` path a deploy takes (gates, Mode B
   untouched, dangerous lines, authorisations). Devices are grouped by identical program
   (bulk intent's grouping); a device whose own value overrides the change is drawn "unchanged,
   overridden on r3: its own value", never a failure; a device that cannot be planned (no
   golden, drift, a conflict, a render refused, a reference with no value) is refused with its
   reason, and the plan says "Before it can run" for references (C2299 first). One plan hash
   binds the target's before and after, the base commit, and every device's program hash.
3. **One approval, one record.** A verified person confirms the hash with a reason. At the
   approval the change is ONE commit (`repo.commit()`, `Source: fleet-change`): the layer's
   file, or every ticked device's file (bulk intent's one commit). The plan is recomputed at
   the approval and refused, naming what moved, if any device's program or the target moved.
   The record is one change: the commit, the plan hash, each device's receipt, one History
   entry.
4. **The run: a canary, then batches, the first failure stops it.** One job: the canary
   device (default the first planned device; the person may choose), then batches of N
   (default 1; the person may set it), each device through `apply_batch`'s one path (preview
   bound by its program hash, apply holding the device, verify, rollback on failure, record).
   After the canary the run pauses for the person's review (default) or goes on. The stop rule
   replaces the batch deploy's breaker of 2 for every fleet change and every batch deploy: the
   first failed device stops the run (default); a failure percentage is offered only for 20 or
   more devices. A stopped or paused run says what landed, what rolled back and what was not
   attempted, with Plan again for the rest.
5. **Where it starts.** FC2's Edit…, Add a value… and Plan this layer's change… (a layer);
   FC1's Change across the N ticked… on Devices (a layer the person picks, or each device's own
   document), replacing Change a setting on N… (bulk intent), whose core it reuses; Plan a
   deploy for the ticked devices… stays, the same run with no intent change. The device page's
   Actions menu offers Change across… for its device's groups.
6. **The order of the build, each its own commit.** (a) C2299: a device's Secret references
   read the merged document, so a layer's reference is listed and settable. (b) The plan core
   for a layer's change, tested alone (nothing drawn). (c) FC4's plan screen from FC2's
   controls. (d) The run: canary, batches, pause, the stop rule (one rule for the batch deploy
   too). (e) FC5's run screen and its record. (f) FC1's entry from Devices and the device
   page, retiring Bulk intent's own screen.

**Built 2026-11-02:** (a), C2299 (`secret_refs._intent` reads the merged document); (b), the plan
core (`modules/nsot/fleet_change.plan_layer`): bulk intent's compare-and-set on a layer, its
authoring gates and the secret guard keyed by each reached device, the group read from the
inventory, the deploy's own `plan_devices` twice (as committed, and inside
`intent_layers.proposed`, which stands the proposed layer in its file's place for every reader
of the layers), each device's change the lines its program gains, grouped, unchanged devices
naming who holds the value, one hash (tests/test_fleet_change_plan.py). Found while building: a
layer entry the template cannot render raised out of `plan_devices`, so the plan refuses it by
name; `plan_devices` is per device, so (c) runs the plan as a job. (c), FC4: FC2's Edit…, Add a
value… and Add a layer… open the change's form above the layers; Plan the change starts the plan
as a job (`fleet_change.plan_start`, announcing `fleet_change`) and draws it in place, the
deploy card's parts (What, The layer, The program, Next), nothing sent or written
(routes/intent_layers_v2.py, templates/v2/_fleet_plan.html, tests/test_fleet_plan_v2.py; how it
works: the manual's Plan a layer's change). (d) and (e), as one commit (a run whose card cannot
be read breaks "every action ends readable"): the plan card's run choices (the canary, batches
of, pause after the canary or go on, the stop rule in words) and Approve and run; one job makes
the plan again under the repository's lock, refuses a moved hash naming both, commits the layer
once (`Source: fleet-change`, the plan's hash and devices), then runs the canary through THE
apply, every batch stopping at its first failure (`apply_batch(stop_at_first=True)`), each
device's program checked against the approved one before it is sent; Go on, a verified
person's decision, runs the rest from the paused run's record; the run is drawn in place
(`_fleet_run.html`). The plan also names what a change leaves on each device (C2302, closed).
Not yet: a stop percentage at 20 devices or more; Plan again for…, Undo on…, Open the record;
a Needs attention row for a stopped run; the batch deploy's breaker of 2 moved to the one stop
rule. Next: (f).

**(f), in three commits (decided 2026-11-02 ~19:2x UTC, the agent's under the Phase 7 mode):**
(f1) the core for the second target, each ticked device's own document
(`fleet_change.plan_selection`, `approve_selection`): bulk intent's own `plan` for the
compare-and-set and every gate it asks (the before, the hand-formatted file, the schema, the
secret guard, the sign-in account's reference, VLAN capability), on the plan's one inventory
read; each accepted device's program as committed and with its new document stood in place
(`hostvars.proposed`, the twin of `intent_layers.proposed`), through the comparison the layer's
plan uses (`_plan_programs`, moved out of `plan_layer` unchanged); one hash over the target,
the steps, the base, each device's document and program; the approval bulk intent's one commit
(`Source: fleet-change`); the run the layer's (`plan_target`, `approve_target`, the jobs taking
either target). **A change no device's program moves on is committed and its run sends
nothing** (both targets; the operator's first fleet change, step 1, is one), where (d)
refused it; a layer left as it is commits nothing. (f2) the screens: FC1's Change across the N
ticked… on Devices (a layer the ticked devices share, or each one's own document) and the
device page's Actions for its groups, the plan and run cards drawing either target, the
confirm saying "nothing to send" when nothing moves. (f3) Bulk intent's own screen retired, its
route and manual page with it. **(f1) and (f2) built 2026-11-02:** Devices' Actions offer
Change across the N ticked… (FC1), opening the change's form on Source of Truth › Intent for the
ticked devices (or ALL MATCHING, resolved from the list's search), its **Where** each device's
own intent or a layer every ticked device takes (with how many it reaches beyond them); the plan
card draws the change across the ticked (each step, each device's file that takes it) and its
approval carries the selection; the run card is titled for it. Not yet: the device page's
Actions offer for its groups; FC1's Make a group of these N… (a NetBox tag write, C2304).

## Appendix A. Moved from section 0 (the operator, 2026-11-04)

These three parts moved here so that section 0 holds what a fresh start reads. They are unchanged,
and each place they left has a one-line pointer.

### A.1 The features (was 0.2)

| Feature | Status (evidence) | Bar | Last measurement | Depends on |
|---|---|---|---|---|
| P7, the toolbar assistant (A1, 16.10) | **stage 1 part built** 2026-11-03 (16.10, stage 1's build: the task, its checks, the ask route and gap record, the top bar's AI Assistant and its panel, how-to from the manual; Explain this screen, the gaps list, the per-person cap and its recorded cases next); its retrieval built 2026-11-02 (16.10, stage 1's retrieval: BM25 with aliases and the screen boost over the manual's passages, a floor answering "the manual doesn't cover this"; recall@5 22 of 24 on the recorded cases, 4 of 4 off-manual questions gapped); board P7 approved 2026-11-01; the manual index (`modules/ai/manual_index.py`, 71 pages, 519 sections); prerequisites met (C1844 manual truth, C1845 the typed-text mask, both closed) | 15.12, about 30 recorded and a blind set | none | its stage 1 prompt, schema, panel and cases (C1798) |
| P5, AI Actions and the action library (16.7) | **not built** (board P5's plan editor first; C1747 to C1749) | the drain-and-replace walk (0.1.4) | none | FC phase 2 (f) and its first run on a lab device (phase 1 and phase 2 (a) to (e) live since 2026-11-02, e7494edc); PS's walk |
| Explain (P1) | **measured: the recorded set at its bar, the blind set below it** (8 cases from 5 of 19 scenarios captured): **blind, 2026-11-02** (v4, 10 runs, `msgbatch_01Cp4TFwAUEYxUqa297vr9EU` for cases 1 to 7, $1.35, and `msgbatch_01LRfmXnPGcCBMuH42vgX3ti` for case 8, added under the operator's key amendment A1, $0.22): **4 of 8 cases reliable (50%, the blind bar 85%: criterion 2 of Explain's done criteria)**, 65 of 80 runs pass, none confidently wrong raw or guarded; the failed runs by category only (the operator's blind discipline): wrong lead 14 (case 3: 5, case 4: 1, case 6: 1, case 8: 7), other 1 (case 6), none refused by validation or declined; the other scenarios come from sessions 6 to 11, and they are the test of any fix (fixes are made on the recorded cases). **Recorded (its bar 90%):** the 10-run round on 2026-11-02 (v4, the new pack, two batches of 5 runs, `msgbatch_012bhmoR8GKwYkaxk1Zj7jVC` and `msgbatch_01RHHqsvaErD5siGPUjJny5d`, $4.83, $0.0221 a successful answer): **20 of 22 recorded cases reliable (90.9%, the bar 90%)**, 209 of 220 runs pass, not reliable case 8 (9 of 10) and case 19 (0 of 10, C2141); the held-out case 10 of 10; none confidently wrong as Mercury keeps it. Before it: live v4; 2026-11-01's 3-run screens on the new pack (schema 8): 17 of 21 recorded reliable, then 20 of 21 counting the re-screens of cases 1 and 6 (C2275's fixes) and case 9 revised (C2276), case 19 the one left; the targeted 10-run round adopted nothing | 90% reliability at 10 runs, recorded and blind | 2026-11-01, 3 runs; 10 runs on cases 6, 8, 10, 11, 13 | the 5 blind cases scored; a 10-run round on the whole set |
| Explain in Needs attention (20.6) | **built and deployed, not walked**: board NA-R part 1 (by severity, one line each; e02b77c8, live 2026-11-02 02:55 UTC) and part 2 (an alert's item shows Monitoring's kept Explain answer, no call on opening; Mercury's own findings say Why this happened; 21e40bbc, live 04:15); the operator's walk between sessions (2026-11-02) | built, tested, walked | n/a (no AI call of its own) | the operator's walk; 20.5's one row per cause |
| Ask in words, metrics (feature 1) | **measured, below its bar**: v10 live; main 23 of 23 reliable, held-out set 4 27 of 30 (90.0%) | 95% | 2026-10-27, 10 runs (run m10cmp-202610270145) | a held-out round after C1887 (closed) |
| Ask in words, logs | **measured, near its bar**: v4 live; 20 of 20, blind sets 10 of 10 and 10 of 10 at 5 runs | 95% at 10 runs, about 30 held-out | 2026-10-26, 5 runs | the 10-run round and a held-out set of about 30 |
| Change it in words (feature 7) | **measured, below its bar**: main51 44 of 51 (86.3%), held_out_3 30 of 30, Sonnet; users outside its scope (C2290) | 95% | 2026-10-27, 10 runs | C2290's scope; the two-ended judge (C1908) |
| Change records (A2.3) | **built, not measured**: on the deploy preview (board CR, 2026-10-29); 10 recorded cases written, not run | 15.12 | none | a held-out set; the first run |
| Expected effects (A2.2) | deterministic effects **built and deployed** (C506; board PS parts 1 and 2, e02b77c8, live 2026-11-02 02:55 UTC: the planned state on the header, Devices and Topology, and the Reload card's Expected effects, tested on B2's replay; C2274 open), not walked (the operator's walk on a planned Reload after session 11); the AI proposal **not built** | 15.12 for the AI part | none | the walk; the AI proposal's board |
| The SDN slice (17) | **built, partly measured**: the loop, detection, incidents and HITL (AUTO is built for the lab's network marked lab only, and is not in Phase 8: 17.4); classify's recorded and held-out cases written, not scored; the blind set: 18 of 20 captured (2026-10-29; N1 and N2 in session 6), its cases built 2026-11-02 by a fresh context (37 cases; BS4 by `any_of`) and **measured, below its bar**: 10 of 36 cases reliable at 10 runs (134 of 360 runs; `msgbatch_01Rmo6YhEGHjpsrTcna8ggTN`, `nmas-sdn-cases --batch`, $0.1173), BS4 after it 0 of 10 runs (`msgbatch_01McpzJVh8M5DkCYXtkRF643`); the 26 cases whose misses the prompt's author read moved to the recorded set (`recorded_from_blind.json`, the operator's blind discipline), so the blind set holds 11 (the 10 reliable, BS4) and N1 and N2 to come, and its next fair measure is the fresh cases; on the moved ones: every benign detection answered a threat (C2305), a flood's severity medium (C2306), BU1 and BU2 on packs kept before C2245's fix; no A row open (C2237 closed 2026-11-02 on the recorded captures: a victim's replies never named a flood's source on MAC-only flows); C2277 closed 2026-11-01; C2278 closed 2026-11-02 (17.9: a transfer is High packet rate, not a flood); C2279 closed 2026-11-02 (17.10: one attack on one target, classified once); C2238 closed 2026-11-02 by S-HR, built whole (17.8: High packet rate never classified or proposed, joined to its flood or ended, drawn on SDN › Responses and Needs attention; the walk's 17 fallback cases retired, C2309) | 17.1's slice bars, HITL | 2026-11-01, the recorded captures replayed (no AI) | the 20 blind cases; S-HR; C2279 |
| The daily digest (A2.5) | **not built** | 15.12 | none | 18.3 (built); the QoS budget |
| Incident correlation (A2.4) | **not built** (SDN's own incidents exist, C1999) | 15.12 | none | 20.5 |
| The feedback loop, "Was this right?" (A2.1) | **built** (board C1611, 2026-10-28); not measured as a loop | walked; candidate cases reviewed | none | none |
| The pre-send review on every deploy preview | **not built** (the 2026-11-01 brief, item 11: code checks first, then an advisory AI review folding in the change record and expected effects, never blocking alone; R5 its first case) | 15.12 | none | P5's board; A2.2, A2.3 |
| AI pipeline checks: a new pre-deploy check proposed when an issue slipped through | **not built** (section 6 rank 6, "a pipeline check proposed after an escape"; the brief's learning loop: each miss proposes a code check, reviewed before it joins the pipeline) | 15.12, and a person's review of each check | none | the pre-send review; recorded escapes (R5 the first) |
| Save as a script: an AI Action's sequence or an Explain fix, reviewed, saved as a reusable hard-coded script | **not built** (16.7 item 8, "Save as action": a procedure of Mercury's gated operations, parameterised, preconditions re-checked each run, the operator's review before it enters the library, replayed with no AI call) | the operator's review; a replay with no AI call | none | P5; the action library |
| The open-loop to closed-loop proposal: Mercury proposes when an item has earned closed loop | **not built**, and nothing in the plan or code yet (registered with this road map); the proposal only, enabling closed loop stays a later phase (15.2) | a proposal that names the evidence it rests on (its runs, its misses), walked | none | the feedback loop; the pipeline checks' record |
| AI features greyed and marked when AI is off | **built** (15.13: one AI mark, each control drawn disabled with its reason, `modules/ai/controls.py`); **the AI-off walk not done** (0.1.3) | the AI-off walk | n/a | none |
| The spend tracker (18.3) | **built** (C1843 closed: the chip, the panel, Settings › AI, spend history) | deployed, tested, walked | n/a | none |
| The AI budget QoS (the 2026-11-01 brief, item 10) | **not built**; board and simulator only until the operator signs off | the operator's walk (a replay and an SDN flood, security served) | none | C2039's reservations (built) |
| History's AI audit (15.14) | **built** | deployed, tested, walked | n/a | none |
| The injection defence (C2271 to C2273, C2295) | **built** 2026-11-01: lines withheld at the gateway, raised and acknowledged with a disposition; case 22 recorded in a 3-run screen | 15.12 for case 22; hand-checked (TIER_HAND_CHECK) | 2026-11-01, 3 runs | case 22's 5-run recording |
| Egress (15.11, 15.16) | **built**: three classes, the egress mask, feature 7's touched sections; the irreversible tier hand-checked | hand-checked; tested | n/a | none |
| Provider-neutral AI: one gateway with an adapter per provider (Anthropic; OpenAI-compatible, covering GenAI.mil and self-hosted), a model registry of capabilities, JSON-only validation with a bounded retry, qualification per feature and model, a fitness test; GenAI.mil's preset, credits mode and profile rule (docs/GOVERNMENT_PROFILE.md sections 4 and 5; its audit of today's ties is 5.1) | **designed, not built** (the operator, 2026-11-04): after Lab 10 and Lab 9; 8.0 agent-days (5.8), qualification runs on GenAI.mil excluded; its tests (section 7, items 1, 2 and 8 to 11) use a fake built from the operator's measured probes | its section 7 tests, each with its control; the irreversible tier's hand check (it is egress) | none | the probe results; NSOT_STAGE10_PLAN 5.3's profile (GenAI.mil's accreditation decided 2026-11-04: UNCLASSIFIED and CUI, GOVERNMENT_PROFILE 8.1) |

### A.2 The order after workstream 1 (was in 0.3, replaced by the roadmap)
**The order after workstream 1 (the operator, 2026-11-03 ~06:5x UTC), replacing the numbering
above where they differ:**
1. **P7, stage 1, to its end:** (c)'s round, Explain this screen, the gaps list, the per-person
   cap, the cost before sending.
2. **P5:** its board first, then the drain-and-replace walk (0.1.4).
3. **Incident correlation (A2.4):** its first recorded cases are the blind sessions' chains, a
   change, then an adjacency, then a device unreachable (R3, R8, C4 and C1; C2318).
4. **The rest,** in the order above.

Within the SDN slice, **C2305 (a benign detection always answered a threat) is the priority
fix** (the operator, the same message). **Then a fresh SDN blind set** (the operator,
2026-11-03): the current one is spent (10 of its 13 cases already used once to decide).
- **The draw:** about 20 new scenarios drawn from the candidate list at random, with a recorded
  seed.
- **The key:** locked, the operator's expectations, before any run.
- **The sheets:** written for one capture session in three sittings, as sessions 1 to 3 of
  2026-10-29 were (scans, floods, flow injections).
- **The length:** about 50 to 55 minutes a sitting, 2 h 45 min in all, measured from those
  sittings (18 scenarios in about 150 minutes).
- **After it:** a fresh context builds the cases, which are then scored on the batch path
  against the 85% blind floor.

A measured feature below its bar ships labelled beta with its gap stated (0.1.1). **Beta, the
operator's agreement of 2026-11-03:** Ask in words (metrics first, then logs), Change it in
words, Explain and change records (shown as unmeasured), each with its gap on its screen and
manual page. The SDN classifier stays held, not shipped as beta, until C2305 is fixed.

### A.3 The corrections to the spend figures (were in 0.5)
**Corrected 2026-11-02:** from 2026-11-01 the reports carried the 10-29 overnight report's
"$104.93 left" forward as if it were spend, so "$111.6", "$111.7" and "$118" spent were wrong
(C2310). **A report's running total is computed from the ledger each time it is stated, never
carried forward by hand, and checked against the console when the operator gives a reading.**

**Corrected again 2026-11-03 ~06:5x UTC (C2344):** the overnight report and a summary at about
06:4x set the ledger's lifetime total ($158.12) against the $190, as "$31.88 left". The $190 is
against the credit, and only the credit's span counts. **From the ledger, read on the host at
2026-11-03 ~06:5x UTC** (`scripts/nmas-ai-ledger --since 2026-10-26`):

| UTC day | Calls | Dollars | Running |
|---|---|---|---|
| 10-26 | 2,433 | $17.5531 | $17.5531 |
| 10-27 | 5,940 | $27.7538 | $45.3069 |
| 10-28 | 7,429 | $83.7209 | $129.0278 |
| 10-29 | 1,585 | $15.3843 | $144.4121 |
| 10-30 | 2 | $0.1069 | $144.5190 |
| 11-01 | 347 | $6.7922 | $151.3112 |
| 11-02 | 910 | $6.5238 | $157.8350 |
| 11-03 (to ~06:5x) | 20 | $0.0077 | $157.8427 |

- **The reconciliation:** the console read $28.59 used of the credit at 2026-11-02 ~20:30 UTC.
  The ledger from 10-29 to 11-02 is $28.81. From 10-26 it is $157.84, which the console's
  figure cannot hold. So the credit's bill matches the spend from 10-29, though the credit was
  granted 10-26 (the operator). 10-26 to 10-28 ($129.03) went to the paid balance or is
  otherwise outside the credit's reading; which, is the operator's console to say.
- **Against the $190:** the spend since 10-29 is **$28.81, so $161.19 is left** (the ledger's
  `--since 2026-10-29 --budget 190`: $28.8148 and $161.1852; the per-day rows above are each
  rounded to the cent's hundredth, so their running sum differs in the fourth place).
- **Lifetime,** never set against the $190: **$158.13** (every day the record holds, 10-25 to
  11-03).
- **The tool now names both figures** (`scripts/nmas-ai-ledger`: "lifetime, … never a budget's
  figure", and "of the $190.00 budget for the spend since <day>"), so a span is always stated.

By workstream, each an estimate from a measured cost per answer where one exists (Explain $0.0257, feature 7 $0.00205,
2026-11-01 and 2026-10-27), shown before its round:
- 2, evaluation: sdn_classify's 20 blind × 10 runs (its cost per call measured on the first
  run, then estimated) and Explain's 5 × 10 (about $1.30): **about $4**. **Re-estimated
  2026-11-02 from its first run:** sdn_classify's blind round cost $0.1173 for 360 calls on the
  batch path ($0.000326 a call), so the set's rounds are about $0.15 each and the line about
  $2;
- 4, Explain: a 10-run round on 22 recorded and 5 blind (about $7); one candidate screen if
  asked (about $2): **about $9**;
- 5, P7: about 30 recorded and a blind set at 10 runs: **about $8**;
- 3 and 7: the SDN classify after S-HR, feature 7's scope, change records' first run, the
  pre-send review: **about $8**;
- 8: the digest and correlation's cases: **about $4**;
- held back for walks, the demo and reruns: **about $5**.
