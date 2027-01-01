# Fidelity: Settings › Installation › Notifications (2026-11-03)

Board: `heal-to-intent.html`, artboard B (1440), docs/boards/heal-to-intent.html, approved by the
operator 2026-11-03 ~19:5x UTC (docs/STANDING_APPROVAL_LOG.md, "Board H approved by the
operator: heal to intent (Lab 10)"). Its yellow callouts are notes for the builder.

Shots: `tests/test_board_shots.py::test_notifications` (`notifications` at 1440, 1280 and 390:
the relay set with its password, a team of two addresses, one verified and one with its code
waiting, and a verified webhook whose last delivery failed with HTTP 503 from a fake receiver),
beside the board's shot from `test_heal_tab` (`heal-tab-board-1440`, artboard B). The states the
shots do not draw (each form open, a refusal, a code typed, an edit to a new URL, a removal's
question) are compared by the templates and tests/test_notify_v2.py.
Templates compared: templates/v2/_notify.html, templates/v2/_notify_relay.html
Compared again 2026-11-24 (the week plan's Stage 5, every setting's description): `_notify_relay.html` draws one line under each relay field, what the setting does in plain words, from `settings_schema.DESCRIPTIONS` through `_macros.setting_desc`; the password (the credential store's, not a setting) has none. Nothing else moves and no region's verdict changed. Artboard B draws no such line: a deviation, logged once (docs/STANDING_APPROVAL_LOG.md, "Settings: every setting's description"). Compared by the template's diff and tests/test_settings_descriptions.py's render, not by new shots. Templates sha256 before: `cd468e69751a6502a653868135858fdcf3ab961036558b1d97ccb91a3bfb7901`.
Compared again 2026-11-24 (C2405): the tab redraws itself live (`hx-get` of its own GET,
`notify_v2.tab`, on `notifications` and `settings`, the keys its changes announce), and each
form a press opens (a webhook added or edited, a team added, a removal's question, the relay's
Replace… and Test send to…) is held through that redraw (`data-holds-live`); markup only in
attributes, nothing drawn moves, no deviation. Compared by the templates' diff and
tests/test_notify_v2.py's browser case, not by new shots. Templates sha256 before:
`502c6c326404db0370a92164d4d58014fb773d4b83bd52179389e59f5e86ba11`.
Compared again 2026-12-14 (C3290): the relay's chip ("last sent 18:31 UTC"), a destination's chip ("code sent 18:31", its zone unsaid) and its last delivery ("delivered 18:31") draw their instant through `times`, in the viewer's zone with its UTC on the hover, the board's words otherwise as they were; the chips' words and places are unchanged, no deviation. Compared by the templates' diff and tests/test_notify_v2.py. Templates sha256 before: `fd4e6eff7f7d3323b4985ff7083e152276834e7bdaae44a52658167c7096db16`.
Compared again 2026-12-18 (C3390): `_notify_relay.html` marks the Email relay card `data-live-part` while it is at rest (nothing opened, no result in it), so Cancel's card is the tab's own drawing and the tab's next redraw brings a relay saved elsewhere; an attribute only, nothing drawn moves, every verdict stands, no deviation. Compared by the template's diff and tests/test_notify_relay_live.py in a real browser. Templates sha256 before: `f20f61cf356069a8b8bbf025e1adfdf782961e35d7421eaa304057d98e50c684`.
Compared again 2026-12-20 ((C3768, the same day): each card ends with one quiet line, who last changed its settings and when, each setting's own under it when opened, deviation (log: C3768: a settings card says who last changed it); every other verdict stands)
Compared again 2026-12-24 (C938, words only): a Save that changes nothing says "Nothing changed: each field was as this card drew it, or already held what you typed.", where it said "every field already held what was sent", which was untrue for a field another person moved after the card was drawn: the card sends what it drew (`loaded`, CONCURRENCY_AUDIT R17), so that field is neither saved nor "already held". The same sentence in `_settings_card.html`, `_install_card.html`, `_notify_relay.html` and `_records_db_card.html`; nothing drawn moves and every verdict stands. Compared by the templates' diff and tests/test_stale_settings_form.py, not by new shots. Templates sha256 before: `60f9d7612049e2d368dcd4a41dd4bcea3160447049b803b64beec78df396af49`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `95895ca62dc88c76692438fa0c016b7749a06c4484f4d9c9cbbaaf426f3a5ad1`.
Compared again 2027-01-01 (C2387): the format choice offers the board's four, none drawn as later; the secret field is "Signing secret or routing key", its note saying which format takes which and that Slack- and Teams-compatible take none; the URL's note says PagerDuty's may be left empty; a Slack or Teams webhook's Edit… says it takes no secret where the others draw their own secret's name; the formats note names what each format posts. The formats region moves from **later** to **same**; every other verdict stands, no deviation. Compared by the template's diff and tests/test_notify_v2.py, not by new shots. Templates sha256 before: `117562e8b3040a2a51a23b581a830fa16ee46b9f5cbf0ad9f200b9a4b4f842ec`.
Compared again 2027-01-01 (C2387's fix forward, words only): the secret field's label is drawn with `capital`, which raises only a plain lowercase first word, in place of Jinja's `capitalize`, which lowers the rest (tests/test_reasons_start_a_sentence.py); every verdict stands. Templates sha256 before: `c0a8e9eb24e4b6af651569b755015f8f292c08c80a6d0b0c8e5e6e29a6d4979c`.
Templates sha256: `53f675c74d6cf99d7507bb0358c82b9edeb74a1af1345862d578d07de133f32a`

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_notify_relay.html`, who set the relay's password is now
drawn through the `people` filter, by display name (the name the person set, else the part of
their identity before the "@"), in the same badge; where the board draws an identity the built
screen draws the name, a deviation logged once for every screen (log: Display names: a person
is drawn by display name on every screen). In `_notify.html` and `_notify_relay.html`, each
element that draws a destination address (a team's row, Remove's question, the verification
code's label, the relay test's choice) is marked as a setting's value
(`data-address="destination"`), which draws nothing: a destination is still drawn whole (log:
Board E2a built, 7). No region is added, removed or moved. Every other verdict stands.

**Compared again 2026-11-07 (board H, H10):** a webhook's **Test send** keeps its words and
place; its "How does this work?" (i) now opens the manual's new page on notifications (its
section on destinations) in place of the Settings page's Notifications section, and the button's
`data-op` names that page. Nothing drawn moved: the shot `notifications` taken again at 1440,
1280 and 390 draws every region as before. Templates sha256 before:
`93b7f828057f8c217d4e955526425de4e19b6c3c77a3c8c9cb9970a411b448b8`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is | Notifications, the last of Installation's tabs, after a General tab | Notifications, the last tab; no General tab | **later** (board TZ's General tab, C2314) |
| The subtitle | "These settings apply to every network. Each network's Self-healing tab chooses which team it tells." | the page's own subtitle, with the board's second sentence on this tab | **same** |
| The three cards | Email relay, Webhooks, Teams across | the same three across where they fit, stacked at phone width | **same** |
| The relay's head | "last sent 18:31 UTC" | the same, or "nothing sent yet", "last failed …" or "off: no relay" | **same** |
| The relay's fields | host, port, Security, username, password, From | the same, each with its note, and Mercury's address for links (notify_link_base, so a message's link opens) | **deviation** (log: Board H built: the relay card adds Mercury's address for links) |
| The password | "set 3 Nov by operator@example.com, never shown", Replace… | the same; Replace… opens a password field with Store it and Cancel in the card | **same** |
| Save, Test send to…, How does this work? | the three | the same; Test send to… opens a choice of the teams' addresses, never a typed one, with Send the test | **deviation** (log: Board H built: Test send to… picks one of the teams' addresses) |
| The relay's note | "Uses the relay you choose…" | the same | **same** |
| Add a webhook… | the button | the button, opening team, name, URL, format and signing secret, and Add and send a code: a webhook is verified by a code as an address is | **deviation** (log: Board H built: a webhook is verified by a code before use) |
| A webhook's row | a table: name over its masked URL, format, last, Test send · Edit… · Remove… | each row stacked in the card: name and team, the URL as scheme and host then "/…", format, last delivery with its error, then the three actions | **deviation** (log: Board H built: a webhook's row stacked, its URL drawn as scheme and host) |
| The formats | four named | the four: Generic, signed; Slack-compatible; Teams-compatible; PagerDuty Events v2 (built 2027-01-01, C2387) | **same** |
| The failure note | three tries, then Needs attention; each attempt in History | the same, as the card's note | **same** |
| Teams: Add a team… | the button | the same, opening the name and Add the team | **same** |
| A destination's row | the address, its chip (verified, code sent), Verify with Send again, Remove | the same chips and code field; a verified one has Turn off or Turn on; Remove… asks first, saying the delivery log rows stay | **deviation** (log: Board H built: Turn off or on, and Remove… asking first) |
| Add an address | the field and Add and send a code | the same | **same** |
| Told about | "Default (from its Self-healing tab)" | each network that chose the team, linked to its Self-healing tab | **same** |
| The delivery log | the link | the same, to History filtered to notifications | **same** |
| The bottom note | the builder's note, and the product's two sentences | the product's sentences, with the code's 15 minutes | **same** |

Compared again 2026-12-07 (C2842): `_notify.html`, `_notify_relay.html` draw each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `3545d50537df25e7aab94c846908bc9522ffd4d1fbc090d698b8ebbd3434b5f9`.
