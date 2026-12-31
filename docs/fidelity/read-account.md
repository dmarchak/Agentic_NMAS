# Fidelity: Credentials › Profiles › Read-only account on the devices (board R)

**Provisional, operator review pending** (the operator, 2026-11-13: "GUI boards: approved
provisionally for initial implementation and testing (board R, …)"). The card as built,
compared region by region with board R (docs/boards/read-account.html since 2026-12-31, frames
R1 to R11, drawn 2026-11-13), first by the templates against the board's frames and the pages
tests/test_read_account_fleet.py draws (the held coverage on r2's lab, Add's preview, the
rollout's preview and run), and from 2026-12-31 also from shots: tests/test_board_shots.py
`test_read_account_card` shoots the board and the card at rest and with Add's picker open, at
1280, dark and 390 (C3533; the section at the end).
Templates compared: templates/v2/_read_account_fleet.html, templates/v2/_read_account_coverage.html, templates/v2/_read_account_op.html, templates/v2/_device_accounts.html
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `f410d027bedeaa34e478a810ca10381e3fa9cce7e63d00ba2304666a79d299f3`.
Compared again 2026-12-11 (C3586): `_read_account_op.html`'s ended rollout says each device saved away from its committed intent: its row's badge "not at its intent" and the saved config's difference in words beside it, the heading's count ("done, N not at its intent"), and the card drawn as a warning, never green, over it. The board drew no such state; an addition in words and colour, no region or control moves (log: "C3586: a rollout that saves a device away from its intent says so and is not green"). Compared by the template's diff and tests/test_read_account_fleet.py, not by new shots. Templates sha256 before: `14c027babb8abec77995dd8d50e88ef34070ce59318ebae1c653cd72f0564b79`.
Compared again 2026-12-13 (C3529): `_read_account_op.html` gains three states of the card's one place, drawn while Add's or Update's preview or commit runs as a job and when its job is gone: "Previewing the read-only account" and "Adding the read-only account to intent" (the card's heading and one waiting line, re-read when the job ends), and "No record of that job" or "It did not finish" with **Tick the devices again…** and its How does this work? link. The board drew the preview and the result in place with no wait between; these fill that place in the same card shape as the rollout's own "Planning" state (frame R5's), no region or control of the preview or the result moves (log: "C3529: Add's preview and commit run as jobs, their wait drawn in the card's place"). Compared by the template's diff and tests/test_read_account_fleet.py, not by new shots. Templates sha256 before: `fa295e49c23ad304615f977cf4bd268c91a2451703577a95f1b1ace20392c61f`.
Compared again 2026-12-19 (C3600): a stopped run's sentence says what became of the failed device by what its record holds ("<device> rolled back", "not restored by its rollback", "with no rollback recorded: its result says where it stopped"), where it always said a rollback; same place, same style, one sentence's words. Every verdict stands. Templates sha256 before: `8a681cb2d2ea77f3b857c7a686a861ba861db8e94421a0049554041a0eac27ce`.
Compared again 2026-12-20 (the card Accounts on the devices (C3861) follows the read-only account's on the Profiles tab; it is compared in read-account.md)
Compared again 2026-12-20 ((C3575): the card opens on the rollout for the one device a seed's result names. Nothing it draws moved.)
Compared again 2026-12-20 (C3427): the op card gains Carry it to the devices…'s states (previewing, the preview with each device's masked line and one fingerprint, carrying, the result per device with Carry it to the rest…, and no record), in the card's place as Add's and the rollout's are. No board draws them; logged in docs/STANDING_APPROVAL_LOG.md as a deviation from the interim modal rule. Board R's regions do not move.
Compared again 2026-12-24 (C3531): Add's result, when it committed more than one network, draws one line under the first network's rollout form for each further network, "<network> was committed too: Roll out <network>…", the button drawn as the coverage bar's Roll it out… is (a small button and its How does this work? link), which opens that network's rollout in place with the devices just committed. Board R drew one network's result; the added line follows its rollout link's own words and is one line in STANDING_APPROVAL_LOG.md, 2026-12-24. Every other verdict stands. Compared by the templates' diff and tests/test_read_account_fleet.py, not by new shots. Templates sha256 before: `3584dcebddcb34a566d67a4bd9d6f147c6fad1aa9418b309910cda4420ae4f50`.
Compared again 2026-12-24 (C3532, the logged deviation from board R's receipt link per device): on the rollout's run card each device the run reached is a link, in the same monospace, to its History, where its receipt is ("Its receipt, on <device>'s History" on hover); a device waiting or not attempted stays plain text, having no receipt; the footnote says its name opens it. The deviation is closed: the board's link per device is drawn, opening the receipt's place rather than a receipt page, which Mercury does not have for a device deploy. Compared by the template's diff and tests/test_read_account_fleet.py, not by new shots. Templates sha256 before: `c0fcdf7322096279563df3f50654c27b76e41ce0e3507209fbfcce0a93c7bf4e`.
Compared again 2026-12-25 (C1102): each submit button of this screen's GET forms (its Search) is busy on itself while its answer is out, with its own busy words ("Searching…"; tests/test_v2_busy_on_itself.py `test_c1102_every_get_form_s_submit_declares_its_busy_words`); busy words show only while an answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `ebc28f628b46156cad490457e746898cb09a49a91687eda81f350d4a118e627d`.
Templates sha256: `441e6d2585fc153af36a166dbcad730033e750d457cb0adaedfeaac4ef3c7146`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| R1: Where it is | a region "On the devices" inside the Read-only account card | its own card, "Read-only account on the devices", directly below the Read-only account card | **deviation** (log: Board R built: the coverage is its own card) |
| R1: The summary | "12 devices:" then a badge per state, then the probe's counts, "checked 40 s ago" | the same: the total, a badge per state with its count, the probe's counts, "checked" with the held value's age | **same** |
| R1: Filter and search | Search devices, Network, Platform, Result | the same four, and Search; a filtered view says "a subset: N match" | **same** |
| R1: Add the read-only account… | primary, How does this work? beside it | the same | **same** |
| R1: Roll it out… | only under an Add's result (R4) | also on the coverage's bar beside Add | **deviation** (log: Board R built: Roll it out… beside Add) |
| R1: The groups | by state, the states to act on first, "hold it at level 3" open | by state in the same order, each closed until opened | **deviation** (log: Board R built: every coverage group closed at rest) |
| R1: A device's row | Device, Network, Platform, Intent says, Device holds, Level, Last probe, Result (the probe's result) | the same columns; the probe's result a badge in Last probe, Result the account's state with why and the profile | **deviation** (log: Board R built: the probe's result beside its time) |
| R1b: 900 devices | every group closed; an open group lists its first rows and says how many are shown | the same, 50 rows, "50 of N shown: search or filter to narrow" | **same** |
| R2: Pick | All not yet (N), a network's and a platform's selects, Clear, a search, devices by network, a reason, Preview the intent change, Cancel | All not yet (N), a button per network and per platform, Clear, devices by network (a group open up to 50), the reason, Preview the intent change (busy on itself), Cancel; no search inside the picker | **deviation** (log: Board R built: Add's quick ticks are buttons) |
| R3: The preview | summary; per platform group the intent change and the lines with each line's effect, masked; the ping choice's notice; refused by name; reason and hash; Add to N devices' intent, Back, Cancel | the same | **same** |
| R4: The result and the rollout's form | the commit per network, nothing sent, recorded; Network, Canary, Wave size, Preview the rollout | the same, and each device to deploy ticked, untickable | **same** |
| R4: The rollout's preview | planned when, its hash; the summary; the canary, waves and the management-path device last with its warning; each program on expand; lines besides the account's named; send nothing; Deploy the canary, Cancel | the same; "Planned in N s" in place of "planned N s ago"; when the Topology read cannot tell, a notice says so and holds no device back | **same** |
| R5: Paused after the canary | each wave's devices and state in place, a receipt link per device, "Go on: wave 2 (1 device)" | the rollout engine (the operator, 2026-11-14): no pause unless the plan chose one; with it, "Continue the rollout", then every wave by itself; while running, the wave it is on and each device done so far | **deviation** (log: Board R's R10: the rollout engine replaces Go on and the carrier's confirm) |
| R5 to R7: Receipts | a receipt link beside each device | the card names each device's History | **deviation** (log: Board R built: no receipt link per device on the run) |
| R6: The management-path device | its warning, naming how many devices Mercury reaches through it; Deploy <device> (the management path) | its warning on the plan; no confirm of its own: the run reaches it by itself, last, after every device reached through it (dependency order); a carrier whose program is accounts and privilege lines only joins the normal waves, the plan saying so | **deviation** (log: Board R's R10: the rollout engine replaces Go on and the carrier's confirm) |
| R10: The engine's options and the stopped run | the plan's options before the confirm (a pause after the canary, off; a settle between waves); one confirm; a stop rolling the failed device back, naming the rest not started and telling the team; the preview and the run under In progress, reopenable | the same: the form's Settle between waves and Pause after the canary for my Continue, the plan's words for them, part of its hash; the stopped card naming the devices not started and whether the team was told; In progress's Open its card and Open the result reopening the card on Credentials (`ra_job`) | **same** |
| R11: Update the read-only account's lines | the coverage's Intent says column and Add's ticks naming the lines in another form; Add's preview's In another form with Update the read-only account's lines…; the update's preview (summary, each line old → new per group, the lines a deploy will send, masked), Update N devices' intent, Back, Cancel; the result "Updated in intent" with Source read-account-update | the same; a group per platform and the same change; the refused and the current named | **same** |
| R10: The probe in each device's verify | each program on expand ends with its probe (whom it signs in as, how many reads and refused commands, what is not measured); each device's state in the run with its probe's verdict | the same: `data-ra-plan-probe` under each program, its probe's hash on hover; the run's rows with "probe" and its verdict's badge, its why on hover | **same** |
| R7: Stopped | the failed device and why, the rest not attempted, Preview the rollout again | the same, "Preview the rollout again…" | **same** |
| R4b: The management path not measured | "Not offered:" naming the comparison and both operands; no Deploy the canary; Preview the rollout again…; the form's devices named by you as the management path | the same; a confirm sent anyway is refused with the same words; a named device drawn "named by you as carrying Mercury's management path", last and alone | **same** |
| R8: Probe… on a row | Probe… with How does this work? where intent names the account or the device holds it | the same, in the Last probe cell | **same** |
| R8: The preview | whom it signs in as, every command in order with what is expected, not measured and not asked with why, the hash; Probe <device>, Cancel; refused now named | the same: the probe's own preview words in one block, the hash beside the confirm; a refusal now (the backup window, a device held) drawn and the button not offered | **same** |
| R8: The result | the verdict and why, recorded on History as whom; the commands by result, collapsed | the same, with the record's file name and the proposal when a read is refused | **same** |
| C3427 | not on board R | not built | **later** a replaced read-only password reaching every device (plan-before-video 1.4) |

Compared again 2026-11-24 (C4232), by `_read_account_op.html`'s diff against this record's own
words for board R (the board's file was not on the machine, so no new shot): while the rollout
runs, the card draws the one stepper (`run_stepper`) in place of its one line of text ("Running
wave 2 · done so far: …"): a row per device in wave order, its steps with their times, a waiting
device's wave, the wave running as the last row; ended, each device's steps one level down.
Every other region is unchanged. Templates sha256 before:
`d3c622656118f7a4e6a24c5f96c65e0caa82b84fa3c77da0441451f7cd261f19`.

| R5: the rollout while it runs | each wave's devices and state in place | the one stepper: a row per device in wave order with its steps and times, a waiting device's wave, the wave running last | **deviation** (log: C4232: a change run and the rollout draw the one stepper) |

Compared again 2026-12-07 (C2842): `_read_account_op.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `591691333dab1f1d8e503611d1a934f6eddf01dd91e8380c4fcb74136f2c39d1`.

**Compared 2026-12-20 (C3861):** `_device_accounts.html`, a card of its own below board R's, has no
board. It was shot alone at 1280 and 500 (a planted fleet of 13, three accounts open); the shots
moved the devices into their names' order (edge9 before edge10) and took the amber off "on 5 of 12".

| Region | Board | Built | Verdict |
|---|---|---|---|
| Accounts on the devices (C3861) | none | by account: the count and how many to look at, search, then each account closed with how many devices hold it, its level and what differs from intent | **deviation** (log: C3861: Accounts on the devices.) |

**Compared again 2026-12-31 (C3533), from shots:** board R moved into docs/boards/read-account.html
(the reports folder's copy, unchanged), and `test_read_account_card` shot it at 1280 beside the
card on tests/test_read_account_fleet.py's lab (one device, r2, not yet): at rest (R1) and with
Add the read-only account… pressed (R2), at 1280, dark and 390. No template changed, so the
templates' hash stands. The regions above were compared again against the shots: every verdict
stands, and the shots show two things the templates could not.

| Region | Board | Built | Verdict |
|---|---|---|---|
| R1: The bar at 1280 | Search, the three selects and Add the read-only account… on one line, the card as wide as the board | the card sits in the settings column, narrower than the board's: the search and two selects on one line, Every result and Search on the next, Add and Roll it out… on a third; same controls, same order | **deviation** (log: C3533: board R from shots) |
| R2: The picker's shape | a flat form: the sentence, Tick:, the devices table, the reason, the buttons | the op card's labelled parts (What, Tick, Devices, Reason), the same words and controls in each, How does this work? as the card's icon | **deviation** (log: C3533: board R from shots) |
| R1, R2: Dark | not drawn | the card and the picker in the dark tokens, every badge readable | **same** (no frame to differ from) |
| R1, R2: At 390 | not drawn | the bar's controls wrap one or two to a line, the picker's parts stack their labels above their content, nothing runs past the card | **same** (no frame to differ from) |
