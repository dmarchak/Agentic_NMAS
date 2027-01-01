# Fidelity: the device page's Overview tab

The Overview tab as built, compared region by region with its boards (C650's step). Read from
shots of the boards and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_tab_overview`), on the browser layout test's lab
(`tests/test_profile_apply.py`'s: r2's real captured configuration as its golden and its parsed
intent committed; r6 in its real shape), r2 and r6 answering in the reachability store; then r6
with `cdp run` in its golden and not in its intent (`tests/test_overview_intent.py`'s case), the
state in which the difference is drawn. No drift run, startup check or alert reader is stored in
the lab, so those checks are drawn in their "no record" words. The page's header, tab strip and
Actions menu are the device page's own record (`device.md`); this record compares the tab's body.
The operator's walk W1 (2026-10-16) opened every device page on this tab (the operator's W1
captures 09 and 31 show the tab strip with Overview current, a card drawn in its place); no
capture shows its body, so the shots alone are compared here.

Boards: `Device.dc.html` ("Device page: r3, Actions open", 1440 wide; its content under the
tabs) and `DevicePhone.dc.html` ("Phone: r3", 390), canvas page "Landing, devices, device";
`DeviceOverviewFolded.dc.html` ("Device page: edge1, empty tabs folded", 1440) and
`PhoneFolded.dc.html` ("Phone: edge1, tabs folded", 390), canvas page "Services"; all on the
"NMAS redesign mockups" canvas, signed off as NSOT_GUI_BRIEF section 13 (2026-09-29) and the
services review with its tab rule (section 14.1, 2026-09-30).
Shots: `tab-overview-board-1440`, `-1280` beside `tab-overview-page-1440`, `-1280` (r2);
`tab-overview-board-390` beside `tab-overview-page-390` and `-390-first`;
`tab-overview-folded-board-1440` and `-390` beside `tab-overview-folded-page-1440` and `-390`
(r6, the difference drawn; every tab still drawn).
Compared 2026-10-16.
Templates compared: templates/v2/_overview.html, templates/v2/_drift_detail.html, templates/v2/_saved_actions_slot.html, templates/v2/_saved_actions_device.html, templates/v2/_device_health.html
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; c4948c2c and da740aa1): `_overview.html`'s reachability row is Reachable, where it was Answering (c4948c2c, "Answering" is "Reachable" everywhere); `_saved_actions_device.html` draws each choice a saved action's plan takes as a select beside its Preview… and carries it to the preview and Run (da740aa1, a fix's manual controls); nothing else moved. Shot again from this tree (`tab-overview` at 1440, 1280 and 390, `tab-overview-folded` at 1440 and 390, `tab-overview-drift-open`, `-closed`, `-unreadable` at 1440, 1280 and 390; tests/test_board_shots.py's `test_tab_overview` and `_drift`) and read region by region against this record's verdicts: the facts card's first row reads "Reachable, since 2 d ago · last probe answered", its layout as before; every verdict stands, one row added for the choices (compared by the template's diff: the shots' world holds no saved action). The redesign and C342 boards are the canvas's, not on disk, so they were not re-shot. In these shots the saved actions slot under the facts card draws "Couldn't load this view. Try again": its request names the list Lab, which the shot world's registry does not hold (`/v2/saved-plans/device/r2/actions?list=Lab` answers 404 "There is no device list named 'Lab'", read with the Flask client on the same world), so the shot's world, not the product, drew it (registered by the debt pass as a test row). Logged (docs/STANDING_APPROVAL_LOG.md, "Reachable, not Answering: the reachability reader's word on every screen" and "A saved action's own choices are asked beside its Preview"). Templates sha256 before: `6f77d32897f1e9ab1ca852c02de39463420b1fe588e2581310756cd11bd39ca0`.
Compared again 2026-11-24 (C3714, the operator's Part C review: two contradicting statements
never show together): when the Intent check compares the golden with intent now and answers
otherwise than the last measurement, the Intent state row says the check's answer ("at its
intent" or "departs from its intent", compared now) and names the Devices list's measured state
as the list's, until a capture or Save All measures it again; it no longer draws the
measurement's answer beside the check's. Words in the same row; no element moves; compared by
the template's diff and tests/test_devices_v2.py, not by new shots; logged once
(docs/STANDING_APPROVAL_LOG.md, "C3714: one intent answer on the device page"). Templates sha256 before: `c95e4a63c14b67fd7caa8029051320929ea18be5aedffbf80d7032b6ca680afc`.
Compared again 2026-11-25 (Stage 5 step 5, slice 1; the operator's GUI pick of 2026-11-25: C): `_overview.html` opens with the device's one sentence (`device_page.sentence`), across the tab, and its two cards, Around this device and Checks, are sections side by side, a hairline above each and no box; every row of each is unchanged. Shot in Firefox at 1366 and 500 and read against C's device page; deviations logged once (docs/STANDING_APPROVAL_LOG.md, "Stage 5 step 5, slice 1"). Templates sha256 before:
`a3b35d90c51ed330d77c4254951c9ac84bd5f40155ff36373ebe64781c565ce0`.
Compared again 2026-11-26 (Stage 5 step 5, C's as-of line): under the device's sentence, one quiet line with the age of what it stands on, "reachability checked <age> · what it runs measured <age>" (or "not probed yet", "not measured yet"), each the timestamp its row below draws. One deviation logged (Stage 5 step 5: the device's as-of line). Templates sha256 before:
`f42faf1992b26e4e973228213d1dd045541b87312ac82f5f60f59585a437945d`.
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`f1a757ee2e6f9454ee22989e1e206271dfe0f39243a8700fef35e217b0583c4c`.
Compared again 2026-11-27 (Stage 5 step 5, C's "Intent against what it runs"; the board design/proposals/C-document/device.html, the operator's pick of 2026-11-25): on the Overview, the Intent check is a section of its own across the page under the sentence, headed "Intent against what it runs" with its answer as a badge beside the heading (matches, departs, not known), its row as Checks drew it (the lines on the device and in intent, and the drift's three choices opening under it); Checks keeps the other checks; the Intent state fact points up to the section. Shot at 1366 in the suite's world (r2, matching). Deviation: C's section also says, in a sentence, which golden and intent commits it compared and the lines intent leaves to the device; the check's own words name the golden, and the intent commit is the Committed intent fact beside it (each fact once; log: Stage 5 step 5: Intent against what it runs). Templates sha256 before:
`6b9e4b731d7199833366112ce6ffa447b11afa3739101e25af751f654e4b1c4c`.
Compared again 2026-12-03 (C4452 step 3 batch 1, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 1"): the drift card's removal choice is "Remove lines…". No control or region moves; the rows below that quote "Remove lines (Mode B)…" read in the new words, each a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `77fb33a21ea9228f2b097b9c18886b42bddac99ababcc3fdd07adc23f8dbab4d`.
Compared again 2026-12-03 (C4452 step 3 batches 2 and 4, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2", "The fork's words, batch 4"): "saved config" where it said "golden"; "Save all configs" where it said "Save All"; "Save running config" where it named the action Capture. No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `e2bd88be43acc1d26bc72106f1cdb1ec7a1c99e683ab8d16c92252f1de501a99`.
Compared again 2026-12-04 (C4452 step 7a, the fork only; board device-header A and B, docs/STANDING_APPROVAL_LOG.md, "Board device-header"; `_device_health.html` compared here from now on). Shot from this tree in Firefox beside the board at 1280 and 390 (`device-header` from tests/test_board_shots.py's `test_device_header`) and read region by region: the sentence and the as-of line stay first; under them three tiles, Reachable ("since 5 h ago" and the device's last 24 hours, a cell an hour, 24 h ago to now), Config (the Intent check's answer now, "runs its intent", and the Devices list's measured state named when it differs) and Neighbours ("2 up · 1 not up", its protocols and its read time, amber while one is not up), each linking to where its question is answered: **same** as board A. A value not read names what is missing: **same** as board B (by the tiles' unit tests and the page test in tests/test_device_health.py, not shot). Around this device loses its Reachable and Intent state rows, which the tiles draw: **same** as the board's note. The Config tile's measured-state words are longer than the board's ("the Devices list shows “intent changed since measured” from its last measurement until one measures it again", C3714's sentence as the Intent state row said it): **deviation** in words, logged with the board. The rows below that name the Reachable or Intent state row describe the Overview before this step. Templates sha256 before: `61ec1eb9b239b6989893bdbb2637ac85e863a75c73138cf5a8921f22dc446962`.
Compared again 2026-12-06 (C4469's slice 3; board restore-or-keep A, docs/boards/restore-or-keep.html): under the Intent row of Intent against what it runs, where its check departs (warn or danger), Restore intent… with its How does this work? and one line saying what it does, opening the device's operation card in place of the tab; nothing where it matches or is not known. Compared by the template's diff and the HTML tests/test_restore_intent_v2.py draws, not by new shots; the action's regions are the record docs/fidelity/restore-or-keep.md's (its A rows), Keep device… beside it later (item 3). Every other verdict stands. Templates sha256 before: `3c104c75abd7da9d24ca82ba4830a5e03c0dd4b5a302d09f5c50869efdcc1506`.
Compared again 2026-12-07 (C4375; board restore-or-keep A): Keep device… beside Restore intent…, drawn alike (its How does this work? and one line saying what it does and that nothing is sent), opening Keep's operation card in place of the tab; nothing where the check matches or is not known. Compared by the template's diff and the HTML tests/test_keep_device_v2.py draws, not by new shots; the action's regions are docs/fidelity/restore-or-keep.md's (its A rows). Every other verdict stands. Templates sha256 before: `acdfc18da064e8b593ebced2aebe032dc0aad19169192dff1ae65f602a5d749f`.
Compared again 2026-12-09 (C1362): the Inherits line of Intent against what it runs names whose profile the device takes ("Default's monitoring profile <commit>" for a network that inherits it, "the monitoring profile" for its own), and is drawn for an inheriting network, where its commit was logged in the network's own repository and the line was missing; the same element and position. Every verdict stands. Templates sha256 before: `c7cc59427227b7f336ef16e9c47e9e9450a44f9aacc6242412da01ecaa4ab683`.
Compared again 2026-12-10 (C2848): `_drift_detail.html`'s Put it back, for a change from outside that broke something, opens Restore intent's card in place of the tab (from its own read of the device) where it opened the Deploy card that stage 4 refused on a drifted device; its line under it says what Restore intent does, where it said the apply refused. The button's words, place and form and Keep it beside it are unchanged. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `3c03c0842411713220499c1f8e3b22ab44518ca2a5f49aee5255b21bc1ee0e76`.
Compared again 2026-12-14 (C3290, a planned operation's "back by"): the sentence that opens the tab draws its words through `times`, so a planned operation's "back by" is the one clock's in the viewer's zone, UTC on its hover, where it said "back by ~00:27 UTC"; every other sentence draws as it did. Words only; no element moves; compared by the template's diff and tests/test_device_sentence.py. Templates sha256 before: `a90841a883f002c3b61465291ad1a277d4a7c71404a4005fb10dd494e7ce1518`.
Compared again 2026-12-19 (C4576): a saved action's list in `_saved_actions_device.html` is a plain list, a row under a row, where the record's two-column grid ran it off the card; compared by the template's diff, not by a new shot. Templates sha256 before: `9720e103cb8190b50b21bbf3c10464548f30d8a2cceb829dc4168028474850fb`.
Compared again 2026-12-19 (C2871: every Keep it: add it to intent opens Keep device in place of the Intent editor, its link and its words alone changed (the drift card's, the drift row's, a security proposal's). Keep device's card says what the last drift check found since the saved config; refused where that check found the device changed since it, it offers Save running config… as its primary in place of Read it again, with the check's time; any refusal, and nothing to keep, keeps a way on (Edit intent…, Save running config…). Save running config's result gains Keep device… first under What next. No new kind of element: the cards' own buttons and links. Compared by the templates' diff and the HTML the tests draw, not by new shots: deviation (log: Keep it types nothing))
Compared again 2026-12-24 (C1832): inside the Intent check's folded lines, each line on the device and not in intent, and each in intent and not on the device, is its own row (`.check-line`), its explanation beside it ("By rule: …" or "not explained by a rule"), where they ran together on one line under the group's one explanation. The fold, its summary and the row above are unchanged. Board restore-or-keep A draws the lines one level down without a per-line explanation: a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "C1832: each departing line with its own explanation"). Compared by the template's diff and tests/test_overview_intent.py, not by new shots. Templates sha256 before: `a22573ecbb32fad828a689b3d4137a02cfedd1c70e4d428a9c9ab07425d74ad9`.
Compared again 2026-12-24 (C3127, the interim UI rule "a status notice is a banner, not menu text", the recommended option taken under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md "C3127"): an observe-only device's or a host's state ("<device> is observe (…): nothing that changes it is offered. Retire… is offered: …") leaves the Actions menu's top and is a muted banner under the device's name, in the held banner's region (`_held_banner.html`, `#device-held`), which now also redraws on the inventory's key; the words are unchanged, and the menu keeps only its rows. No board region drew the state; the held banner's place and shape are the operator's of 2026-11-11. Compared by the templates' diff and tests/test_device_retire_v2.py, not by new shots. Templates sha256 before: `e578e8b29d0c9cd879f8a1e5750e489cbefa79f3e5516c872ba1414a2507b284`.
Compared again 2026-12-25 (C1794): each syslog line's device time gains its measured skew beside it when the two differ by a minute or more ("(34.3 h behind, read as UTC)": when Mercury received the line less the device's own time, the year IOS omits taken nearest the receipt, a line naming no zone read as UTC and saying so, one in a zone other than UTC or GMT left unconverted); `_logs.html`'s Device time column, `_log_run.html`'s folded lines and `_drift_detail.html`'s hover carry it. Deviation (log: C1794: a line's device time with its measured skew); every other verdict stands. Compared by the templates' diff and tests/test_device_logs.py's `TestTheMeasuredSkew`, not by new shots. Templates sha256 before: `e578e8b29d0c9cd879f8a1e5750e489cbefa79f3e5516c872ba1414a2507b284`.
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work (tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `2560a98f3d318e43b07892136e01589491dc867a9aa50294d195da1366582d48`.
Compared again 2026-12-26 (C1213, C1188's remainder): a first-boot intent's Intent row, which says the short form ("Intent can't be checked yet: … Next: More › Start intent from saved config…"), gains a closed Details fold under it holding the comparison's own words, masked, held open across a redraw (`data-keep`), as onboarding's Verify result draws them; a row whose intent is checked draws none. No board drew a first-boot row; the fold is the restore-or-keep board's one-level-down shape. Deviation, logged (docs/STANDING_APPROVAL_LOG.md, "C1213: a first-boot Intent row's words behind Details"). Compared by the template's diff and tests/test_overview_intent.py, not by new shots. Templates sha256 before: `b7faaab6b04e46c01a6a92d8a6f4158b7d17423e92c09c8884652ad80669bfcc`.
Compared again 2026-12-30 (C1809): Last measured, in the as-of line and the Records row, says on its hover when its time is a later clean drift read ("a clean drift read, its verdict from measurement <sha>") or when the saved config changed in that measurement, where it named the measurement alone. A hover's words only; no element moves and no deviation. Compared by the template's diff and tests/test_v2_context_is_drawn.py. Templates sha256 before: `c40f326c366479cf2f26ade9dbf84790f2aaf38b9cc266ed83e6b65f07236ab5`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `e8191132539b218ef25e3cf0930f538d21f5d0f0ec4a919676104c64b3ae01ca`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `fe6a46d6d9651941f3c33cfb7077f0fb6008bced400a729eaac4981d1bf9e7a8`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `c25f53cb3f670cd33a6aaa7b497da96a7d5ea6f41819766bd0f956669f62211d`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `745899bbcff36bed1f0e8997b20f18a12a4c484b7620aaeacb9d352f381e352e`.
Templates sha256: `0d0d49a24f33a61b00cd5cf21a5653450be20cfcd78772673e9fefaaa1c22f67`
Templates sha256 before the saved actions slot passed a reopened run on (2026-11-15, Gate 1b: In progress reopens a saved action's run at the device's Overview with `run=`, and the slot asks for that run's card; nothing drawn differently, every verdict unchanged): `4e998fc3c2d6391b896914b2fb1e4ffb4eac1d34f5caeeea2140fbe131148891`
(2026-11-15, Gate 1b: `_overview.html` gains one include line after Checks, the saved actions'
slot, asked in place, and its card compared with board saved-plans D, docs/boards/saved-plans.html,
by the HTML tests/test_saved_plans_v2.py renders, not by new shots; its rows are the last table
below. Its hash before: `455491cc42b30316756f6cd0fafcf8905d9233daa3f791a96b500447b00dd4ee`.)
(2026-11-12, the two comparisons below merged: the tail slice's stale line and local times'
clock in `_drift_detail.html`, each kept; their own hashes were
`90dfef7f5f92d4d9fe8883d1d18ad12620cfb45d17dbc8a3ca799445c8a3cd7a` (the tail slice) and
`495251e95ca6cf6b5e204ffbbfb4183359e4ce67f9026acdf4d5d83b703c7d28` (local times).)
(2026-11-12, C3330, by the template diff and the part tests/test_logs_held_stale.py draws, not
a new shot: in `_drift_detail.html` the "What r3's log says" part, once the logs-tail reader's
last good read is older than its promise (15 s), drops "held by the logs reader, read <age>"
from its note and draws a warning notice under it, "Held lines are <age> old: the logs reader
has stopped (<its last error>)", the failed-refresh notice above not drawn then (each fact
once); a fresh buffer draws as before. The board draws no stale state: **deviation** (log: The
Logs pages say when the held lines are past the reader's promise). Every other region as
compared. Before: `f8a5568311056af4edf062c64a8c9c58aaac357ef30f52417a677bba88ba2782`.)

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_drift_detail.html`, each log line's time is `_macros.clock`'s, the viewer's own date and time to the second, the zone named once on the screen; its hover keeps the UTC instant, "received by Mercury" and the device's own time. Nothing else moves. Compared by the template's diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `f8a5568311056af4edf062c64a8c9c58aaac357ef30f52417a677bba88ba2782`.
(2026-11-12, C3166 slice 2, by the template diff and the part tests/test_logs_buffer.py draws,
not a new shot: in `_drift_detail.html` the "What r3's log says" part draws the logs-tail
reader's buffer, never Loki when the row opens, and redraws itself in place when the reader
announces `logs` (its own select, inheriting nothing); its note gains the reader's read time; it
gains a failed refresh's notice, "Loading older lines: held from <time>" while the reader reads
back, and before the reader's first read "Reading Loki" or "Couldn't load: the logs reader could
not read Loki yet: …". The board draws none of these: **deviation** (log: The Logs pages draw
the logs-tail reader's buffer). Every other region as compared. Before:
`15f551360fba43e74a92660b72ec0a50ffd6dbcaffc313858eb8fd28a5a0bdb4`.)

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_overview.html`, the Committed intent and Golden rows'
Actor now draws the person through the `people` filter, by display name (the name the person
set, else the part of their identity before the "@"), in the same element and position; no
region is added, removed or moved, and no other word changes. Where the board draws an
identity ("by whom") the built screen draws the name, a deviation logged once for every screen
(log: Display names: a person is drawn by display name on every screen). Every other verdict
stands.

**Compared again 2026-11-09 for C2824 and C2807**, by the template diff against board
C342Drift's What to do (no new shot): the drift card's What to do first says, in one line,
whose change it was and whether something broke with it (self-healing's incident, the drift
row's words); for a change from outside Mercury that broke something it draws two choices,
**Put it back** (Put it back to intent…, the device's Deploy, saying its apply refuses today on
a device that left its golden) and **Keep it** (Keep it: add it to intent…, the Intent tab's
editor), in place of the board's Keep it (Capture), Put intent back and Remove lines; every
other case draws the board's choices as before. The lines part's counts compare the lines that
differ (C2807), its words unchanged. One deviation, logged ("C2824 2"). Templates sha256
before: `8e326ef91146d143edd05f4376c6e9fb7a3b8df5f2f512c4b1043f1d0177381d`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The drift card's choices for a change from outside Mercury that broke something (C2824) | three choices: Keep it (Capture), Put intent back (Plan a deploy…), Remove lines (Mode B) | the case's words, then two choices: Put it back to intent…, Keep it: add it to intent…; no Capture | **deviation** (log: C2824 2) |

**Compared again 2026-11-03 ~05:3x UTC for C2336:** the drift card's What to do (board
C342Drift) gains "Read it again", Check drift now…, first, opening Check drift now's card; the
other three choices, the lines and the log part are as they were. Compared by reading against
the board's three choices: one more in their own pattern. The deviation is logged with
docs/fidelity/device.md's ("C2336's Check drift now"). Templates sha256 before:
`b2ae0b37214556e6c23a59cdd6055bbca4e471bd4d7c13c13b3db74d8297ddb0`.

Compared again 2026-11-02 (board PS, C2274) after the Answering row dropped "· last probe …" when
the reader recorded none (a device under a planned operation with no reachability row read
"last probe None"); its first words are the header's state. Shot: `planned-device-r3-page-1440`;
no region's verdict changed (log: Board PS built, part 1). Templates sha256 before:
`7b80cb8910a644780954a4e977632d407d1dea3bb653810de745de17fe1f3a7f`.

Compared again 2026-10-16 (C532) after `_overview.html` gained an Intent state row under Last
measured: the Devices list's state for this device, from the one function both draw
(`device_list.intent_state`), saying it is the list's, from the last measurement, and that the
Intent check compares now; the tab redrawn on golden, intent and template commits as well. Shots
`tab-overview-page-1440`, `-390` (r2: "intent changed since measured", its intent committed after
its onboarding golden, beside the Intent check's live "matches its committed intent") and
`tab-overview-folded-page-1440` (r6: "departs (-1)" beside the check naming `cdp run`). The
Intent state region added; no other region's verdict changed.

Compared again 2026-10-16 (C342) after the Drift row gained what it opens onto, built from board
`C342Drift.dc.html` ("The device page's drift: the lines, the log and three choices", 1440, its
phone column at 390; drawn by the agent and counted as signed off under the Phase 7 mode, logged
in docs/STANDING_APPROVAL_LOG.md), with the new fragment `_drift_detail.html` compared with it.
Shots (`tests/test_board_shots.py::test_tab_overview_drift`, on test_device_v2's lab: the real
drift run over r2's real configuration with one description and the account's password edited,
s3's real syslog lines as r3's): `tab-overview-drift-board-C342Drift-1440` beside
`tab-overview-drift-closed-page-1440`, `-1280`, `-390`, `tab-overview-drift-open-page-1440`,
`-1280`, `-390` and `tab-overview-drift-unreadable-page-1440`, `-1280`, `-390`. Board (a), at
golden, is the Checks: Drift row above, unchanged. The Drift regions below were added; no other
region's verdict changed.

Compared again 2026-10-26 (C1819, the operator's Walk 3: "Drift: clean at the last run" sat
above "Intent: departs (+1 -1)" after a Capture took in a console change) after the Drift row
was renamed for what it measures, **Since last capture** ("unchanged at the last run",
"changed: differs from its golden by N line(s)"), and gained a warning when the last capture
took in a change made outside Mercury that departs from intent. No template changed (the row's
name and words come from `device_page.drift_row`), so the hash stands. Shots
(`tests/test_board_shots.py::test_tab_overview_drift`): `tab-overview-drift-board-C342Drift-1440`
(opened, and it is board C342Drift: boards (a) to (e) under its sign-off note) beside
`tab-overview-drift-closed-page-1440`, `-1280`, `-390`, `-open-`, `-unreadable-`. The flagged
state has no shot: it is read from the page as the route draws it
(`tests/test_out_of_band_capture.py`, `TestNoCheckReadsClean`). The Checks: Drift and Drift,
closed regions' verdicts moved to deviation; no other region's verdict changed.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The tab's help | an Info link on each card | one (i) "About this tab" above the cards, as on every v2 tab | **deviation** (log: Device Overview: one help link for the tab) |
| Layout | three record cards in a row (Committed intent, The device, The difference), Checks under them in two columns | two cards side by side: Around this device (the records as rows) and Checks (one column); one column at phone width | **deviation** (log: Device Overview: the records as rows of one facts card) |
| Committed intent | commit sha, age, by whom; `host_vars/r3.yml` and what it holds (4 interfaces, OSPF 1, BGP 65003, syslog block) | the commit sha, age, Source and Actor; "none committed … not deployable" without one; the profile commit it inherits on its own row; what intent holds is not summarised | **deviation** (log: Device Overview: the intent's summary line is not drawn (a defect, register C650 follow-up)) |
| The device | captured when, recorded as golden sha; "A golden is a record of the device, not a target" | Golden (sha, age, Source, Actor) and Last measured (when, by which operation); the card's foot "A golden is a record of what the device runs; intent is what it should run" | **same** |
| The difference | "None: r3 is at its intent", compared on the capture of 28 min ago | the Intent row of Checks: "matches its committed intent", or warn naming each line on the device and not in intent (r6's `cdp run`) and the reverse | **deviation** (log: Device Overview: the difference drawn as the Intent check) |
| Intent state (C532) | "None: r3 is at its intent", compared on the capture of 28 min ago, inside The difference; the header's "At intent" chip (the device page's own record) | a row of its own: the state's chip (the Devices list's, the same function), when intent moved and what the measurement read where it has moved, and the words saying the Intent check compares now | **deviation** (log: Device Overview: the recorded intent state is a row of its own (C532)) |
| Address, model, platform | in the page's header only | also as rows here, each with its source (the golden's Chassis type line, the inventory) | **same** |
| Checks: Drift | "Drift: clean at the last run", against its golden, and when | "Since last capture: unchanged at the last run" with its time; "no drift run recorded for this list" where none is (the lab); a warning, never a pass, when the last capture took in a change made outside Mercury that departs from intent, naming the capture's commit and how the device's log says it changed (C1819) | **deviation** (log: Device Overview: the Drift check is named Since last capture (C1819)) |
| Drift, closed (C342, board b) | the row's words and time, and "The lines, what r3's log says, and what to do" to open | the same, its words "Since last capture: changed: differs from its golden by N line(s)", the disclosure opening in place and asking once (a read); kept open across a redraw | **deviation** (log: Device Overview: the Drift check is named Since last capture (C1819)) |
| Drift, open: the lines (C342, board c) | the counts only on r3 and only in its golden, the run that kept them and whether the last run counted the same; the diff masked; how many lines masked; the golden's sha | the same words and parts; the run's times as ages with the time on hover; the diff drawn whole as the run kept it (its own row below) | **deviation** (log: Device Overview drift: the run's times are ages, the clock time on hover) |
| Drift, open: the diff's extent (C342, board c) | two hunks, one context line each | the unified diff as the run kept it: its header, three context lines each side, the run's own note when comment lines differ | **deviation** (log: Device Overview drift: the kept diff is drawn whole) |
| Drift, open: the log (C342, board c) | each configuration or restart line at its receive time, the device's own time on hover; the window's words; Every line from r3: its Logs tab | the same; each receive time with its date | **deviation** (log: Device Overview drift: each log line's receive time carries its date) |
| Drift, open: what to do (C342, board c) | Keep it: Capture with "How does capture work?"; Put intent back: Plan a deploy… (i); Remove lines: Remove lines (Mode B)… (i); each with its words, capture first for the last two | the same controls, words and links, each opening its card in place of the tab as the Actions menu does, carrying the network | **same** |
| Drift, a source that cannot answer (C342, board c2) | "Not kept: …" for lines no longer kept; "Couldn't load: …" for Loki | the same, each in its part, the rest drawn; Loki not configured says so in its own words | **same** |
| Drift, unreadable (C342, board d) | its own mark, the word unreadable, the reason, whether r3 is at its golden not known; nothing to open; apart from never run | the same, the mark the warn icon in grey | **deviation** (log: Device Overview drift: the unreadable mark is the warn icon in grey) |
| Drift, phone (C342, board e) | one column, the open row's parts stacked, each choice's words under its button, the diff scrolling in its box | the same | **same** |
| Checks: Freshness | Oxidized holds the approved config | not drawn: Oxidized's freshness reader was switched off 2026-10-08 (`reader_job.RETIRED`) with Oxidized's retirement, so no source exists | **deviation** (log: Device Overview: no Freshness check, its source retired) |
| Checks: Heartbeat | last seen 3 min ago, its window 12 min | not drawn on the Overview (the heartbeat is the Logs tab's line and Monitoring's alert) | **deviation** (log: Device Overview: no Heartbeat, Last deploy or Neighbours check (a defect, register C650 follow-up)) |
| Checks: Last deploy | verified 2 days ago, BGP held 180 s, receipt 38 | not drawn | **deviation** (log: Device Overview: no Heartbeat, Last deploy or Neighbours check (a defect, register C650 follow-up)) |
| Checks: Neighbours | OSPF 3 full, BGP 1 established, with r5 outside management | not drawn (the Neighbours tab holds them) | **deviation** (log: Device Overview: no Heartbeat, Last deploy or Neighbours check (a defect, register C650 follow-up)) |
| Checks: Reboot-safe | the startup config carries its credential, and when | the hourly startup check's row, or "has no row for it" (the lab) | **same** |
| Checks: Credential and Alerts | not drawn | Credential (rotation and policy) and Alerts (Grafana's firing alerts for the device, or that no reader has written them); with no reader the Alerts row names the reader's file by its full path on the host ("no reader has written /…/readers/grafana-alerts.json") | **deviation** (log: Device Overview: the Credential and Alerts checks) |
| Around this device (folded board) | the DHCP lease, NetBox, Neighbours, Prometheus, Syslog and Oxidized lines, each in one line with its time | the records' rows only: no DHCP lease, NetBox, Neighbours, Prometheus or Syslog line | **deviation** (log: Device Overview: empty tabs are not folded into the Overview (a defect, register C650 follow-up)) |
| Tabs folded | six tabs for edge1: a tab with nothing to show is not drawn, "Why some tabs are not shown", the footnote "Six tabs, not eight" | all eight tabs drawn for every device (`device_v2.BUILT`; the walk's captures show the eight on every device); the rule signed off 2026-09-30 (NSOT_GUI_BRIEF 14.1) is not built | **deviation** (log: Device Overview: empty tabs are not folded into the Overview (a defect, register C650 follow-up)) |
| Check marks | a green check per passing row; the folded board's "passed" at the right | the check's icon by state (ok, warn, danger, unknown as a dot) and the result's time at the right | **same** |
| Phone | The difference and Checks only, one column | both cards, one column, every row; the facts card first | **deviation** (log: Device Overview: the records as rows of one facts card) |

**Compared 2026-11-15, a saved action on an interface (Gate 1b; board saved-plans D).**

| Region | Board | Built | Verdict |
|---|---|---|---|
| When it is drawn | only when a saved action acts on one interface | the same; nothing is drawn otherwise | **same** |
| The interface and the action | the interface chosen from committed intent; Preview <action>… | the same, the action's words on its hover | **same** |
| The action's own choices (2026-11-18, da740aa1) | not drawn (the board's action takes the interface alone) | each choice the action's plan takes (`saved_plans.port_actions`, the one list its run path holds) a labelled select beside its Preview…, carried to the preview and to Run, and held there by the runner's preview | **deviation** (log: A saved action's own choices are asked beside its Preview) |
| The preview | the program masked, the checks before and after, the hash | the runner's own preview, in place, asking no device; a refused plan says why, with no Run | **same** |
| Run | bound to the preview's hash, busy on itself | the same, run by the command-plan runner as a job | **same** |
| A right the viewer lacks | said beside Run, the button disabled | the same | **same** |
| The run | running, then its outcome, its record on History | the same, drawn from the run's record as it records each step | **same** |

Compared again 2026-11-24 (C2820's survey, item 9): in `_drift_detail.html`, Capture's hint
reads "the Intent check then shows anything that differs from it" in place of "departs from";
the same element. Words only: no region changed, no deviation. Compared by the template's diff,
not by new shots. Templates sha256 before:
`f7972aafa07cd05ba41540a6a6bba21e441806abe5f3b1253e33827d544e79d6`.

Compared again 2026-12-07 (C4469, RESTORE_OR_KEEP_DESIGN item 4, board restore-or-keep A): the
Intent row's lines are folded one level down under "The N lines, both directions, masked",
closed by default and held open across a redraw, as board A draws them; each side keeps the
check's own words, where the board signed the lines `-` and `+`: compared region by region in
docs/fidelity/restore-or-keep.md ("The lines one level down (A)"), **deviation** (log: Board
restore-or-keep A: the Overview's lines one level down). Compared by the template's diff and the
HTML tests/test_overview_intent.py draws, not by new shots. Templates sha256 before:
`6e153b3dfa689e804c3f0423929ca385a417fd0a518175c60909bcf2e6f98f14`.

Compared again 2026-12-07 (C2842): `_saved_actions_device.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `353b4a53af798bc2daefd2b3d31b0297191162effc9e647dbaf737cf9b8a0516`.

Compared again 2026-12-17 (C3166, the Overview drawn from what a reader holds): `_overview.html`
redraws on the reader's `device_overview` announcement beside its others; the as-of line adds
"its records read <stamp>" and, after a failed read, the last good read and why; before the
reader's first read, Committed intent, Saved config and Last measured each say "not read yet:
<why>" in the muted text their "none" already uses, and the Intent row says "not compared yet".
Words in the elements already drawn, and one trigger: no region changed, no deviation. Compared
by the template's diff and the HTML tests/test_device_overview_reader.py draws, not by new shots.
Templates sha256 before: `960490f849d6ef555d2b7cc856f85084e709d8bee1993a967b8fa1c292860251`.
Compared again 2026-12-21 (C3166, the device page opened at Performance): `device.html` draws the Performance tab's slot when the page is opened at `?tab=monitoring` (one busy line, which asks the tab's own route once the page has drawn); this record's regions are untouched. Nothing else moved.
