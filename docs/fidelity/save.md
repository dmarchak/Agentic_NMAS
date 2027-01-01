# Fidelity: Devices › Save (7.4's board C)

Devices › Save as built, compared region by region with its approved board. Read from shots of the
board and the page side by side, in the same headless Firefox, on Save's own lab
(`tests/test_save_v2.py`'s `lab`: r2's real capture as its committed golden, r3 answering and not
in the manifest, r4 not answering at the last reachability read, s9 with no driver; the hourly
startup check read r2's accounts not in startup and r3's in it)
(`tests/test_board_shots.py::test_save_page`). Three states, each reached in the page as a person
reaches it: the plan for all four; the result of r2 and r3 confirmed (r2's running moved by the
suite's `_broken`, so its golden is recorded; r3 refused by the manifest, a partial); the whole
network (r2 alone) confirmed, its baseline decided. The run between is the one stepper's, shot by
`test_stepper` and compared in docs/fidelity/stepper.md.

Boards: `SaveAll.dc.html` (board C, drawn at 1080 wide inside the frame) on the "NMAS v2 mockups"
canvas, page "7.4 Fleet…", approved 2026-10-04 (C593; its sign-off: "Its first count is what is
measured, not the board's 'startup differs'"). Board C draws the plan, the run and the result one
under another; the page shows one at a time in the same card. `SaveProgress.dc.html` (C605) draws
the run, compared in docs/fidelity/stepper.md. There is no phone board for Save.
Shots: the board at 1440 and 1280 (`save-board-*`); the page's plan (`save-plan-page-*`) and its
partial result (`save-result-page-*`) at 1440, 1280 and 390, its whole-network result
(`save-fleet-page-*`) at 1440 and 390. The operator's walk W4 (2026-10-17, steps 37 and 38)
captured the plan with its repeated-baseline notice, the run on the stepper and the whole
network's result with its baseline earned (screenshots 41 to 43); read beside the shots, they
draw the same regions.
Compared 2026-10-18.
Templates compared: templates/v2/save.html, templates/v2/_save.html
Compared again 2026-11-27 (Stage 5 step 6): Save with no device chosen titles the task alone ("Save: to startup, and as golden"), never "Save 0 devices"; with devices chosen it counts them as before. Templates sha256 before:
`f3dd35c5d98ca6af143c28c00450d72b74dfb79bf47fbd84177e3005f4149ca1`.
Compared again 2026-12-03 (C4452 step 3 batches 2 and 4, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2", "The fork's words, batch 4"): "saved config" where it said "golden"; "fleet snapshot" where it said "baseline"; "Save running config" where it named the action Capture. No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `705469dcb800d637a5e14be38fa86da70afeaf67f7320ab57f8b90ed8aa4b772`.
Compared again 2026-12-25 (C1295): the result's record line names the person who confirmed it ("as <their name>, the person who confirmed it", the name by the display-names filter) and its link, "Open it in History", opens History at this commit; the board's region now matches but for the board's "(verified)" mark, which the line does not draw (the commit's `Actor-Verified:` trailer holds it). The row below reads as compared now; every other verdict stands. Compared by the template's diff and tests/test_save_v2.py, not by new shots. Templates sha256 before: `7364df5c47f0ef36b08ff959dd865f22976f8a28d32d0a7039fe711bfef9dd29`.
Compared again 2026-12-25 (C1296): each row of a not-saved group whose device can be retried gains its own "Retry <device>", opening Save for that device alone, planned again, in a third column; the batch's "Retry the N not saved" stays. The board's link to the difference per row is still not drawn (C1296 stays open for it). The Result groups row below reads as compared now; every other verdict stands. Compared by the template's diff and tests/test_save_v2.py, not by new shots. Templates sha256 before: `50aa198a8961141ef51b3d024f35c1f15a57da584be61ac6ee07543f55b59e51`.
Compared again 2026-12-25 (C1490): the plan draws one warning notice under the startup line when a device to save missed its last probe at the reachability read or came back just before it ("N of the M to save missed a probe … their saves may fail, so they are saved after the rest, one at a time"), and that device's row in the to-save group says why and "saved after the rest"; with no such device nothing is drawn and nothing moves. Deviation (log: C1490: Save names an unsteady device and saves it last); every other verdict stands. Compared by the template's diff and tests/test_save_v2.py, not by new shots. Templates sha256 before: `d74269a1636b83731093504766dbb3a774d073094343a67ff4dfeadc07daf216`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `69724a28bbb107e6ad008773d200865b16a2661f141f2ac4a17884e4b3c86ed2`.
Compared again 2027-01-01 (C4738, the moved links wrapped): a link moved into a card's head sits in its own `card-head-how` span, and one heading a card's rows or controls (a DHCP section's, an SDN responses card's, the coverage legend's, the NetBox tab's limits line, the re-apply statement, the save result's heading) in a `how-head` span, where the browser reads it as a head's link, not as the control beside it. Nothing moves on the screen. Templates sha256 before: `fe96ef1fd7f1b9ad1da75794269bcd80a7656a01c1ecb8059dae510f1d721d41`.
Templates sha256: `e4d7850c6dc96cf6675aae81c834c12019c09138cf21ced028cd39f3f9768b6d`

Compared again 2026-11-24 (C3601), by `save.html`'s diff: opened on a Save's job (In
progress's link, `job`), the page draws that run's card; when the job carries no count (this
server no longer holds it, or it failed or was refused) the heading reads "Save: to startup,
and as golden" and names no number, where it drew "Save  devices". Every region the board
draws is unchanged, so no deviation. Templates sha256 before:
`12121a8bbe308b1adea1f7a5c3d3136cbff6273cbbbef431493330d0334b091f`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Devices current | the same | **same** |
| Breadcrumb and header | "Devices › Save"; "Save 480 devices: to startup, and as golden"; How does this work? at the right | the same words and count; the help is the (i) beside the title, as on every v2 page | **same** |
| Sub-line | none | "<network>: each device saves its running config to startup…", which the card's first paragraph says again | **deviation** (log: Save: the sub-line names the network and says what Save does) |
| Before it runs | the heading and the paragraph (write memory, read back, recorded as golden, one commit, running not changed) | the same paragraph | **same** |
| The counts | "312 not saved: startup differs", "164 saved already: recorded only if the golden differs", "4 not answering: left out, named" | what is measured: to save, not answering: left out, held, cannot be saved from here: left out; then the hourly check's line naming what it compares (accounts only) and that the rest of startup is not measured | **deviation** (log: Save: the plan's counts are what is measured) |
| Repeated baseline (C860) | not drawn | the card's leading warn notice when the whole network's save would record the state of the newest baseline again (W4's screenshot 43) | **deviation** (log: C860: v2's Save says when it would repeat the last baseline) |
| The groups | "312 not saved · by site", collapsed; "4 not answering · acc0412, …", each with show | one group per outcome, the first eight names in its summary; the devices to save collapsed, a left-out group of up to 12 open, each row its device and why | **deviation** (log: Save: the plan's groups are by outcome, not by site) |
| Recording without saving | the note, ending "…and says 'not saved to startup' when it is not" | the note without its last clause | **deviation** (log: Save: the note leaves out what Capture says of a device not saved) |
| Footer | Back; Save 476 devices; How does this work? | Back; Save N devices, busy on itself ("Making the plan again and starting…"); the (i); the confirm's statement and the plan's hash it is bound to | **same** |
| The run | Running, in place: the summary, groups, each device on expand | the one stepper in place of the plan (C605), compared with SaveProgress and StepperPhone in docs/fidelity/stepper.md | **same** |
| Result headline | "476 devices: 470 saved and recorded, 6 failed", partial | "2 devices: 1 saved and recorded, 1 not", partial (amber); "1 device: 1 saved and recorded", done (green) | **same** |
| Result's record line | "Commit 9be04d1 (Source: save), as operator@example.com (verified)"; History, filtered to this commit | "Commit <12 hex> (Source: save), as <their name>, the person who confirmed it."; "Open it in History", History at this commit (C1295, 2026-12-25; until then no person and a link to the whole timeline) | **deviation**: only the board's "(verified)" mark, which the commit's `Actor-Verified:` trailer holds (log: C1295, the person named and the commit opened) |
| Baseline | not drawn | for the whole network: "baseline earned <tag>: every device of <network> was saved and recorded, each at its committed intent", or "No baseline:" with each reason (W4's screenshot 42: earned) | **deviation** (log: Save: the whole network's result says its baseline) |
| Find a device, Outcome | the search and the outcome select | the same, re-asking the job's card | **same** |
| Result groups | failed first, open: each row its words and the difference, a Retry or Retry when free per device, "4 more · show all 6"; running, done by site, waiting | one group per outcome, the failed open with each device linked and its words, and a Retry <device> per row it can retry (C1296, 2026-12-25); the difference is the row's own words, never a link (C1296, 2026-12-31: the read-back compares the accounts alone and keeps no lines, so a not-saved row names each account the startup config lacks, masked, and there is nothing further to open); the saved group's names on one line | **deviation** (log: Save: a failed device's row has no Retry of its own and no link to the difference (a defect, register C650 follow-up); the Retry half drawn, C1296); (log: Save: the difference is the row's words) |
| Retry the failed | "Retry the 6 failed" | "Retry the N not saved", opening Save for them planned again; not reached in the shots (r3's refusal is not retried), compared by `tests/test_save_v2.py`'s read-back test, which renders it | **same** |
| Phone width | no board | at 390 the counts wrap, every group and the footer stay inside the column; nothing runs past the screen (`TestInARealBrowser`'s phone test holds it) | **same** |
