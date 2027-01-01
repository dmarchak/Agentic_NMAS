# Fidelity: Troubleshooting in the sidebar, and Troubleshooting › Incidents (board T)

**Provisional, operator review pending** (the operator, 2026-11-13: "GUI boards: approved
provisionally for initial implementation and testing (board R, board T the Troubleshooting
sidebar, review items)"). The sidebar's Troubleshooting section and the incidents list as
built, compared region by region with board T
(`~/Documents/nmas-reports/boards/troubleshooting-nav.html`: part 1, the sidebar before and
after; part 2, what each item opens; part 3, where every screen goes; part 4, Incidents › Open
as it would first draw), the GUI review's proposal 17 and finding IN9
(`~/Documents/nmas-reports/gui-review.md`). Compared by the templates against the board's
parts and the pages tests/test_incidents_list_v2.py draws (the incident page's three planted
fixtures together on one network, and 900 incidents), not from board shots: the board is not
on the mockups canvas, so tests/test_board_shots.py has no file for it yet. A shot comparison
at 1440, 1280 and 390 is the operator's review's. The incident page's breadcrumb is compared
in `incident.md`.
Compared 2026-11-13.
Templates compared: templates/v2/incidents.html, templates/v2/_heal_auto_chip.html, templates/v2/base.html, templates/v2/_control_strip.html, templates/v2/_incidents_board.html
Compared again 2026-11-15 (Gate 2, C3748, with board G2,
`~/Documents/nmas-reports/boards/g2-control-strip.html`): the control strip above the tabs,
the top bar's chip opening Needs attention's strip and saying when AI troubleshooting starts by
itself, and a closed incident's "fixed by" drawn by display name (C3715). Compared by the
templates' diff and tests/test_incidents_list_v2.py's and tests/test_heal_batch.py's pages, not
by new shots. Templates sha256 before: `8cd0ac4bce918c2a737dbb069716bb223297755ed6e5f00acf4f39ea5018205e`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The control strip | board G2 part 1; board T draws none | the strip, for the page's network, above the tabs | **deviation** (log: Incidents: the control strip above the tabs (C3748)) |
| The top bar's chip | board T: Auto alone, opening Settings › Self-healing | Auto or AI on, opening Needs attention's strip | **deviation** (log: The top bar's status chip opens the control strip, and shows the AI toggle (C3748)) |
| A row's AI investigation (Gate 2) | board T draws none | "AI investigating since HH:MM", then its one-line outcome, under the row's device line | **deviation** (log: Incidents' and Needs attention's rows say "AI investigating since HH:MM", then the AI's one-line outcome (Gate 2)) |

Compared again 2026-11-15 (Gate 2, C3769): the strip's AI switch as board G2 part 3 amends it,
and a row's AI investigation line. Compared by the templates' diff and
tests/test_ai_troubleshoot_control.py's pages, not by new shots. Templates sha256 before:
`345e3a9c6172ca187c7ac0e60c0e5545e5aae7fd597a29771e23a5cb9d61d27c`.

Compared again 2026-11-15 (Gate 2's follow-up): the strip no longer opens Turn on…'s form
under its AI switch. Compared by the template's diff. Templates sha256 before:
`89d9cada0ab00fdefc455f6c463d547110d7cb1a08b868e3473ef11504acb1b2`.

Compared again 2026-11-15 (the combined gate's tree): base.html as committed, without the
toolbar assistant's Assistant button and chat panel shell, which are not in this tree (they
land with the assistant's own change, and are no region of this page's board). Compared by the
templates' diff: no region drawn differently. Templates sha256 before (base.html with them):
`22b8b5eb98b52ae5846010c1c771c7b958d08ae15ab6c69ba74e6e35677a4ced`.

Compared again 2026-11-15 (tests/test_v2_layout_in_a_browser.py's help links): the control
strip is a card for its help links, one in words ("How does the Self-healing toggle work?"),
the AI switch's the (i) alone, its padding, gap and corner kept as the strip's
(`.ctl-strip.card`); no region moves. Compared by the template's diff and the browser's
help-link measurement, not by new shots. Templates sha256 before:
`7887822430135b8b536f95de82bff6c7a4aeb2d794fb98659401da2c50ae9b86`.

Compared again 2026-11-15 (the operator's item 2, C3789: "keep it only on Incidents"): the
strip is this page's alone, drawn as compared; its template gains the run part Needs attention
draws (no element of this page moves), its toggle records this page as where it was pressed,
and the top bar's chip opens this page's strip. Compared by the templates' diff and
tests/test_heal_batch.py's and tests/test_incidents_list_v2.py's pages (the chip pressed in a
real browser lands on this page's switch), not by new shots; every region's verdict unchanged
(log: The control strip on Troubleshoot › Incidents alone; Needs attention keeps its run part
(C3789)). The hash below is over the working tree, which also holds the concurrent edit to
base.html (the assistant's chat panel), compared by its own build. Templates sha256 before:
`9319bd3d534aca97b6b2d01e5ed848ef23424b2fe8da9cadacbe8da22081700a`.

**Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; becced07 to 962b2baf,
fifteen commits; board R5's artboard 2 and the GUI redesign brief's board 4.2):** the page as
board R5 (docs/boards/r5-simple-by-default.html, approved by the operator 2026-11-15 with four
changes) draws it, and the fleet view above R5's list (board 4.2, design/incidents-board.html,
self-signed under the Phase 7 mode 2026-11-18; docs/STANDING_APPROVAL_LOG.md, "The Incidents
page's fleet view"), whose template `_incidents_board.html` joins the compared list (it was in
no record). Also since the last comparison: the strip's Self-healing On may last until someone
turns it off (cd0aa4cc), every switch flips at once and its work runs after (8f1d8006), Fix all
and the batch card are gone (70e89a47, d8614a4d), a row shows the live step while Mercury works
on it (bad52d54, 2f368606), the tabs' counts redraw with the list (8f1d8006), and the top bar's
Auto chip says "until turned off" for an Auto with no expiry (962b2baf). Shots: the debt pass's
own `debt-incidents` at 1920, 1280 and 390 (the heal's lab with tests/test_incident_page.py's
healed and can't-fix incidents) beside `debt-incidents-board` (design/incidents-board.html at
1920, 1280 and 390; the board's own shots are in design/shots/), and R5's file shot whole
(`debt-r5-needs-attention-board`, its screen 2 this page). Templates sha256 before:
`22671d63f0fea528ab83b514243ff0f0acd1adbd5b898275bfe558e31c64f0c2` (without
`_incidents_board.html`).

| Region | Board | Built | Verdict |
|---|---|---|---|
| R5: the page's sub-heading | dropped | dropped | **same** |
| R5: the strip's labels (change 2) | "Self-healing: Off (dry run)" / "On until HH:MM"; "Automatic AI troubleshooting: Off" / "On" | "Self-healing: Off (dry run)", "On" (until turned off) or "On until …" by the clock; "Automatic AI troubleshooting: Off" / "On" | **same** |
| R5: the strip's one line | "While it's off, a person starts the AI. …" | the same sentence, its second part the catch-up line when there is one | **same** |
| R5: the strip's (i) | none beside the switches | the (i) beside each switch | **deviation** (log: R5: How does this work? kept beside each switch and button) |
| R5: the strip's Details | the settings, the three levels, who changed each | each switch's state in words and its settings link | **same** |
| R5: tabs, summary and Search or filter… | tabs, "3 open · 3 warning", one "Search or filter…" link | tabs "Open · N" and "Closed · N" redrawn with the list, "1 open · 1 needs a person", the search and device filter behind the link | **same** |
| R5: the batch card (changes 1 and 4) | as on Needs attention | not drawn: guard 6 holds nothing (9ffa279d), each incident its own row | **deviation** (log: Needs attention: no batch card since guard 6 holds nothing) |
| R5: a row's three lines | badge, title link, impact, status, since | the same; its device and id on the title's hover; while Mercury works on it the status is the live step with its seconds | **same** |
| R5: a row's badge | its severity, "Warning" | its state, "Needs a person", and under it the row's autonomy ("Manual", "Self-heal", "AI + approval", board 4.2) | **deviation** (log: R5: Incidents' rows keep their state badge) |
| R5: a row's words | the board's sample words | Mercury's own tables (a can't-fix's status still names `scripts/nmas-removal-probe`, C3506, open) | **deviation** (log: R5: rows' words are Mercury's own tables, not the board's samples) |
| R5: phone (390) | lines wrap rather than cut | the title is cut with an ellipsis ("edge-b: access list added on GigabitEthernet2 ou…"), whole on hover | **deviation** (log: R5: some of a row's lines are cut at phone width, whole on hover) |
| 4.2: the head | "Incidents", "Default network · live · 17:58:40 UTC", "Self-healing On (since …) · Automatic AI Off" at the right | the heading and its (i); the network in the top bar; the switches in the control strip under the heading, "checked just now" beside the tabs | **deviation** (log: The Incidents page's fleet view: the 30-day outcome strip, category tiles with their trend, and each row's autonomy) |
| 4.2: the category tiles | seven: Interfaces, Config drift, Routing, Telemetry, Reachability, Syslog and alerts, SDN, each its open count, "N opened since Nov 7" and a 30-day line; SDN "needs: SDN detections as incidents" | a tile only for a category the store holds an incident of ("Config drift · 1 open · 0 in 30 days", no line drawn for a window with no detection), and SDN and Telemetry each a "needs: …" tile | **deviation** (log: The Incidents page's fleet view: the 30-day outcome strip, category tiles with their trend, and each row's autonomy) |
| 4.2: the outcome strip | a card: "Nov 11 – now · 63 incidents", "77% of the 56 closed self-healed", then 43 self-healed, 9 AI-fixed, 0 human-fixed, 7 open now, 3 not a fault, 1 closed unfixed | one line: "Last 30 days: 0 self-healed · 0 AI-fixed (approved) · 0 person-fixed · 0 open", those closed without a fix beside them when there are any; no share; "open" counts the incidents detected in the 30 days, so the shot reads "0 open" beside "Open · 1" and the tile's "1 open" (registered by the debt pass: the board's figure is "open now") | **deviation** (log: The Incidents page's fleet view: the 30-day outcome strip, category tiles with their trend, and each row's autonomy) |
| 4.2: the filters | state chips (All open, Detected, Self-healing, Diagnosing, Fix proposed, Needs a person, Closed), a search box, Export CSV | R5's Open and Closed tabs and "Search or filter…"; no state chips, no Export CSV | **later** (the log's "Not built tonight": CSV export; the chips are R5's tabs and groups) |
| 4.2: the table | one sortable table: Device, Issue, Lifecycle, Action, Age, Autonomy, Recurred, grouped by Needs a person and Self-healing now, Closed today folded | R5's grouped rows (Needs a person, Mercury working, watching), each its three lines with the autonomy badge; no Lifecycle, Recurred or sorting | **later** (the log's "Not built tonight": column sorting and "recurred ×N") |
| 4.2: phone (390) | the head, the chips wrapping, the search, Export CSV, each row a stacked card | the strip, the tabs, the outcome line, the tiles two to a row, the summary, the rows | **deviation** (log: The Incidents page's fleet view: the 30-day outcome strip, category tiles with their trend, and each row's autonomy) |
| Fix all and the switch-on batch | board G2 parts 1 and 2: the strip's run on THE stepper | the switch flips at once and answers "Starting N fixes…" in the strip; the run is each incident's own row and card | **same** (board G2's run part, its words the operator's of 2026-11-16) |
| The top bar's Auto chip (962b2baf) | board T: "Self-healing: Auto until <time>" | the same, "until turned off" for an Auto with no expiry, sorted after every Auto with one | **same** |

Compared again 2026-11-24 (the week plan's Stage 4, docs/design/assistant.md as amended
2026-11-23): `base.html`'s toolbar Assistant button is drawn on every page, disabled while the
Assistant is off and greyed while hosted AI is off (compared in docs/fidelity/in-progress.md;
log: "The Assistant's button is drawn disabled while it is off"), and its panel names the page
it opened on. The button and the panel are no region of this page's boards, and nothing of the
page, its strip or its fleet view moves; every verdict above stands. Compared by the templates'
diff, not by new shots. Templates sha256 before:
`ad1623beabe78426a9b62742731020cecad0e1ba928682bfc5d39275fda962d7`.

Compared again 2026-11-24 (C3969): `_control_strip.html`'s two comments say the Self-healing
switch turns Auto on until someone turns it off (it had said "for the default duration");
comments only, nothing drawn changes, no deviation. Compared by the template's diff, not by
new shots. Templates sha256 before:
`560f2e016be7ea1c4245b0cb5a36db2df6725daa2db474f47761304b6c199ef8`.
Compared again 2026-11-25 (the shared frame, Stage 5 step 1; the operator's GUI pick: "the assistant is a side panel the page reflows around, not a drawer over a dimmed page"): `base.html`'s body carries `side-open` while the assistant's or the help's side panel is open, and at 1100 px and wider the page's frame gives up the panel's width, so the page reflows beside the panel and nothing is under it; narrower, the panel covers the page's edge as before. No region of this screen moved while no panel is open, and none is drawn under an open one; no deviation. Compared by the template's diff and tests/test_ai_assistant_stage2.py's `test_the_page_reflows_around_the_open_panel_never_under_it` in Firefox at 1366 wide, not by new shots. Templates sha256 before:
`825fd90a945d27a478b1c5d6578e4e4aecf552e5f484799c867e7c7d1d720e0b`.
Compared again 2026-11-26 (Stage 5 step 6): the summary ("No incident is open on <network>.", or the counts by group) now leads the live region, above the period's board, where it followed the board; shot in Firefox at 1366. Its region's verdict is unchanged (the same words); one deviation logged (Stage 5 step 6: Incidents' answer before its board). Templates sha256 before:
`8584cffdb86747fdfbf8021826193d8556d95beb012d2f47a29d344db23e04e6`.
Compared again 2026-11-28 (the assistant as a continuous chat, board assistant-chat): `base.html`'s assistant panel shell gains its left edge's resize handle (drawn only while the panel is open) and the page loads `nmas_assistant.js`; with the panel open the frame gives up the width the person dragged it to (`asst-open`). No region of this screen moves and none is drawn under the open panel; every verdict stands, no deviation. Compared by the template's diff, not by new shots; the panel itself is docs/fidelity/assistant-chat.md's. Templates sha256 before: `7266623edd1bc83440d6097baa4ff8053ce60b68f6571284c9a3de714d3b7101`.
Compared again 2026-11-28 (the same change's follow-up): `base.html` loads `nmas_assistant.js` only where the Assistant's panel is drawn (the Assistant on). Nothing drawn changes; every verdict stands. Templates sha256 before: `6a3e80ad719703e22689f47251de4cb3c5d853742045c8cf2f5823192dbe7bd3`.
Compared again 2026-11-28 (the operator: "Remove it from the sidebar"): the sidebar's Troubleshooting section draws Incidents and Fixes; Self-healing left it, as it only opened Settings' Self-healing tab. The page's own regions are unchanged and every verdict stands; board T's Self-healing item is a deviation logged (docs/STANDING_APPROVAL_LOG.md, "Sidebar: Self-healing removed"). Templates sha256 before: `2c6f3339b6faa467f5d86236fb2cc15bed6b48b4ce283e1f8d2a17532370bd6d`.
Compared again 2026-12-03 (C4452, the fork `ux/redesign` only; the operator, 2026-12-03: "Approve all, but implement as a fork"): `base.html`'s sidebar is drawn from modules/nav.py, nine destinations and no section headings; on this page Incidents is open, its pages Incidents (current) and Fixes beneath it. Shot in Firefox at 1280 and 420 on the layout test's world: the page's own regions are unchanged, and at phone width the sidebar is still the drawer. The sidebar regions below change: board T's TROUBLESHOOTING section is a deviation logged (docs/STANDING_APPROVAL_LOG.md, "The fork's sidebar: nine destinations"). Templates sha256 before: `a7400c13014a38b66e9a8ceb27d621cdee74fd33c52d6229294da23e79a5d7a7`.
Compared again 2026-12-03 (C4452 step 2, the fork only): `base.html`'s top bar keeps the network, Go to device, In progress, the AI chip and the Assistant, then Status (a dot and its word) and your name; Live, Integrations, Self-healing in Auto and Update available are lines in Status's menu, and the theme is in your name's menu. Shot in Firefox at 1280 on the layout test's world, the menu open and closed; the page's own regions are unchanged. The top bar's Self-healing row above is a deviation logged (docs/STANDING_APPROVAL_LOG.md, "The fork's top bar: one Status menu, the theme in the user's menu"). Templates sha256 before: `86ccbaabaf886c5a51b1467995d99a9bfdeb592e01c9d1feee52bab6acab7da7`.
Compared again 2026-12-04 (C4452 step 9b, the fork only; board incident-queue, docs/boards/incident-queue.html, on the interface proposal the operator approved 2026-12-03): at 1100 px and wider the list is a queue, and a row's title draws its case beside it from the case's own page, the address the list's with `case`; narrower, the list alone. Shot in Firefox beside the board by tests/test_board_shots.py's `test_incident_queue` at 1440, 1280 and 390, the case the can't-fix of the list's captured stores; compared region by region in the Queue rows below, two deviations logged. Templates sha256 before: `2948ebfcfef90b7b3e44090a1a77f4f408d7593cefac70216f5d68477a4eab52`.
Compared again 2026-12-04 (C4452 step 11a, the fork only): `base.html` draws Settings' side menu (`_settings_menu.html`, board settings-menu, its own record) beside a Settings page's body only; Incidents draws nothing new and every verdict stands. Templates sha256 before: `0814bdcef0c7ad688f14fc0371f85f40d6364c5047572e40fa292ad27012407c`.
Compared again 2026-12-05 (C4462, board top-search): `base.html`'s device box is the one search, its answers drawn under it; no region of the Incidents page moved. Compared by the template's diff, not by new shots. Templates sha256 before: `8ca406e063f26552bc5ae5193b65afb6a6a5b8a23be78f21ae8c99cf6fa962ca`.
Compared again 2026-12-15 (C3290, the viewer's zone): `incidents.html`'s row AI words draw through `times`, and the status line's hover through `times_text`, so a moment they say in UTC by name (the AI gateway's usage-limit refusal; `routes.v2.UTC_IN_WORDS`) reads in the viewer's zone, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `e1e4daad867516738972ae59229556c8d814b08cec6917480d42239dcb2909bc`.
Compared again 2026-12-19 (C1783, board top-search F): `base.html`'s search box names endpoints in its placeholder and label ("Search devices, endpoints, pages and commands"); nothing this record compares moved. Compared by the template's diff, not by new shots. Templates sha256 before: `2a17452e04cc4ab3dc82b0b2ec95f4b8a988a335e235671de0b9b89ec902b9ae`.
Compared again 2026-12-24 (C2220): the top bar's AI chip carries a hover title on its control, "AI chip: what AI is spending; opens its spend panel", the name the manual gives it; the chip's own words and its title inside are unchanged. Nothing drawn moves. Compared by the templates' diff, not by new shots. Templates sha256 before: `7b8dad5f2d45269ed01132ae7d676e9bb9da12659f1e7fe13f6d6112c1641c54`.
Compared again 2026-12-25 (C4539, the viewer's zone): `base.html`'s `<body>` carries `data-tz-kept`, the viewer's kept zone, which the charts draw their axis and hover in; an attribute nothing draws, so no region moves and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `68d7cb24e6e9d163378f95e7bcf724107995c1a4eff861ce9c7573e25acc7d76`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `d4efccf24d9f5b1b8d29b4d5e82f0ec7292c97964ee4f363d9a73c460d9853f8`.
Compared again 2027-01-01 (C3292, the viewer's zone): `base.html` draws, after the body's content, a hidden mark naming the zone the page named (`<span hidden data-zone-named>`), read by the script to tell the fragments it asks for; an element nothing draws, so no region moves and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `60f63a89b4ba582a39c53236d4f743b95791ac3e2e1af694edd0f6f77e98ef23`.
Templates sha256: `c5364da26ae64bcfe36bd7f54eb109689b81374340874e7bae1b4d74ddb57c3f`

Compared again 2026-11-14 04:2x UTC (the operator's notes on board T, 2026-11-14; provisional,
operator review pending): "1. Remove the "N open" chip from Incidents in the sidebar. Needs
attention is the one inbox and its badge the one count", and "no Self-healing chip in the
sidebar at all; the sidebar is navigation only. Instead, a status chip in the top bar beside
the AI chip, shown only while Auto is in force: amber "Self-healing: Auto until <local time>",
opening Settings › Self-healing. Nothing in the normal state". The sidebar's two items are
their icon and label alone; `_incidents_chip.html` is gone and `_heal_auto_chip.html` draws
the top bar's chip (compared in the region added below and, for the bar, in `in-progress.md`).
Compared by the templates' diff and the pages and the browser boxes
tests/test_incidents_list_v2.py draws (the chip at 1440, 1280 and 500 px beside the AI chip,
which does not move), not by new shots. Templates sha256 before (the list beside the old chip
template): `61bb0a94c5d75b2c47520af91babbfc299218c60770d966a6aef3b42b766b7b0`.

Compared again 2026-11-14 03:0x UTC: the sidebar's "Open · Closed" row under Incidents removed
(the operator, 2026-11-14: "remove the "Open · Closed" sub-links under Incidents in the
sidebar; they duplicate the Incidents page's tabs. The sidebar keeps Incidents with its "N open"
chip"); the sidebar region below says so; every other region unchanged.

Compared again 2026-11-14 00:5x UTC: each group's disclosure gained its `data-keep` key (so a
live redraw keeps an opened group open, C472) and a template comment's words; no region drawn
differently, every verdict below unchanged (provisional, operator review pending).

Compared again 2026-11-14 18:0x UTC (C3701, the operator's "acknowledged ones shown as
acknowledged on both"): an Open row gains an **Acknowledged** badge beside its state when a
person acknowledged its Needs attention row, who and why on its hover; compared by the
template's diff and the page tests/test_incidents_and_needs_attention_agree.py draws, not by new
shots. One region added (Incidents: an acknowledged Open row, a deviation); every other verdict
unchanged. Templates sha256 before: `e29f14af964c1849d12616ab0e78bb32a878176ce016ea96c14d55f0145d4827`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar: the section's place | TROUBLESHOOTING above OBSERVE, after History | on the fork, no sections: Incidents is a destination after Map, opening Incidents and Fixes beneath it | **deviation** (log: The fork's sidebar: nine destinations) |
| Sidebar: Incidents | the item, its count of open incidents outlined ("3 open"), Needs attention keeping the one red badge | the item alone, no count: Needs attention's badge is the one count (the operator, 2026-11-14) | **deviation** (log: Board T: no chip in the sidebar) |
| Sidebar: Incidents' tabs row | "Open · Closed · Problems" under the item | none: Open and Closed are the page's own tabs (the operator, 2026-11-14) | **deviation** (log: Board T: no tabs row under Incidents in the sidebar) |
| Sidebar: Self-healing | the item, the network's mode as its chip ("Dry run"), moving the policy to its own page | the item alone, no chip (the operator, 2026-11-14: "the sidebar is navigation only"), opening the network's Self-healing tab in Settings (its own log line: "Board T built: Self-healing opens Settings' Self-healing tab") | **deviation** (log: Board T: no chip in the sidebar) |
| Top bar: Self-healing in Auto | not on the board (the operator's note of 2026-11-14) | before the AI chip, only while a network's self-healing runs in Auto: amber, "Self-healing: Auto until <the viewer's time>" by the clock (UTC on hover), "on N networks" naming the soonest, opening that network's Self-healing tab; "Auto" alone up to 1366 px (its words on hover), just after the AI chip on a phone; nothing in dry run or off; read again once at its expiry. On the fork (C4452) the chip is drawn in the top bar's Status menu, its own line "Self-healing" only while in Auto, its words whole there, and the Status dot amber; on main, the log's "Board T: Self-healing in Auto is a top-bar chip" | **deviation** (log: The fork's top bar: one Status menu, the theme in the user's menu) |
| Sidebar: Self-healing's sub-pages row | "Overview · Fix kinds · Saved fixes · Runs · Holds" | not drawn | **deviation** (log: Board T built: only what has a page is drawn) |
| Sidebar: Drills and Reports | two items, "suggested" | not drawn | **later** each with its own page, on the operator's decision (d) |
| Incidents: the bar | "Incidents", tabs "Open · 3", "Closed · 41", "Problems · 2", "checked 20 s ago" | the heading with its (i), tabs "Open · N" and "Closed · N", "checked" with the read's age | **deviation** (log: Board T built: only what has a page is drawn) |
| Incidents: the summary | "3 open · 1 needs a person · 1 Mercury working · 1 watching" | the same words, each group's count, the empty ones left out | **same** |
| Incidents: the rows' arrangement | one flat list, a row per incident | one closed-or-open details per group, 50 rows each, the rest counted | **deviation** (log: Board T built: Incidents' rows grouped and collapsed) |
| Incidents: an Open row | the state's dot and word, the title and its next step, since, Open incident | the state's badge (Drill beside it for a drill), the title as the link, the device and what it waits for, since | **deviation** (log: Board T built: a row's title opens the incident, and its next step is what it waits for) |
| Incidents: an acknowledged Open row | not drawn | an **Acknowledged** badge beside the state, muted, who and why on hover | **deviation** (log: Board T built: an acknowledged incident says so) |
| Incidents: a Closed row | how it closed, time to repair, by whom | the group says how it closed; the row its state, title, device, fixed by whom, time to repair and when it ended | **same** |
| Incidents: filters | Closed: filter by device, kind, outcome | a search over title, device and id and a device filter, on both tabs; the outcome is the groups | **deviation** (log: Board T built: Closed filters by device and words, its outcome the groups) |
| Incidents: Problems | the suggested third tab, recurring faults by fingerprint | not built | **later** the Problems tab, on the operator's decision (b) |
| Incidents: nothing acts | "nothing on this list acts on a device" | the same: two GET routes, links only | **same** |
| Incident detail: its address | `/v2/incident/<id>?list=<net>`, unchanged | the same | **same** |
| Incident detail: its breadcrumb | Incidents › Open (or Closed) › the title | Incidents / Open (or Closed) / the title, in the app's crumb separator; the sidebar marks Incidents current on it | **same** |
| Needs attention | stays the inbox, its items linking each incident's page | unchanged; every incident that needs a person is to have its item there (tests/test_incidents_on_needs_attention.py) | **same** |
| Device pages' Incidents tab | the device's incidents, the same rows filtered | not built | **later** a device-page tab, its own mockup |
| Queue: the split (board incident-queue A) | the queue on the left, the chosen case on the right | the same at 1100 px and wider: the list's live region on the left, the case on the right, held in view while the list scrolls | **same** |
| Queue: what spans the page (A) | the tabs inside the queue's column | the heading, the control strip and the tabs span the page above the split; the summary, the 30-day board, the search and the groups are the queue's column | **deviation** (log: Board incident-queue: the incident list as a queue, the chosen case beside it) |
| Queue: the chosen row (A) | its row marked by the accent's edge and tint | the same; marked again after the list redraws itself | **same** |
| Queue: the case (A) | its title, the progress rail, its one action, its line | the case's own page's live region whole (the same, then its Details, Next, Timeline and sections); its heading at 22 px under the page's own | **same** |
| Queue: Open on its own page (A) | a link under the case | a link above the case, at its right | **deviation** (log: Board incident-queue: the incident list as a queue, the chosen case beside it) |
| Queue: the address (A) | `/v2/incidents?case=<id>`; Back, a reload and a shared link keep the queue | the same | **same** |
| Queue: no case chosen (B) | "Choose an incident to see its case." | the same | **same** |
| Queue: under the split's width (C) | the list alone; a row opens the case's own page | the same under 1100 px, and an address naming a case opens its page | **same** |
