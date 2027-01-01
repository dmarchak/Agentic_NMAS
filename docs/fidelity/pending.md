# Fidelity: a pending device's page (board E's pending page, board M's progress)

A device onboarded and not yet reached, at its own address (`/v2/device/<name>`), as built,
compared region by region with its boards. Read from shots of the boards and the page side by
side, in the same headless Firefox (`tests/test_board_shots.py::test_pending_page`), fed the rows
the page's own tests build: `tests/test_onboard_v2.py`'s `TestAPendingDevice.PENDING` (bp1,
static) and `tests/test_onboarding_progress.py`'s ZTP row and probe answer. Its states, each
reached in the page as a person reaches it: bp1 by ZTP, fetched and answering; bp1 static,
overdue, its last Verify failed; Verify… pressed (that test file's preview model) and its confirm
pressed (its stepper test's phase-two steps, stopped at the rotation); Abandon… pressed, its dry
run from the real `abandon_onboarding` on `tests/test_onboard_abandon.py`'s repository; the (i)'s
help panel. The fixtures' rows are dated 2026-10-10, so the shots read "8 d ago"; the layout is
what is compared.

Boards: the sign-off names board E's pending page, drawn under the Phase 7 mode while the canvas
was not readable (docs/STANDING_APPROVAL_LOG.md, "Board E as built"). Of the Onboard boards on the
"NMAS v2 mockups" canvas, `OnboardPanel.dc.html` ("A pending device, How onboarding works open")
is the one that draws a pending device's page, and is compared here; `OnboardProgress.dc.html`
draws a list of pending devices ("Devices › Pending onboarding"), a page not built (Pending is
each device's own page: the 2026-10-11 line "board L's tabs"); `OnboardFull.dc.html` and
`OnboardList.dc.html` draw Add device and the discovery list. Board M (`ZtpPlan.dc.html`, canvas
v113, "Board M redrawn on the operator's decision and signed off", 2026-10-11) draws the page's
five steps and Verify's result naming the next step, and is compared too. There is no phone
board.
Shots: OnboardPanel at 1440 and 1280 (`pending-panel-board-*`), ZtpPlan at 1440
(`pending-plan-board-1440`); the page by ZTP at 1440, 1280 and 390 (`pending-ztp-page-*`), with
the help panel at 1440 (`pending-help-page-1440`); static and overdue at 1440 and 390
(`pending-static-page-*`); Verify's preview at 1440 and 390 (`pending-verify-page-*`), its result
and Abandon's dry run at 1440 (`pending-verified-page-1440`, `pending-abandon-page-1440`). The
operator's walk W4 (2026-10-17, steps 40 to 42) captured the page of the device onboarded by ZTP,
its Verify preview and its result (screenshots 60 and 61), read beside the shots: the same
regions.
Compared 2026-10-18.
Templates compared: templates/v2/pending.html, templates/v2/_pending_progress.html, templates/v2/_onboard_pending.html, templates/v2/_pending_gone.html, templates/v2/_console_kick.html, templates/v2/_oob_outcome.html
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; c4948c2c, "Answering" is "Reachable" everywhere): `_pending_progress.html`'s probe notice reads "Reachable: ready to Verify." and "Not reachable yet.", and `_oob_outcome.html`'s chip (drawn here for a console run) "onboarded, reachable" and "copied, not reachable yet", where each said answering; nothing else moved. Shot again from this tree (`pending-ztp` at 1440, 1280 and 390, `pending-static` and `pending-verify` at 1440 and 390, `pending-help`, `pending-verified` and `pending-abandon` at 1440; tests/test_board_shots.py's `test_pending_page`) and read region by region against this record's verdicts: the Where it has got to row's Built moves (the words) and stays a deviation, naming its second log line; every other verdict stands. The OnboardPanel and ZtpPlan boards are the canvas's, not on disk, so they were not re-shot. Logged once (docs/STANDING_APPROVAL_LOG.md, "Reachable, not Answering: the reachability reader's word on every screen"). Templates sha256 before: `e2e67eb94bb1688e97a57cf6b2f8768d2357641e1107076e5723c00f49db70ca`.
Compared again 2026-11-24 (C3969): `_pending_progress.html`'s Next line for a device a
console run onboards quotes that run's own words, "reachable: ready to Verify" (it had said
"answering", words the run never draws); words only, the same cell, no deviation. Compared by
the template's diff and tests/test_onboard_board_m.py, not by new shots. Templates sha256
before: `f88d16a18057d290e31b792551efea2dce67dc7e53b6446b3c366148da832376`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden"; "Start intent from saved config…" where it said "Seed intent…". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `598fd516852b6015429626a1758702432f8616d6104a6ccbc57a464c8de94337`.
Compared again 2026-12-04 (C4452 step 7, the fork only; docs/STANDING_APPROVAL_LOG.md, "Board device-header"): words only: Verify's next step reads "More › Start intent from saved config…" where it read "Actions › …", the device page's menu renamed. No control or region moves. Templates sha256 before: `c5d4205dd42820f628eab565720f5f1993eef4be66ff64ec75c7886543bdfa19`.
Compared again 2026-12-13 (C3082): `_oob_outcome.html`'s two macros draw the out-of-band run's level and chip from the console runs' one home, `console_ztp.run_end`, where each held its own table; every outcome's words and level are the same, so nothing drawn moves (tests/test_oob_onboard_v2.py and tests/test_onboard_pending.py draw them). Compared by the template's diff, not by new shots. Templates sha256 before: `14c31d0c582fb3027207106eabc3d0501a07c1ce08bf7954cb8265eb6a334068`.
Compared again 2026-12-14 (C3290): a refusal ("Not verified: …") is drawn through `times`, so a ZTP device's key-settle wait says when it fetched and when Verify may go ahead by the one clock, in the viewer's zone with its UTC on the hover, where it drew a raw instant and "21:43:13 UTC". Words only; nothing moves; compared by the template's diff and tests/test_onboard_v2.py. Templates sha256 before: `640770bfcdeeb10de896386e0321a8fc76885649904a3e87e4171e74019d1404`.
Compared again 2026-12-17 (C3166): a ZTP device's stage is the onboarding-progress reader's held read, so `_pending_progress.html`'s ZTP line ends with the read's time ("(read <time>)", muted, through `stamp`), and before the reader's first read of the device its badge reads "not read" with why. Words only, in the same element and position; no control or region moves, and every verdict stands. Compared by the template's diff and the page's render (tests/test_onboarding_progress.py, tests/test_onboard_board_m.py), not a new shot. Templates sha256 before: `262816a7c4dc1f7ac68b6ead7e85952cb1088d3a95ce3a8c76e13889c13eb4fe`.
Compared again 2026-12-19 (C2548): while NetBox writes are off for every network, Verify's confirm draws the NetBox page's own box, "turn NetBox writes on with this confirm" (`_permit_writes.html`), above its button; with writes on, as the board has it, nothing is drawn and nothing moves. A deviation, logged in docs/STANDING_APPROVAL_LOG.md; shot in Firefox at 1280 and 390. Templates sha256 before: `d3424d873d877999c33e2b48f682a63f3e142dde12be1d5f978bdc83e64886ba`.
Compared again 2026-12-19 (C1527): Abandon's preview names each step in words ("link subnet", "host key") where it drew the code's own name; a ZTP device's list gains the link subnet's line. Nothing else moved from e08bf8061ef82f99b16b6f0cee9b78521e24c3824f715cd75dab5963eeadb45c.
Compared again 2026-12-24 (C959): a successful Abandon's result draws under its summary what each step did, "What abandon did", one line a step ("intent: done (…)", a shared address's "KEPT … also the address of …"), the run record's own lines, by `_preview_parts.html`'s `result_sent`, the macro Add device's Create draws its list with. No board draws Abandon's result; a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "Pending: Abandon's result says what each step did"). Nothing else moved. Compared by the template's diff and tests/test_onboard_v2.py, not by new shots. Templates sha256 before: `fc129bc85828c12a74683d217985e4642096f5dd54828c902a9e2fb6d7991424`.
Compared again 2026-12-25 (C1195): Abandon's preview, when what it clears includes the staged bootstrap credential, draws one warning notice under its steps, before its confirm: it removes the only copy of the device's first-boot login, which Adopt signs in with if the device booted its bootstrap config, and it offers Get the bootstrap config… (the card's own reveal, its gate and its how) in the notice. The steps and the confirm are as they were; nothing else moves. Deviation logged (docs/STANDING_APPROVAL_LOG.md, "C1195"). Templates sha256 before: `1290899bd42e12dbb5679ab81f72a8904c726eadd29dc59fb279c181f464af42`.
Compared again 2026-12-25 (C1467): the stop notice says when the device asked ("asked at <time>"), or that its read names no time it asked, in place of "was created <time> … if it was booted then", and the stop rule's line says it counts from when the device first asks for its address, never while it has not asked; the notice is drawn from the onboarding-progress reader's judgement, no longer judged by the page from the Create. Deviation (log: C1467: the ZTP stop rule counted from when the device asked); every other verdict stands. Compared by the template's diff and tests/test_onboarding_progress.py, not by new shots. Templates sha256 before: `1f60bacba061fe666117b409d5c93ad59619de948f3fbc7dd205feb897b8b9e6`.
Compared again 2026-12-25 (C1443): the header's age reads "Created <time>", where it said "Onboarded <time>" of a device only created and not yet onboarded; and when Verify promotes the device while its page is open, the progress panel's next read reloads the page into the device's own view (as Retire's does, C1418), where it said "no longer pending" over the pending header. Words in the same element, and a reload; no region or control moves. Deviation (log: C1443: a promoted device's open pending page reloads); every other verdict stands. Compared by the template's diff and tests/test_onboarding_progress.py, not by new shots. Templates sha256 before: `8e29a557899d034dc00ec0888c963da7749707212c9edf40a920fe477490fbdd`.
Compared again 2026-12-26 (C1297): the five lines' facts now say what board M draws, from what the Create recorded: First-boot config "<n> lines, confirmed as <first four>…<last four>" (the fingerprint of what Create's preview showed, which its confirm was bound to, whole on the hover; no secret reaches it), and Confirmed "by <person>". A device created before the record kept them draws no count and says "(by a person not recorded: created before Mercury kept who)". The region's verdict below moves from deviation to same, the words "confirmed as" where the board says "hash" (the fingerprint is the hash the confirm bound). Compared by the template's diff and tests/test_onboard_board_m.py, not by new shots. Templates sha256 before: `561a526fcf95df49909c0b07060ad0f9aabd95f3bb6fde63632e492c9bf3544a`.
Compared again 2026-12-26 (C1275): Verify's and Abandon's results, when every step was done, state their sentence under the summary ("Nothing: every step of phase 2 ran.", "Nothing: every step ran and the name is free."), drawn by the shared `_preview_parts.html`'s result part, where nothing was drawn there. One line in the result notice; no region or control moves. Deviation (log: C1275: a result that left nothing undone says so); every other verdict stands. The record's templates are unchanged (the shared part is not among them).
Compared again 2026-12-31 (C900): "Get the bootstrap config…" (in the actions, and in the first-boot login's notice) carries a "Why" field beside it, filled in as "to load <device>'s first-boot config" and editable, recorded with the reveal; a field the board does not draw (a deviation, logged in STANDING_APPROVAL_LOG.md, "Golden and bootstrap reveals ask a reason"). Every other verdict stands. Compared by the template's diff and tests/test_onboard_v2.py `TestTheBootstrapReveal`. Templates sha256 before: `b8a43992e4800c762665f4d4741f02d5f0d97d20510db9880d66ac3d308c2d1f`.
Compared again 2026-12-31 (C4723): the revealed first-boot config is drawn from `boot_config`, a name only a reveal that succeeded passes, so a refused reveal draws no config block; when one succeeds the block reads as before, and every verdict stands. Compared by the template's diff and tests/test_onboard_v2.py `test_c4723_a_refusal_draws_no_config_of_any_kind`. Templates sha256 before: `0a1d5b67712a680f47daa745674cb11586b11102413e31e4005340252b8c388e`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `df7d4b36d264f1b76084b030a02c18fb91067c189809acee2924eeb9613880d5`.
Compared again 2027-01-01 (C4738, the moved links wrapped): a link moved into a card's head sits in its own `card-head-how` span, and one heading a card's rows or controls (a DHCP section's, an SDN responses card's, the coverage legend's, the NetBox tab's limits line, the re-apply statement, the save result's heading) in a `how-head` span, where the browser reads it as a head's link, not as the control beside it. Nothing moves on the screen. Templates sha256 before: `07dd77edf1fc734e3ad77286a1adf7d88c6e5eaca30e1ef8f04baff5db049a8e`.
Templates sha256: `ce3715f9fcb0591b405bd1b10f0c0c7c4d6ebcb001dc8a13cc050098fc38fb43`

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_pending_progress.html` and `_console_kick.html`, each
place that draws a person (who ran the last Verify or Abandon, who ran the console survey) now
draws them through the `people` filter, by display name (the name the person set, else the
part of their identity before the "@"), in the same element and position; no region is added,
removed or moved, and no other word changes. Where the board draws an identity the built
screen draws the name, a deviation logged once for every screen (log: Display names: a person
is drawn by display name on every screen). Every other verdict stands.
Hash rewritten 2026-10-23 at the Phase B merge: the run page's links name their network as `?list=` (they said `?list_name=`), and the run page's Devices link takes the page's network; no drawn text, region or control moved, every verdict stands.

Compared again 2026-10-24 (C1642, C1643; the overnight run): for a device the one-decision
out-of-band run onboarded (address source `ztp_console`), the Console part no longer offers the
standalone survey or kick-start; it names how the device's newest console run ended, the run
card's own outcome chip (its words moved to `_oob_outcome.html`, which the run card imports
too) and when, with a link to the run's page for its steps and record ("Open its console run's
page", the link `_console_kick.html` already draws), or says that no run is recorded, or that
the runs could not be read. The progress card's Next and Waiting for it say the console run
sets it up ("When its console run (Console, below) says it is answering, Verify"; "its console
run types its first-boot lines on its console, copies its bootstrap config and waits for it to
answer"), the stepper's waiting note the same words (`device_v2.pending_wait`); the identity
step's board-serial note is drawn for a DHCP or ZTP device only. Compared by the template, not
a new shot: words in two existing regions, Facts and Where it has got to, and the Console
row's state for such a device; no region added or moved. Tests: tests/test_console_ztp_v2.py
`TestAnOutOfBandDeviceHasNoStandaloneConsole`, tests/test_onboard_board_m.py. The Console row's
verdict stands, its log line extended (Pending: the Onboarding card's Console part, compared
with its boards).

Compared again 2026-10-23 (board C of `docs/boards/oob-onboarding.html`): the console offer
(`_console_kick.html`) gains one link under its button, "Open its newest console run's page"
(the run's own page, a read). Compared by the template, not a new shot; the Console row's
verdict stands.

Compared again 2026-10-22 (C1575, board F of `docs/boards/console-ztp.html`): the Onboarding
card at rest gains a Console part under its three actions, out-of-band ZTP's way back once Add
device's card is closed. A device whose console survey is recorded is offered the console card
(`templates/v2/_console_kick.html`, the macro Create's result in Add device draws too): "Kick-start
<device> through the console…" when the survey found it factory-blank, "Survey <device>'s console
again…" when not; with no survey recorded and a NetBox record from its onboarding, the part is
asked for as the page draws (`_console_offer.html` with `pending=1`): "Survey <device>'s
console…" when NetBox shows a console path, nothing when it shows none, an unreadable NetBox
said. The card opens in the part's place, as boards C to E draw it. OnboardPanel and board M
draw no console, so it is a deviation (below). Compared by the template beside board F, and by
tests/test_console_ztp_v2.py's `TestThePendingPage` and the interface walk's pending page
(tests/interface_pages.py, `PENDING`), not a new shot: one part added under the actions; every
other region unchanged, and `_console_kick.html` joins the templates compared.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar and breadcrumb | Devices current; "Devices / sw-branch7" | the same | **same** |
| Header | the name in mono and a chip "Pending onboarding" | the same, the (i) beside the name, the chip naming the state: "Pending onboarding: pending", "…: overdue" (amber), "…: stale" | **deviation** (log: Pending: the header's chip names the onboarding's state) |
| Sub-line | "Onboarded 25 min ago · not reached yet, so it is in no inventory and nothing polls, backs up or checks it" | the same, with the network named | **same** |
| The facts | Address ("awaiting DHCP (Kea reservation → …)"), Address source with the MAC, Next | the same three, and the ZTP stage with its words, the last Verify or Abandon from its record, and a notice when overdue, stale or the staged credential cannot be found (today's banner's facts) | **deviation** (log: Pending: the facts carry the ZTP stage, the last Verify or Abandon, and the overdue notice) |
| The actions' place | inside the facts card, under Next: Verify…, How does this work?, Bootstrap config, Abandon…, What does abandon remove? | their own card, "Onboarding", under the progress: Verify…, Get the bootstrap config…, Abandon…, each busy on itself with its (i); each opens in place of the three | **deviation** (log: Board E as built) |
| Get the bootstrap config… | "Bootstrap config" (board M: "Get the bootstrap config… (a recorded reveal)") | a reveal in place, to a person and recorded; not shot (it draws the one-time credential), compared by the template and W4's step 10 | **deviation** (log: The bootstrap config on v2: drawn in place, or downloaded as a file) |
| How onboarding works | the panel open beside the page: the diagram, phase one done, phase two's nine steps | the (i) opens the help panel at the manual's onboarding page: the same diagram and phase two | **same** |
| Where it has got to | board M: "Where r8 has got to", five steps (Identity, First-boot config, Confirmed, Waiting for it, Arrival) | "<device> onboarding progress" with its ZTP, DHCP or static badge; the probe's answer ("Reachable: ready to Verify", "Not reachable yet", "Not probed yet"; each said answering until c4948c2c); the five steps on the one stepper; the stop rule for ZTP; the five lines | **deviation** (log: C1193: board M's pending page, its progress card), and for the words, "Reachable, not Answering: the reachability reader's word on every screen" |
| The five lines' facts | First-boot config "23 lines, … hash 7f3a…5d18"; Confirmed "by operator@example.com" | First-boot config in words, then its line count and the fingerprint its Create confirmed ("23 lines, confirmed as 7f3a…5d18"); Confirmed "by <person>" with its time and what was reserved (C1297, 2026-12-26; was: no line count or hash, naming nobody) | **same** (was a deviation, log: Pending: the five steps name neither the first-boot config's lines and hash nor who confirmed it; closed by C1297) |
| Waiting for it's time | "now", the lease and fetch times | the stepper's live clock in seconds since Create: "723110 s" for a device eight days pending | **deviation** (log: Pending: Waiting for it counts in seconds however long the wait (a defect, register C650 follow-up)) |
| Waiting's sub-states | each from Kea and the responder: reservation missing, reserved no lease, asked not served, leased not fetched, fetched not reached | the stage badge and its words in the facts and on the Waiting line | **same** |
| Verify's preview | not drawn on OnboardPanel (the sign-off: preview, confirm by fingerprint, in place) | in place of the actions: the summary, What will be sent, the operands, the checks now and at confirm, Verify <device> with its (i) and the confirm's statement; Cancel | **same** |
| Verify's result | board M: "Verified …", then "Next, its intent." with Deploy its intent…, or where to write it | phase two's nine steps on the one stepper (the failed one red, the rest not reached), the outcome notice, Open <device>'s page; the next step for a first-boot intent is Actions › Seed intent… (compared by the template and `tests/test_onboard_v2.py`) | **deviation** (log: C1188: Verify's result on the pending page, a first-boot intent) |
| Console (C1575) | not drawn: OnboardPanel and board M have no console; board F of `docs/boards/console-ztp.html` draws it | under the three actions at rest: the recorded survey's offer (the kick-start when it found the device blank, the survey again when not), or, with none, NetBox's console path asked for as the page draws (the survey offered, nothing when no path); the card opens in its place; for a device the one-decision out-of-band run onboarded, neither, but how its newest console run ended and a link to its page (C1642, 2026-10-24) | **deviation** (log: Pending: the Onboarding card's Console part, compared with its boards) |
| Abandon… | "What does abandon remove?" beside it | the dry run in place: each step "will run" or "would fail", Abandon <device> (danger) bound to it, its (i) and the confirm's statement | **same** |
| No longer pending | not drawn | the progress card, re-read on `pending`, says "<device> is no longer pending" with a link to its page (compared by the template and `tests/test_onboarding_progress.py`) | **deviation** (log: C1193: board M's pending page, its progress card) |
| Phone width | no phone board | at 390 the facts wrap, the stepper turns to a list, the actions wrap; nothing past the screen | **same** |
