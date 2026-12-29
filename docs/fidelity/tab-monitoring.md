# Fidelity: the device page's Performance tab (Monitoring)

The device page's Monitoring tab, now named Performance (`/v2/device/<name>?tab=monitoring`:
what monitors the device, and its device dashboard's panels drawn by Mercury for that device
alone), compared region by region with its boards (C1302: one of the eleven screens no walk
touched). Read from shots of the board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_monitoring_dashboards`), on tests/test_device_v2.py's lab: its
fake Grafana serving the captured search and models, the device role's real dashboard
`nmas-device` set (CLAUDE.md, "Grafana's dashboard ROLES"), the dashboards and device-folds
readers run over it. The captured panel answers are throughput and interface state only, so the
other panels draw Grafana's no-data answer; a chart and a table are read on Traffic in and
Interface status. Every panel of `nmas-device` selects by device, so no panel is left out in
this world; the left-out list is drawn by tests/test_device_v2.py on `rcn-lab1-snmp`. The device
page's shell is compared in docs/fidelity/device.md.

Boards: `redesign/DeviceMonitoring.dc.html` ("Device: Monitoring", 1440) and
`redesign/PhoneDeviceMonitoring.dc.html` (390), on "NMAS redesign mockups", the Services mockups
NSOT_STAGE7_PLAN 1g signed off on 2026-09-30.
Shots: the board at 1440 and 1280 (`tab-monitoring-board-*`), the phone board at 390; the page at
1440, 1280 and 390 (`tab-monitoring-page-*`).
Compared 2026-12-29.
Templates compared: templates/v2/_monitoring.html
Templates sha256: `fd31ce9aace2f0608a8e686912e27d9f96ef5b4f6ffce26832b07aa1b85d9323`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The tab's name | Monitoring, the fourth of eight tabs | Performance, the fourth of five | **deviation** (log: Board device-header: a device's page as a hub, its health header, five tabs and the command bar) |
| Whose dashboard | not drawn | "Network Lab: Lab's device dashboard nmas-device, from Default's Grafana, which Lab inherits." | **same** |
| Monitored by | not drawn on the board; the plan's "Monitoring (with Monitored by, Coverage's cells for the device)" | Monitored by first, Coverage's answer for the device or that the coverage reader has not read the network yet | **deviation** (log: Stage 5 step 6: Monitored by answers first.) |
| The dashboard selector | "Dashboard RCN Lab 1 - SNMP per device", open: only dashboards with a device variable, "1 of the 5 Grafana holds", the default marked | "Dashboard NMAS device", closed in the shot, "2 of 6 dashboards can show a single device" beside it | **same** |
| The device | `device r3` with a lock | `device = r3` with a lock | **same** |
| The range | 1 h, 24 h, 7 d, Custom | 1 h, 6 h, 24 h, 7 d, and a custom range with Apply, the step and the store's limit on hover | **same** |
| Read and age | "Read 12 s ago · every 30 s" beside the range | each panel its own range, step and read time | **deviation** (log: A device's Performance tab: the dashboard's rows as headings, each panel's read time, the collector's side of its streams, no Open in Grafana) |
| Which panels apply | the panels that select the device drawn | the device-folds reader's checks decide; before they are held, one line says which panels apply is not checked yet and every panel is drawn | **deviation** (log: A device's Performance tab draws its Grafana checks as a reader holds them) |
| The panels | one grid: a stat, the interface table, throughput and errors charts | the dashboard's rows as headings (At a glance, Traffic, Errors and discards, Routing neighbours, Reachability and load, Interfaces, Detail), each panel its title, kind and chart or table, or Grafana's own answer in words when it has none | **deviation** (log: A device's Performance tab: the dashboard's rows as headings, each panel's read time, the collector's side of its streams, no Open in Grafana) |
| Panels left out | "4 panels left out: their queries do not select by device", Panel, Why, Its query, Open the dashboard in Grafana | the same heading and table when any is left out (none of nmas-device's is), no link out | **deviation** (log: A device's Performance tab: the dashboard's rows as headings, each panel's read time, the collector's side of its streams, no Open in Grafana) |
| The collector's side | not drawn | a closed "The collector's side of r3's streams · sessions, bytes and last receive on Mercury's host" under the panels | **deviation** (log: A device's Performance tab: the dashboard's rows as headings, each panel's read time, the collector's side of its streams, no Open in Grafana) |
| Phone width | PhoneDeviceMonitoring: the controls stacked, the panels one column | the selector, device and range stacked, the panels one column, nothing past the screen | **same** |
