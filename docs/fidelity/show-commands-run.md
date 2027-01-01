# Fidelity: Show commands, a run's page (C548 boards C, C2, D, F's result, E and G)

A Show commands run's page as built, compared region by region with its approved boards (C650's
step), after the operator's walk W1 (2026-10-16, step 6: the logging path tested on s1 and r1,
both received). Read from shots of the boards and the page side by side, in the same headless
Firefox (`tests/test_board_shots.py::test_show_commands_run`), every run started through the real
route on Show commands' lab (tests/test_show_commands.py: r3 IOS-XE and r9 IOS, the sessions faked
at the connection seam answering from real captures): `show clock` and `show ip interface`
(alike and not); C2's OSPF captures (r9's IPv6 answer empty) as opened, with Dead Time ticked
through the real route, and against r3 with only the differences; r3 and r9 side by side; a run
with r3's `show ip interface` failing (planted, a TimeoutError), its `show logging` past the cap
(s1's real capture repeated past 32 KiB) and r9 held by another operation (a real hold, which
since C3832 a read runs beside, so r9 answers; C4501); and a
logging-path test with board F's Loki stand-in (r3's line arrives, r9's never; the wait
shortened to 1 s). Two devices where the boards draw five or nine. Read beside them: the
operator's W1 capture 07 (the logging path on 2 devices, done, "2 received", r1 after 0.4 s and
s1 after 1.2 s), at about half desktop width.

