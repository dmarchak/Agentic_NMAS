# Fidelity: the device page's Logs tab

The Logs tab as built (`/v2/device/<name>?tab=logs`: what the device sent to syslog as Loki
holds it, newest first, heartbeats folded), compared region by region with its board (C650's
step), from the operator's walk W2 (2026-10-16, step 58: r6's Logs after its reload, read for
its boot lines). No shot test exists for this tab (tests/test_board_shots.py has none), so the
page as built is the operator's W2 capture 70 (r6's Logs tab, 14 lines visible of 100). The
device page's shell (crumbs, header, Actions, tabs) is compared in docs/fidelity/device.md.

Board: `redesign/DeviceLogs.dc.html` ("Device: Logs", 1440), on "NMAS redesign mockups", the
Services mockups NSOT_STAGE7_PLAN 1g signed off on 2026-09-30. `redesign/PhoneLogs.dc.html` is
the sidebar's Logs page at phone width, not this tab.
Shots: the operator's capture above; the board at 1440, rendered in the same headless Firefox
(no shot test to run it).
Compared 2026-10-17.
Templates compared: templates/v2/_logs.html, templates/v2/_log_run.html, templates/v2/_activity_views.html
Compared again 2026-11-13 (C3452, the GUI review's item 4; provisional, operator review pending): the mnemonic and the device time are never broken inside (the stylesheet's `.log-msg code`, `.log-table td.mono`); identical adjacent lines (the same mnemonic, severity and words) are one row, the mnemonic and words then "×N · <first> to <last>", opening to each line with its received age and its device time (`_log_run.html`, compared here from now on), and a note under the table says the counts are of lines when any row holds a repeat; the row's received and device times are its newest line's. The board draws each line its own row: The line is a **deviation** (log: Logs: identical adjacent lines are one row). Compared by the template's diff and the page tests/test_log_runs.py draws, not by a new shot (this tab has no shot test). Templates sha256 before: `4039133c6d781397ef4ae9f7617176982c949846203010d77540a7a879998cef`.
Compared again 2026-11-26 (Stage 5 step 6): the logs not read yet are said in the one set of words every page uses (`not_read_yet`: "r3's logs have not been read yet: the last attempt failed, ... Not the same as r3 having sent nothing."), where it said "Reading Loki: Mercury's logs reader has not read it yet"; the macro's cadence is optional, unsaid where the page does not know it. Every verdict unchanged. Templates sha256 before:
`3348ce3992fc529f042e35939ac2768fb980b7c0318d62b3f8914f07216e1396`.
Compared again 2026-11-26: the line says its cadence ("Mercury reads them every 5 seconds"), the logs-tail reader's. Templates sha256 before:
`7613626b6a8142e6336c777ae53e48a737eee8aa0bf84867ffc47073556b18d8`.
Compared again 2026-11-26 (Stage 5 step 6): with Loki (or Prometheus) not set up, the tab's line links the network's own Integrations tab ("Set it up on Settings › <network> › Integrations."), where it said "(Settings > Integrations)" in plain text. Every verdict unchanged. Templates sha256 before:
`d832db8a6f57b46395b77c6a21a6287fa19b0286050f18712842a57bc2925939`.
Compared again 2026-11-26 (Stage 5 step 6): where the page says something is not set up, it links the network's own Integrations tab (`integrations_link`: "Settings › <network> › Integrations"), where it said "(Settings › Integrations › Kea)" or similar in plain text. Every verdict unchanged. Templates sha256 before:
`413f66ab73dcee6ede1e622b6985a1260e1b5d706a7687d71b7da1baeb1854e1`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's device Logs line: "unbox"): the tab body is drawn with no box, a rule above it, as the Overview, History, Intent, Neighbours and Ask tabs (the stylesheet's `#tab-body > #logs.card.logs`); the template is unchanged, so its hash is too. Every region's content and order unchanged; the board's card frame is the deviation logged (docs/STANDING_APPROVAL_LOG.md, "the device Logs tab has no box").
Compared again 2026-12-04 (C4452 step 7b, the fork only; board device-header D, docs/STANDING_APPROVAL_LOG.md, "Board device-header"; `_activity_views.html` compared here from now on): this tab is the Activity tab's second view, Logs, its address (`?tab=logs`) drawing Activity chosen in the bar; a row of two views, Changes and Logs, at its top, Logs chosen: **same** as board D (shot from this tree in Firefox at 1280 and 390, `device-header-activity`, and its pushed address opened again in tests/test_device_health.py's browser walk). The table's row "The tab" (Logs among eight) describes the page before this step. Nothing below the views' row moves. Templates sha256 before: `97e979d43239a380ede6018b1aa27982e61be8a622d1f0b1952bd94f137b1c7a`.
Compared again 2026-12-08 (C3522, the GUI review's LG2): lines alike but for their numbers (the same device, mnemonic and severity, the words equal once every run of digits is masked) fold into one row as identical ones do, its count reading "×N alike (numbers differ)" (`_log_run.html`), opening to each line at its own time; the note under the table says "a line repeated beside itself, or alike but for its numbers, is one row". The Lines region's deviation widens to these rows (log: Log lines alike but for their numbers fold into one row); no other region moves. Compared by the templates' diff and the browser tests' measurements (tests/test_log_runs.py), not a new shot. Templates sha256 before: `e0e6a2c00c0db1e1fa68d0d575e09034e901314d913ae0ee1bbdfa5760be1e4d`.
Compared again 2026-12-25 (C1794): each syslog line's device time gains its measured skew beside it when the two differ by a minute or more ("(34.3 h behind, read as UTC)": when Mercury received the line less the device's own time, the year IOS omits taken nearest the receipt, a line naming no zone read as UTC and saying so, one in a zone other than UTC or GMT left unconverted); `_logs.html`'s Device time column, `_log_run.html`'s folded lines and `_drift_detail.html`'s hover carry it. Deviation (log: C1794: a line's device time with its measured skew); every other verdict stands. Compared by the templates' diff and tests/test_device_logs.py's `TestTheMeasuredSkew`, not by new shots. Templates sha256 before: `2db16f6268e94cb6cb8449701514be5fc55517f35d722e67843ce54cae49dc5c`.
Compared again 2026-12-31 (C3526's walk): `_logs.html`'s Device time cell and a single line's words, and `_log_run.html`'s folded lines' device times, are each wrapped in a span declaring them the device's own words (`data-verbatim`), so the no-UTC scan leaves a device's own time as it sent it; an attribute and a span only, nothing drawn moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `a676774328648a0060996f73a0e3d66f270dd26c0cb9666ee3b68ca45ac32fa8`.
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `a8d6337fb766641c252d6532bbcae4e47b803cae6da23b3ec06e08dc90e0f236`.
Templates sha256: `53da406884ed84daf815c6e3b6de45ceb3007cae5140d93bd9102060c8b3ea5e`
(2026-11-12, C3330, by the template diff and the pages tests/test_logs_held_stale.py draws, not
a new shot: once the logs-tail reader's last good read is older than its promise (its interval
times its stale factor, 15 s, as its job-health row judges it), the card's foot ("From Loki,
held by Mercury's logs reader (read <age>) ...") is replaced in place by a warning notice,
"Held lines are <age> old: the logs reader has stopped (<its last error>)", and the
failed-refresh notice at the top is not drawn then (each fact once); a fresh buffer draws as
before. The board draws no stale state: **deviation** (log: The Logs pages say when the held
lines are past the reader's promise). Every other region as compared. Before:
`ed1e22fda5747fd2371d94ae7a0a4da70d8a279852521ae3fba9fdc908a7ca0f`.)
(2026-11-12, C3166 slice 2, by the template diff and the pages tests/test_logs_buffer.py draws,
not a new shot: the tab draws the logs-tail reader's buffer, never Loki on the request; the
card's foot names the reader and its read time ("From Loki, held by Mercury's logs reader (read
<age>)"); above the heartbeats a failed refresh's notice, or "Loading older lines: held from
<time>" while the reader reads back (the heartbeat line then counts "since <time> (older ones
are loading)"); before the reader's first read one line, "Reading Loki", or the reader's failure
"The logs reader could not read Loki yet: …"; the cut list's note names History › Query ›
Syslog by device; the tab redraws when the reader announces `logs`. The board draws none of
these: **deviation** (log: The Logs pages draw the logs-tail reader's buffer). Every other
region as compared. Before: `b5c9be412875294ecddb0f95be6aa9d25ad1e21c081c4651132a7fc4824ec3c0`.)

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The tab | Logs current among Overview, Intent, History, Monitoring, Logs, NetBox, Neighbours, Ask the device | the same eight, Logs current (capture 70) | **same** |
| The tab's help | not drawn | the (i) "About this tab" at the card's corner (capture 70) | **same** |
| Range | 1 h, 24 h, 7 d | none: always the last 24 h | **deviation** (log: Device Logs: no range, kind or severity filter) |
| Kind | Syslog and traps, Syslog, Traps | none: syslog only, no trap drawn | **deviation** (log: Device Logs: no range, kind or severity filter) |
| Severity | All, 0 to 4, 0 to 2 | none | **deviation** (log: Device Logs: no range, kind or severity filter) |
| Open in Logs, as a query | a link to the Logs page with the tab's query | none: the tab names neither the Logs page nor History › Query (W2's findability question 24, "the traps s2 sent today", not found: C1071) | **deviation** (log: Device Logs: no link to the device's lines on Logs or History › Query (a defect, register C650 follow-up)) |
| Heartbeats | "Selected by r3's own name in each line (the origin-id)… 288 heartbeats in 24 h, the expected 288." | "281 heartbeat(s) in the last 24 h, the last 11 min ago. They are folded here; any other line about the heartbeat applet is listed below." with a tick, or a warning when none came; no expected count; the origin-id note at the card's foot (capture 70) | **deviation** (log: Device Logs: heartbeats counted without the expected count) |
| The card head | "412 lines in 24 h, newest first" and "answered in 180 ms" | no count and no answer time; a cut list says "Showing the newest 100 of the last 24 h; older lines are in Loki." (capture 70) | **deviation** (log: Device Logs: no line count or answer time; a cut list says so) |
| The device's clock | not drawn | "46 line(s) carry a device time r6 marks unsynchronised (*): its clock is not trusted, so each line is placed by when Mercury received it." and the * beside each such time (capture 70) | **same** |
| Columns | Time (UTC), Severity, Kind, Line | Received (an age, the time on hover), Severity, Message, Device time (capture 70) | **deviation** (log: Device Logs: Received and the device's own time, no Kind column) |
| Severity | the number and the word ("5 notice"), neutral | the word alone in its level's colour ("notice", "warning" amber, "error" and "critical" red); a link coming up, sent at level 3, drawn "error" in red (capture 70; C1069) | **deviation** (log: Device Logs: severity is a coloured word, the device's own level (C1069)) |
| The line | the line in mono | the mnemonic in mono, never broken inside, then the text (capture 70); identical adjacent lines one row "×N" with the first and last times, opening to each with its device time (C3452, provisional) | **deviation** (log: Logs: identical adjacent lines are one row) |
| A line holding an account | masked ("[user: <redacted:user>]") with Reveal… | drawn as sent, the account's name and the source address in the line (capture 70); no Reveal. The account's name is not a secret here: the device header names it on every tab ("signs in as …") | **deviation** (log: Device Logs: a login line shows its account's name, unmasked, with no Reveal) |
| Loki not configured, or not read | not drawn | "Loki is not configured, so r6's logs cannot be read here", or the error with "Not the same as r6 having sent nothing." (compared by the template) | **same** |
