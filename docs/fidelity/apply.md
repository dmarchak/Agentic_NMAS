# Fidelity: the batch Apply (Devices › Plan a deploy)

The batch Apply's page as built (`/v2/devices/deploy`, the `intent` scope: the preview with its
rollout order and each device's program, the confirm, the job card that follows the batch, its
result), compared region by region with its boards (C650's step), from the operator's walk W1
(2026-10-16, steps 16 to 18: Plan a deploy for s1 and s2 from Devices, the order changed with
Later, the batch run and its result). W1's records left this page out (devices.md names it "its
own record"); it is recorded here from that sitting. The same template draws the monitoring
profile's apply from Monitoring › Coverage, which no walk ran; its regions are this page's. No
shot test exists for this page (tests/test_board_shots.py has none; the stepper's own shot is
`test_stepper`, docs/fidelity/stepper.md), so the page as built is the operator's W1 captures:
16 (the plan, before the confirm), 17 (after Later: s2 first), 18 and 19 (the batch running, s2
then s1) and 20 (done).

Boards: `BatchDeploy.dc.html` (board B, "Deploy 500 devices: the order, the programs grouped,
the job, the result", on "NMAS v2 mockups", page "7.4 Fleet", signed off 2026-10-04, built as
this page by the 2026-10-10 line "Batch deploy (board B, signed off 2026-10-04)"), and
`Stepper.dc.html` (the stepper mockup, "Applying to 3 devices… in the order you set", signed
off 2026-10-02, this page's own sign-off). The stepper inside the job card is THE stepper,
compared in docs/fidelity/stepper.md. Not compared: `BatchExpected.dc.html` (C506 phase 4's
Expected effects for the batch preview), marked FOR SIGN-OFF on the canvas with no sign-off in
docs/STANDING_APPROVAL_LOG.md.
Shots: the operator's captures above; the boards `BatchDeploy` and `Stepper` at 1440, rendered
in the same headless Firefox (no shot test to run them).
Compared 2026-10-17.
Compared again 2026-10-18 (C1270): in the result's per-device evidence, under the verify line,
one paragraph per line of what verify read (`t.verify_words`): its scope and why, how many new
lines it looked for and read back, each line not read back (in the refused style) and each it
did not look for with why; drawn only when the receipt recorded them, so a result without them
is drawn as before. No board draws these lines (today's renderer did, which P7-27 removes); the
deviation is a line in STANDING_APPROVAL_LOG.md. Every other region unchanged: one line added
to `_apply_job.html`, read from the diff.
Compared again 2026-10-21 (C1499, the overnight run): a finished batch's card draws, under its
stepper, a "Retry <device>" link for each device the batch did not deploy, opening a new preview
of that device alone on the batch's scope. Board B draws the same control on its result ("Retry
the 1 rolled back"); the built one covers every device not deployed, not only a rolled-back one,
so it is a deviation (below). Every other region unchanged: one paragraph added to
`_apply_job.html` and the `how` macro imported, read from the diff and drawn by
`tests/test_profile_apply_v2.py`'s retry test, not a new shot.
Compared again 2026-10-22 (C1541): the result's per-device verify line is the receipt's own
decision, `checks.ok`, through `preview_confirm.verify_verdict` (the `verify_verdict` filter):
"Verify passed" only when it is true, else "Verify did NOT pass" in the refused style with each
cause beneath it, masked, the read-back's misses among them ("3 sent line(s) did not read back:
…") where no issue already says them. It read `c.ok` before, and listed issues, unmet protocols
and unreadable reads, never a read-back miss outside Coverage's combined deploy. The same
region, the same words when verify passed; the stepper's Verify step drawn partial when verify
did not pass is data (`run_stepper.finished`'s `partial_at`), not this template. Every other
region unchanged: the verify line and its causes' loop in `_apply_job.html`, read from the diff
and drawn by `tests/test_verify_verdict_follows_receipt.py`, not a new shot.
Compared again 2026-10-27 (C1909, the paired deploy; board F7-Q's footer "Then Deploy opens the
plan for r3 and r4, both ticked: one preview, one confirm by hash", this page being that plan).
Opened with a link (`pair`), the preview draws, under its headline, the link as one change: what
verify reads across it and that either end failing rolls both back, or, when the plan is not
exactly the link's two ends or either end cannot be deployed, why it is not offered (no confirm
then, never a batch of the two one by one). Neither device is offered Leave out. The confirm
is the same button with the same label, posting the same body with the link to
`/v2/monitoring/apply/confirm-pair`. The job card's result says, under its headline, the link's
verify and which ends were rolled back with their far end; each device's evidence says its end
of the link; and a failed pair offers **Plan both ends again** in place of a Retry per device.
Board B draws no pair. Compared by the templates and the pages the tests draw
(tests/test_ai_intent_change.py's paired plan and confirm, tests/test_paired_deploy.py's job
card), not a new shot. Two rows added; every other region unchanged, a pair's page aside.
Compared again 2026-10-27 (C1964 and C1965, the operator's order before the paired deploy
deploys). A pair's rollout order is Mercury's, from its management path to each end: under
"Rollout order" the plan says "One device at a time, in this order: r4 first: Mercury reaches
r4 through r3 GigabitEthernet4, the link being changed" (or why neither end is reached through
the other), in place of the paragraph that invites a drag, and draws no grip, Earlier or Later
on either row; the rows and the confirm's order are Mercury's. A pair Mercury cannot order
(its management path unknown, or the link the only path to an end and a change that can take
it down) is "Not offered: …" naming the path, with no confirm. The pair's notice says the
programs go "in the order below, which Mercury chose from its management path to each", and
that while only the first has its change, the link's own line protocol and adjacency there
are left to the link's verify. In the result, the first end's evidence carries one more
verify line, "The link to r4: judged after both ends (seen here between the two applies: …)",
through the C1270 lines' own loop (data, not this template). Board B draws no pair. Compared
by the templates and the pages the tests draw (tests/test_ai_intent_change.py's paired plan,
its order and its moved-order confirm), not a new shot. One row added; every other region
unchanged, a pair's page aside.
Templates sha256 before: `eac007dc8d20d89e3a3d00d13e3cf8bc0703950f2c379f11a03a2bf5c4c2875d`.
Templates compared: templates/v2/apply.html, templates/v2/_apply_preview.html, templates/v2/_apply_job.html
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`9acae678008c5400c25916090c63daf5b3dd11d63300a2e768c0b106ff59fd1e`.
Compared again 2026-11-27 (Stage 5 step 6, the survey's Deploy and Apply lines): with no device chosen, the preview's empty state ("No device was chosen. Tick devices on Devices and preview from there.") is the page's sentence under its title, no box, in the sentence's weight; with a device chosen the preview is boxed as before. Shot at 1366 in the survey's world. Templates sha256 before:
`6a7f775971c52fb2646c35035b6798c5c5aaacba02b27e081b2971e5cfcbd039`.
Compared again 2026-12-03 (C4452 step 3 batch 1, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 1"): the preview's merge-only sentence names "Remove lines" where it named Mode B. No control or region moves; the row below that quotes Mode B reads in the new words, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `527d1495f2e39e152e9fa20b2d07ea6950e5890ef97666631d5549bf9b54ae93`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `9a8f98694bad53a92b0926bce8fa948864ae6a1476ffc2bfa8e0f95f3fbac1f8`.
Compared again 2026-12-03 (C4452 step 4 part 3, the fork `ux/redesign` only): each device's "Gates and operands" fold is summarised by its gates' count, the one Details summary (`details_summary`: "3 checks passed · what it acts on", "1 check failed" in the danger colour), and arrives open while a gate fails; its gates and operands inside are unchanged. A deviation logged (docs/STANDING_APPROVAL_LOG.md, "The fork's Details, step 4 part 2"). Compared by the templates' diff, not by new shots. Templates sha256 before: `4f0829a6a05381463c2458e8d4c793ffd41898d9f4dcdc394e81ae0481fbf146`.
Compared again 2026-12-14 (C3290): the job card's Arrival section draws the watch's start and deadline, and each arrival's time, through the one clock (the viewer's zone, the date and seconds, UTC on hover), where it said "HH:MM:SS UTC". The section's place and wording are unchanged; every verdict stands. Compared by the template's diff and the card tests/test_arrival_watch.py draws, not a new shot. Templates sha256 before: `2d5717b8a49a2ff65a1cda27414d8764422cd51bfdcf72948cb1a3f9bf1367e1`.
Compared again 2026-12-21 (C3166, no page load waits on a computation): with devices chosen, `apply.html` draws its preview region as a starting slot (`_apply_starting.html`: "Planning <n> devices in the order chosen: each one's program from what is committed for it…", busy), which asks the preview once the page has drawn, so the page itself plans nothing; the preview it draws (`_apply_preview.html`) is unchanged, and so is the page with nothing chosen. No board draws a starting state; it follows the device page's starting slots. Nothing else moved.
Compared again 2026-12-24 (C1130): `_apply_job.html`'s notice for a batch with no record says the receipts are "on each device's Activity tab", the tab that draws them, where it named "each device's Changes", a tab no page has had since 7.8 (P7-22). Words only, inside the same notice; no deviation. Compared by the template's diff and tests/test_profile_apply_v2.py, not by new shots. Templates sha256 before: `faff1e854c445f2871c7b72f1f1fa4e0d7ff9950b7f553df13f7bbf796519691`.
Compared again 2026-12-24 (C861): the finished batch's last line names Coverage as where the new saved configs show ("Coverage redraws from the new saved configs", Coverage the link), where "Back to Coverage" named it as the way back to a page the batch may not have been planned from (Devices, an intent change, a device's card, IP SLA). The same link, target and place; words only, no deviation. Compared by the template's diff and tests/test_deploy_receipts.py, not by new shots. Templates sha256 before: `63f4983354284cf86f668d3dd5209d22b10e22d85596254d80ea39da78c0d516`.
Compared again 2026-12-24 (C2719): each program line inside a section is drawn with the guide the deploy card draws (`program_lines`, C2700: a `│` per level, generated content before the line's own leading spaces, never its text), in the batch Apply's and the combined deploy's previews (`apply-program`, no line mark) and in Restore's program; a flat program draws as before. Nothing else moves; no deviation. Compared by the template's diff and tests/test_unmodelled_children_depth.py, not by new shots. Templates sha256 before: `364329c530c74e146921fb191eb3c93cf20e7a6161789c209966339daf3524f1`.
Compared again 2026-12-25 (C1283, words only): each device's "what was sent and what was checked" names the program's hash after whether it matches the confirmed one ("(program <first 12>)", the whole on hover), draws the receipt's lesser verify lines (protocols checked because intent declares them, BGP's hold-time and OSPF's dead-interval watches, route counts not compared, each line still converging, and the receipt's notes on what verify could check), and, when verify did not pass and no rollback ran, "Nothing was rolled back: what was sent stays on <device>."; the board's result drew none of them, and today's renderer drew each. The Result region keeps its verdict, a deviation; these lines are a further logged one (log: Batch deploy › the result's lesser lines: C1283). Compared by the template's diff and tests/test_deploy_receipts.py, not by new shots. Templates sha256 before: `b9bbebd2d0c288e58ec33bfa9d82dfc57e997f7ab99337d11e96499bfacabfcf`.
Compared again 2026-12-26 (C1385, words only): each device's "what was sent and what was checked" says, when the capture guard accepted new hardware (C1383), which interface it accepted and its lines, masked, after verify's lines ("The capture guard accepted GigabitEthernet4 as new hardware …"); the board's result drew no such line, and a device with nothing accepted draws nothing new. A further logged deviation (log: Batch deploy › the result's new-hardware line: C1385). Compared by the template's diff and tests/test_new_hardware_capture_guard.py, not by new shots. Templates sha256 before: `2d626be93629c43df8317e8a95b7364b2c4aa75b545581ab78c398823ed01661`.
Compared again 2026-12-31 (C901, the operator's walk W1): the batch's confirm counts in words, "Apply to 2 devices in this order" and "1 device", never "device(s)"; the words only, nothing placed moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `0f99911a0ca550425a11041d3c553f6f6ee84e3ac6c3b55b16aedae404261f96`.
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `d8060b825caf281a1ddb8d06cea5aca77e3c8730e04b324ebc4db482846ef31f`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `353c0e735caa8827a3fc09995dea7e640768208f2dcdc5f1064f261d8a8b8791`.
Templates sha256: `e2a2f858f21d71587f32cfbd89e9880b8c270171d3e0ea7f0ac4930d4c370aee`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Devices current | the same (capture 16) | **same** |
| Crumbs | Devices › Deploy 500 devices | Devices / Plan a deploy (capture 16) | **same** |
| Page head | "Deploy committed intent to 500 devices" with How does this work? | "Deploy committed intent" with its (i), and the sub-line "To the devices ticked on Devices, one at a time in the order below…" (capture 16); the count is in the headline below, not the title | **same** |
| Summary | four count tiles: a program to send, at intent, wait on a reason, not answering: left out | one headline sentence, "Deploy to the devices you tick, merge-only: 2 of 2 can be deployed now, and for each, exactly the program shown is sent, in order." (capture 16) | **deviation** (log: Batch deploy: the summary is a sentence, not count tiles) |
| The running note before a confirm | not drawn | "The batch is running in the order you confirmed…" drawn before anything was confirmed (capture 16; C883, fixed 2026-10-16 after the sitting) | **same** |
| The order | a rule, not rows: canaries, then by site, then by role within a site, each with Change… or Reorder…; "See all 486 in order" | one row per device with its state ("can be applied"), Earlier, Later and Leave out (capture 16; a drag grip since C905), and the note on why the first devices matter | **deviation** (log: Batch deploy: the order is a row per device, not a rule (a defect, register C650 follow-up)) |
| The programs | grouped by what they send ("Group A · 412 devices · 2 lines"), each group collapsed, a device on expand | one section per device, "1. s1 can be applied", "The program: exactly these 3 line(s), in order", its lines, "Where the added lines come from" and Gates and operands collapsed (capture 16): two identical programs drawn twice | **deviation** (log: Batch deploy: each device's program drawn in full, not grouped (a defect, register C650 follow-up)) |
| A device waiting on a reason | its group first, "One reason for the three (or open each to give its own)" | a superseded line ticked for removal asks "Why (your stated reason…)" on its device's section (compared by the template; W1's devices had none) | **same** |
| What will not happen | not drawn | "Nothing is held back from a device that can receive it." and the merge-only sentence naming Mode B (capture 16; "Mode B" in a sentence a person reads is C901) | **same** |
| The confirm | "Bound to these programs, reasons and this order (plan <hash>)…", Deploy to 486 devices, in this order | "You are confirming as <you>.", Deploy to 2 device(s) in this order with How does this work? (capture 16); the plan's hash and what happens if it moves are not said beside it | **deviation** (log: Batch deploy: the confirm does not say what it is bound to) |
| The job (Stepper board) | "Applying to 3 devices", "Started 14:02 by you", running · 1 of 3 done; each device a row, done with its summary and Receipt, running with the stepper and what it waits on, waiting "next after s5" | "Applying, one device at a time", the bar, "0 done · 1 running · 1 waiting its turn · 0 failed", each device the one stepper with its steps' times, waiting "its turn: one device at a time, in the rollout order", the Commit as its own last row, "Started 4.0 s ago. This page follows it; it keeps running if you leave." with Check now (captures 18 and 19) | **same** |
| The job at fleet scale (board B) | count tiles, Find a device and Every outcome, the devices grouped by outcome and collapsed (running open, rolled back with Retry and Revert, done and waiting folded) | every device a row drawn open, with no search, no outcome filter and no grouping (captures 18 to 20) | **deviation** (log: Batch deploy: the job draws every device open, with no search or outcome groups (a defect, register C650 follow-up)) |
| The result | "486 devices: 485 deployed and verified, 1 rolled back", partial, one golden commit linked, a receipt per device, Retry the 1 rolled back, Open in History | badged Done, "2 of 2 device(s) deployed. 2 device(s) accounted for: every device in the batch appears here."; each device "what was sent and what was checked" open; the golden commit as text, not a link; no Open in History (capture 20) | **deviation** (log: Batch deploy: the result's commit is text and it has no link to History) |
| The result's words | not drawn | "No baseline tag: 7 device(s) not targeted: ['r1', 'r2', …]", a raw list, and "the follow-up window … is a job behind 7.1 (register C60), not built yet", an internal note (capture 20; C901) | **deviation** (log: Batch deploy: the result prints a raw list and an internal note (C901)) |
| Retry (C1499) | "Retry the 1 rolled back" on the result | "Retry <device>" under the stepper for each device the batch did not deploy (failed, refused, rolled back), each a new preview of that device alone on the batch's scope, with How does this work?; none while it runs | **deviation** (log: Batch deploy: Retry for every device the batch did not deploy) |
| The paired deploy's plan (C1909) | not drawn (board B has no pair; board F7-Q: "Then Deploy opens the plan for r3 and r4, both ticked: one preview, one confirm by hash") | under the headline, "Both ends of the link s1 GigabitEthernet0/3 ↔ s2 GigabitEthernet0/3, as one change." with each device's program sent one after the other, the second only when the first deployed, what verify reads across the link, and that either end failing rolls both back; or "Not offered: …" naming why, with no confirm; no Leave out; the confirm's button and label unchanged, posting to the pair's own confirm | **deviation** (log: Batch deploy: the paired deploy's plan (C1909)) |
| The paired deploy's order (C1965) and the first end's transient (C1964) | board B: "One device at a time, in this order", each row with its grip, Earlier and Later; no pair | a pair's order stated with its reason under Rollout order ("r4 first: Mercury reaches r4 through r3 GigabitEthernet4, the link being changed"), no grip, Earlier or Later; "Not offered: …" naming the path when Mercury cannot order it; the notice says the order is Mercury's and that the link's own line protocol and adjacency on the first end are left to the link's verify; the first end's evidence "The link to r4: judged after both ends" | **deviation** (log: Batch deploy: the paired deploy's order is Mercury's, stated with its path (C1964, C1965)) |
| The paired deploy's result (C1909) | not drawn | "Both ends of the link …: the link verified" (or its verify failed, unread or not judged, never green), "rolled back with its far end: s1 and s2"; each device's evidence "End 1 of the link …" with why it was rolled back; a failed pair offers Plan both ends again (its (i)), never Retry <device> | **deviation** (log: Batch deploy: the paired deploy's result and Plan both ends again (C1909)) |
| The way back | Open in History | "Back to Coverage: it redraws from the new goldens." after a deploy from Devices (capture 20; C861) | **deviation** (log: Batch deploy: the result ends Back to Coverage after a Devices deploy (C861)) |
