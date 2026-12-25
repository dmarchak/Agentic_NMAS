# Fidelity: a retired device's address (board 12's last card)

A retired device's address as built (`/v2/device/<name>` once the device has left, C185), compared
region by region with its board. Read from shots of the board and the page side by side, in the
same headless Firefox, on the retire tests' world (`tests/test_retire.py`'s `world` and
`tests/test_device_retire_v2.py`'s `page`: r4 and r5 in 'Lab', a real repository, CSV, manifest
and credential store), r5 retired through the real confirm as that file's test does, its address
then opened, and its Onboard it again… pressed (`tests/test_board_shots.py::test_retired_page`).

Boards: `DevRetire.dc.html` (board 12, Retire) on the "NMAS v2 mockups" canvas, page "Device
actions on v2", signed off 2026-10-03 (NSOT_STAGE7_PLAN, the boards 8 to 12 sign-off); its last
card is this page. The board's card, refusal and result are the device page's Retire, compared in
docs/fidelity/device.md. There is no phone board.
Shots: the board at 1440 and 1280 (`retired-board-*`); the page at 1440, 1280 and 390
(`retired-page-*`), and with Onboard it again… opened at 1440 (`retired-again-page-1440`). The
operator's walk W4 (2026-10-17, step 34) captured the retire's result and the retired record of
the device it retired, and the history its link opens (screenshots 52, 53 and 55), read beside
the shots: the same regions, the same words.
Compared 2026-10-18.
Templates compared: templates/v2/retired.html
Compared again 2026-12-03 (C4452 step 3 batch 1, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 1"): "emergency access backup" where the page said "break-glass record". No control or region moves; the row below that quotes the old words reads in the new ones, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `caecb6915a592997c43cd619b6b5e4b44df355506b958eb364ed1c3cc2229561`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `d0ce68ba7e32fbd6c4554f4bda33af0b450495c3d30cd95762605d1905c3e9eb`.
Compared again 2026-12-24 (C1300): words only: "Retired by <person>" says how the person was verified in History's words (`history_sources.actor_words`: nothing more for a verified sign-in, "host login, not verified" and the like otherwise), where it drew the trailer's raw word ("(access)"). No control or region moves; every verdict stands. Compared by the template's diff and tests/test_device_retire_v2.py's press, not by new shots. Templates sha256 before: `cd9b5b36a6f811c239aef368fc044f8d7b01ce923a75432efb11b6e13b10d289`.
Compared again 2026-12-24 (C1299): "Its record" sits in the card head every card uses, at its size (15px, no margin) where the bare heading took the browser's own; the same words, region and position, no control moves. The board's heading is a card head's. Every other verdict stands. Templates sha256 before: `75c88356a9416470773cfc1f10e2ef292dd6b85f28305a85e4f0981a42040a49`.
Compared again 2026-12-25 (C1301): the record's retire commit is a link to its own row in History (`?commit=`), as the board draws it, where it was plain text; the same words in the same place. Brought to the board, no deviation. Compared by the template's diff and tests/test_device_retire_v2.py, not by new shots. Templates sha256 before: `bcaf9bc7d21c80d357597488a82215366a0b4a9c4fbddbc02d6fe0530820e24b`.
Templates sha256: `9be0e239f34ad1c15dfac2e4ab7188911e239210b7e00ce1190ca3ffe67c056b`

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `retired.html`, "Retired by <who>" now draws the person
through the `people` filter, by display name (the name the person set, else the part of their
identity before the "@"), in the same element and position; no region is added, removed or
moved, and no other word changes. Where the board draws an identity the built screen draws the
name, a deviation logged once for every screen (log: Display names: a person is drawn by
display name on every screen). Every other verdict stands.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The address | "The last card is the page at /v2/device/r5 once r5 is retired" | the device's own address draws it, never a bare 404 | **same** |
| Sidebar and breadcrumb | Devices current; "Devices / r5" | the same | **same** |
| Header | "r5" and a chip "Retired 2026-10-03" | "r5" in mono, the (i) beside it (as on every v2 page), a chip "Retired" | **same** |
| Sub-line | none: the date is in the chip | "Retired <when> · network <network> · out of management: nothing in Mercury checks, captures or deploys it" | **deviation** (log: Retired: the date is in the sub-line, with the network and what leaving means) |
| No tabs | none drawn | none: the device is in no inventory | **same** |
| Its record | a labelled row, "ITS RECORD" | the card's heading, "Its record", with blank space above and below it out of proportion to the card (W4's screenshot 52 the same) | **deviation** (log: Retired: the record's heading stands in empty space (a defect, register C650 follow-up)) |
| Who and how verified | "Retired by operator@example.com:" (the board's result says "(verified)") | "Retired by <person> (access):", the Actor-Verified trailer's own word, where the other screens say verified | **deviation** (log: Retired: the record says how the person was verified in the trailer's own word (a defect, register C650 follow-up)) |
| The reason | quoted | quoted | **same** |
| The commit | "Commit 4be1a09" as a link; "its last intent and golden are in history" | the commit's first 12 characters, not a link; "…are in history, the parent of that commit" | **deviation** (log: Retired: the retire commit is not a link (a defect, register C650 follow-up)) |
| Its history | "Its history (the same timeline, filtered to r5)", a link | the same words as a button, opening History filtered to the device (W4's screenshot 55) | **same** |
| Onboard it again… | a link | a button with How does this work?, opening Add device in place with the name filled (board E's card) | **deviation** (log: Board E as built) |
| Not an undo | said on the Retire card's What survives, not on this one | "To manage r5 again is onboarding or adopt, not an undo: its credential survives only in the break-glass record." under the actions | **deviation** (log: Retired: the record says again that onboarding it again is not an undo) |
| Phone width | no phone board | at 390 the record wraps and the two actions stack; nothing past the screen | **same** |
