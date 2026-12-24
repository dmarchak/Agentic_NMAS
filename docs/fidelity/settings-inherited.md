# Fidelity: Settings, an inherited value with Override where it is drawn (C4452, the UX fork's step 11c)

A network's settings cards as built on the fork `ux/redesign`, compared region by region with
their board. Read from shots of the board and the page side by side, in the same headless
Firefox, the page fed by the settings tests' four networks (tests/test_settings_v2.py,
`networks`; `tests/test_board_shots.py::test_settings_inherited`).

Board: docs/boards/settings-inherited.html (A, a network's card whose values are Default's,
opened; B, Override pressed on its URL; C, a card that is the network's own, opened; D, the
phone), drawn 2026-12-05 by the agent on the interface proposal the operator approved
2026-12-03 ("Approve all, but implement as a fork") and counted as signed off under the Phase 7
mode (docs/STANDING_APPROVAL_LOG.md, "Board settings-inherited").
Shots: Lab-3's Integrations, its Loki opened, at 1280 and 390; Override pressed on Loki's URL
at 1280; Branch's Integrations, its own Grafana opened, at 1280. Compared 2026-12-05.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| An inherited value (A) | the value, "from Default", Override | the same, its description under it as every setting has | **same** |
| A value set nowhere (A) | "built-in default, set nowhere · Override" | the same | **same** |
| The card's note (A) | every value here is Default's | the same words | **same** |
| The other choices (A, C) | links at the foot: Not applicable… on an inherited card; Inherit from Default… and Not applicable… on its own | the same, small buttons, each with the switch's (i), the rule for every action | **deviation** (log: Board settings-inherited: an inherited value says where it comes from, with Override) |
| Override pressed (B) | the switch to its own, every field from Default's value, the pressed one focused | today's preview (what changes, the fields, what will not happen, the confirm), the URL field focused, each field under its label the width of its column | **same** |
| The three-way row | not drawn | gone | **same** |
| Phone (D) | the value, its origin and Override wrapping under it | the same; the full-page phone shot leaves the monospace values' glyphs unpainted, a capture artifact: measured in the same Firefox at 390 (twice the pixels), each value is laid out at its row's start, 28 to 35 px wide, in the ink colour, visible | **same** |

Templates compared: templates/v2/_settings_card.html, templates/v2/_settings_switch.html
Compared again 2026-12-24 (C4398): `_macros.html` gains `not_set_up`, the one macro saying an integration is not set up; the live device logs, Syslog by device, DHCP owner line and Discovered pages draw it with their words unchanged, so the drawn text and markup are as before and every verdict stands. Compared by the templates' diff. Templates sha256 before: `48185488685bb9f7f631b5c06fc7d3d40cdd705c732c568df80665c029efa518`.
Compared again 2026-12-24 (C938, words only): a Save that changes nothing says "Nothing changed: each field was as this card drew it, or already held what you typed.", where it said "every field already held what was sent", which was untrue for a field another person moved after the card was drawn: the card sends what it drew (`loaded`, CONCURRENCY_AUDIT R17), so that field is neither saved nor "already held". The same sentence in `_settings_card.html`, `_install_card.html`, `_notify_relay.html` and `_records_db_card.html`; nothing drawn moves and every verdict stands. Compared by the templates' diff and tests/test_stale_settings_form.py, not by new shots. Templates sha256 before: `f7e22bdb89153d65471fe6d3a279d6b5e7dfd79c2ebf16feb4a238dfa4973ea5`.
Templates sha256: `8ac0ca88dee0df9a5ff5e7c1041c4109bc54f52ce36a29251c4bad308a27673a`
