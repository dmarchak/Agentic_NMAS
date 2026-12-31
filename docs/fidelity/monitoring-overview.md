# Fidelity: Monitoring › Overview, Mercury's own charts first

The UX fork's step 10a (C4452, branch `ux/redesign` only; docs/UX_FORK.md row 10), as built,
compared region by region with board monitoring-overview (docs/boards/monitoring-overview.html,
artboards A to C), drawn and self-signed under the Phase 7 mode on the interface proposal the
operator approved on 2026-12-03 (docs/STANDING_APPROVAL_LOG.md, "Board monitoring-overview").
Read from shots of the board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_monitoring_overview`: the Overview at 24 h at 1280 and 390, and
a network with no metrics store at 1280), each once every chart had drawn. The charts are the
fleet-charts reader's answers to the lab Prometheus's captures of the three questions, read on
2026-12-04 at the Overview's 2-minute step (tests/test_monitoring_overview.py's stand-in);
Availability is a ring of two devices, one IPv4 and one IPv6. The charts' time axis is the
stand-in's (October), while each age is read from now: the shot's world, not the page. At phone
width the shot narrows the page after the charts have drawn (Firefox's narrowest window is 488
CSS px), so the charts run past their cards there; a phone draws them at its own width.
Compared 2026-12-04.
Compared again 2026-12-04 (C4452 step 10b, the fork only): `_monitoring_tabs.html`'s Explore
opens the metrics builder, which draws these tabs with Explore current; the Overview's tabs
draw the same seven, Overview marked. Compared by the template's diff, not by new shots.
Templates sha256 before: `1f5881c31bd6c352a9c0f6df8ce1a794a2a9409f2ddd92011a8f8fd219f46b21`.
Templates compared: templates/v2/_monitoring_overview.html, templates/v2/_monitoring_tabs.html
Compared again 2026-12-04 (C4452 step 10c, board monitoring-logs): Monitoring's Logs tab is marked current on the Logs page, which now draws the tabs; on this page nothing drawn moves, every verdict unchanged. Compared by the template's diff. Templates sha256 before: `929e9aa02e2eb0ea77ad9004416e1e0bd96e2d4b32350f662c39a3e94e67bd56`.
Compared again 2026-12-14 (C3290): the availability legend's lowest hour ("lowest 50% (02:00 UTC)") is drawn by the one clock through `times`, in the viewer's zone with its UTC on the hover, and the chart's label says it in plain zone words (`times_text`); the legend's words and place are unchanged, every verdict stands. Compared by the template's diff and tests/test_monitoring_overview.py. Templates sha256 before: `e09723eb53f355b3d8bd2d2d66b9bbc16195df133d09a6f8cf2ba6b5155ea230`.
Compared again 2026-12-31 (C1528): Monitoring's tab strip gains Heartbeat after Coverage (the Heartbeat windows page as a tab, board heartbeat-tab); nothing else in the compared templates moved, so this page's tabs region gains one tab and every other verdict stands. Compared by the templates' diff. Templates sha256 before: `d647b0e0b55b2d94b597f0ac44a1debfc94e63a054aaa3aeef24004576fd30de`.
Templates sha256: `9b9b393be6e6c7b2b6e7ab485e451d4aaa42132dba24661c62cb49f82d787e15`

The page around it (templates/v2/monitoring.html: the heading, the Dashboards and Alerts tabs'
bodies) is still on the UNCHECKED list (tests/test_board_fidelity.py); this record holds the
Overview's body and the tabs.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is | Monitoring, its first tab | the sidebar's Monitoring destination and its first page open /v2/monitoring/overview; the page's first sub-item is named Monitoring (it was Dashboards) | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| The tabs (A to C) | Overview, Dashboards, Explore, Logs, Alerts, Coverage, Profile, Overview underlined | the same seven in the same order, Overview marked; Explore opens the metrics builder under these tabs (10b); Logs opens the Logs page | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| Profile (A to C) | a tab | a tab, as today | **same** |
| The range (A) | chips 1 h, 24 h, 7 d, 24 h on | the same three, each a link, the current one marked (`aria-pressed`); the third says "7 days", the builder's own words for the range | **same** |
| The gap line (A) | "3 devices not monitored · Fix on Coverage", the count amber | the same words with the count, the devices named on hover, Fix on Coverage opening Coverage for the network | **same** |
| Every device monitored (B) | "Every device is monitored" | the same | **same** |
| The grid (A) | two columns of cards | two columns, the same card | **same** |
| Availability (A) | the chart, "checked 4 s ago", "Devices answering each hour: 100% · lowest 89% (13:00)" | the ring's hourly share drawn by the panels' chart, "checked" with its age, "Devices answering each hour: N% now · lowest N% (HH:MM UTC)" | **same** |
| Top CPU, errors, traffic (A) | a chart each, "read 2 min ago", a legend line and Open in Explore | each the reader's held answer drawn by the panels' chart, "read" with its age, the answer's own title and series count, Open in Explore the builder's address for the question | **same** |
| No metrics store (B) | a notice naming the network, linking Settings › Branch › Integrations; Availability alone | the same notice and link, Availability alone | **same** |
| 1 h's Availability (B) | a line, "Held hourly for the last 24 h: the 1 h range draws this hour." | the hour's value as a figure ("100%", "Devices answering this hour"), and the same sentence | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| 7 d's Availability | not drawn (B says the 1 h range draws this hour) | the 7 d range draws the ring's 24 hours and says so | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| The phone (C) | one column | one column below 640 px | **same** |
| Explore by sentence | not on this board | slice 10b | **later** |
| Logs folded in | not on this board | slice 10c | **later** |
