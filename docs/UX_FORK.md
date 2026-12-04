# The UX fork: Mercury organised around the jobs people do (C4452)

The operator, 2026-12-03, on the interface proposal of 2026-12-02 (the page "Mercury UX
proposal", kept in the operator's reports as `20261203T0450Z-ux-proposal.html`): "Approve all,
but implement as a fork. The final product will be assessed as to whether it joins main or is
left out."

So this work lives on the branch `ux/redesign` and never on main. When it is finished it is
assessed whole, and either merges or is left out. Until then:

- **The branch is merged forward from main** (never rebased: it is pushed), so the assessment
  compares it with main as main is then. Each merge carries its merged commits' trailers.
- **Every commit on the branch goes through the gate** (`scripts/nmas-gate --push`, the branch
  checked out), its hooks and trailers as on main. CI runs on every push to the branch.
- **Nothing on the branch is deployed to the NMAS host.** `nmas-deploy` deploys main. The fork
  is shown by screenshots of the suite's planted worlds and by a run of the app on the laptop.
- **"Approve all" covers:** the 9 destinations, the top bar, each page's layout as the
  proposal draws it, the 12 renames in its Words table, and the order of work. Each built
  screen is still drawn as a board and recorded in docs/STANDING_APPROVAL_LOG.md (the Phase 7
  mode's self-signed boards), and compared with it (tests/test_board_fidelity.py).
- **The safety model does not change.** Every device change is still previewed as its exact
  program, confirmed by hash as a verified person, applied holding the device, verified,
  rolled back on failure and recorded. The fork moves words and evidence down a level and adds
  pictures; it removes no check and no route gate.
- **Routes and addresses stay.** A page moves in the navigation, not in the URL space, so links,
  bookmarks, Needs attention rows and History records keep working. A tab merged into another
  page keeps its old address as a redirect when its own page goes.
- **Tests:** a test whose premise the redesign changes is corrected with a
  `Premise-Corrected:` trailer naming what was measured. A test is never weakened to pass.

## The nine destinations

| Sidebar | Its job | Today's pages it holds |
|---|---|---|
| Home | Is the network all right, and what needs me? | Needs attention |
| Devices | Find a device, act on several at once | Devices, Show commands (Run commands) |
| Map | How it connects; what breaks if a part fails | Topology |
| Incidents | Work a problem to its close | Incidents, Fixes, Settings › Self-healing |
| Monitoring | How it performs; ask the data a question | Monitoring, Logs, History › Query |
| Configuration | What devices share; the templates that render it | Intent (layers), Templates, History › Baselines |
| Activity | What changed, when, by whom | History |
| Services | The network services Mercury drives | DHCP, SDN |
| Settings | Set things up once | Settings, Credentials, NetBox |

The sidebar draws the nine, Help and Settings at its foot; the active destination opens its
pages beneath it as sub-items. The table that draws it is `modules/nav.py` (`NAV_TABS`,
`SUB_TABS`), one home for the sidebar's shape.

## Order of work, and state

Each step is one or more gated commits on the branch; its state is kept here.

| # | Step | State |
|---|---|---|
| 1 | Navigation: the nine destinations and their sub-items (`modules/nav.py`), the manual's paths | done 2026-12-03: `modules/nav.py` draws the sidebar; the manual's paths through the old sections (Source of Truth, OBSERVE, Troubleshooting, Topology) name the destinations; the three fidelity records the sidebar touches compared again |
| 2 | The top bar: network, search, running, Assistant, a status dot (integrations, Update, Auto, AI spend, Live), you; theme in your menu | built 2026-12-03: Status (`#nmas-status`) holds Live, Integrations, Self-healing and Update, its dot their worst by CSS; the theme in the name's menu. The AI chip stays in the bar: CLAUDE.md's AI cost rule names "the toolbar chip ... never blank", so folding it waits on the operator (OPERATOR.md, fork-ai-chip) |
| 3 | Words: the 12 renames, in templates, the manual and tests | in batches of renames that read together. Batch 1, 2026-12-03: Remove lines (Mode B), Accept new host key (Re-key), Emergency access backup (Break-glass record). Batch 2, 2026-12-03: Saved config (Golden), Save all configs (Save All), Start intent from saved config (Seed intent), Fleet snapshot (Baseline), in what people read only: a stored config's `! Golden config` header, the `golden/` and `baseline/` paths and tags, the `Baseline:` trailer, kinds, keys and the SDN's traffic baseline keep their words, and a reader of a stored reason accepts both. Batch 3, 2026-12-03, by hand: Shared settings (Layers) on Configuration › Intent, the fleet change's cards, a device's Intent tab and the manual ("a layer" reads "shared settings", plural, with "they"; the `layers/` files, keys and routes keep their names, and the network layer of Topology, the SDN and diagnosis is another sense, untouched). Batch 4, 2026-12-03, by hand: Save running config (Capture), the action's name wherever a person reads it; its card and its how-it-works page say it writes nothing to the device and that Persist is what saves to startup, since "save" already names that write. "A capture", the noun for the read itself, and the steps other operations name `capture` and `post_capture` keep their words. Readers (Data sources, only in System health) and Needs attention (Home) come with step 5, Operands (Details) with step 4. A correction to the proposal: its "Re-key → Change credentials" misread the action. Re-key keeps a device's new SSH host key (docs/manual/how-it-works/rekey.md); changing credentials is Rotate. The fork names it "Accept new host key", what it does, and the operator's assessment can overrule it |
| 4 | One Details disclosure for evidence (operands, checks, hashes) in operation cards, incidents and refusals | Part 1, 2026-12-03: the ten cards that drew an Operands part (Save running config, Accept new host key, Persist, Deploy, Retry, Revert, Retire, Rotate, Start intent from saved config, Restore) draw one Details in place of their Operands and Checks parts, through one macro (`op_details`, templates/v2/_macros.html): its summary is the checks' count ("5 checks passed", "1 check failed" in the danger colour, "1 at confirm"), and inside, "Acts on" (the operands, the word Operands gone) and "Checks". It arrives open while any check fails, and Deploy's re-plan opens it when a check turns failing or unreadable, so a reason a confirm waits on is never folded away. The confirm's bound hash stays in the card's foot: it is the decision's subject. Retire's Export the emergency access backup link, an action for a failing check, is its own part, What next, outside the fold. Part 2, 2026-12-03: the twelve cards that drew Checks with no Operands (Reload, the four DHCP cards, a profile's, a template's two, the two settings switches, console ZTP, out-of-band onboarding, the emergency access export) draw them under the same Details, through the macro's second form (`op_details_rows`: the card draws its own rows, the counts come from `check_summary` in routes/v2.py, and `op_details` is that form with an Acts on list). A check that asks something (Reload's "needs your reason") or says a value differs (DHCP's "differs") opens it as a failure does; "at confirm", "at commit" and notes are counted and leave it folded. Console ZTP's and out-of-band onboarding's "Checks (N refused)" count moved into the summary ("2 checks failed"), never drawn twice. Left as they are: Re-apply (each device's checks are already inside that device's own fold), and the console server's rekey and the intent check (a short list inside a form, not an operation card's parts). Still to do: incidents' and refusals' evidence, surveyed first |
| 5 | Home: health tiles, the 24 h availability strip, the inbox; Mercury's own rows to Settings › System health | Slice 5a, 2026-12-04 (board system-health): Mercury's own items leave Home's list, its counts and the sidebar's count for Settings › System health, drawn there by Home's own list in a system view, so every control a row has on Home it has there; What was checked left Home for it too. Home keeps one line, "Mercury itself: N issues" (the items counted, "· critical" in the danger colour while one is), linking there. Which items are Mercury's is `attention.about_mercury`: CI, scheduled developer jobs, stores, integrations, dashboards and notifications, and the job health units that are Mercury's own processes. A source not read, a stale value, a host step owed, a release behind its newest one and a failed update stay on Home: each can hide a network problem, or is the operator's to act on. Acknowledgements in force stay on Home as their own fold. Slice 5b, 2026-12-04 (board home-tiles): four tiles above Needs attention, Devices up, Config in sync, Open incidents (those needing a person, since an incident has no severity) and Changes in the last 24 hours (never "today"), each from a value the background holds and linking to the page that explains it; a value not read names what is missing, never a zero (modules/home_tiles.py). Slice 5c, 2026-12-04 (board recent-changes): Recent changes draws each outcome as a coloured label by one rule (`receipts.level`: green only landed, confirmed and verified; amber a clean rollback, not verified or commit pending; red a failure or a rollback that did not restore; grey nothing sent or an outcome unknown), a rollback named by its state from the deploy card's own table. Slice 5d, 2026-12-04 (board availability-strip): under the tiles, each device's last 24 hours, a cell an hour, from a ring the reachability reader carries in its own value (no new store); amber is a missed probe under the threshold, since the probe keeps no round trip; twelve rows at most, the bad first, the rest counted (modules/home_strip.py). The inbox is Needs attention's list itself (UI_RULES: "Needs attention is the one inbox"), which 5a left the network's. Step 5 done |
| 6 | First run: the setup checklist; empty pages that name and link their step | Done 2026-12-04 (board setup-checklist): on Home, above the tiles, "Set up <network>" while its devices are not added and saved: a login profile (optional, a device can carry its own), devices, saved configs, Prometheus or Grafana (optional), each measured with no device or network I/O (modules/setup_checklist.py), never ticked, a step not read never done, gone once set up. The steps' words and links have one home (templates/v2/_setup_steps.html), which Devices with no device and Map with no Prometheus link through. The empty pages that already link to their fix (Monitoring, Logs, DHCP, SDN, NetBox, Credentials, Shared settings) keep theirs; Incidents and Fixes are empty for a good reason; Activity's value does not carry its network's name, so it keeps its words |
| 7 | A device: health header, 5 tabs, the command bar, operations as modals | |
| 8 | A device's Configuration tab: sections, a form view, the changes tray | |
| 9 | Incidents and Self-healing: queue and case, progress rail, the control panel | |
| 10 | Monitoring: Mercury's charts, Explore by sentence, Logs folded in | |
| 11 | Settings: side menu, integration cards, inherited values in place | |
| 12 | Map full-bleed; Activity histogram; DHCP bars; Run commands grid; Configuration stack | |
| 13 | The assessment: shots of every page beside main's, the measures again (words, controls, height), the suite and CI green, a written verdict for the operator | |
