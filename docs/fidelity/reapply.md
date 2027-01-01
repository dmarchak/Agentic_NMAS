# Fidelity: History › Fleet snapshots › Re-apply…

The Re-apply page as built (`/v2/history/reapply?list=<network>&tag=baseline/<time>`), compared
region by region with what its sign-off drew (C1302: one of the eleven screens no walk touched).
Re-apply has no board file: it was drawn under the Phase 7 mode and counted as signed off on
2026-10-10 (docs/STANDING_APPROVAL_LOG.md, "Board: History › Baselines › Re-apply…"), and W1
walked it (steps 40 and 41) with no capture taken, so the sign-off's words are its board: "the
counts by state, each device collapsed with its program and checks, a device needing a reason
sent to its own Restore, one confirm whose batch is drawn in place (the batch Apply's job
view)". Read from the page's shots (`tests/test_board_shots.py::test_unchecked_screens`, at
1280 and 390), on the browser layout test's world with tests/test_reapply_v2.py's plan: one
device of each state (two restored, one needing a stated reason, two blocked, one already as
the fleet snapshot holds it) and one the snapshot predates.
Compared 2026-12-29.
Templates compared: templates/v2/reapply.html, templates/v2/_reapply_preview.html
Compared again 2026-12-31 (C901, the operator's walk W1): the confirm counts in words, "Re-apply to 2 devices" and "Re-apply to 1 device", never "device(s)"; the words only, nothing placed moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `8160eba81e09a7808e49fbffe70004ce8d947e16ef6cd5918d3fc09d5c7e45e9`.
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `08e64264876c4f4578e786678e02b5231a1f5a44e20bd45529c2341eb3c14704`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `cdf12677239ab3ddf844478a0fce8aa87a90d11085aa13155c1145c6ba1892f1`.
Compared again 2027-01-01 (C4738, the moved links wrapped): a link moved into a card's head sits in its own `card-head-how` span, and one heading a card's rows or controls (a DHCP section's, an SDN responses card's, the coverage legend's, the NetBox tab's limits line, the re-apply statement, the save result's heading) in a `how-head` span, where the browser reads it as a head's link, not as the control beside it. Nothing moves on the screen. Templates sha256 before: `7ded31c319d2081c864a5e9fc51c073a92aca50e45015d832ad397e50575c258`.
Templates sha256: `182ed3738a241dedc7c9fae92e03642b1678c962d721a00a8b89727ff646fe6d`

The shot showed one defect, fixed in the change that wrote this record: each device's line said
"1 line(s) sent" in a preview, and under "blocked: nothing is sent" (C4700); it now says "to
send", or "planned, not sent in this re-apply".

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Sign-off | Built | Verdict |
|---|---|---|---|
| Sidebar | History current | Activity current, the sidebar's nine destinations | **deviation** (log: The fork's sidebar: nine destinations) |
| Breadcrumb and title | History › Baselines, "Re-apply <tag>" | "History › Fleet snapshots / <tag>", "Re-apply" and the tag in code type, the (i) | **deviation** (log: The fork's words, batch 2) |
| What it does | the page says it restores every device the snapshot holds, merge-only | one paragraph: each device's configuration and intent restored from the snapshot, one at a time, each verified and rolled back alone; lines the snapshot lacks stay | **same** |
| Drawn at once | the plan drawn with the page | the page draws at once, its preview region planning once the page has drawn | **deviation** (log: History's Re-apply draws at once, its preview planning after) |
| The counts by state | the counts first | one line: will be restored, needs a stated reason, blocked, already as the snapshot holds it, left as they are, each with its count | **same** |
| Each device collapsed | each device collapsed with its program and checks | a group per state under its badge, each device a closed row naming the program's size ("1 line(s) to send", or "planned, not sent in this re-apply", C4700) and whether its intent is set back; opened, its program, its checks and why it is not in the re-apply | **same** |
| A device needing a reason | sent to its own Restore | its row links "Restore <device> to <tag> on its own page…" with How does this work? | **same** |
| Left as they are | not drawn | "1 device left exactly as they are", closed, each with why (the snapshot predates it) | **same** |
| One confirm | one confirm bound to what is shown | "You are confirming as <person>.", "Re-apply to N device(s)", How does this work?, and what it is bound to | **same** |
| The batch drawn in place | the batch Apply's job view, in place | the run drawn under the confirm (#apply-result), or its refusal with nothing sent | **same** |
| Phone width | no drawing | the groups and rows one under another, the confirm under them, nothing past the screen | **same** |