Boards, on the NMAS v2 mockups canvas, page "C547/C548: Ask the device and Show commands"
(approved 2026-10-08; signed off in tests/signed_off_screens.py: "C548 boards C, D and E (canvas
page 'reads'), signed off 2026-10-08: the summary, the groups, side by side and only the
differences"): `ReadsFleetResult.dc.html` (C, 1440: the summary, answers grouped and collapsed,
a device's answer cut at the cap), `ReadsResultC2.dc.html` (C2, 1440: the result revised, C577
to C580; it supersedes C where they differ), `ReadsCompare.dc.html` (D, 1440: side by side, only
the differences; its region 12 is History's row), `ReadsLogPath.dc.html` (F, 1440: its regions
7f to 8g, the test running and its result), `ReadsReasonC582.dc.html` (its region 4, the run's
record naming the reason), `ReadsPhone.dc.html` (E, 390: its second part, a fleet result) and
`ReadsLogPathPhone.dc.html` (G, 390: C2 and F at phone width).
Shots: `show-commands-run` (C beside the page at 1440 and 1280, E beside it at 390),
`show-commands-run-failed` (1440), `show-commands-run-c2` (C2 at 1440 and 1280, G beside it at
390), `show-commands-run-c2-ignored` and `-c2-against` (1440), `show-commands-run-compare` (D at
1440, the page at 1440 and 390), `show-commands-run-logpath` (F at 1440, the page at 1440 and 390).
Compared 2026-10-16.
Templates compared: templates/v2/show_commands_run.html, templates/v2/_sc_result.html, templates/v2/_lp_result.html, templates/v2/_run_stepper.html
Compared again 2026-11-15 (C3715): THE stepper's step lines name each person by display name;
no element moves. Compared by the template's diff (tests/test_actors_drawn_by_name.py); logged
once (docs/STANDING_APPROVAL_LOG.md, "Records name people by display name on every v2 screen
(C3715)"). Templates sha256 before: `ac5f63296228f8a71f8347d8224fb23239f2dddec385bdeb658e8c8e07fbdc29`.
Compared again 2026-11-24 (C3087, its card half): a read under a step that the read engine kept draws "its answer" after its line, opening the stored, masked answer on its run page, where the card that draws the stepper names its network (the heal run card, the re-subscribe card); words added at a line's end, nothing moves; compared by the template's diff and the v2 walk, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "C3087: a run card's reads open their answers"). Templates sha256 before: `e4e04c2df3b444a4174877e218dec7655d2e8d4d966f04dcedebbf99564c4c2c`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `d67ab837c92d14ebdc0ed79469426d0b9a387650a634f37ac92948d0a94103d2`.
Compared again 2026-12-05 (C4452 step 12d, the fork only): the summary table is the answers grid, compared with board run-grid in the section "Board run-grid" below; the table's counts head the grid's columns, and each cell keeps its own key, so a redraw leaves an opened cell open (C472). Every other region and verdict stands. Templates sha256 before: `ea4231dbf62988888ebc0e24d20501d86ee099e324f3a4ecfb21b44c918eb294`.
Compared again 2026-12-14 (C3290, the shared stepper): `_run_stepper.html`'s step hover says an instant in it in the viewer's zone (`times_text`); this page's steps carry none, so nothing it draws changes. Compared by the template's diff. Templates sha256 before: `95b6399ff0d404a092a84a453c1166726e20a13c367649200c5c65fc0ce3c864`.
Compared again 2026-12-20 (C4593: the shared stepper's template changed only in how a row's time over a minute is written ("2 min 5 s"). This run draws its bar and counts from the same file and no row of steps, so nothing here moves; every verdict stands. Compared by the template's diff, not by new shots.)
Compared again 2026-12-20 (C3163: the shared stepper's template gained the **Every step** list under a device's row in a run over many devices. This run draws its bar and counts from the same file and no such row, so nothing here moves)
Compared again 2026-12-31 (C901, the operator's walk W1): the logging path result's help links name their operation in words, "How does the logging path check work?", never its page's slug; the words only, nothing placed moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `5cab7575424e8d76b5163956674718099ab10148d6cb1bd9bb561eb304af2c37`.
Compared again 2027-01-01 (C4738, one per card, the fourth slice): each card's controls lose their own "How does this work?" and the card keeps one, in its head (`card-head-how`) or as its list's head (`how-head`), naming every page and section its controls start; a macro's one link is drawn where the macro is called. Nothing else on the screen moves. Templates sha256 before: `1ed8570d23221ad5fa2284101b1b55cde3fcb506bea0c1840b877647fb70374d`.
Compared again 2027-01-01 (C4738, no link once a row): a "How does this work?" drawn beside each row's control (a lease's Release, a conflict's Exclude, a switch's Verify now and Preview the fix, a policy's Withdraw, a snapshot's Analyse, a store's Move, a device's Pick or Capture, a person's display name, a command's Group again, a line shape's Approve, a message's Known noise) is now one link in the card's or section's head (`how-head`, `card-head-how`), or one line above or below the rows. Nothing else on the screen moves. Templates sha256 before: `2098b793e40a3d40b0ae564f90b3bdddae3543fbc9fb360dc1599573b8dae810`.
Templates sha256: `bbc9084cb2689b53a363489266c71cef5960746c82f227cae9d468df2fd4c83a`

**Hashed again 2026-11-13 for the one stepper's stages** (C3454, docs/fidelity/stepper.md): a
stage draws its whole sentence one level down where its line was cut. This page draws the
stepper's bar and counts (`run_summary`), which did not change, so no region here moved and
every verdict stands. Templates sha256 before:
`212ab38243a2cd8eba782686817d5d025b94402d894799f1af7f8eed869ebd9e`.

**Hashed again 2026-11-12 for the one stepper's stages** (C3159 to C3163;
docs/fidelity/stepper.md): the macro draws a run from its own record as its stages, in place
of the lead and The steps taken. This page draws the stepper's bar and counts (`run_summary`),
which did not change, so no region here moved and every verdict stands. Templates sha256
before: `01ab7766b563dd9db9342233eb39869020f8515de77a7b22702e7f098eb9835c`.

