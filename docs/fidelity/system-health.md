# Fidelity: Settings › System health, and Home's line about Mercury itself

The UX fork's step 5a (C4452, branch `ux/redesign` only; docs/UX_FORK.md), as built, compared
region by region with board system-health (docs/boards/system-health.html, artboards A to C),
drawn and self-signed under the Phase 7 mode on the interface proposal the operator approved
on 2026-12-03 (docs/STANDING_APPROVAL_LOG.md, "Board system-health"). Read from shots of the
board and the pages side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_system_health`: Home at 1280; System health at 1280, with
its first group opened by a click, dark, and at 390), in the landing walk's world
(`_landing_world`). In that world job health raises a row for each reader that never ran, five
failing `nmas-*` jobs and an updater not installed: all Mercury's own. So Home draws the one
line, critical, and System health draws the items, the jobs and the readers each one group.
There is no phone board: the page is Home's list and a table, which reflow as Home's do.
Compared 2026-12-04.
Templates compared: templates/v2/system_health.html, templates/v2/_attention.html, templates/v2/_lp_card.html
Compared again 2026-12-05 (C4461, board run-pick C; the proposal: "Test the logging path moves to Settings › System health"): under the items, a card "The logging path": one sentence on what it shows, and "Test the logging path on <network>'s N devices" with its (i), every device of the network, what it sends on the button's hover (off with Loki not configured, why first on the hover); pressed, the test's run page opens (board F), and a refusal is drawn in the card. Board system-health draws no such card; board run-pick C draws it (log: "Board run-pick: Run commands' pick in three steps"). `_lp_card.html` is compared here from now on. Compared by the templates' diff and the board, not by new shots. Templates sha256 before: `86a1ec290ccd49282fe208e3baa31e94693e23784a67312dded7e2b4e5ad6fa3` (system_health.html and _attention.html).
Compared again 2026-12-10 (C2848): `_attention.html`'s drift row whose change from outside broke something (`drift_back`) opens Restore intent for its Put it back to intent… (the device page's Restore intent card, from its own read of the device), where it opened the Deploy card that stage 4 refused on a drifted device; the button's words, place and form and its Keep it beside it are unchanged, its (i) the Restore intent page's. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `bf230c799bf56677a6f51aa036a5ca18a967431c155b75a758d52d89eec03eca`.
Compared again 2026-12-10 (C3545; the operator's rule of 2026-11-12, an action's own step in a modal anchored to it): `_attention.html`'s **Acknowledge…** (`ack_form`) opens its reason, the item's choices, **Acknowledge** and **Cancel** in a modal anchored to it, where it opened them in the item; a refusal, or no answer in time, is said inside it, and once recorded it closes and "Acknowledged." is said in the button's place (log: "C3545: Acknowledge… asks in a modal"). Inside the modal, which is no card, its help link carries its words. Every other verdict stands. Compared by the template's diff and tests/test_live_redraw_keeps_form.py in a real browser, not by new shots. Templates sha256 before: `0fc4a04d22bdda636ddb18af398a0d0448932c361a8973a882f73a5ae58d7a86`.
Compared again 2026-12-10 (C3488): `_attention.html`'s Details of an item whose incident has a page of its own no longer draws the lost stream's facts, the heal's diagnosis or the AI analysis, each drawn on the incident page; an item with no page keeps them. Only a closed Details shortens; no region moves. Compared by the template's diff, not a new shot. Templates sha256 before: `c668b02d601fbb6e7f3d56f3ca6c476f6520f6da9c3225698d812236fa450d8c`.
Compared again 2026-12-14 (C3067): `_attention.html`'s lost stream's "not read for this loss" line, in an item with no incident page, ends with **Diagnose…** on "A telemetry stream is lost", where it said no control reads it yet. Only that line moves; every verdict stands. Compared by the template's diff, not a new shot. Templates sha256 before: `c480ecc234fbda5f2b47c03e4e4dcae96a1b0717b976fe492103bea13583da3a`.
Compared again 2026-12-14 (C3290): `_attention.html`'s hover copies of an item's words (its heading, its action's words, its clearing) say each time in them in the viewer's zone, the zone named, as the line draws it, where a heading's hover showed the raw instant ("2026-12-13T15:26:00Z"). Hovers only; nothing drawn moves and every verdict stands. Compared by the template's diff, not a new shot. Templates sha256 before: `47ab35b807c834b447cf51426a64b0779f9308063d3c8766edb8df1e089a3693`.
Compared again 2026-12-14 (C3290, the viewer's zone): a Needs attention row's headline (`_attention.html`'s `att-what`) draws its words through `times`, so an instant in them reads in the viewer's zone by the one clock, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `a9b4510c86e3be8b7a788f900265328494fd3e1d4bd0f683ef73dd723b394904`.
Compared again 2026-12-15 (C3290, the viewer's zone): `_attention.html`'s AI status and status line draw their words through `times` (their hovers through `times_text`), so a moment they say in UTC by name (the AI gateway's usage-limit refusal; `routes.v2.UTC_IN_WORDS`) reads in the viewer's zone, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `121f5a0bc7a09a1e15a32b84d4bbfc8b2ea2d4cf676eb9a0119e4df168abec0f`.
Compared again 2026-12-18 (C3545): `_attention.html`'s Review the fix…, Re-subscribe… and Lift the halt… open their card in a modal anchored to the control (`card_modals`); System health draws none of these three (its rows are Mercury's own), so nothing it draws moved. Compared by the template's diff. Templates sha256 before: `1ac7b133810eae093002dbff7124dfb6051879230d2b09e462e18081f69447bc`.
Templates sha256: `c45d7a7da67218417da4de248beba53f5cd71f7e77631a03e36023be02062d1e`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Home: the line (A) | "Mercury itself: 2 issues" under the list, linked, with "· 31 sources checked" muted | the same, a warning icon before it; its count is of items, a group of alike items counting each | **same** |
| Home: a critical item (A) | "Mercury itself: 1 issue · critical", the link and "· critical" in the danger colour | the same ("Mercury itself: 40 issues · critical" in the walk's world), an alert icon before it | **same** |
| Home: nothing (A) | "Mercury itself: nothing needs a person" | the same, a check icon before it | **same** |
| Home: the list (A) | the network's rows only; the sidebar's count the network's | the same (16 in the walk's world, Mercury's 40 left out): the split is made where the page is put together (`attention.about_mercury` in `assemble`) | **same** |
| Home: a source not read (A) | not drawn | "unreadable could not be read" stays a row on Home, and the line says "· 1 not read": a source not read can hide a network problem (CLAUDE.md, "a stale or unreadable source is itself a row") | **deviation** (log: Board system-health) |
| The sidebar (B) | Settings open, its sub-items General, Credentials, NetBox and System health, System health current | the same | **same** |
| The heading (B) | "System health" with How this works | the same (`doc_head`, `info('system-health')`) | **same** |
| The sentence (B) | "1 critical item needs you now: Grafana is not answering. Below it: 35 warning." and the counts muted | the same sentence and counts, Home's list's own; its summary also names the sources checked and any not read, as Home's does | **deviation** (log: Board system-health) |
| The chips (B) | not drawn | All, Critical and Warnings, as on Home, each linking to this page | **deviation** (log: Board system-health) |
| The items (B) | one line each, critical first: its level, what, its action, since when | the same, in Home's row layout: the level as a label, the age, the action a button or its words | **same** |
| Alike items (B) | "34 readers have never run on this host" as one line, opening to each | the same; a click on the group opens it to each member with its own action (the opened state) | **same** |
| Acknowledge… (B) | on an item acknowledged per event | the same form as Home's (`ack_form`); pressed, the item leaves the page and its counts (tests/test_system_health.py) | **same** |
| What was checked (B) | a table: Source, What it found, Value from, Checked, Rows | the same, as Home drew it before; a source not read in amber | **same** |
| Nothing wrong (C) | "Nothing about Mercury itself needs a person", then What was checked | the same | **same** |
| Dark and phone | not drawn | the theme's tokens; at 390 the rows stack as Home's do and the table wraps | **same** |
