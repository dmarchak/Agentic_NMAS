# Fidelity: Logs, the live tail (C675)

The sidebar's Logs as built, compared region by region with its board (C650's step). Read from
shots of the board and the page side by side, in the same headless Firefox, the page fed by the
logs-tail reader's value built from real lines of the lab's Loki (`tests/fixtures/loki/`,
`tests/test_board_shots.py::test_logs_tail`; the fixture's lines span several days, because the
test's Loki answers whatever window is asked, so the shot's times are not all inside 15
minutes; on the host they are).

Board: `LogsTail.dc.html` (board D, 1440 wide), on the canvas's "History, Query" page, drawn
2026-10-11 by the agent from the operator's design ("a LIVE TAIL") under the Phase 7 mode and
counted as signed off (docs/STANDING_APPROVAL_LOG.md). The board has no phone variant; the page
at 390 keeps the table whole and scrolls it in its box.
Shots: desktop 1440 (live; arrived from History › Query, filtered; paused); phone 390. Compared
2026-10-11.
Templates compared: templates/v2/logs.html, templates/v2/_logs_tail.html, templates/v2/_log_run.html
Compared again 2026-11-13 (C3452, the GUI review's item 4; provisional, operator review pending): the lines' received time, device and mnemonic cells never break inside their token (the stylesheet's `.lg-lines td.mono`), measured on one line each at 1280 and 1920 px in a real browser and scrolling inside its own cell at 390 (tests/test_log_runs.py); identical adjacent lines (the same device, mnemonic, severity and words) are one row, its words then "×N · <first> to <last>", opening to each line at its own time (`_log_run.html`, compared here from now on), and the note under the table says every count is of lines when a row holds a repeat. On the review's 77 lines: 76 rows (s3's two %SSH-4-SSH2_UNEXPECTED_MSG lines one row ×2; r4's 57 %DBAL-4-DELAYED_BATCH lines are 57 different counters, so each stays its row). The board draws each line its own row: the Lines region is a **deviation** (log: Logs: identical adjacent lines are one row). Compared by the templates' diff and the browser tests' measurements, not by new board shots (the boards are not in this checkout). Templates sha256 before: `1cff6ea40568a70569c4ff207d16189a41fe4bf5b0efd9faf281a10fd05ca9b5`.
Compared again 2026-11-13 (C3290, the words Python builds): `_logs_tail.html`'s message cell is marked `data-verbatim` (the device's line as sent, its own clock's "UTC" kept), an attribute only; nothing drawn changes. Compared by the template's diff, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `c7957fdc63c09b84f483dfd929f700d6f4fef85d5dde19afab8b3dd81d013a5e`.
Compared again 2026-11-26 (Stage 5 step 6): a background read not read yet, or whose stored value cannot be read, says so in one set of plain words on every page (`not_read_yet`, `read_unreadable` in _macros.html: "The DHCP server has not been read yet. Mercury reads it every 5 minutes, and this fills itself when it has."), where each page named its reader and a product. No region moves; every verdict is unchanged. Templates sha256 before:
`757d31c62ba1fb284f9010f815ab53c60acf3e0a17645e59503ffc5aad49a331`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's Logs line: "banner only, no sentence"): with nothing to draw, the page's answer is the sentence under its title, never a box: "Live device logs: not read yet. Mercury reads them every 5 seconds, and this page fills itself when it has.", or "Live device logs can't be shown: no log store is configured for this network. Set its log store in Settings › <network> › Integrations" (a link, where it said "the network's Loki card in Settings" in a box). The board draws neither state; an unreadable store stays its red alert, and the live, paused and failed states do not move. Compared by the template's diff and the page's test, not a new shot. Templates sha256 before:
`e90ad2f3d3ca95daf3af936788b5cfc56679d2432811870cb2df33448dc680e1`.
Compared again 2026-11-30 (Stage 5 step 6, one set of words for a read not done yet): the never-read sentence is `not_read_yet`'s, in its sentence form ("Live device logs have not been read yet. Mercury reads them every 5 seconds, and this fills itself when it has."), the same words every page draws; still under the title, no box. Every verdict unchanged. Templates sha256 before:
`ea14e4f68b6cd54866b25f3e8c9a35acf775ca2c6ebfefa363edf42cf6f84fd9`.
Templates sha256: `8e80f9d1887c7695977066360741c3a18931d2152dabb283eabf293d678256d9`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_logs_tail.html`, the newest line's time, Paused at, the log store's failure and each line's received time are `_macros.clock`'s: the viewer's own time to the second, the zone named once on the screen, the UTC instant on hover; the lines' column reads "Received" without its "(UTC)". Nothing else moves. Compared by the template's diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `cc865343c9bd0ab9755e745ae0b6432efe8bf7ed67fd4ab7b9101cdd6ce19e44`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Logs under OBSERVE, current | the same | **same** |
| Heading | "Logs", the network | the same | **same** |
| The live state | "Live · read 2 s ago", Pause, How does this work? | "Live · checked every 5 s · the newest line 21:19:18 UTC" (the read's time on hover), Pause; the manual's link is the title's (i), as on every v2 page | **deviation** (log: The tail says it checks every 5 s) |
| Counts | lines in the last 15 minutes, by severity group, devices | the same, for the whole window whatever the filters | **same** |
| Filters | device, severity, mnemonic, text; Clear filters | the same four, Show to apply them (no script), Clear filters when any is set | **same** |
| Lines | received time, device (a link), severity, mnemonic, message, newest first | the same, each token cell on one line; identical adjacent lines one row "×N" with the first and last times, opening to each (C3452, provisional) | **deviation** (log: Logs: identical adjacent lines are one row) |
| A cut list | "The newest 200 of the 230 lines are drawn; filter to narrow them" | the same, and "N of M lines match" when filtered; more than the window keeps (1000) said | **same** |
| Older | "Older than 15 minutes: History › Query › Syslog by device, with the filters you set here" | the same | **same** |
| Arrived from History › Query | "Filtered as you came: device s3, error or worse, text Gi0/3. Clear filters to see every line." | "Filtered as you came from History › Query: device s3, error or worse (0 to 3), text Gi0/3. Clear filters to see every line.", the filters set | **same** |
| Paused | "Paused at 18:20:12 · 37 new lines since", Resume | the same; the window held at that second, the count still moving | **same** |
| The log store cannot be asked | "Loki did not answer at 18:20:17 (connection refused). Showing the lines read at 18:20:12; asked again in 5 s" | "The log store did not answer at 18:20:17 UTC (connection refused). Showing the lines read at 18:20:12; asked again every 5 seconds", the last good window drawn; never read, not configured and an unreadable store each their own words | **same** |
