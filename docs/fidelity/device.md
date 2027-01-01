# Fidelity: the device page, its shell and its actions

The device page as built (the shell: crumbs, header, Actions menu, tabs; and each action's card
in place of the tab), compared region by region with its approved boards, after the operator's
walk W1 (2026-10-16, which ran Capture on s2, the Mode B deploys on s1 and s2, Persist and
Reload… on r6 and the rotation on s1 from this page). The tabs' contents are the tab records
(`tab-overview.md` and the rest). Read from shots of the boards and the page side by side, in the
same headless Firefox, each card opened as its control opens it (the menu row clicked, or the
control's own htmx request into `#tab-body`), each confirm clicked, the result arriving in place
by the job's announcement where the operation is a job (`tests/test_board_shots.py::test_device_page`,
`test_device_deploy`, `test_device_rotate_persist`, `test_device_seed`, `test_device_restore`,
`test_device_revert_retry`, `test_device_retire`). Each test feeds the page from its action's own
tests: test_capture's lab (r2's REAL configuration and committed intent, the read replaced by r2
with `load-interval 30` on Gi2, `tests/test_device_capture_v2.py`); the deploy and restore labs
(`tests/test_device_deploy_v2.py`'s `deploy`, `tests/test_device_restore_v2.py`'s `history`, on
test_profile_apply's lab), their device path spied as those tests spy it and held until the
running card was shot; test_persist_screen's lab with the rotate tests' fakes
(`tests/test_device_rotate_v2.py`'s `rot`); the seed lab (`tests/test_device_seed_v2.py`); the
intent-ops lab with a rollback block on change A (`tests/test_device_revert_retry_v2.py`); the
retire world (`tests/test_device_retire_v2.py`). The fixtures hold r2 (r5 for Retire), not the
boards' r3, and no reachability reader, so the header's chip reads "Not probed yet"; the deploy
and restore results are the spy's receipt, not a device's. Read beside them: the operator's W1
captures 02 (the shell on s1: "Answering since 18 h ago", the sub line, Actions and its (i)),
09 (Capture s2 as its golden, nothing to confirm), 27 and 28 (the Mode B deploy's card on s1,
top and bottom) and 31 (Rotate s1's credential), at about half desktop width.

Boards: on the first canvas ("NMAS redesign mockups", page "Landing, devices, device", the device
page signed off 2026-09-29 with NSOT_GUI_BRIEF section 13, the spike approved 2026-09-30):
`redesign/Device.dc.html` ("Device page: r3, Actions open", 1440) and
`redesign/DevicePhone.dc.html` ("Phone: r3", 390); `redesign/PersistRunningHelp.dc.html` (page
"Services", "Persist running: the stepper, and How it works open", 1440) and
`redesign/DeviceRoleEdit.dc.html` (page "Device dashboard and role (proposed)", 1440, proposed,
never signed off). On the second canvas ("NMAS v2 mockups"): page "Device actions on v2" (boards
1 to 7 signed off 2026-10-02, 8 to 12 on 2026-10-03, 6 revised 2026-10-04 to the one stepper):
`DevCapturePreview` (1), `DevCaptureResult` (2), `DevRotateHeld` (3), `DevCapturePhone` (4, 390),
`DevDeployPreview` (5), `DevDeployResult` (6), `DevSeed` (8), `DevRestore` (9),
`DevRestoreResult` (10), `DevRevertRetry` (11), `DevRetire` (12; its last card is
`retired.html`'s, not compared here), `HoldTakeover` (R26, approved 2026-10-04) and
`DeployExpected` (C506, approved 2026-10-06); page "manual": `ActionsMenu.dc.html` (board 7,
every action row with its (i)); `RevertChoose`, `RevertRun` and `RevertRed` (page "Phase 2:
Revert by reload", approved 2026-10-07). Built here: every board but HoldTakeover, the three
Revert by reload boards and DeviceRoleEdit (each a **later** row below).
Shots: `device` (board 1440 and 390; page 1440, 1280, 390), `device-menu` (board 1440; page 1440,
1280, 390), `device-capture` (boards 1440 and 390; page 1440, 1280, 390), `device-capture-result`
(board 1440; page 1440, 390), `device-capture-moved` (1440); `device-deploy` (board 1440; page
1440, 1280, 390), `device-deploy-expected` (board 1440), `device-deploy-ready`,
`device-deploy-running`, `device-deploy-result` (board 1440; page 1440, 390),
`device-deploy-rolledback` (1440); `device-rotate-held` (board 1440; page 1440, 390),
`device-rotate`, `device-rotate-result`, `device-persist` (board PersistRunningHelp 1440),
`device-persist-result` (1440, 390); `device-seed-menu`, `device-seed` (board 1440; page 1440,
1280, 390), `device-seed-result` (390); `device-restore-choose`, `device-restore` (board 1440;
page 1440, 1280, 390), `device-restore-before`, `device-restore-running`,
`device-restore-result` (board 1440; page 1440, 390), `device-restore-moved` (1440);
`device-revert-menu`, `device-retry`, `device-retry-ready`, `device-revert` (board 1440; page
1440, 390), `device-revert-result`, `device-retry-none` (1440); `device-retire-refused`,
`device-retire` (board 1440; page 1440, 390), `device-retire-result` (1440).
Compared 2026-10-16.
Compared again 2026-10-18 (C1268, an A): the Deploy and Re-apply cards' result headline badge
draws `c.rollback_badge` where it drew the literal "Rolled back"; for a rollback that restored
the device (`restored`, `nothing_to_undo`) the words are the same, so the boards' rolled-back
result (board 11) is drawn as before; for one that did not, the badge names its state
("Rollback incomplete", "Rollback not read back", "Rollback failed", "Rollback not
attempted"), which no board draws: the deviation is a line in STANDING_APPROVAL_LOG.md. Every
other region unchanged: one expression in each of `_deploy.html` and `_restore.html`, read
from the diff.
Compared again 2026-10-18 (C1273, a B): Capture's result for a device that departs from its
committed intent is amber, its chip "Recorded; departs from intent" ("Recorded; intent not
compared" where intent was not compared), where board 2 (`DevCaptureResult`) drew green
"Recorded" over r3 departing by one line: green over a partial, which CLAUDE.md forbids and
which `preview_confirm.capture_result` already calls "partial". A capture at its intent is
drawn as the board drew it. The deviation is a line in STANDING_APPROVAL_LOG.md. No template
changed: the level and chip come from `device_actions.capture_result_card`.
Templates compared: templates/v2/device.html, templates/v2/_actions_menu.html, templates/v2/_status.html, templates/v2/_drained_badge.html, templates/v2/_capture.html, templates/v2/_deploy.html, templates/v2/_attribution.html, templates/v2/_rotate.html, templates/v2/_persist.html, templates/v2/_persist_effect.html, templates/v2/_startup_effect.html, templates/v2/_seed.html, templates/v2/_restore.html, templates/v2/_revert.html, templates/v2/_retry.html, templates/v2/_retire.html, templates/v2/_diagnose.html, templates/v2/_held_banner.html, templates/v2/_declare_drill.html, templates/v2/_op_saved.html, templates/v2/_planned_restart.html
Compared again 2026-11-05 (the main session, H16's gate): `_diagnose.html`'s "not offered"
`<details>` gains `data-keep` (C472: a live region's details keeps its state across a redraw),
an attribute no region draws; every region reads as before.
Compared again 2026-11-06 (P1b, C2606 and C2608): `_actions_menu.html` draws the changing rows
(Plan a deploy…, Restore from…, Remove lines (Mode B)…, Rotate credential…, Persist, Run a
privileged command…; and for a host Capture and Seed intent… too) greyed with "Not offered:
<why>" on hover and for a screen reader, and the menu's note names the state ("router is
observe (the device's local config context): nothing that changes it is offered"), only for a
device NetBox's config context marks observe-only or whose kind is host. A managed device's
menu is unchanged, row for row and word for word: every region below reads as before. No shot
was taken (tests/test_board_shots.py draws no observe-only device); compared by the template
and the menu tests/test_inventory_entry.py renders. The greyed rows are board 11's own pattern
for Revert and Retry; no board draws an observe-only device, so the state is a deviation, a
line in STANDING_APPROVAL_LOG.md. Templates sha256 before:
`3b2f0b7c4c55bc7cb018c02d6312ef9591e101e6b453f5c0a1564dc89bd299a6`.
Compared again 2026-11-07 (C2700, the operator's direction "make the deploy preview show
nesting visibly (indentation preserved in THE PROGRAM)"), by the template:
`_deploy.html` draws The program through `_macros.html`'s `program_lines`, the same lines in
the same `op-diff` block, each line inside a section led by a guide per level (│, CSS
generated content on an empty span, `.op-nest`), so a flat program is seen before the
confirm; each line's text is the program's bytes, leading spaces and all
(tests/test_unmodelled_children_depth.py). Restore's program is drawn as before. No board
draws a guide: a deviation, the line "Device: the deploy program draws a guide per level" in
STANDING_APPROVAL_LOG.md; the region "Deploy: The program" below says so. No other region
moved. Templates sha256 before:
`0336b633b878443964c6e90d21c8ad87d09aa90bcef690660692fc9374bb0d01`.
Hashed again 2026-11-11 for C2992 and the operator's work order from the Lab 9 sitting
(2026-11-10: "the capture picker default and re-confirm; 'Differs from intent' says NetBox
changed; the OVS preview shows its transaction and 'already as intended'; Retire on observe
devices says what it does; credential profile slug as a dropdown"; at the sitting, of Retire…
on the router and the 2960: "the button should say what it does"). Two templates moved.
`_actions_menu.html`: the Retire… row carries its own words on hover (its title, which a screen
reader reads as its description; the row's name stays "Retire…":
"Sends nothing to <device>: takes it out of management in Mercury's records and, where NetBox
writes are on, in NetBox's record of it. Its preview lists every change, and what survives and
where, before anything is done."), and on an observe-only device or a host the menu's note
adds "Retire… is offered: it sends nothing to <device>, and changes Mercury's records and,
where NetBox writes are on, NetBox's record of it."; a managed device's menu draws the same
rows and the same note as before. `_retire.html`: the card opens with a part "What Retire
does", above Why: nothing is sent to the device (and, on an observe-only device or a host, why
Retire is offered all the same); what changes in Mercury's records, with how many steps are to
do; NetBox's record of it in the plan's own words, with what the plan says it does not do
there; what survives and where. Every other part of the card is as compared. Compared by
reading the templates against board 12 and the card tests/test_device_retire_v2.py renders,
with no new shot (tests/test_board_shots.py draws no observe-only device); one deviation,
logged; the regions "Retire: what it does" and "Actions menu: Retire…'s own words" below.
Templates sha256 before:
`b5ba864e07ec64d0e41b26d8650f1e7914d58ffc3cfd69d0191e5ad31ae2bf38`.

**Hashed again 2026-11-11 for the operator's request of that day** ("While the run is in
progress, a page refresh offers 'Re-subscribe r7's telemetry' again. While a device is held by
a run, its actions must be disabled, saying 'running since <time>, by <who>', with a link to
the run."). `_actions_menu.html`: while a run holds the device (`in_flight.held_action`, the
hold the server refuses by), a second note under the menu's first says "<device> is held:
<run> running since <time>, by <who>. Nothing that changes <device> is offered until it ends;
reads stay offered." with **Open the run**, and every row that would change the device (Plan a
deploy, Capture, Seed intent, Restore from, Remove lines, Revert, Retry, Rotate, Persist, Run a
privileged command, Reload, Verify again, Re-key, Retire) is drawn greyed as an observe-only
device's rows are, "Not offered: <run> running since <time>, by <who>" on hover and to a
reader; Check drift now and Diagnose stay offered. With nothing held the menu is as compared.
`device.html`: the menu's container also listens for `in_progress` (a job's start), so the
rows grey and return without a reload; nothing drawn moved. Boards 8 to 12 draw no held
device: **deviation**, logged in STANDING_APPROVAL_LOG ("Device: the Actions menu greys every
changing row while a run holds the device"). Compared by the template diff and the menu
tests/test_held_actions.py draws, not a new shot. Templates sha256 before:
`1446343d05a0120b023505e25335e77b4d5fe5d97fa2aa0e8a831a9e0536567f`.

**Hashed again 2026-11-11 for where a run opens** (the operator, that day: "4. The result
opens on the device page for now; once the incident page exists, 'Open the result' goes to the
incident's URL."): `_actions_menu.html`'s "Open the run" takes its address from the one macro
that builds it (`run_href`, `_macros.html`), which gives the address it had. Nothing drawn
moved. Templates sha256 before:
`e5b302368775fadbc20a282051698820047a780a5f325a737f3ef7a95e6ee774`.

**Hashed again 2026-11-11 after the operator's test of the held actions on the host** ("1. The
held notice moves OUT of the Actions menu into a banner under the device's name, across the
page: 'r7 is held: <run> since <time>, by <name> · Open the run'. The menu keeps only its
items, greyed, each with a SHORT reason on hover. Move the menu's general explanation ('Every
action runs here…') to the ⓘ next to Actions."). `device.html` gains one region between the
device's name and the tabs, `#device-held`, which draws `_held_banner.html` (compared from
this hash on): while a run holds the device, a warning banner across the page, "<device> is
held: <run> since <time>, by <who> · Open the run"; nothing while it is free; read again on
`device_holds` and `in_progress`. `_actions_menu.html` loses its two paragraphs (the held note
of the hash before, and "Every action runs here…", now the manual's Actions section behind
the (i) beside the menu); a greyed item's hover is "Not offered: held by <run> since <time>".
An observe-only device's or a host's state note stays in the menu. Boards 8 to 12 draw the
menu with its first paragraph and no banner: **deviation**, logged in STANDING_APPROVAL_LOG
("Device: the held notice is a banner under the device's name"). Compared by the template
diff and the page tests/test_held_actions.py draws, not a new shot. Templates sha256 before
(without `_held_banner.html` in the list):
`9dbd158eb1321bc0b62b8f8daa6eaca0a876fc738918cdab42622d01a945de41`.

**Hashed again 2026-11-11 for Declare a fault drill…** (the operator's decision of that day,
built ahead of the evening's rehearsal): `_actions_menu.html` gains one row after Diagnose…,
always offered, opening `_declare_drill.html` (compared from this hash on) in place of the
tab, op `declare_drill`. Compared region by region with the incident page's board, section I1,
and the operator's words for the card, as tests/test_fault_drills.py renders it; no shot
(tests/test_board_shots.py has none of it yet): the table "Declare a fault drill… and its
card" below. Templates sha256 before (without `_declare_drill.html` in the list):
`a531441334dc4c48d11f06cae02ea99a262c2dbfc120276991f664b25d03ae8d`.

**Hashed again 2026-11-12 for End the fault drill** (the operator's overnight item 9 of that
day): while a drill is open on the device, `_actions_menu.html`'s fault-drill row reads "End the
fault drill (until HH:MM)", one press, in place of Declare a fault drill…, and greys Declare a
fault drill… with why when the drills cannot be read; `_declare_drill.html` draws the end's
answer where it draws the declaration's; `device.html`'s menu re-reads on `fault_drills`. No
board draws an early end: the two regions are rows in the table "Declare a fault drill… and its
card" below, each a deviation logged in STANDING_APPROVAL_LOG ("End the fault drill"). Every
other region as compared; compared by the templates' diff and the pages
tests/test_fault_drills.py draws, not a new shot. Templates sha256 before:
`90dbaf2c170cfd5ed895d9a2c75cbaa98093cac47300709390dde8727c0e221d`.
Templates sha256 then (local times' included): `696230d49ded8a36a9d9b793cc251d94e42dcdb3ba8d7d908d5d4a9fc9989c16`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_capture.html`, `_persist.html` and `_diagnose.html`, the capture's recorded and measured times, the golden's time, the save's time and a busy device's diagnosis start are `_macros.clock`'s: the viewer's own time, the zone named once on the screen, the UTC instant on hover, in the same element and position; nothing else moves. Compared by the templates' diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `82f488b184b6275ca53f8b1212f51bde13fe2ce43644fe27f86837595b756202`.

**Hashed again 2026-11-12 for C3166 slice 3's first piece** (the operator's plan, approved
2026-11-12: "a new drained reader: the device header (every tab) and Devices"):
`_drained_badge.html` draws what the drained reader holds, re-read on that reader's own
announcement (`nmas:drained`, where it re-read on the reachability reader's), and its hover adds
when the verdict was measured ("; measured HH:MM UTC") and, after a failed newer measurement,
that it is the last good one. Nothing visible moves (the badge is drawn only while a device is
measured drained, and the measurement is switched off, C552); the hover's added words are a
**deviation**, logged in STANDING_APPROVAL_LOG ("The device header, Devices and Neighbours draw
what two readers hold"). Every other region as compared; compared by the template's diff and
the pages tests/test_drained.py draws, not a new shot. Templates sha256 before:
`82f488b184b6275ca53f8b1212f51bde13fe2ce43644fe27f86837595b756202`.
Slice 3 alone hashed `6449d7c91a908c1e9944b2721ad2b052581eab8940ebee268bdb32b98293600a`; over
local times (above), the two changes touch different templates, and the merged set hashes:
Compared again 2026-11-13 (C3290, the words Python builds): the Actions menu's reasons said to a reader (`_actions_menu.html`'s screen-reader text) and the fault drill's refusals (`_declare_drill.html`) are drawn through the `times` filter (routes/v2.py), so the instant a hold's or a drill's words carry is `_macros.clock`'s, in the viewer's kept zone; the hovers keep the instant. `_status.html`'s "since" draws its age words on the server (`age_words`), where it drew the raw ISO instant until the page's script ran. `_restore.html`'s restore points name their moment through `times`, where they drew the commit's time cut to minutes with no zone named (modules/device_actions.py `_moment_words` now writes the instant). No element moves and no region's verdict moved; compared by the templates' diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `d16937fb2cdf9f2ed3fbaf1fa346987b2d6d90a01ff01f29ca6dc6777767d4be`.
Compared again 2026-11-13 (C3405, the operator's GUI note: "Declare a fault drill: "The expected fault" is typed free text. Make it a choice … with an optional detail field. Required-field errors use Mercury's inline message, not the browser's bubble."): in `_declare_drill.html` the card's first field, "The expected fault", is a select in the same place, its options every row of self-healing's Fix kinds card (`fault_drills.fault_kinds`, from `heal_page.KIND_LABELS` and `FIXED_KINDS`) and "No fault (testing the drill itself)", with a new "Detail (optional)" text field beside it, in the same filter row as the minutes and the reason; the form is `novalidate` and nothing in it is `required`, and a press with no fault chosen is answered in place with "Refused: …" under the choice (its field marked invalid), where nothing was drawn but the browser's bubble. Board I1's free-text field: **deviation**, logged in STANDING_APPROVAL_LOG ("A fault drill's expected fault is a choice"). No other region moved; compared by the template's diff and the pages tests/test_fault_drills.py and tests/test_fault_drill_in_a_browser.py draw, not a new shot. Templates sha256 before: `784f8c6353f9559ab42e7c9d117ecf940931170a03cc8ee69395a81ee696213e`.
Compared again 2026-11-13 (the operator's approved rule, "raw UTC anywhere left"; C3290): `_diagnose.html` draws a hypothesis's claim, its next step, an evidence line and a step's words through `times` (routes/v2.py), so an instant the lost-stream runbook writes ("put back at …", `modules/heal/diagnose_stream.py`, which wrote "20:05 UTC") is `_macros.clock`'s, in the viewer's kept zone with the UTC instant on hover. No element moves and no region's verdict moved; compared by the template's diff and its render (tests/test_heal_diagnose_stream.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `431c5a484cd9a9ebce57246f724403422ff6a7c240311458900703e6285bd696`.
Compared again 2026-11-15 (C3715): every person a record names is drawn by display name (the
`people` filter; the heal run card's By, the held banner's by, a run's step lines); no element
moves and no region's verdict moves. Compared by the templates' diff
(tests/test_actors_drawn_by_name.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md,
"Records name people by display name on every v2 screen (C3715)"). Templates sha256 before:
`ff90b75c0cdf442995324183d0aa6b892cb584552a27919a1226f13ea72a2c93`.
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; 93120b2f and c4948c2c): `_status.html`'s chip reads "Reachable" with the probe said on hover ("It answers Mercury's reachability probe (a ping, or a connection to its SSH port), checked …"), where it read "Answering" (c4948c2c), and a chip naming an approved plan's step links its run's home, its incident's card (`href`), as `_held_banner.html`'s Open the run does (93120b2f, a plan's run drawn on its incident's card); nothing else moved. Shot again from this tree (`device` at 1440, 1280 and 390, `device-menu` and `device-capture` at 1440, 1280 and 390; `planned-device-r3`, `-r4`, `planned-devices`, `planned-reload-card` and `planned-topology`; tests/test_board_shots.py's `test_device_page` and `test_planned_state`) and read region by region against this record's verdicts: the Header's chips row's Built moves (the word) and stays a deviation for its own reason, the word logged once for every screen; every other verdict stands. The redesign and device boards are the canvas's, not on disk, so they were not re-shot. `test_device_page` stopped at its capture result (`#device-op` never took `op-ok` within 30 s), so `device-capture-result` and the deploy, rotate and later shots of this record were not retaken; their templates did not change in these two commits (registered by the debt pass as a test row, its one measurement the class `#device-op` takes when the capture job ends). Logged (docs/STANDING_APPROVAL_LOG.md, "Reachable, not Answering: the reachability reader's word on every screen"). Templates sha256 before: `433674cf9db165859f1c3c3b08c3744807d119504457916747946a9d8792d51e`.
Compared again 2026-11-24 (C4234, no screen names a register row): `_diagnose.html`'s note on the ping says "never said to pass or fail until it has a capture", where it added ", C2414". Words only: no element moves and no region's verdict moved; compared by the template's diff, not by new shots (owed in the full pass, docs/FAST_LANE_DEBT.md). Logged once (docs/STANDING_APPROVAL_LOG.md, "C4234: no screen names a register row or a plan section"). Templates sha256 before: `f57540c266f45081095cd027c4e1fe1ceaa9968b8e5870911ec63b75386b18b1`.
Compared again 2026-11-24 (C3716, the operator's Part C review, 2026-11-14: "its top should
say ..."): Persist's preview leads with its bottom line in its What part: "Saves <device>'s
running config to startup, ...", the startup read's "Startup gains N lines (and loses M), so it
boots what <device> runs now" with its lines (moved up from its own part, "What saving changes
in what it boots"), then "Nothing else on <device> changes."; the commands sent and the reads
after them are under Show the commands, collapsed. A part moved up into What and one collapsed:
a deviation from the device-actions mockup's order, logged once (docs/STANDING_APPROVAL_LOG.md,
"C3716: Persist's bottom line first"); compared by the templates' diff and
tests/test_device_persist_v2.py (its browser walk included), not by new shots. Templates sha256 before: `16b825275d10d0abb64a51945372c4de049ef80fe4ebcc305ba94fe018dd00cb`.
Compared again 2026-11-24 (C3716's fix forward): the collapsed Show the commands carries its
keep key (`data-keep`, C472), so a live redraw leaves it as the person left it; no element
moves. Templates sha256 before: `8c0323603032999430fcbc16d5478dc91c85708f1f667bc7ffdc5c3047d3ef70`.
Compared again 2026-11-25 (Stage 5 step 5, slice 1; the operator's GUI pick of 2026-11-25: C): `device.html`'s title is the page's own type at C's 30 px, where it was in code type; `_overview.html` opens with the device's one sentence (`device_page.sentence`: whether it answers and how it stands against its intent, then the checks that need a look, those not known yet and those not checked), and its two cards are sections, side by side, a hairline above each and no box. Shot in Firefox at 1366 and 500 (r2, not probed) and read against C's device page: the title, the sentence and the sections as C draws them; C's kind beside the title, its as-of line, its facts above the tabs and its other sections (intent against what it runs, recent changes) are not drawn: deviations, logged once (docs/STANDING_APPROVAL_LOG.md, "Stage 5 step 5, slice 1"). Templates sha256 before:
`9651b4b1c6053939170074a03807f43cedd3504317b483576cce9774f9c0147c`.
Compared again 2026-11-26 (Stage 5 step 5, C's head): the platform in words and the model sit beside the device's name in its title, muted ("r2 IOS-XE · C8000V"), each one's source and the platform's key on hover; the line under the title keeps the address, the account and the network. Shot in Firefox at 1366. One deviation logged (Stage 5 step 5: the device's kind beside its name). Templates sha256 before:
`e7b3c511235ad58f52900489f0a1bd303f5c247da2a66435b545c8bf1cd2c660`.
Compared again 2026-11-29 (the operator's cost diet, C4388; board interface-actions): on the Intent tab, `device.html` draws the Interfaces card (`_interfaces.html`) under the document's section, outside it, when the tab is not editing; the card's regions are compared in tab-intent.md. Nothing else on the page moves and no region's verdict here moved; compared by the template's diff, not by new shots. Templates sha256 before: `1b6c565c5f8d8356610c742b7e149ecf1fb282f13a29c736fa0440e8ee28d834`.
Compared again 2026-12-03 (C4452 step 3 batch 1, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 1"): the Actions menu's "Remove lines…" and "Accept new host key…", the deploy card's and capture's removal words ("Remove lines"), the host-key card's title and result, and "emergency access backup" on Rotate, Retire and Reload. No control or region moves; the rows below that quote the old words (Mode B, Re-key…, the break-glass record) read in the new ones, each a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `a70a96066854de34915964afd99b5186d6647c39f49f5ca217aed8c46bd0b8a9`.
Compared again 2026-12-03 (C4452 step 3 batches 2 and 4, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2", "The fork's words, batch 4"): "saved config" where it said "golden"; "Start intent from saved config…" where it said "Seed intent…"; "fleet snapshot" where it said "baseline"; "Save running config" where it named the action Capture. No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `d6a8e8d1c8c5308df70e5b3c5e6dec57308d2c2c48270fbf07efbdef143080bd`.
Compared again 2026-12-03 (C4452 step 4 part 1, the fork only): the ten operation cards that drew an Operands part and a Checks part (Save running config, Accept new host key, Persist, Deploy, Retry, Revert, Retire, Rotate, Start intent from saved config, Restore) draw one part, Details, in their place: a disclosure whose summary is the checks' count, holding "Acts on" (the operands) and "Checks", closed while every check passes and open on arrival while one fails (`op_details` in `_macros.html`). Retire's Export link for a failing emergency access backup check is its own part, What next, after it. Every other region, the foot and its bound hash included, is unchanged. The rows below that name an Operands or Checks region are a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "The fork's Details, step 4 part 1"); compared by the templates' diff and the persist card pressed in Firefox (tests/test_device_persist_v2.py), not by new shots. Templates sha256 before: `d85b02f1512d9f290b19d7e22bb3c81b12aff11e3f224eefb078270e6aab80fb`.
Compared again 2026-12-04 (C4452 step 7, slices 7a to 7d, the fork only; board device-header, docs/boards/device-header.html, signed off under the Phase 7 mode: docs/STANDING_APPROVAL_LOG.md, "Board device-header"). Shot from this tree in Firefox beside the board at 1280 and 390 (tests/test_board_shots.py's `test_device_header`: `device-header`, `-more`, `-activity`, `-ask`) and read region by region. The header: Plan a deploy… and Save running config are buttons beside More, offered and greyed by their rows' rules, More holds the rest (Start intent from saved config…, Restore from…, Remove lines… and the rest, in their groups): **same** as board A. The buttons carry their help in words ("How does a deploy work?", "How does saving the running config work?"), as every control outside a card or menu does (tests/test_v2_layout_in_a_browser.py's context rule), where the board draws none, so the actions take their own row under the device's name and its address, one line at 1280, where the board puts them at the title's right: **deviation** (logged with the board). At 390 the two buttons, their help and More stack, where board C wraps the three on one line: the same deviation. The tab bar: five tabs, Overview, Configuration, Activity, Performance, Inventory, a view a tab holds drawing that tab chosen (Logs under Activity, Neighbours and Ask under Overview): **same** as boards A and D. The command bar at the foot of every view ("r2 ›", the command, Run): **same** as board A, Run busy on itself with its help in words and "Saved sets and recent reads" beside it, which the board does not draw: **deviation** (logged with the board: the Ask card's saved sets and recent reads keep a way in). The rows below that name the Actions menu, the eight tabs or Ask the device as a tab describe the page before this step; their regions are these. Slice 7d, board device-op (docs/boards/device-op.html, signed off under the Phase 7 mode; docs/STANDING_APPROVAL_LOG.md, "Board device-op"), shot beside it at 1280 and 390 (`device-op`, Declare a fault drill…'s card, opened from More, by `test_device_header`; the board draws Save running config's, an example: the layer is the region compared, the card inside it is unchanged): an operation's card over the page, the tab dimmed behind it and left as it was, the card at the top of the window with the page's margin around it, its own Cancel or Close at its head: **same** as board A. At phone width the card is a sheet filling the window, no frame: **same** as board B (the shot is the whole page, so the page below the window shows past the sheet's foot; in the window the sheet is all there is). The board's "the card scrolls inside the window when it is taller than it" is the layer's own scroll: **same**. A card at its own address, or a page reopened on a running operation, is drawn in the tab's place as before: the rows below that compare a card in the tab's place describe that drawing. Templates sha256 before: `7829a15aa86f47cb83e5f9f158e7db87a20d706eb50e3678189a0e3274e52fa3`.
Compared again 2026-12-08 (C3833, a read runs beside a hold): `_diagnose.html`'s preview note says a read takes no hold on a device, one another operation holds is read beside it, and no operation is refused by a read, where it said each device is held while it is read and a held one is skipped. Words only; no region moves, and every verdict is unchanged. Compared by the template's diff, not a new shot. Templates sha256 before: `a2b2eef0111b69ee2174215f4e547d70fbb111b92056abd6e14c667d87b18f9e`.
Compared again 2026-12-13 (C3082, Capture's record as a job): `_capture.html`'s reading state also draws a record's wait, after the confirm, in the same card, its stepper on the record step: "Reading <device>'s running configuration again, and recording it as its saved config only if it is the one you confirmed", where the confirm's button stayed busy until the result replaced the card. The result, its regions and its controls are as before, drawn from the job's route. Board C drew the preview and the result with no wait between; a state added in the card's one place, no region or control moving (log: "C3082: Capture's record runs as a job, its wait drawn in the card"). Compared by the template's diff and tests/test_device_capture_v2.py, not by new shots. Templates sha256 before: `006177689d93afd6e19f46817b200d80ccf142ea59596d1b7c424feb4f224797`.
Compared again 2026-12-14 (C3067, the third runbook offered to a person): `_diagnose.html`'s "What is wrong" offers a third choice, "A telemetry stream is lost from <device> to its collector", in the same radio group; chosen, its target part is headed "Which streams" and says, in one muted line, that every subscription the device's intent declares is read on it and its collector's side on Mercury's host (no select: the runbook takes them all), and "What it reads" gains one row, Mercury's host, above Loki's. Artboards I and J draw two choices; the third is built in their pattern, a **deviation** logged in docs/STANDING_APPROVAL_LOG.md. Every other region's verdict stands. Compared by the template's diff and the card tests/test_heal_diagnose_v2.py draws through the route, not a new shot. Templates sha256 before: `5e4cd7b822fe9e3d5a06ee426554b0e8c8240eabe57aa2a53bb4e1a2c8718d3c`.
Compared again 2026-12-14 (C3290): the header's Drained badge draws its words through `times`, so "since <time>" is the one clock's in the viewer's zone, UTC on its hover, where it said "since 21:58 UTC". No element moves; compared by the template's diff and tests/test_drained.py. Templates sha256 before: `7f5e4d8478f2e7eefda97cb21f5fa4b33ce15fbd491ddf0f98fbf46b26a82f66`.
Compared again 2026-12-14 (C3290, the badge's hover): the Drained badge's hover says when its verdict was measured in the viewer's zone (`times_text`), where it said "measured 21:58 UTC". A hover's words only; no element moves; compared by the template's diff and tests/test_drained.py. Templates sha256 before: `802d1fdf223c20e98df9b634bd783284f5633c2aa35470113b69a614bcb8c678`.
Compared again 2026-12-14 (C3290, a planned operation's "back by"): the header's status badge and the Reachable tile under a planned operation say when the device is back in the viewer's zone (`times_text`; the tile's words through `times` when it draws no "since"), where they said "back by ~00:27 UTC". Words only; no element moves; compared by the templates' diff and tests/test_device_sentence.py. Templates sha256 before: `e664ede9bdff344e65968862cb46f7756088315da986e4ac009c8b4f83cdbb09`.
Compared again 2026-12-18 (C3163): the running cards of a deploy, a restore, a rotation and a reload (`_deploy.html`, `_restore.html`, `_rotate.html`, `_reload.html`) draw their one stepper as the operation's stages (the operator, 2026-11-12: "The stepper shows FIVE stages ... Apply the same five-stage pattern to every operation's stepper"), each stage its mark, sentence and time, its steps one level down, where the Stepper board (2026-10-02) drew the steps across in one row. The steps, their words, waits and times are unchanged under their stages; Verify again stays its two steps. A deviation from the board, logged in docs/STANDING_APPROVAL_LOG.md; compared by the templates' diff (an argument to `one_run` each) and the HTML tests/test_reload_v2.py and tests/test_job_stepper.py draw. Templates sha256 before: `f2abfe2e2ac0a5e22d6828d63857da3d1e218ee3513197d6771838738ea8e98a`.
Compared again 2026-12-19 (C3084): a diagnosis's reads are its own (kept with the diagnosis, never a Show commands run of their own on History), so `_diagnose.html`'s running card says "Its reads are this diagnosis's own, each opened from the step that made it, never runs of their own on History", where it said "Its reads are runs on History › Reads as they land", and its finished card's links read "its reads, run N", where they added "on History › Reads"; each still opens the run's own page. Words only, no element moves; compared by the template's diff and the HTML tests/test_heal_diagnose_v2.py draws. Templates sha256 before: `addc78229ab41eec656228f35b2fe5431d000d05155db7ba7929187ca01b872d`.
Compared again 2026-12-19 (C2871: every Keep it: add it to intent opens Keep device in place of the Intent editor, its link and its words alone changed (the drift card's, the drift row's, a security proposal's). Keep device's card says what the last drift check found since the saved config; refused where that check found the device changed since it, it offers Save running config… as its primary in place of Read it again, with the check's time; any refusal, and nothing to keep, keeps a way on (Edit intent…, Save running config…). Save running config's result gains Keep device… first under What next. No new kind of element: the cards' own buttons and links. Compared by the templates' diff and the HTML the tests draw, not by new shots: deviation (log: Keep it types nothing))
Compared again 2026-12-20 (C3177, C4592, C3163: a deploy, restore or reload opened from History draws its own card from its record, without What next, and the banner over it says no start time when the record has none. Retire's result stays on the page until it is closed, where the page reloaded over it in a moment; its steps stand under stages. No other region moves. Retire's result was shot at 1440 and looked at; the rest compared by the template's diff and tests/test_history_opens_kept_runs.py.)
Compared again 2026-12-20 (Compared again 2026-12-20 (C60): on a run's result card, the Recorded part gains one muted line under its words, saying the device and its neighbours are watched for ten minutes after (log: C60: a run is watched for ten minutes, and its record says by what.). The preview and every other region are untouched; compared by the template's diff, the line in the same element and style as the card's other muted lines.)
Compared again 2026-12-20 (Compared again 2026-12-20 (C3177: a credential rotation opened from History after it ended draws the same result card from its own record, its sentence said of then, without What next and Still true, which are for the person who has just pressed the button. A card reached as the run ends is unchanged. Compared by the template's diff and tests/test_history_opens_kept_runs.py, not by new shots.))
Compared again 2026-12-20 ((C2739: the way back from a held save): the Actions menu offers Revert intent… with no rollback behind it (Retry still says why it is not), a held save's result draws "What next" with Persist… and Revert intent…, and a revert that followed no rollback draws it with Restore intent…, each in the shape board device-actions 11 gives a rolled-back result's two ways out; logged 2026-12-20. Compared by the templates' diff and the rendered cards; every other verdict stands.)
Compared again 2026-12-20 ((C2739, the same day): Revert intent… is greyed with the reason while the device is held or only observed, as every changing item is. Nothing else moved.)
Compared again 2026-12-20 ((C2739, the same day): the Revert card's list of commits says each one's time in the viewer's zone, its UTC on the hover, where it drew git's ISO text. Nothing else moved.)
Compared again 2026-12-20 ((C3575): Start intent's card has a Read-only account part (what the first intent gains, already there, or why not), between Reproduced and Device-owned, and its result offers Deploy it and check the account… before Plan a deploy…, when one was added (log: C3575, 1: Start intent from saved config adds the read-only account, with no box to untick.) (log: C3575, 2: the seed's result offers the rollout on that one device before Plan a deploy….). Compared by the templates' diff and the rendered cards; every other verdict stands.)
Compared again 2026-12-20 ((C3177's last): an onboarding Verify's row on History opens a card on the device's page once the device is in the inventory, `_onboard_run.html`, which `device.html` names whole because it has no fragment route of its own: board DevCaptureResult's result-card frame holding board M's Verify result words (What happened with what did not run, What phase 2 did, Recorded with when and by whom in the viewer's zone and by name), no What next (log: C3177: an onboarding Verify's kept card on the device page). Shot beside DevCaptureResult at 1440, 1280 and 390, onboarded and stopped (tests/test_board_shots.py `test_device_onboard_kept`) and looked at; the tab, the header and every other card are untouched.)
Compared again 2026-12-21 (C3166, no page load waits on a source): the device page opened with `?op=rekey` or `?op=retire` draws that card's starting slot ("Reading the key <device> answers with now…", "Planning the retire: reading NetBox and DHCP for <device>…"), its heading the card's own, busy, which asks the card once the page has drawn, as Reload's and Capture's starting slots already do; the card it draws is the one the Actions menu's row opens, unchanged. No board draws a starting slot; it follows the boards' op-card pattern. Nothing else moved.
Compared again 2026-12-21 (C3166, the same for Deploy): the device page opened with `?op=deploy` draws Deploy's starting slot ("Planning the deploy: rendering <device>'s committed intent against its last capture…"), its heading the card's own, busy, asking the card once the page has drawn; opened at the lines left on the device (`focus=removal`), its swap scrolls to them as the Actions menu's Remove lines… does. The card it draws is unchanged. Nothing else moved.
Compared again 2026-12-21 (C3166, the same for Performance): the device page opened at `?tab=monitoring` draws the tab's slot, one busy line ("Reading <device>'s dashboard from Grafana…"), which asks the tab's own route with the dashboard and range the address chose once the page has drawn; the tab it draws is the one pressing Performance draws, unchanged. No board draws the slot. Nothing else moved.
Compared again 2026-12-24 (C3128): Diagnose's running card draws the diagnosis's steps on the one stepper above its sentence, the step it is in and each before it, redrawn as each is written (`nmas:device_progress`, as Reload's running card is); its heading, its sentence and its result card are unchanged. Board H draws the running card as its sentence alone; a deviation (log: "C3128, Diagnose's running steps"). Compared by the template's diff and tests/test_heal_diagnose_v2.py, not by new shots. Templates sha256 before: `13ee86e01a415e80b575bf39577192ff70176b87dfcce8dab576c2d7e901047b`.
Compared again 2026-12-24 (C915): `_capture.html`'s What sentence ends "Read" and then the stamp, whose own words are "just now", where "Read just now" was the stamp's words, so the age ticker, which rewrites a stamp's words as it ages, left "…as you. 2 min ago". The same sentence and place; words only, no deviation. Compared by the template's diff and tests/test_device_capture_v2.py, not by new shots. Templates sha256 before: `41747c7b3fe1017786b1588bcbb84c84b8a67e462c3e5ad66bbb2eaadbbe0075`.
Compared again 2026-12-24 (C1363): a comment in `_actions_menu.html` only, Reload's card "judges its gates, each by name" where it said "six gates" (P.14's six and the SSH host key are judged). Nothing drawn moves. Templates sha256 before: `cda6375484fece7cc3716b8249d8b1da26af270557cb57c883131e37854bd188`.
Compared again 2026-12-24 (C2740): Restore's result says its save to startup in What happened, the line Deploy's result says ("Saved to startup after verify.", a held save's words with the decision it waits on, a save not made with Persist), drawn by one include, `v2/_op_saved.html`, now among the templates compared; it was said only when not made, among what did not happen. A deviation logged (docs/STANDING_APPROVAL_LOG.md). Compared by the templates' diff and tests/test_held_save.py, not by new shots. Templates sha256 before: `8fcadd6fdf0361643ca509e845092d53cb14a04b34a3808be34e4518173d2a3b`.
Compared again 2026-12-24 (C2719): each program line inside a section is drawn with the guide the deploy card draws (`program_lines`, C2700: a `│` per level, generated content before the line's own leading spaces, never its text), in the batch Apply's and the combined deploy's previews (`apply-program`, no line mark) and in Restore's program; a flat program draws as before. Nothing else moves; no deviation. Compared by the template's diff and tests/test_unmodelled_children_depth.py, not by new shots. Templates sha256 before: `e9e345fe7133e9c9b0a567fb4acb179a449edff2a4aa7fc716e1d343571ac688`.
Compared again 2026-12-24 (C2800): `_deploy.html`'s Expected effects part draws, after its unread note, the planned window the apply declares before its push and the far end of each link in committed intent (or why they cannot be told), in the part's own note type; no region moves and every verdict stands. Compared by the template's diff and tests/test_expected_effects_plan.py. Templates sha256 before: `821287a0d6fe5444e6967655f4abe56d0b87dc47a8c28d735e35393751c1c525`.
Compared again 2026-12-24 (C985): `_actions_menu.html`'s Remove lines… asks its card with `menu=1`, so the answer with nothing removable is a menu item only where the menu pressed it; nothing drawn moves and every verdict stands. Compared by the template's diff. Templates sha256 before: `898ea245661925845ffd7faeb724776999d2746cbc7ae7a2a7e7ccfe9374f56c`.
**Compared again 2026-12-24 (C337):** the Revert card's Which change part draws one muted line under the commit chooser when it lists a subset, "The 20 newest of <device>'s intent commits are listed; older ones are in History.", and the commit a rollback undid, when older than those, is listed after them and stays the default; the board drew the chooser alone (a deviation, logged in docs/STANDING_APPROVAL_LOG.md); every other region as recorded. Templates sha256 before: `9be6f51fd2b0d59f7b8a2f16f73dfb06b41f2de053f15bba483a8ca21feeb676`.
Compared again 2026-12-24 (C3127, the interim UI rule "a status notice is a banner, not menu text", the recommended option taken under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md "C3127"): an observe-only device's or a host's state ("<device> is observe (…): nothing that changes it is offered. Retire… is offered: …") leaves the Actions menu's top and is a muted banner under the device's name, in the held banner's region (`_held_banner.html`, `#device-held`), which now also redraws on the inventory's key; the words are unchanged, and the menu keeps only its rows. No board region drew the state; the held banner's place and shape are the operator's of 2026-11-11. Compared by the templates' diff and tests/test_device_retire_v2.py, not by new shots. Templates sha256 before: `3a1de16fc3498287a83d76d4f8903f6d070bf72c12f3c4997939f536639efce1`.
Compared again 2026-12-25 (C1455, C1456): the Restore chooser's moment older than the saved config now says what choosing it takes back ("Takes back N later saves of its saved config, the newest <time> (<commit>): what they changed returns to this moment's; lines they only added stay (merge-only)"), a muted line under the moment as the other notes there are, and the preview's What part says the same under its summary. Every other region as compared before; no deviation from board 9 (the chooser's notes were muted lines under a moment there too). Templates sha256 before: `b26998ff8002ff920b2780315a85b331859dcdc8b5a415619b7f7c27560e1c7d`.
Compared again 2026-12-25 (C1201): Seed's result, whose Still true part says a deploy to the device stays blocked (a line its template does not model), draws Plan a deploy… greyed in What next, its reason on hover and to a screen reader, where it offered the deploy beside the words saying it was blocked; reproduced, the deploy is offered as before. One control's state in its place; no region moves. Deviation logged (docs/STANDING_APPROVAL_LOG.md, "C1201"). Templates sha256 before: `f5d1e97055e030bbbc5e2f64e3720cc3bb474f8a990dc556b9e5cccef7e2ad65`.
Compared again 2026-12-25 (C1275, words only): `_restore.html`'s authorised lines, read from a receipt from before reasons were kept, draw each line with "no reason recorded (a receipt from before reasons were kept)", where they drew an empty `<code></code>:`; a line with its reason draws as before. No region moves; every verdict stands. Compared by the template's diff and tests/test_deploy_result_says_saved.py, not by new shots. Templates sha256 before: `d642fac591b53ea2a4951db747cef306aacb913db25ae125f7bf0b2a7435ec74`.
Compared again 2026-12-25 (C1786, words only): Deploy's program paragraph and its What say a program whose lines are not all changes as the plan's changes with the program's length as their context ("1 change (3 lines with context): exactly these, in order", the operator's words), where they said "Exactly these 3 line(s), in order"; a program whose every line is a change draws as before, and the confirm still names the lines sent. The Deploy: The program region keeps its verdict (a deviation already logged); its words are a further logged deviation (log: Deploy › the program's count: C1786). Compared by the template's diff and tests/test_p3_wizard_draws_the_program.py, not by new shots. Templates sha256 before: `9e4300e0223da5c80cfd20cb13f34c412f40cb16d256c59cbae7cc1936129d80`.
Compared again 2026-12-25 (C1283): Deploy's program part draws, under each dangerous line's reason box, how often the line was authorised on the device before ("Authorised on s4 before: never.", or how many times and by whom last, with the last reason; unreadable receipts said, never read as never), the board's "Authorised on r3 before: never" drawn at last; and, among the program's notes, which verify runs after the push and why ("Verify after the push: QUICK, because …"), the board's Verify scope operand drawn as a note; and Deploy's result names its program's hash beside whether it matches the confirmed one ("(program <first 12>)", the whole on hover). The Deploy: The program and Operands regions keep their verdicts, deviations already logged; these are a further logged one (log: Deploy › the preview's verify note and prior authorisations: C1283). Compared by the template's diff and tests/test_p3_wizard_draws_the_program.py, not by new shots. Templates sha256 before: `9c02f051f3bb80854f7731f00f6dfb0c150012d39c0ad6fe70f2bc66adcba29b`.
Compared again 2026-12-25 (C1820): the deploy card's Where the added lines come from gains a group before Not from this edit for each departure the deploy restores, "Restores a departure captured <time> (<source>): N line(s) the device had before and has lost since" (or "in today's read"), its lines under it; those lines leave Not from this edit, which now holds only lines an earlier edit left undeployed. Deviation (log: C1820: a restored departure named as one); every other verdict stands. Compared by the template's diff and tests/test_deploy_layer_provenance.py's `TestADepartureIsNotAnOlderEdit`, not by new shots. Templates sha256 before: `809ccadf8ce698f830a16df0af73aa40365229c2005ede19c44e3c7452b54478`.
Compared again 2026-12-25 (C4666): Revert's, Retry's, Retire's, Restore's and Diagnose's cards hold one request slot, as Deploy's has: the form that reads the card again when a person changes a choice is dropped while a request is in flight on the card (`hx-sync="closest .op-card:drop"`), and the confirm or run replaces whatever is in flight (`:replace`), so a confirm pressed before a re-read answers is drawn. Attributes only; nothing drawn moves and every verdict stands. Compared by the templates' diff and tests/test_v2_swaps_never_silent.py, not by new shots. Templates sha256 before: `c23cd13e90ffd1ab916a4e4cc59d113899a46f09b3850e219154f7660d279cc3`.
Compared again 2026-12-25 (C1857): Capture's Record, when a shrunk structure asks for a reason, is drawn disabled until the reason box holds text and offered as it is typed (Deploy's own `data-needs`, nmas_v2.js `drawDeploys`), and its note adds "Record is offered once your reason is typed above."; the button keeps its element and position, nothing else moves. Every verdict stands. Templates sha256 before: `e865fa351e9b7455e4b3507604e954dc93cfe8d2e9139b99822d659e0771fc22`.
Compared again 2026-12-25 (C984): Deploy's What part, on a device the last drift check found changed, draws a warning after its summary: the device has changed since its saved config (the drift run's own words and time), the plan is computed against that saved config and the deploy reads the device again before it sends, sending nothing if it still differs, and "Save <device>'s running config…" beside it opens the capture card in place (a deviation, logged in docs/STANDING_APPROVAL_LOG.md "C984"). A device the run found unchanged draws nothing new. Every other verdict stands. Templates sha256 before: `e40b06c910c3e38985c5ef9a4348e9ba8fce493cbbade5a1c2c2381cad0975ab`.
Compared again 2026-12-25 (C1157): Seed's result draws "Show what was committed" under Recorded, which opens the intent commit's change in place by History's own commit window (`v2.history_commit`, masked, its lines scrolling inside its box), where the card named the commit only (a deviation, logged in docs/STANDING_APPROVAL_LOG.md "C1157"). Nothing else moves; every verdict stands. Templates sha256 before: `33d0dda10b2e88da14adbbee901e1820c67e7af9e56da609298fcbaeaf64c376`.
Compared again 2026-12-25 (C1210): Capture's The difference, on a read whose only difference from the saved config is comment lines, adds a sentence after "From <device>'s saved config now.": only comment lines differ, a comment changes nothing on the device, and recording keeps them as the device holds them; the result's What happened adds that only comment lines differed and the commit says so (`Comments-Only: <device>`) (a deviation, logged in docs/STANDING_APPROVAL_LOG.md "C1210"). Words inside existing paragraphs; nothing moves, every other verdict stands. Templates sha256 before: `89987c8ba791c4d1f7197608053daaf6442198435400530cf4264f891fe9a072`.
Shot 2026-12-29 (C2583, Diagnose…'s card): tests/test_board_shots.py `test_diagnose` shoots `diagnose` (the card opened from the Actions menu, `?op=diagnose`, its sources stood in) and `diagnose-ran` (the card after Run, the diagnosis's result read back) at 1280 (the board's width) and 390, beside board heal-to-intent's artboards I and J; compared region by region. **The card (I):** the card spans the tab with Cancel at its head, where I draws a dialog beside the menu: the device-operation card every Actions row opens (logged: "H16's Diagnose… card"); What is wrong offers the third runbook, the lost telemetry stream (logged with C3067); the labels sit in the card's left column as every operation card's do; the reads table and the read-only note are I's. **The result (J):** the hypotheses, their evidence and the next step as J draws them; the diagnosis's devices are the recorded run's (the fixture's), not J's. Two defects the shots showed, fixed in this change (C4684): the result's meta line had no inset and sat on the card's edge, and the help mark touched Open in History. Nothing else moves.
Compared again 2026-12-29 (C4684): `_diagnose.html`'s result meta line carries the class `op-sub` (inset as the card's other parts, `static/css/nmas-v2.css`), and the comment before Open in History ends ` #}` so the space before the link is kept; no word, region or control changes, every verdict stands. Compared by the `diagnose-ran` shot at 1280 and 390 and tests/test_v2_layout_in_a_browser.py `TestADiagnosisIsInsetInItsCard`. Templates sha256 before: `a6529296b1e1f840c169cbd7b44fdcff64af3bd4a2874261adf38701d23e80e2`.
Compared again 2026-12-31 (C901, the operator's walk W1): the Show commands help link names its operation in words, "How does Show commands work?", never its page's slug; the words only, nothing placed moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `58ddd513d89bf59b7b6adb815010574de7367bc1a7c9ba36e220dcbb0abd86b5`.
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `1db5d267bdc0c63f87bf0b5e77fe50b9691374547c3099f742e9ecec684348a6`.
Compared again 2026-12-31 (C1361, board planned-restart, docs/boards/planned-restart.html, signed off under the Phase 7 mode: docs/STANDING_APPROVAL_LOG.md, "Board planned-restart"): the Actions menu gains Declare a planned restart… after Reload…, and its card, `_planned_restart.html`, now among the templates compared, opens in the operation slot. Shot from this tree in Firefox beside the board at 1280 and 390 (tests/test_board_shots.py's `test_planned_restart`: `planned-restart-card`, `-declared`, `-ended`) and read region by region: the card's lead, the far ends covered, how long, why, the new host keys box and its button match the board's A to C; the declared answer with End the window now matches D; the ended answer matches E; at 390 the length's choices wrap and the End form stacks, as the board's phone. Two deviations, logged in the board's row: the form names no end time (it would go stale while the card is open; the answer names it), and Close sits in the card's head where the board drew Cancel beside the button, as every operation card's. The shots drew the declared answer's person by the address recorded; the card draws both its names by display name (the `people` filter, C3715), as the banner above it does, the words only. Templates sha256 before: `42dec93b05ba5d1384d45fa74d19dbef0b2ff5884912b06898d6c3a873357e5b`.
Compared again 2026-12-31 (C3717, board device-more, docs/boards/device-more.html, signed off under the Phase 7 mode: docs/STANDING_APPROVAL_LOG.md, "Board device-more"): `_actions_menu.html` draws the More menu's items in five groups, each headed by the question it answers (Change what it runs; Undo a change; Startup and sign-in; Restart it; Check and test it), Retire alone after the rule; every offered item and Save running config carry when to use them on hover. Shot from this tree in Firefox beside the board at 1280 and 390 (tests/test_board_shots.py's `test_device_more`: `device-more-open`) and read region by region: the headings, their order and each group's items match A; greyed items stay where the board's B draws them; at 390 the menu matches C once C4731 was fixed (the first 390 shot showed the menu running off the screen's left, anchored to the More button's right edge, a defect before this change; it now opens from the button's left, the screen's width at most). One deviation, logged in the board's row: each offered item keeps its (i) How does this work? beside it, which the board left out. A hover's words are no picture: tests/test_actions_menu_groups.py reads them. Templates sha256 before: `58aba12488c32c097a2ceff04728563e78d29434937fc2f3db9be392acf13228`.
Compared again 2027-01-01 (C4737, the operator's walk: the list named an "Intent tab" where the device page draws a Configuration tab): every link and sentence this record's templates draw that named the device's Intent tab now names it by the label the page draws, "Configuration tab" (the tab's address, `tab=intent`, is unchanged); words only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `9f7e1fa7b212c9c9988a5ba6a6bd6cb8b2f4494456733d9bcdf42a28c1aaf583`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): in `_deploy.html`, `_capture.html` and `_actions_menu.html` the "How does this work?" beside each button or menu row is gone; each card's header keeps its one link, now naming every operation the card offers (opened, the side panel lists them), the two page buttons share one link after them, and the More menu has one at its foot. A **deviation** from the boards these screens were built to, each region otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py, not by new shots. Templates sha256 before: `9831b25f78c52c60f91ed0b08f9874cd8672b4d76a24a5e07442c434400044f7`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `ca5fbb72ce2dc22773d5ef00b7e5e41bf41aa0c9d3d243eadea3be5e6a17077a`.
Templates sha256: `530a1dc4bc15a5478bc0b0c5d4128dd49ca6945c346b59ceb2e1a5e8cb5db68b`

**Hashed again 2026-11-12 for the reopened card's banner** (the operator's F1 smoke test of r3,
"no "Reopened" label"; his words of 2026-11-11, "Your run, started 13:01"; C3162, C3122, and
C3121's one time zone; and "A self-heal is never "by <person>" or "started by you"", C3161):
`device.html`'s banner above a card the page reopened says whose run it is and when, "Your run,
started <time>" (another person's: "<name>'s run, started <time>"), and ", finished <time>
while you were elsewhere" once it has, each time the page's clock element (the viewer's zone,
UTC on hover), where it said "Reopened: started by you at HH:MM UTC" or "Finished at HH:MM UTC,
while you were elsewhere; started by you". A self-heal's card says who it is by itself, once
("by Mercury's self-healing · policy set by <name>"), so it carries no banner. Board C's
"Reopened" chip: **deviation**, logged in STANDING_APPROVAL_LOG ("A reopened card's banner
says whose run it is"). No other region moved. Compared by the template's diff and the pages
tests/test_in_flight.py, tests/test_run_outcomes.py and tests/test_heal_stages.py draw, not a
new shot. Templates sha256 before:
`61e0ce89028786ad01347c2e77a133efd1c6a86c0137bb16719dc4aa6b35be89`.

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_capture.html`, `_retire.html` and `_diagnose.html`,
each place that draws a person (who a capture was recorded by, a retirement step's words naming
who kept a host key, who a diagnosis was started by or asked for on demand) now draws them
through the `people` filter, by display name (the name the person set, else the part of their
identity before the "@"), in the same element and position; no region is added, removed or
moved, and no other word changes. The cards' "You are a verified person: <name>" check names
the person the same way (`device_actions`). Where the board draws an identity the built screen
draws the name, a deviation logged once for every screen (log: Display names: a person is
drawn by display name on every screen). Every other verdict stands.

**Compared again 2026-11-05 for H16's second part** (board H's amendment, artboards I and J),
by reading the artboards against `_diagnose.html` as tests/test_heal_diagnose_v2.py renders it
(no shot: C2583): Run is replaced by "<device> is in diagnosis dg-… (started … by …);
Diagnose… is offered when it ends" while a device the plan reads is in one (I's amendment
note: **same**); a hint from an alert or a can't-fix row that matches no offered adjacency is
said on the card (no board draws it: it is the subset saying so); Can't reach's hop table
(J's right) is drawn above the steps, its ping "not interpreted" where J reads "0 of 5 ·
fails" (**deviation**, under the log line "H16's Diagnose… card", its text amended as the
report proposes); Open in History opens the device's History tab on the kind Diagnoses and the
diagnosis's day, in its own network, where J's link names History (History reads the active
network only: the same deviation's line); the device page reopens a running or unread
diagnosis as it reopens every job card (C537; no board draws a reopened Diagnose card: the
reopened badge is board C's). The table's rows "One diagnosis per device", "Can't reach's
path", "The result's controls" and "Diagnose… on an alert's card" are written again below.
Templates sha256 before: `20e2078c26ed7a66598677f7499cd2fc7f1e5456a2c30d7e3b9ee7505b2e7560`.

**Compared again 2026-11-05 ~11:4x UTC for H16** (board H's amendment, artboards I and J): the
Actions menu gains **Diagnose…** after Check drift now…, always offered, opening its card in
place of the tab (`_diagnose.html`, op `diagnose`), which joins the templates compared. Compared
by reading the artboards against the rendered card, region by region, in "Board H's amendment,
artboards I and J (H16)" below; no other region moved. Templates sha256 before:
`49fac3323a4ab8c9875d0401423029cd5f35973e1d8df21c400cf316f9ec42b9`.

**Compared again 2026-11-03 ~05:3x UTC for C2336** (the operator's sessions 7 and 8: "Check drift
now" on the device's Actions menu and the drift row's Open…): the Actions menu gains **Check drift
now…** after Verify again, always offered, opening its card in place of the tab as every row's
card opens (`_drift_check.html`, op `drift_check`: what it reads, what will not happen, its
**Check drift now** busy on itself, the result in place); the drift card's What to do gains "Read
it again" first, opening the same card. Compared by reading against the device-actions boards'
menu and op-card pattern: one row, one card in the pattern, no other region moved. A deviation,
logged in docs/STANDING_APPROVAL_LOG.md ("C2336's Check drift now") and PHASE8_PLAN 19.1: no
board draws this row or card; built in the boards' own op-card pattern. Templates sha256
before: `835af3d490d19c0f3fad66a24769261a067892ff9224cdb6148d21e1430f81b5`.

Compared again 2026-11-02 (C2283, board FC's 22.1 (6)), by the template: the deploy preview's
"Where the added lines come from" (`_attribution.html`, C867's, which no deploy board draws)
gains a group per committed intent layer the device takes, "From the intent layer tag
blind-lab (<commit>): N line(s)", above the monitoring profile's, each layer's lines measured
by the render, never guessed (tests/test_deploy_layer_provenance.py). Board FC4 names the layer
on each line ("from tag blind-lab, layer commit 5a1e2f0"); a group a layer is the same
information in the shape the profile's lines already take. With no layer nothing is drawn, so
no region's verdict moved. Templates sha256 before:
`885cd8a00e19bcc08e199e20fd50844260128eb71bf863c0e0f11462cdaa6433`.

Compared again 2026-11-02 (C2268, PHASE8_PLAN 21), by the template: the Actions menu's wrapper
binds `data-editing` to whether it is open, so a live redraw is held while a person has it open
and happens once it closes (tests/test_live_refresh_holds.py, in a real browser). Nothing drawn
changed; no region's verdict moved. Templates sha256 before:
`3516941bcca531f4e8129aef428c8165fa4afb64513f3d9fb1fe9ffcfeb6bb31`.

Compared again 2026-11-02 (board PS, C2274, part 1) after `_status.html` drew the planned state
(`modules/planned_state.py`): under a running operation, "Reloading · by … · step 4 of 6 (wait) ·
back by ~…"; predicted out of reach by another device's operation and not answering,
"Unreachable as expected · r3 reloading · back by ~…"; either amber and linked to the page whose
card is the operation's; past its time, red, "Not answering · overdue after r3's reload". It
re-reads on a hold ending, a step and a window declared. Shots: `planned-device-r3-page-1440`,
`-1280`, `-390`, `planned-device-r4-page-1440`, `-390` beside `planned-board-board-1440`
(`PlannedState.dc.html`, region 1). The regions are in "Board PS" below. Templates sha256
before: `f799e90a3804314f0582cd2272760dfe3e78e5794f29bc9a567dc9974ea5059d`.

Compared again 2026-11-01 (C2280, the operator's finding 4), by the template: the Actions menu
gains **Verify again…** after Reload…, offered only while the device's last reload ended not
verified and otherwise drawn greyed with its reason (Re-key's pattern); it opens the Reload
card's Verify again offer in place. Board 7's ActionsMenu draws no such row: **deviation**,
logged in STANDING_APPROVAL_LOG. No other region changed. Templates sha256 before:
`4b1ab5edd8ed8c7cb0bfba61f5bdd899778c09280be6c6cb2bc84dd407b9adb5`.

Compared again 2026-11-01 (C2239, the overnight brief's item 1), by the template: the Actions
menu gains **Re-key…** after Reload…, offered only while Mercury holds a refused SSH host key
for the device and otherwise drawn greyed with its reason (Revert and Retry's pattern), and
the menu re-reads on `host_keys`. Board 7's ActionsMenu draws no Re-key row: **deviation**,
logged in STANDING_APPROVAL_LOG. No other region changed. Templates sha256 before:
`46f57eb3cb54da3c7f2c90636527e71f2d925b2fecd91b903c20215fb29f3ac2`.
(2026-10-29: `_deploy.html` gained the Change record part, compared with board CR in
docs/fidelity/change-record.md; its form an id, and the foot's note one sentence. Before:
`d33226f1c5dcfd1480130867aeb6b874a88b21b8498264c6c72db31eee13b94d`.)

Compared again 2026-10-16 (C537, C540) after `device.html` gained the line a reopened card
carries and `_rotate.html` its running card's and held preview's changes (C540's words, and
the held preview's redraw carrying when it was drawn, `since`), beside a third board on the
second canvas (v66, page "C537/C538: In progress, Finish the job, the top bar"):
`Reattach.dc.html` (board C, 1440: the confirm's words, the running card reopened, the result
reopened), drawn and counted as signed off by the agent under the Phase 7 mode. Shots:
`reattach-running` and `reattach-result` (1440 and 390, beside `reattach-board`) from
tests/test_board_shots.py `test_in_progress`; `device-rotate-held`, `device-rotate` and
`device-rotate-result` from `test_device_rotate_persist` again at 1440 and 390 (the held card
redrawn by a deploy hold's release still draws a fresh preview: no rotation ran meanwhile).
Five regions added below (the confirm's words, the running card reopened, the result reopened,
a card freed by a rotation, Finish the job); no other region's verdict changed.

Compared again 2026-10-16 (C886) after `_persist.html` gained its part "What saving changes in
what it boots", drawn by the new `_persist_effect.html` (now among the templates compared):
`device-persist` shot again at 1440 and 390 beside PersistRunningHelp, r2 answering with r1's
real pair, one logging line changed in running. The Persist region rewritten and its part
recorded as a region of its own; no other region's verdict changed.

Compared again 2026-10-16 (C923) after the part's lines, certificate files and the "not a
difference" note moved into the macro `startup_lines` in the new `_startup_effect.html` (now
among the templates compared), so that Adopt's card draws them with the same drawing; the
leading sentences stay `_persist_effect.html`'s. The part rendered in ten states (reading,
failed, a refused list, no startup, the same with two files, one file listed and one not,
gains and losses with two files, gains only, losses only, a missing file only) before and
after: every byte the same. `device-persist` shot again at 1440 and 390 beside
PersistRunningHelp: the part as its region says. No region's verdict changed.

Compared again 2026-10-17 (C1025, the operator's B3 from W2) after `_status.html` gained a
third state: inside a planned-restart window a device that is not answering reads "Restarting as
planned (until …, by …)" (warn, the history icon, its title saying Needs attention raises it only
if it is still down when the window ends), drawn by the real `device_page.answering` from a
reader row that says not answering and a window covering it. Shots: `device-planned` at 1440,
1280 and 390 (tests/test_board_shots.py `test_device_page`) beside `Device` and `DevicePhone`,
and `device` again. At 390 the long chip ran past the screen's edge; `.status` now wraps and its
badge may break its line, inside the page, and a short chip draws as before (`device` at 390 the
same as before). One region added below; no other region's verdict changed.

Compared again 2026-10-26 (C1434, the operator's Walk 3) after `_deploy.html` gained the
board's disabled primary for a card waiting on a reason and its note gained each waiting line
by name, and the plan's reason check became one check, "lines needing a reason", covering a
line ticked for removal as well as a dangerous one (it read not applicable on a removal with
no dangerous line, and Deploy was offered). Shots: `device-deploy` at 1440 beside
`DevDeployPreview` at 1440 (tests/test_board_shots.py `test_device_deploy`), the card's foot
and Checks region by region.
- **The foot:** the same parts as the board. The primary is drawn disabled, "Deploy 7 line(s)
  to r2", and the note says what it waits on and that Deploy is offered once every reason is
  given. Two differences:
  - the note names the line and where its reason is typed ("waits on your stated reason for
    `shutdown` (in its reason box)"), where the board says "Waits on one reason";
  - the disabled button is at the left, where the live Deploy button stands, with "Preview it
    again" at the right; the board draws the button at the right and no second button.
- **Checks:** the board draws two checks, "Every dangerous line has a stated reason" and
  "Every ticked removal is a measured shape, with a reason". The page draws one, "lines needing
  a reason", failing with the line named. It is one check because the apply refuses on one
  list, dangerous lines and removals together (`assert_authorised`); the removal's measured
  shape stays its own refusal at the tick.
- **The row "A card that cannot be confirmed yet"** now reads **same** for the deploy card;
  the other cards it names are unchanged.

Deviations, each a line in STANDING_APPROVAL_LOG.md: "Device: the deploy card's waiting note
names each line" and "Device: one reason check for dangerous lines and removals".

Compared again 2026-10-27 (C1434's one click, the operator's order after Walk 3) after
`_deploy.html` let the page enable Deploy once every reason is typed, the press computing the
plan again with the reasons as typed. Shots: `device-deploy` and `device-deploy-ready` at
1440 beside `DevDeployPreview`, the foot region by region.
- **The waiting foot:** the same as compared on 2026-10-26: the disabled primary, the note
  naming the line. Its last sentence now says what the press does: "Type it above and Deploy
  is offered: pressing it computes the plan again with your reasons before anything is sent.
  Nothing is queued."
- **The ready foot:** unchanged, the bound program and Deploy.
- **Two states the shots do not reach,** read in the template and its tests
  (tests/test_device_deploy_v2.py, the browser tests):
  - **Reasons typed but not yet planned:** Deploy enabled in the page, its note saying the
    press computes the plan again.
  - **A press that finds the program moved:** a warning under The program, "Not sent: the
    program moved after this card drew it (…)", naming what moved.
  The board draws neither state. Both are within the board's parts, the confirm and its note,
  so they are **same** in kind.
- **The waiting Deploy is the one confirm pattern from the start,** drawn disabled
  (tests/test_v2_one_confirm.py refused a confirm route named any other way). It holds the
  same words as before, so nothing drawn moved.
No other region's verdict changed.

Compared again 2026-10-27 (C1847, the operator's Mode B re-walk) after `_deploy.html` gave
the checks, the operands and the authorisation note ids the page draws again as a reason is
typed, and marked the reason's check. Shots: `device-deploy` and `device-deploy-ready` at
1440 beside `DevDeployPreview`, the Program, Operands, Checks and foot regions.
- **At rest:** the same as compared on 2026-10-27 (C1434): the dangerous line's note, the
  Operands, the failing "lines needing a reason" and the disabled Deploy with its note. The
  note under The program is now always in the card, hidden when it is empty, so nothing drawn
  moved.
- **A state the shots do not reach, read in the template, the script and the browser tests**
  (tests/test_device_deploy_v2.py, `test_the_checks_follow_the_why_and_deploy_follows_the_checks`):
  while a typed reason is planned again, the reason's check reads "checking" and Authorised
  lines "checking", then the plan's answer; a check that cannot be read again says
  "Couldn't load" on it and Deploy waits. The board draws checks only as pass or fail; this is
  the check's own region, so it is **same** in kind.
No other region's verdict changed.

Compared again 2026-10-29 (PHASE8_PLAN 16.11 item 3, board CR) after `_deploy.html` gained the
part "Change record" between Checks and the foot (`_change_record.html`, compared region by
region in docs/fidelity/change-record.md), its form the id `deploy-form` (a drawn draft's call
is carried by it), and the ready foot's note the sentence "The change record is not part of what
you confirm.", board CR's words. Shots: `change-record-offered`, `change-record` and
`change-record-stale` (tests/test_board_shots.py `test_change_record`) at 1440, 1280 and 390:
every other part of the card as before. No other region's verdict changed.

The running cards draw the one stepper, compared with its boards in docs/fidelity/stepper.md.
Reload… (`_reload.html`; the walk's section I, capture 30) and Run a privileged command…
(`_privileged.html`, compared in tab-ask.md) are cards of later sign-offs: Reload has no board
file on either canvas, only the 2026-10-10 lines of the approval log, so it is not compared here.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Crumbs | Devices / r3 | Devices / r2; Devices / s1 (capture 02) | **same** |
| Header's chips | the name, then "Answering · 4 s ago" and the intent state ("At intent", "Departs (+1)", "Change blocked: rolled back"), or "Busy: deploy, 3 min 4 s" while held, on every board | the name and the reachability chip alone ("Reachable since 18 h ago" since c4948c2c, its hover the probe in plain words, where capture 02 read "Answering since 18 h ago"; "Not probed yet" here); no intent-state chip, and no Busy chip while another operation holds the device (shot `device-rotate-held`) | **deviation** (log: Device: the header draws no intent-state or Busy chip (a defect, register C650 follow-up)) |
| Header's chip inside a planned-restart window (C1025) | not drawn (every board's device answers) | "Restarting as planned (until 2026-10-17T00:27:47Z, by person@example.invalid)" in warn with the history icon, then "since 2 h ago"; the Overview's Answering row the same words; at 390 the chip breaks its line inside the page (shot `device-planned`) | **deviation** (log: C1025: the header's chip inside a planned-restart window) |
| Header's Drained badge (C3166) | not drawn (no board draws a drained device) | drawn only while the drained reader holds the device measured drained (switched off, C552, so not drawn); its hover adds "; measured HH:MM UTC" and, after a failed newer measurement, that it is the last good one; re-read on the drained reader's announcement | **deviation** (log: The device header, Devices and Neighbours draw what two readers hold) |
| Header's sub line | platform (model), the network, the address, "signs in as nmas, from its device override"; the action boards add "last measured 2 h ago" | model and platform each with its source on hover, the address, "signs in as admin", the network (capture 02); no credential source and no last-measured age (the Overview tab's table carries the age) | **deviation** (log: Device: the header's sub line names no credential source or last-measured age (a defect, register C650 follow-up)) |
| Header's controls | "Plan a deploy…" a primary button, "How does this work?", then "Actions ▾" | one primary "Actions", Plan a deploy… its first row, as board 6's revision draws it ("Plan a deploy… is its first row") | **deviation** (log: Device: Plan a deploy… is the Actions menu's first row) |
| Header's help | "How does this work?" beside the buttons | the (i) beside Actions, "How the Actions menu works", as on every v2 page | **deviation** (log: Device: the header's help is the info mark beside Actions) |
| Tabs | Overview, Intent, History, Monitoring, Neighbours, Ask the device (canvas 1); Logs and NetBox on the action boards | Overview, Intent, History, Monitoring, Logs, NetBox, Neighbours, Ask the device (every capture) | **same** |
| Actions menu: rows | canvas 1: RECORD, CHANGE, DEVICE groups with each unavailable row's reason in grey, Files…; boards 7 and 8: Plan a deploy…, Capture, Seed intent…, Restore from…, Remove lines (Mode B)…, Revert intent…, Retry rolled-back change…, Rotate credential…, Persist, Retire…, rules between groups | boards 7 and 8's rows and rules (the later sign-off), with Run a privileged command… and Reload… from their later boards; Files… not built | **same** (as boards 7 and 8) |
| Actions menu: each row's (i) | every row its (i) at the right edge, Revert and Retry included | every offered row its (i) (its tooltip and accessible name say which operation); Revert and Retry, not offered here, greyed with the why on hover and for a screen reader, and no (i) | **deviation** (log: Device: a menu row not offered carries no info mark) |
| Actions menu: the note | "Every action runs here. Revert and Retry are offered only while a rollback blocks…", under the rows | the same words, above the rows | **same** |
| Revert and Retry offered | while a block stands, both rows live | both live with their (i) on the blocked lab (shot `device-revert-menu`) | **same** |
| Phone shell | board DevicePhone: Plan a deploy… and Actions side by side at full width, the tabs scrolling | the Actions button alone, its (i) wrapped onto a line of its own under it; the tabs scroll | **deviation** (log: Device: at phone width the Actions info mark wraps onto its own line (a defect, register C650 follow-up)) |
| A card's place and width | in place of the tab's content, the tabs kept; held to the content column | in place of the tab, the tabs kept, Overview still marked current under the card (captures 09 and 31); the card spans the tab | **deviation** (log: C793: the device page's operation cards) |
| A card's head | the title, "How does this work?", Cancel (Close on a result) | the same ("Capture s2 as its golden", How does this work?, Cancel, capture 09) | **same** |
| Capture: What, What will not happen | reads now and records as golden, one commit, Source: capture, as you, "Read just now" with the read timings on hover; nothing sent, intent not changed, no baseline | the same three; but the stamp drawn in place of "Read just now" is the bare relative time, so the sentence ends "as you. just now" (capture 09) | **deviation** (log: Device: Capture's What ends "as you. just now" (a defect, register C650 follow-up)) |
| Capture: The difference | from the golden now, the section and its one added line | a unified diff of the golden against this read (hunk header and context lines), then the comparison with committed intent in a sentence; "None: s2's running configuration equals its golden …" when equal (capture 09) | **deviation** (log: Device: a card's difference is a unified diff with context) |
| Capture: Operands | golden now with its time, this read, committed intent with "departs (+1)" | golden now, this read, committed intent at its commit (capture 09; its departure said in the difference) | **same** |
| Checks, on every card | each check in plain words ("The device was read reliably: one configuration, its own hostname, no echoed command", "No other operation holds r3") | each card's own gates by name, with its detail ("device read"; "no other operation holds this device: nothing holds it now; the apply takes the device…"), more of them, the at-confirm ones marked "at confirm" (captures 09, 28, 31) | **deviation** (log: Device: each card's checks are its operation's gates by name) |
| A card that cannot be confirmed yet | its primary button drawn disabled, with the note ("Waits on one reason…", "Not available while the deploy holds r3…") | the note ("Nothing to confirm: s2 matches its golden, so nothing would be recorded.", capture 09; "Not available: …, Nothing is queued.") and a "Preview it again" button where one helps; no disabled primary (capture, rotate held, restore, retry, retire); the deploy card waiting on a reason draws its disabled primary since 2026-10-26 (C1434) | **deviation** for the other cards (log: Device: a card that cannot be confirmed draws no disabled button); **same** for the deploy card waiting on a reason |
| Capture: result | Captured, Recorded; What happened with the commit linked, as the verified person, the time with the read on hover; Still true; What next: Edit intent…, Remove the line (Mode B)…; Open in History | the same, What next with two more: Deploy intent… and Restore from…, each with its (i) | **deviation** (log: Device: Capture's result offers four ways on) |
| Capture: result's colour | green, "Recorded", over r3 departing from intent by one line | amber, "Recorded; departs from intent" ("Recorded; intent not compared" where it was not compared); green "Recorded" only at intent (C1273) | **deviation** (log: Device: Capture's result is amber for a device departing from intent) |
| Prose naming code | code in its own type ("load-interval 30", "Source: seed") | raw backticks around it in the capture card's intent sentence, the capture result, persist, the seed result, the revert footer and result, the retire result ("(`load-interval 30`)") | **deviation** (log: Device: card prose shows raw backticks around code (a defect, register C650 follow-up)) |
| Capture: r2 moved | Not recorded, the read at confirm and the read confirmed, Preview it again | the same, Preview it again a button with its (i) | **same** |
| Capture at phone width | board 4: the card stacked, head controls under the title | the same | **same** |
| Deploy: The program | the lines in order with "needs your reason" and "Mode B" badges on their lines, the reason field under it, "Authorised on r3 before: never" | the lines in order ("Exactly these 3 line(s), in order", capture 27), no per-line badges, each line inside a section led by a guide per level (C2700, its own log line "Device: the deploy program draws a guide per level"); "Where the added lines come from" (C867: this edit's, the profile's and those already pending, `_attribution.html`), then the dangerous line's reason field inline, and the authorisations it needs | **deviation** (log: Device: the deploy and restore programs draw no per-line badges) |
| Deploy: Expected effects (C506) | derived effects, the declare buttons, what is unexpected, What verify checks (check, expects, read) | the same parts (capture 27: "None derived …", the three declare buttons, the two checks); the lab's program derives one (GigabitEthernet3 goes down) | **same** |
| Deploy: Left on the device | each line with its box, "will be removed", its reason in a field wide enough to read, a measured shape said; an IP SLA entry that cannot be removed | the ticked line, "will be removed" and its reason, a list bullet beside the box; the reason's field is narrow, so the walk's reason showed as "W1 walk: remove the spare p" (captures 27 and 28; C901) | **deviation** (log: Device: the Mode B reason box is too narrow to read (C901)) |
| Deploy and restore: What will not happen, Operands | three plain lines; operands captured from, intent, template, program hash, Verify scope | one paragraph on Mode B; the plan's own fields (capture hash, command hash, intent commit, authorised lines, template, platform, intent vs capture, lines already on the device, removals, secrets masked; capture 28); no Verify scope line | **deviation** (log: Device: the deploy and restore cards draw the plan's own fields) |
| Deploy: the confirm | "Deploy 5 lines to r3", "Bound to program e81f07c2: if r3 or its intent moves before you confirm, nothing is sent." | "Deploy 3 line(s) to s1" with its (i), "Bound to program cc1074a3f1d0: if s1 or its intent moves before you confirm, nothing is sent." (capture 28) | **same** |
| Deploy: running | board 6's stepper, "verify, waiting out BGP's hold time" | the one stepper (docs/fidelity/stepper.md), the device row and its steps | **same** |
| Deploy and restore: result | "Deployed to r3 Verified": what was received and verified, Removed (Mode B), Still true, Open in History | the receipt's words: the outcome's chip, what happened, Recorded, Open in History (fed by the spy here, so "done"; on the host "s1: done. It received 3 line(s)", the walk's step 24) | **deviation** (log: Device: the deploy and restore results are the receipt's words) |
| Deploy: rolled back | Rolled back; what happened and the rollback's result; What next: Revert intent…, Retry with a reason… | the same, each way out with its (i), and Recorded | **same** |
| Rotate: held | the card with "No other operation holds r3" failing by name, the holder, its start and last step; "reads again when it finishes; nothing is queued" | the same, the holder and process named; redrawn by the hold's release (shot `device-rotate` after the release) | **same** |
| Rotate: What is sent | the account line masked and `write memory` | the account line masked ("username admin privilege 15 algorithm-type scrypt secret <generated>"), then the steps in order (verify, record, persist; capture 31); its operand "Who else logs in as it: Mercury: updated automatically" claims more than the readers do, which tried the old password for minutes after the walk's rotation (C892) | **deviation** (log: Device: Rotate's "Who else logs in as it" claims every reader is updated at once (C892)) |
| Rotate: result | (not drawn on board 3) | rotated and persisted, what next: Export the break-glass record… | **same** |
| Rotate: the confirm's words (C540; Reattach 1) | "It runs as a job, so this page can close: the In progress chip in the top bar keeps it in front of you while it runs, and its result until you open it; Needs attention keeps it there if it stops before it is persisted." | the same words on the confirm and on the running card (shot `device-rotate`); today's rotate page keeps naming its in-flight panel | **same** |
| A running card reopened (Reattach 2) | the device's page opened again while the rotation runs: the running card in place of the tab, its stepper where the job is, "reopened: started by you at 21:03 UTC" in its head; nothing offers a second rotation | the same card and stepper in place of the tab (shot `reattach-running`), "Reopened: started by you at 08:34 UTC" on a line above the card | **deviation** (log: C537: the reopened card says so on a line above it) |
| A result reopened (Reattach 3) | finished while the person was elsewhere: the result in place of the tab, "finished 21:04 UTC, while you were on Devices", "Kept in History; the chip's row clears now that you have opened it" | the result card as its job draws it (shot `reattach-result`), "Finished at 08:35 UTC, while you were elsewhere; started by you" on a line above it, the chip's row gone; the card's own footer kept | **deviation** (log: C537: the reopened card says so on a line above it) |
| A card freed by a rotation (Reattach 3) | a card refused while s1 was held shows the same result once freed, never a fresh "Rotate s1" preview; Rotate again… stays in Actions | the same for Rotate: a held preview freed by a rotation that ended since it was drawn shows that rotation's card (tests/test_in_flight.py); a Plan a deploy… or Restore card freed keeps its form and plans again (C473) | **same** |
| Finish the job (Reattach 3, C538) | the result's checklist (board D) | not drawn | **later** C538's Finish the job |
| Persist | `PersistRunningHelp`: "Persist is running, step 4 of 7" (save, read back, the lab host's startup file, Oxidized's list and copy, record) beside How it works open | the card (what is sent, what will not happen, operands, checks), the confirm busy on itself while the device saves; the result on the one stepper (save, read back, recorded); How does this work? opens the manual's panel | **deviation** (log: Device: Persist saves on the device alone, within its request) |
| Persist: what saving changes in what it boots (C886) | not drawn (the board's persist is a run in progress) | a part of its own between What and What will not happen, read on load as a job by Reload's own reads and compared as Reload's gate compares: "Saving makes startup what r2 runs: startup gains 1 line and loses 1", "Startup gains, held only by running" (`+ logging trap informational`), "Startup loses, held only by startup: gone at the next reload" (`- logging trap notifications`), and the 2 certificates startup keeps as files said to be no difference (shot `device-persist`, 1440 and 390); "Reading r2's startup and running configurations…" until its job announces; when the two are the same, what Persist still does; a read that fails, "Couldn't load:" with why. The confirm does not wait on it | **deviation** (log: Device: Persist's preview reads what saving changes, as a job (C886)) |
| Seed | board 8: What, What will be committed (the first lines and the whole document folded), Reproduced, Device-owned, What it will not do, Operands, Checks, the confirm; the result: commit linked, Still true, What next | the same parts; the document's change a unified diff; the result's commit plain text | **same** |
| A result's commit | linked (capture, seed, revert, retire) | linked on Capture's result; plain text on the seed, rotate, revert and retire results | **deviation** (log: Device: a result's commit is plain text, not a link (a defect, register C650 follow-up)) |
| Restore: choose the moment | each moment a radio with its tag, its words and its credential state; show N more | the same rows and states, each with the message its tag records ("· golden r2 via capture", C868), each radio with a list bullet beside it (as the deploy's ticked line is, capture 27) | **deviation** (log: Device: a card's choice list draws a bullet beside each radio or box (a defect, register C650 follow-up)) |
| Restore: the dangerous line | "no shutdown on GigabitEthernet3 brings a link up. Why…", a fitting placeholder | "shutdown a dangerous line. Why…" (no verb), its placeholder "the account is needed again" | **deviation** (log: Device: Restore's reason line reads "shutdown a dangerous line" with an account's placeholder (a defect, register C650 follow-up)) |
| Restore: before onboarding | Its intent: leave it, or un-onboard it too | the same two choices | **same** |
| Restore: moved | "Not sent: r3's capture is a2d81f30 now, and the program you confirmed was computed from 7c1e04aa", Preview again | (a confirm carrying a changed hash, as the test sends it) "refused: nothing was sent. the device changed since you confirmed", said three times, neither hash named and no Preview again | **deviation** (log: Device: a refused restore names no hash and guesses the cause (a defect, register C650 follow-up)) |
| Revert | which change (the rolled-back commit chosen), what will be committed (each setting now and after), what it will not do, checks, the confirm | the same, the document's diff above the settings; the commit list's times in the commit's own offset ("2026-10-15T15:55:42-06:00"), not UTC | **deviation** (log: Device: Revert's commit list draws times in the commit's offset, not UTC (a defect, register C650 follow-up)) |
| Revert: result | Block still stands; the block after; Revert another commit…, Plan a deploy… | the same | **same** |
| Retry | the blocked program, the reason, what it will not do, checks; waits on the reason | the same, the reason field inline; the confirm offered once a reason is typed (shot `device-retry-ready`) | **same** |
| Retry when no block stands | "Nothing to retry", why not; the menu row says the same on hover | the menu rows greyed with the why on hover (tests/test_device_revert_retry_v2.py's `test_no_block_offers_neither_and_says_why_on_each`); the lab's block stood after the revert, so the card was not reached | **same** |
| Retire: the card | why (the reason), what retire changes in order (six steps, the lab startup frozen), generated so dropped, what survives, checks, refused until the break-glass record holds the credential | the same parts and the refusal, the steps the plan's own (NetBox masked, override cleared, one commit, the legacy file, the CSV row: no lab step), a Not changed part, an advisory line when the golden carries Mercury's heartbeat applet | **deviation** (log: Device: Retire's steps are the plan's own, with no lab step) |
| Retire: what it does | not drawn: the card opens on Why | a first part, "What Retire does": "Nothing is sent to <device>" (and, on an observe-only device or a host, why Retire is offered all the same), "In Mercury's records", "In NetBox's record of it" in the plan's own words with what it does not do there, and "What survives, and where" | **deviation** (log: Device: Retire says what it does before it is pressed) |
| Actions menu: Retire…'s own words | the row "Retire…" with its (i); no observe-only device drawn | the same row and (i), with its hover and screen-reader words saying it sends nothing and what it changes; on an observe-only device or a host the note adds "Retire… is offered: it sends nothing to <device>…" | **deviation** (log: Device: Retire says what it does before it is pressed) |
| Retire: the export check | "Export the record on Credentials…" (a link) | the same button, and the check's words name a host command (`…/python scripts/nmas-breakglass export --list Lab …`); the result names `nmas-retire --breakglass <file>` | **deviation** (log: Device: Retire's export check and result name host commands (a defect, register C650 follow-up)) |
| Retire: result | r5 is retired, Done; what happened; Dropped; Still to remove; "this address shows its retired record"; Back to Devices | the same, with the one stepper and Recorded; the header's Actions menu, re-read after the retire, draws "Couldn't load this view. Try again" | **deviation** (log: Device: after Retire the header's Actions menu draws Couldn't load this view (a defect, register C650 follow-up)) |
| A held device, its lease and takeover | HoldTakeover (R26): wait while it moves; after 10 minutes still, Take over r2's hold…, recorded | the refusal by name and the redraw when free; no lease, no takeover | **later** R26's lease and recorded takeover (docs/CONCURRENCY_AUDIT.md R26, approved 2026-10-04, not built) |
| Revert by reload | RevertChoose, RevertRun, RevertRed: the menu row, the moment, the outage, the boot file, the run and its red endings | no row and no card | **later** the charter's Phase 2, revert by reload (docs/PHASE7_BURNDOWN.md) |
| Changing a device's role | DeviceRoleEdit: Identity's Change…, the preview with what follows | not built | **later** the proposed role change (board proposed, never signed off) |

## Board PS (C2274): the header under a planned operation

| Region | Board | Built | Verdict |
|---|---|---|---|
| The operation's own device | "Reloading · by … · step 4 of 6 (wait) · back by ~01:12 UTC", amber, beside the name, opening the card | the same words beside the name, amber, linking to the device's page, which reopens the running card | **same** |
| A predicted device | "Unreachable as expected · r8 reloading · back by ~01:31 UTC" | "Unreachable as expected · r3 reloading · back by ~00:30 UTC", linking to r3's page | **same** |
| Overdue | red, "Not answering · overdue after r8's reload (back by 01:31)" | the same words, red, linked; tested, not shot (`tests/test_planned_state.py`, `TestOverdue`) | **same** |
| The chip's style | a dashed amber chip | the warning badge with the history icon | **deviation** (log: Board PS built, part 1) |
| Phone width | the chip wraps under the name | the chip wraps under the name | **same** |
| The operation's card: Expected effects (part 2) | a table: Effect, Predicted by, Now, Expected back by; six rows from the preview, the sources and the boot | the same four columns, a row per signal a source holds for this window now (`planned_state.expected_effects`), back by as a clock time; at phone width each a labelled block (`planned-reload-card-page-1440`, `-390`) | **same** |
| The card's Now column | "not answering since 01:05", "cleared 01:12", "firing since 01:12" | "held, not raised" for a held signal, "answering" for a predicted device back; no since or cleared time (the sources keep no history of a hold) | **deviation** (log: Board PS built, part 2) |
| The card's boot effect | a C8000v's `%PKI-2-NON_AUTHORITATIVE_CLOCK`, declared per platform | not built: no per-platform boot effects are declared yet | **later** PS's per-platform boot effects (C2274) |
| Unexpected during, Overdue | one line each, "none" | the same, each a notice naming the rows when there are some | **same** |
| A source not read | not drawn | named in a warning: "Not read, so what it would hold is unknown" | **deviation** (log: Board PS built, part 2) |
| A predicted device that answers | not drawn | drawn as answering | **deviation** (log: Board PS built, part 1) |
| What it re-reads on | not drawn | a hold ending, a step, a window declared, reachability | **same** |
| Hover | not drawn | the operation and who, or why it is held | **same** |
| Words of a window with no hold | "Restarting as planned" (20.3) | "Restarting as planned · by … · back by ~…" | **same** |

## Board H's amendment, artboards I and J (H16): Diagnose… and the diagnosis in place

Compared 2026-11-05 ~11:4x UTC by reading `docs/boards/heal-to-intent.html`'s artboards I ("Diagnose…
on a device and on an alert") and J ("A diagnosis, drawn in place") against `_actions_menu.html`
and `_diagnose.html` as rendered by tests/test_heal_diagnose_v2.py on the fleet's real intent (r2
and r3 in place of the board's r4). No shot was taken: tests/test_board_shots.py has no Diagnose…
shot yet, so the comparison is of the board's regions against the rendered card's words and
controls, region by region.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Actions menu: Diagnose… | after Check drift now…, before the rule and Re-key… | after Check drift now…, before Re-key…, with its (i); always offered | **same** |
| The card's head | "Diagnose r4", How does this work? | "Diagnose r2", How does this work?, and Cancel in the head as every op card draws it | **deviation** (log: H16's Diagnose… card) |
| What is wrong | two radios: "An adjacency is down with both ends at intent", "Can't reach a device or an address from r4" | the same two, the card drawn again for the one chosen | **same** |
| Which adjacency | a select from intent: "r3 over GigabitEthernet4: OSPF, area 0 (intent)", a BGP neighbour | the same select, the interface as the network model names it ("r1 over Gi2: OSPF, area 0, OSPFv3, area 0 (intent)"), BGP neighbours with their AS; the adjacencies intent runs no protocol over listed under "N not offered" with why | **deviation** (log: H16's Diagnose… card) |
| Can't reach's target | one select: "a device of Default, or an IPv4 or IPv6 address, checked as one address" | a select of the network's devices by their loopback in intent, and an address field beside it, checked as one address; the card says Can't reach reads IPv4 forwarding only | **deviation** (log: H16's Diagnose… card) |
| What it reads | Device, Reads, At most; each read named; Loki, one query | the same columns, each command as it will be sent ("show interfaces GigabitEthernet2 (twice, 10 s apart)"), each device's count; Loki's row; for Can't reach, the reads at each hop as the path reaches it | **same** |
| The run's time | "about 40 s, at most 90 s (an estimate until it is measured)" | the reads' own bounds added (minutes on a full plan) and "the run's time is not measured yet (an estimate of 30 to 60 s)" | **deviation** (log: H16's Diagnose… card) |
| One diagnosis per device | the button replaced by "r4 is in diagnosis dg-41a7 …" before the press | (H16's second part) Run replaced by "r4 is in diagnosis dg-… (started HH:MM UTC by …); Diagnose… is offered when it ends", read from the lock's record without taking it, the card re-read when a diagnosis ends; still refused by name if one starts between the card and the press | **same** |
| Run the diagnosis | primary, busy on itself, then the diagnosis in its place; Cancel | the same, busy on itself ("Starting the diagnosis…"), then the card waiting on the job's announcement, then the diagnosis in its place | **same** |
| The diagnosis's head | "Diagnosis: r4 GigabitEthernet4 ↔ r3 GigabitEthernet4, OSPF down", times, on demand or automatic, reads count; the chip "3 hypotheses · the first decisive" | "Diagnosis: adjacency down with both ends at intent, r2 and r1", times, on demand by whom, commands against the cap, its id and whether it was recorded; the same chip | **deviation** (log: H16's Diagnose… card) |
| The hypotheses | #, Hypothesis, Layer · strength, Evidence (masked) with each read a link, Would rule it out; "evidence incomplete" chip | the same five columns; each read a link to its run on History › Reads; the chip with what it lacks | **same** |
| Ruled out | a details, open, the checks joined | a part "Ruled out (N)", the checks joined | **same** |
| Not checked | not drawn | a part "Not checked (N)", each with why | **deviation** (log: H16's Diagnose… card) |
| Can't reach's path | a hop table: Hop, Read, Against intent, the diverging hop marked; the chip "diverges at r6" | (H16's second part) "The path, hop by hop": Hop, Read, Against intent, each verdict a chip (as intent, diverges, not read), the diverging hop's claim in bold, the hops after it "not read"; hop 0 the ping, "not interpreted" where the board reads "0 of 5 · fails" (the ping has no capture, C2414); the chip "diverges at <device>"; every step still drawn below | **deviation** (log: H16's Diagnose… card) |
| The result's controls | Run again, Open in History, "16 reads on History › Reads", How does this work?; Open r6's can't-fix row | (H16's second part) Run again…, Open in History (the device's History tab on the kind Diagnoses and the day it ran, in the diagnosis's own network), a link to each reads run on History › Reads, How does this work? | **later** Open <device>'s can't-fix row: a diagnosis on demand names no incident |
| Diagnose… on an alert's card and on a can't-fix row | drawn (Monitoring › Alerts, Needs attention) | (H16's second part) drawn on both: docs/fidelity/alerts-explain.md and docs/fidelity/landing.md compare them | **same** |

## Declare a fault drill… and its card (the operator's decision, 2026-11-11)

Compared 2026-11-11 by reading the incident page's board, section I1 ("The declaration: before
the fault, through Mercury"; text only, kept with the operator's reports), and the operator's
words for the button ("on the device page's Actions menu, 'Declare a fault drill…' opening a
small card (device fixed, the expected fault, minutes 1 to 15 default 10, a reason optional),
one primary action 'Declare the drill', the result in place ... busy on itself, no toast")
against `_actions_menu.html` and `_declare_drill.html` as tests/test_fault_drills.py renders
them (edge-b of Default). No shot: the board is words, so the comparison is of its words
against the rendered menu and card, region by region.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Actions menu: Declare a fault drill… | a row on the device page's Actions menu | after Diagnose…, before Re-key…, with its (i); always offered (it sends nothing) | **same** |
| The card's head | a small card | "Declare a fault drill on <device>", How does this work?, Close in the head as every op card draws it | **same** |
| The device | fixed | in the head and carried by the form, never a field | **same** |
| The expected fault | the fault in words, at least 3 words | a text field, "The expected fault", its placeholder "the EEM heartbeat applet removed on <device>"; under three words refused by the server, naming the count | **same** |
| Minutes | 1 to 15, 10 by default | a number field "Minutes (1 to 15)", 10 by default, 1 to 15 held by the field and by the server | **same** |
| Reason | optional | a text field "Reason (optional)" | **same** |
| The one primary action | "Declare the drill" | "Declare the drill", busy on itself ("Declaring…") until the answer arrives | **same** |
| The result in place | "Declared: a drill on r3 until HH:MM: <expects>. Inject the fault now; an incident on r3 before HH:MM is a drill." | the same words, green, HH:MM the page's clock element (UTC on hover), in place of the form; no toast | **same** |
| A refusal | a late declaration refused, naming both times (I1) | "Couldn't declare the drill: <why>." in red above the form, the form kept with what was typed: after the fault, a second open drill, a bound or words out of shape | **same** |
| Actions menu: End the fault drill (until HH:MM) | not drawn: the board's drill lasts its bound | (2026-11-12) while a drill is open on the device, in place of Declare a fault drill…: one press, no confirm (it sends nothing), busy on itself ("Ending the drill…"), its (i) opening Ending it early; drills that cannot be read grey Declare a fault drill… with why | **deviation** (log: End the fault drill) |
| The end's answer in place | not drawn | (2026-11-12) the card in place of the tab, its head "End the fault drill on <device>": "Fault drill fd-… ended at HH:MM; incidents from now are real." green where the declaration's answer is drawn, HH:MM the page's clock element; a refusal "Couldn't end the drill: <why>." in red; no toast | **deviation** (log: End the fault drill) |
| The route | `POST /fault-drills/declared` | `POST /v2/fault-drills/declared` (device_v2.fault_drill_declare), the card's form and a script's JSON body alike | **deviation** (log: Declare a fault drill…) |
| History | the kind "Fault drill declared" (I3) | History's kind filter "Fault drills declared" under What happened to a device, one row per declaration; a drill heal's row begins "Fault drill:" | **deviation** (log: Declare a fault drill…) |
| The chip on the page and the card, the list's filter | the Fault drill chip, Real / Fault drills / Both (I3, I4) | not built: the incident page is not on main yet | **later** the incident page's S9 rest: its chip, filter, strip and CSV |

Compared again 2026-11-12 after `_declare_drill.html`'s "Declare the drill" gained
`gate('configure')`, as every posting control carries (tests/test_controls_consult_may.py
refused it in the slice's first gate): an attribute the page reads to disable the control for
a viewer who may not configure; nothing drawn moves, and every region above is as compared.

Compared again 2026-11-24 (C2820's survey, item 9): in `_capture.html`, the result's intent
sentence reads "<device> still differs from its committed intent" in place of "departs from";
the same element and position. Words only: no region changed, no deviation. Compared by the
template's diff, not by new shots. Templates sha256 before:
`7a39e1ae96a7c8f79335a50641eff87ee1bad35b48ddcecea11970190c3c508e`.

Compared again 2026-12-07 (C2842): `_deploy.html`, `_restore.html`, `_diagnose.html` draw each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `e77565f8eae198325878218173338309dd9ebc2e636e8e6b7ea67e9cd7fb778b`.