**Hashed again 2026-11-11 after the operator's test of the first slice**, for
`_run_stepper.html` alone ("Say the failure once"; "short labels ... No full sentences in the
step columns"): the macro's lead and its steps-taken list changed for a run drawn from its own
record (docs/fidelity/stepper.md). This page draws the stepper's bar and counts
(`run_summary`), which did not change: no region here moved and every verdict stands.
Templates sha256 before: `6751f45fc0d4dcad50420aeab93be7452ee9b51676dbf5b7b45cbddfd076fe62`.

**Hashed again 2026-11-11 for the live stepper**, for `_run_stepper.html` alone (the operator,
that day: "live waits with a countdown, and each verify read as it happens"): the macro's
lead step carries its wait's bound for the countdown, and a step's reads go in a closed list
one level down (docs/fidelity/stepper.md). This page draws the stepper's bar and counts
(`run_summary`), which did not change: no region here moved and every verdict stands.
Templates sha256 before: `04b001ddeb8a8a59e7900aaeca459c89380f5cd353dc294f9a192fccb1cfad95`.

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_sc_result.html` and `_lp_result.html`, each place that
draws a person (a run's "By <who>", who ignored a difference) now draws them through the
`people` filter, by display name (the name the person set, else the part of their identity
before the "@"), in the same element and position; no region is added, removed or moved, and no
other word changes. Where the board draws an identity the built screen draws the name, a
deviation logged once for every screen (log: Display names: a person is drawn by display name
on every screen). Every other verdict stands.

**Hashed again 2026-11-11 for the operator's request of that day**, for `_run_stepper.html`
alone ("a long operation shows a stepper, with the current step, each step done, failed or
pending, live waits with a countdown, and each verify read as it happens"): the macro gains two
regions drawn only for a run that hands it its own recorded steps (the step to read first, and
The steps taken; docs/fidelity/stepper.md). This page draws the stepper's bar and counts
(`run_summary`), which did not change, so no region here moved and every verdict stands.
Templates sha256 before: `82918556235cb9624d35f4bcf872dc189b1829127b7710cb95046da9571077db`.

Compared again 2026-10-17 (C1023) after Group again (`_sc_result.html`) and Test again and "Test (device)
again" (`_lp_result.html`) became busy on themselves while their request is out
("Grouping again…", "Starting the test…"). At rest the page draws the same words. Compared by
the template and the page the tests draw (tests/test_v2_busy_on_itself.py), not a new shot; no
region's verdict changed.

Hashed again 2026-11-11 for the operator's Lab 9 sitting of 2026-11-10 (C2988, C2990), for
`_sc_result.html` and `_lp_result.html` (the templates then hashed
`f2f90f7d588b3e264fd8dc963bd4977390c0bba2606f6a10f4cdcb23c00dd9e1` before it). The operator's
words: 'Show commands opened /v2/show-commands/run/<id> while the top bar showed "2 running",
and drew "No such run: <network> holds no run ...". It should show the run as in progress and
fill in when it finishes.' and 'Show commands truncates a long answer line with no way to read
the rest'. What changed in what is drawn:
- **Running** (C's region 7): one line added under the bar and its counts, "Asking r3, r9: 0 of
  2 read so far, still reading r3, r9." (the first twelve devices named, then how many more),
  above the board's own "the summary is final when the last device is done". The bar, the
  counts and the listener are the board's, unchanged. The page is now drawn so for a run whose
  job has not written yet, where it drew "No such run".
- **No such run** (no board draws it): the same heading; its sentence now adds that a run
  still reading is drawn as running, and links Show commands' Recent runs.
- **An answer cut at the cap** (its deviation, logged, stands): the sentence in the group now
  also says how many bytes are kept and shown and how many were cut, and how to narrow the read.
- **F: sending** (F's 7f): a test recorded at its start, before its job has chosen the line's
  level, says "The line's level is being chosen, from what each device's logging trap
  forwards." where the line is named once chosen; a test refused in its job is headed "The
  logging path's test" with the refused badge and the reason, as a refused run is.
- **A run or a test whose job fails** (no board draws it): the head's badge reads "failed"
  in red where it read "done" or "running", over a red notice, "The run failed before it
  finished: <reason> N of M devices had been read and are kept below; the others were not
  read." (a test: "The test failed before it finished: <reason> N of M lines had been sent,
  and K had arrived; no result was reached. Test again.", with Test again offered as on a
  finished test). The region is not busy and listens for nothing. Before, such a run was
  drawn done with nothing read, and such a test watching for ever.
Compared by the template and the pages the tests draw (tests/test_show_commands.py:
`TestARunInProgress` and `TestALoggingPathTestInProgress` (their failed-job tests among them),
`TestARunInProgressInARealBrowser`,
`test_an_answer_cut_at_the_cap_says_how_much_is_kept_and_how_much_was_cut`), with no new shot;
no region's verdict changed.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Crumb | "Show commands › today 15:58 UTC" (C2), the command after it on D | "Show commands › 2026-10-15T23:40:13Z": the run's time drawn as its raw ISO value (capture 07 and every shot) | **deviation** (log: Show commands run: the crumb draws the run's raw timestamp (a defect, register C650 follow-up)) |
| Header | the result card leads | "Show commands" with the (i), "Default: one run's answers, grouped where they are the same." over the card, as every v2 page (capture 07) | **same** |
| The result's head | "1 command on 5 devices", done; Run again, Save as a set…, How does this work? | "2 commands on 2 devices", done; no Run again, no Save as a set…, no How does this work? on the card | **deviation** (log: Show commands run: the result has no Run again or Save as a set (a defect, register C650 follow-up)) |
| By and when | "By <operator>, 15:58 UTC (09:58 UTC−6), 6.2 s. Recorded in History." C582: the level and the reason | the same, its time as Mercury's stamp; with a reason, "Level critical (2), allowed by the reason. Why: …" (tests/test_show_commands.py `test_the_run_sends_with_the_reason_and_records_it`) | **same** |
| The summary table | Command, Answered (empty counted), Distinct answers ("5: every device's answer is its own"; "5, with Dead Time ignored"), Failed, Skipped with who | the same columns and words | **same** |
| Running (C's region 7, F's 7f) | the bar and the counts, "the summary is final when the last device is done"; F: sent, then watching Loki | the one stepper's bar and counts (`run_summary`), the same lines, re-read on `reads`, never a timer (compared by the template; the stepper's record docs/fidelity/stepper.md) | **same** |
| Filters | Find a device, Find in the answers, Compare against (Nobody first, The most common answer only when shared), Show (Only the differences off until a reference is chosen) | the same; "The most common answer is not offered: no answer is shared by two devices" under them; C's "raw answers" box is gone as C2 has nothing ignored until ticked | **same** (as C2) |
| A command's head | the command, and what is ignored, by whom and when | the same; "Grouped when the whole answer is the same; nothing is ignored." until a column is ticked; ticked, "by test-person@example.invalid at just now": a relative time after "at" | **deviation** (log: Show commands run: a time after at or by reads just now or 1 min ago (a defect, register C650 follow-up)) |
| Ignore when grouping (C580) | the header line's columns as boxes, Group again, recorded with the run | the same, the (i) beside Group again; the ignored column drawn as dots | **same** |
| Grouping again that changes nothing | "Still 5 distinct answers: each router lists its neighbours and never itself …": what ignoring can and cannot do, said | not drawn: the template has no such sentence (the shot's Dead Time did group r3 and r9, so this state was compared by the template) | **deviation** (log: Show commands run: grouping again that leaves every answer its own does not say why (a defect, register C650 follow-up)) |
| Groups | every group collapsed (C); C2 opens a chosen one and the empty answer | a group opens by itself when its command has two groups or fewer, or its answer is empty | **deviation** (log: Show commands run: a command's groups open when there are two or fewer) |
| A group's summary | a badge (neutral grey, C578) and its devices, then what the answer says ("synchronised to 192.0.2.10, stratum 2", "5 neighbours on GigabitEthernet2") | the same neutral badge and devices, then the answer's line count | **later** C2's structured parsers (each command's summary and volatile fields, "come later, measured") |
| A group's answer and actions | the answer; Compare r1 with (a select), Side by side, Open r1 (C2) | the answer; each device a chip opening its Ask tab with this run; Compare r3 with (a select) and Side by side | **same** |
| An empty answer (C579) | "No output (empty answer). r6 answered, and its answer was empty …", apart from a failure | the same words | **same** |
| Failed and skipped | red "failed" with why; amber "skipped" with who holds the device and since when | red "failed": "TimeoutError: did not answer in 120 s"; since C3832 a read runs beside a hold, so r9, held for a deploy, is answered, never skipped (shot `show-commands-run-failed-page-1440`, compared again 2026-12-27, C4501) | **deviation** (log: Ask the device: a read beside a hold is answered, so the board's held notice is not drawn (C3832, C4501)) |
| An answer cut at the cap | its own card (region 9), "cut at 64 kB", Close, and how to narrow it | in its group: "cut at the cap" and "N bytes, longer than one answer's cap: this is its start, never the whole" (the network's cap, 32 KiB here) | **deviation** (log: Show commands run: an answer cut at the cap is said in its group) |
| Side by side (D) | Left and Right selects, Close; each side's lines the other lacks marked | "r3 and r9, side by side: show ip interface", the two answers with the lines only one has marked; the pair is chosen on a group, and there is no Close | **deviation** (log: Show commands run: side by side has no Close (a defect, register C650 follow-up)) |
| Only the differences (C2 8t, D 11) | against your choice, "differs from r1: 2 lines only r1 has, 2 only r3 has", + and − lines, ignored columns as dots | against your choice, + and − lines; the summary names the reference ("against r3, your choice") without the line counts, which the grouped view's summary carries | **deviation** (log: Show commands run: Only the differences names the reference without the line counts) |
| F: the result's head | "Logging path on 5 devices", done in green; Test again, How does this work? | "Logging path on 2 devices", done in green, Test again (capture 07); done is green only when every line arrived, grey otherwise; the link reads "How does logging-path work?", the slug in place of words (capture 07; C901) | **deviation** (log: Show commands run: the How link reads How does logging-path work? (C901)) |
| F: the outcome counts and groups | not received (red), not sent (amber), received (green), what to act on first; received collapsed with its table | the same, the wait named; on the host "2 received", the group "received r1, s1 · after 0.4 to 1.2 s" with Device, Sent, Received by Loki, After, and the clocks' note (capture 07) | **same** |
| F: a line not received | sent at 16:20:04, no line by 16:20:34; the path broken after the device; its last line in Loki; Open s2's Logs, Test s2 again | the same parts; first, what the device's own logging trap forwards (C587); the two times drawn as Mercury's relative stamp, "sent at 1 min ago; no line in Loki by 1 min ago" | **deviation** (log: Show commands run: the logging-path result says the device's own filter first) |
| F: unknown (8g) | "Loki could not be asked", neither green nor red, nothing says the path is broken | the same words (compared by the template; tests/test_logging_path.py) | **same** |
| History's row (D 12, F) | a Reads row with what to act on | History's Show commands source (`history_sources.show_commands`; the walk's row "Logging path on 2 devices", the operator's W1 capture 08), History's own screen | **same** |
| Phone: a fleet result (E) | per command one line, "9 devices · 7 answered · 2 distinct · 1 failed · 1 skipped", the groups under it | the desk's summary table, its cells wrapping; the filters stacked, the Show select running past the card's right edge (shot `show-commands-run-page-390`, the page held to a 390 px column) | **deviation** (log: Show commands run: at phone width the Show select leaves the card (a defect, register C650 follow-up)) |
| Phone: C2 and F (G) | C2's boxes wrapping, each answer scrolling in its box, the empty answer; F's groups and Test again | the same, the answers scrolling in their boxes (tests/test_show_commands.py `test_boards_c2_and_f_in_a_real_browser_stay_inside_their_cards`) | **same** |

## Board run-grid: the answers as a grid (C4452 step 12d, the fork only)

Board: docs/boards/run-grid.html (A, a finished run at 1280; B, a reference chosen and a cell
opened; C, the states; D, the phone), self-signed 2026-12-05 under the Phase 7 mode. Shots
(`tests/test_board_shots.py::test_run_grid`): the board at 1280 (`run-grid-board-1280`); a
finished run of `show clock` and `show ip interface` on r3 and r9 (tests/test_show_commands.py's
fleet, r3's and s3's captures) at 1280 and 390 (`run-grid-page-*`), and the same against r3 with
r9's differing cell opened (`run-grid-against-page-*`). The board's example devices and
commands differ from the fixture's; the regions are compared, not the values. Compared
2026-12-05. The summary table (board C's, above) is the grid's column heads now.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Place | first in the result, under its heading and who ran it | the same, where the summary table was | **same** |
| Column heads | the command, then "N answered · K distinct · F failed" | the same, with the summary's own words ("every device's answer is its own", "the largest shared by N", "(1 empty)") | **same** |
| Rows | a row per answer pattern, its devices named, "2 alike" | the same, the largest pattern first | **same** |
| A row of many | the first twelve named, "and 28 more", "40 alike" | the same | **same** |
| A cell | its letter in a neutral badge, the answer's lines | the same; "empty" or "archived" in place of the lines | **same** |
| Neutral | no colour until a reference is chosen | the same (board C2's rule, C577 and C578) | **same** |
| A reference chosen | the differing cells marked, their letters amber, "differs"; the others "same as the reference" | the same | **same** |
| A cell opened | its answer under its letter, in the cell | the same, the answer's box at most 60 characters wide and 320 px tall, scrolling | **same** |
| Failed, skipped | a red or amber badge and why, never a letter | the same; unknown too | **same** |
| Still reading | "still reading" | the same; "not read" for a device with no answer to that command once the run ended | **same** |
| More patterns | "50 patterns are drawn; 12 more are not", with Find | the same | **same** |
| The key | under the grid: what a row and a letter are | the same | **same** |
| Phone | the grid scrolls sideways in its box, the devices first | the same (the table's own box, as every wide table on a phone) | **same** |
| The pick (three steps in a row, saved sets as cards) | not on this board | built by C4461 on board run-pick, compared in docs/fidelity/show-commands.md | **same** |

Compared again 2026-12-07 (C2842): `_sc_result.html`, `_run_stepper.html` draw each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `7cf14d8477419b41575804c11823a6483eff9ef8d9f3f10c8c4bd22af52b665e`.
