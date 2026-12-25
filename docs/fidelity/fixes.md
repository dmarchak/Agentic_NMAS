# Fidelity: Troubleshooting › Fixes (2026-11-18)

Boards: `docs/boards/fixes-list.html` (screen 1, the default view at 1280; revised 2026-11-16,
approved by the operator 2026-11-16 with three conditions, C3849 piece 2) and
`docs/boards/fix-manual-controls.html` screen 2 (New fix… pressed, approved by the operator
2026-11-16 with two corrections). The page was built in skip mode (a61bb071, da740aa1, cf4018c2,
74303566, 1e514200) and is compared here for the first time, by the skip-mode debt pass
(docs/FAST_LANE_DEBT.md).

Shots: the debt pass's own (an untracked shot beside tests/test_board_shots.py, its shots in the
operator's debt folder): `debt-fixes` at 1280 and 390 beside `debt-fixes-board` (fixes-list.html
shot whole at 1280 and 390), `debt-fixes-sorted` at 1280 (Name's header pressed), and
`debt-fixes-new` at 1280 (New fix… pressed), on the heal's lab (Default marked lab, in dry run)
with one saved fix (tests/test_saved_plans.py's BPDU guard match and fills, saved in Dry run from
a verified errdisable-recover run) and Mercury's 17 built-ins.
Templates compared: templates/v2/fixes.html, templates/v2/_macros.html, templates/v2/_fixes_shapes.html, templates/v2/_line_shapes.html
Compared again 2026-11-24 (the week plan's Stage 5, every setting's description): `_macros.html` gains the `setting_desc` macro, which only the Settings screens call; `fixes.html` calls none of it, so nothing on this page moves and no region's verdict changed. Compared by the templates' diff, not by new shots. Templates sha256 before: `8ee5ab408ce7c561531c2fd7f8a615dcbc1c2ba33ac2e2443760012b74daefa3`.
Compared again 2026-11-26 (Stage 5 step 6): a background read not read yet, or whose stored value cannot be read, says so in one set of plain words on every page (`not_read_yet`, `read_unreadable` in _macros.html: "The DHCP server has not been read yet. Mercury reads it every 5 minutes, and this fills itself when it has."), where each page named its reader and a product. No region moves; every verdict is unchanged. Templates sha256 before:
`d05390ff88fe3bd35bdafbc66d1a471b916fa6eb079ba4d936fbb718c240206f`.
Compared again 2026-11-26 (Stage 5 step 6): the logs not read yet are said in the one set of words every page uses (`not_read_yet`: "r3's logs have not been read yet: the last attempt failed, ... Not the same as r3 having sent nothing."), where it said "Reading Loki: Mercury's logs reader has not read it yet"; the macro's cadence is optional, unsaid where the page does not know it. Every verdict unchanged. Templates sha256 before:
`2acf1d18db8a27e15c53bc3179eaa56bc97fe49d6534a8dbb399746047f4c157`.
Compared again 2026-11-26 (Stage 5 step 6): where the page says something is not set up, it links the network's own Integrations tab (`integrations_link`: "Settings › <network> › Integrations"), where it said "(Settings › Integrations › Kea)" or similar in plain text. Every verdict unchanged. Templates sha256 before:
`154dfc9cfaa8cb28dbd29f593ba191c6d1ba0fe2da3200bc7e3ef535c1368ee6`.
Compared again 2026-11-27 (Stage 5 step 6): the count line ends with whether any fix has run ("none has run yet", or "N have run"), from the run records the list already reads. Templates sha256 before:
`68a8f81016dea7e9111826b6cacc16215823901ccb4740fa3e4c56fe36dfa9a6`.
Compared again 2026-11-30 (Stage 5 step 6): `_macros.html`'s `not_read_yet` gained a sentence and a words form for pages with nothing else to draw; its box, the form this page draws, is unchanged. Every verdict unchanged. Templates sha256 before:
`c6953fd7afa8cb97d5e44392ad88d539f59ec62f35c1ae26685bfeaf7a2ea112`.
Compared again 2026-12-03 (C4452, the fork `ux/redesign` only): `_macros.html` gains the `home` and `services` icons, which only the sidebar draws; nothing on this page moves. Its place in the sidebar changes (`base.html`, not in this record's templates): Fixes is the second page of Incidents, drawn beneath it, shot in Firefox at 1280 on the layout test's world; the "Where it is" row below is a deviation logged (docs/STANDING_APPROVAL_LOG.md, "The fork's sidebar: nine destinations"). Templates sha256 before: `e5890c06c3f4422fa74c5f509d60f00d6f1f0c63f4ae3e3b885253cae4dc8514`.
Compared again 2026-12-03 (C4452 step 4 part 1, the fork only): `_macros.html` gains `op_details`, which only the device's operation cards call; nothing on this page moves. Templates sha256 before: `e9df3f57012e8aaa9201b886ce9ab0b2379d40447e7904fc75d2d3a035eedcb4`.
Compared again 2026-12-03 (C4452 step 4 part 2, the fork only): `_macros.html` gains `op_details_rows`, the second form of the operation cards' Details, and `details_summary`, its summary line, which only operation cards and Apply's per-device fold call; nothing on this page moves. Templates sha256 before: `376a0685c7274bc43d15f87e2556f453aa7cabc89fa4605ba674605a8ee590fe`.
Compared again 2026-12-03 (C4452 step 4, the fork only): `op_details_rows`'s fold carries `data-keep` (C472), so a Details a person opened stays open across a live redraw; nothing on this page moves. Templates sha256 before: `36cd712750e04a6ece2d1bd82e5d3230c951273ec2f7a72c0b789edd19a5802f`.
Compared again 2026-12-04 (C4452 step 9c, the fork `ux/redesign` only): the page is Incidents › Self-healing's Fixes tab (board self-healing, artboard C): its heading is "Self-healing" with its (i), the control panel's tabs under it with Fixes current, and the sidebar's Self-healing item current; everything under the tabs is unchanged, at its own address. Shot in Firefox at 1280 (`tests/test_board_shots.py::test_self_healing`, `self-healing-fixes`) beside the board. The "Where it is" and "Heading" rows move, a deviation logged (docs/STANDING_APPROVAL_LOG.md, "Board self-healing: Incidents › Self-healing, one control panel"). Templates sha256 before: `1ebf86ecba1c57064f4797c0ce3698bc6b54a2d2f33f98c2581acab31984823e`.
Compared again 2026-12-05 (C4457): `_macros.html` gained one macro, `network_gone` (Settings' words for a network that is not one, which Settings and the Map now draw), which this page does not call. Nothing it draws changed; compared by the template's diff, not by new shots. Templates sha256 before: `b9aafb08c9315b03ba1efd57d21e6bce33760787211d2fc4df1c95a2174913cb`.
Compared again 2026-12-11 (C1811): `_macros.html`'s `INTENT_KIND` gains one state, `changed_since_measured` (amber), which only the Devices list and the device page draw; this page draws no intent state, so nothing on it moves. Compared by the template's diff, not by new shots. Templates sha256 before: `bc8383f176acca769e2de9bd2e849cc4f62d6bf55abdb43c7040cb96c62adcd4`.
Compared again 2026-12-11 (C1811's age half): `INTENT_KIND` gains `at_intent_old` (grey), which only the Devices list and the device page draw; nothing on this page moves. Compared by the template's diff. Templates sha256 before: `ede3f9be1b47c55353f44c50e2569d11a4144e9184e39383e5acbff56ce2e439`.
Compared again 2026-12-14 (C3291): `_macros.html`'s `clock` comment names its new 'date-year' form, which only History › Query draws; nothing on this page moves. Compared by the template's diff. Templates sha256 before: `4e044d94bd6860eb78addcd88be0623e2fe17c0198fa3ff935c15526322871d2`.
Compared again 2026-12-14 (C3562): `_macros.html`'s `icon` says its stroke (no fill, the text's colour, 2 wide, round ends and joins) once in the stylesheet's `.ico` rule rather than on every icon's tag; every icon draws as before and nothing moves. Compared by the template's and the stylesheet's diff, not a new shot. Templates sha256 before: `4a6366a1eb0768e8cdd2aceffd2dfd258271a89a6025fce4f61db657295d9c5a`.
Compared again 2026-12-19 (C3777): screen 1b, the command shapes waiting on an admin, above the list and only while one waits (`_fixes_shapes.html`, `_line_shapes.html`), shot in Firefox at 1280 and 390 beside the board; the first shot showed the rows running off the card (C4576, fixed in the same commit). Every other region is unchanged; its row below is new. Templates sha256 before: `38950f9059fb4cd3215ad33e436a61ad80abd8f71080eb2bb49f083f6ea0f448`.
Compared again 2026-12-19 (Only `check_again` in `_macros.html` changed (C2512: one sentence in place of the button while GitHub is turned off), a macro Update and About draw and this page does not; nothing this page draws moved.)
Compared again 2026-12-24 (C4577): below 700 px each fix is a block, every cell but its name under its column's name (`data-l`, the stylesheet's shared `.stack-table`, which Record stores uses too, C1703), where the table wrapped its names and sources a few letters to a line; the Phone row below says so. The board draws no phone width. Compared in Firefox at 488 px by tests/test_fixes_page.py `test_at_phone_width_each_fix_is_a_block_that_fits_its_card`, not by new shots. Templates sha256 before: `82e18a11e0974ac098a8edff51582e327bd7d04af05cf05712458a5c4bfddfb6`.
Compared again 2026-12-24 (C2719): each program line inside a section is drawn with the guide the deploy card draws (`program_lines`, C2700: a `│` per level, generated content before the line's own leading spaces, never its text), in the batch Apply's and the combined deploy's previews (`apply-program`, no line mark) and in Restore's program; a flat program draws as before. Nothing else moves; no deviation. Compared by the template's diff and tests/test_unmodelled_children_depth.py, not by new shots. Templates sha256 before: `43f576bc7b61eb146398f9c744e6a5826a2508f7faf3f871a130029166eb272c`.
Compared again 2026-12-24 (C4540): `_macros.html`'s `stamp` (an age) says its instant on its hover as `clock` does, "2026-12-14 13:01:00 UTC", where it said the raw ISO instant; a hover's words only, nothing drawn moves and every verdict stands. Compared by the template's diff. Templates sha256 before: `376513c5372918426112cd3be4edd7662295dfb5d61bbee885eda43d629f8879`.
Compared again 2026-12-24 (C4398): `_macros.html` gains `not_set_up`, the one macro saying an integration is not set up; the live device logs, Syslog by device, DHCP owner line and Discovered pages draw it with their words unchanged, so the drawn text and markup are as before and every verdict stands. Compared by the templates' diff. Templates sha256 before: `7fb7e25ef214a2b3aa5b71994d80dd80f124ec110ab1683c5c0fe99310c2ea44`.
Compared again 2026-12-24 (C4398): `not_set_up`'s parameters are renamed apart from the pages' carried keys (nsu_why, nsu_unset, nsu_list, nsu_setting), so the context walk no longer counts a page's 'list' or 'integration' as drawn; the drawn text and markup are unchanged and every verdict stands. Compared by the templates' diff. Templates sha256 before: `b70b055c4280cf6e4cd173ab82f92f9ec9f9834aac3ab95767e848855dcdbe6e`.
Compared again 2026-12-25 (C1102): each submit button of this screen's GET forms (the form's Remove and Add a line…) is busy on itself while its answer is out, with its own busy words ("Removing…", "Adding a line…"; tests/test_v2_busy_on_itself.py `test_c1102_every_get_form_s_submit_declares_its_busy_words`); busy words show only while an answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `40de85fc6f026f5c36b56e8e4a9c14c39d9d88d56c369cbac06ba350191bc9d9`.
Templates sha256: `f104dd98b389d857d178bcfdd1e1b695180a998d6d059db04862c1dc221420ff`

`_macros.html` is folded in here (a61bb071 changed it for this page; it was in no record); every
page draws it, so a change to it asks for this page to be compared again.

**Not yet checked by tests/test_board_fidelity.py:** `fixes.html` is on tests/signed_off_screens.py's
list but not in that file's `RECORDS`; the line `"fixes.html": "fixes.md",` there makes the check
hold this record (a test change, left to the test pass).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is | Troubleshooting › Fixes in the sidebar, after Incidents, before Self-healing | on the fork, Incidents › Self-healing's Fixes tab: the sidebar's Self-healing item, the second page beneath the Incidents destination, current (`base.html`, modules/nav.py) | **deviation** (log: Board self-healing: Incidents › Self-healing, one control panel) |
| Heading | "Fixes" and its (i) | "Self-healing" and its (i), then the tabs Overview, Fixes, Guards and Runs, Fixes current (board self-healing, C) | **deviation** (log: Board self-healing: Incidents › Self-healing, one control panel) |
| New fix… | none: "a fix is saved from an incident's 'Save this fix' card, so the page has no New button" (screen 1); New fix… at the head's right on fix-manual-controls screen 2 | New fix… at the head's right with its (i) (da740aa1, the operator's manual controls of 2026-11-16, which supersede screen 1's note) | **same** (fix-manual-controls screen 2) |
| Command shapes waiting | screen 1b (C3777, 2026-12-19): between New fix…'s place and the summary line, each shape's row with Approve the shape, other networks counted with a link | the same, drawn only while one waits | **same** |
| The summary line | "6 fixes · 2 saved (1 Automatic, 1 Manual only) · 4 built-in · checked 12 s ago" | "18 fixes · 1 saved (1 Dry run) · 17 built-in": the same counts by mode, no age | **deviation** (log: Troubleshooting › Fixes: one sortable table, not the Saved and Built-in groups) |
| Search or filter… | one link opening search and the filters | the same, the search and the Saved, Built-in and Deleted filters behind it, filtered on the server | **same** |
| The list | two cards, Saved and Built-in, each row three lines (name · what it fixes · how it runs and its record) with its mode's badge first and "last <time>" at its right | one table, sortable by any header (kept in this browser only), columns Name, Mode, Source, Fixes, Runs, Last run; its default order Mode, then Last run newest first; one line a fix | **deviation** (log: Troubleshooting › Fixes: one sortable table, not the Saved and Built-in groups) |
| A row's name | a link to the fix's own page | the same | **same** |
| A row's mode | Automatic, Dry run, Manual only as a badge | the same badges, Off for a built-in its network turns off | **same** |
| A row's source | "saved from an AI plan Sam approved", "from campus's fix kinds" in its third line | the Source column: "Person", "AI", "Mercury built-in" | **deviation** (log: Troubleshooting › Fixes: one sortable table, not the Saved and Built-in groups) |
| A row's record | "4 runs, all verified", "2 dry-run records, nothing changed" | the Runs column: "0 healed", "1 · 1 verified" (runs · verified), and Last run's time or "never" | **deviation** (log: Troubleshooting › Fixes: one sortable table, not the Saved and Built-in groups) |
| A row's words | "Fixes: an access port err-disabled by BPDU guard, once the BPDU source is gone" | the Fixes column in the fix's own words; two built-ins read "its telemetry telemetry-lost" (a condition's key drawn as words; registered by the debt pass), "its telemetry lost" since C4032 (2026-11-24: each condition said by `bluf.TABLE`'s plain words) | **same** |
| Large fleets | the groups collapse, each its first 20 rows, the rest counted | the table's first rows and the rest counted under it (`fix_page.LIST_SHOWN`) | **same** |
| Sorting | not drawn | a header pressed sorts by its column, ▲ or ▼ beside it (shot `debt-fixes-sorted`: by Name, ascending) | **deviation** (log: Troubleshooting › Fixes: one sortable table, not the Saved and Built-in groups) |
| New fix…'s form (fix-manual-controls screen 2) | the form in place under the head: Name, Description, What it fixes, Sends (a shape per line, Add a line…), Checks before, Verifies after, the preview on an example, Save as Manual only and Cancel; New fix… busy on itself while the form is open | the same sections in the same order, above the summary line; Save as Manual only disabled until a name and a line are given, saying so; New fix… not drawn busy while the form is open | **deviation** (log: Fixes: New fix… is not drawn busy while its form is open) |
| Phone | not drawn | below 700 px each fix a block, its cells under their columns' names (C4577, 2026-12-24); the head, the summary and the link stack | **same** |

**Compared again 2026-11-25 (C3859, the operator, 2026-11-16: "Delete on every row of the Fixes
list, not only on the fix page"):** by the template diff, not by new shots. In `fixes.html`, a
saved fix's Name cell gains, after its name, a small **Delete…** link (**Restore…** for a
deleted fix) opening the fix's page with its reasoned confirm open; a built-in fix's row has
none (a built-in fix is read-only). No column is added; the sort keys are unchanged.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A row's Delete… (C3859) | the board's rows draw no Delete | Delete… beside a saved fix's name, opening its page's confirm | **deviation** (log: C3859 Delete… visible on the fix page and on each Fixes row) |
