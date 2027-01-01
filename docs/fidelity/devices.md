# Fidelity: Devices

The Devices list as built, compared region by region with its boards (C650's step), after the
operator's walk W1 (2026-10-16, steps 13, 27 and 42). Read from shots of the boards and the page
side by side, in the same headless Firefox (`tests/test_board_shots.py::test_devices`), the page
fed by Save's lab (tests/test_save_v2.py's `lab`: r2's real capture as its committed golden, r3
answering and not in the manifest, r4 not answering at the last reachability read, s9 with no
driver recorded), the hourly startup check having read r2's accounts not saved and r3's saved.
Two states: the page as it opens, and with r2 and r3 ticked and the Actions menu open, ticked and
opened by real clicks as a person does. Read beside them: the operator's W1 captures 12 (nine
devices, s1 and s2 ticked, Actions open, at about half desktop width), 13 (the same at phone
width) and 29 (s1 and s2 at intent after the Mode B deploys), the screen as a person met it on
the host.

Boards: `FleetSelect.dc.html` (1440 wide) on the mockups canvas ("NMAS v2 mockups", page "7.4
Fleet"), board A, "A. Devices, one Actions menu (Save now does both), a Startup column", approved
2026-10-04 (C593); `redesign/Devices.dc.html` (1440, "Devices, with a selection") and
`redesign/DevicesPhone.dc.html` (390) on the first canvas ("NMAS redesign mockups", page
"Landing, devices, device"), the device list of NSOT_GUI_BRIEF section 13's mockup review, signed
off 2026-09-29. Board A is the later one: where the two differ, board A is compared and the first
board's region says so. `BatchDeploy.dc.html` (board B) is not drawn by this page: the Actions
menu's first row opens `/v2/devices/deploy`, the batch Apply's page (`templates/v2/apply.html`,
its own record), as the approval log's line of 2026-10-10 decided.
Shots: board A at 1440 and 1280, the first board at 1440, its phone board at 390; the page at
1440, 1280 and 390 (`devices-page-*`), and ticked with Actions open at 1440, 1280 and 390
(`devices-selected-page-*`), each phone shot also as its first screen.
Compared 2026-10-16.
Templates compared: templates/v2/devices.html, templates/v2/_devices.html, templates/v2/_onboard_add.html, templates/v2/_console_kick.html, templates/v2/_oob_source.html, templates/v2/_in_progress_panel.html, templates/v2/_setup_steps.html
Compared again 2026-11-13 (C3290, the words Python builds): `_in_progress_panel.html`'s "since" is `_macros.clock`'s, in the viewer's kept zone with its UTC instant on hover, where it drew the "21:03 UTC" modules/in_flight.py wrote (`_clock` now writes the instant). No element moves and no region's verdict moved; compared by the template's diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `91cfa028f19a4b550062b3ca43d19fe7e346b98d79c567e82e512e058f943ac9`.
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; 93120b2f): `_devices.html`'s status chip links `r.status.href` when the status names an approved plan's step (its run's home, its incident's card), else the device's page as before, and `_in_progress_panel.html`'s row draws "Open its card" to that home; nothing else in these templates moved. Shot again from this tree (`devices` and `devices-selected` at 1440, 1280 and 390; tests/test_board_shots.py's `test_devices`) and read region by region against this record's verdicts: the Status column reads "Reachable" and "Not reachable" (c4948c2c's word, drawn from the list's module, not these templates), so its row moves to a deviation for the word; every other verdict stands, the columns, filters, the selection bar and the phone layout as before. The redesign, FleetSelect and phone boards are the canvas's, not on disk, so they were not re-shot. Logged (docs/STANDING_APPROVAL_LOG.md, "Reachable, not Answering: the reachability reader's word on every screen"). Templates sha256 before: `a1fd7927fd4f5c5c313b473f252f3f7a93391813af03021feab01a16f1d848e9`.
Compared again 2026-11-25 (Stage 5 step 6; C's sentence): `_devices.html` opens the list with its one sentence (`device_list.sentence`: the devices to look at named, not answering then differing from intent; the rest counted by what is not known or not done; "Nothing known to be wrong." where nothing is, never "none is down" over devices not probed; "All N answer and run their intent." only when each does), above the selection bar; every row and control unchanged. Shot in Firefox at 1366 (two devices, not probed) and read against C's pattern; the list's box kept: logged once (docs/STANDING_APPROVAL_LOG.md, "Stage 5 step 6: the Devices list's sentence"). Templates sha256 before:
`e3eb9b8071ccbc6dce207aa54b5d68da73f15367bfb3b563cf6a78d04a568f8b`.
Compared again 2026-11-26 (Stage 5 step 6): the list is drawn as C draws a fleet, its sentence then the table, no box; the Platform column and filter say the platform in words ("IOS-XE", `platform.FACT_WORDS`), the key on hover. One deviation logged (Stage 5 step 6: the Devices list unboxed, platforms in words). Templates sha256 before:
`1dd212aa05b5f1c9aab91601062a0c91dfca2ee4947403e076a35a865af40bc2`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `984d3b752749b42669a0f70b4776fc98d12e15b8c55732c34e85df18eb202925`.
Compared again 2026-12-04 (C4452 step 6, the fork only; board setup-checklist, its C): a network with no device says so and links to its first-run step, "Add your devices", in the checklist's words (`setup_step`, templates/v2/_setup_steps.html, which joins the templates compared). Compared by the template's diff and tests/test_setup_checklist.py's render, not by new shots; no other region moves and every verdict stands.

| Region | Board | Built | Verdict |
|---|---|---|---|
| No devices yet | setup-checklist C: "Default has no devices yet. Add your devices." the link to Add device | as drawn | **deviation** (log: Board setup-checklist), from this record's boards, which draw no link there; as setup-checklist C draws it |

Templates sha256 before: `ab9eb877f3131a7c6a849407db3fb189f624af386196c6012ac0f74e43b152f2`.
Compared again 2026-12-05 (C4461, board run-pick B): the selection bar's Actions menu gains "Run commands on the (N) ticked…", after Change across the ticked, a GET to Run commands with the ticked rows (or, with every row shown ticked, the search and filters, as the menu's other rows send), asking nothing; its (i) opens How Run commands works. No other region moved. Compared by the template's diff, not by new shots. Templates sha256 before: `68508307ad7416b692fae4d60e71bac34038bb7915530fdc75f401cce0cb5960`.
Compared again 2026-12-14 (C3290): the list's notice draws its words through `times`, so an instant in them (the drained measurement's "as measured at") is drawn by the one clock in the viewer's zone, where it said "HH:MM UTC". No element moves; compared by the template's diff. Templates sha256 before: `2138d21ac8397f8f4c22127e4eb62c95077dac04666e13536e35bd462a774b9c`.
Compared again 2026-12-14 (C3290, the Drained badge's hover): a row's Drained badge says when its verdict was measured in the viewer's zone (`times_text`), where its hover said "measured 21:58 UTC". A hover's words only; no element moves; compared by the template's diff and tests/test_drained.py. Templates sha256 before: `64d996d599f2530baab353a14d8bc7a8e50095647d87814541fbd0c33e886584`.
Compared again 2026-12-14 (C3290, a planned operation's "back by"): a row's status badge under a planned operation says when it is back in the viewer's zone (`times_text`), where it said "back by ~00:27 UTC". Words only; no element moves; compared by the template's diff and tests/test_device_sentence.py. Templates sha256 before: `032c680dd80a899c0436c1d560a9127e49b270a04b12154ebbcc88c383e76304`.
Compared again 2026-12-19 (The list gains a second part under it, loaded after it (C1989): one folded line counting the switches a controller reports that no device here is, opening to a table with Its flows and Plan it in NetBox; a network with no controller draws nothing there, and an empty list's sentence counts them. Compared by the templates' diff and tests/test_devices_reported.py, not from new shots. One deviation logged (Devices: switches a controller reports that are not devices here); no other region moves.)
Compared again 2026-12-20 (Compared again 2026-12-19 (C2562, Planned in NetBox): Add device's form gains one table above its fields, the devices NetBox holds as Planned and Mercury does not hold yet, each with Use; those outside the network's part of NetBox folded under their own line, and a search past five rows. A chosen one fills the form, and a line under the table names the record. No board drew it (docs/STANDING_APPROVAL_LOG.md, "Add device: Planned in NetBox"); with nothing Planned it is one sentence. The form's own fields, order and buttons are as before. Compared by the template's diff, not by new shots.)
Compared again 2026-12-21 (C1989, part 3): the list's second part gains a second folded line, the OpenFlow switches NetBox marks that the device list does not hold, each a row in the list's own columns (its name with why it is not a device here, "OpenFlow switch via" its controller, its datapath ID, Connected or Not listed by a controller, ports up, Flows and Responses), and an empty list's sentence counts them ("has no devices Mercury signs in to yet, and NetBox marks N OpenFlow switches Mercury reads through a controller only"); with none, the sentence and every region are as before. Compared by the templates' diff and tests/test_devices_reported.py, not from new shots. One deviation logged (Devices: OpenFlow switches read through a controller only); no other region moves.
Compared again 2026-12-24 (C959): `_onboard_add.html`'s list of what Create wrote is drawn by `_preview_parts.html`'s `result_sent`, the one macro Abandon's result now draws its steps with too; the same title, list and marker, so no region moves. Compared by the template's diff and tests/test_onboard_v2.py, not by new shots. Templates sha256 before: `cb59932a55d831278f66fd515ee84be8de31d28bf4ca162b9ea85040ff04af4f`.
Compared again 2026-12-24 (C1057): `devices.html`'s header link to the Discovered page reads "Discovered devices", a place, where "Discovered" beside Add device… read like an action, with what it lists on hover; the same link, target and place, so the header's verdict stands and its row reads the new words. Words only. Compared by the template's diff and tests/test_devices_v2.py, not by new shots. Templates sha256 before: `d75e208d32f19d7dea39dcaba206d02e920a24e005ead48d74519f76563bcb8c`.
Compared again 2026-12-24 (C1985): Adopt's and Add device's platform choices name the dialect a platform's configuration is read as on each option's hover, and Adopt lists a platform blocked pending a measurement disabled with its reason, as Add device does (none is blocked today). The same select, place and choices; no deviation. Compared by the templates' diff and tests/test_v2_context_is_drawn.py, not by new shots. Templates sha256 before: `bc837f8dcc2babda392f509b1f41bccb7de4e2fdb7ce21f302cf664cc2cdba00`.
Compared again 2026-12-24 (C1241): `_onboard_add.html` leaves a record's statement to `result_parts` when the record was not written (it drew it twice then); a written record's statement is drawn as before. No producer sets `written: False` today, so nothing drawn moves; no deviation. Compared by the template's diff and tests/test_onboard_wizard_renders.py, not by new shots. Templates sha256 before: `86caf85d7b99347d6434110979366fe13928f3eb5a08f88f53900afa118db74c`.
Compared again 2026-12-26 (C704; NSOT_GUI_BRIEF section 13's review removed drag-reorder "in favour of sortable columns"): each header of the Devices table but the tick column is a button that sorts the drawn rows by its column, pressed again the other way, kept in this browser, as the Fixes list's table does (`nmas_v2.js`'s sortable tables); each cell carries the row's place in its column (`device_list.rank`: names naturally, addresses by value with IPv4 before IPv6, Status and Intent with the states needing a look first, Last measured newest first on its first press). The headers' words, the columns and the rows are unchanged. No board drew a sort; the device-list board drew the headers as plain text. Deviation, logged (docs/STANDING_APPROVAL_LOG.md, "C704: the Devices columns sort"). Compared by the template's diff and tests/test_devices_v2.py's `TestTheColumnsSort`, not by new shots. Templates sha256 before: `3c41b3286697cdbd93e951244afb5e317551c7934e9d2cd1c179da6861763093`.
Compared again 2026-12-26 (C903, request R2, an agreed design): the Status, Intent and Startup headers each carry an (i) after their sort button, opening the manual's entry for the column (docs/manual/screens/devices.md `#status`, `#intent`, `#startup`: every value it can take, what each means and how it is read; Last measured is told in Intent's). The headers' words, the columns and the rows are unchanged. No board drew them; deviation, logged (docs/STANDING_APPROVAL_LOG.md, "C903: an (i) on the Devices columns that need one"). Compared by the template's diff and tests/test_devices_sort_in_a_browser.py, not by new shots. Templates sha256 before: `472713918a5448d8bf388d1393722f0b61389a1d9511f93d97785f6792ecde19`.
Compared again 2026-12-27 (C1880): a NetBox-sourced network whose inventory has not been read yet, or whose last read failed with nothing kept, says its devices are not drawn and why, in the empty-list sentence's place, where it said the network has no devices yet; the list draws when the read lands (the refresh announces `inventory`). The same sentence, place and icon; no other region moves and no deviation. Compared by the template's diff and tests/test_devices_v2.py's render. Templates sha256 before: `b14c14e1e13022be0902a308f85e2e6c38fedc3f72dfbe791ad24aeb4954857d`.
Compared again 2026-12-30 (C1809): a row's Last measured, when a later clean drift read is its time, says so on its hover ("a clean drift read, its verdict from measurement <sha>"), where it named the measurement alone. A hover's words only; no element moves and no deviation. Compared by the template's diff and tests/test_v2_context_is_drawn.py. Templates sha256 before: `12446e40a8431955a01c4bd1f1fd5c5342de0cd52703c41114f12c4fe12eb4c9`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `20668aecb4b89572f94a548b5e59835b9e76a6ee120c5d5c954d73aea0a60610`.
Compared again 2027-01-01 (C4738, the same slice): its last adjustments (the Devices menu's one link at its foot, the interfaces card's per-row (i) gone, the re-subscribe card left for a hand) move no region further. Templates sha256 before: `06a5f29560c1b829ff40661201d2763a3677eba87271742b662ecc3664814956`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `e17ecb34430cd93fc3237390698dec37527c8497984e43eb3884304f1d9218b5`.
Compared again 2027-01-01 (C450; board devices-at-scale, A to C, self-signed): past `device_list.GROUP_OVER` (50) rows `_devices.html` draws the list as one fold per group (`device_list.groups`), its table the same macro as the ungrouped list, and the select-all box moves into the selection bar; at 50 or fewer nothing moves. Shot (tests/test_board_shots.py's `test_devices_at_scale`, NMAS_BOARDS_DIR docs/boards, Save's lab holding test_scale's 900 devices, three not answering) at 1280 and 390, beside the board at the same widths, and compared region by region: three region rows added below, each **same**. The board's shot draws its product classes unstyled (its stylesheet link points outside the folder the shot serves), so the folds' frame was compared with the board's markup, not its picture. One adjustment from the phone shot: the bar's label wrapped onto three lines, now held on one (`white-space: nowrap`). Logged once (docs/STANDING_APPROVAL_LOG.md, "Board devices-at-scale"). Templates sha256 before: `7ee5b03cbdd714fe4bea64ddb67026717aa4b061bf94d8507458bb493e4e95ab`.
Compared again 2027-01-01 (C450, the same build): each group's fold carries `data-keep`, so one a person opened stays open through the list's live redraw (C472's mechanism); an attribute only, nothing drawn moves, every verdict stands, no deviation. Compared by the template's diff and tests/test_live_details_keep.py. Templates sha256 before: `7031d9d00cd4e406c0252b99713a413085bd4b4af2965162ef678bbd953fa9bc`.
Templates sha256: `e35d6ecf5193ab7d0b5d09e939a1f33a38d40cd6a5fbb961c9464d9e07bdf2dd`

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_console_kick.html` and `_in_progress_panel.html`, each
place that draws a person (who ran a console survey, who holds a device) now draws them through
the `people` filter, by display name (the name the person set, else the part of their identity
before the "@"), in the same element and position; no region is added, removed or moved, and no
other word changes. Where the board draws an identity the built screen draws the name, a
deviation logged once for every screen (log: Display names: a person is drawn by display name
on every screen). Every other verdict stands.
(Hashed again 2026-11-08 ~20:5x UTC for C2810, for one attribute: each device row of
`_devices.html` carries `data-key`, its stable key, which the live merge matches rows by;
nothing drawn moves. Compared by reading the diff, with no new shot. Before:
`892289d969f9f894435a63812f73131f12f37f34eca238cffb70ef88b36b44d8`.)
(Before Bulk intent's row left, FC phase 2 (f3), 2026-11-02: `3b4b571f4ee3ae4a7e9511673dd6523218018c970a064aa0c629b6f1666fbece`; the menu's Change a setting on N… removed, FC1's menu now drawn but for Make a group of these N…, every other row unchanged.)
(Before board FC1's entry, 2026-11-02: `064befed489ff6fdedd7b085d4b7002d832ed1b005aff9603444275176df2829`.)

Compared again 2026-11-02 (board FC1, `FleetChanges.dc.html`, the selection bar's Actions; FC
phase 2 (f2)): the menu gains **Change across the N ticked…** with FC1's sub-line, opening the
change's form for the ticked devices (`routes/intent_layers_v2.py`); every other row unchanged.
Two deviations, logged: Change a setting on N… stays below it until (f3) retires Bulk intent's
own screen; FC1's Make a group of these N… is not built (a NetBox tag write, which needs the
network's NetBox inventory: C2304, C556). Plan a deploy for the ticked devices… and Save (N)…
are as before.

Compared again 2026-11-02 (board PS, C2274, part 1) after `_devices.html` drew a device under a
planned operation in its Status cell (`modules/planned_state.py`, one read of the network's holds
and windows for the whole list) and re-reads on a hold ending, a window declared, and an
operation's step at most once in 5 s. Shots: `planned-devices-page-1440`, `-1280`, `-390`,
`-390-first` beside `planned-board-board-1440` (`PlannedState.dc.html`, region 3), on Save's lab
with r3 held by a Reload at its wait and r4 predicted out of reach. The regions are in "Board
PS" below; no other region moved. Templates sha256 before:
`10597e1380f0255962273dbd57aef40c0c1d6ae80a1e4a554f832049821033c3`.
Hash rewritten 2026-10-23 at the Phase B merge: the run page's links name their network as `?list=` (they said `?list_name=`), and the run page's Devices link takes the page's network; no drawn text, region or control moved, every verdict stands.

Compared again 2026-10-23 (the one-decision out-of-band onboarding, boards A and D of
`docs/boards/oob-onboarding.html`): Add device's Address from is its own fragment
(`templates/v2/_oob_source.html`, now among the templates compared), drawn again when the name
changes, with a fourth source, **Out-of-band (console)**, enabled only when eligible and else
disabled with its reason and fixing link; chosen, every address field leaves the form and a
Derived line says what the review derives; Review the plan with it draws the ONE review card
(`_oob_onboard.html`, compared in `oob-run.md`) in place of the plan's review. Devices gains an
In progress list above Add device (`templates/v2/_in_progress_panel.html`, board D), absent
while nothing runs; Create's result's console offer (`_console_kick.html`) gains "Open its
newest console run's page". Compared by the templates and tests/test_oob_onboard_v2.py, not new shots;
the rows below are added, every other region unchanged.

Compared again 2026-10-22, later (C1575, board F of `docs/boards/console-ztp.html`): Create's
result draws its console offer through one macro the pending page draws too
(`templates/v2/_console_kick.html`, now among the templates compared), which names who ran the
recorded survey and, when it did not find the device blank, offers "Survey <device>'s console
again…" in place of the kick-start (a kick-start types only on a device its survey found blank).
Compared by the template and tests/test_console_ztp_v2.py's `TestTheOffer`, not a new shot; the
Console (O7) row's words below say so, its verdict unchanged.

Compared again 2026-10-22 (O7 of out-of-band ZTP, board B of `docs/boards/console-ztp.html`):
Add device's review gains a Console part under Create, a fragment it asks for as it draws
(`templates/v2/_console_offer.html`: "Kick-start through the console…" when NetBox shows the
device's console path, its absence said with why when not), and Create's result gains the
kick-start's offer for a device whose console survey is recorded; the Create form carries an id
the survey's "Use <MAC> in the plan" includes. Board E draws no console, so it is a deviation
(below). Compared by the template and tests/test_console_ztp_v2.py's `TestTheOffer`, not a new
shot: one part added under the review's foot and one under the result's; every other region
unchanged.

Compared again 2026-10-21 (C1477, the overnight run): a pending row's Intent chip reads where
its onboarding has got to, from the onboarding-progress reader's stored value as the device's
pending page reads it ("answering: ready to Verify", "ZTP: fetched its config; not answering
yet", "ZTP: no lease yet", "pending: not read yet"; the stage's summary and the probe's claim on
its hover), followed by "read <age>", the value's age; a ZTP device's address reads "awaiting
ZTP (<address>)" where it read "awaiting DHCP"; the list redraws on `pending` as well. The board
drew "not reached yet" on the chip and no age, so it is a deviation (below). Every other region
unchanged: one span added to the Intent cell and one key to the list's redraw, read from the
diff and drawn by `tests/test_devices_v2.py`'s `TestAPendingRowReadsItsProgress`, not a new
shot.

Compared again 2026-10-19 (C1346, 0e): Add device's card (`_onboard_add.html`, opened in place
above the list) joins the record, compared with board E for the first time since it was built
(the section "Board E: Add device" below); the page's own regions above are unchanged.

Compared again 2026-10-18 (the operator's walk, B; C902's agreed design, R1): the table's head
draws the select-all box the first board drew there, as C902 agreed it: "Select the <n> shown"
on its label and hover, ticking every row the search and filters show (a pending row has no
tick and is not counted), a dash (indeterminate) while only some are ticked, cleared with the
rows by Clear selection. Beyond the board: with every row shown ticked the selection is ALL
MATCHING, the bar reading "All <n> matching selected" under a search or filter and "All <n>
selected" without one, and the form carries the search and filters in place of the names, each
action resolving the devices itself (`device_list.matching`). The list has no pages (C450's
revised board owes them), so a separate "Select all <N> matching" offer across pages has no
case to draw and is not drawn. Compared by the template and the real browser
tests/test_devices_select_all.py drives (the box ticking r2, r3 and r4 under the search "r",
indeterminate with one unticked, cleared; Save opened on all matching), not a new shot: one
control in the head's first cell, where the board drew it, and the bar's words. A deviation
(below); the Selection bar's verdict stands, its words now including the all-matching lead.

Compared again 2026-10-18 (C1232): the Actions menu gains a last row under Save every device of
<network>, "Save the devices of <network> with no golden…" with its sub-line ("decided from the
network's repository; the plan names the ones left out") and its (i), opening Save's plan for
the no-golden scope (today's toolbar's "Capture devices with no golden", which P7-27 removes).
Compared by the template and the menu tests/test_save_v2.py's `TestTheNoGoldenScope` draws, not
a new shot: one row in the menu, as its neighbours are drawn. No board draws it, a deviation
(below); no other region's verdict changed.

Compared again 2026-10-16 (C532) after `_devices.html` drew the intent state from the one
function the device page draws too (`device_list.intent_state`): a new chip, "intent changed
since measured" (info colour; what moved, when, and what the measurement read on its hover), where a commit to the device's
intent, the monitoring profile or the template library follows its last measurement; the list
redrawn on intent and template commits as well; the badge colours from `_macros.html`'s one
table. Shots `devices-page-1440`, `-390-first`: r2 in Save's lab reads "intent changed since
measured by onboarding, golden changed" (its intent was committed after its onboarding golden).
The Intent region rewritten; no other region's verdict changed.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Devices current, under Needs attention; OBSERVE and SOURCE OF TRUTH groups | the same, current on this page; the groups carry the entries later boards added (Topology, Show commands, DHCP's move) | **same** |
| Top bar (first board) | the network chip, Go to device, the integrations line, Live, Assistant, the person | on the fork (C4452): the network, Go to device, In progress, the AI chip, the Assistant, Status (the integrations line and the live state in its menu) and the person, the theme in the person's menu | **deviation** (log: The fork's top bar: one Status menu, the theme in the user's menu) |
| Header | "Devices · 10" with its (i), the sub-line, Onboard devices… and Adopt a device…, each with How does this work? | the title, count and (i), the sub-line naming the network; Add device… (a card above the list), Discovered devices, Adopt a device… (a card), each operation's How beside it | **deviation** (log: Board E as built) |
| The header's How links | each beside its own button, on one row | at 1440 and 1280 the row wraps and Adopt a device…'s How does this work? lands under Add device…'s, away from Adopt (the shots); at the operator's half width (capture 12) each How stood beside its own button | **deviation** (log: Devices: Adopt's How does this work? wraps away from its button (a defect, register C650 follow-up)) |
| Views (first board) | List, Topology, Networks tabs under the header | not drawn: Topology is its own sidebar page (P.11) and the network is chosen in the top bar's picker | **deviation** (log: Devices: no List, Topology and Networks tabs) |
| Another operation's result (first board) | a banner, "Capture of 9 devices: partly done", View the result | not drawn: each operation draws its result in place on its own page, and Needs attention names what to act on | **deviation** (log: Devices: no banner for another operation's result) |
| Filters | search by name or address (rounded, padded, a search icon), Every state, Every platform | the same three, redrawing the list as typed or chosen; the search box drawn in the browser's own style (square, unpadded, no icon), unlike every other v2 field (the shots and capture 12) | **deviation** (log: Devices: the filters drawn in the browser's own style (a defect, register C650 follow-up)) |
| Selection bar | board A: a dark bar over the table once rows are ticked, "3 selected" with the names, their platform and reachability, Actions for 3 ▾, Clear selection | the first board's bar, inside the card over the rows it acts on, light: always drawn (its controls disabled until a row is ticked), "2 selected · s1, s2" (eight names, then "and N more"), Actions ▾, Clear selection; no platform or reachability summary (capture 12) | **deviation** (log: Devices: the selection bar) |
| An empty selection | not drawn (the bar appears with a selection) | "0 selected ·", a separator with nothing after it (the shots at 1440 and 1280; C901) | **deviation** (log: Devices: an empty selection reads "0 selected ·" (C901)) |
| Actions menu | Plan a deploy for 3…, Edit intent for 3…, Save (3)…, Apply the monitoring profile to 3…, each with its sub-line and its (i) | Plan a deploy for the ticked devices…, Save (2)… with its sub-line, Change a setting on (2)… (board D's own title) with its sub-line, and Save every device of Default (9)…, each with its (i) (capture 12, as the walk's step 13 named them) | **deviation** (log: Devices: the Actions menu's rows) |
| Save the devices with no golden (C1232) | not drawn | the menu's last row, "Save the devices of Lab with no golden…", its sub-line and (i) (`TestTheNoGoldenScope.test_the_devices_page_offers_it`) | **deviation** (log: Devices: the Actions menu offers Save the devices with no golden (C1232)) |
| Actions the menu lacks | Apply the monitoring profile to 3…; Save's "2 of 3 not saved now" | neither drawn: the profile's apply (`/v2/monitoring/apply`) is reached from the devices ticked on Monitoring › Coverage, and Save's sub-line gives no count from the startup check | **deviation** (log: Devices: the Actions menu lacks Apply the monitoring profile and Save's not-saved count (a defect, register C650 follow-up)) |
| Plan a deploy (board B) | `BatchDeploy.dc.html`, a page of its own | the batch Apply's page with the `intent` scope, `/v2/devices/deploy` (compared in apply.html's record) | **deviation** (log: Batch deploy (board B, signed off 2026-10-04)) |
| Select every device shown | a checkbox in the table's head | the box there, as R1 agreed it (2026-10-16): "Select the <n> shown", ticking the rows the search and filters show (no pending row), indeterminate while some are ticked; every row shown ticked, the selection is all matching ("All <n> matching selected"), carried as the search and filters and resolved by each action; no "Select all <N> matching" offer, the list having no pages (`tests/test_devices_select_all.py`) | **deviation** (log: Devices: a select-all box, all matching across pages (the operator's walk, 2026-10-18)) |
| Columns | tick, Device (name · role), Status, Address, Platform, Intent, Startup, Last measured | the same eight, in the same order; at the operator's half width (capture 12) the table runs past the card and Last measured's header reads "Last" | **same** |
| Status | answering, not answering "since 09:41" | the same chips in the reachability reader's word since c4948c2c, "Reachable" and "Not reachable", "since 18 h ago" when the reader knows it; "not probed yet" for a device the reachability reader has not read; a status naming an approved plan's step links its run's incident card (93120b2f) | **deviation** (log: Reachable, not Answering: the reachability reader's word on every screen) |
| Intent | a chip: at intent, departs, unknown, no intent | the chip, and after it which measurement it was read at ("by Save All, no change, which earned a baseline" in capture 29; "by onboarding, golden changed" here), its reason on hover; since C532 a fifth chip, "intent changed since measured", where what the measurement judged against has moved since (r2 here) | **deviation** (log: Devices: the intent state says which measurement), and since C532 (log: Devices: a fifth intent chip, intent changed since measured) |
| Startup | saved, not saved (its detail on hover), unknown | "accounts saved", "accounts not saved" (the check's detail on hover), "not checked", each with the reading's age | **deviation** (log: Devices: the Startup column names what it compares) |
| Last measured | "12 min ago" | the age, the golden's last change and the measurement's commit on hover | **same** |
| Pending onboarding | r7 with its chip, no tick, "not reached yet" | no tick for a pending row (compared by the template and tests/test_devices_v2.py's TestAPendingDevicesPage; the lab has none); since C1477 its chip reads its onboarding's progress as its page does, with the value's age, and a ZTP device's address says ZTP (`TestAPendingRowReadsItsProgress`) | **same**, and since C1477 **deviation** (log: Devices: a pending row reads its onboarding's progress (C1477)) |
| Footer | "Showing 6 of 10. Startup is the hourly startup check's last reading. A device pending onboarding has no tick." | "Showing N of M" above the table when a filter hides rows; the note adds "it compares the accounts only" and "Tick devices to plan a deploy for them (Actions › Plan a deploy for the ticked devices…)"; it names the hourly check while the rows show Save All's read-back ("52 min ago" in capture 12) | **deviation** (log: Devices: the footer names one source of the Startup column (C899)) |
| First board's selection actions | Plan a deploy… beside Actions; Add device ▾ as the primary | board A's one Actions menu replaces both, as built | **same** |
| Phone: rows | each device one line, its name and one state (Answering, Departs, Not answering) | each device a block with every column labelled (status, address, platform, Intent:, Startup:, Last measured:), as capture 13 | **deviation** (log: Devices: a phone row shows every column) |
| Past 50 rows (C450) | devices-at-scale A: the bar with "Select the 900 shown", a fold per group in the sentence's order each headed by its count, the groups to look at open, the rest closed, no sentence | as drawn: at 900 devices, three not answering, "3 not answering" open, "897 with nothing known to be wrong" closed (the fleet has no intent, so not "answer and run their intent"), the box in the bar, no sentence (shots `devices-at-scale-page-1280` and `-390`) | **same** (log: Board devices-at-scale) |
| A look group past 50 rows (C450) | devices-at-scale C: closed like the rest | the same (`tests/test_devices_groups.py`) | **same** (log: Board devices-at-scale) |
| 50 rows or fewer (C450) | devices-at-scale B: board A's list unchanged | unchanged: one table, the sentence, the head box in the header (the lab's ten devices; a search matching 50 or fewer) | **same** (log: Board devices-at-scale) |
| Phone: selection bar | pinned to the screen's foot: "3 selected", Clear, Plan a deploy… and a ⋯ for the rest | at the top of the card, scrolling with it; its Actions menu opens leftward from the button's right edge: whole in capture 13, where the bar kept one line, and past the screen's left edge in the 390 shot, where the bar wraps and the button sits at the left | **deviation** (log: Devices: on a phone the selection bar is not pinned and the Actions menu can run off the screen (a defect, register C650 follow-up)) |

## Board E: Add device (the card above the list; C1346)

Board: `OnboardList.dc.html` (board E, 1440, "E. APPROVED 2026-10-04, with ZTP's three ways in"),
its "The devices" section and the plan's line under it; the discovery list above it is board L's
(docs/fidelity/onboard.md). The card was built under the Phase 7 mode while the canvas could not
be read (the approval log's "Board E as built", 2026-10-10) and is compared with the board here
for the first time, after 0e (C1346) added Route option (3) and the Gateway's second clause. Shots
(`tests/test_board_shots.py::test_onboard_add_relayed`, on Save's lab): the board at 1440 and
1280 (`onboard-add-board-*`); the card opened from Devices by a click and ZTP chosen
(`onboard-add-ztp-page-*`, 1440, 1280 and 390), the relayed device's fields filled with "The
relay's own address" chosen (`onboard-add-relay-page-*`, 1440 and 390), its review planned
behind the relay as tests/test_ztp_relayed.py plans it (`onboard-add-review-page-*`, 1440 and
390, Create offered), and Static chosen, the control (`onboard-add-static-page-1440`: Route option
(3) hidden). Compared 2026-10-19. The 1280 shots draw what the 1440 ones do; there is no phone
board.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Entry point | Devices › Onboard devices, a page of its own, with Add a row and Paste rows (CSV)… | Add device… on Devices opens the card in place above the list; Discovered's Pick… and a retired device's Onboard it again… open the same card | **deviation** (log: Board E as built) |
| Header | "The devices", Add a row, Paste rows (CSV)… | "Add device to <network>", Close | **deviation** (log: Board E as built) |
| Rows | a table, one row per device, each with Remove; several planned at once | one device per card; Add another after its result | **deviation** (log: Board E as built) |
| Fields | Name, Platform, Role, Address source, Serial, MAC, Address / prefix, Management interface | Network (the page's, said), Name, Platform, Role, Address from, Management address, Mask, MAC address, Management interface, Gateway, Route option (3), Platform management port, Domain; each label beside its field and its message under it | **deviation** (log: Board E as built) |
| Role | the role map's template and credential profile named under the role, and The role map | "asked, never guessed from the platform: it becomes the monitoring role label, the topology icon and the NetBox role"; the template and credential source in the review | **deviation** (log: Board E as built) |
| Address source | seven ways: ZTP by MAC, by serial, by serial and MAC, discovered; DHCP, any address; DHCP reservation; Static | three: Static (in the config), DHCP (a Kea reservation someone made), ZTP (the tool reserves it and serves the config); discovered is Discovered's Pick… | **deviation** (log: Board E as built) and **later** board M (the serial ways) |
| Interface | a drop-down of the platform's interfaces | typed, its spelling checked | **deviation** (log: Board E's interface dropdown) |
| Field messages | each on its own reserved line, so a message never moves the field | each under its field; a refusal is the review's, every reason together | **same** |
| Gateway | not drawn | Gateway, "(blank: none, or the relay)": "leave blank: none when this host is on the device's subnet, the relay's own address behind a relay; any other address is refused" (the relay clause C1346's, blank derived C1439's) | **deviation** (log: Add device: Route option (3) and the Gateway's relay clause, compared with board E (C1346)) |
| Route option (3) | not drawn: board E's ZTP rows carry no route option (D4 as decided) | a select under Gateway, "None (D4)" by default or "The relay's own address", with "ZTP behind a relay only: offered when AutoInstall needs a route to fetch its config off its subnet; never a DNS server"; drawn only while Address from is ZTP (the Static shot) | **deviation** (log: Add device: Route option (3) and the Gateway's relay clause, compared with board E (C1346)) |
| Plan and Create | the plan's line under the rows ("Plan 0b3e7c21: 1 device can be created; …") and Preview r8's first-boot config, then Create | Review the plan ("A review creates nothing."), then the review in place: the summary (behind a relay its Management IP line, "ZTP behind the relay … offering option 3 (routers) …, the relay's own address …", or "with no option 3"), the configuration folded, the checks, What it does not do, Create <device> and Change the fields | **deviation** (log: Board E as built) |
| Refusals | under the field: a serial five devices report, an address another device holds | the review's reasons together above the plan; behind a relay, a gateway that is not the relay's own address, or "The relay's own address" chosen on a subnet this host is on, is one of them | **deviation** (log: Board E as built) |
| Phone | not drawn (no phone board) | at 390 each label above its field in one column, Route option (3) and its message whole (`onboard-add-relay-page-390`) | **deviation** (log: Board E as built) |
| Console (O7) | not drawn: board E has no console | the review's Console part, read as it draws: "Kick-start through the console…" when NetBox shows the device's console path, "No console kick-start: <why>" when not; Create's result offers "Kick-start <device> through the console…" once its survey is recorded, or "Survey <device>'s console again…" when that survey did not find it blank (boards B and F of `docs/boards/console-ztp.html`) | **deviation** (log: Add device: the review's Console part, compared with board E) |
| Address from: Out-of-band (console) (oob board A) | a fourth option, "Out-of-band (console): the tool types the planned address over its console", the line under it saying it is available, or why not with the link that fixes it | the same; drawn again when the name changes, "checked once the name is given" before one is; the NetBox link opens in a new tab | **same** |
| Derived (oob board A) | the address, MAC, interface, gateway and route fields gone, a Derived line naming what the review derives and from where | the same, by the form's own rule (no script) | **same** |
| The one review (oob board B) | the ONE card in place of the plan's review, no Create button | the same (`oob-run.md` compares the card) | **same** |
| In progress (oob board D) | "In progress · 2" above the list, a row each: device · operation, the step in its stepper's words, who, since, network; Open its stepper or Open its card | the same; absent while nothing runs; unreadable holds said in red | **same** |

## Board PS (C2274): a row under a planned operation

| Region | Board | Built | Verdict |
|---|---|---|---|
| The operation's device | "Reloading · step 4 of 6 · back by ~01:12", amber, linked | "Reloading · step 4 of 6 (wait) · back by ~00:11 UTC", amber, linked to r3's page | **deviation** (log: Board PS built, part 1) |
| A predicted device | "Unreachable as expected · r8 reloading", amber, linked | "Unreachable as expected · r3 reloading · back by ~00:30 UTC", linked to r3's page | **same** |
| The chip's style | a dashed amber chip | the warning badge | **deviation** (log: Board PS built, part 1) |
| The person | not in the row | on hover | **same** |
| Other rows | "Answering", the Intent column as before | unchanged | **same** |
| Phone width | the chip wraps under the name | the chip wraps inside its cell (`planned-devices-page-390`) | **same** |
| Inside the window | never red | amber until the window's end (its own device) or the end and the settle time (a predicted one) | **same** |
| Overdue | red after the time | red, "Not answering · overdue after …"; tested (`tests/test_planned_state.py`) | **same** |
| A read's hold | not drawn | drawn as before (a capture or show commands is not an operation to wait for) | **same** |
| Redraw | not drawn | on a hold ending, a window declared, a step at most once in 5 s | **same** |

**Compared again 2026-11-25 (C3601, an adoption In progress lists):** by the template diff, not
by new shots. In `devices.html`, the Adopt card's placeholder (`#adopt-card`) loads an
adoption's card when the page is opened from In progress (`?adopt_job=`): running on its
stepper, or its result, the card Adopt… already draws. Opened any other way the placeholder is
empty, as before; no region is added, removed or moved. Every verdict stands.

**Compared again 2026-12-21 (C3166, Address from's held read):** by the template diff, not by
new shots. In `_oob_source.html`, the line under Address from carries, on hover, when NetBox's
Planned devices were read (the check is now drawn from that held read, never asked of NetBox as
the name is typed); nothing drawn on the page moves, and no region is added, removed or moved.
Every verdict stands.

**Compared again 2026-12-25 (C1439, Gateway left blank behind a relay):** by the template
diff, not by new shots. Templates sha256 before: `419198acf4d50875616d291da45c0a4c041acc343940be790df1fc2b27a7b078`.
Add device's Gateway reads "(blank: none, or the relay)" in place of "(optional)", and its line
"leave blank: none when this host is on the device's subnet, the relay's own address behind a
relay; any other address is refused": behind a relay a blank Gateway is now the relay's own
address, derived and said in the review, never refused. The Gateway row's verdict stays a
deviation for its words; no region is added, removed or moved. Every other verdict stands.
