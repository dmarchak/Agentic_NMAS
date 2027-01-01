# Fidelity: Settings' side menu (C4452, the UX fork's step 11a)

Settings' side menu as built on the fork `ux/redesign`, compared region by region with its
board. Read from shots of the board and the page side by side, in the same headless Firefox,
the page fed by the settings tests' four networks (tests/test_settings_v2.py, `networks`;
`tests/test_board_shots.py::test_settings_menu`).

Board: docs/boards/settings-menu.html (A, a network's Integrations; B, Mercury › Connections;
C, the phone), drawn 2026-12-04 by the agent on the interface proposal the operator approved
2026-12-03 ("Approve all, but implement as a fork") and counted as signed off under the Phase 7
mode (docs/STANDING_APPROVAL_LOG.md, "Board settings-menu: Settings, one side menu").
Shots: a network's Integrations at 1280 and 390; Mercury › Connections at 1280; Change pressed,
the picker open, at 1280. Compared 2026-12-04.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is | beside the page's body, on every Settings page | the same: base.html draws it beside every page the sidebar counts as Settings, a network's pages and Mercury's | **same** |
| This network | the heading, a box with the network's name and Change ▾ | the heading, the network's name in bold and Change beside it (a button opening board H's picker); "the base layer" beside Default; a deleted network or a name that is none says so in its place | **deviation** (log: Board settings-menu: Settings, one side menu) |
| Change pressed | not drawn | board H's picker, the scope bar's, unchanged: Default first, standalone, inheriting with their own values, inheriting everything (folded), unreadable, New network… (its form opening in the page's body); it opens inside the menu, the items below it | **same** (board H's own record, docs/fidelity/settings.md) |
| This network's items | Integrations, Network, Credentials, NetBox, the page shown marked | the same four, each at its own address, the page shown marked and `aria-current` | **same** |
| Mercury's items | Connections, Access and identity, Platforms and roles, Console servers, Notifications, AI, Diagnostics, System health | the same eight, in the installation's tab order (Diagnostics, AI, Notifications after Console servers), System health last | **deviation** (log: Board settings-menu: Settings, one side menu) |
| The heading | "Lab · Integrations", "Mercury · Connections" | the same, the network's mode beside a network's ("inherits from Default") | **same** |
| The page's body | Integrations as cards, each one line and its state (Connected, Not set up, Failing) | the network's settings as today, each group its section | **later** (step 11b, the integration cards) |
| Phone | the menu folded to one line, "Settings: Lab › Integrations ▾" | the menu's items wrap above the page, each a chip, the page shown marked | **deviation** (log: Board settings-menu: Settings, one side menu) |
| The sidebar | not drawn | the sidebar's Settings keeps its sub-items (General, Credentials, NetBox, System health) beneath it, as every destination draws its pages (step 1's sidebar, modules/nav.py) | **deviation** (log: Board settings-menu: Settings, one side menu) |
| Read again | not drawn | when a network is created or deleted, the menu reads itself again (`settings_v2.scope`, on `lists`), the same menu the page drew | **same** |

Templates compared: templates/v2/_settings_menu.html, templates/v2/_settings_pick.html, templates/v2/base.html, templates/v2/settings.html, templates/v2/settings_installation.html
Compared again 2026-12-05 (C4457): `settings.html`'s notice for a network that is not one (deleted, or never one) draws its sentence through the shared macro `network_gone` (templates/v2/_macros.html), which holds the same words, so the Map draws the same case in the same words. The page renders the same; compared by the template's diff and the deleted-network tests, not by new shots. Templates sha256 before: `c0d79c4d4bd3fc28027675f252e0f5e47b659817d5ac731afb80e07ebf09e579`.
Compared again 2026-12-05 (C4462, board top-search): `base.html`'s device box is the one search, its answers drawn under it; the side menu and the pages did not change. Compared by the template's diff, not by new shots. Templates sha256 before: `8897e1bed03a0d38f0a217547a84c51480c7f88ca7c02aecf16b3550043ba8ab`.
Compared again 2026-12-19 (C1783, board top-search F): `base.html`'s search box names endpoints in its placeholder and label ("Search devices, endpoints, pages and commands"); nothing this record compares moved. Compared by the template's diff, not by new shots. Templates sha256 before: `476d36b26233f0d809dc84bdb04dd998a11f236c52a9d16c5699eef305a7480d`.
Compared again 2026-12-21 (C1496): `settings_installation.html`'s Connections tab includes one more wide card at its foot, after Record stores (Credentials: expiry and age, its own template); the side menu, the tabs and every other card are as before. Compared by the template's diff, not by new shots; the card's deviation is logged (docs/STANDING_APPROVAL_LOG.md, "Connections: Credentials, expiry and age").
Compared again 2026-12-24 (C2220): the top bar's AI chip carries a hover title on its control, "AI chip: what AI is spending; opens its spend panel", the name the manual gives it; the chip's own words and its title inside are unchanged. Nothing drawn moves. Compared by the templates' diff, not by new shots. Templates sha256 before: `9a675bf0e6ffeaace04984634a71cb2fa60a5d63f71ffe63496bd99bd66b4b68`.
Compared again 2026-12-25 (C4539, the viewer's zone): `base.html`'s `<body>` carries `data-tz-kept`, the viewer's kept zone, which the charts draw their axis and hover in; an attribute nothing draws, so the side menu and the pages do not move. Compared by the template's diff, not by new shots. Templates sha256 before: `34a88553eb9bf38f7a8d3a1f0ead1b8a6f11c7f0af98ff273ea1c72734c5c906`.
Compared again 2027-01-01 (C3292, the viewer's zone): `base.html` draws, after the body's content, a hidden mark naming the zone the page named (`<span hidden data-zone-named>`), read by the script to tell the fragments it asks for; an element nothing draws, so the side menu and the pages do not move and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `adf82a4ae59a3d6019ae0085b152257155c8ee9d27860a4a74a23000f12226b5`.
Templates sha256: `33b0e0f496aaeb3af8af34cd23592ecbded55d0298a0c1410bb6b8389e455dd5`
