# Fidelity: Onboard devices › Discovered (board L)

The Discovered page as built, compared region by region with its board. Read from shots of the
board and the page side by side, in the same headless Firefox, the page fed by the discovery
reader's value built by the reader's own `shape` from the lab's captured Kea (pools as Kea
reports them after the host step) with three devices asking, one picked and one gone quiet
(`tests/test_board_shots.py::test_onboard_discovered`).

Boards: `ZtpDiscovery.dc.html` (board L, 1440 wide) on the mockups canvas, redrawn 2026-10-11 from NSOT_STAGE7_PLAN 16's measurements (canvas version 111) and signed off under the Phase 7 mode. Board M (`ZtpPlan.dc.html`, the plan a Pick leads to) is a later step.
Shots: 1440, 1280 and phone 390 (the page and its first screen). Compared 2026-10-11.
The range it reads was installed on the host 2026-10-11 21:16 UTC (5cbb226, the host step 10 of 10 PASS); after it, the lab's unreserved hosts renewed through their relays still got 365 days.
Templates compared: templates/v2/onboard.html, templates/v2/_onboard_discovered.html
Compared again 2026-10-11: each group carries `data-keep`, so a live redraw keeps it open or closed as the person left it (C472); nothing drawn moved.
Compared again 2026-11-26 (Stage 5 step 6): a background read not read yet, or whose stored value cannot be read, says so in one set of plain words on every page (`not_read_yet`, `read_unreadable` in _macros.html: "The DHCP server has not been read yet. Mercury reads it every 5 minutes, and this fills itself when it has."), where each page named its reader and a product. No region moves; every verdict is unchanged. Templates sha256 before:
`fb65689ab7d668e6dad8230ca14b918344b3f6567b93b41129c1b58074bda427`.
Compared again 2026-11-26 (Stage 5 step 6): where the page says something is not set up, it links the network's own Integrations tab (`integrations_link`: "Settings › <network> › Integrations"), where it said "(Settings › Integrations › Kea)" or similar in plain text. Every verdict unchanged. Templates sha256 before:
`d936845885cee4306854a6e71ffb8e7a194a6764b051d1dc04a0679d5bb955a4`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's Discovered line: "banner only"): with nothing to draw, the page's sentence under its tabs says why, never a box: "No unknown device's request has been read yet. Mercury reads the DHCP server's requests every 30 seconds, and this page fills itself when it has.", or "Unknown devices can't be listed: Kea is not configured for this network. Set its Kea in Settings › <network> › Integrations" (a link). The board draws neither state; an unreadable store stays its red alert, and the read page does not move. Compared by the template's diff and the page's tests, not a new shot. Templates sha256 before:
`81be47d079ba433200df7e42500f7e2e0d21a33b9faa61cf00edb00368f1341d`.
Compared again 2026-11-30 (Stage 5 step 6, one set of words for a read not done yet): the never-read sentence is `not_read_yet`'s, in its sentence form ("Unknown devices' requests to the DHCP server have not been read yet. Mercury reads them every 30 seconds, and this fills itself when it has."), the same words every page draws; still under the tabs, no box. Every verdict unchanged. Templates sha256 before:
`090b1e79a985e3e18cc46db923586d224faadcf9aca273a31bd9e61aedfa4c48`.
Compared again 2026-12-16 (C4234, words only): the Discovered tab's measured note reads "Measured on 2026-10-05:" in place of a plan section's name; the note's facts, its place and every verdict are unchanged. Compared by the template's diff, not a new shot. Templates sha256 before:
`958850083901b327180a484c5a7b764acac8aad93282927e2a794d37617cbcb9`.
Compared again 2026-12-24 (C4398): `_macros.html` gains `not_set_up`, the one macro saying an integration is not set up; the live device logs, Syslog by device, DHCP owner line and Discovered pages draw it with their words unchanged, so the drawn text and markup are as before and every verdict stands. Compared by the templates' diff. Templates sha256 before: `7b1ae4d0fde73fbc9ce1114fd0df1ef6f59165cdd392e1278ee54c26a12a8c60`.
Compared again 2026-12-24 (C4398): `not_set_up`'s parameters are renamed apart from the pages' carried keys (nsu_why, nsu_unset, nsu_list, nsu_setting), so the context walk no longer counts a page's 'list' or 'integration' as drawn; the drawn text and markup are unchanged and every verdict stands. Compared by the templates' diff. Templates sha256 before: `be95dd5bada5de2809af3876c57650b6d1213f6d50a4b40fc89e15dea423c02a`.
Compared again 2026-12-25 (C1102): each submit button of this screen's GET forms (its Search) is busy on itself while its answer is out, with its own busy words ("Searching…"; tests/test_v2_busy_on_itself.py `test_c1102_every_get_form_s_submit_declares_its_busy_words`); busy words show only while an answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `7049b85fffa180c03b8e620012f0d81f2a2af84a2e97dee1a5754386a249dc7f`.
Compared again 2027-01-01 (C4738, no link once a row): a "How does this work?" drawn beside each row's control (a lease's Release, a conflict's Exclude, a switch's Verify now and Preview the fix, a policy's Withdraw, a snapshot's Analyse, a store's Move, a device's Pick or Capture, a person's display name, a command's Group again, a line shape's Approve, a message's Known noise) is now one link in the card's or section's head (`how-head`, `card-head-how`), or one line above or below the rows. Nothing else on the screen moves. Templates sha256 before: `e26795fbab52a9a24769c7c1fcd5ceb612b1bd7235e7fc8c185f20d5f41e5271`.
Templates sha256: `5f272c6cc7a4126a1cd01977fe86da07770da46a883b9243478c7b1de3d0f015`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_onboard_discovered.html`, board L's clock times are `_macros.clock`'s: the viewer's own time, the zone named once on the screen, the UTC instant on hover, in the same element and position; nothing else moves. Compared by the template's diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `7920d4c90e218fe88103424f1ac91e784f9b71d1a0653bfcafa95e2eabda776b`.
Hashed again 2026-11-08 ~20:5x UTC for C2810, for one attribute: each device row of Discovered
(`_onboard_discovered.html`) carries `data-key` by its MAC, which the live merge matches rows by;
nothing drawn moves. Compared by reading the diff, with no new shot. Before:
`bbceab85692b1411559f4931d16d96be9b0340fd447c1ed221d23ab5db6f4743`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Devices current | the same | **same** |
| Breadcrumb | Devices › Onboard devices › Discovered, the first two links | Devices a link; Onboard devices plain (it has no page of its own yet) | **later** board M (the Plan devices page) |
| Header | the title, How does this work? at the right | the title with its (i), as every v2 page (C505) | **same** |
| Tabs | Plan devices, Discovered (3), Pending (2) | Plan devices (opens Devices, where Add device… is) and Discovered with its count; no Pending tab | **deviation** (log: board L's tabs) |
| Summary | the three counts; not listed: reserved, in the inventory | the three counts; not listed: MACs already reserved, onboardings waiting with a MAC | **deviation** (log: board L's "not listed") |
| The range | its prefix, every 30 s, its age; five minutes, no boot file, router or DNS; two pools | the same, the pools as Kea reports them; a range Kea runs not, or only in part, said first | **same** |
| Filter and search | a search box and a vendor drop-down | three vendor buttons and a search form (each a link or a form that works without script), the subset said | **deviation** (log: board L's filter) |
| Asking now | MAC, vendor class, client-id, hostname, board serial, its lease, asking since, last asked, next request (its cadence), Pick | the same columns but the board serial | **later** the board serial (the client-id's serial form, read when Kea's lease holds it) |
| Pick | an inline card under the row: name, platform, role, interface, address, site, which way in; "Plan r8's first boot…" | Pick… opens Add device in place above the groups, with the MAC and the ZTP way (board E's form, its review and Create) | **deviation** (log: board L's Pick) and **later** board M |
| "Asking now" words | a request within the lease time | a request in the last 10 minutes (two leases, so a late renewal does not move a device to quiet) | **deviation** (log: board L's groups) |
| Picked, not taken | MAC, picked as, asking since, picked (by whom), since the Pick (offers counted), now, Reload r9's host… | MAC, picked as (a link), asking since, picked, now; the reload and the withdrawal said, not buttons | **deviation** (log: board L's groups) and **later** the Reload button |
| Gone quiet | MAC, client-id, asking since, last asked, now | the same | **same** |
| The clock note | the cadence read from its own gaps | the same, under Asking now | **same** |
| The two refusals | serial shared; a name planned with another MAC | made by Add device's review (a name in use is refused there); serial ways are board M's | **later** board M |
| Measured note | the C8000v's option 60 and 61, the serial's instability | the same, shorter | **same** |
