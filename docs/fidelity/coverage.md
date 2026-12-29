# Fidelity: Monitoring › Coverage

Monitoring › Coverage as built (`/v2/monitoring/coverage`), compared region by region with its
boards (C1302: one of the eleven screens no walk touched). Read from shots of the board and the
page side by side, in the same headless Firefox (`tests/test_board_shots.py::test_unchecked_screens`),
on the browser layout test's world (test_profile_apply's lab: r2's real configuration and r6)
with Lab's profile holding the management section and the network's `_common.j2` set back to the
older shipped one that does not render it (the state C566 board B draws), Coverage's held read
taken again.

Boards: on the second canvas ("NMAS v2 mockups"): `C566Coverage.dc.html` (C566 board B: the
Management column, and the Needs attention row, signed off 2026-10-07 with board A), the latest
drawing of the grid the REDRAW's artboard A (2026-10-02) signed off: row checkboxes only, icons
with the why on hover, a not-reporting cell linking to its diagnosis, one combined deploy. The
Needs attention row board B draws below the grid is the row's own (Needs attention), not this
page. There is no phone board.
Shots: the board at 1440, 1280 and 390 (`coverage-board-*`); the page at 1440, 1280 and 390
(`coverage-page-*`).
Compared 2026-12-29.
Templates compared: templates/v2/coverage.html
Templates sha256: `80bf8dc62ff402db77c538d7e915a86e0cbe4191dec9fa78c56d87af35688719`

The grid itself (`_coverage.html`) is compared in docs/fidelity/decline.md (C342's Decline); this
record holds the page around it, and the grid's regions read against board B.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Monitoring current, the sidebar of 2026-10-07 | Monitoring current with its sub-items, the sidebar's nine destinations | **deviation** (log: The fork's sidebar: nine destinations) |
| Title and tabs | "Monitoring", Dashboards, Coverage, Profile | "Monitoring · Lab", the (i), one line; Overview, Dashboards, Explore, Logs, Alerts, Coverage, Profile | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| The count | "0 of 9 devices fully covered · 2 lines missing on 9 devices (Management sources)" | "0 of 2 devices fully covered · 3 templates missing on 2 devices" | **same** |
| How it is read | not drawn | "Read just now by Mercury's coverage reader, at once after a commit and every 5 minutes", and a line for templates whose reporting is unknown | **same** |
| The profile | "The profile: commit fed01a4. Columns: what each device's committed golden holds of each section. Open the profile" | "The monitoring profile: commit <sha>, just now. Sections: …", each section's source | **same** |
| The grid | Device, SNMP, Syslog, Heartbeat, NTP, LLDP, Telemetry, IP SLA, Mgmt sources; a tick a cell | the same columns, each cell an icon with its why on hover (configured, not configured, not reporting, n/a, declined, not rendered, unknown) and the legend under the grid | **same** |
| Not rendered | the cell "not rendered" linking to Templates; the device's box disabled with that reason | the Mgmt sources cell the not-rendered mark, its why on hover naming the template | **same** |
| Selection | row checkboxes; "2 devices ticked. Apply previews each device's program…", Apply to 2 devices… | row checkboxes; a bar "1 device selected · r6 · 1 missing template", Deploy missing templates…, How does this work?, Clear | **same** |
| A long fleet | "… 6 more devices, the same: show them" | each device a row (two here); a fleet of hundreds is the large-fleets rule's (tests/test_large_fleets.py) | **same** |
| Phone width | no phone board | the count, the reader's lines and the profile stacked; the grid scrolls sideways inside its box | **same** |
