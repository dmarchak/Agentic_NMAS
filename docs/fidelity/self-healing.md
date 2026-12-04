# Fidelity: Incidents › Self-healing, one control panel

The UX fork's step 9c (C4452, branch `ux/redesign` only; docs/UX_FORK.md row 9), as built,
compared region by region with board self-healing (docs/boards/self-healing.html, artboards A
to D), drawn and self-signed under the Phase 7 mode on the interface proposal the operator
approved on 2026-12-03 (docs/STANDING_APPROVAL_LOG.md, "Board self-healing"). Read from shots of
the board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_self_healing`: Overview and Guards at 1280 and 390, Fixes and
Runs at 1280, Runs once its timeline loaded), in the incident boards' world
(`_incident_world`: Default in dry run, a heal done, a heal rolled back that needs a person, a
can't-fix). There is no phone board: each tab's body is a page that already reflows (the
control strip, the 30-day board, the panel, the Fixes table, History's timeline).
Compared 2026-12-04.
Templates compared: templates/v2/self_healing.html, templates/v2/_self_healing_tabs.html
Templates sha256: `e54cda052d037f4c21f864e273ff38c3a7bf3436309c74127eb8fcb1f8930ef9`

The panel inside Guards is compared in heal-policy.md, the Fixes page in fixes.md, the strip
and the 30-day board in incidents.md; this record holds the page around them.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is | Incidents › Self-healing | the sidebar's Self-healing item, the second page beneath Incidents, current on every tab and on Fixes | **same** |
| The heading | "Self-healing" | the same, with How this works (`info('self-healing')`) | **same** |
| The tabs (A to D) | Overview, Fixes, Guards, Runs, the current one underlined | the same four, each a link (a reload or a shared address opens it), the current one marked; Fixes is the Fixes page's own address | **same** |
| Overview: the mode (A) | the control strip's switches: Self-healing and Automatic AI troubleshooting, with its line | the Incidents page's own control strip, the same element | **same** |
| Overview: 30 days and categories (A) | "Last 30 days: 96 self-healed · 12 AI-fixed (approved) · 23 person-fixed · 4 open", a tile per category | the Incidents page's own strip and tiles (`_incidents_board.html`), each tile's sparkline as on Incidents | **same** |
| Overview: the links (A) | not drawn | "Every incident · How each closed", to Incidents' Open and Closed tabs | **deviation** (log: Board self-healing: Incidents › Self-healing, one control panel) |
| Guards (B) | today's Self-healing panel whole: the mode with Policy history…, Fix kinds, Hard stops and guards with Edit…, Who is told, Stop self-healing everywhere? | the panel whole (`_heal.html`), its regions as heal-policy.md compares them, under Settings' sentence "Self-healing is each network's own: no network inherits it." | **same** |
| Fixes (C) | today's Fixes page under the tabs | the same, at /v2/fixes, its heading "Self-healing" | **same** |
| Runs (D) | each heal a line, newest first, and All on History | History's timeline loaded in place (`#hist-timeline` of /v2/history?kind=heal&since=30, the Overview's 30 days), its own lines and filters, and All on History under it. In this world every heal record is older than 30 days, so the shot draws History's own empty state ("Nothing matches, the kinds chosen in the last 30 day(s).") as the Overview draws "0 in 30 days"; the lines themselves are History's, shot by `test_heal_mark` | **same** |
| Dark and phone | not drawn | the theme's tokens; at 390 the tabs wrap and each body reflows as on its own page | **same** |
