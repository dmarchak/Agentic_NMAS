# Fidelity: History › Export (2026-11-10)

Board: `docs/boards/lab9-sdn.html` artboard H (1440), self-signed under the Phase 7 mode
2026-11-10 (docs/STANDING_APPROVAL_LOG.md, "Board lab9-sdn H (History › Export, Lab 9 B5)
self-signed"). Its yellow dashed notes are the board's annotations, not page text.

**Compared from the templates and their rendering, not from shots.** tests/test_board_shots.py
has no case for this tab yet, so the regions below were read from the built templates and the
HTML tests/test_history_export.py's lab renders (a person's call and a background job's call on
Lab; Every network; a range past 31 days; an empty range), beside the board's HTML. A shot at
1440, 1280 and 390 is the next step of this record.

Templates compared: templates/v2/_history_export.html, templates/v2/_history_body.html
Hashed again 2026-11-13 (C3466, Jump to's day is the viewer's): `_history_body.html`'s Jump to field, drawn on the Timeline tab alone (`tab == 'timeline'`), has its accessible name without "(UTC)"; no line this tab draws changed. Compared by the template's diff, not by new shots; the Timeline's own record: history.md. Templates sha256 before: `d7ee1400d2fdb04f5f1a85c5cec3c765a0365b612c77dd54c88815112035ddac`.
Compared again 2026-11-24 (C3485, the approved rule "raw UTC anywhere left"): the form's
labels read **From** and **To** (were "From (UTC)" and "To (UTC)"), the days read in the zone
the viewer reads times in, named once after them ("Days in America/Denver", the same as Jump to
now's), and the empty range, the refusal and the files' note say whole days in that zone. One
short label added after the two fields, in the form's row; no element moves and no region's
verdict moved; compared by the template's diff and tests/test_history_export.py, not by new
shots; logged once (docs/STANDING_APPROVAL_LOG.md, "C3485: History › Export's days are the
viewer's"). Templates sha256 before: `9e7a48f25e469cdfcea730d7eab8e226005d8872b4f403b6ed6e5c69e13fc13c`.
Compared again 2026-11-26 (Stage 5 step 6): the repository's header (what is uncommitted, the remote's sentence, Verify and Push now) is drawn on Timeline, Baselines and Export only; History's Query pages open on their tabs and their question, where the header repeated above every one. Every region's verdict is unchanged but the header's on a Query page, a deviation logged (Stage 5 step 6: History's Query pages without the repository header). Templates sha256 before:
`c55d22fefe95d7960f2389e1681fdb2cb906764791e4c65f0f7b93d5d9028f5d`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "Save all configs" where it said "Save All"; "fleet snapshot" where it said "baseline". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `16eb0ad7c578bcf2f8652638838da5455c9b0fd255a11a0e54e5d297b1e85520`.
Compared again 2026-12-05 (C4452 step 12b, the fork only): `_history_body.html`'s heading says Activity, and its Timeline tab (not Export) includes Activity's bars (docs/fidelity/activity-days.md); Export's regions do not move. Templates sha256 before: `01cdd4d49e06dae61db9ee74615ec2f9051de2ae5daceab0540362d0df459c8c`.
Compared again 2026-12-05 (C4459): Export is no longer a tab; Activity's head draws an Export button on its other tabs, and this page keeps its address (`tab=export`), drawing no button to itself and the remaining tabs with none pressed. The export's own regions did not change (log: "C4459, Activity's day headings, at-once filters, Unverified chip and Export button"). Compared by the template's diff, not by new shots. Templates sha256 before: `72fca6e3e680424d6a01f00ef172b8ff021cad86f0c19db6f85ae9577cf18428`.
Compared again 2026-12-11 (C2954): words only: the False positives and failures card's list of kinds adds "AI task case a recording missed" (the intent, self-healing analysis, words-to-query and assistant recordings, now kept in the network's record of evaluation runs), and its Not recorded line no longer names those four scripts. No control or region moves; every layout verdict stands. Compared by the template's diff and tests/test_history_export.py, not by new shots. Templates sha256 before: `aa1f22ae803bd7c0724f67c3454c7da9907ed37e05946366c81150f49a941a78`.
Compared again 2026-12-19 (C4579): branches no route ever reached are removed, by the template's diff; nothing drawn moves but one hover, where the estimate of automatic troubleshooting on an incident names its source again. Every verdict stands. Templates sha256 before: `c2edc2020abcfa19ab928dfcfc7ced733f6cbc41024dc638fe5998d9adbe38b7`.
Compared again 2026-12-20 (C1953, the AI spend history (board AI4): History with only AI calls chosen gains a closed fold above its list, What it cost, by feature, by who asked and by day, read when opened (`_history_ai_spend.html`, new), shot at 1280 and 500 px and read; the spend panel's foot link takes the board's own words, its amount and bar macros moved to `_ai_parts.html` unchanged. Every other kind, tab and view draws as before)
Compared again 2026-12-28 (C1780, what the answers lacked (board ai-context-gaps, self-signed): History with only AI calls chosen gains a second closed fold under What it cost, What the answers lacked, by kind, read when opened (`_history_ai_gaps.html`, new): how many answers had a needs round, each need kind asked, found and not found, and the newest rounds, each opening its call. Compared with the board's A to C from shots at 1280 and 390 px (tests/test_board_shots.py `test_history_ai_gaps`: history-ai-gaps-page-1280 beside board A, -390 beside C, which draws the two cards shortened where the phone stacks them whole). Every other kind, tab and view draws as before; no region's verdict moved). Templates sha256 before: `5422e2a10cc8b2611963f05290303d8d4f2029847d0db390e776f5e754cffbe3`.
Shot 2026-12-29 (C2947, the shots this record named as its next step): tests/test_board_shots.py `test_history_export` shoots `history-export` (Lab, a call on it and a call naming no network) at 1440, 1280 and 390 beside artboard H, and `history-export-every` (Every network) at 1440 and 390; compared region by region with the table above, and every verdict stands as read from the templates: the two cards, their filters, downloads and note as H draws them; a network's card counting the calls that name no network and saying Every network lists them; the two cards one column at 390 with nothing scrolling sideways. Export is reached from Activity's Export button, not a tab (C4459, compared again above). No template changed.
Compared again 2026-12-30 (C870): `_history_body.html`'s Kind menu, drawn on the Timeline tab alone (`tab == 'timeline'`), draws a count beside each kind; Export draws no Kind menu, so no region of this record moves and every verdict stands. Compared by the template's diff, not by new shots; the Timeline's own record: history.md. Templates sha256 before: `6ec6093629bc767e4676cca8e564f105f971d3baf16adca02d64bb7aa7c56e89`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `6b795762c32d5c7ff60404c54603864bf629f088ea675c12c8be21fa4b347e6c`.
Templates sha256: `da44f49a120b3b8409165bcc2757f212c9d98f2c3266447e493b3395ce78303a`

