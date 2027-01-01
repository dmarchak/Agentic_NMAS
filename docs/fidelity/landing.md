# Fidelity: Needs attention (the landing page)

Needs attention as built, compared region by region with its signed-off boards (C650's step),
after the operator's walk W1 (2026-10-16, steps 1, 34, 37, 39 and 44, which kept it open in its
own tab for the whole sitting). Read from shots of the boards and the page side by side, in the
same headless Firefox (`tests/test_board_shots.py::test_landing`), on the browser layout test's
lab (tests/test_profile_apply.py's: r2's real configuration as its golden and its parsed intent),
with the management section proposed and `_common.j2` committed as the shipped version from
before P1 (tests/test_template_bring.py's stale lab, so C566's row is raised by the real
`template_behind_source`), and every other source as the payload check's provider builds it
(`tests/payload_providers.needs_attention`: job health over the systemd and journal shapes
measured on the host, a real drift run, an approval, an overdue onboarding, a rollback block, a
failed deploy, a denied baseline, an authorisation and a source that raises). Two receipts (a
deploy and a refused restore) written through the real receipt store. The test store's readers
never ran, so job health adds a row per reader: the shot holds 44 rows, where the board draws 5;
the regions are what is compared. Read beside them: the operator's W1 capture 01 (one Warning
row, the host step for 99664f2792, "1 item · 25 sources checked", Recent changes with five
deploys), at about half desktop width; and captures 32 to 35, whose top bar carries Update
available.

