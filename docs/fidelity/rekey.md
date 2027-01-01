# Fidelity: a device › Accept new host key…, the re-key card

The re-key card (C906) on a device's page, in place of its tab, compared region by region with
its board (C942). Read from shots of the board and the page side by side, in the same headless
Firefox (`tests/test_board_shots.py::test_rekey_card`), on Save's lab (tests/test_save_v2.py):
r2 kept with one real RSA key and answering now with another (the key read replaced at
`connection.read_host_key`, as tests/test_rekey_v2.py does), the page opened with `?op=rekey`
as the Needs attention row opens it.

Board: docs/boards/rekey.html, artboards A (the preview at 1280), B (the result), C (a check
failing), D (the phone, 390) and E (how it is reached), self-signed under the Phase 7 mode
(docs/STANDING_APPROVAL_LOG.md, "Board rekey"). The board draws the built card's words with
example keys; the device's header and the sidebar are schematic.
Shots: the board at 1280 (`rekey-board-re-1280`); the page at 1280, dark at 1280, and at 390
(`rekey-page-1280`, `rekey-dark-page-1280`, `rekey-phone-page-390`). The result, the refused
confirm and the failing check (B, C) are not shot: they are compared by the template and
tests/test_rekey_v2.py's pages (`TestTheConfirm`, the held-device and no-key cases).
Compared 2026-12-31.
Templates compared: templates/v2/_rekey.html
Compared again 2026-12-31 (C4727): at a phone's width the card's keys stack, each under its label (`op-keys` on the key list, stacked under 700 px), and an op card's paragraph breaks a word longer than its part (`overflow-wrap: anywhere` on `.op-part p`), so the summary's fingerprints wrap inside the card; the phone's two regions are now the same as board D, shot again (`rekey-phone-page-390`) and held by tests/test_rekey_phone.py. Nothing else in the card moved. Templates sha256 before: `7abff54af3af2815daa6ef60058042ebd900dee853ba212b393728c4adb05093`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `77bfbd28090fc83d12acce7b5c60e8ecb00463569a3d10027c87c5b391803398`.
Templates sha256: `45a306c5cdb3a15766828ba1875167ad473d96b17580b7b84e1e360aac7e5f87`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Devices lit, a schematic six-item sidebar | Devices open with All devices lit, the sidebar's destinations as built | **same** (the board's sidebar is schematic) |
| Device header and tabs | r2 with its kind, network and address; the bar's tabs Overview to Inventory | the header as built (its buttons and More), the five bar tabs, Overview underlined | **same** (the board draws the header schematically and says so) |
| Card head | "Accept r2's new host key", (i), Cancel | the same: How does this work? and Cancel | **same** |
| What: the summary | "Accept r2's new host key: keep the SSH host key it answers with now, <new>, in place of <held>." | the same sentence, the fingerprints whole | **same** |
| The two keys | Key Mercury holds (its type, when and by whom it was kept, how); Key the device answers with now | the same two, in that order, monospaced, the held one "kept 08:18 MST by Mercury: test:first-contact (first contact)" | **same** |
| The steps | "In the tool, in order; nothing is sent to the device:" and the four steps | the same words and steps | **same** |
| What will not happen | the four sentences | the same four | **same** |
| Details | Details, closed: the checks' summary and what it acts on | Details, closed: "7 checks passed · 2 at confirm · what it acts on" | **same** |
| The foot's words | what accepting means, then the plan it is bound to and what refuses | the same, "Bound to plan 1492b3685a089076" | **same** |
| The reason | "Why is this r2's own new key? (recorded with the key it replaces)" and its field | the same label, the field the card's width | **same** |
| The confirm | Keep the new key for r2, primary, with (i) | the same | **same** |
| The result (B) | chip, What happened, Recorded, Still true, the foot's line | the template's result state: the chip from `REKEY_WORDS`, the three parts and the same foot (tests/test_rekey_v2.py) | **same** |
| A check failing (C) | no confirm; "Not available: …" naming the failing check; Preview it again; nothing queued | the template's `may` false branch: the same words, the failing gates named, Preview it again, and a held device reads again when its hold ends | **same** |
| Phone: the keys | stacked, the fingerprint under its label | stacked, each fingerprint under its label (first compared in two columns, the log's "Re-key card at the phone"; fixed under C4727) | **same** |
| Phone: the summary | wraps inside the card | wraps inside the card, each fingerprint broken where the line ends (first compared running past the card's edge; fixed under C4727) | **same** |
| How it is reached | the Needs attention row a refused key raises, its action opening the card; the Actions menu's "Accept new host key…" | the row's words as `host_key_source` draws them, its action `?op=rekey`; the menu item as `_actions_menu.html` draws it | **same** |
| Dark | not drawn | the card in the page's dark tokens | **same** |
