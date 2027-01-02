# Fidelity: Monitoring › Heartbeat

The Heartbeat windows page as Monitoring's Heartbeat tab (`/v2/monitoring/heartbeat`, C1528),
compared region by region with its board. Read from shots of the board and the page side by
side, in the same headless Firefox (`tests/test_board_shots.py::test_heartbeat_tab`), on
tests/test_heartbeat_remeasure.py's world (s3's captured arrivals and restart, an installed rule
for s3 only, s9 told to heartbeat with none), the heartbeat-plan reader run once as its schedule
would.

Board: docs/boards/heartbeat-tab.html, artboards A (the page at 1280), B (the phone, 390) and C
(how it is reached), self-signed under the Phase 7 mode (docs/STANDING_APPROVAL_LOG.md, "Board
heartbeat-tab"). The board moves only the page's place; the card is drawn from the page as
built, with the board's own example devices.
Shots: the board at 1280 (`heartbeat-tab-board-heartbeat--1280`); the page at 1280, dark at 1280,
and at 390 (`heartbeat-tab-page-1280`, `heartbeat-tab-dark-page-1280`, `heartbeat-tab-phone-page-390`).
Compared 2026-12-31.
Templates compared: templates/v2/heartbeat.html, templates/v2/_monitoring_tabs.html
Templates sha256: `4ed046a651132daba00d09527e0d62edd31206aa9eb807d1be4249843a43764f`
Compared again 2027-01-02 (C4725): the held line's words only (`#hb-held`). The reader now measures from Loki again only when what the windows are measured from moves or after 4 hours, and compares the installed rules every 15 minutes, so "every 15 minutes" no longer says when the windows were measured. The board's line was amended to the same words (docs/STANDING_APPROVAL_LOG.md, "Board heartbeat-tab amended"), so the region stays the same; nothing else in either template changed.
Compared again 2027-01-01 (C4726): at a phone's width the table holds its columns to their words (`.hb-table` in static/css/nmas-v2.css: a 720 px minimum and `overflow-wrap: normal` in its cells), so it scrolls sideways in its card as board B draws and no word breaks inside a cell; the shot taken again (`heartbeat-tab-phone-page-390`), and tests/test_v2_layout_in_a_browser.py (`TestTheHeartbeatTableScrollsInItsCard`) holds it in a real 390 px frame: the page no wider than the frame, the table scrolling in its card, the lit tab whole in its strip, no word broken in any cell. The phone's two regions are now the same. The templates did not change (the hash stands).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Monitoring lit, a schematic six-item sidebar | Monitoring open with its sub-items, the sidebar's nine destinations; Needs attention no longer lit | **same** (the board's sidebar is schematic; the fork's sidebar is its own record) |
| Title | "Heartbeat windows" with its (i) and the heartbeat sentence | the same, the browser's title "Heartbeat windows · Monitoring" | **same** |
| Tabs | Overview, Dashboards, Explore, Logs, Alerts, Coverage, Heartbeat (lit), Profile | the same, Heartbeat lit with `aria-current` | **same** |
| The installation's sentence | "The installation's windows: every network's devices told to heartbeat, measured from Default's log store and written to the one rules file Grafana loads." | the same words | **same** |
| The reader's line | "Measured 4 min ago by Mercury's heartbeat reader: again when a device, its restarts or the interval move, or after 4 hours. The installed rules are compared every 15 minutes." (amended 2027-01-02, C4725) | the same, "Measured just now" in this world | **same** |
| The count | "1 of 3 devices needs a new window: the hourly check fails for it. No device restarted in the measured week." | "1 of 2 devices needs a new window: the hourly check fails for it. Restarts excluded (the gap across each is the boot, not the interval): s3 (1)." (first shot: "need … for them" and a lowercase "restarts", corrected under C901 and shot again) | **same** |
| The table | Device, Installed, Measured, From, The check, Write; a box per device | the same columns, each device a link, the measured window's provenance and a "needs a new window" mark | **same** |
| The confirm | Write the ticked windows | the confirm's two lines (only the ticked devices written; writes the new window of s9, and no other), Write the ticked windows and How does this work? | **same** |
| Phone: tabs | the strip scrolls sideways, Heartbeat in view | the strip scrolls sideways, Heartbeat whole in view in a 390 px frame (measured: the lit tab at 234 to 297 inside the strip's 16 to 362). The shot still draws it cut, because the shot's walk holds the page to 390 only after it has loaded and the strip has already scrolled to a wider page's place (first compared as the log's "Heartbeat tab at the phone"; measured again under C4726) | **same** |
| Phone: table | the table scrolls sideways in its card | the table holds its columns to their words (`.hb-table`: a 720 px minimum, words never broken) and scrolls sideways in its card, every word whole (first compared squeezed, words broken inside them, the log's "Heartbeat tab at the phone"; fixed under C4726) | **same** |
| How it is reached | the tab, and the failing check's row opening the same tab | the tab; job health's row action is unchanged and opens `/v2/monitoring/heartbeat` | **same** |
| Dark | not drawn | the page's tokens with their dark values | **same** |
