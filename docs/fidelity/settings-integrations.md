# Fidelity: Settings › Integrations, each card says whether it works (C4452, the UX fork's step 11b)

The Integrations tab's cards as built on the fork `ux/redesign`, compared region by region
with their board. Read from shots of the board and the page side by side, in the same headless
Firefox, the page fed by the settings tests' four networks (tests/test_settings_v2.py,
`networks`) and the integrations reader's value stored from the card tests' probes
(tests/test_settings_integration_cards.py, `_store`;
`tests/test_board_shots.py::test_settings_integrations`).

Board: docs/boards/settings-integrations.html (A, a network's Integrations; B, a failing card
opened by Fix; C, Default's card not set up, opened by Set up; D, the phone), drawn 2026-12-05
by the agent on the interface proposal the operator approved 2026-12-03 ("Approve all, but
implement as a fork") and counted as signed off under the Phase 7 mode
(docs/STANDING_APPROVAL_LOG.md, "Board settings-integrations").
Shots: Branch's Integrations at 1280 and 390; its Grafana opened by Fix at 1280; Default's Kea
opened by Set up at 1280. Compared 2026-12-05.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| A card's line | the name, where its values come from, the answer, one button | the same, the answer and button at the right; on a column too narrow for one line they wrap under the name, still at the right | **same** |
| The answer | Connected, Failing, Not set up, Set, Not applicable | the same five, and Not checked yet when nothing is stored or the values changed since the last check; the check's time on hover | **same** |
| Failing's reason | under the line, in red | the same, the probe's own words, masked | **same** |
| The button | Change, Fix, Set up; Close once open | the same | **same** |
| How does this work? | not drawn | the card's one, in words, after its button (C503's rule) | **deviation** (log: Board settings-integrations: each integration a card that says whether it works) |
| Default's line | not drawn | "unset · inherited by N" or "set here · inherited by N", as its card said | **deviation** (log: Board settings-integrations: each integration a card that says whether it works) |
| Opened (B, C) | the choice, the fields with where each came from, Save and Test | the card's own body, unchanged, under the line | **same** |
| SDN controllers | not drawn | its own card, unfolded, at the tab's foot | **deviation** (log: Board settings-integrations: each integration a card that says whether it works) |
| Phone (D) | each card's name, answer and button | the same, the from words beside the name, the answer and button under it | **same** |

Templates compared: templates/v2/_settings_card.html, templates/v2/settings.html
Compared again 2026-12-05 (C4452 step 11c): an opened card's choice is no longer a row at the top of its body; its values say where they come from with Override, and its other choices are links at its foot (board settings-inherited, its own record docs/fidelity/settings-inherited.md). The line, the answer and the button are unchanged. Compared by that record's shots (Lab-3's Loki and Branch's Grafana opened). Templates sha256 before: `c4d44667c2af8da7953dd556cf3a58dc2dc267491d0ac77780f47606a98225e8`.
Compared again 2026-12-24 (C4398): `_macros.html` gains `not_set_up`, the one macro saying an integration is not set up; the live device logs, Syslog by device, DHCP owner line and Discovered pages draw it with their words unchanged, so the drawn text and markup are as before and every verdict stands. Compared by the templates' diff. Templates sha256 before: `05c2ae4ecffeb90e9e54142e918e7952b2a828814a04dabc1f3b64689d49db4c`.
Compared again 2026-12-24 (C938, words only): a Save that changes nothing says "Nothing changed: each field was as this card drew it, or already held what you typed.", where it said "every field already held what was sent", which was untrue for a field another person moved after the card was drawn: the card sends what it drew (`loaded`, CONCURRENCY_AUDIT R17), so that field is neither saved nor "already held". The same sentence in `_settings_card.html`, `_install_card.html`, `_notify_relay.html` and `_records_db_card.html`; nothing drawn moves and every verdict stands. Compared by the templates' diff and tests/test_stale_settings_form.py, not by new shots. Templates sha256 before: `ed13437a3786a7de8edd1639e0ff3f6102ec7ecc288cd7780567f064b1975c3f`.
Templates sha256: `f34b50a738bc7d3646ea71038d88a7ebef184f4421ee170748a88181926fafc9`
