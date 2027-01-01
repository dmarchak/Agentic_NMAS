# Fidelity: the one-decision out-of-band onboarding's card and a console run's page

The ONE review card (board B), the running card and the result (board C), and a console run's
own page (board C), as built, compared region by region with the boards of
`docs/boards/oob-onboarding.html`, drawn and counted as signed off by the agent under the
Phase 7 mode (2026-10-23, docs/STANDING_APPROVAL_LOG.md). Compared by the templates against the
boards and by tests/test_oob_onboard_v2.py (the review, the confirm's stepper, the result and
the page, each drawn on the fake console's run), not from shots: no shot test is written for
this page yet (its first real run on the lab is its walk). There is no phone board; the card is
the console card's layout (`op-card`, `op-part`), which reflows at phone width.
Compared 2026-10-23.
Templates compared: templates/v2/oob_run.html, templates/v2/_oob_onboard.html, templates/v2/_oob_outcome.html
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; c4948c2c, "Answering" is "Reachable" everywhere): `_oob_outcome.html`'s chip reads "onboarded, reachable: ready to Verify" and "copied, not reachable yet", and `_oob_onboard.html`'s result row is Reachable, where each said answering; nothing else moved. First shot of this page (the debt pass's `debt-oob-run` at 1280 and 390, the page after tests/test_oob_onboard_v2.py's fake console ran its confirm, beside docs/boards/oob-onboarding.html shot whole at 1280 and 390) and read region by region: the Result row moves to a deviation for the word (the board's chip says answering); every other verdict stands, the card's layout as artboard C draws it. Logged once (docs/STANDING_APPROVAL_LOG.md, "Reachable, not Answering: the reachability reader's word on every screen"). Templates sha256 before: `320303e57c6d647fb76e5d6eff4037102658d06b6a890a2cb565ee6f78f88acd`.
Compared again 2026-11-26 (Stage 5 step 6): with no device named, the title is "Console run" in the page's type (no badge), where it was "No device named" in code type, and the card says "No device was named, so there is no console run to show.", where it read "no device has no console run in no network". A named device's page is unchanged. One deviation logged (Stage 5 step 6: two refusals read as sentences). Templates sha256 before:
`eefe3bba1db53bef333a34f8cb367ba58f148dad36140e2e65e97c625dbfbf39`.
Compared again 2026-12-03 (C4452 step 4 part 2, the fork `ux/redesign` only): the review's "Checks (N refused)" part is drawn as Details (`op_details_rows`), open on arrival with the count in its summary ("2 checks failed"), the count no longer in a heading; the refusals and the Console servers link inside are unchanged. A deviation logged (docs/STANDING_APPROVAL_LOG.md, "The fork's Details, step 4 part 2"). Compared by the templates' diff, not by new shots. Templates sha256 before: `c7e6e916d80e32b7c2c95dde63d668690b2c69cb19c34e7a2a7112760ce32949`.
Compared again 2026-12-13 (C3082): `_oob_outcome.html`'s two macros draw the run's level and chip from the console runs' one home, `console_ztp.run_end`, where each held its own table; every outcome's words and level are the same, so the result chip does not move. The page draws the run its address names (`run`, a finished run's row under In progress) before the device's newest, in the same card; no region moves. Compared by the template's diff, not by new shots. Templates sha256 before: `6c434228cfa04c73a6cb78357498af72f2feb61e9ccc0872ac9908f8dc06a44b`.
Compared again 2026-12-16 (C1639, words only): in `_oob_onboard.html`, the review's Address part draws the default route the pending intent carries beside the default gateway ("…, and a default route to it: ip route 0.0.0.0 0.0.0.0 <gateway>", in the same row and its monospace), and the result's Address row ends "and a default route to it"; no region moves and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `0e6055580a1b0fb54857ab846a288f10ee4c45f1822a3b48bde2c272b0f4d544`.
Compared again 2026-12-19 (The review gains Plan its address (C1634), under the refusals, only when the Planned record has no address in NetBox: what is offered and why, two fields, Plan this address…, the NetBox job's card in place, and Review again, in the card's own op-part. Compared by the template's diff and tests/test_plan_an_address.py, not from new shots. One deviation logged (The out-of-band review: Plan its address); no other region moves.)
Compared again 2026-12-20 (C3163: the run's steps stand under five stages, Checked, Console, Typing, Copying and Done, each with Steps behind it, the component heal runs and device jobs already use; the running stage says the step and what it waits on. The leaving box, the chip and the result card do not move. Shot running at 1280 and at 500 and looked at: the marks, the stage words and the times line up, and nothing overflows.)
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work (tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `f6931309ab6faf753616f28083c46c083f50829391ca9d290b36a5dc6bd740a1`.
Compared again 2027-01-01 (C4738, a list entry keeps its section): a card's one link may name a page's section (`page#section`), and the list panel opens that section. AI spend's card keeps its one link in its header, naming the getting-started page's AI spend section and the background AI page; the out-of-band onboarding card keeps its header link, naming its section of the onboarding page and the NetBox import page; the links beside each control go. The Fixes card draws the link macro, which now reads a section from its first entry, and draws no differently. No region moves further. Templates sha256 before: `a8015ef6e99671f692ebe662f20f7d3bfe379819feed3f076b49a41080d45858`.
Templates sha256: `885aa184ed61db27d89c90c8ec9a50f1f7c1dd384adbed5626aef8225eb3f5f6`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_oob_onboard.html`, the host key's "kept" day is `_macros.clock`'s, the viewer's own day ("Nov 12 2026"), the UTC instant on hover, in the same element and position; nothing else moves. Compared by the template's diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `7557a81ff036dc5adb407876163760a7a5747956c8f6a13e6fdb1e66c7c30670`.

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_oob_onboard.html`, each place that draws a person (the
run's "By <who> (verified: …)") now draws them through the `people` filter, by display name
(the name the person set, else the part of their identity before the "@"), in the same element
and position; no region is added, removed or moved, and no other word changes. Where the board
draws an identity the built screen draws the name, a deviation logged once for every screen
(log: Display names: a person is drawn by display name on every screen). Every other verdict
stands.
Hash rewritten 2026-10-24 (C1642, the overnight run): the result chip's words and level moved,
unchanged, from `_oob_onboard.html` into `_oob_outcome.html` (now compared here too), so a
pending device's page draws the same words; no drawn text, region or control moved, every
verdict stands.
Hash rewritten 2026-10-23 at the Phase B merge: the run page's links name their network as `?list=` (they said `?list_name=`), and the run page's Devices link takes the page's network; no drawn text, region or control moved, every verdict stands.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Review: the head (B) | "Out-of-band onboarding of edge1" and a chip "ready to confirm", How does this work? | the same; "refused" in red when a check fails | **same** |
| Review: the checks (B's note) | refused, the card leads with its checks, each named with both values, and draws no confirm | the same: each check by its part (the Planned record, the planned address, the relay, the uplink, the console path, the port's record, Create's plan, the role) | **same** |
| Review: the asked uplink (B's note) | "Uplink: the port on edge1 that reaches the relay (relay1 GigabitEthernet3)" with Review again | the same, with NetBox's reason above it | **same** |
| Review: Device (B) | the device, Planned in NetBox with its id kept in the plan and the manifest; role and platform; the profile and its whole sha256 | the same | **same** |
| Review: Console (B) | the path, how it is reached, the host key's type and whole fingerprint and when it was kept | the same; "none held: the first contact keeps the key …" when none is, and "this driver speaks no SSH" for a raw console | **same** |
| Review: Address (static) (B) | each value with where it came from under it; the MAC read from the device; where the bootstrap is copied from | the same, the responder's gate in words under the server | **same** |
| Review: Creates, in order (B) | four lines, the last "no Kea subnet, reservation or MAC rule; nothing in NetBox until Verify" | the same, and Create's plan's fingerprint under them | **same** |
| Review: the console program (B) | every line filled: the wake, the preludes by state, the reads, the blank check again, the lines, the read-backs, the copy | the same, one line each in send order; a line not read back (`vlan 1`) said under it | **same** |
| Review: stops and will not (B) | the stop rules on one line; four things it will not do | a list each | **same** |
| Review: the one button (B) | Reason, "Onboard edge1 through its console", Change the fields, the binding said | the same; How does this work? beside the button | **same** |
| Running: THE stepper (C) | Preview and Confirm done, each step with its time, Answering's "waiting for edge1's SSH key to settle, until 14:32:07 UTC" | the one stepper (`run_stepper`): since C3163 the twelve steps stand under five stages (Checked, Console, Typing, Copying, Done), the running stage saying its step and what it waits on, every step behind that stage's Steps | **deviation** (log: which runs are drawn as stages, and their names) |
| Running: leaving (C, C1595) | "Safe to leave this page: the run continues." prominent, with "Open edge1's page – the run continues" (or this run's page before Create) | the same | **same** |
| Result (C) | the chip ("onboarded, answering: ready to Verify"), what happened, the MAC, the copy's answer, "Open edge1's page to Verify" | the same, with the bytes written, what was sent and the transcript behind disclosures, and the record's line (who, how verified, the reason, when, the run); since c4948c2c the chip reads "onboarded, reachable: ready to Verify" and the probe's row is Reachable | **deviation** (log: Reachable, not Answering: the reachability reader's word on every screen) |
| The page (C) | "Devices / edge1", "edge1" and a chip "console run", the card under it | the same, a sub-line saying the page can close; a survey's or kick-start's run draws its own card here; a device with none says so with Open Devices | **same** |
