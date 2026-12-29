# Fidelity: Monitoring › Dashboards

Monitoring's Dashboards view as built (`/v2/monitoring`: a network's fleet dashboard from its
Grafana, every panel drawn by Mercury from the dashboard's own definition), compared region by
region with its board (C1302: one of the eleven screens no walk touched). Read from shots of the
board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_monitoring_dashboards`), on tests/test_device_v2.py's lab: its
fake Grafana serving the captured search and dashboard models, the real dashboards reader's
store, the fleet role's real dashboard `rcn-lab-overview` set as Lab's own (CLAUDE.md, "Grafana's
dashboard ROLES"). The captured panel answers are throughput and interface state only, so the
other panels draw Grafana's no-data answer; a chart's drawing is read on the throughput panel.
The same template's Overview view is compared in docs/fidelity/monitoring-overview.md and its
Alerts view in docs/fidelity/alerts-explain.md and alerts-history.md.

Board: `redesign/MonitoringCharts.dc.html` ("Monitoring: native panels", 1440), on "NMAS
redesign mockups", the Services mockups NSOT_STAGE7_PLAN 1g signed off on 2026-09-30. There is
no phone board.
Shots: the board at 1440 and 1280 (`monitoring-board-*`); the page at 1440, 1280 and 390
(`monitoring-page-*`).
Compared 2026-12-29.
Templates compared: templates/v2/monitoring.html, templates/v2/_fleet.html
Templates sha256: `b629bf6086084f249360c176502a0eec1ae3f17870072e64298b3c0fba88bd6d`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Monitoring under Observe, the sidebar of 2026-09-30 | Monitoring current with its sub-items, the sidebar's nine destinations | **deviation** (log: The fork's sidebar: nine destinations) |
| The network | the Network picker in the top bar, "Default" | the top bar's network, and the title "Monitoring · Lab" | **deviation** (log: Stage 5 step 6: Monitoring has no Network menu of its own.) |
| Title and how | "Monitoring", one line saying every panel is drawn from the dashboard's own definition, "How dashboards are drawn here" | the title, its (i), one line: "Lab's Grafana dashboards, drawn here, and what each device is configured for." | **same** |
| Tabs | Dashboards, Topology, Alerts, Query, Hosts | Overview, Dashboards (current), Explore, Logs, Alerts, Coverage, Profile | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| The dashboard selector | "Dashboard RCN Lab — Monitoring, Telemetry, Alerting and Data Lake", open: every dashboard Grafana holds with its UID and panel count, the network's default marked | the same selector, closed in the shot; its list says every dashboard Grafana holds and that choosing one changes this view, not the default | **same** |
| The range | 1 h, 6 h, 24 h, 7 d | the same four, and a custom range with Apply, the step and how long the store keeps on hover (the device board's Custom) | **same** |
| Whose read | "Read 9 s ago · the dashboard refreshes every 10 s · Open in Grafana" | "Lab's fleet dashboard rcn-lab-overview, from Default's Grafana, which Lab inherits."; each panel its own read time | **deviation** (log: Monitoring › Dashboards: whose Grafana and dashboard it draws, each panel's read time, no Open in Grafana) |
| Rows | the dashboard's rows by their titles, each collapsible | each row's title as a heading, its panels under it | **same** |
| A panel | its title, its kind (gauge, stat, timeseries, table), its chart | the same title and kind; a chart drawn with its axes and legend; Grafana's own answer in words when it has no data ("The query ran; nothing matched it."), with the range, step and read time | **same** |
| A panel Mercury does not draw | a text panel: "Shown by Grafana: a text panel holds HTML, and HTML from Grafana is not run in the app's page" | "A text panel: Grafana draws it, this page does not.", and the same for alert lists and logs | **same** |
| Phone width | no phone board | the selector and range stacked, each panel full width; nothing past the screen | **same** |