Compared again 2026-11-10 (C2942): only the "Not on <network>" line's words changed (a call
naming no network is now the installation's own, or one recorded before 2026-11-10). It is the
same line in the same place, and every region's verdict below is unchanged.

Compared again 2026-11-10 (C2943, C2945, C2946): only the failure card's words changed (the
planted issues each analysis missed, B3's detections on normal traffic, B4's analyst evaluation
misses and false positives), and Not recorded's words with them; the same lines in the same
places. The heading-and-words region's deviation is now the log's seventh line ("Board
lab9-sdn H built, 7", which adds to the fourth); In the range keeps its verdict, the fifth.

Compared again 2026-11-10 (C2954): only words changed, the layout did not. The failure card's
words add the classification cases a recording missed (`nmas-sdn-cases`, now kept in the
network's record of evaluation runs), and Not recorded's words (drawn from
modules/history_export.py `NOT_RECORDED`) name only the four case scripts still outside it;
the same lines in the same places. The heading-and-words region's deviation is now the log's
eighth line ("Board lab9-sdn H built, 8", which adds to the seventh); In the range keeps its
verdict, the fifth.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | History on | History on (the frame's sidebar) | **same** |
| Page head | "History › Export (i)" | "History (i)" and the network's sub-line, the remote's card, then the tabs Timeline, Query, Baselines, Export (on); the tab's (i) "About the export" under them | **deviation** (log: Board lab9-sdn H built, 1) |
| Network | a select: campus-sdn, Every network | a select: every network by name, then Every network; the page's network chosen | **same** |
| From and To | "2026-11-24 00:00 UTC", "2026-11-30 23:59 UTC" | From (UTC) and To (UTC) as whole days, the last 7 by default, and Show | **deviation** (log: Board lab9-sdn H built, 2) |
| AI calls and cost: heading and words | "AI calls and cost", the columns in words, a total per day and per feature | the same heading and words, and "How does the export work?" in the card's head | **same** |
| AI calls and cost: In the range | "412 calls · $0.38 · 3 refused by validation · 1 refused at the day cap" | "N calls · $X.XXXX" then each outcome there is: refused by validation, refused at a cap, refused by a gate, failed, presses joined | **deviation** (log: Board lab9-sdn H built, 3) |
| AI calls and cost: downloads | Download CSV (primary), Download JSON | the same, each a GET to `/v2/history/export/calls/<csv or json>` with the network and days | **same** |
| False positives and failures: heading and words | the kinds in words: dismissed, refused or failing the check, Verify failure, rollback, protected-flow refusal, evaluation misses | the same heading; the words add evaluation false positive, planted issue each analysis missed, detection on normal traffic in a false-positive run, analyst evaluation miss or false positive, classification case a recording missed, and AI answer said wrong | **deviation** (log: Board lab9-sdn H built, 8) |
| False positives and failures: In the range | "9 dismissed (6 "normal traffic") · 2 refused classifications · 1 Verify failure, rolled back · 4 evaluation misses" | the kinds there are with their counts, the most given dismissal reason after the dismissals; then By kind (every kind, zero included) and Not recorded (the per-case misses of the four case scripts still outside the record: intent, heal, words, assistant) | **deviation** (log: Board lab9-sdn H built, 5) |
| False positives and failures: downloads | Download CSV (primary), Download JSON | the same, to `/v2/history/export/failures/<csv or json>` | **same** |
| Calls naming no network | not drawn | on one network's card, the calls in the range that name no network, and that Every network lists them | **deviation** (log: Board lab9-sdn H built, 5) |
| The note | "Both files carry their range, network, the time they were made and who made them in their first lines; amounts are the ledger's, summed by UTC day, never carried forward." | the same sentence, and the range's length against its 31 | **same** |
| States the board does not draw | not drawn | a refused range (its length, a From after its To, a network no one has) in place of the cards; a record that could not be read; nothing in the range, above the cards | **deviation** (log: Board lab9-sdn H built, 6) |
| Phone width | not drawn | the two cards one column under 340 px wide (`.hist-export-cols`), the filters wrapping as History's do | **same** |
| The callouts | yellow dashed notes | not page text | **same** |

Compared again 2026-12-07 (C2842): `_history_body.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `bf33ce291e1ab9e2b9c324c9cf76cd1da95f8bda1c1665377835f5a04a0f392e`.
