# Fidelity: Monitoring › Coverage › Deploy missing templates

Coverage's combined deploy as built (`/v2/monitoring/apply?scope=templates&device=…`), compared
region by region with its board (C1302: one of the eleven screens no walk touched). Read from
shots of the board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_unchecked_screens`), on the browser layout test's world
(test_profile_apply's lab: r2's real configuration and r6) with Lab's profile holding the
management section, committed as the person, the shipped `_common.j2` rendering it, r6 and r2
chosen.

Board: on the second canvas ("NMAS v2 mockups"): `CoverageDeploy.dc.html` (artboard A2, Deploy
missing templates, signed off 2026-10-02 with Coverage's redraw): a card per device in a settable
order (Earlier, Later, Leave out), its ONE program, its checks, a configured template not
reporting named with Diagnose, the bound statement, Back and one confirm. There is no phone board.
Shots: the board at 1440, 1280 and 390 (`coverage-deploy-board-*`); the page at 1440, 1280 and
390 (`coverage-deploy-page-*`).
Compared 2026-12-29.
Templates compared: templates/v2/coverage_deploy.html, templates/v2/_coverage_deploy_preview.html
Templates sha256: `561b492daba45c984188637d6898f7189d7a9cd168ef27cd444f9fb6dec8ae4d`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Monitoring current, the sidebar of 2026-10-02 | Monitoring current with its sub-items, the sidebar's nine destinations | **deviation** (log: The fork's sidebar: nine destinations) |
| Breadcrumb and title | "Monitoring › Coverage › Deploy missing templates", "Deploy missing templates to 3 devices", How does this work? | the same breadcrumb; "Deploy missing templates to 2 devices", the (i) | **same** |
| What it does | "Each device gets ONE program: every template it is missing, in the order shown, sent and verified as one change, rolled back as one. Nothing else in its intent is sent. Devices go one at a time, in this order; the first that fails verify stops the rest." | the same sentence | **same** |
| A card per device | "1. r7 · one program: SNMP, Syslog, …", Later, Leave out | "1. r6 · one program: SNMP, LLDP, Management sources", Later, Leave out; the next Earlier, Leave out | **same** |
| The program | the first device's program open, the rest "The program: N templates, one program", closed | the same: the first open, the rest closed with their count | **same** |
| Masked lines | the community as `<masked>` | the community as `<redacted:snmp_community>`, masked by position | **same** |
| The checks | "device read now · no other operation holds r7 · templates approved · verify reads each template back, then a scrape, a log line and a heartbeat arriving" | each check its badge (pass, at apply), and the verify's scope in words (FULL or QUICK, what it reads back, what waits) | **same** |
| Not reporting | "NTP is not reporting (configured, not synchronised): not part of this deploy, it is configured. Diagnose it on s6" | drawn when a configured template does not report; none in this world | **same** |
| Bound and the confirm | "Bound to these programs: if a device or a template changes before you confirm, nothing is sent and this preview is read again.", Back, "Deploy to 3 devices, in this order" | the same words, "No line outside the missing templates is sent, and nothing on a device is removed." before them; Back; "Deploy to 2 devices, in this order", its (i) | **same** |
| Phone width | no phone board | the cards one under another, each program's lines wrapping inside its box, the confirm under them | **same** |
