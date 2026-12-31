# Fidelity: Logs (C652)

The Logs view as built, compared region by region with its signed-off board (C650's step; the
operator, 2026-10-10: the sidebar's Logs opens "the queryable logs as approved on the canvas mock
up"). Read from shots of the board and the page side by side, in the same headless Firefox, the
page fed by the logs reader's value built from the real captures of the lab's Loki
(`tests/test_board_shots.py::test_logs`).

Boards: `AskLogs.dc.html` (History › Query board C, "Syslog by device", 1440 wide), signed off with History › Query A and B on canvas v31 (NSOT_STAGE7_PLAN 15.5 to 15.9). The board has no phone variant.
Shots: desktop 1440 (120 days, every severity, r4 opened); phone 390 (the page held to a 390 px column, and its first screen). Compared 2026-10-10.
Compared again 2026-10-10 after the host walk: Newest follows the severity asked (the exact time when seen, else the last day counted, the board's "09:41 today" and "2 Oct"); no region's verdict changed.
Compared again 2026-10-11 after C667 moved the view to its board's home, History › Query (`/v2/history/query/syslog`; the sidebar's Logs draws the same page): History's heading, its four tabs with Query on, and the crumb "Query › Syslog by device" now as the board draws them; the shots at 1440 and 390 again; no other region's verdict changed.
Compared again 2026-10-11 (C675): the sidebar's Logs became the live tail (board D, its own record, docs/fidelity/logs-tail.md); this page is History › Query's alone, its template renamed `history_syslog.html`, and the drill-down's footer gains the board's "Open these lines on Logs", which opens the tail filtered; the title's (i) opens the manual's Syslog by device section (nothing drawn moved). No other region's verdict changed.
Compared again 2026-10-11 (C667's saved views): "Save this view…" beside Copy the link, as the board draws it; the title-and-actions row now the same. No other region's verdict changed.
Templates compared: templates/v2/history_syslog.html, templates/v2/_logs_view.html, templates/v2/_history_body.html, templates/v2/_logs_older.html, templates/v2/_log_run.html
Compared again 2026-11-13 (C3452, the GUI review's item 4; provisional, operator review pending): an opened device's lines, held and Loki's older part, draw their received time and mnemonic cells on one line each (the stylesheet's `.lg-lines td.mono`), measured at 1280 and 1920 px in a real browser on r4's real lines (tests/test_log_runs.py), and identical adjacent lines (the same mnemonic, severity and words) are one row, its words then "×N · <first> to <last>", opening to each line at its own time (`_log_run.html`, compared here from now on; Loki's older lines grouped among themselves); the lines' foot, and the older part's own foot, say a repeated line is one row and the counts are of lines when any is. The board draws each line its own row: the Lines region is a **deviation** (log: Logs: identical adjacent lines are one row). Compared by the templates' diff and the browser tests' measurements, not by new board shots (the boards are not in this checkout). Templates sha256 before: `ebf0df709f02d74abb7c1c02e6d02214f766fd0796c4974af0540cc2188e811a`.
Compared again 2026-10-11 (7.5's identity line): `_history_body.html` gained the line under the timeline tab's filters, a branch the syslog view never draws; nothing on this board's page moved.
Compared again 2026-10-12 (C708): History's Authorisations tab left the shared `_history_body.html`; its branch drew only at `?tab=authorisations`, so nothing this board draws moved.
Compared again 2026-10-15 (board F3): `_history_body.html` gained the logs builder's branch, drawn only on its own page (`/v2/history/query/ask/logs`); the shots at 1440 and 390 retaken; nothing on this board's page moved.
Compared again 2026-10-15 (board E3): `_history_body.html` gained the metrics builder's branch, drawn only on its own page (`/v2/history/query/ask/metrics`); the shots at 1440 and 390 retaken; nothing on this board's page moved.
Compared again 2026-11-13 (C3290, the words Python builds): `_logs_older.html`'s line time is `_macros.clock`'s (`date-seconds`), in the viewer's kept zone with its UTC instant on hover, where it drew the stored UTC text with no zone named, as `_logs_view.html`'s lines already did; the message cell in both is marked `data-verbatim` (the device's line as sent, its own clock's "UTC" kept). No element moves and no region's verdict moved; compared by the templates' diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `019be9d19542bd4c3d62104fe59e297686f393ff9c31fe6a452d3533d63b634b`.
Hashed again 2026-11-13 (C3466, Jump to's day is the viewer's): `_history_body.html`'s Jump to field, drawn on the Timeline tab alone (`tab == 'timeline'`), has its accessible name without "(UTC)"; no line this page draws changed. Compared by the template's diff, not by new shots; the Timeline's own record: history.md. Templates sha256 before: `10427bbcdece680ec2a97aa9d248f497c65c1396a8d6b316689fb7007605fbcf`.
Compared again 2026-11-26 (Stage 5 step 6): the repository's header (what is uncommitted, the remote's sentence, Verify and Push now) is drawn on Timeline, Baselines and Export only; History's Query pages open on their tabs and their question, where the header repeated above every one. Every region's verdict is unchanged but the header's on a Query page, a deviation logged (Stage 5 step 6: History's Query pages without the repository header). Templates sha256 before:
`d4ddc460c2d9807a67190a32260f3849ff2ae7c18739c20b98debf86b5c369f5`.
Compared again 2026-11-26 (Stage 5 step 6): where the page says something is not set up, it links the network's own Integrations tab (`integrations_link`: "Settings › <network> › Integrations"), where it said "(Settings › Integrations › Kea)" or similar in plain text. Every verdict unchanged. Templates sha256 before:
`47a5b9a6621c767710e2cf726b3a35ca7cc8fb0232a68f294c87e7c4444a9440`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's Syslog line: "one banner", "The logs reader", "reads Loki"): with nothing to count, the view's answer is the sentence under its title in plain words, never a box: "Syslog by device: not counted yet. Mercury counts each device's lines every 5 minutes, and this view fills itself when it has.", or "Syslog by device can't be shown: Loki is not configured for this network. Set its log store in Settings › <network> › Integrations" (a link); a store that cannot be read is the shared red alert ("What Mercury last read of the log counts cannot be read: …"). The board draws none of these states; the counted view does not move. Compared by the template's diff and the view's tests, not a new shot. Templates sha256 before:
`990fe157180670305f71ccb98fb56941a06e014e79aa17f50d2fa64b40db6c22`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "Save all configs" where it said "Save All"; "fleet snapshot" where it said "baseline". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `66aa56d1e9cc514f26c93d019494d416c7185e7efceb48f2cb615b9c71daf6eb`.
Compared again 2026-12-05 (C4452 step 12b, the fork only): `_history_body.html`'s heading says Activity, and its Timeline tab includes Activity's bars (docs/fidelity/activity-days.md); the syslog view this record compares draws neither but the heading's word, so no region of it moves. Templates sha256 before: `7c9d4e6ae43b26336c3d96664a218092d238cb87f7a32c430ab89f405b975e77`.
Compared again 2026-12-05 (C4459): `_history_body.html`'s head gains an Export button, its tab row drops Export, and its Timeline filters apply at once with the identity line as a chip; none of it is in the syslog view's regions, which did not change. Compared by the template's diff, not by new shots. Templates sha256 before: `e0aa5a28217e96883a2c768653430f61e738085dbcf58572eebf609cd13b59fd`.
Compared again 2026-12-08 (C3522, the GUI review's LG2): lines alike but for their numbers (the same device, mnemonic and severity, the words equal once every run of digits is masked) fold into one row as identical ones do, its count reading "×N alike (numbers differ)" (`_log_run.html`), opening to each line at its own time; the older lines' end row and the view's note say "a line repeated beside itself, or alike but for its numbers, is one row". The lines' region's deviation widens to these rows (log: Log lines alike but for their numbers fold into one row); no other region moves. Compared by the templates' diff and the browser tests' measurements (tests/test_log_runs.py), not a new shot. Templates sha256 before: `dac69310000f7d43b4c1f29cea0b08ce2cc43c1e9439306ca0c3eff3e6e2e552`.
Compared again 2026-12-12 (C1367): `_logs_view.html` gains one line below the table, after the line counting names that are not devices, in its form (faint, small): the range's lines whose fields name no device or no mnemonic, "N lines in the last <range> could not be read as a device's syslog line (no device name or mnemonic found), so no row counts them, at any severity", drawn only when there are any. The board draws no such line; it is a deviation in the same form as the line beside it (docs/STANDING_APPROVAL_LOG.md, C1367's line). Nothing else moved; compared by the template's diff and `tests/test_logs_v2.py` (`test_the_range_s_unparsed_lines_are_said_at_any_severity`), not by new shots. Templates sha256 before: `cf7001481e03f5b9981ac1a66c74052226782df30ccd859cc9a434fd5013e81d`.
Compared again 2026-12-18 (C3390): `_logs_view.html` draws the older lines' part with the answer already asked at its boundary in place of "Loading older lines" (the same `_logs_older.html`, its rows and end row unchanged), and `_logs_older.html` marks the part `data-live-part`, so a live redraw draws it again rather than keeping it at an old boundary. What is drawn is what the part drew after Loki answered; no region moves and every verdict stands, no deviation. Compared by the templates' diff and tests/test_logs_buffer.py, not by new shots. Templates sha256 before: `041ad9d1b26c9ac1ae17f41763f13797cacc08185217de1ccfc11e746607b72b`.
Compared again 2026-12-19 (C4579): branches no route ever reached are removed, by the template's diff; nothing drawn moves but one hover, where the estimate of automatic troubleshooting on an incident names its source again. Every verdict stands. Templates sha256 before: `81b5724e8fc8c0d197d93e3ea1b693b910ef3a38654c554436e06d9f67190936`.
Compared again 2026-12-20 (C1953, the AI spend history (board AI4): History with only AI calls chosen gains a closed fold above its list, What it cost, by feature, by who asked and by day, read when opened (`_history_ai_spend.html`, new), shot at 1280 and 500 px and read; the spend panel's foot link takes the board's own words, its amount and bar macros moved to `_ai_parts.html` unchanged. Every other kind, tab and view draws as before)
Compared again 2026-12-24 (C4398): `_macros.html` gains `not_set_up`, the one macro saying an integration is not set up; the live device logs, Syslog by device, DHCP owner line and Discovered pages draw it with their words unchanged, so the drawn text and markup are as before and every verdict stands. Compared by the templates' diff. Templates sha256 before: `0148c5251e328eee920bd9aa9747348310df26ad057b43f3572d00abc53be055`.
Compared again 2026-12-24 (C4398): `not_set_up`'s parameters are renamed apart from the pages' carried keys (nsu_why, nsu_unset, nsu_list, nsu_setting), so the context walk no longer counts a page's 'list' or 'integration' as drawn; the drawn text and markup are unchanged and every verdict stands. Compared by the templates' diff. Templates sha256 before: `c9327bf4058ae17e8398b21342406c1e98294106af8bbc44d55898d395c244e6`.
Compared again 2026-12-25 (C1794): each syslog line's device time gains its measured skew beside it when the two differ by a minute or more ("(34.3 h behind, read as UTC)": when Mercury received the line less the device's own time, the year IOS omits taken nearest the receipt, a line naming no zone read as UTC and saying so, one in a zone other than UTC or GMT left unconverted); `_logs.html`'s Device time column, `_log_run.html`'s folded lines and `_drift_detail.html`'s hover carry it. Deviation (log: C1794: a line's device time with its measured skew); every other verdict stands. Compared by the templates' diff and tests/test_device_logs.py's `TestTheMeasuredSkew`, not by new shots. Templates sha256 before: `38231d96c13ebaa830f085829124c2be4126722da8a918fabcaa7479a9c78c71`.
Compared again 2026-12-26 (C4570, its second piece: W2, 2026-10-16, a classified message drowning every other line): `_logs_view.html`'s device table counts known noise apart. A device's Lines cell keeps its count and gains, faint and small after it, " · N known noise" where its lines carry a message a person classified as not a fault on its platform (`known_noise`, by the platform its sysDescr names), the messages on the hover; its Most frequent is of the messages not classified (" · known noise" after it only when nothing else was sent); one faint line below the table, in the form of the lines beside it, says what known noise is and where it is withdrawn, and another says when the classifications or the platforms could not be read. The board draws none of these; the Device table's verdict stays a deviation (log: C4570: Syslog by device counts known noise apart). Nothing else moved; compared by the template's diff and `tests/test_logs_v2.py` (`test_c4570_...`), not by new shots. Templates sha256 before: `2332777233688e39bb7ca8aeabdad8aa5ec11cbe0c06a51d48349dc8ab18fbd6`.
Compared again 2026-12-28 (C1780, what the answers lacked (board ai-context-gaps, self-signed): History with only AI calls chosen gains a second closed fold under What it cost, What the answers lacked, by kind, read when opened (`_history_ai_gaps.html`, new): how many answers had a needs round, each need kind asked, found and not found, and the newest rounds, each opening its call. Compared with the board's A to C from shots at 1280 and 390 px (tests/test_board_shots.py `test_history_ai_gaps`: history-ai-gaps-page-1280 beside board A, -390 beside C, which draws the two cards shortened where the phone stacks them whole). Every other kind, tab and view draws as before; no region's verdict moved). Templates sha256 before: `e15e0d4d66f57a228d886cb9b94bc6649237aad1847b81ec344a40c8482d1c93`.
Compared again 2026-12-30 (C870): `_history_body.html`'s Kind menu, drawn on the Timeline tab alone (`tab == 'timeline'`), draws a count beside each kind; the syslog view draws no Kind menu, so no region of this record moves and every verdict stands. Compared by the template's diff, not by new shots; the Timeline's own record: history.md. Templates sha256 before: `f20370cab7b7da63f835395bbb1d43f47821115ff00ccddb17420f42ef4d011a`.
Compared again 2026-12-31 (C3526's walk): `_logs.html`'s Device time cell and a single line's words, and `_log_run.html`'s folded lines' device times, are each wrapped in a span declaring them the device's own words (`data-verbatim`), so the no-UTC scan leaves a device's own time as it sent it; an attribute and a span only, nothing drawn moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `7ef9325cf627df7c53033756acdf9a70d82e5acbd4b2a414dcd0d5818fc6290c`.
Templates sha256: `da0ed7ef06d819325bebd78d020107f225002dee97c80b558e1fb73b62b332ec`
(2026-11-12, the two comparisons below merged: the tail slice's stale line and local times'
clock in the same `_logs_view.html` line pair, each kept; their own hashes were
`e82b7456ce24c06e6e712faabf681e0424e15c73f85b7e574c283c0001349b10` (the tail slice) and
`879e13f725ae802059f87228dc55fe5ebbf1bc0db49d2ce8bc5b0692087ba8e7` (local times).)
(2026-11-12, C3330, by the template diff and the pages tests/test_logs_held_stale.py draws, not
a new shot: once the logs-tail reader's last good read is older than its promise (its interval
times its stale factor, 15 s, as its job-health row judges it), an opened device's lines gain a
warning notice under their foot, "Held lines are <age> old: the logs reader has stopped (<its
last error>)", the foot drops "held by the logs reader, read <age>", and the failed-refresh
notice above the lines is not drawn then (each fact once); a fresh buffer draws as before. The
board draws no stale state: **deviation** (log: The Logs pages say when the held lines are past
the reader's promise). Every other region as compared. Before:
`6fea2a28da645e3f5d5fceaadf2db0a6f0c1622cd15f787a61df231427772d15`.)

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_logs_view.html`, each line's received time and the no-match line's window are `_macros.clock`'s: the viewer's own date and time, the zone named once on the screen, the UTC instant on hover; the lines' column reads "Received" without its "(UTC)"; the chart's day axis, built in Python, stays UTC days (C3290). Compared by the template's diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `6fea2a28da645e3f5d5fceaadf2db0a6f0c1622cd15f787a61df231427772d15`.
(2026-11-12, C3166 slice 2, by the template diff against the regions below and the pages
tests/test_logs_buffer.py draws, not a new shot: an opened device's lines are those the
logs-tail reader holds, drawn at once, with its read time in the lines' foot ("held by the logs
reader, read <age>") and a failed refresh's notice above them; a range reaching before them
gains one more body in the lines' table, "Loading older lines: those before <time>, older than
the logs reader holds, from Loki", which `_logs_older.html` (now compared here) replaces in
place with those lines, when Loki was asked for them and "the next 50"; the one-window note says a device's lines are the
reader's last 24 h and older ones asked once the view has drawn. The board draws no read time,
no loading row: **deviation** (log: The Logs pages draw the logs-tail reader's buffer). Every
other region as compared. Before: `525374eae31677bfc480c89199b4e6bb9a28b3b8460ba70d50f8248ec0f6b01d`.)
(2026-11-10, Lab 9 B5: `_history_body.html`'s tabs gain Export, its body drawn only on its own
tab (docs/fidelity/history-export.md); nothing else on this page moved. Before:
`a1c0c8448fc3c0adf67b4df0c828bc19f516a9b7a639bcee835fea73966dbbe0`.)
(2026-11-08 ~20:5x UTC, C2810: each device row of `_logs_view.html` and its opened lines' row
carry `data-key`, their stable keys, which the live merge matches rows by; nothing drawn moves.
Hashed again by reading the diff, with no new shot. Before:
`b8de5798017a759672219f70bf99452f0675922d4eb0bc55185be56b2298d108`.)
(2026-11-04, board H, H6: `_history_body.html`'s identity line counts a commit made under a
confirmed policy under its own words; nothing on this page moved. Before: `faa38c11db29e16fa3171d08c115f59ab48294e15a0c11facf78437799eaf2be`.)
(2026-11-02, C2268: `_history_body.html` draws a hidden answer slot under History's remote
header, where Verify and Push say their answer; nothing on this page moved. Before:
`4c2281d4d47ec4208b53b0b0c9d200ca9ce30cc4fa3a5b1048cac9bcca403b10`.)

Compared again 2026-11-01 (the overnight brief, item 6), by the template: `_history_body.html`'s identity line is not drawn when the kinds chosen show no commit ("No commit shown (kinds: ai_calls)…" counted nothing); no region of this record changed. Templates sha256 before: `e2e6dbe76b6d98a38ca182ea13ce5df2d0ed95c671fa5c16e9b473e85bf4df0f`.

Compared again 2026-10-15 (P7-03): `_history_body.html` gained a `data-concept` marker and one
sentence ("It claims: …") inside a Baselines row's detail, the block drawing each baseline's
Re-apply… link; this record compares History › Query's syslog view, where Baselines is only a tab
name (unchanged). No region here changed; the hash written again.

Compared again 2026-10-16 (C522): `_history_body.html`'s Baselines card gained a heading row (the
count of baselines and "How does this work?" in words, C503's rule), inside the Baselines tab's
branch, which this record's syslog view never draws; the History shots retaken
(tests/test_board_shots.py). No region here changed; the hash written again.

Compared again 2026-10-18 (the operator's walk of 2026-10-18, B): `_history_body.html` gained
the Kind choices one click away (All, Goldens, Intent, Deploys and restores, Measured,
unchanged, Restarts) under the Timeline tab's filters, inside the Timeline tab's branch, which
this record's syslog view never draws. The page rendered on test_device_v2's lab from the
templates as they were and as they are: every byte the same. No region here changed; the hash
written again. Templates sha256 before: `a5a617a0a1ec0a6eb699ae4933514f151891627437bb2bfef6aabd469ff0bc92`.

Compared again 2026-10-26 (15.14 part B): `_history_body.html` gained Jump to (a date field)
in the Timeline tab's filter bar, and its Kind choices and Kind menu links keep the day (`on=`),
all inside the Timeline tab's branch, which this record's syslog view never draws. Nothing
this board's page draws moved; no region here changed; the hash written again.
Templates sha256 before: `fa40e91b832453170ff5d22d740e80d54939fcf820cba3e1812894ebf63e0672`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it sits | History › Query tabs (Timeline, Query, Baselines, Authorisations), breadcrumb "Query › Syslog by device" | History, its Query tab on, breadcrumb "Query › Syslog by device · the network" (C667; the sidebar's Logs draws the same page) | **same** |
| Title and actions | "Syslog by device"; Copy the link; Save this view…; How does this work? | "Syslog by device" with its info link; Copy the link; Save this view… (since C667's saved views, 2026-10-11) | **same** |
| Range | 24 h, 7 d, 30 d, 120 d | the same four | **same** |
| Severity | in the opened device's filters | the same, and beside the range for the table | **deviation** (log: Logs' severity beside the range) |
| Coverage notice | "Part of this range holds nothing yet: … keeps logs 2 years (its Logs retention setting, Settings), but its log store began on 7 Sep, so the first 93 days … never kept; nothing to show is not nothing happened" | the same words from the setting and the store's first day; also days still being counted, and Loki holding more than the setting says | **same** |
| The one-window note | "The 27 days since were asked in one window (one log query spans at most 30 days 1 hour)" | "Counted per day by Mercury's logs reader … a device's lines are those the logs reader holds (its last 24 h), and older ones are asked from Loki once the view has drawn, at most 30 days at a time" (C3166) | **deviation** (log: Logs counts per day in a reader) |
| Headline | "142 lines at error or worse, 4 devices · a row opens its lines" | the same, for the range and severity asked | **same** |
| Device table | Device (a button opening it), Lines, Newest, Most frequent (with the interface: "%LINK-3-UPDOWN Gi0/3 (61)") | Device, Lines, Newest, Most frequent by mnemonic ("%DBAL-4-DELAYED_BATCH (1826)") | **deviation** (log: Logs counts by mnemonic) (log: C4570: Syslog by device counts known noise apart) |
| Opened device's filters | Severity, Mnemonic (with counts), From, To, Text contains | the same five, and Show | **same** |
| Trend | "Trend by mnemonic, lines per day": two series, y and x ticks, a key with "y: lines per day · x: date (UTC)" | the same, up to three series, from the first day counted | **same** |
| Lines | Received (UTC), Severity chip, Mnemonic, Message; newest first | the same, masked, each token cell on one line; identical adjacent lines one row "×N" with the first and last times, opening to each (C3452, provisional) | **deviation** (log: Logs: identical adjacent lines are one row) |
| Lines' foot | "Showing 3 of 61 matching lines · the next 50 · Open these lines on Logs" | "Showing 50 of 2295 matching lines … · the next 50 · Open r4's Logs tab · Open these lines on Logs" (the last opening the live tail filtered, since C675) | **same** |
| Footnote | "A line's time is when the collector received it, never the device's clock. The heartbeat lines are left out." | the same | **same** |
| Phone | no board | each device a wrapped row, each line its time and severity over its message | **deviation** (log: Logs at phone width) |

Compared again 2026-12-07 (C2842): `_history_body.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `55490497f67c6e3a97db7d0f78802f2b0b2e9e5a549c9396e26d9836d3894b5f`.
