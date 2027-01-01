# Fidelity: Monitoring › Profile, and Propose

Monitoring › Profile as built (`/v2/monitoring/profile`, and `?propose=1`, Propose from the
connectors), compared region by region with its board (C1302: one of the eleven screens no walk
touched). Read from shots of the board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_unchecked_screens`), on the browser layout test's world
(test_profile_apply's lab: r2's real configuration and r6), in two states: Propose before Lab
has a profile; then the profile's management section proposed and committed as the person
(tests/test_profile_reaches_the_program.py `_propose_management`) and the network's
`_common.j2` set back to the older shipped one that does not render it (`_stale_common`), the
state board A draws, Coverage's held read taken again.

Board: on the second canvas ("NMAS v2 mockups"): `C566Profile.dc.html` (C566 board A,
Monitoring › Profile and Propose on v2, canvas v80 page C566, signed off 2026-10-07): the
profile's sections with how many devices hold each, a section the template drops "not rendered"
with Bring in the shipped version on Templates, and Propose's card (What changes, On the
devices, Checks, the commit bound to the proposal). There is no phone board.
Shots: the board at 1440, 1280 and 390 (`monitoring-profile-board-*`); the page at 1440, 1280
and 390 (`monitoring-profile-page-*`) and Propose at 1280 and 390
(`monitoring-profile-propose-page-*`).
Compared 2026-12-29.
Templates compared: templates/v2/monitoring_profile.html, templates/v2/_profile_op.html
Compared again 2026-12-30 (C972): Propose's Cancel and Close, and a version's Use link, carry the network the card proposes for (`list`), so the region they put back is that network's whichever network is active; URLs' arguments only, nothing drawn moves. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `d11607c3795ca042fefa87fb6d3ce374fe63f42a3e0e9edcfef2b799994b24dd`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `836e8e52519a44ad1e895a1225a922273a2726ffbad7cf529a269679129b6d13`.
Templates sha256: `5926a0daa18344106557d04c010f4fdddab5840f92a166075ea374673cc274e5`

The profile's table and Recommended configurations (`_profile.html`, `_profile_table.html`) are
compared with board recommended-configs in docs/fidelity/recommended-configs.md; this record
holds the page around them, the table's regions read against board A, and Propose's card.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Monitoring current, the sidebar of 2026-10-07 | Monitoring current with its sub-items, the sidebar's nine destinations | **deviation** (log: The fork's sidebar: nine destinations) |
| Title and network | "Monitoring", "Network Default" at the right | "Monitoring · Lab", the (i), one line saying what the profile is | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| Tabs | Dashboards, Coverage, Profile | Overview, Dashboards, Explore, Logs, Alerts, Coverage, Profile (current) | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| The profile's heading | "The network's profile", a chip "1 section reaches no device", How does this work?, Propose from the connectors… | the same, the chip "2 devices cannot receive a section" (counted by device) | **same** |
| What every device inherits | "Commit fed01a4, today 21:40 UTC, by <person>" | "Commit <sha>, just now." | **same** |
| The sections | a table: Section, Derived from, Applies to, On the devices, each count a chip | the same columns; each count from Coverage's held read, a section some device lacks offering Deploy to <device>… | **deviation** (log: Board recommended-configs-2: the profile's own sections, one press to deploy one to the devices missing it) |
| Not rendered | "0 of 9: not rendered", the older shipped template named, Bring in the shipped version on Templates | "0 of 2: not rendered", the same words and link | **same** |
| Recommended configurations | not drawn | a section under the profile, each configuration with Add to the N missing it… | **deviation** (log: Board recommended-configs: Monitoring › Profile's Recommended configurations) |
| Propose: the card | "Propose the profile from the connectors", How does this work?, Cancel | the same, in place under the profile | **same** |
| Propose: What changes | "One section is new; six are as committed.", a table Section, Proposed, Why | the same sentence counted, the same table, each section's reason in words ("not proposed", why) | **same** |
| Propose: On the devices | who would receive the new section and who would not | "Cross-checked against the committed intent of N devices", whose effective intent changes, Coverage then shows each section missing | **same** |
| Propose: Checks and the commit | pass, pass, note, at commit; "Commit the profile (1 section added)", bound to the proposal | the same checks and the commit bound to the proposal's hash | **same** |
| Phone width | no phone board | the tabs scroll, the table's columns narrow, Propose's table under its heading; nothing past the screen | **same** |
