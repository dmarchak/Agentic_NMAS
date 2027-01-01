# Fidelity: Source of Truth › Intent, the network's layers (board FC's FC2)

The page as built in phase 1 (read-only), compared region by region with its approved board
(C650's step). Read from shots of the board and the page side by side, in the same headless
Firefox, on the browser layout test's lab (`tests/test_profile_apply.py`'s, r2 and r6), given
three committed layers: the network's domain and NTP server, site lab-a's location and tag
blind-lab's account `lab` on r2 (`tests/test_board_shots.py::test_intent_layers`).

Board: `FleetChanges.dc.html` (board FC, revision 2, approved with changes by the operator
2026-11-01, C2283), its region FC2, at 1440. The board draws nine devices and five layers; the
lab here has two devices and three.
Shots: the board at 1440; the page at 1440, 1280 and 390 (`intent-layers-view`), tag
blind-lab chosen as the board draws it.
Compared 2026-11-02.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The head | "Intent · layers" and the precedence line | the same, the network named after it as every Source of Truth page names it | **same** |
| The sidebar | Intent, a new item under SOURCE OF TRUTH | Intent first under SOURCE OF TRUTH | **same** |
| The layers list | rank and slug, "N devices · M values", the chosen one highlighted, in merge order | the same | **same** |
| Add a layer… | a button and its "How does this work?" under the list | the button and its ⓘ under the list (and in the empty state), opening the change's form with the new layer's rank and slug (phase 2 (c)) | **same** |
| The list's note | "Groups come from NetBox … one file a layer … committed as intent is" | the same, naming the inventory (NetBox's on a NetBox network) | **same** |
| The chosen layer's head | its group, its devices, "read from NetBox 40 s ago" | its group and devices, read on each request, so no age; its file and last commit added | **deviation** (log: Board FC built, phase 1 (c) FC2) |
| The values table | Path, Value, Devices it reaches, "(none overrides it)" | the same; a device that overrides is named with what overrides it | **same** |
| Edit… | on each row | on each row, opening the change's form with what the layer holds there (phase 2 (c)) | **same** |
| Remove… | on each row | not drawn | **later** (phase 4, after C2228's measurement) |
| Secret references | each reference, its state, Set value… (in Credentials) | each reference and what it is for; no state or Set value… | **deviation** (log: Board FC built, phase 1 (c) FC2) |
| Add a value… | below the values | below the values, opening the change's form with one empty setting (phase 2 (c)) | **same** |
| Plan this layer's change… and History of this layer | beside Add a value… | not drawn: Add a value… and Edit… open the one form that plans | **deviation** (log: Board FC built, phase 2 (c) FC4) |
| FC4: the plan's head | the change's name, the layer, the device count, "plan · nothing sent" | the layer, the device count, "plan · nothing sent" | **deviation** (log: Board FC built, phase 2 (c) FC4) |
| FC4: the counts | "4 devices, 1 group: the same line on each. 0 refused · 0 drifted · the intent change is one commit to layers/tag-blind-lab.yml, made at the approval" | "1 device, 1 group · 0 refused · 0 unchanged", the commit at the approval, and the plan's hash | **deviation** (log: Board FC built, phase 2 (c) FC4) |
| FC4: the line | "+ username lab … from tag blind-lab, layer commit 5a1e2f0" | each group's lines, collapsed past the first, with its devices | **same** |
| FC4: the layer before and after | (not drawn) | the layer now and after, as YAML | **deviation** (log: Board FC built, phase 2 (c) FC4) |
| FC4: canary, batches, after the canary, the stop rule | drawn | the canary (a planned device), batches of (1 by default), pause for my review or go on, and the stop rule in words | **same** |
| FC4: a stop percentage for large selections | offered only for large selections | not drawn: the first failure always stops the run | **later** (offered at 20 devices or more, PHASE8_PLAN 22.2 (4)) |
| FC4: the step table before the run | each step's device, program, gates and rollback | the plan's groups; each device's gates are the deploy's own at its turn | **deviation** (log: Board FC built, phase 2 (d) and (e)) |
| FC4: Before it can run (a reference with no value) | named with Set value… (in Credentials) | a device whose reference has no value is refused by the deploy's own check, with its reason, in the plan | **deviation** (log: Board FC built, phase 2 (d) and (e)) |
| FC4: the reason and Approve and run | a reason, "Approve and run: canary r2, then 3 batches" | a summary (the commit's subject), Why, and "Approve and run: canary first" | **same** |
| FC4: what is left on the device | (not drawn) | a group's lines the change no longer renders, held by the device, "Left on the device" (C2302) | **deviation** (log: Board FC built, phase 2 (d) and (e)) |
| FC5: the run's head | the change, "running · step 3 of 4", counts by outcome | the layer, "paused after the canary", "stopped" or "done"; deployed counted | **deviation** (log: Board FC built, phase 2 (d) and (e)) |
| FC5: the stop | "Stopped at r4: its verify did not pass. r2 and r3 keep the change; r4 is as it was" | "Stopped: <device> did not deploy and verify. <device> rolled back (what its record holds). The devices after it were not attempted" | **same** |
| FC5: each device's row | step, device, outcome with what was read back and its time | step (canary or batch N), device, outcome, why | **deviation** (log: Board FC built, phase 2 (d) and (e)) |
| FC5: Plan again for…, Undo on…, Open the record | drawn | "Plan a deploy for the ones not reached…", "Plan the undo…" and "Open the record", each with a line saying what it does (2026-12-20) | **deviation** (log: Board FC's FC5, the three controls after a run) |
| FC5: a Needs attention row for a stopped run | named | the device that failed has its own row, from its receipt; the devices never reached are one row, "N devices hold settings in intent that nothing has sent" (2026-12-20) | **deviation** (log: Board FC's FC5, the three controls after a run) |
| FC5: Go on after the canary | (the canary pauses for review) | Go on: the N left, or Leave it paused | **same** |
| Precedence | stated once, two of one rank refused naming both | the same words | **same** |
| A conflict | the refusal stated in words | listed above the layers with both values and the devices | **same** |
| 1280 and 390 | (the board is drawn at 1440) | the same order; at 390 the list stacks above the chosen layer | **same** |

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

**Compared again 2026-11-02 (phase 2 (c), board FC4):** the page opens the change's form above
the layers (FC2's Edit…, Add a value…, Add a layer…) and draws the plan's card there
(`_fleet_plan.html`, which joins the templates compared), shot `fleet-plan` (form and plan, at
1440, 1280 and 390) beside FC4 at 1440; the FC4 rows above.

**Compared again 2026-11-02 (phase 2 (d) and (e), board FC4's run controls and FC5):** the plan
card gains the run's choices and Approve and run; the run is drawn in place (`_fleet_run.html`,
which joins the templates compared), shot `fleet-plan` again with its `run` state (approved,
the canary deployed and verified, at 1440, 1280 and 390) beside FC4 and FC5 at 1440; the rows
above.

**Compared again 2026-11-02 (phase 2 (f1)):** the plan card gains a branch the boards do not
draw, a plan no device's program moves on (Nothing to send, and Approve and commit: nothing to
send in place of the run's choices), and the run card's done state for it ("Committed, and
nothing was sent", no devices table): a deviation, its line in docs/STANDING_APPROVAL_LOG.md.
Shot `fleet-plan` again (form, plan, run at 1440, 1280 and 390): the states the boards draw are
unchanged.

Templates compared: templates/v2/intent_layers.html, templates/v2/_intent_layers.html, templates/v2/_fleet_plan.html, templates/v2/_fleet_run.html
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`5b3c367784d67e29a19bc8f698f5ad721b4f31fc7abb5d2964d2d98b31ee22ce`.
Compared again 2026-12-03 (C4452 step 3 batch 3, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 3"): "shared settings" where it said "layer". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `fa45c0aa95d288e23d21876efecf64b3102ebd74a54e13801bcf91e1ea4a93a0`.
Compared again 2026-12-05 (C4452 step 12e, the fork only): the list of shared settings is a stack, a band per rank and the device last, and a value's reach opens to who gets it and who overrides it, compared with board configuration-stack in the section "Board configuration-stack" below. Every other region and verdict stands. Templates sha256 before: `6bbdf2448f5f1aff006bce7512ec35e412004e0b721d7ab6862dc129cda68e55`.
Compared again 2026-12-19 (C3600): a stopped run's sentence says what became of the failed device by what its record holds ("<device> rolled back", "not restored by its rollback", "with no rollback recorded: its result says where it stopped"), where it always said a rollback; same place, same style, one sentence's words. Every verdict stands. Templates sha256 before: `4494214d294034bd82f43ad405bed5c7765f41c8b782d5937493109d859aeeb2`.
Compared again 2026-12-20 (the run's card gains FC5's three controls after a run (C2283), shot at 1440, 1280 and 500 in two states, stopped and paused: the primary one first, each with its one line, nothing wider than the page; the FC5 row above)
Compared again 2026-12-20 (The deploy's label is the same words whatever the count (2026-12-20): the devices are named in the line under it.)
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work (tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `2fe91e9213483308774d341e8cefe0313ac0aa5a5a21597850f886071e6f7659`.
Compared again 2026-12-31 (C901, the operator's walk W1): a fleet run's commit is a link to its record on History, the full commit on hover, never plain text; the commit's words are as before, nothing placed moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `98192377ca8bbbcf36a3bebd091d1f9ae767fcf82c5c0c1bb7543a6e2775fbba`.
Compared again 2027-01-01 (C4737, the operator's walk: the list named an "Intent tab" where the device page draws a Configuration tab): every link and sentence this record's templates draw that named the device's Intent tab now names it by the label the page draws, "Configuration tab" (the tab's address, `tab=intent`, is unchanged); words only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `d5808f0cf0a01961dda1caab9e023b76f1eaf06e6f12b5c392932d352189b891`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `12c3ad41105843e571f5c06e7d55213f97d468939ebea8ecf9f718f989fb3d50`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `6c9bdadc5892ef1f0bec429eb29e586012c11a6fd64459b5dcf0ab0759a1e12e`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `8852214087198dd33dbd86cdc7dc08b7b52aa51eb5ac328e650a6df6ea4c11e7`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `6c9bdadc5892ef1f0bec429eb29e586012c11a6fd64459b5dcf0ab0759a1e12e`.
Compared again 2027-01-01 (C4738, one per card, the fourth slice): each card's controls lose their own "How does this work?" and the card keeps one, in its head (`card-head-how`) or as its list's head (`how-head`), naming every page and section its controls start; a macro's one link is drawn where the macro is called. Nothing else on the screen moves. Templates sha256 before: `e0c913855b84103d9f7fa9028697db5d8bfb34bc66641bcd7fae00e3f5743336`.
Templates sha256: `166128e7d0fd1bbd420ad510e172aee028428fd2e5e7a1119d1c03704107d605`
(Before phase 2 (f3): `7540837172c158189161550fded88dd939fe891484fa6f32a118a126ddc631e1`; the form gains Add a setting, Bulk intent's own, redrawing the form with one more row and keeping what was typed, a new layer's rank and slug and the Where chosen; FC4 draws one setting, so a deviation, logged with (f3).)
(Before phase 2 (f2): `08b91ca542f1d40056aaf29ef5d1ac94ebcd39b5e57f9b0b63ef60e8dd1ab31e`.)
(Before phase 2 (f1): `7eb1f2639d3700cb228ed2c89bea39e669a468eca26226bb15d734e837103be3`.)

**Compared again 2026-11-02 (phase 2 (f2), board FC1's Change across the N ticked…):** the
form and the plan card draw a second target, the ticked devices: the form a **Where** part (each
device's own intent, the default, or each layer every ticked device takes, with how many it
reaches beyond them) and the ticked devices carried; the plan "Change across the N ticked", its
What naming each ticked device's file that takes the change, a **The change** part (each step's
path, what each device holds now and what it becomes) in place of The layer; the run card
titled the same. FC1 draws the entry, not its cards: the cards are FC4's and FC5's parts, a
deviation logged. The layer's states, shot `fleet-plan` again at 1440, 1280 and 390, are
unchanged but for the approval's sentence, which now says "the change is committed once" (it
names either target).
(Before phase 2 (d) and (e): `945d83b53c66076f1f0b01c3d9034d458237e366bcfcc5ed4e4ac7aa2e4a8005`.)
(The plan's groups keep their open state, `data-keep`, C472's rule.)
(Before phase 2 (c): `ea0522f84fadc4629a0d40a5ec0aa8cf781a32d6daa6b9d860b8e1a7cb413988`.)
(The past-twelve devices list keeps its open state through a live redraw, `data-keep`, C472's
rule; nothing drawn moved.)
(2026-11-02, C2299: the secret references' note says a value is set on each device's Intent
tab, under Secret references, which now lists a layer's references; the words only, the
region's verdict stands. Before: `5c23996f9a068ec27b99cc193d6acd2cab640306c2148d6175f842091d4d167e`.)

Compared again 2026-11-24 (C4232), by `_fleet_run.html`'s diff against this record's own words
for board FC (the board's file was not on the machine, so no new shot): while the run runs, the
card draws the one stepper (`run_stepper`) in place of "The card redraws as it goes": a row
per device in wave order, its steps with their times, the overall bar and counts by outcome, a
waiting device's batch, the batch running as the last row; ended, each device's steps one level
down. Every other region is unchanged. Templates sha256 before:
`6ba8bbd42ad7147e0d0df8e642c34bb7281a970907cdda0c8fc5089772d4e69f`.

Compared again 2026-11-24 (C3601), by `intent_layers.html`'s diff: opened on a change's plan
or run (In progress's link, `plan_job` or `run_job`), the page draws that job's plan card or
run card above the layers, in the place the change's form already takes (FC3 to FC5's
place); the cards themselves are unchanged. No region moved and nothing new is drawn, so no
deviation. Templates sha256 before:
`1d99af257183aea7833a3d7880d1db3323c66e95f7759d795374c78b9b0f4179`.

| FC5: the run while it runs | the change, "running · step 3 of 4", counts by outcome | the one stepper: a row per device in wave order with its steps and times, the bar and counts by outcome, the batch running last | **deviation** (log: C4232: a change run and the rollout draw the one stepper) |

## Board configuration-stack: the shared settings as a stack (C4452 step 12e, the fork only)

Board: docs/boards/configuration-stack.html (A, Shared settings at 1280; B, a value opened; C,
the phone), self-signed 2026-12-05 under the Phase 7 mode. Shots
(`tests/test_board_shots.py::test_configuration_stack`): the board at 1280
(`configuration-stack-board-1280`); the page at 1280 and 390 (`configuration-stack-page-*`) and
with the network's domain_name opened (`configuration-stack-opened-page-*`), on the browser
layout test's lab (r2 and r6), a network layer, site lab-a and tag blind-lab committed, and no
role layer, so the Role band says so. The board's example values differ from the fixture's; the regions are
compared, not the values. Compared 2026-12-05.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The stack's place | the left column, the chosen layer's values on the right | the same (the list's column) | **same** |
| A band per rank | Network, Site, Role, Tag, in merge order, each headed by its rank | the same | **same** |
| A layer in its band | its name, its devices and values counted | the same; the rank is the band's heading, no longer repeated in the item | **same** |
| A rank with none | "No site settings." | the same | **same** |
| Between bands | "↓ then", "winning over the network" under the first, "winning over every layer" above the device | the same | **same** |
| The device band | last, accented, "Each device's own values, on its Configuration tab." | the same | **same** |
| Add shared settings… | under the stack | the same (the existing control and its note) | **same** |
| The values | the chosen layer's table as today | the same | **same** |
| A value's reach | the count and who overrides it, opening | the same words in a disclosure | **same** |
| A value opened | Get it: the devices; Override it: each with what overrides it | the same; "none" when no device takes it | **same** |
| Phone | the stack above the values | the same (the grid's existing phone rule) | **same** |

Compared again 2026-12-07 (C2842): `_intent_layers.html`, `_fleet_plan.html` draw each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `e10c065d42cd746a2ec4235ce8478825bdc1df64e7e72a9cd38407da94e2c85b`.
