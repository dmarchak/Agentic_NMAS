# Fidelity: SDN › Switches (2026-11-10)

Board: `docs/boards/lab9-sdn.html` artboard A (1440), revised and self-signed under the Phase 7
mode 2026-11-10 (docs/STANDING_APPROVAL_LOG.md, "Board lab9-sdn A (SDN › Switches, Lab 9 Obj 2)
revised"). Its yellow dashed notes are the board's annotations, not page text.

**Compared first from the templates and their rendering; shot beside the board 2026-12-18
(C2911, the paragraph "Shot 2026-12-18" below).** tests/test_board_shots.py had no case for
this tab then, so the regions below were read from the built templates and the
HTML tests/test_sdn_switches_v2.py's lab renders (the lab's NSOT export committed, the controller
listing one Arista, OVS's datapath 3 and one datapath no switch carries, a verified and a
rolled-back configuration recorded) and tests/v2_context.py's `_sdn_switches` provider (every
card), beside the board's HTML. A shot at 1440, 1280 and 390 is the next step of this record
(the register row the main thread names for it).

Templates compared: templates/v2/sdn_switches.html, templates/v2/_sdn_switches.html, templates/v2/_sdn_tabs.html, templates/v2/_sdn_of_config.html, templates/v2/_sdn_of_template.html, templates/v2/_sdn_of_verify.html, templates/v2/_sdn_of_slot.html, templates/v2/_sdn_built_from.html
Compared again 2026-11-13 (C3290, the words Python builds): the Templates card's capture picker draws each option through `_macros.clock_option`, its capture's time in the viewer's kept zone with the UTC instant on the option's hover, where it drew the raw ISO instant; `_sdn_of_config.html`'s program and `_sdn_of_template.html`'s lines and capture are marked `data-verbatim` (the text as sent and as read), an attribute only. No element moves and no region's verdict moved; compared by the templates' diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `12424ca74b099d6c6d5a60f613adc8c1e303afbc35f9f6d591ade97f9ed8ee81`.
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`4f6a00b2616bd5592c1c9cfacb3beb85b721ded541ff959fc9598712c5417431`.
Compared again 2026-11-27 (Stage 5 step 6, the survey's Switches line, "merge the banners"): with no committed export and no SDN controller set, SDN › Switches says both in one notice, each with where to make it ("No switch is listed: Lab has no committed NSOT export, … (export it from NetBox on SDN › Apps), and no SDN controller is set for it (add one on SDN › Controllers)"); a controller not set is said in those short words, never the shared reader's "is not configured for … nothing is set for it there". Shot at 1366. Templates sha256 before:
`69caafafa78ee64dc64ef6215cdd5c00b9be5669fb1c1832a4742cea078774ac`.
Compared again 2026-11-27, the same day: the controller's link corrected to Settings › Integrations (the network's SDN card), where the Controllers tab itself says a controller is added, in place of SDN › Controllers; its words "connected to", as the Controllers tab's. Templates sha256 before:
`00197ca7868cc26c5435d2b0c0ac9ebcfdba41d90edf605e00269822fb549306`.
Compared again 2026-11-30 (Stage 5 step 6, the same layout pattern as SDN's other tabs): the switches, grouped, and the OpenFlow templates are drawn with a rule above each and no box (the stylesheet's `#sdn > .card.of-switches, #sdn > .card.of-templates`); an operation's card keeps its box; the templates are unchanged, so their hash is too. Every region's content and order unchanged; artboard A's card frames are the deviation logged ("SDN › Switches as sections").
Compared again 2026-12-13 (C3082, Configure from NetBox… as jobs): `_sdn_of_config.html` gains a waiting state in the card's one place, "Planning OpenFlow" while the preview's job reads the switches and "Configuring OpenFlow" while the confirm's job configures them, each with one line saying what runs, its Back to Switches and its How does this work? link, redrawn when its job announces; `_sdn_switches.html` draws a job's card in that place when the page is opened from In progress (``config_job``). The preview, the result and the refusal, their regions and controls, are as before; the card, now redrawn live, keys each switch's preview list and result row with `data-key` by its switch (C2842), an attribute only. Artboard A drew no wait between the preview and its result; a state added in the card's place, no region or control moving (log: "C3082: Configure from NetBox…'s preview and confirm run as jobs"). Compared by the templates' diff and tests/test_sdn_switches_v2.py, not by new shots. Templates sha256 before: `68373fdf06c58d72d10958a8e78c7654352fb1ddb30d9bdc0f33772bd781d159`.
Compared again 2026-12-14 (C2686, each switch's ports): `_sdn_switches.html` adds a Ports line to a switch's expanded row, between NetBox and Driver: how many ports are up, each link-down and admin-down port by name (those NetBox tags openflow marked), the SDN reader's read time, and how health is read on hover; a failed read, a driver that reads none, a store from before the read and a switch the controller does not list each say so. Artboard A draws no ports: a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "C2686: SDN › Switches draws each switch's ports"). The row, its columns and its controls are unchanged. Compared by the template's diff and tests/test_sdn_switches_v2.py `TestThePortsOfASwitch`, not a new shot. Templates sha256 before: `58348d101511752c232a852238dffd5d76bc361ec0e62b653c8fdb6d9e7ba90b`.
Shot 2026-12-18 (C2911): tests/test_board_shots.py `test_sdn_switches` shoots the tab on tests/test_sdn_switches_v2.py's lab (five switches in three groups, a verified and a rolled-back configuration, one datapath no switch carries) at 1440, 1280 and 390, the board's file beside it, and again with the rolled-back switch's row opened at 1440 and 390; compared region by region with artboard A. Every verdict in the table stands against the shots but three, each changed here: (1) at phone width the table kept its eight columns and scrolled sideways inside its card, each State and Preview the fix… out of view and names broken mid-word; each switch is now a stacked block, every cell under its column's name, as the flow and app tables are (the stylesheet's `.of-table` under 720 px; tests/test_sdn_switches_v2.py `test_at_phone_width_each_switch_is_a_block_with_its_state_in_view`, red before), a new row below; (2) a configuration's outcome was drawn as its record's slug, "rolled_back 38 d ago" in Last configured and "by op: rolled_back" in the detail; both now say it in words, as the result card does (`test_a_configuration_s_outcome_is_said_in_words`, red before); (3) Search and filters was **same** from the templates, but the shot at 1440 draws the bar on three lines where the board draws one: the search and the state list, then the platform list and Search, then Configure from NetBox… and Verify now, each with its "How does this work?" beside it (the manual rule's, which the board does not draw) and the read's age; a deviation now, logged. The opened detail is drawn inside the Switch cell, as the record's "A switch's detail" deviation says, and the shot shows its cost at 1440: the detail is a column about 150 px wide and the other columns narrow while it is open; registered (C4561), not changed here. Templates sha256 before: `c070c29b53302382d0549bdc0557d4395e3b63385d27a174f85125ba29fdb3bf`.
Compared again 2026-12-19 (C2908): `_sdn_of_config.html`'s waiting state, while the confirm's job configures, draws the result card's own table for the switches already done, under "1 of 4 done; left: …", redrawn as each ends; the result card of a job that stopped before its end says so above its rows and names the switches it has no result for, where it read "Nothing was configured". No board draws a batch in progress: a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "SDN › Switches: each switch's result as it lands"). The table is one macro, its cells unchanged; every other region stands. Templates sha256 before: `4bd07793721a5b9aebd3c6c4f195e4b9d340395ef950eefb6363d6437e8c53a2`.
Compared again 2026-12-20 (C2608: the subtitle says hosts are left out, and a host whose interface is tagged openflow draws no row. No region, mark or width moves. Compared by the template's diff and tests/test_sdn_switches_v2.py, not by new shots.)
Compared again 2026-12-24 (C4399): with no committed NSOT export, both variants (with and without a controller) say so as the sentence under the tabs, `doc-summary` with `data-said`, as SDN › Policies says its own, where each was a warning box; the words are the same but the second variant now opens "No switch is listed:", as the first does. No region but that sentence moves. Compared by the template's diff and tests/test_sdn_switches_v2.py, not by new shots. Templates sha256 before: `6febfa6c7262082f09e3d9b1c9411afb26126ce5f26706a553f36d5ac5d49507`.
Compared again 2026-12-25 (C1102): each submit button of this screen's GET forms (its Search) is busy on itself while its answer is out, with its own busy words ("Searching…"; tests/test_v2_busy_on_itself.py `test_c1102_every_get_form_s_submit_declares_its_busy_words`); busy words show only while an answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `f68d08d2c8007040aa8c230fab02dccd3907047212d8a01295ce665ea42f4d55`.
Compared again 2026-12-25 (C4658): the switches table carries `stack-table`, the one phone-width shape of every stacked table, keeping only its chosen labels (Platform, Intent, Controller sees, Last configured, State) and their wider label; it stacks below 700 px where it stacked below 720 px, the switch's detail columns still folding at 720 px; the label gains the shared 6 px gap. Nothing at desktop width moves and every verdict stands; compared by the template's diff (a class) and the stylesheet's. Templates sha256 before: `f8cb0019f66982eca5d1388714f85ad1b211106f657eb84a5e305456e1fc6a2c`.
Compared again 2026-12-25 (C4561, the 2026-12-18 shot's registered cost): a switch's detail is a row of its own under the switch, the table's full width, as artboard A draws it, shown while the switch's name is open, where it opened inside the Switch cell, a column about 150 px wide with every other column narrowing; at phone width it is a block under the switch's. Its lines are unchanged. "A switch's detail" stays a deviation for what it holds and its opener (the name, not ▾), its placement now the board's. Compared in a real browser at 1440 and 488 (tests/test_sdn_switches_v2.py `test_c4561_a_switch_s_detail_opens_as_a_full_width_row_under_it`, red before: the detail was inside its row), not by new shots. Templates sha256 before: `cea50b7a7df11b23b43a50e5cf8cc2123b2403545cd7ac8f8560ad5b8d30870a`.
Compared again 2026-12-26 (C2780): the preview card's description list gains Takes (every port the instance takes, each with why, from the render) before Left out, and after it "Why each line", a closed fold listing each rendered line with why it is there in the template's own words (11b(e)); the program itself is drawn once, as before. The board's preview card draws the program and not its reasons, so "The preview card" stays a deviation, its built parts now these two more. Compared by the page's own test (tests/test_sdn_switches_v2.py `test_c2780_the_preview_says_why_each_line_is_there_and_every_port_it_takes`), not by new shots. Templates sha256 before: `1eada36050a48925c4b32590bf7ad132cb0f7261158581e58ae633a9b88ef121`.
Compared again 2026-12-28 (C2908): the configure confirm runs as a rollout (the first switch alone, the rest at once once it verified), so the configuring card's wait line says so where it said one after another, and the result card gains one notice, "Not configured: <switches>, never started and sent nothing, because <why>", drawn only when a switch was never begun, in the refusal notice's own shape under the heading where "The job stopped" sits. No board draws a part-way result: a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "SDN › Switches: a rollout's switches never started"); every other region stands. Compared by the page's own test (tests/test_sdn_switches_v2.py `test_c2908_the_card_says_a_switch_never_started_sent_nothing`) and the template's diff, not by new shots. Templates sha256 before: `c1d0c14a67ad342d63d609ccd4f61fd632daf91caf8dedda29e194cfa4f4e5b0`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `22cc4bdff1b03ae4fc1502c13cf5f44a61177f260abe5abfb07e2d4f7035214b`.
Compared again 2027-01-01 (C4738, no link once a row): a "How does this work?" drawn beside each row's control (a lease's Release, a conflict's Exclude, a switch's Verify now and Preview the fix, a policy's Withdraw, a snapshot's Analyse, a store's Move, a device's Pick or Capture, a person's display name, a command's Group again, a line shape's Approve, a message's Known noise) is now one link in the card's or section's head (`how-head`, `card-head-how`), or one line above or below the rows. Nothing else on the screen moves. Templates sha256 before: `6a8235874b8ac46690301c74dc3c95a14112ad58bb7c4040445300eabe1e954e`.
Templates sha256: `d72954cec329333607248a4c8c559525960b4014a8b3ab519e8de2dd634060e9`

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_sdn_switches.html` and `_sdn_of_template.html`, each
place that draws a person (who a configuration's record is by, who confirmed a template, who a
template was committed as) now draws them through the `people` filter, by display name (the
name the person set, else the part of their identity before the "@"), in the same element and
position; no region is added, removed or moved, and no other word changes. Where the board
draws an identity the built screen draws the name, a deviation logged once for every screen
(log: Display names: a person is drawn by display name on every screen). Every other verdict
stands.
Hashed again 2026-11-11 for the operator's work order from the Lab 9 sitting (2026-11-10: "the
capture picker default and re-confirm; 'Differs from intent' says NetBox changed; the OVS
preview shows its transaction and 'already as intended'; Retire on observe devices says what it
does; credential profile slug as a dropdown"). Two regions of `_sdn_switches.html` moved, and
nothing else. **NetBox changed since configured:** a switch whose last configuration held and
was made from an export other than the committed one is no longer drawn as "Differs from
intent": it is a state of its own, with its count in the summary, its group, its choice in the
state filter, and under its badge each of the switch's values that differs between the two
exports (before → after) and each export with the commit that wrote it, or that none of its
recorded values changed, or that which changed is not known (a record kept before origins
were); the regions "Summary", "Groups by state" and "State: NetBox changed" below. **The capture
picker:** it offers the captures of the read the template is confirmed against (the device's
configuration read, or the read the network's earlier confirmation was of), newest first, and
starts on the newest, where it offered the newest twenty captures of any command; no such
capture and saved reads that can't be read are said apart; the region "The capture picker"
below. The Open vSwitch preview was read against the work order and needed no change
(`_sdn_of_config.html` is as compared: its program is the whole transaction, and a bridge that
needs nothing reads "already as intended" and "nothing is sent"). Compared by reading the
template against artboard A and the HTML tests/test_sdn_switches_v2.py's lab renders, with no
new shot; two deviations, logged (the templates before hashed
`b9770db2dc70c3145152fee00463f7a4e80d12096ab05b16315451ebf8e52bc0`).

Hashed again 2026-11-11 for C2996 and C2779 (the operator, 2026-11-10: "arista_eos renders ALL
bound ports in ONE 'bind interface' line ... plus a read-back of the bound set (C2779)"). One
region moved, in `_sdn_of_config.html`: **the preview card's Verify line** ends with what
Verify checks on that switch's family beyond the two checks it always named, each from the
plan (`verify_also`); for an Arista, "; the switch's own show openflow lists the program's
bound interfaces". An Open vSwitch or ArubaOS-Switch plan carries none, and its line reads as
it did. The result card is unmoved: an Arista's Verify now counts three checks where it counted
two, and its program one `bind interface` line where it held one per port (11 lines for the
lab's blank Arista, where the paragraph below says 12). Compared by reading the template and
the HTML tests/test_sdn_switches_v2.py's lab renders
(`test_an_aristas_preview_holds_one_bind_line_and_names_the_read_back`); no new shots were
taken, and no approval-log line is claimed: the words follow the operator's decision, and the
board's revision is the operator's to ask for (the templates before hashed
`af9ed77a948772cfbc22345db884f7a9d1f5595869c51e787235979697e4cc33`).

Hashed again 2026-11-11 for the operator's sitting on the lab's hardware (2026-11-10: "The
configure result table shows headings and no rows. It must list each switch: what was sent,
before -> after per value, Verify's time, outcome; 'already as intended, nothing sent' where
nothing changed", and the result card "must name its source and each value's origin"). Two
regions moved, both in `_sdn_of_config.html`, and one template joined the list
(`_sdn_built_from.html`, the source sentence the cards and History share). **The result card:**
the table is Switch, Sent, Before → after, Verify, Outcome, a table body per switch; Sent is
the line count or "1 transaction" with the lines under "What was sent", or "already as
intended, nothing sent"; Verify is how many checks passed, how long they took and when, each
check's words with the operation's id and the datapath under "Details for the record"; under
each switch a row saying what its program was built from (the NSOT export and its commit as
links, then each value with where it came from). **The preview card:** each switch's "Differs
now" line is a Changes row (each value before → after) and a Values row (the same source
sentence); a switch already as intended says so in one sentence that holds for Open vSwitch
too. Board A's result card draws four columns and no source: the built card is ahead of the
board by the operator's own words, so the board's revision is the operator's to ask for, and no
approval-log line is claimed here. Compared from new shots at 1280 and 1920 of
tests/test_sdn_switches_v2.py's lab (four switches: one sent 12 lines, one as intended, one
Open vSwitch transaction, one rolled back), before and after, and by reading the templates;
no other region moved (the templates before hashed
`ce67305bca404038213e1ee253f4a7e3c401472529a40d5e7016ab9c9580d738`). The large empty block the
"Paused while you review this" note stood in, and the table's inner scroll, were the
stylesheet's (`.held-note`'s flex basis in a column card), not a template's.

Hashed again 2026-11-10 for Lab 9 Objective B2 (board lab9-sdn E): `_sdn_tabs.html` gains
Policies between Apps and Responses (docs/fidelity/sdn-policies.md); the tab row is otherwise as
compared, and no other region moves (the templates before hashed
`bd1cfd4634b39f267e134881ae3e778ada901e4211b79738268711442b42d32b`).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Page head | "SDN (i)" | "SDN · Switches (i)" and the tab's sub-line, as every SDN tab is built | **deviation** (log: Board lab9-sdn A built, 9) |
| Tabs | Controllers, Switches (on), Flows, Apps, Protected, Policies, Responses | Controllers, Switches (on), Flows, Apps, Policies, Responses, one nav for every SDN tab (`_sdn_tabs.html`) | **later** (Protected is an artboard of its own, not built; Policies built 2026-11-10, docs/fidelity/sdn-policies.md) |
| Summary | five counts: marked, connected as intended, configured not connected, differs, seen by the controller not in NetBox | the five, toned as drawn, with "NetBox changed since configured" after differs (2026-11-11) and "not configured" before seen; the export's short hash after | **deviation** (log: Board lab9-sdn A built, 1) |
| Search and filters | search "name, DPID or address", Every state, Every platform | the same three, the state list the four states, the platform list each template's family; a Search button for a page with no script; shot at 1440 (C2911), the bar is three lines: search and state, platform and Search, then the two actions each with its "How does this work?" and the read's age | **deviation** (log: Board lab9-sdn A shot, 1) |
| Configure from NetBox… and Verify now | both, then "read 14:02 UTC, 40 s ago" | both, each busy on itself with its (i); the reader's last read as a stamp that ages | **same** |
| The table's columns | Switch, Platform, NetBox and intent, Controller sees, Switch reports, State, an action | Choose, Switch (with its address), Platform, NetBox and intent (controller:port · version · transport), Controller sees (DPID on the controller, or not in the list), Last configured, State, an action | **deviation** (log: Board lab9-sdn A built, 2) |
| Groups by state | "Differs from intent (1)", "Configured, not connected (1)", "Connected as intended (3)" | the same, worst first, with "Not configured (n)", and "NetBox changed since configured (n)" after Differs for a switch configured from an earlier export | **deviation** (log: Board lab9-sdn A built on for the Lab 9 sitting's interface findings, 1) |
| State: NetBox changed | the board's of-hp-1 "differs from intent" stands for every difference | the badge "NetBox changed since configured" (warn); under it each value before → after between the export it was configured from and the committed one, each export with its commit as a link, and that the switch was not read; or "none of the values recorded for <switch> changed: NetBox changed elsewhere"; or "which of its values changed is not known" | **deviation** (log: Board lab9-sdn A built on for the Lab 9 sitting's interface findings, 1) |
| The capture picker | a capture's select beside a draft template, its contents and default not drawn | the captures of the read the template is confirmed against, newest first, the newest chosen; its hover says which read; with none, the control greyed naming the read to run on Show commands and how many other reads are kept; with saved reads that can't be read, that said instead | **deviation** (log: Board lab9-sdn A built on for the Lab 9 sitting's interface findings, 2) |
| A switch's detail | ▾ on the row, a full-width row: NetBox, Intent, Last configured, Why not connected | the switch's name opens it as a full-width row under the switch (C4561): NetBox (instance, ports, defaults, what is left out), Ports, Driver, Last configured (its record on History), its verify | **deviation** (log: Board lab9-sdn A built, 3) |
| Row actions and the fold | Preview the fix… on a differing row, Verify now on a not-connected row, "show 2" | Preview the fix… on differing and not-configured rows, Verify now on a not-connected row, a checkbox per row, "and N more" past 25 | **deviation** (log: Board lab9-sdn A built, 4) |
| IPv6 | not drawn | "Arista EOS and ArubaOS-Switch take an IPv4 controller only…" under the bar | **deviation** (log: Board lab9-sdn A built, 8) |
| Phone width | not drawn (artboard A is 1440 alone) | each switch a stacked block: its checkbox, its name and address (its detail opening as a block under the switch's, C4561), then Platform, Intent, Controller sees, Last configured and State each under its column's name, then its action; the group headings between, as at 1440 (C2911) | **deviation** (log: Board lab9-sdn A shot, 2) |
| The templates card | ovs, arista_eos, aruba_os_switch confirmed; hp_comware draft with Confirm against a capture… disabled and why | every template that renders, its switches, its status (confirmed by, when, against which capture; or draft and why), the capture picker and Confirm against a capture… in its row, or disabled saying what to read first; "How does this work?" in the head | **deviation** (log: Board lab9-sdn A built, 7) |
| Confirm a template | the capture's select, the template's cited lines beside the capture's sections, the sentence, Confirm <template>, Cancel | the capture named with its hash, the template's lines each with why and its citations beside the capture's whole masked answer, the same sentence, Confirm <template> (busy on itself), Cancel | **deviation** (log: Board lab9-sdn A built, 7) |
| The preview card | "Configure OpenFlow on 2 switches", the export's short hash, each switch's program, Verify, Undo, Hash, Configure 2 switches, Cancel, How does this work? | the same parts; each program in its template's own forms, each value it changes (before → after), the values it was built from with where each came from, its release, defaults, what is left out, its own hash; Not sent with why; Verify's 12 s; the undo folded | **deviation** (log: Board lab9-sdn A built, 5) |
| The result card | "Configured 1 of 2" partial, Switch, Sent, Verify, Outcome; "one commit, two receipts"; Open the record, Back to Switches | the same controls; the table Switch, Sent (or "already as intended, nothing sent"), Before → after, Verify (checks passed, how long, when), Outcome, and under each switch what it was built from; "one record per switch" and that nothing was saved; a rollback's words beside its outcome | **deviation** (log: Board lab9-sdn A built, 6) |
| The callouts | yellow dashed notes | not page text | **same** |

Compared again 2026-12-07 (C2842): `_sdn_switches.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `838b5ea57d02794eca9fe4da3b35cd1b9a21f6d2f85a053c45706f2d77a150e3`.