Boards: on "NMAS redesign mockups", page "Landing, devices, device" (signed off 2026-09-29,
NSOT_GUI_BRIEF section 13): `redesign/Main.dc.html` ("Needs attention (landing)", 1440),
`redesign/LandingPhone.dc.html` ("Phone: Needs attention", 390) and `redesign/NavPhone.dc.html`
("Phone: the sidebar as a drawer", 390). On "NMAS v2 mockups": `BrandSidebar.dc.html` (page
"Mercury: the name and the mark", board A, approved 2026-10-05), `KnownNoise.dc.html` (page
"C534, Needs attention: known noise", approved 2026-10-06) and `C566Coverage.dc.html` (page
"C566: a profile change reaches the device on v2", board C, approved 2026-10-07; its Needs
attention row only, the rest is Coverage's). Not compared, marked FOR SIGN-OFF on the canvas
and with no sign-off in docs/STANDING_APPROVAL_LOG.md or the register (C589 and C537 still read
"drawn for sign-off"): `AdjacencyTransient.dc.html` (C589), `TopBarDesktop.dc.html` and
`TopBarPhone.dc.html` (C537 A and B).
Shots: `landing-board-Main-1440`, `landing-page-1440` and `-1280`, `landing-evidence-page-1440`
and `-1280` (What was checked opened); `landing-brand-board-*-1440` beside `landing-brand-page-1440`;
`landing-dark-page-1440`; `landing-phone-board-LandingPhone-390` and `-NavPhone-390` beside
`landing-phone-page-390` and `landing-phone-drawer-page-390` (the menu button clicked).
Compared 2026-10-16.
Templates compared: templates/v2/landing.html, templates/v2/_attention.html, templates/v2/_attention_also.html, templates/v2/_recent.html, templates/v2/_heal_analysis.html, templates/v2/_attention_recheck.html, templates/v2/_control_strip.html, templates/v2/_resubscribe.html, templates/v2/_home_tiles.html, templates/v2/_home_strip.html, templates/v2/_setup_checklist.html, templates/v2/_setup_steps.html, templates/v2/_attention_ack.html
Templates sha256 then (local times' included): `6bd7a689cdf2a7a2164120e15e5288b691024e5160e11a14e545fd50c26e8440`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_attention.html` and `_heal_analysis.html`, a row's "Clears when … (by …)" time, a Grafana silence's end, Seen before's times and the can't-fix analysis's call time are `_macros.clock`'s: the viewer's own time, the zone named once on the screen, the UTC instant on hover, in the same element and position; a row's words that Python builds keep theirs (C3290). Compared by the templates' diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `a2dd9064dceffd54c29c58dc5ebbf1d8d2ac264232a504fd19a344edfb08be0c`.
Templates sha256 then (local times and Run the check again): `38c26a97b54f9e8d8b31d716a193a6ab3e99c32696d9fd6480c32c3c484baeb5`
(Run the check again's fix alone hashed `697ab1d52342ff21f6d78b0fc1bfb166e0b03f2d6820692592cc3b0c189d9cb7`;
this is the set over local times, which touched `_attention.html` too.)

**Compared again 2026-11-13 (the operator's test of the incident page: "A drill's incident
says so"):** in `_attention.html`, a self-healing item about a declared fault drill's incident
draws a "Drill" badge after its **Open the incident**, its hover naming the drill's `fd-` id;
every other item, and the link itself, as compared. The board draws the chip on the incident's
page beside its title: **deviation** (log: Board incident-page B built, 10). Compared by the
template diff and the row tests/test_incident_page.py draws, not a new shot. This slice's edit
alone, over the templates as committed, hashed
`1298bcc70c44306e39f2a8d7e01d7f20c7e0bde6591d436e936a33e3ebcdf3ae`; the hash below is over the
working tree, which also holds the concurrent local-times edit to `_attention.html` (its
`filter times`), compared by its own build.
Templates sha256 then (the drill's badge): `599e34d6a47e6570e6fe341723c2940402076a9e79d1438f2b9bd23e1c3a7940`

**Compared again 2026-11-13 (the operator's test of Run the check again, C3401: "the message
pushes the button onto a new line. The button never moves"; docs/UI_RULES.md, "No control
moves when its own result appears"):** in `_attention.html` and `_attention_recheck.html`,
**Run the check again** is first on the opened row's Details line and pinned to that line's
right (it ended the line, after "· read <age> · <source> ·"), so the age's words, which a press
shortens ("read just now"), never move it; every answer (a refusal, "Checked just now", a
failed check) is drawn below the button, never beside it; and busy it is as wide as idle (its
idle words hidden in the same cell). Words, states and every other region as compared. Board
NA-R draws no such control (the logged deviation, "Needs attention: Run the check again on a
row's Details line"); its place on the line is a further **deviation**, logged
(docs/STANDING_APPROVAL_LOG.md, "Needs attention: Run the check again pinned to its line's
right"). Compared by the template diff and the real-browser test tests/test_recheck.py
(`test_the_button_never_moves_when_its_own_answer_appears`, at 1280 and 390), not a new shot.
Templates sha256 before: `599e34d6a47e6570e6fe341723c2940402076a9e79d1438f2b9bd23e1c3a7940`.
Compared again 2026-11-13 (the operator's approved rules, "raw UTC anywhere left" and "money shown as $"; C3290): `_attention.html` draws a diagnosis hypothesis's claim and next step through `times` (routes/v2.py), and `_heal_analysis.html` its hypothesis's claim the same way and its call's cost through the `usd` filter (`modules.money.usd`, an exact amount). No element moves and no region's verdict moved; compared by the templates' diff, not by new shots; logged once each (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds" and "Money through one formatter"). Templates sha256 before: `bc35314f80a3fcc76b47e556d6bcafee68460faae9b61a34c483e276635bd667`.
**Compared again 2026-11-13 (the GUI review's item 1, C3449; the operator, 2026-11-13: "Build
review items 1, 2, 5, 6, 9 first (in that order)"): an opened item is a summary.** In
`_attention.html` the opened row draws, in this order: **Open the incident** (its first link,
where the row is about one self-healing incident with a page), what is wrong (a lost stream's
lead sentence, else the row's cause, "Written by Mercury from its own record: no AI." on its
hover), **Does it need you?** where the row says so, **What to do** with how it clears and
Acknowledge…, the line naming the devices, since when, the reading's age and the source (with
Run the check again), then two closed disclosures, **Details** and **Details for the record**.
A proposal's card and a Re-subscribe's card are read and drawn when their action is pressed
(on the row's line, or the same words as a button under What to do), never by opening the row;
while one is read its place says "Reading …".
The decision's facts and the steps Mercury took are not drawn on a row that has an incident
page: that page draws them (What's wrong, What Mercury has done). Everything else the row
carried is under Details: a lost stream's reachability, what Mercury cannot see, Seen before
and its diagnosis; an alert's Explain, cause and members; a can't-fix's Mercury's diagnosis and
AI analysis; attached findings. Compared from shots at 1280 px of four fixture worlds before
and after (kept with the operator's reports, `captures/gui-overnight-2/items/1-attention-*`)
and by tests/test_attention_row_summary.py, whose real-browser test opens a proposal's row at
1280 px. Measured, the opened row's own words and height before and after: a lost stream's
414 words and 813 px, now 153 and 416; a proposal's 534 and 1,141, now 141 and 347 (its card,
pressed, 496 and 1,015); a can't-fix's 228 and 863, now 135 and 457; a rolled-back heal's 255
and 855, now 160 and 431; a halt's 157 and 495, now 144 and 392. Words, states and every other
region as compared.

| Region | Board | Built | Verdict |
|---|---|---|---|
| An opened item (C3449) | board NA-R: What to do first, then why (Explain, or Why this happened), then Details, every block drawn | a summary: what is wrong, Does it need you? where the row says so, What to do with how it clears, the reading's line; the rest closed under Details | **deviation** (log: Needs attention: an opened item is a summary) |
| Open the incident (C3449) | the last link of Why this happened (the incident page's first slice) | the opened item's first link, above what is wrong | **deviation** (log: Needs attention: Open the incident first) |
| An action's card (C3449) | board H, artboard E: the proposal's card drawn in the opened row | read and drawn when Review the fix… or Re-subscribe… is pressed, on the line or under What to do; opening the row draws no card | **deviation** (log: Needs attention: an action's card is drawn on its press) |
| The decision's facts and the steps taken (C3449) | in the row, under Why this happened | on the incident's own page for a row that has one; under Details for a row that has none | **deviation** (log: Needs attention: the facts and the steps are the incident page's) |
| Details for the record (C3449) | closed, last inside Details | closed, last, beside Details and never inside it | **deviation** (log: Needs attention: Details and the record side by side) |

Templates sha256 before: `002adf75ada9ae050b329769aea42c4cebfec0019d93f17c8c4b1e20baa713c7`.

**Compared again 2026-11-13 (the GUI review's item 2, C3450, with C3487; the operator, 2026-11-13: "Build review items 1, 2, 5, 6, 9 first (in that order)").** Two changes reach the list. (1) In `_attention.html`, WHICH action a row's line draws is one resolver's answer (`attention.first_action`, the `first_action` filter), the one its incident's own page asks for its primary button; each control's markup is as it was, and tests/test_incident_state.py (`TestTheOneResolver`) draws a row of every kind and finds the same control on its line: no element moves, no region's verdict moved. (2) No template change: a lost telemetry stream's row now opens its incident's own page (`attention._link_stream_incidents`), so **Open the incident** is its first link too, where its device's one network holds an open incident for a subscription it names (shot at 1280 px, opened, before and after: `2-incident-stream-row`, kept with the operator's reports; before, 0 such links on the page, after, 1). Compared by the template's diff, that test and those shots; the second is a **deviation** from the first slice as built, logged (docs/STANDING_APPROVAL_LOG.md, "Needs attention: a lost stream's row opens its incident").

| Region | Board | Built | Verdict |
|---|---|---|---|
| Open the incident on a lost stream's row (C3487) | the incident page's first slice: on self-healing's rows only | on a lost stream's row too, its first link, where an open incident of its device names one of its subscriptions | **deviation** (log: Needs attention: a lost stream's row opens its incident) |

Templates sha256 before: `4d3bf927b798a270485663c134a6c6ed8b170b25430206277a747fe83cb5f86f`.

**Compared again 2026-11-13 (the GUI review's item 10, C3457; the operator, 2026-11-13,
approving the review's items; provisional, operator review pending): alike items are one row,
and every line names its action.** Two changes reach the list. (1) Items from one source, of
one kind, whose words differ only in their subject are one row from two of them
(`attention.group_alike`, applied by routes/v2's `_attention` as the page is drawn): "34 readers
have never run on this host", its level its worst item's, its line's action the one its items
share or **Open the list** (which opens it and focuses "N … in this group"), opened to what is
wrong (the first five subjects named), What to do with how it clears ("every item in it has
cleared"), then each item as itself, closed, with its own line, action and Acknowledge…, in
the place C2970's collector row draws the devices under it. The summary and each severity's
heading still count items, and say their rows ("56 items · 9 critical · 44 warning · 3 unknown
· in 17 rows (3 are groups of alike items)"; "Critical · 9 in 5 rows"). (2) A row whose action
has no control of its own draws the action's words on its line, one line cut with an ellipsis
and the whole on hover; a row whose action is not known says "Clears when …" there; the words
hidden in place while the row is open. Measured on the landing walk's world before and after
(the same 56 items): 56 rows drawn, 34 of them one shape, then 17; 5 of the 9 critical rows
drew nothing on their line, then every row and every item draws its action; the list at
1280 px 2,646 px tall and 696 words, then 1,018 px and 444. Compared from shots at 1280 px and
at the narrowest window geckodriver makes (500 px) before (the change taken out in a control
worktree) and after, closed and with the critical group opened by its Open the list (kept with
the operator's reports, `items/10-landing-*`), and by tests/test_attention_alike.py, whose
real-browser test presses Open the list and opens a worded row at 1280 px and reads every line
in a 390 px frame.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Alike items (C3457) | board NA-R: one line per item | one row per shape of two or more items, its count in its title, opening to each item as itself | **deviation** (log: Needs attention: alike items are one row) |
| A line's action (C3457) | board NA-R: the item's primary action, a control, or nothing | the control `attention.first_action` names, else the action's words, else how it clears, hidden in place while the row is open | **deviation** (log: Needs attention: every line names its action) |
| The counts (C3457) | "Critical · 2", items counted | items counted still, the rows said beside them where a group draws several | **same** |

Templates sha256 before: `1ff25f10f89a3ffdcb20e0bf1e96809fdedf7be51165a2e6830bf45a9ea5f538`.

**Compared again 2026-11-14 05:0x UTC (C3581, the operator, 2026-11-14: "A departure row ...
shows the exact lines: each with "in intent, not on the device" or "on the device, not in
intent", and the action that resolves each"; provisional, operator review pending):** a
guard-4 hold's opened row draws, under its cause and above What to do, "<device> departs from
its intent by N lines:", each line with its side in those words, and for each side its two ways
out as controls (on the device: Remove it from the device… and Adopt it into intent…; in
intent: Deploy it… and Remove it from intent…), what each asserts on hover, the first ten lines
and the rest counted with the Intent tab linked. Every other row and region is unchanged.
Compared by the template's diff and the page tests/test_heal_departure_lines.py and the walk's
provider draw (`_attention_departure`), not by new shots.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A hold's departing lines (C3581) | not on board NA-R (its held row drew the guard's words and one action) | each line on the row with its side, each side's two ways out, the rest counted | **deviation** (log: Needs attention: a hold's departing lines on the row) |

**Compared again 2026-11-15 04:25 UTC (C3731, G7; the operator's walk item 1, 2026-11-15: "Needs
attention shows one row per incident, and the Grafana alerts ... fold under it as evidence";
provisional, operator review pending):** an incident whose problem is one port's (an
err-disabled port) is one row in the problem's title, at its impact's level, and its own alerts
are drawn folded under it, closed, under the heading "N alerts under this incident, as its
evidence", where C2970's fold says "N devices under this item". Every other row and region is
unchanged. Compared by the template's diff (one heading branch) and
tests/test_errdisable.py's fold, not by new shots.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A port problem's alerts (C3731) | not on board NA-R (each alert its own row) | folded under the incident's row as its evidence, with their count | **deviation** (log: Needs attention: a port problem's alerts folded under its incident) |

**Compared again 2026-11-15 (Gate 2: C3748, G6, C3715), with board G2**
(~/Documents/nmas-reports/boards/g2-control-strip.html, self-signed): the control strip and
the batch card are new regions, compared by the templates' diff and the pages
tests/test_heal_batch.py draws (its browser test at 1280 presses the strip's switch), not by
new shots; a person drawn by display name moves no element. Templates sha256 before:
`f9e8d4283371321b028cf825525d134f10233531df047f24c02ce6b1e9454cd1`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The control strip | board G2 parts 1 and 3 as amended (Gate 2): Self-healing and "AI troubleshooting: Automatic", each a switch with (i) and a gear, the AI switch's one line before it and its refusal linking the limits card | the same, `_control_strip.html` | **same** |
| A row's AI investigation (Gate 2) | no board: "AI investigating since HH:MM", then its one-line outcome, after the row's headline | the same, `_attention.html`, from the incidents list's one state | **deviation** (log: Incidents' and Needs attention's rows say "AI investigating since HH:MM", then the AI's one-line outcome (Gate 2)) |
| The can't-fix row's analysis, folded (C3769) | board H, H8: the AI analysis, advisory | the AI's investigation in its place where no analysis answered, `_heal_analysis.html` | **deviation** (log: The can't-fix analysis folded into the investigation, on the page side (C3769)) |
| The batch card | board G2 part 1: the counts, guard 6's words, each fix (masked), the held, the AI's incidents, one button, the folded items | the same, `_heal_batch.html`, drawn open above the severity sections | **deviation** (log: Needs attention: the control strip and guard 6's batch card (G6, C3748)) |
| The run | board G2 part 2: the steps on THE stepper under the strip | the same, then one row per device | **same** |

**Compared again 2026-11-15 (Gate 2, C3769; board G2 part 3 as amended):** in
`_control_strip.html`, the AI switch is "AI troubleshooting: Automatic", posting the one
control's route, its one line beside it and its refusal's link; in `_attention.html`, a row
about an incident the AI investigated draws one small line after its headline; in
`_heal_analysis.html`, the investigation in the analysis's place where none answered. Compared
by the templates' diff and tests/test_ai_troubleshoot_control.py's pages, not by new shots.
Templates sha256 before: `3c49aac631a0604bf8d6d5dab3a1def555476c972be950e3059c3823322916e2`.

Compared again 2026-11-15 (Gate 2's follow-up): a guard 6 batch row's line names its card's one
button ("Turn on self-healing and fix all…", jumping to the card), and the strip no longer
opens Turn on…'s form under its AI switch. Compared by the templates' diff and
tests/test_incident_state.py's line, not by new shots. Templates sha256 before:
`ee37a42c334a78e860cc2c45369388e87ea3b9a8c1b4363d02b98e0228c507fe`.

Compared again 2026-11-15 (the combined gate's reviews): a folded alert member's line names its
port after the device ("Interface down (alert) on s1 GigabitEthernet1/0", C3731's fold carrying
the port it folds by), and the batch card ends "Approving fixes them all now, without the usual
grace." (G6, the operator's "no grace once approved"). Compared by the templates' diff and
tests/test_v2_context_is_drawn.py's and tests/test_heal_batch.py's pages, not by new shots; every
other region's verdict unchanged. Templates sha256 before:
`95963b5612ee0d494c7192eb31a8ade9c34068395adb2cb9bdede8db69638a35`.

Compared again 2026-11-15 (tests/test_next_steps_act.py): a row's What to do names the batch's
action (`heal_batch`) as its card's, drawn open above the sections, where it would have said
its control is not on these pages yet; and the control strip is a card for its help links
(tests/test_v2_layout_in_a_browser.py: one in words, "How does the Self-healing toggle
work?", the AI switch's the (i) alone), its padding, gap and corner kept as the strip's
(`.ctl-strip.card`). No region moves; the Self-healing toggle's help link gains its words.
Compared by the templates' diff and the browser's help-link measurement, not by new shots;
every region's verdict unchanged. Templates sha256 before:
`6dff64c0b455b85ea7fd65bbcdbfededea26394753e2426c6bf88653029fab82`.

**Compared again 2026-11-15 (the operator's items 2 to 5, C3789 to C3792):** the control strip
leaves this page (on Troubleshoot › Incidents alone); its run part stays, drawn above the list
only once G6's card was pressed or its batch runs. An item's line keeps its title, age and
action; under the title, the problem's impact and then the AI's status, one line each (the AI's
status had squeezed the title to 0 px at 1280, measured by
tests/test_attention_sections.py's real-browser test, which now reads the title whole-width at
1280 and 390). An incident's other rows fold under its one row; an item folded as evidence
keeps its level, drawn as its label. Compared by the templates' diff and those tests, not by
new shots; every other region's verdict unchanged. Templates sha256 before:
`8a194fb20d7fc8ba29ec8ce5d9beffcda2f1494080a38655259567d5df230d5f`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The control strip (C3789) | board G2: at the top of Needs attention and Incidents | on Incidents alone; here, the run part of a pressed batch, nothing otherwise | **deviation** (log: The control strip on Troubleshoot › Incidents alone; Needs attention keeps its run part (C3789)) |
| The item's line under its title (C3790) | one line (board NA-R) | the same line; the impact and the AI's status each one line under the title | **deviation** (log: Needs attention: the line's title first, its impact and the AI's status each one line under it (C3790)) |
| An incident's items (C3791, C3792) | not on board NA-R | one row per incident, its level its impact, each folded item's own level its label | **deviation** (log: Needs attention: one row per incident, its severity its impact, a failed fix not offered again (C3791, C3792)) |

**Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; becced07 to d8614a4d,
fifteen commits, and board R5):** `_heal_batch.html` is gone (70e89a47; guard 6 holds nothing
since 9ffa279d, the operator, 2026-11-17: "remove guard 4 and guard 6 holds entirely", and its
route went with d8614a4d), so it leaves the compared list; `_resubscribe.html`, the lost
stream's Re-subscribe card drawn in place on a row (C2838, its Held line linking a plan run's
incident card since 93120b2f), joins it (it was in no record). The page is drawn by board R5,
simple by default (docs/boards/r5-simple-by-default.html, artboard 1, approved by the operator
2026-11-15 with four changes), and kept on disk for the next start with its own age (3902b7ef);
rows about Mercury itself fold under "Mercury itself" (7968c7d4), a failed scheduled run's row
draws its Acknowledge form again (c6905986), recurrence and fight findings can be acknowledged
(e9902af0), For the record links the incident, decision and hash to the incident's page
(ffba7114). Shots from this tree: `landing`, `landing-evidence` at 1440 and 1280,
`landing-brand`, `landing-dark` at 1440, `landing-phone` and `-drawer` at 390, `nar`, `nar-opened`
at 1440 and 1280 and `nar-phone`, `-opened` at 390 (tests/test_board_shots.py's `test_landing` and
`test_landing_nar`), and the debt pass's own `debt-r5-needs-attention` at 1280 and 390 (the
heal's lab with a can't-fix incident standing in dry run) beside `debt-r5-needs-attention-board`
(R5's file shot whole at 1280 and 390). The redesign and NA-R boards are the canvas's, not on
disk, so they were not re-shot: their regions above are read against their verdicts, and every
one stands but the batch card's. Templates sha256 before:
`fa865767a3eb8424621f3b5fb3c81fba9f3882f5c0345f97b701534de6c3ba6b` (with `_heal_batch.html`,
without `_resubscribe.html`).

| Region | Board | Built | Verdict |
|---|---|---|---|
| R5: the page's sub-heading | dropped (a paragraph) | dropped | **same** |
| R5: the summary line | "3 items · 3 warning · checked 20 s ago" | "17 items · 2 warning · 15 unknown · 47 sources checked just now", then the sources not read, named | **same** |
| R5: the batch card (changes 1 and 4) | "Same problem on s1 and s2: …", the held problems one line each, "Fix both (also turns self-healing on)", one Details | not drawn: guard 6 holds nothing since 9ffa279d, so no problem is held for a batch; each incident is its own row | **deviation** (log: Needs attention: no batch card since guard 6 holds nothing) |
| The batch card (G6, compared 2026-11-15 above) | board G2 part 1 | not drawn, as R5's | **deviation** (log: Needs attention: no batch card since guard 6 holds nothing) |
| R5: a row's three lines | its level, title, age and primary action; the impact; the status | the same: "Warning", "edge-b: access list added on GigabitEthernet2 outside Mercury", "58 d ago", Open edge-b; the impact; "Waiting for a person: …" cut with an ellipsis, whole on hover | **same** |
| R5: a row's words | "r7 stopped sending telemetry", "Mercury's re-subscribe didn't bring it back" | Mercury's own tables: the incident's title and its status from what it waits for; a can't-fix's status still names a removal shape and `scripts/nmas-removal-probe` (C3506, open) | **deviation** (log: R5: rows' words are Mercury's own tables, not the board's samples) |
| R5: below the list | nothing | Mercury itself (folded, its count), What was checked (one closed line) and Recent changes | **deviation** (log: R5: Needs attention keeps What was checked and Recent changes below the list) |
| Mercury itself (7968c7d4, c6905986) | not drawn (NA-R draws no such section) | rows about Mercury (CI, scheduled jobs, host steps still to do) folded under one line with their count, each with its own action, a failed scheduled run's Acknowledge form among them | **deviation** (log: Needs attention: rows about Mercury itself fold under one line) |
| The kept page (3902b7ef) | not drawn | after a restart the page is drawn at once from the copy kept on disk, masked, with its own age, while the sources are read again | **same** (the rule "every page draws at once … shows each source's age") |
| A finding acknowledged (e9902af0) | NA-R: Acknowledge on a row | recurrence and fight findings take Acknowledge too, and return only when their count since reaches the setting again | **same** |
| For the record (ffba7114) | the row's record one level down | the incident, the decision and the program hash link the incident's own page, never bare ids | **same** |
| The lost stream's Re-subscribe card (C2838, folded in 2026-11-18) | logged 2026-11-14 as the card's own pattern, no board ("The re-subscribe card gains the collector step's controls") | in place on the row, its preview, the collector step, the result; while the device is held, "Not offered while <device> is held … Open the run", the run's own home | **deviation** (log: The re-subscribe card gains the collector step's controls) |
| R5: phone (390) | lines wrap rather than cut | the title and the status wrap; the impact line is cut with an ellipsis, whole on hover | **deviation** (log: R5: some of a row's lines are cut at phone width, whole on hover) |

Compared again 2026-11-24 (C3505): an AI analysis's score beside its label (`_heal_analysis.html`)
reads "its answers are not measured on recorded cases yet", the prompt and the model on its
hover, where it drew "not measured yet: heal_analysis v1 on <model> …". Words only, in the same
element; no element moves and no region's verdict moved; compared by the template's diff and
tests/test_heal_analysis.py, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md,
"C3505: an AI analysis's score in words"). Templates sha256 before: `3a29dfb59afdab5aed9467a8acb1ce894364b6b220d61308e14bbf62ca28392f`.

Compared again 2026-11-24 (C3087, its card half): a read under a step that the read engine kept draws "its answer" after its line, opening the stored, masked answer on its run page, where the card that draws the stepper names its network (the heal run card, the re-subscribe card); words added at a line's end, nothing moves; compared by the template's diff and the v2 walk, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "C3087: a run card's reads open their answers"). Templates sha256 before: `654c35112da5a9f21c749e9bb80575e0182165daf1b3e597def0c76b6f7507ea`.
Compared again 2026-11-24 (C3969): `_control_strip.html`'s two comments say the Self-healing
switch turns Auto on until someone turns it off (it had said "for the default duration");
comments only, nothing drawn changes, no deviation. Compared by the template's diff, not by
new shots. Templates sha256 before:
`ef6b7f12e66821af9f95777452f298fc18dbed2d0267531e1e40e0f5ae7642f7`.
Compared again 2026-11-24 (C4071): `_attention.html`'s comment says the R5 row budget's test is
owed (it named tests/r5_budget.py, which was never written); a comment only, nothing drawn
changes, no deviation. Templates sha256 before:
`3ac878bbe035cd0214e4df7a845e9f6fbfb615c6c16425439833c7c6ad841b5f`.
Compared again 2026-11-25 (Stage 5 step 3, slice 1; the operator's GUI pick of 2026-11-25: C with B's Needs attention queue): `landing.html`'s head is the document's (`_doc.html`'s `doc_head`); `_attention.html` draws C's sentence first in the list (`attention.sentence`: what is critical by its rows' titles, then what is below them; with nothing critical the warnings named; none with nothing to draw), then the summary as before; each severity's rows are one list (B's queue): hairlines between them, the level's bar at each row's start, no box or gap; j and k move from row to row and e presses the row's action (nmas_v2.js `queueKey`). Shot in Firefox at 1366 and 500 (a critical and a warning row) and read against C's home and B's: the sentence and the bars as they draw them; B's kind label, its filter chips, its keys legend and its side rail, and C's facts, not drawn: deviations, logged once (docs/STANDING_APPROVAL_LOG.md, "Stage 5 step 3, slice 1"). Each row's line (severity, title, age, action) is board R5's, unchanged. Templates sha256 before:
`a0447e73e88f8e72c0d24b06f9abfa6b3a1a0736591647e60c807cff052e9d9d`.
Compared again 2026-11-26 (Stage 5 step 3, B's queue): B's filter chips under the summary (All, each level with items, Acknowledged), each a link carrying `show`, the chosen one filled, only its group drawn and the list's live redraw asking for the same chip; a chip with nothing in it says so with Show all. One deviation logged (Stage 5 step 3: B's filter chips; B's "Waiting on a person" and "Mine" chips not drawn). Templates sha256 before:
`d03ab6ab3970ce53dbdac375bcab43019d6ab4cbc9eb2479c01cb34e68b40107`.
Compared again 2026-11-26 (Stage 5 step 3, B's queue head): after the critical count, how long the oldest critical item has stood ("2 critical, the oldest 14 min ago"), from its row's own start where its source records one. One deviation logged (Stage 5 step 3: the oldest critical's age). Templates sha256 before:
`df1c7a05f5bce4a75d494b7de6fc549a06c18a9a08723d1562c81d7444c5d18e`.
Compared again 2026-11-26: the oldest critical item's age moved after the counts ("1 critical · 1 warning · the oldest critical 14 min ago"), as B's head places it. Templates sha256 before:
`bb280163b4e45aad96aec81c17e2ff35e8009fbb99808591e7a9d4b397de37a3`.
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`e289bf76bc48334787f0339888386d1cebf7245b964beb0f7b8c339393ff3eb0`.
Compared again 2026-11-28 (C4308, C4309; the operator, 2026-11-27/28: a row a person cannot clear by an action offers Acknowledge…, and a row names one action): in `_attention.html`, an item whose one action is a person's acknowledgement (`attention.acknowledge_is_its_action`: acknowledged here, its action no control of its own) draws **Acknowledge…** on its line, in the place the primary action holds, a jump that opens the item at its form's button (`att-jump`); opened, What to do draws the action's words alone, a link where they name a place to read (the receipt on the device's History tab), with no **Open <device>** and no **Open…** beside them, then "Clears when …" and the form as before. Two kinds join it: a failed deploy, restore or command plan (by its receipt) and a span self-healing's detection skipped (by its bounds, clearing by time, its moment drawn); the second offers no **Run the check again** (a reading does not clear it). Compared from shots at 1280 px of /v2/ with r7's captured command plan receipt and a skipped span, closed and opened, before (the base's files in a control worktree) and after, and by tests/test_attention_acknowledge_no_action_clears.py. Measured on that world: r7's opened item drew 3 actions (Open r7 on its line, Open r7 and Open… under What to do) and its explanation twice, 222 words of cause, now one action (Acknowledge… on its line and its form's button) and 107 words; the span's item drew 2 actions that do not clear it (Open… on its line and under What to do), now Acknowledge… alone.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The line's action of an item a person cannot clear by an action (C4308) | board NA-R: the line's primary action, Open <device> | **Acknowledge…**, which opens the item at its form | **deviation** (log: Needs attention: Acknowledge… is the one action of a row no action clears, C4308 and C4309) |
| Opened: What to do of such an item (C4308) | the action, its button, Acknowledge…, How does this work?, "Clears when …" | the action's words (a link to where they are read), "Clears when …", Acknowledge…; no Open <device> or Open… | **deviation** (log: Needs attention: Acknowledge… is the one action of a row no action clears, C4308 and C4309) |

Templates sha256 before: `02e876bf737b5f252b87b654fc91f59257435c1837301c06e6cf4687c022aed8`.
Compared again 2026-11-28 (the operator's two of that day): (1) "Hide the acknowledged list and only display it when the acknowledged filter button is selected": the Acknowledged group is drawn only under its chip (`?show=ack`), open and with no collapse there; All no longer draws it (a deviation, logged: "Needs attention: Acknowledged only under its chip"). (2) "Large amounts of whitespace when 'Mercury itself' is expanded": its list was the `tl-record` grid of a record's labels and values, each row a cell (the first as wide as its unwrapped line, past the page, the second squeezed beside it); it is a plain list now, each row wrapping (tests/test_attention_mercury_itself_browser.py). Every other region and verdict stands. Templates sha256 before: `4773399d92f22770f36d670df936377a160421d27dcb88f2b5588925f57ab62f`.
Compared again 2026-12-03 (C4452 step 3 batch 1, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 1"): re-subscribe's card names "a removal you choose" where it named Mode B. No control or region moves; every verdict stands. Templates sha256 before: `5b44046d5538552e3d4b24fa00ad157e2ab99cd234b9c1713d135a9a7245f872`.
Compared again 2026-12-03 (C4452 step 3 batches 2 and 4, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2", "The fork's words, batch 4"): "saved config" where it said "golden"; "Save running config" where it named the action Capture. No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `20058ee8004a49b629808ebadd911452f7e1054bae9e0cb4b042876a9e08085d`.
Compared again 2026-12-04 (C4452 step 5a, the fork only; board system-health, docs/fidelity/system-health.md): Mercury itself's closed section after the list, and What was checked, leave Home for Settings › System health, drawn there by this same template in its system view (`view='system'`). Home draws one line in their place, "Mercury itself: N issues" linking there, with the sources' count and any not read, "· critical" in the danger colour while one of its items is; the fold of acknowledgements in force stays under it. Compared from a shot at 1280 px of /v2/ in the landing walk's world (`test_board_shots.py::test_system_health`, its Home walk) against this record's regions; every other region and verdict stands.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Mercury itself (after the list) | board NA-R: a closed section, "Mercury itself · N", its items inside | one line, "Mercury itself: N issues", linking to Settings › System health, where the items are | **deviation** (log: Board system-health) |
| What was checked | redesign Main: the sources' table under the list | on Settings › System health; Home's line keeps the sources' count and any not read | **deviation** (log: Board system-health) |

Templates sha256 before: `8968142f94441e4fa6edbcb9465279956e401705e4eb4b43f63450dd4e02e866`.
Compared again 2026-12-04 (C4452 steps 5b, 5c, 5d and 6, the fork only; boards home-tiles, recent-changes, availability-strip and setup-checklist, each beside the page in `test_board_shots.py::test_home_tiles`, `::test_home_strip_and_recent_changes` and `::test_setup_checklist`, at 1280, dark and 390 with the drawer): `_home_tiles.html`, `_home_strip.html`, `_setup_checklist.html` and `_setup_steps.html` join the templates compared. Above the sentence, the first-run checklist while the network is not set up, then the tiles and, under them, the strip; in Recent changes, each outcome a coloured label before its words. Every other region and verdict stands.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The tiles (above the list) | home-tiles A: a line naming the network and when its devices were probed, four tiles each linking to its page; B a source not read; C two by two | as drawn; a tile not read names what is missing | **same** (home-tiles); against the landing's boards, which draw none, **deviation** (log: Board home-tiles) |
| The strip (under the tiles) | availability-strip A: a row a device, a cell an hour, the worst first, the key and three axis labels; B twelve rows and the rest counted; C phone, no key, two labels | as A and B, except that since C4456 a row is drawn only for a device with a missed or down hour (at most twelve, the worst first), every other device counted in the line under them, and a network with none draws the one line "every hour of each of the N devices answered or was not probed" with Devices; the phone draws the key, wrapped, and three labels | **deviation** (log: Board availability-strip amended) |
| The first-run checklist (above the tiles) | setup-checklist A: "Set up <network>", "N of 4 done", each step a mark, its link and why; B one not read; D phone, one why | as A and B; the phone draws each step's why | **deviation** (log: Board setup-checklist) |
| Recent changes: each row | recent-changes A: the outcome a coloured label before the action and device; a heal "healed" | as drawn, the colour by `receipts.level`, the words by `receipts.words`; a heal keeps its receipt's word, "deployed" | **deviation** (log: Board recent-changes) |

Templates sha256 before: `44e0f9df4a35661cdc67947c9417dee652ced0bd6c9995e7a39797183fa7edd9`.

Compared again 2026-12-05 (C4456; board availability-strip as amended, docs/STANDING_APPROVAL_LOG.md 2026-12-05): the strip draws a row only for a device with a missed or down hour, at most twelve, the worst first, with the key and the axis; every other device is counted in the line under the rows; a network with none draws one line naming its devices and linking Devices. The strip's row above says so; every other region and verdict stands. Compared by the template's diff and the amended board's words, not by new shots. Templates sha256 before: `1d8d0011a017a44b602e1dafc75ed073615406f252775c881278cfed3c4db970`.
Compared again 2026-12-10 (C2848): `_attention.html`'s drift row whose change from outside broke something (`drift_back`) opens Restore intent for its Put it back to intent… (the device page's Restore intent card, from its own read of the device), where it opened the Deploy card that stage 4 refused on a drifted device; the button's words, place and form and its Keep it beside it are unchanged, its (i) the Restore intent page's. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `b77abc77702ad305ba28d309e79bd6ec4eeb4284fcca5c1052c8fdaede602dd1`.
Compared again 2026-12-10 (C3545; the operator's rule of 2026-11-12, an action's own step in a modal anchored to it): **Acknowledge…** (`ack_form`) opens its reason, the row's choices (what it was, how long it covers), **Acknowledge** and **Cancel** in a modal anchored to it, where it opened them in the opened row; a refusal, or no answer in time, is said inside it, and once recorded it closes and "Acknowledged." is said in the button's place, so the redraw that removes the row is not held. The line's own Acknowledge… (C4308) still lands on the button in the opened row. Inside the modal, which is no card, its help link carries its words. Every other verdict stands (log: "C3545: Acknowledge… asks in a modal"). Compared by the template's diff and tests/test_live_redraw_keeps_form.py in a real browser, not by new shots. Templates sha256 before: `5792d2146e4b612c276a87f1a9f13a00c5ea8ac89f5ed47b333832d0401f2b2a`.
Compared again 2026-12-10 (C3488; review item 1's rule, an incident's detail on its own page): `_attention.html`'s Details of a row whose incident has a page of its own no longer draws the lost stream's facts (whether the device answers, what Mercury cannot see, Seen before, Mercury's diagnosis of the loss), the heal's diagnosis or the AI analysis: the incident page draws each, as it drew the decision's facts and steps; a row with no page keeps them. Only a closed Details shortens; the row's summary, action and every other region are unchanged. Compared by the template's diff and the rows tests/test_attention_row_summary.py draws, not a new shot. Templates sha256 before: `0ea94879579ea488db54cf5fc15a3d27558153b42fc056fc3631d12b7c9abfe1`.
Compared again 2026-12-10 (C3068): a source not read yet now names its reader, so its row's line carries **Run the check again** (`_attention_recheck.html`); on a row's line, which is no card, that control's help link carries its words ("How does a re-check work?"), where it drew the (i) alone (the help links' rule, tests/test_v2_layout_in_a_browser.py `TestEveryHelpLinkSitsBesideItsControl`). Nothing else moves; every verdict stands. Templates sha256 before: `14a890f8d630ddb9d410b8be09a179a285d3f0ed66cf200c53e4a68e12e19853`.
Compared again 2026-12-14 (C3067): `_attention.html`'s lost stream's "Mercury's diagnosis: not read for this loss" line, in a row with no incident page of its own, ends with **Diagnose…** (the device page's Diagnose card on "A telemetry stream is lost") and its help link, as the alert rows' Diagnose… is drawn, where it said "no control on this row reads it yet". Only that line moves; every verdict stands. Compared by the template's diff and the row tests/test_seen_before.py draws, not a new shot. Templates sha256 before: `5efc091b5f6662191115b47c2b6a7fd6478d91f0e792bf3b16bafb26773e9dec`.
Compared again 2026-12-14 (C3290): `_attention.html`'s hover copies of a row's words (its heading, its action's words, its clearing) say each time in them in the viewer's zone, the zone named, as the line draws it, where a recurrence's heading showed the raw instant on hover ("2026-12-13T15:26:00Z", walked on the host after da0d60a2). Hovers only; nothing drawn moves and every verdict stands. Compared by the template's diff and the row tests/test_attention_badge.py draws, not a new shot. Templates sha256 before: `2f9bff477b2921e3f353fe114645e16087d71302d681fcd4aacae43bafff3542`.
Compared again 2026-12-14 (C3290, the viewer's zone): a row's headline (`_attention.html`'s `att-what`) draws its words through `times`, so an instant in them (an SDN link down since, an approval ended, the AI provider's limit until) reads in the viewer's zone by the one clock, its UTC on the hover, where it was drawn as the raw instant or in UTC's words. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `864f6eaee1bf481ea393213f123a9b164448b6f7d87395c0bdb40b9359d49c43`.
Compared again 2026-12-15 (C3290, the viewer's zone): `_attention.html`'s AI status and status line, and `_heal_analysis.html`'s analysis line, draw their words through `times` (their hovers through `times_text`), so a moment they say in UTC by name (the AI gateway's usage-limit refusal; `routes.v2.UTC_IN_WORDS`) reads in the viewer's zone, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `4a0c21f9edf3515ae68cba0c7b872c8ed53d782ea5b0a239403fbe4e45d65359`.
Compared again 2026-12-18 (C3545, the operator's rule of 2026-11-12): a row's Review the fix…, Re-subscribe <device>'s telemetry (<ids>)… and Lift the halt…, on its line and in the opened row, open their card in a modal anchored to the control pressed (`_attention.html` `card_modals`, `_modal.html`), where they opened the row and drew it under their button; the proposal's and the re-subscribe's card are read when the modal opens, still never by opening the row. The cards are unchanged; the row's line and its opened summary draw the same controls in the same places. A deviation from board H (artboards D and E), logged (docs/STANDING_APPROVAL_LOG.md, "C3545: Review the fix…, Re-subscribe… and Lift the halt… open their card in a modal"). Compared by the template's diff and the real-browser tests that press them, not by new shots. Templates sha256 before: `4e33f6d80c13de19e10e7a0709d8dd6713cf285a4b8f15b68331e1616f049a2a`.
Compared again 2026-12-19 (C2871: every Keep it: add it to intent opens Keep device in place of the Intent editor, its link and its words alone changed (the drift card's, the drift row's, a security proposal's). Keep device's card says what the last drift check found since the saved config; refused where that check found the device changed since it, it offers Save running config… as its primary in place of Read it again, with the check's time; any refusal, and nothing to keep, keeps a way on (Edit intent…, Save running config…). Save running config's result gains Keep device… first under What next. No new kind of element: the cards' own buttons and links. Compared by the templates' diff and the HTML the tests draw, not by new shots: deviation (log: Keep it types nothing))
Compared again 2026-12-20 (C2487: an answered can't-fix analysis carries Was this right? under its provenance line, the same control as under every AI answer; every other state of the analysis and the rest of the page draw as before, compared by the template diff and the drawn block, no new shot)
Compared again 2026-12-20 (C2335: `_attention.html` draws one line per OTHER network with items, above the filter chips ("3 items on Branch · 1 critical · Open"), in the colour of its worst item, and lists this network's rows alone; with none of its own it says "Nothing on Default needs attention" and "... on Default."; a row naming no device says "on Branch" in its meta line. Board NA-R draws one network and no other: **deviation** (log: C2335: Needs attention lists the network you are on; each other network is one line above the list). Every other region and verdict stands. Read from shots of the page with two real networks at 1280, dark and 390 (tests/test_board_shots.py `test_attention_other_networks`); the first of them showed the "none reports anything a person must do" card untrue beside another network's critical item, and its words were corrected)
Compared again 2026-12-24 (C3184): a row folded into another (`attention._attach`), its "Also: <what> (<source>)" line, now drawn by `also_line` (a new partial, `_attention_also.html`, imported by `_attention.html` and added to this record's templates), ends with **Open the incident** where the folded row had an incident page of its own (a self-healing dry run attached to its device's drift row), the same link and hover a row's own `att-incident` draws; every other Also: line draws as before. One link added inside a row's body, no region moves, every verdict stands; a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "C3184"). Compared by the template's diff and tests/test_heal_decide.py's render of the line, not by new shots. Templates sha256 before: `1dea326cb914323e157bbeaa50d9bf674e24d99d17174e160893d673c1018cc0`.
Compared again 2026-12-24 (C3544): the re-subscribe card's repeat line says "the same parameters as then", the parameter hash on that phrase's hover, as the AI section's warning does (C3455); the confirm's refusal still names the hash. Words only, no deviation. Compared by the template's diff and tests/test_fixit_section_v2.py, not by new shots. Templates sha256 before: `c71a881a7c7150043a6ca829bb780fcc1433a371df3fc8e61fe528de9a253bad`.
Compared again 2026-12-24 (C3495): `_attention.html`'s Acknowledge… form (`ack_form`) moved, unchanged, into its own file, `v2/_attention_ack.html` (now among the templates compared), so the incident page draws the one form. Nothing drawn here changes and every verdict stands; compared by the templates' diff. Templates sha256 before: `6681632ad918d5acf03d0b10b621eb5bacc1bf8e92a6a09fa27692e8696e9d63`.
Compared again 2026-12-24 (C3391): Run the check again, pressed while a check someone else started is on its backoff, reads as a status naming its next try, not a refusal; the row's layout is unchanged and every verdict stands. Compared by the templates' diff. Templates sha256 before: `246ac7fee90878f2029520e681a7de5907dc617c80f40ff0b811aa48c76075e0`.
Compared again 2026-12-24 (C3560, words only): a level's heading over a group of alike items whose members differ in level names its less severe items by their own level inside its rows note, "Critical · 3 in 1 row (2 warning among them, grouped with alike items)", so it agrees with the summary's counts by level; a heading whose items share its level is unchanged, and the row that raised it found no such group in the landing world. Same place, same classes; every verdict stands. Compared by the templates' diff and tests/test_attention_alike.py, not by new shots. Templates sha256 before: `f8f7e6547b8d2e60f62f3cb6e91fda0790ebe6fc37ad51ee6e4565b992b4f4de`.
Compared again 2026-12-24 (C3420, words only): Needs attention's summary says "the oldest <time>" whenever the list was assembled, the assembly's own time when every source was read then, where it dropped the clause once a press freshened the oldest source, so at phone width the line lost a row and every row below it rose. Same place, same classes; every verdict stands. Compared by the template's diff and tests/test_needs_attention.py, not by new shots. Templates sha256 before: `7e8f0d9d7894699c46e1b906a54dfcad2224cb827c02776f12e1280c15025948`.
Compared again 2026-12-24 (C2585, HEAL_TO_INTENT 19.3's every heal row): a self-healing proposal row, and a halt row naming its device, carry Diagnose… beside their action, the same button, place and classes a can't-fix row's has (artboard I's callout, which named only can't-fix rows, is widened by the design it draws); the kill switch's row, naming no device, carries none. The template's change is its comment; the rows' data adds the button. Compared by the template's diff and tests/test_heal_security.py, not by new shots. Templates sha256 before: `6ed607c4c4990b94909d25488f3035027db4c5f89453e2f480372f793de47dc3`.
Compared again 2026-12-25 (C3492, each fact once): on a Needs attention row, a line control What to do draws again (Review the fix…, Open <device>, the likely cause's device, Open the run) is hidden in place while the row is open, as item 10's words on the line already are, so each action is shown in one place at a time; closed, the line draws it as before. Every verdict stands; no deviation. Templates sha256 before: `13ab50c3b1f4e50a3b27252ab19f667da1ce703cddf4118008231a4b8b47e5a5`.
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work (tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `2b1e7d6b7067507fa294cdf9444b46b8d7c113245231f6951e7ee6f1752a348e`.
Compared again 2026-12-25 (C2250, PHASE8_PLAN 20.5): a device that does not answer is one item, its Grafana heartbeat item and its drift check's "could not be checked" folded under "<device> is not reachable" as the same silence, headed "N more items saying the same silence" in the folded block the incidents' evidence already uses, each keeping its own level; the lead takes the most severe. One branch of the folded block's heading; nothing else moves and every verdict stands. Compared by the template's diff and tests/test_attention_one_event.py, not by new shots. Templates sha256 before: `63d199352016844c6d623cad1350d5668ace95f0687bd169316932ea25ccba36`.
Compared again 2026-12-25 (C2250, a member's hover): a member's hover also says when its alert is Mercury's own heartbeat rule (the flag the fold reads), in the provenance its title already carries; nothing drawn moves. Templates sha256 before: `1e2cc9a10e44effba0816ad55631a71dcbc5a40771c607f08e7e2461f1e7a8bc`.
Compared again 2026-12-26 (C894): a Recent changes row of a Mode B deploy names the lines it removed, a warning badge "N removed" after its lines written, as History's row of the same deploy does; the row's place and form are unchanged, and a merge-only deploy draws as before. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `406bbf20cc8ec4b7820d14b0f9c6b2ef6799335df8dbbb9ac6dd8ae7a4a0450f`.
Compared again 2026-12-30 (C2129): an SDN response's item awaiting a person draws one more line under its "Clears when …", "Escalates at <time> if no one has answered it by then", in the form and colour that line already takes, and only while the item has not escalated; nothing else moves, and every verdict stands (the line is logged in docs/STANDING_APPROVAL_LOG.md, 2026-12-30). Compared by the template's diff, not by new shots. Templates sha256 before: `f78cdd22bf0570755e2f933a7da686107c43e9808db496cfcb38272ea134efab`.
Compared again 2026-12-30 (C972): a not-monitored item's Propose on Profile… carries the item's network (`list`), so it opens that network's Profile, never the active one's; a URL's argument only, nothing drawn moves. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `0c4b631795ca1454361673e0602284f409bea27bf3d9b8824daa433b384a67fa`.
Compared again 2026-12-30 (C1319): at the foot of Needs attention's list, one faint line, "Recently cleared: the items that went away, and which were open at a moment", its first words linking the new Recently cleared page (board recently-cleared, which draws the line as the page's way in). Nothing else moves and every verdict stands. Compared by the template's diff and the page's shot in tests/test_board_shots.py::test_recently_cleared. Templates sha256 before: `c0e42aa54a244ba7453902b68318ff109c8c06891ac78255fdd0a74cb23e9bbe`.
Compared again 2026-12-31 (C901, the operator's walks W1 and W2): a Recent row's "N removed" chip says on hover "Lines this deploy removed, each chosen by a person with a reason", never the design's "Mode B"; a hover's words only, nothing drawn moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `fd711cbfd2662ad95d54e7f314ad1ced42967b668c16333ba1fa16be83b49457`.
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `c6526f08f30abc65b45043883e476849f3603a2ccf2b2a9c9191833e0ae148b1`.
Compared again 2027-01-01 (C4737, the operator's walk: the list named an "Intent tab" where the device page draws a Configuration tab): every link and sentence this record's templates draw that named the device's Intent tab now names it by the label the page draws, "Configuration tab" (the tab's address, `tab=intent`, is unchanged); words only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `550d25b86dfb53803721de212f0b75dd0d88982e91c2984f97d65a84b2ce1290`.
Compared again 2027-01-01 (C4738, the operator's walk: recent-change lines long enough to bury what happened): in `_recent.html` each change stays one line, its outcome, action and device first, and a long reason is clipped at the line's end with the whole reason in the line's title (hover); the board drew short reasons, so no region moves and every verdict stands. Compared by the template's diff and tests/test_recent_changes_colour.py, not by new shots. Templates sha256 before: `69ff59699ed2ea075b05483bb5a410f1744489953ddc703dbf81efff077347fe`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `30178fc21bb40fed19e9c780609d4d0a0570858b9f26eabb76a5802af28026c8`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card's C, self-signed): Needs attention's rows no longer carry their own (i). The filter strip ends in one "How do these work?" that names every operation the drawn rows offer, drawn from the rows themselves, so it updates with them. A **deviation** from the board this screen was built to: the board drew the link in the section's head, and it sits at the filter strip's right end, the list's head here (log: Board how-per-card, one link per card). Compared by the template's diff and tests/test_manual.py, not by new shots. Templates sha256 before: `72d9e68938aff3feebe94649947281c8be93ee7e55cbb53346b3d4cb9fbe39e0`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `b26b657c6ea5444a69ab95d555368496e5a8f8c94f0e37b59b023feeb99d818a`.
Compared again 2027-01-01 (C4738, the same slice): its last adjustments (the Devices menu's one link at its foot, the interfaces card's per-row (i) gone, the re-subscribe card left for a hand) move no region further. Templates sha256 before: `90f69a0d3ab9be4d72dcef140e957bfabd9a086261b87b46be76d8ce7176f3f9`.
Compared again 2027-01-01 (C4738, one per card, the fourth slice): each card's controls lose their own "How does this work?" and the card keeps one, in its head (`card-head-how`) or as its list's head (`how-head`), naming every page and section its controls start; a macro's one link is drawn where the macro is called. Nothing else on the screen moves. Templates sha256 before: `8c09f86629de6f15203793271535e25bff5977a5e6828b3f4d698adcd41c0a03`.
Templates sha256: `493292b6c123111836cd34c4b8218f76e23f091bbca1d4a3a9f4bb95c42dbd63`
(before the combined gate's reviews, 2026-11-15, above: `95963b5612ee0d494c7192eb31a8ade9c34068395adb2cb9bdede8db69638a35`)
(before the port problem's fold, 2026-11-15, above: `a894c8009f442e454c18b53caaaa6a23a7ad9a59f9a045a201afd44e2459c8c6`)
(before the lost stream's Start, 2026-11-14, below: `df04b28a2f32a3505d0451f14d5f4dbad62cc0643c8e194e95a2522806aba5bd`)
(before the R2 row lead, 2026-11-14, below: `99f2936b9cc484169664a01e8e7ed69aea47471522f01cd64c8894fd8872aaab`)
(before this comparison: `bb8ff923d1b36b02e3f82ff791115e205a3c636c050f46880958bf2b921b0b8a`)

**Hashed again 2026-11-12 for Run the check again's two findings** (the operator's test of item
2 on the NMAS host; C3360, C3361). The control's span now carries its row's id and
`data-live-part`, so one press leaves one control after its answer and after the list's live
redraw; and a press answered by a read the person did not start says, in the same place,
"Checked just now (HH:MM): still found" (or "no longer found", or "the check failed: …"), or
is busy on itself while a run it joined ends. Place, words of the idle and busy control and
every other region as compared; the control was already a logged deviation of board NA-R
(docs/STANDING_APPROVAL_LOG.md, "Needs attention: Run the check again on a row's Details
line"), and these are its states, no new region. Compared by the template diff and the real
browser test tests/test_recheck.py presses, not a new shot. Templates sha256 before:
`a2dd9064dceffd54c29c58dc5ebbf1d8d2ac264232a504fd19a344edfb08be0c`.

**Hashed again 2026-11-12, the same day, at the merge:** Run the check again posts to
`/v2/attention/recheck` (`v2.attention_recheck`) where it posted to `/attention/recheck`: a
press on the person's own page is a v2 route (tests/test_no_new_v1_capability.py). The control's
words, place and states are unchanged. Templates sha256 before:
`5d1ec52d7685515e31844b44ea3c13194009d3b21cd48ac32075d0b55952735d`.

**Hashed again 2026-11-12 for Run the check again** (the operator's overnight item 9: "A fix
made through Mercury re-runs the check that raised its row; the row offers 'Run the check
again'"; C3240). An opened row whose reading is a background check's ends its Details line
("since … · read <age> · <source>") with **Run the check again** and its (i), drawn by a new
macro, `templates/v2/_attention_recheck.html`, now compared with the rest: pressed, it is
**Checking…**, disabled and busy on itself, until the list is drawn again with the fresh
reading; a refusal ("Not run again: …", both operands) or a failed run ("The check failed …")
is said beside it, in place. The row's one line, What to do and every other region are as
compared; a row from a source read for every page draws nothing new. Board NA-R draws no such
control: **deviation**, logged in docs/STANDING_APPROVAL_LOG.md ("Needs attention: Run the
check again on a row's Details line"). Compared by the template diff and the page
tests/test_recheck.py draws and presses, not a new shot. Templates sha256 before (the four
templates then compared): `cdc42b110331edb52496d05e40f8dc7fa880f5325088ba594b86209cf946f070`.

**Hashed again 2026-11-12 for the background store** (C3166 slice 1; the operator's rule that
day: "every page draws at once from data the background already holds, shows each source's age
("checked 20 s ago") … there is no refresh button"). `_attention.html` draws the value the
background holds: the summary line gains "checked <age>" (when the list was assembled) and, when
older, "the oldest <age>" (its oldest source's read), each a stamp with its time on hover; a
source whose refresh failed adds "N refresh(es) failed, the last value kept: <sources>" to it,
and on its own line in What was checked "Its refresh <age> failed (<why>): what is shown is its
last good value"; What was checked gains a Checked column, each source's read time, between
Value from and Rows. Before the first value lands the list is one busy line, "Reading Needs
attention… Its sources are read in the background; this fills itself when their first value
lands." The list listens for the store's own announcement (`attention`), this page's own
acknowledgement, a hold's start and end, and a display name's change. The incident link below
is as it was compared. Every other region as compared. Compared by the template diff and the
pages tests/test_attention_store.py draws, not a new shot; board NA-R draws none of the three:
**deviation**, logged in docs/STANDING_APPROVAL_LOG.md. Templates sha256 before:
`917d18b106b382b9924d5debc6825594552a2398f0674aa6e6eb1d4b88d54508`.

**Hashed again 2026-11-12 for the incident page's first slice** (the operator's item 5: "so
the email and Needs attention link to one place per incident"). `_attention.html`: a
self-healing item about one incident (its record names an `hi-` id) ends its Why this
happened with **Open the incident**, a link to that incident's own page, beside the row's one
action and never a second one; every other row as compared. No board of this page draws it:
**deviation** (log: Board incident-page F built for Needs attention, 1). Compared by the
template diff and the row tests/test_incident_page.py draws, not a new shot. Templates sha256
before: `17d74797f049ce151f7f797f8e1f9624f70d1b8468238d122106b29c0a0a6e8f`.

**Hashed again 2026-11-12 for a heal's row in Recent changes** (the operator, that day: "A heal
reads "Heal r3 · by Mercury's self-healing""). `_recent.html`: a heal's receipt is drawn "Heal
<device> · <outcome> · N lines re-applied", by Mercury's self-healing, the policy's setter by
display name after it, N its configuration lines (never the `exit` closing a sub-mode); every
other row as compared. Compared by the template diff and the rows tests/test_deploy_receipts.py
draws, not a new shot; logged in docs/STANDING_APPROVAL_LOG.md. Templates sha256 before:
`b5e4bf34a6fb63674c7eefe797e6dbdf6a2ff6d0b6cc9af559d99531e8d71617`.


**Hashed again 2026-11-11 for a lost stream's severity** (C2970; the operator, 2026-11-10:
"Severity follows impact on service, not 'something broke'… Fix it in the provisioned Grafana
alert rule (its severity label), not by overriding it in Mercury's display"; 2026-11-11:
"Approved, for the video: C2970, telemetry loss is a WARNING while the device answers (escalate
only by folding). Build and gate it."). `_attention.html` gains two lines under a lost stream's
lead sentence, whether its device answers (`fx.answers`, amber when the reading cannot say or
the device missed its last probes) and, one line, what Mercury cannot see until the stream is
back (`fx.unseen`); and one block after What to do, drawn only on the row lost streams on
several devices make: "N devices under this item", each device's own row inside it, closed,
drawn by the same row markup (the row loop is `recursive`). The level's badge and section are
the ones compared: a lost stream's row is now in Warning, by its rule's label. No other row
moves. Board NA-R draws no row inside a row: **deviation**, logged in STANDING_APPROVAL_LOG
("Landing: lost streams on several devices are one Warning row with each device's row under
it"). Compared by the template diff and the rows tests/test_lost_stream_severity.py draws, not
a new shot. Templates sha256 before:
`f073f50f12f58170494dcc643d68a952868ed410565a443d18e457760ce5132e`.

**Hashed again 2026-11-11 for recorded closes** (the operator, that day: "The seven host-step
rows have no action, against our own rule. Add a recorded way to close one"; and for the
scheduled mutation run, "an acknowledge with reason and expiry"; log: Recorded closes).
`_attention.html`: a host step's row draws Open the Update page on its line, with its (i),
where it drew nothing, and in What to do in place of Update…; and the Acknowledged list draws
an acknowledgement with a declared expiry (a scheduled job's failed run) as "Acknowledged by
<name> until the next scheduled run (<when>): <reason>" (`said`). Every other row and every
other acknowledgement is drawn as compared. Compared by the template diff and the rows
tests/test_host_step_decline.py and tests/test_scheduled_job_acknowledge.py draw, not a new
shot. Templates sha256 before: `d4fbaddf4bfdb61a68112f162ffe3c47465a59ea162bd464dce8256424dc9441`.

**Hashed again 2026-11-11 after the operator's test of the held actions on the host** ("2. A
Needs attention row with a run in progress: the run's text on a SECOND line under the title;
only 'Open the run' on the right."). `_attention.html`: a held row's line draws the run's
words on a second line under its title (`held_run`), once on the row, and its right side
Open the run alone (`held_open`); under What to do, "Offered again when the run ends." and
Open the run. A row whose device is not held is drawn as compared. Compared by the template
diff and the rows tests/test_held_actions.py draws, not a new shot. Templates sha256 before:
`0ad1f5c974e4dba68c71ba13fae5b59ab3c4b7c247b691127b4ba296cb1b8596`.

**Hashed again 2026-11-11 after the operator's test of the first slice on the host** ("1. On a
Needs attention card, the last run is ONE line, collapsed by default: 'The last run, 3 h ago:
re-subscribed; the stream did not come back · 12 steps · Show'. Expanded on click. The full
detail stays on the result card."). `_attention.html`: a can't-fix row's steps taken are one
closed line under the cause, "The steps Mercury took: stopped at <step> · N steps · Show",
the stepper inside it (where the hash of 2026-11-11 below drew the stepper open); and the
held row's "Open the run" takes its address from the one macro that builds it (`run_href`,
`_macros.html`), the same address as before. Nothing else on a row moves. Compared by the
template diff and the row tests/test_run_outcomes.py draws, not a new shot. Templates sha256
before: `8dc969d036f434576a2ac665d0a3c0f84c1aac1f0b4c67b46df31516ad3c21fe`.

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_attention.html` and `_recent.html`, each place that
draws a person (who read or asked for Mercury's diagnosis, who runs one now, a Grafana
silence's author, who acknowledged a row, who made a recent change) now draws them through the
`people` filter, by display name (the name the person set, else the part of their identity
before the "@"), in the same element and position; the rows' own words, which their sources
write naming people by identity, reach the page through the same filter over the page's model
(`routes/v2._attention`). No region is added, removed or moved, and no other word changes.
Where the board draws an identity the built screen draws the name, a deviation logged once for
every screen (log: Display names: a person is drawn by display name on every screen). Every
other verdict stands.

**Hashed again 2026-11-11 for a held device's actions** (the operator, that day: "While a
device is held by a run, its actions must be disabled, saying 'running since <time>, by
<who>', with a link to the run."). `_attention.html` gains a macro, `held_line`, and one
branch in each of the two places a row's action is drawn (its one line, and What to do): a row
whose action opens an operation on a device a run holds now (`in_flight.mark_held`, read per
request from the hold the server refuses by) draws "<run> running since <time>, by <who>" and
**Open the run** in the action's place, and its action again once the hold ends (the list
also listens for `device_holds` and `in_progress`). A row whose device is not held is drawn as
compared; nothing else in the row moves. Board NA-R draws no held device: **deviation**,
logged in STANDING_APPROVAL_LOG ("Landing: a row's action is drawn as the run while a run
holds its device"). Compared by the template diff and the rows tests/test_held_actions.py
draws, not a new shot. Templates sha256 before:
`aeefc80da2b2d0f7510c64fa2a85b40d35ea660f048dad0ba98077bb638b1345`.

**Hashed again 2026-11-11 for the operator's request of that day** ("Every operation and heal
ends with a visible outcome on its card and under 'Finished' (success / partial / failed, with
the steps taken)"; Lab 10's item (b), "when it can't, notify an engineer with the steps
taken"). `_attention.html` gains one line, in an opened row's **Why this happened**, after the
cause: a self-healing can't-fix row (`attention._heal_cant_fix_rows`, `steps_taken`) draws
**The steps taken** on the one stepper (`_run_stepper.html`): the decision's steps, the one it
stopped at first, each with its state in words. No other row carries `steps_taken`, so no
other row moves; the steps stay under Details for the record as well. Board NA-R keeps a
record's steps under Details only: **deviation**, logged in STANDING_APPROVAL_LOG ("Landing: a
self-healing can't-fix row, opened, draws The steps taken"). Compared by the template diff and
the row tests/test_run_outcomes.py reads, not a new shot. Templates sha256 before:
`99803edad84391646e26be2eb567997783534c563c3cf45f7b3503205507599b`.

**Hashed again 2026-11-11 for the fix-it path** (board recurring-fixes, text only, self-signed
under the Phase 7 mode 2026-11-10: its step 1, the notification, and step 2's fallback, built
without Explain), compared by the template diff against the board's words (no shot: the board
is text; tests/test_seen_before.py draws the row through the real app on the worked example's
times). `_attention.html` gains one block, first in an opened row whose action is
`resubscribe` (`attention.stream_fix`): the lead sentence with the measured time, **Seen
before on <device> (when)** when a past loss matches (or that it could not be checked), **Does
it need you?**, and **Mercury's diagnosis** with when it was read (read, not made, absent or
unreadable), above What to do; and a macro that draws a record's moment for the viewer's zone.
Every other row is unchanged. The deviations are one line of the approval log ("Board
recurring-fixes built 1"). Templates sha256 before:
`4023bd656a6003a1a9cda804c7e3801a05d752a6194ab1ab3194a56b23e755ed`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The row's one line (step 1) | title · Needs you · since Nov 8, 21:30 UTC (37 h) | its severity, title, age and Re-subscribe…, as board NA-R draws every row; "Needs you" and the 37 hours are the opened row's sentences | **deviation** (log: Board recurring-fixes built 1) |
| The lead sentence (step 1) | "<device> has sent no telemetry to the collector for 37 hours. Monitoring for <device> is blind until it does." | the same words, the time measured from the alert's onset to the reading; the subscriptions named when not every stream of the device is lost; a reading past its promise said as the past | **same** |
| Seen before (step 1) | when it was seen, "fixed by hand on the console, by removing and re-adding the receivers. That fix held 31 minutes", Open that incident | when it was seen, what was lost and for how long, how it ended from what a record shows (a Mercury operation with its record; a configuration change in the device's log with its time; by itself), how long that held from the alert's clear, Open that incident | **deviation** (log: Board recurring-fixes built 1) |
| Seen before, a store unread (step 1's rule) | not drawn | "couldn't be checked: <why>", never read as never seen | **deviation** (log: Board recurring-fixes built 1) |
| Does it need you? (step 1) | "Yes: the fix changes <device>'s configuration, so a person approves it. If you don't, <device>'s telemetry stays lost." | the same words; for a device two networks hold, that no operation is offered and where the reason is | **same** |
| Explain (steps 1 and 2) | the button, busy on itself | not drawn: there is no Explain in this build (the row's kept Explain answer from Monitoring is unchanged) | **later** (the board's steps 2 and 3, By Nov 13: Explain's history retrieval and checked citations) |
| Mercury's diagnosis (step 2's fallback) | under "Couldn't explain: <why>", the finding in words, then Re-subscribe… | drawn directly above What to do: the finding in the record's words with when it was read and by whom, what it says to do next, then Re-subscribe… | **deviation** (log: Board recurring-fixes built 1) |
| Mercury's diagnosis, none (step 2's fallback) | not drawn | absent, not made and unreadable each said as itself; no control on the row runs the diagnosis | **deviation** (log: Board recurring-fixes built 1) |
| A source that can't be read (step 1's failure state) | "Couldn't read Grafana's alerts: <why>" with Read again | the source's own row, "Grafana alerts could not be read", with its reason; no Read again | **deviation** (log: Board recurring-fixes built 1) |
| Details for the record | under the row | what matched and why, what was searched, how each sentence was measured, in the row's collapsed record | **same** |

**Compared again 2026-11-10 for C2838** (re-subscribe a lost telemetry stream), by the template
diff (no new shot; tests/test_heal_resubscribe_v2.py draws the row and its card through the
real app): `_attention.html` gains one branch, for a row whose action is `resubscribe` (every
member a lost-stream rule of one device, `attention.resubscribe_action`): **Re-subscribe
<device>'s telemetry (<ids>)…** on its line, which opens the row to its card, drawn in What to
do when the row is opened (`templates/v2/_resubscribe.html`, read from committed intent), and,
for a device two networks name, the reason it is not offered. The boards draw an alert row's
action as Read the rule in Grafana: one deviation, logged ("C2838 1"). Every other row's line
and What to do are unchanged. Templates sha256 before:
`efb6c6240f451997636916e359ccba78cc0cbbac0fcf5fa20dff3d5d30c887e3`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A lost telemetry stream's row (C2838) | an alert row: Read the rule in Grafana | Re-subscribe <device>'s telemetry (<ids>)… on its line, its card in the opened row | **deviation** (log: C2838 1) |

**Compared again 2026-11-09 for C2817 and C2823** (the operator's three templates, "right as
drawn", 2026-11-09; ~/Documents/nmas-reports/2026-11-08T2000Z-human-readable-mocks.md), by the
template diff against the mocks' rows (no new shot: tests/test_heal_said.py and
tests/test_human_readable.py draw each row through the real app). `_attention.html` gains, for
self-healing's rows: a dry-run record's **Was that right?** on its line and its Right and
Wrong… in place (on a drift row it attaches to too); a can't-fix's **Open <device> (likely
cause)** first on its line and in What to do, with its hypothesis sentence; the cause's facts
under Why this happened, each at its time in the viewer's zone; and Acknowledge…'s field
asking for the cause. For every row, Details ends with its operands under a collapsed
**Details for the record**, after the devices, since and source. Each deviation from the
boards is logged ("C2817 1", "C2817 9", "C2817 11", "C2817 13", "C2817 14", "C2817 15"). Every
other row's line and What to do are unchanged. Templates sha256 before:
`fe0010daa9ae3bd8365f51182c2e91368365988467fd78ce124e001fd639f3fe`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A Tier 2 proposal's row (C2817) | Warning, "A fix waits for a person: …" (board H, artboard D) | Critical, "<device>: <what changed>. Mercury has a fix that restarts <process> on <device>: it needs your decision" (mock 1) | **deviation** (log: C2817 1) |
| A dry-run record's row (C2817) | board H's dry-run record on the device's History, marked there | its line plain (mock 2), Was that right? on it, Right and Wrong… in the opened row; no Open <device>'s History (a next step that only navigates) | **deviation** (log: C2817 9) |
| A mark, drawn again (C2809) | a grey line under the record | the answer chosen selected on its control, who and when beside it | **deviation** (log: C2817 10) |
| A can't-fix's row (C2817) | "Self-healing could not fix r1 …" with Open r1 | its line plain (mock 3a); Open <device> (likely cause) first where another device's open change is the likeliest cause, its hypothesis sentence in What to do | **deviation** (log: C2817 11) |
| Why this happened, a heal row (C2823) | the cause in Mercury's words | the decision's facts, each at its time, then a likely cause labelled as a hypothesis, then what Mercury did or would do | **deviation** (log: C2817 2) |
| Details for the record | the operands drawn open under Details | collapsed, last in Details, after the devices, since and source | **deviation** (log: C2817 13) |
| Times | not drawn | a self-healing record's times in the viewer's zone, UTC on hover | **deviation** (log: C2817 14) |
| Acknowledge…, a can't-fix | "Why this needs nothing more" | "The cause, if you know it (recorded with your name)" | **deviation** (log: C2817 15) |
| Every other row | Main.dc.html's rows | unchanged | **same** |
| A row's Details | alerts, since, source | unchanged above the record's disclosure | **same** |

**Compared again 2026-11-09 for C2824** (the operator, 2026-11-09: a change from outside
Mercury that broke something is never offered Capture), by the template diff (no new shot):
`_attention.html`'s What to do gains one branch, for a drift row whose action is
`drift_back`: **Put it back to intent…** (the device's Deploy card) and **Keep it: add it to
intent…** (its Intent tab, the editor open), each with its (i), in place of Capture <device>…
and Deploy intent to <device>…. The row's line draws its title as before ("r6 was changed from
outside Mercury, and something broke at the same time"), and its What to do label the two
actions in words. The boards draw a drifted device's row with Capture and Deploy intent only:
one deviation, logged ("C2824 1"). Every other row's line and What to do are unchanged.
Templates sha256 before: `89f6d0227bcdb1fd109a193d41838b9278c7af6dca1683404327d39ffe6be905`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A drift row whose change from outside Mercury broke something (C2824) | a drifted device's row offers Capture and Deploy intent (Main.dc.html's drift row) | Put it back to intent… and Keep it: add it to intent…, no Capture | **deviation** (log: C2824 1) |

Hashed again 2026-11-08 ~20:5x UTC for C2810, for one attribute: each row of Recent
(`_recent.html`) carries `data-key`, its stable key, which the live merge matches rows by;
nothing drawn moves. Compared by reading the diff, with no new shot. Before:
`a3b22694cd06df92af9d318cc7a10438d648711f6f7ecd3208a5ea3948d260e3`.

**Compared again 2026-11-07 for H26** (board H's amendment, artboard M's right column: the
analysis as the can't-fix row shows it), by the template diff (no new shot): `_heal_analysis.html`
gains, for an analysis that asked for reads, the loop's own words and a link to its first call
("AI analysis: asked for 3 reads; 2 run, 1 refused; second pass answered (History)."), and its
provenance counts its calls ("2 background calls …") and says a second pass carried the reads'
masked answers as device state. The board's "Asked Mercury for 3 reads: 2 run, 1 refused
(History). 2 background calls, $0.06." is drawn in the step log's words: **deviation** (log:
Board H built: the can't-fix row's reads line in the step's words). An analysis that asked for
none draws no such line, as before. Every other region is unchanged. Templates sha256 before:
`8b5c78abad06c3d87b1f3f0461ff83f9beb9b172fbab9dd0fa66baba569f88be`.

**Compared again 2026-11-07 for H17** (board H's amendment, item 1: 19.3's "the incident's step
log shows it ... with the list expanded"; artboard J's result, artboard L's notice): a
can't-fix row, opened, gains **Mercury's diagnosis** after Why this happened and before the AI
analysis (the order artboard L's notice gives: Mercury's facts, Mercury's diagnosis, the
analysis): its chip, the runbook, who ran it, its reads and devices, each hypothesis whole with
its strength and layer, what was ruled out, where it stopped, and a link to the device's History
with its (i); or that it is running, not made (its words), unreadable, not yet recorded on an
Alert incident, or not run by itself on a Never one (Diagnose… on the row runs one). No artboard
draws the row's own diagnosis block: one deviation, logged ("Board H built: a can't-fix row
draws Mercury's diagnosis in its own section"). Compared by the template diff (no new shot;
the walk's provider in tests/v2_context.py draws its done state). Every other region is
unchanged. Templates sha256 before:
`e6fb7548c903598671015aad67f1425cc912bca4de5d2f1f50a1eb075951df46`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A can't-fix row's diagnosis (H17) | not drawn on the row: artboard L draws Mercury's diagnosis in the notice, artboard J as Diagnose…'s result | its own section, "Mercury's diagnosis", between Why this happened and the AI analysis, each state said | **deviation** (log: Board H built: a can't-fix row draws Mercury's diagnosis in its own section) |

**Compared again 2026-11-05 for H16's second part** (board H's amendment, artboard I's
callout: "A can't-fix row on Needs attention carries Diagnose… too, the Never tier's
included"), by the template diff: `_attention.html`'s What to do gains, on a row carrying
``diagnose`` (`diagnose_page.from_incident`, the can't-fix rows only), **Diagnose…** with its
(i) and a line saying what it opens ("An adjacency is down" on the interface the incident's
alert named, toward the adjacency's other end, "Can't reach" toward a device unreachable, or
the dialog on its first choice), or "Diagnose… is not offered: <why>". Artboard I draws the
control by its callout only, so the placement after the row's own action is read from board
E's What to do: **same**. No other region moved. Templates sha256 before:
`fc12fb9529ab2d1cc5834c26c0da7a598e3b2a6b8480c2e421d1d1690eac7087`.

**Merged again 2026-11-04 ~20:2x UTC (H8 onto C2471):** H8's can't-fix branch and the halted
row's branch of `_attention.html` were compared apart; the merged template holds both,
unchanged, so the record compares the four templates at the merged hash. Before, on main:
`d6301a5476e7a4684fa8be5951377ae48448dd93db30252d4b08c3f7f182639b`.

**Compared again 2026-11-04 ~17:3x UTC for board H's artboard E, its second row** (C2471): a
halted network's row ("Self-healing halted on <network>: <why>") offers **Lift the halt…** on
its line, which opens the row to its reason and **Lift the halt**, drawn under What to do from
the row itself (`templates/v2/_heal_halt.html`, its own record docs/fidelity/heal-proposal.md).
Every other row's line and What to do are unchanged: the template gains a branch taken only by
a row whose action opens a halt. Compared from `heal-halt-page-1440`, `-1280` and `-390`
(tests/test_board_shots.py `test_heal_proposal`) against artboard E's second row. Templates
sha256 before: `eff778625a86abed48102a468b6c1bccf3194d45bde349d15de15637fbd1553e`.

**Merged 2026-11-04 ~17:5x UTC** (H8's branch, at
`c1bed3687f3c5361fb4a92557c11e33b4e63ceacd2daa91fbd16a606609f9f6e`): H8's record (below, ~02:5x) and artboard E's (~09:0x and
~16:4x) were compared apart, each on its own branch of `_attention.html`; the merged template
holds both branches, unchanged, so the record compares the four templates at the merged hash.
H8's before: `70b3222f713900b746caca142b7451d05955f61939e3bed7a460137604131e5d`; artboard E's:
`eff778625a86abed48102a468b6c1bccf3194d45bde349d15de15637fbd1553e`.

**Compared again 2026-11-04 ~16:4x UTC** (C2448's gate): Review the fix… gains
`data-next-acts="heal_proposal"`, the opener tests/test_next_steps_act.py holds every next step
to. An attribute nothing draws: no region moves, so no shot was taken again. Templates sha256
before: `e95e8e52736b0c4616a046c93cff2f49a8d52b0e2a6afc014fe316449ad8a3d8`.

**Compared again 2026-11-04 ~09:0x UTC for board H's artboard E** (H9, C2448): a self-healing
proposal's row ("A fix waits for a person on <device>") offers **Review the fix…** on its line,
which opens the row to the proposal's card, read when the row is opened and drawn under What to
do (its own record, docs/fidelity/heal-proposal.md). Every other row's line and What to do are
unchanged: the template gains a branch taken only by a row whose action opens a proposal.
Compared from `heal-proposal-page-1440`, `-1280` and `-390` (tests/test_board_shots.py
`test_heal_proposal`) against artboards D (the row's line) and E (the row opened). Templates
sha256 before: `4befa3244b1c2b8057d53182059c8f99649351766efd702aeff0b7fc8553ce4d`.

**Compared again 2026-11-04 ~02:5x UTC for board H's H8** (the AI analysis of a can't-fix,
docs/HEAL_TO_INTENT.md section 12; artboard D): an opened item whose row carries an incident's
analysis (`heal_analysis`, the `heal`/`cant_fix` row) draws, after Why this happened (Mercury's
facts, written by code), an **AI analysis** block loaded when the item opens
(`routes/v2.attention_heal_analysis`, `_heal_analysis.html`): what the analysis kept with the
incident, advisory, its label and score, the rationale, each hypothesis with its next step, or
its state in words (pending, not run, couldn't analyse, the provider not answering); opening it
sends nothing. Every other row is unchanged. Compared by reading the template against
artboard D's order (What to do, Mercury's facts, then the analysis), held by
tests/test_heal_analysis.py (the route's read, its states) and the v2 walk
(`_attention_heal_analysis`). Artboard D draws the analysis inline in the opened row; built,
it is its own block under its heading, loaded on open as Explain's is (board NA-R): a
**deviation**, logged in docs/STANDING_APPROVAL_LOG.md ("Board H, H8: the can't-fix row's AI
analysis loaded on open"). `_heal_analysis.html` joins the templates compared. Templates
sha256 before: `4befa3244b1c2b8057d53182059c8f99649351766efd702aeff0b7fc8553ce4d`.

**Compared again 2026-11-03 ~02:0x UTC for C2316** (the operator's rule for acknowledgements):
a band row's Acknowledge… form (an adjacency logged down, a chronic alert's series) gains one
choice beside the reason, "Until something new happens" or "A planned quiet period: N hours" (1,
2, 4, 8 or 24), and the acknowledged list draws a quiet period's expiry after the entry's band.
Every other row's form is unchanged. Compared by reading the template against board NA-R's row
and its acknowledgement (the board draws the reason alone), held by the v2 walk
(`_attention_quiet_period`) and tests/test_adjacency_log.py. One deviation, logged in
docs/STANDING_APPROVAL_LOG.md ("C2316's quiet period on the Acknowledge… form") and PHASE8_PLAN
19.1. Templates sha256 before: `1bcf40900190f3394b9572f8f4e214a3b52f54b08c1b17edd8ab89e28bfa5ab0`.

**Compared again 2026-11-03 ~00:5x UTC for C2315** (the operator's walk: "not recorded" read
as missing data): a row whose source records no start reads "start not tracked" in its corner
(its hover saying the source does not record when the condition began) and "its source does not
track when it began" in its meta line, where it read "not recorded" and "since not recorded";
a row with a start is unchanged. Compared by reading the template against board NA-R's row (its
corner holds the row's age), words only, no new shot; held by tests/test_needs_attention.py.
Templates sha256 before: `10aa2b6726730fcd537fdf48ec07d48dfe073805ae3906229d6a155b51af9942`.
(2026-11-02, NA-R part 2: an opened item says Explain, loaded from its alert's evidence pack,
or Why this happened, its cause written by code; compared from `nar-opened-page-1440` and the
real-browser test. Before: `e2f39caecee390c1c5bdd3cac33910682d347eec95247ca7fe5b68c45412361f`.)
(2026-11-02: the spend panel's control on a row's line carries its operation and How does this
work?, as its twin under What to do does; nothing else drawn changed.)

Compared again 2026-11-02 (board NA-R, `AttentionRedesign.dc.html`, approved 2026-11-01;
PHASE8_PLAN 20.6, part 1): `_attention.html` draws a collapsible section per severity, its
count in its heading, each item one line (severity, title, age, primary action) opened to What
to do, then Details; the summary counts by severity and links an operation's expected effects
to its card; Acknowledged is its own section. Shots (`test_landing_nar`): `nar-board-
AttentionRedesign-1440` beside `nar-page-1440` and `-1280`, `nar-opened-page-1440` and `-1280`
(the first critical item opened), `nar-phone-page-390` and `nar-phone-opened-page-390`. The
regions are in "Board NA-R" below; the earlier boards' regions for the row's anatomy now hold
one level down. Templates sha256 before:
`505bb09711857f1fe45631860f26fd10adb4198abd2c94458d8249c739818d84`.

Compared again 2026-11-01 (C2295), by the template: the Acknowledge… form of a row whose kind
asks a disposition (lines withheld as instructions) draws a choice before the reason (a true
positive, benign or a test, a false positive); every other row's form is unchanged. No board
draws an acknowledgement's disposition: **deviation**, logged in STANDING_APPROVAL_LOG. No other
region changed. Templates sha256 before:
`a8f86222680902c3742e7568e77154241c0b2e7841a9a88e9263798354604b87`.

Compared again 2026-10-28 (C2056): `_attention.html` gains one branch, for an action whose
`open` is `ai_spend_panel` (an AI spend row): "Open the spend panel", an outline button with its
How does this work?, opening the top bar's spend panel in place, and on a background feature's
row Settings › AI's "Open…" beside it as before. Compared by the template and a new shot,
`ai-attention-page-1440` (docs/fidelity/ai-spend.md, where the AI rows' region is held against
board AI2): the row's level, heading, cause, operands, meta and "Clears when …" lines are the
shape every row has; only the control is new. No region's verdict here changed.

Compared again 2026-10-19 (C1388): the Acknowledge form's answer is drawn in place at once. A
recorded acknowledgement closes the form, saying "Acknowledged.", and offers neither
Acknowledge… nor Cancel again; the row leaves at the list's next redraw. No answer within 6 s
closes the form, saying in amber that whether it was recorded is not known and that the next
redraw shows it. Cancel is drawn only on an open, unsent form. The form's hold marker reads
`data-editing="false"` once answered or closed. Compared by the template and the page
tests/test_live_redraw_keeps_form.py draws in a real browser, not a new shot: the change is
the words under the reason box and one button's visibility. The KnownNoise board draws the
button and the reason box, not what a sent form shows, so the answered states are a new
region, a deviation (below). No other region's verdict changed.

Compared again 2026-10-18 (C1277): a Grafana incident's members (`ops.members`, the list under
a row's operands) now draw, on each member a silence covers, "; silenced in Grafana by <who>
until <YYYY-MM-DD HH:MM> UTC (“<comment>”)", the words "silenced in Grafana" in bold and the
comment escaped, or "by silence <id>, whose author and end Grafana did not return" for a
silence Grafana's list did not return; and on every member its onset and the basis for it
("; onset 18 d ago (when the condition first held)"), as today's panel drew both. On hover: the
member's fingerprint, Alertmanager's start, where its device came from and the silencing ids;
the silence's id and matchers. Compared by the template and the page
tests/test_grafana_reader.py's `TestASilenceStaysARow` draws through GET /v2/attention, not a new
shot: the change is words inside a row's members list. The row's heading and cause already said
"(silenced in Grafana)" and the silence in words before this change; no board draws a member,
so the member line is a new region, a deviation (below). No other region's verdict changed.

Compared again 2026-10-17 (C1189, W4): Recent changes moved, byte for byte, from `landing.html`
into its own part, `_recent.html`, so it re-reads itself when a deploy or restore announces
(`nmas:deploy_job`); drawn once at the page's opening, it had read "No deploy or restore
recorded" on a page open before two deploys while the list above it drew them. Compared by the
template text, not a new shot: the card's markup is identical but for its opening tag, which
gains `id="recent"` and the re-read's three attributes (`hx-get`, `hx-swap`, `hx-trigger`), none
drawn; `landing.html` lost the card and its two macro imports and includes the part. The part
joins this record's templates, so a later change to the card is held here. No region's verdict
changed.

Compared again 2026-10-16 after C543 and C544 changed `_attention.html` (an unsaved deploy's
row opens Persist with its network; the rolled-back row draws Revert intent… and Retry with a
reason… as two links): the rolled-back row's region rewritten; no other region's verdict
changed.

Compared again 2026-10-16 (C493): the row's meta line names each device's network ("tw-a in
Branch", "r1 (Branch or Default)" for a name two networks hold), and each Open <device> link
carries the device's network. Compared by the template and the page the tests draw
(tests/test_attention_names_networks.py), not a new shot: the change is words in the meta line
and link addresses. "A row" rewritten, a deviation logged; no other region's verdict changed.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Main: an "N" square, "NMAS", no OBSERVE heading; BrandSidebar (later, approved): the Mercury mark beside "Mercury" over "Network Automation Platform", OBSERVE and SOURCE OF TRUTH headings | BrandSidebar's lockup, the gap in the sidebar's colour; OBSERVE (Monitoring, Topology, Show commands, Logs) and SOURCE OF TRUTH (Templates, NetBox, DHCP, Credentials), Help and Settings at the foot (capture 01) | **same** (as BrandSidebar, which supersedes Main's) |
| Sidebar, dark | BrandSidebar: the sidebar darker, the mark's teal unchanged | the same (`landing-dark-page-1440`; the operator's dark theme in capture 01) | **same** |
| Needs attention's count | a red pill on the entry with the number | the count, coloured by the worst row's level ("1" amber in capture 01); while the count is being read it shows "…" in the pill (C901) | **deviation** (log: Landing: the sidebar count shows "…" while it is read (C901)) |
| Top bar | Network picker, "Go to device by name or address", Integrations 6 of 7 with Grafana down, Live, Assistant, the person | on the fork (C4452): the picker, "Go to device by name", In progress, the AI chip, the Assistant, Status (the integrations strip and the live state in its menu, its dot their worst), the person with the theme in their menu | **deviation** (log: The fork's top bar: one Status menu, the theme in the user's menu) |
| Top bar with an update waiting | not drawn | on the fork (C4452): "Update available" is a line of the Status menu, the dot in the accent; nothing in the bar is cut (C901's truncation gone with the strip) | **deviation** (log: The fork's top bar: one Status menu, the theme in the user's menu) |
| Page head | "Needs attention" with an "Info" link, the sub line | the same heading and sub line; the help is the (i) beside the title, as on every v2 page | **same** |
| Summary | "5 items · checked 11 sources at 23:40", right-aligned | "1 item · 25 sources checked" under the sub line (capture 01), naming any source that could not be read; each row carries its own read time | **deviation** (log: Landing: the summary names what could not be read, each row its read time) |
| A row | level, what, cause, then the device link, since and the source's detail; the one action as a button at the right | level, what, cause, the operands, any attached finding ("Also: …"), device with its network ("r1 in Default", C493), since, read time and source, and "Clears when …"; the action under it (capture 01). The operands can be a source's raw words: "check:" with nothing after it and "state: not_checkable" in capture 01, a pasted exception in the walk's RIP rows (C893) | **deviation** (log: Landing: a row carries its operands and how it clears) (log: Landing: a row names each device's network, C493) |
| A row's action | one button named for the act (Persist s1…, Resolve r2…, Push now, Read again) | Open <device> for each device named, the action's words, and a button where the action has a control on v2 ("Open the Update page and say it is done", Update…, its (i), capture 01); a command with Copy where the remedy is a host command | **deviation** (log: Landing: an action is its words, with a button only where v2 has its control) |
| A Grafana incident's members (C1277) | not drawn: a row is its level, what, cause and action | under the operands, each member alert: its rule and kind, its device and where the device came from, its onset with the basis, and on a silenced member "**silenced in Grafana** by operator@example.com until 2026-09-30 10:15 UTC (“send log 2 test &lt;b&gt;”)", the comment escaped; an unresolved silence named by its id; the alert's and the silence's identity on hover (tests/test_grafana_reader.py `TestASilenceStaysARow`, through GET /v2/attention) | **deviation** (log: Landing: a Grafana incident's member draws its onset and any silence, who, until when and why (C1277)) |
| Levels | Critical red, Warning amber, Unknown grey, as the row's left edge and its level word | the same | **same** |
| A source that could not be read | an Unknown row: "This is not the same as no alerts" with the last good read | an Unknown row naming what failed, "This is not the same as nothing needing attention", and the summary says it | **same** |
| What was checked | collapsed: "11 sources, 10 within their promise · oldest: drift, 21 min of 30" | collapsed: "What was checked · 25 sources" (capture 01); opened, a table (source, what it found, value from with the read's duration, rows) and the acknowledgements in force | **deviation** (log: Landing: What was checked's summary is the count of sources) |
| Recent operations | a right-hand column: "Recent operations" with All in History, each with its outcome icon and colour (Partly done amber, Succeeded green), its detail line, time and who | "Recent changes" under the list, full width: deploys and restores from their receipts, the outcome in words with no colour ("deployed · 3 lines", a Mode B removal read like a merge), time and who; no link to History; drawn at page load, not live (C894) | **deviation** (log: Landing: Recent changes has no link to History and no outcome colour (a defect, register C650 follow-up)) |
| Many rows | five rows on the board | every row drawn expanded, worst first, with no grouping by level or source and no filter: 44 rows here run to about 9,500 px at 1440 | **deviation** (log: Landing: many rows are drawn expanded with no grouping (a defect, register C650 follow-up)) |
| C566's row (C566Coverage) | Templates: the profile's management sources section reaches no device, the network's `_common.j2` an older shipped version (9 devices); Bring in the shipped version…; Clears when every applying section renders | raised by the real source on the stale lab: the same words for 2 devices, the template and section as operands, "Bring in the shipped version…" with its (i), and how it clears | **same** |
| The rolled-back row | not on the boards | in the operator's W1 capture, r5's block read "neither has a screen yet"; compared again 2026-10-16 after C544's fix: it offers Revert intent… and Retry with a reason…, two v2 links to the device page's cards | **deviation** (log: Landing: the rolled-back row offers Revert and Retry, a row no board draws) |
| Known noise (KnownNoise sections 1 to 4) | the syslog row names its message; Classify as known noise… opens the card in place; classified lines listed under What was checked with the rate; the rate's Warning row | not built: C534 is LAB and parked in the register | **later** C534 (parked, LAB: the classification of a known message, built after C506) |
| Acknowledge… | on an event row (KnownNoise) | drawn on each row whose source allows it, the reason box in place, busy on itself (compared by the template and tests/test_acknowledge.py; none of this shot's rows offers it) | **same** |
| Acknowledge…, answered (C1388) | not drawn: the board shows the button and the reason box | once sent, Cancel is gone; recorded: the form closes saying "Acknowledged." and the row leaves at the next redraw; refused: the form stays open saying why; no answer within 6 s: the form closes saying, in amber, that whether it was recorded is not known and the next redraw shows it (tests/test_live_redraw_keeps_form.py, in a real browser) | **deviation** (log: Landing: a sent acknowledgement is answered in place within 6 s, with no Cancel once sent) |
| Live redraw | not drawn | the rows redraw without a reload: the walk's rotation rows appeared within about 20 s and left as Save All and the export ended (steps 34, 37 and 39; C539) | **same** |
| Phone (LandingPhone) | the heading with "5 items", "11 sources checked at 23:40", each row a card with its action full width, "2 more below" | the same card stack and summary; each card carries the row's whole anatomy (above) and its action at its own width; no "more below" (the page scrolls) | **deviation** (log: Landing: a row carries its operands and how it clears) |
| Phone top bar (LandingPhone) | menu, the network as a chip, a search icon, the integrations count, the person | menu, the 32 px mark and the network's name, the search box, the strip's dots, the theme menu, the person | **deviation** (log: Landing: the top bar carries no Assistant) |
| The drawer (NavPhone) | the mark, "NMAS" over "Network Default", an X, the entries, Integrations and Live in a box above Help | the mark and "Mercury", the entries under their headings, Help and Settings; no X (the scrim closes it, C475), no network line and no integrations box (both stay in the top bar) | **deviation** (log: Landing: the drawer has no close button, network line or integrations box) |

## Board NA-R (PHASE8_PLAN 20.6), part 1

| Region | Board | Built | Verdict |
|---|---|---|---|
| The summary | "1 critical · 2 warning · 1 acknowledged · 11 sources checked, read 16:40 UTC · 3 expected effects of r8's Reload are on its card" | "51 items · 9 critical · 39 warning · 3 unknown · 10 sources checked · 1 could not be read", the expected effects a link to the Reload's device page, which reopens its card | **same** |
| A section per severity | Critical · 1, Warning · 2, Unknown · 0, open or closed, the count in the heading | the same headings; Critical always open; Warning, Unknown and Acknowledged as this viewer last pressed them (this browser only) | **same** |
| An empty section | "· 0" only when it was open last, else left out | left out | **deviation** (log: Board NA-R built, part 1) |
| The item's line | severity, title naming devices, its age, the primary action | the same four; the title cut with an ellipsis on desktop, wrapped on a phone, whole on hover | **same** |
| Opened: What to do | the action, its button, Acknowledge…, How does this work?, "Clears when …" | the row's controls as they were, then Clears when, then Acknowledge… | **same** |
| Opened: Explain or Why this happened | the kept Explain answer for an alert-backed row; code-written Why this happened for Mercury's own findings | an alert's item loads, when opened, the same block Monitoring › Alerts draws for its first alert's pack (the kept answer, or Explain offered behind its cost; no call by opening); every other item, its cause under Why this happened, "Written by Mercury from its own record: no AI" | **same** |
| Opened: Details | alerts, since, source, the pack, under a divider | the cause, operands, alert members, Also, devices with their networks, since, read, source, under a divider | **same** |
| Acknowledged | its own section, each with who, when, the reason, Remove acknowledgement | its own section with who, when and the reason; no Remove acknowledgement (no route removes one yet) | **deviation** (log: Board NA-R built, part 1) |
| Nothing to act on | one line and What was checked, collapsed | "Every source answered and none reports anything a person must do." and What was checked, collapsed | **same** |
| The sidebar's badge | unacknowledged Critical and Warning items | unacknowledged items of every level, Unknown included (attention.badge_of) | **deviation** (log: Board NA-R built, part 2) |
| Phone | the severity above the title, the action under it | the same (`nar-phone-page-390`) | **same** |

**Compared again 2026-11-14 (the operator's R2: "The incident page, its Needs attention row
and the notification: The BLUF is at the top"):** a row about an incident that carries the
BLUF (`row.bluf`) leads its opened body, after Open the incident and in place of its own
cause, with What happened, Impact and How to fix it, the fix a link to the incident's page.
Every other row and region is unchanged. Compared by the template's diff and the page
tests/test_incident_bluf.py draws (`TestTheRowLeadsWithTheBluf`), not by new shots.

| Region | Board | Built | Verdict |
|---|---|---|---|
| An incident row's bottom line (R2) | not on board NA-R (its opened row led with the cause) | What happened, Impact, How to fix it after Open the incident, the row's own cause not drawn; its line's primary unchanged | **deviation** (log: Needs attention: a row about an incident leads with its bottom line (R2)) |

**Compared again 2026-11-14 (R1 and R2, one first action for a row and its incident's page):**
a lost stream's row whose incident offers Start AI troubleshooting (no code fix of Mercury's,
and the AI not started by itself: `fixit.auto.offers_start`) draws Start AI troubleshooting…,
a link to the incident's bottom line, as its line's primary in place of Re-subscribe, so the
row and the page offer the same action (`attention.first_action`'s ``start``). Every other row
and region is unchanged. Compared by the template's diff, not by new shots.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A lost stream's primary (R1, R2) | Re-subscribe on its line (board NA-R) | Start AI troubleshooting…, to the incident's bottom line, while its incident offers it | **deviation** (log: Needs attention: a row about an incident leads with its bottom line (R2)) |

Compared again 2026-11-24 (C2820's survey, item 9): in `_attention.html`, the departing lines'
header of a guard 4 hold reads "<device> differs from its intent by N lines" in place of
"departs from"; the same element, position and lines under it. Words only: no region changed,
no deviation. Compared by the template's diff, not by new shots. Templates sha256 before:
`a4ce21a025bb69c187ce971863af4c86fbd52e403762a0c012894bb947ab316a`.

Compared again 2026-12-07 (C2842): `_resubscribe.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `8faf8cbb47e8126b1b83210198dd35968c330c07bd753a8f6ec2330bb1c73a5b`.

Compared again 2026-12-08 (C2490): `_heal_analysis.html` draws one more state of a can't-fix row's analysis, "Not told, and not analysed: …" where it said "AI analysis: pending" for a can't-fix the notifier never passed within its 10 minutes, in the warning colour its couldn't-analyse, no-answer and capped states already take; the line's place and form are unchanged. Every verdict stands. Templates sha256 before: `4720e8e677d999b2edb7eae460c5e53f275e176b27c427ead59ccb8995f5c65f`.

Compared again 2026-12-08 (C4503; board availability-strip as amended, docs/STANDING_APPROVAL_LOG.md 2026-12-08): `_home_strip.html` draws one more row, "Shared path", above the device rows and in their form (its label in the host column, unlinked, with its hover; its 24 cells in the same colours), only when some hour had a probe no device of the network answered; each device's hours leave those probes out, so a drop every device shared draws one row, not one per device. The head says "the shared path; no device missed a probe on its own" when it is the only row. Every other region and verdict stands. Compared by the template's diff and the amended board's words, not by new shots. Templates sha256 before: `a122e85f89102fb794efe4f518ad9448d27e90d01310611e8e58de278bbb0270`.

Compared again 2026-12-08 (C3498): `_resubscribe.html` carries the incident the card was opened for (`fixit`, `proposal`) in the running card's refresh and in Open the card again… and Preview a re-subscribe again…, so a card opened again after a run is still the incident's and a repeat asks what is different now; three URLs' arguments only, nothing drawn moves (the template's diff is those arguments alone). Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `bf8c5df91bfaa436b7e104a39412e7b393e205ac7b672514d4229feb7854b0e2`.
