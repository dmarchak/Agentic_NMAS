# Fidelity: SDN › Controllers, Flows and Responses (2026-10-27)

**Compared again 2026-10-27 ~09:5x UTC (PHASE8_PLAN 17.1 S8 to S10, S16):** the Responses tab
beside `SdnResponses.dc.html` (1440, 1280 and 390, from the same test's `sdn-responses` shots: one
scan awaiting a person, a loop log line), and Flows again with Add flow…, Edit… and Remove…
(SdnFlowEdit's controls on SdnFlows' rows). The operation card (`_sdn_op.html`, board
SdnResponse) and the flow editor (`_sdn_flow_form.html`, board SdnFlowEdit) are drawn by a
click in place, which the board-shot harness does not shoot (it shoots pages): their regions are
**later**, compared when a click-driven shot exists; their behaviour is held by
tests/test_sdn_ops_v2.py and the v2 walk's provider (tests/v2_context.py `_sdn_operations`).

Boards: `SdnControllers.dc.html` (1440), `SdnFlows.dc.html` (1440) and `SdnPhone.dc.html` (390),
PHASE8_PLAN 17.5 boards 1, 2 and 7, drawn in the agent's copy of the mockups canvas's project
folder and signed off under the Phase 7 mode 2026-10-27 (docs/STANDING_APPROVAL_LOG.md, "SDN
boards S1 to S7"). Their grey notes are notes for the builder, not page text.

Shots: `tests/test_board_shots.py::test_sdn` (`sdn-controllers` and `sdn-flows` at 1440, 1280
and 390 beside their boards; `sdn-phone` at 390 beside SdnPhone; `sdn-responses` at 1440, 1280
and 390 beside SdnResponses, `sdn-responses-suspended` at 1440 and 390 with no board, C2009; `sdn-responses-held` at 1440
and 390 with no board, C2001; `sdn-responses-stale` at 1440 and 390 and `sdn-responses-stale-held`
at 1440 beside SdnResponses' states section, C2003). The data is tests/test_sdn_v2.py's
lab: Default's `lab-controller` answered by Ryu 4.34's captured answers through the real Ryu
driver (one switch, `s1`, its nine captured flows, one meter), its flow intent recorded as a
response would record it (the meter flow, cookie ...0002, recorded; the drop flow in Mercury's
range, ...0001, not; an IPv6 drop, ...0003, recorded and not installed, its hard timeout past),
and `branch-controller` at another address refusing every connection, read twice by the SDN
reader 12 minutes apart. The board's four switches, 61 flows and ONOS second controller are
board data; the capture has one switch, and an ONOS connection cannot be saved (its driver is
not built), so the second controller is a Ryu one that does not answer.
Compared again 2026-10-28 ~18:0x UTC, for one attribute: the incident's "Seen also" list
carries `data-keep` (C472's rule, found by test_live_details_keep in C1999's gate), so an
open list survives a live redraw; nothing drawn moves.
Hashed again 2026-11-08 ~10:3x UTC for C2765, for one argument in three controls: SDN › Apps'
Preview deploying…, the redeploy's preview and Preview a rollback… post to the preview, a reveal
now (it reads the controller host as the person), so `_sdn_apps.html` and `_sdn_app_deploy.html`
carry `gate('reveal')` where they carried `gate('confirm')`. `gate()` draws nothing when `may`
allows the kind (`preview_confirm.control_gate`: "a person's page is byte for byte what it
was"), and a verified person may both, so nothing drawn moves for a person; a service sees the
three drawn disabled with the reveal's reason, as before with the confirm's. Compared by reading
the diff against `control_gate`, with no new shot.
Hashed again 2026-11-08 for C2760 (decision 8, D8-A 4): `_sdn_app_deploy.html`'s plan card
draws each app's compiled start-time config after the files (the region row "C: each app's
start-time config" below) and marks a changed or new config in the set's Files cell; nothing
else moves. Compared by reading the template against artboard C, with no new shot (the
templates then hashed `f996aa466fd13f7e0c4e915154739eecc3d43b8d1b0f9b17acf050be75d38c92`).
**Compared 2026-11-10 ~04:3x UTC for C2904 (Lab 9 Objective 4): SDN › Apps' DHCP steering
card**, beside docs/boards/lab9-sdn.html artboard B's DHCP steering card (self-signed
2026-11-10, docs/STANDING_APPROVAL_LOG.md, "Board lab9-sdn B"), **by reading the template
against the artboard, region by region, with no new shot** (the board-shot harness has no case
for the card's states yet; tests/test_dhcp_steer_v2.py and tests/v2_context.py `_dhcp_steering`
draw each). `_sdn_apps.html` changed only to include `_sdn_dhcp.html` (new, in the compared list
below) under the Add an app as a Draft control, for a network whose devices are NetBox's.
The regions whose names begin "D:".

| Region | Board B | Built | Verdict |
|---|---|---|---|
| D: the card's place | B: a card of its own on SDN › Apps (beside the DNS card, now superseded) | a card of its own, under Add an app as a Draft… and above the controllers | **same** |
| D: the head | B: DHCP steering, the chip "on 5 switches" | the same; "not steered" when nothing is recorded, "can't compile" when the NSOT refuses | **same** |
| D: the server | B: router, address, MAC on switch port n (NetBox Service dhcp, protected) | the same, with the switch's interface name, and "protected: the NSOT's dhcp classes name feature:dhcp-unicast", or NOT protected with why | **deviation** (log: C2904 B 3) |
| D: client requests, server replies | B: the two lines | the same, the requests line naming the hosts and edge switches | **deviation** (log: C2904 B 3) |
| D: IPv6 | B: not covered, DHCPv6 (UDP 546 and 547) is not steered: it floods as before | the same | **same** |
| D: the counts | B: Last hour, requests steered and replies dropped | Counted, the same two numbers since each flow was installed, with the read's time | **deviation** (log: C2904 B 1) |
| D: the actions | B: Edit settings…, Preview steering…, Remove steering…, How does this work? | the same, each preview busy on itself, a compact (i) beside each preview; Remove steering… disabled, its reason on hover, when nothing is recorded | **same** |
| D: can't compile | B: not drawn (the board's card compiles) | the chip "can't compile", the notice saying why and what to do (Export it from NetBox on the NSOT export card, or correct NetBox and export again), and Preview steering… and the settings' Preview… greyed with that reason until it compiles | **deviation** (log: C2995 B 1) |
| D: settings, the preview, a refusal, the result | no artboard for DHCP (the DNS card's settings and preview are drawn) | drawn after the DNS card's: Steer on every edge switch or chosen ones with Preview…; the preview's rows (switch, what, priority, REST body) with Steer DHCP on <N> switch(es); Remove <N> steering flow(s); a refusal with Close; the result per switch | **deviation** (log: C2904 B 2) |
| D: phone width | no artboard | at rest the facts stack, each label over its value (C2858's shot `nsot-export-page-390`, the card unable to compile); its settings, preview and result tables are not shot | **later** for the tables; at rest no artboard to compare |

**Compared 2026-11-08 ~19:0x UTC for C2777 (the operator's decision 8): SDN › Apps' NSOT export
card**, beside docs/boards/nsot-export.html (drawn and counted as signed off under the Phase 7
mode, docs/STANDING_APPROVAL_LOG.md "D8-R 2"), and the Apps tab's two registry notices beside
docs/boards/code-repository.html artboard E ("D8-R 1"), **by reading the templates against each
artboard, with no new shot**: tests/test_board_shots.py has no case for them yet (C2858). Their
states are held by tests/test_nsot_export_op.py and tests/test_code_repo_v2.py, which draw each.
`_sdn_view.html` changed only to redraw the Apps region on `nsot_export` and `code_repo`;
`_sdn_apps.html` only to include the card above the controllers and draw the two notices with
their link. Every other verdict stands. The regions whose names begin "X:" below.
Templates sha256 before: `f996aa466fd13f7e0c4e915154739eecc3d43b8d1b0f9b17acf050be75d38c92`
(C2760's plan card, above; the card was built beside it on `5866d4f6…`, and the two builds
were integrated on main together).

| Region | Board | Built | Verdict |
|---|---|---|---|
| X: the card's place | A: above the controller cards on SDN › Apps | the same | **same** |
| X: at rest | A: NSOT export, committed chip; Committed (hash, commit, when, who, NetBox's version), Holds (each kind's count), Read by; Export from NetBox… with its (i) and what it does | the same lines; the words of what it does on the button's hover | **same** |
| X: none committed, not NetBox's | B: the notice and Export from NetBox… primary; for a network not NetBox's the control disabled, its reason on hover | the same | **same** |
| X: a committed export that can't be read | no artboard | the card says it can't be read and why, and that exporting again replaces it | **deviation** (log: D8-R 5) |
| X: the preview | C: title, the changes chip, This export, The committed one, Goes to, the table by kind with each kind's names folded, the unchanged kinds in one row | the same, each kind with its count now, each fold keeping its state across a live redraw (`data-keep`); This export says "read from NetBox now" | **deviation** (log: D8-R 6) |
| X: the preview's actions | C: Commit the export, Cancel, (i) | Commit the export, How does this work?, Cancel; busy on itself ("Committing…") | **deviation** (log: D8-R 6) |
| X: nothing to commit | D: the words and Close, no confirm | the same | **same** |
| X: refusals | E: NetBox unreadable; the export moved; the committed file moved; Close and Preview again | the same, each naming both values; Preview again primary when something moved | **same** |
| X: the result | F: Export (was), Commit as who and how verified, Changed, Close; Open it on History | the same, with Open History's commits | **deviation** (log: D8-R 7) |
| X: the live redraw | C's note: held while the card is open | the preview, refusal and result cards carry `data-holds-live`, as the deploy's card does | **same** |
| X: the registry's notices | code-repository E: No app version can be listed (the registry's own words) and the folders not registered, each with Open the code repository's card | the same | **same** |
| X: phone width | G: the table stacked, the confirm at the card's foot | the table's cells stack by their labels as the Apps tab's do (`stack-table`, C4697: until this change it was four squeezed columns, "Interface / s" broken, as C2858's shot `nsot-export-preview-page-390` showed), the confirm at the card's foot | **same** |

**Compared 2026-11-10 ~03:3x UTC for Lab 9 B1 (C2903): SDN › Flows' Analyse this network**,
beside docs/boards/lab9-sdn.html artboard I (self-signed 2026-11-10 under the Phase 7 mode),
**by reading the template against the artboard, with no new shot** (shot 2026-12-18, C2914:
the paragraph "Shot 2026-12-18" below): tests/test_board_shots.py had no case for the region then. Its states are held by tests/test_sdn_analyst.py and the v2
walk's `_sdn_analyse` provider, which draw each. `_sdn_view.html` changed only to include
`_sdn_analyse.html` (new, in the compared list) above Flows' filter. The regions whose names
begin "I:" below. Templates sha256 before: `94c428ab196518687ff4258e4c5f6b8109a94c9096d27a844efafc018ed3904d`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| I: the row's place | I: under the tabs, above the two cards | under the summary and granularity notes, above the filter: the same row, the cards under it | **same** |
| I: Analyse this network | I: an AI-marked button | the AI mark (its hover the task, model and cap), the button busy on itself ("Analysing…"), disabled with the reason in place while hosted AI cannot answer, off while no snapshot is kept, with How does this work? | **same** |
| I: the collection's line | I: "5 switches, collected 14:05 UTC · Haiku 5.5 · about $0.003" | the same shape from the latest snapshot (its id, who collected it, links not up, ports down and parts not read on hover), "partly read" when it was | **same** |
| I: Collect now | not drawn | Collect now, busy on itself, with its (i); "Collecting since …" while the job runs | **deviation** (log: Board lab9-sdn I built (Lab 9 B1), 1) |
| I: Trace a packet…, Add a flow… | I: in the row | Trace a packet… beside the filter, Add flow… on each switch, as Flows draws them | **deviation** (log: Board lab9-sdn I built, 2) |
| I: the findings card's head | I: "3 findings", "answered 14:05 UTC · the call · Was this right? Yes No" | the count; answered when, by which model, for whom, "the call" to History; Was this right? the shared control under the note | **deviation** (log: Board lab9-sdn I built, 4) |
| I: the findings table | I: Finding (a severity chip and the finding), Why, Evidence as ids | the same columns; ids the collection's own, an id the snapshot does not hold said as removed | **deviation** (log: Board lab9-sdn I built, 3) |
| I: the check's note | I: "a claim citing nothing is dropped by the check, and the answer says how many were" | the same words with the count and what each dropped one did, and the removed ids and shortened texts counted | **deviation** (log: Board lab9-sdn I built, 7) |
| I: the planted sheet | I: Planted, Found (found or missed), Why; Add a planted issue…, Download the sheet | the same columns; each issue's evidence under its name; Why a field with Save; Add a planted issue… opening its form in place; Download the sheet (Markdown) and "as CSV" | **deviation** (log: Board lab9-sdn I built, 5) |
| I: states the board does not draw | not drawn | no collection yet, collecting, past its bound, couldn't collect, couldn't analyse, a newer snapshot than the answer, the sheet unreadable: each said in place | **deviation** (log: Board lab9-sdn I built, 6) |
| I: phone width | not drawn at 390 | the two cards stack under 900 px and each table's cells stack by their labels under 700 px, as Flows' table does; the trace tool's bar wraps inside its card; shot 2026-12-18 (C2914) | **deviation** (log: Board lab9-sdn I shot, 1) |

**Compared 2026-11-10 ~10:3x UTC for C2913 and C2956: the planted-issue sheet's Edit…, Remove…,
Changes to the sheet and "planted after this analysis"**, beside artboard I as revised that day
(self-signed, docs/STANDING_APPROVAL_LOG.md "Board lab9-sdn I revised for C2913 and C2956"),
**by reading the template and its rendering against the artboard, region by region, with no new
shot** (tests/test_board_shots.py has no case for the region yet, C2914). Its states are held by
tests/test_sdn_analyst.py and the v2 walk's `_sdn_analyse` provider (an issue planted after the
analysis, one corrected and one removed). `_sdn_analyse.html` changed only in the planted card;
nothing else on the tab moves. The regions whose names begin "I (C2913):". Templates sha256
before: `bc6d23f0a8f1a92c62843ec4a978f71a42b797f6080a1c74e758aa9754ffe2c2`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| I (C2913): the card's head | I: "2 found · 1 missed · 1 planted after this analysis" | the same counts from `analyst.tally`; "planted after" said only when one is | **same** |
| I (C2913): a row's Edit… and Remove… | I: two small controls under each issue's evidence | the same, each a `<details>` opening in place under the evidence, kept open across a live redraw (`data-keep`) | **same** |
| I (C2913): the edit form | I: Name, Evidence it should be found by (with its hint), Save changes, (i) | the same fields filled with what is kept, Save changes busy on itself ("Saving…"), its compact (i) to the manual's Correct or remove section | **same** |
| I (C2913): the remove confirm | I: a red-bordered box: the question, what leaves and where the record survives, Remove from the sheet, (i) | the same words in a plain paragraph, Remove from the sheet a danger button busy on itself ("Removing…"), its (i) | **deviation** (log: Board lab9-sdn I built for C2913 and C2956, 1) |
| I (C2913): planted after this analysis | I: a muted chip, its hover when it was planted and when the analysis was made | the same badge and hover | **same** |
| I (C2913): Changes to the sheet | I: "▾ Changes to the sheet (6)", When, Who, What, "3 earlier…" | collapsed, "(6), 1 removed", the newest 20 with the page's stamps, the rest in the downloaded Markdown | **deviation** (log: Board lab9-sdn I built for C2913 and C2956, 2) |
| I (C2913): states the board does not draw | not drawn | Couldn't save or Couldn't remove with the reason in place, an all-removed sheet, the corrected-by hover | **deviation** (log: Board lab9-sdn I built for C2913 and C2956, 3) |

Templates compared: templates/v2/sdn.html, templates/v2/_sdn_view.html, templates/v2/_sdn_answer.html, templates/v2/_sdn_responses.html, templates/v2/_sdn_op.html, templates/v2/_sdn_refusal_kept.html, templates/v2/_sdn_flow_form.html, templates/v2/_sdn_log.html, templates/v2/_sdn_apps.html, templates/v2/_sdn_app_deploy.html, templates/v2/_sdn_export.html, templates/v2/_sdn_app_publish.html, templates/v2/_sdn_app_draft.html, templates/v2/_sdn_tabs.html, templates/v2/_sdn_analyse.html, templates/v2/_sdn_dhcp.html, templates/v2/_sdn_analyse_tools.html, templates/v2/_sdn_snapshots.html
Compared again 2026-11-13 (C3290, the words Python builds): `_sdn_view.html`'s region body and `_sdn_op.html` are drawn under `{% filter times %}` (routes/v2.py), and `_sdn_log.html`'s step words through `people | times`, so each instant the SDN pages' builders write (AUTO's expiry, a declared window, the loop's "until", a hold's hard timeout) is `_macros.clock`'s, in the viewer's kept zone with the UTC instant on hover; modules/sdn/loop.py no longer writes "UTC" after the instants in its lines. The text Mercury sends or writes and quotes whole (an operation's request, a drop-in file, a publish's output) is marked `data-verbatim`, an attribute only. No element moves and no region's verdict moved; compared by the templates' diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `2e46ce31af1de0ed42d3ef4fe46e24414f0365e119dbaa3ca75c681020074885`.
Compared again 2026-11-13 (the operator's approved rule, "money shown as $"): `_sdn_analyse.html`, `_sdn_analyse_tools.html` and `_sdn_responses.html` draw each estimate, per-call cap and call cost through the `usd` filter (`modules.money.usd`, an exact amount: four places when it is no whole number of cents, as before; cents alone otherwise). No element moves and no region's verdict moved; compared by the templates' diff, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Money through one formatter"). Templates sha256 before: `ba02b27553de4ce36edb1e5eb9eb3ff02f9d31d73b79afab7110cdddcbc08944`.
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; 7b0bb884, C3890, "Mercury sets no AI size limit of its own"): `_sdn_analyse.html`'s estimate hover and `_sdn_analyse_tools.html`'s button and estimate hovers say a call "typically costs" its measured amount and "the spending limits stop it", where they said each call was "capped at" it; nothing drawn moved. Shot again from this tree (`sdn-controllers`, `sdn-flows`, `sdn-flows-answered`, `sdn-flows-lost`, `sdn-phone`, `sdn-responses` and its held, stale, suspended and watching states, `sdn-settings` and `sdn-settings-edit`, at 1440, 1280 and 390 where the test takes them; tests/test_board_shots.py's `test_sdn` and its neighbours) and read region by region against this record's verdicts: every region's verdict stands. The boards are the canvas's, not on disk, so they were not re-shot. The Analyse button's own hover still says "One recorded AI call …, capped" (registered by the debt pass with the same words elsewhere). Logged once (docs/STANDING_APPROVAL_LOG.md, "AI cost words: a call's typical cost, not a per-call cap"). Templates sha256 before: `5fd6e8ef7b92a3a1a63d6f2678f1aa5ccc49c6b8942ab966e3295ec6e18ad655`.
Hashed again 2026-11-23 for the merge of merge/kit-into-main onto overnight/gui (40e88747): `_sdn_view.html`, `_sdn_responses.html`, `_sdn_op.html`, `_sdn_flow_form.html` and `_sdn_analyse_tools.html` now hold both sides' changes, each side's compared on its own branch (overnight/gui's 2026-11-18 paragraph above; the Lab 9 kit's 2026-11-19 and 2026-11-20 paragraphs below); this merge resolved no hunk in these templates by hand (the kit's merge into main, 2bef4689, resolved `_sdn_op.html`, `_sdn_responses.html` and `_sdn_analyse_tools.html` hunk by hand, each listed in docs/handoff/decisions-2026-11-22.md). Compared by the templates' diff against those paragraphs, not by new shots: the shots of the merged tree are owed in the full pass (docs/FAST_LANE_DEBT.md, skip mode). Templates sha256 before: `21f8b4c4acb3951da5a7c0f234418843904b3fc3d3b01273bdb24b466899f193`.
Compared again 2026-11-24 (C2820's survey, item 15, the human-readable pass): `_sdn_responses.html` draws a switch by its name where it drew its datapath id as the text (the incident's and the watched row's Detected lines, the watched row's heading, every "Seen also" entry and "the response at …"; `w.switch`, `s.switch`, `r.switch` from `sdn_ops_page.switch_namer`, the datapath id on hover and as the text only when nothing names it), and the catalogue action by its label where it drew its key in monospace (the Proposed line, "<label> on <switch> (risk low)", and the AI's recommendation, "(Mercury's action: <label>, its parameters checked against the evidence)", each key on hover). No element moves and no region's verdict moved; compared by the template's diff against this record's verdicts, not by new shots (the boards are not on this machine; the shots of the tree are owed in the full pass, docs/FAST_LANE_DEBT.md). Logged once (docs/STANDING_APPROVAL_LOG.md, "C2820 item 15: SDN › Responses names switches and actions in words"). Templates sha256 before: `a891966b44581c2431f98e1bcf45fb964988bee08ff0d579209d2cc5caaa973f`.
Compared again 2026-11-24 (C2820's survey, items 32 and 34, the human-readable pass): `_sdn_responses.html`'s stage line on the Mode card says AUTO is turned on only on a network marked lab "until Mercury is cleared for production use", where it named "the AUTO production-readiness gate"; its link to the stage is unchanged. Words only: no element moves and no region's verdict moved; compared by the template's diff, not by new shots (the boards are not on this machine; the shots of the tree are owed in the full pass, docs/FAST_LANE_DEBT.md). Logged once (docs/STANDING_APPROVAL_LOG.md, "C2820 items 32 and 34: no register or plan code in Settings' words"). Templates sha256 before: `88e2cd9194367b1807b72191802c92ad86667c9e7a760d1f0e30c6efed3f279a`.
Compared again 2026-11-24 (C4234, no screen names a register row): `_sdn_apps.html`'s Config line says "the compiler is not built yet", where it named "(C2760)", and `_sdn_app_publish.html`'s Not checked yet line "(after Nov 30)", where it added "; C2728". Words only: no element moves and no region's verdict moved; compared by the template's diff, not by new shots (owed in the full pass, docs/FAST_LANE_DEBT.md). Logged once (docs/STANDING_APPROVAL_LOG.md, "C4234: no screen names a register row or a plan section"). Templates sha256 before: `38665bbbf95793b26f25ceff0851c10907b7683913f4f95de457b691c315be2e`.
Compared again 2026-11-24 (C4031): `_sdn_analyse.html`'s Analyse this network hover says the
call is held to the spending limits where it said "capped" (no call has a cap of its own since
7b0bb884); a hover's words only, no deviation. Compared by the template's diff, not by new
shots. Templates sha256 before:
`98de6884feea21df799badc173811b09818462a1f20b10afb6e48c15f7d10c6b`.
Compared again 2026-11-24 (C3601, an app's deploy reopened from In progress): `_sdn_apps.html`
draws one empty placeholder above the receipt, only when the tab is opened with `deploy_job`
(In progress's link to a deploy started and left), that loads the deploy's own card (its
running steps, then its result) from the route the confirm's card already polls. Nothing is
drawn at rest; no region's verdict moved. Compared by the template's diff and
tests/test_sdn_apps_v2.py's `TestInProgressListsADeploy`, not by new shots (owed in the full
pass, docs/FAST_LANE_DEBT.md). Templates sha256 before:
`cfebd8759fe7fa6086e104988ee8f97f4bb710e1e6db305f082d90062a4c5a39`.
Compared again 2026-11-26 (Stage 5 step 6): on the Apps tab, a network with no committed export draws no red "controller hosts can't be listed" notice under its export card, which already says so and offers the export; an export that cannot be read still draws it in red. Shot in Firefox at 1366. Every region's verdict is unchanged; one deviation logged (Stage 5 step 6: SDN › Apps says a missing export once). Templates sha256 before:
`765bce0909f2b362306abf900b3b95ffea9cdbd07298826e4c7c5023167e7fda`.
Compared again 2026-11-26 (Stage 5 step 6): a background read not read yet, or whose stored value cannot be read, says so in one set of plain words on every page (`not_read_yet`, `read_unreadable` in _macros.html: "The DHCP server has not been read yet. Mercury reads it every 5 minutes, and this fills itself when it has."), where each page named its reader and a product. No region moves; every verdict is unchanged. Templates sha256 before:
`e54aaf49e444249a96576911317fc7f77be8c365212801900fb1b1cbd039ce99`.
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`3fd260db1682735958606af7180bf1fb44a85f92051026626d737f08bb0bccb9`.
Compared again 2026-11-27 (Stage 5 step 6, the survey's rank 6, each fact once): at rest on a network whose devices are its own list, the NSOT export card's notice says why no export can be made in Settings' words ("its own list", never the source's key 'local') and no disabled Export from NetBox… repeats it; Add an app as a Draft… says why it cannot run once, on its disabled button, not again on the line under it; both at rest are sections with no box (C's document), a preview or form opened in their place keeping its box. Shot at 1366 in the suite's world (Lab: no export, no code repository). No other region moves. Templates sha256 before:
`4cbb4eed3c531d31b04d5078eb81240fe25c63721213800d99b63c1351aac644`.
Compared again 2026-11-28 (C4295, Stage 5 step 6's plain language): SDN › Responses draws the default mode in words, never "HITL": the summary's "mode: A person confirms", the Mode badge "A person confirms" (AUTO's kept), a card's Mode line its decision's words ("A person confirms this one: …"), AUTO's off sentence "a person confirms each response again"; the words from one place (`modes.PERSON_WORDS`, `THIS_ONE_WORDS`, `AWAITING_WORDS`, `BADGE`). No region moves; every verdict stands. Templates sha256 before: `f2850f6038603863e9a3612324a892e972da00fe3d57efd44867589b469e7682`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's SDN line: "make the banner the sentence under the title"): on Controllers, Flows and Responses, a network with no controller is said in the page's sentence under its tabs (`doc-summary`), with the same words and links ("No SDN controller is connected to this network. … Add one in Settings › Integrations."), where a muted box held them. The Empty state region's words, links and "nothing else" are the board's; only the box goes (logged: "SDN's no-controller sentence"). Templates sha256 before: `11e7e295bed7006a07694bd45934fea6e8d18b4947561dbae62f44eb13adaa83`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's Responses line: "unbox Incidents and Mode"): SDN › Responses' sections (Incidents awaiting a person, Link failures, Mode, The loop, Detection rules, What each switch can do) are drawn with a rule above each and no box (the stylesheet's `#sdn > .card.sdn-incs, …`); a response's preview keeps its card; the templates are unchanged, so their hash is too. Every region's content and order unchanged; the board's card frames are the deviation logged ("SDN › Responses as sections").
Compared again 2026-12-10 (the register review, C2920's note): `_sdn_apps.html`'s Config line draws what the compile step compiles for the chosen version, from its manifest (`app_config.config_words`: each compiled key with its per-switch roles and its egress addresses, or that it declares neither), where it said "the compiler is not built yet" after C2760 built it. Words only, in the same place; no element moves and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `4d044ccde3c81911da94d06f34201917e96c0165247c01fde7b96aaf80c249ae`.
Compared again 2026-12-10 (C3926, an app's run starts it as ryu-manager does): `_sdn_app_publish.html`'s Run its tests answer gains a danger notice in the failed notice's place, "It did not start: its N tests passed on Python 3.5, and ryu-manager could not start it: <the start's words>", with the output's last lines under it as a failed run has; a passed run's notice adds "It started as ryu-manager starts it: <the apps started>." after its sentence; the preview's Its tests line says "did not start" in place of the failed counts for such a run; `_sdn_apps.html`'s Draft line says "its tests passed and it did not start as ryu-manager starts it" in the failed run's place. Words only, in the existing notices' places and kinds; no element moves and every verdict stands. Compared by the templates' diff, not by new shots. Templates sha256 before: `c2aaf90a10dc661766a9c38d20ddd71785bb37e6d5a40f783b2cb9006284b062`.
Compared again 2026-12-10 (C3930, a deployed app's own flows): SDN › Flows' notice of refused flow owners says "Correct the config context in NetBox, then Export from NetBox…" only when a NetBox entry (or the export) was refused, and "An app's range comes from its manifest's owns_flows: correct it in the app's code, then deploy that version on SDN › Apps." when an app's range was; an app's flow is drawn in the external row's place, kind and badge, its words naming the app and version. Words only, in the existing notice; no element moves and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `5348592a434ca5c4de86ebae091568540c988e70dff9496ebe050c7b153d9b3f`.
Compared again 2026-12-15 (C3290, the viewer's zone): `_sdn_analyse.html`'s and `_sdn_analyse_tools.html`'s "Couldn't analyse …", `_sdn_responses.html`'s classified line and `_sdn_op.html`'s "Classified:" draw their words through `times`, so a moment they say in UTC by name (the AI gateway's usage-limit refusal; `routes.v2.UTC_IN_WORDS`) reads in the viewer's zone by the one clock, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `e09d0b5e222f84d46b2844fda77bbe4c6aa32672dcece5d025980a32f44e0409`.
Compared again 2026-12-16 (C4234, no register row in a screen's words): `_sdn_responses.html`'s watched rows say why a stream is not called a flood, and that AUTO never acts on a scan-rule answer, without their register codes, and the "Decided in code with no AI call" hover drops its code too. Words only; no element moves and every verdict stands. Compared by the template's diff and tests/test_sdn_watch_propose.py, not by new shots. Templates sha256 before: `4dfad8cc8429880bb00123a25d569b42f2adabb4a0d934c7914700ad91541d71`.
Shot 2026-12-18 (C2914, the "I:" regions): tests/test_board_shots.py `test_sdn_analyse` shoots SDN › Flows on tests/test_sdn_analyst.py's world (one collection kept, three planted issues, one answer whose one finding cites the collection and whose second the check drops; hosted AI allowed, no key set, so Analyse draws its not-available reason) at 1440, 1280 and 390, board lab9-sdn's file beside it, and the regions are compared again with artboard I. Every "I:" verdict stands against the shots but two, changed here: (1) the findings card's head said the model by its id, "answered just now by claude-haiku-5-5", where the collection line names it "Claude Haiku 5.5"; the head and the couldn't-analyse notice of both answers (Analyse this network's and the trace tool's) say the model by name through `model_words` (`profiles.MODELS`' words), its id on hover (tests/test_sdn_analyst.py `test_the_answer_names_its_model_as_people_do_its_id_on_hover`, red before); (2) the trace tool's bar (the Prompts list, as wide as its longest pair, the AI mark, Analyse with the trace tool and its How does this work?) did not wrap: its link ran past the card at 1440 and the page was 2332 px wide at 390; the bar wraps and the list fits the card now (`test_the_trace_tool_s_bar_stays_inside_its_card_at_every_width`, at 1440 and 488, red before). "I: phone width" is shot now, a deviation logged. Also seen, not changed: each planted issue's Why field shows its placeholder cut ("why it was found or misse") at 1440, the field narrower than its words. A missing space between two attributes of the trace tool's button (`data-op` and `hx-disabled-elt`) is put in. Templates sha256 before: `22e1fd92e1d7e8b117e52cdde36f25d17c72874d6d96418ab90f8e937f21d7f1`.
Compared again 2026-12-18 (C4562, "Human-facing means human-readable"): hover only: a response the AI classified says on its AI badge's hover which model classified it by name ("Claude Haiku 5.5", the `model_words` filter), where it said the model's id. Nothing drawn moves; no region's verdict moved. Compared by the template's diff.
Compared again 2026-12-18 (C4569, the Lab 9 demo rehearsal's fixes of 2026-12-01 brought to main from the kit's branch): the region carries `data-count-new` and `data-new-noun` on Responses only, so a new incident the live merge draws out of sight while a card is open is counted in the page's existing fixed note, "1 new incident · Show" (static/js/nmas_v2.js); nothing the board draws moves, and the note is the live merge's own control (C2810), not a region of the board. Verify the reroute's hover says what it traces now (C4402), each pair delivered before the failure, a host whose own port is down left out; the words only, nothing drawn moves. Every verdict unchanged. Templates sha256 before:
`0c614aa674b4313ae082cfb55ce38efb6f38cc040eb104cdaba43f1799673164`.
Compared again 2026-12-19 (C4400): `_sdn_snapshots.html`'s rows gain an Analyse column: on a snapshot whose seal holds, the region's two presses (Analyse, With the trace tool), each with the AI mark and its estimate on the hover; on any other, words saying why neither is offered. Board I draws no list of kept snapshots, so no region moves; the deviation is one line in STANDING_APPROVAL_LOG.md. Compared by the template's diff and tests/test_sdn_snapshots.py, not by new shots. Templates sha256 before: `a03e6016fddd2394bcd22a710dfd0040e849242ba312e56921e868943619320d`.
Compared again 2026-12-19 (for one sentence: the Mode card's line while AUTO is off says when Mercury turns AUTO off by itself (C2011); when it has, the card's own line says so, where it said an expiry. No region, control or colour changed.)
Compared again 2026-12-19 (for one state: while self-healing is stopped everywhere, the Mode card draws the notice it draws for a network not marked lab, in the same place and colour, saying the same switch suspends AUTO and where it is resumed (C2016).)
Compared again 2026-12-19 (for the Declared hosts card, between Mode and The loop, in the Mode card's form: a heading with its two counts, one table, two folded forms; and, on a response against a host never targeted, a warning and one required field above Send (C2010, C2019, C2262; STANDING_APPROVAL_LOG.md). No region the board draws moved; the card is an addition the board does not draw.)
Compared again 2026-12-19 (C2012, C2013: the Mode card gains two folded forms and one table, each drawn with the card's own rows, fields and buttons: "Start a dry run…" (minutes and a reason; while one runs the card says Dry run, counts what AUTO would have sent and how often a person's answer agreed, and offers End the dry run) and "Rules AUTO may answer" (rule, who approved it and when, Withdraw; under it "Approve a rule for AUTO…"). An incident names what the dry run would have sent. These were not on the board: the dry run and the approvals are PHASE8_PLAN 17.7's items 3 and 4, listed for the operator's design review in section 19. The folded forms of this card and of Declared hosts stay open across a live redraw (`data-keep`). No other region moves; every verdict stands. Compared by the template's diff and `tests/test_sdn_auto_rules.py`, not by new shots.)
Compared again 2026-12-19 (C2262, two attributes: each rule's tick box on Expect activity from a host… carries its own key, so a live redraw keeps a person's ticks on the rules they ticked. Nothing drawn changes; every verdict stands.)
Compared again 2026-12-19 (C2015: the Mode card gains one more folded line in the card's own form, "What each rule did in the last 90 days", a list of one sentence a rule (put to a person, confirmed, dismissed and why, answered by AUTO, not verified, refused by the check), with the sentence an approval was made on under its rule; and one sentence under Approve the rule. Compared by the template's diff and the HTML tests/test_sdn_auto_rules.py draws, not by new shots: deviation (log: an approval is the rule's review))
Compared again 2026-12-19 (C4588: the Detection rules table's Scan row now reads "distinct destination ports per source over the window, or as many hosts tried on one TCP port", its threshold "ports or hosts" where it read "ports". Same row, same columns; nothing else of the card moved. Compared by the template's diff, not by new shots: deviation (log: the Scan row names a sweep of hosts))
Compared again 2026-12-19 (C4589: the Detection rules table's Scan row adds "or as many ports tried on one host by several sources". Same row, same columns, the same figure; nothing else of the card moved. Compared by the template's diff, not by new shots: deviation (log: the Scan row names a scan shared among sources))
Compared again 2026-12-19 (Compared again 2026-12-19 (C1995): `_sdn_responses.html` gains one card, What each switch shows, between The loop and Detection rules: a sentence counting the switches that hide a scan, a table (switch, flows, what its flows name, the scan rule, busiest ports folded) in the page's own table, badge and faint styles, and Download JSON beside its title. No artboard draws it; logged (docs/STANDING_APPROVAL_LOG.md, 2026-12-19). No drawn region moves but by the card's height, and every verdict stands. Compared by the template's diff and tests/test_sdn_collection_view.py, not by new shots.)
Compared again 2026-12-20 (Compared again 2026-12-19 (C3010, the last bare datapath ids): `_sdn_responses.html`'s link-failure card says each switch by its NetBox name (the heading's two ends, and "on <switch> port N" behind each host), and `_sdn_view.html` says by name the switches a Controllers card lists, a meter's switch and the granularity note's; the datapath id moves to the hover and is drawn only where nothing names the switch. Words in the places the boards draw a DPID; no region, control or colour moves. Compared by the templates' diff, not by new shots. Every verdict stands.)
Compared again 2026-12-20 ((C2982): `_sdn_view.html`'s controller card gains one line, Host clock, between Version and Cluster role, in the card's existing two-column list: "agrees with Mercury's", or how far off in bold with both times faint beside it, or "not known (its answers carry no time)". Board SdnControllers draws no such line; a deviation (log: "C2982, Host clock on the controller card"). No other region moves; every verdict stands. Compared by the template's diff and tests/test_sdn_host_clock.py, not by new shots.)
Compared again 2026-12-20 ((C1913, the shared operation card): `_sdn_op.html` draws one more kind, a committed policy withdrawn or put back from SDN › Policies, headed by what it does and the policy's words, with one line under the heading; a flow's, a response's, a re-apply's and a new policy's cards read as they did, and no region's verdict moved (docs/fidelity/sdn-policies.md has its shots))
Compared again 2026-12-20 (C3163, C1913: an SDN app's deploy draws its steps in stages, a rollback that was never needed said as skipped; the policies' one operation card names a committed policy by its words under a short heading. No other region moves. Compared by the templates' diff, tests/test_sdn_apps_v2.py and tests/test_sdn_policy_standing.py, not by new shots.)
Compared again 2026-12-20 (Compared again 2026-12-20 (C2973): SDN › Apps includes the Hosts found card above the NSOT export on a network it covers (its own record, docs/fidelity/sdn-hosts.md). No other region moves; compared by the diff of `_sdn_apps.html` and the shots of tests/test_board_shots.py `test_sdn_hosts`.)
Compared again 2026-12-20 (C2766: an app's /health is read by the SDN reader, so SDN › Apps' /health column draws the stored read where it drew "not read"): `_sdn_apps.html`'s /health cell carries a `title`, an attribute only, naming when its /health was read and since when it has not been OK; the cell's badge and words are as artboard A drew them. Nothing drawn moves; every verdict stands. Compared by the template's diff and `tests/test_sdn_app_health_attention.py`, not by new shots. Templates sha256 before: `9b3892c8e3c3c3c9a89b0dfaeeb0fc9b08c9276fa616c4aa4c0aee264a191d79`.
Compared again 2026-12-24 (C2959): `_sdn_analyse.html`'s Remove… confirm on a planted issue gains one optional field, "Why remove it", above its Remove button; a reason given is kept with the removal and drawn under Changes to the sheet ("removed “…”, because “…”"). No board draws Remove…'s confirm; a deviation (log: "C2959, a removal's reason"). No other region moves; every verdict stands. Compared by the template's diff and tests/test_sdn_analyst.py, not by new shots. Templates sha256 before: `3412f97d5cf758a143cd6617808b9a6834214c1c48a9fa12c090797d4260b9e5`.
Compared again 2026-12-24 (C1984): `_sdn_responses.html` draws a response's own Preview only when it proposes an action; one kept with none (its network's response policy unreadable when it fired) drew "Preview the …" with no action named, beside the notice saying none is proposed. The notice and the rule's other choices are drawn as before. No region moves; every verdict stands; compared by the template's diff, not by new shots. Templates sha256 before: `35356e83eea403c6cd405ad4c23f44f09eb71d07777ad1a25833832d8ba92153`.
Compared again 2026-12-24 (C4538): a recorded time the page drew raw, an ISO UTC string, is now drawn through clock (the viewer's zone, UTC on hover); the same words in the same place, nothing else moved. Templates sha256 before: `c532e3fb1870a1549a69b430b8cd8aee04a92948cc7f56ad69b3692ed581be0d`.
Compared again 2026-12-24 (C2958): the planted store keeps the newest removed issues and the newest changes to the sheet, counting the oldest it no longer keeps, so Changes to the sheet's "earlier" line says "every change kept is in the downloaded sheet", and once the bound is reached one muted line under it says what is no longer kept ("No longer kept: 1 older removed issue (past the newest 200 kept) …"), in the card's existing muted style. A sheet under the bound draws nothing new. No region moves; every verdict stands. Compared by the template's diff and tests/test_sdn_analyst.py, not by new shots. Templates sha256 before: `fa8b25f1c7116f8c1974ee2d151fb7b4d0ed5c9728015b722032e3bf1eaf6207`.
Compared again 2026-12-24 (C3039): the operation card's `refusal_kept` macro moved, unchanged, to `_sdn_refusal_kept.html` (now among the templates compared), so DHCP steering's refused card draws the same sentence when a preview the protected set refused was recorded, not recorded, or could not be; `_sdn_dhcp.html`'s refused card gains that one line under its refusal, as an operation's refused card has it. No other element moves and no region's verdict changes; compared by the templates' diff and the HTML tests/test_dhcp_steer_v2.py and tests/test_sdn_refusals.py draw, not by new shots.
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work (tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `322f493c7781b5629b0b9f688fd1fb8cb0a1e15eae6e8d65470d188f85022931`.
Compared again 2026-12-25 (C1102): each submit button of this screen's GET forms (its Shows and Search) is busy on itself while its answer is out, with its own busy words ("Showing…", "Searching…"; tests/test_v2_busy_on_itself.py `test_c1102_every_get_form_s_submit_declares_its_busy_words`); busy words show only while an answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `dabfdb4164eb78a827def6fc1564f888472991915cd58e593f2b7fe2f024d59e`.
Compared again 2026-12-25 (C4658): the flow table, Analyse's tables, the kept snapshots' table and Apps' tables carry `stack-table`, the one phone-width shape of every stacked table, where each drew a copy of its block; below 700 px their labels are 80 px with a 6 px gap (were 76 px, Apps' 96 px kept as its own), nothing else moves, and nothing at desktop width. Every verdict stands; compared by the template's diff (a class) and the stylesheet's. Templates sha256 before: `b0f911cbddb03ebdcf68ad9f2cef9f98fac02b83e3382184b29818c02a2486fe`.
Compared again 2026-12-25 (C1974): a controller card past twelve switches ends "and N more: all M on SDN › Switches, counted by state, with search and filters", linking SDN › Switches for the network, where it linked Flows; the twelve named switches and their links are unchanged. Words and one link's target; nothing moves (logged: "C1974"). Templates sha256 before: `411528e2a7350fab96539c03a7af7463a04839a43835daafbc0310ba7c7820ac`.
Compared again 2026-12-25 (C4514): an app's /health cell on Apps gains a closed "What it says (N fields)" below its badge, opening every field the app's /health answered beyond ok and its problems; the badge, its words and its hover are unchanged, and nothing else moves (logged: "C4514"). Templates sha256 before: `1cf63477e74662940731f9d80e29e68391bff314b7e0418233897abb3743e7af`.
Compared again 2026-12-25 (C4514, the row keyed): an app's row on Apps carries `data-key` by its controller and app, and each controller's apps table by its controller, and What it says carries `data-keep` by the same, since its /health cell now holds a part a person opens, so a live redraw keeps it open on its own row (C2842, C472); attributes only, nothing drawn moves. Templates sha256 before: `7aaf1be1b7cdfaf2c9b24977b488c37f98e95768e77126bb42cba5848bf1644b`.
Compared again 2026-12-25 (C4143): Flows' granularity note is drawn once for every switch it applies to ("Flows on s1, s2 match L2 only (…): …", each switch by its name, its datapath id on hover), where it was drawn once per switch, five alike on one network; its words are the coverage's own as before (a deviation, logged in docs/STANDING_APPROVAL_LOG.md "C4143"). Nothing else moves. Templates sha256 before: `8da5574731d9642a0e71d07f80b2b87ad6780306eec434130ed4b67aeecc7f95`.
Compared again 2026-12-25 (C2257): on Flows, a record of Mercury's whose flow expired at its own hard timeout is no row of the switch's table ("Mercury's, expired … nothing to do" stood for months); under the switch, one line counts them ("N of Mercury's flows on it expired at their hard timeout, as set: nothing to do, so not listed; Mercury's flow-intent records keep each"). A missing or not-judged record is a row as before; nothing else moves (logged: "C2257"). Compared by the template's diff and tests/test_sdn_v2.py, not by new shots. Templates sha256 before: `cd4491784566155bb9ee3c6d978ec8abdb95cb5c52aa82753e7db154b2bf6a1d`.
Compared again 2026-12-25 (C2052): on Responses the stale notice's Reload carries the log's run the region drew and follows the page's address (`data-reload-here`), into which the run picker now puts its run, so Reload opens the run a person was reading; the notice's words, place and control are as before, so no region's verdict moves. Compared by the template's diff and tests/test_sdn_log_live.py in a real browser, not by new shots. Templates sha256 before: `f58695d859e492761f6a742b9c72da71439c9543c0c51ca58e25e41f3843a156`.
Shot 2026-12-28 (C1999's three fidelity shots): tests/test_board_shots.py `test_sdn` now also shoots `sdn-responses-ingress-unknown` (the flood's incident opened, its ingress not told: the topology not read) and `sdn-responses-filtered` (the table searched for the flood's IPv6 source) at 1440 and 390 beside SdnResponses, and `sdn-attention-incident` (Home's Needs attention with both incidents) at 1440, 1280 and 390; compared region by region with SdnResponses' "incident table's other states" section. **Ingress not told:** same: "Proposed at:" where a known ingress reads "Ingress:", the reason the topology gives, and the switch that saw it proposed. **A filtered table:** same: "Showing 1 of 2 incidents, matching …" with Show all, the severity chips kept above. **Needs attention:** one row per incident, never per detection, WARNING for an unclassified one, its title naming the rule, the source, the network, how many switches and that it awaits a person, as S3 draws it; S3's inline record and its "Open the incident" button are drawn as board NA-R (2026-11-01, approved, which redrew every Needs attention row) draws a row: the title, its age and Open…, the record one level down. At 390 each incident is a stacked block and nothing scrolls sideways; the tab strip scrolls, and the chosen tab, Responses, starts out of view (registered, C4682). The shot test's AUTO step approves the rules first, as AUTO has needed since C2013 (it stopped there before, so none of its later shots were taken). No template changed. Templates sha256 before: `d4cde27072d43204ea914e020a2812e5da55afa4b8b40ceb0139163d48701855`.
Shot 2026-12-29 (C2941, board F's link card, capability matrix and run-for bound): tests/test_board_shots.py `test_sdn_links_and_caps` shoots `sdn-links-caps` (Responses with a link-down incident under HITL and one rerouted under AUTO, the seven-switch capability matrix and the loop's run-for bound, planted as tests/test_v2_context_is_drawn.py plants them) at 1440, 1280 and 390 beside the board; compared region by region. **The link cards:** same: the link named by its two ends, the reroute proposed (HITL) or done and verified (AUTO). **The capability matrix:** same: one row per switch, each column a capability, "When it cannot" saying what Mercury does instead. **The run-for bound:** same: "every N s, run for …" on the loop's line. The sections stand unboxed, as every SdnResponses section was accepted. One defect the shots showed, fixed in this change (C4686): the loop's two labelled fields ran together ("every 10 srun for"); and the detection rules' first column broke a rule's name inside a word at 1440 ("Unauthoris / ed flow"), fixed in this change (C4687, CSS only). At 390 the matrix scrolls inside its own box and nothing else does. No template changed.
Shot 2026-12-29 (C2952, Flows' Analyse with the trace tool): tests/test_board_shots.py `test_sdn_analyse_tools` shoots `sdn-analyse-tools` (the card answered: its findings, its tool calls each with its short answer, and the comparison with the baseline) at 1440, 1280 and 390 beside the board's "I (B4):" regions; compared region by region: the findings, the tool calls and the comparison as the regions list them (**same**). One defect the shots showed, fixed in this change (C4685): a trace's answer too long for its line was cut mid-word with no mark ("and may i"); it is cut at a word with "…" (`modules.cut.cut`). No template changed.
Shot 2026-12-29 (C2858, the NSOT export card): tests/test_board_shots.py `test_nsot_export` shoots `nsot-export` (Default, NetBox's, none committed) at 1440, 1280 and 390 beside board nsot-export, `nsot-export-preview` (Export from NetBox… pressed, the preview in the card's place) and `nsot-export-committed` (the preview confirmed through the operation as a verified person) at 1280 and 390; compared with the X regions above. **None committed (B):** the notice and Export from NetBox… primary: same; the card is a section with no box at rest where B draws a box (logged: "Stage 5 step 6: SDN › Apps says each reason once"). **The preview (C):** title, the changes chip, This export, The committed one, Goes to, the table by kind with each kind's names folded, the quiet kinds in one row, Commit the export, How does this work?, Cancel: same (the actions as logged, D8-R 6). **At rest, committed (A):** Committed, Holds, Read by, Export from NetBox…: same; Holds counted one of a kind in the plural ("1 services"), fixed in this change (C4690). **Phone width (G):** the table did not stack, fixed in this change (C4697; the X: phone width row). The shots also showed In progress counting each preview "failed", fixed in this change (C4689), the DHCP steering card still boxed at rest (C4695, registered) and long disabled reasons wrapped inside their buttons (C4694, registered).
Compared again 2026-12-29 (C4690, C4697): `_sdn_export.html` names one of a kind in the singular on Holds, and its preview's table carries `stack-table`, its quiet row's two cells labelled ("Kind", "Change"), so it stacks by its labels below 700 px; nothing else moves. Compared by the shots above and tests/test_nsot_export_op.py. Templates sha256 before: `d4cde27072d43204ea914e020a2812e5da55afa4b8b40ceb0139163d48701855`.
Compared again 2026-12-29 (C4695, C4694; the stylesheet only, no template changed): the DHCP steering card at rest is a section with no box, as the NSOT export and Add an app as a Draft… above it are (the logged Stage 5 step 6 rule), its preview keeping its box; and a refused control draws its reason after its name from the button's left edge, the name on one line, a long reason wrapping under it. Compared by `test_nsot_export`'s shots again (its at-rest check: both cards' left border 0 px) and tests/test_v2_layout_in_a_browser.py `TestARefusedControlReadsAsASentence` at 390. Templates sha256 unchanged.
Compared again 2026-12-29 (C1866): on Responses, Detection rules' Flood row says the rule judges a port's received packet rate, what its host sends, and that its outgoing traffic is not judged. Words in one cell only; no element, control or colour moves and every verdict stands. Compared by the template's diff, not by new shots; logged (docs/STANDING_APPROVAL_LOG.md, "C1866"). Templates sha256 before: `a4c86c4ba19c71ac7dbf5340fdf292833a5510c2ebf0a73f33db2869e1dea62a`.
Compared again 2026-12-30 (C3028): the controller app deploy preview's Unit line names the read it came from as it is now sent, `systemctl show --no-pager -p User -p ExecStart`. Words in one monospace span only; no element, control or colour moves and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `169adacc7f25c0a94004dd9cbdbddc918a27389136d8bf28d1906884f83377c7`.
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `b6f781ed9d8bd1ae6a2ed06344d92ae43f67906c3c47d29dc682bbd0d2636012`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `6af78303cfc1e346ecee77e72dba1f900b6fb6ec789dbee5af5e00777959567a`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `9a2de70816ad570ff0f82871d1d1c9df4b27369e57e33ff3ec1618eb951e3a49`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `2c0da5427f52396d4a529dae839a44bb7f3fb951f2aebe34ae1a6741d0356b41`.
Compared again 2027-01-01 (C4738, the moved links wrapped): a link moved into a card's head sits in its own `card-head-how` span, and one heading a card's rows or controls (a DHCP section's, an SDN responses card's, the coverage legend's, the NetBox tab's limits line, the re-apply statement, the save result's heading) in a `how-head` span, where the browser reads it as a head's link, not as the control beside it. Nothing moves on the screen. Templates sha256 before: `1652a4d1fe304f92fd1b3cf98a3b485f1d09afcea0c215c9f9b0adb87a557691`.
Compared again 2027-01-01 (C4738, one per card, the fourth slice): each card's controls lose their own "How does this work?" and the card keeps one, in its head (`card-head-how`) or as its list's head (`how-head`), naming every page and section its controls start; a macro's one link is drawn where the macro is called. Nothing else on the screen moves. Templates sha256 before: `8aea6734fa8354906d36cdeecbd26843eee46e0f8da42cbf3cc80fb61b3ffeee`.
Compared again 2027-01-01 (C4738, no link once a row): a "How does this work?" drawn beside each row's control (a lease's Release, a conflict's Exclude, a switch's Verify now and Preview the fix, a policy's Withdraw, a snapshot's Analyse, a store's Move, a device's Pick or Capture, a person's display name, a command's Group again, a line shape's Approve, a message's Known noise) is now one link in the card's or section's head (`how-head`, `card-head-how`), or one line above or below the rows. Nothing else on the screen moves. Templates sha256 before: `b8c85d7be64ba00ce067ce8df921e71643c3a2d8dda07776697d1edac7bccf4a`.
Templates sha256: `affb966e3f7754f148bd7fda252fcf7340f1b58cbdc6ea105614389e91518762`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_sdn_view.html`, `_sdn_log.html`, `_sdn_apps.html`, `_sdn_analyse.html` and `_sdn_snapshots.html`, an override's end, a mitigation's expiry, the loop's log range and each of its lines, a receipt's time and its deploy's, a snapshot's collected time and the kept list's Collected column are `_macros.clock`'s: the viewer's own time, the zone named once on the screen, the UTC instant on hover; Run's choices name each run's start in the viewer's zone (`_macros.clock_option`); the Collected column reads without its "(UTC)". Nothing else moves. Compared by the templates' diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `8cbd5ec11735aca0ed19c68c32b8a296ee0ed4b5845dfcfc264c4344c7a44b01`.

**Hashed again 2026-11-12 (board E2a, the gate's findings):** `_sdn_app_draft.html`'s closed
commit message carries its key (`data-keep`), so a redraw keeps it as the person left it;
nothing drawn moves. Compared by the template diff, not a new shot. Templates sha256 before:
`1b63991f52145ea4ac7299fe4e5fcb5983434c2c3094f6912b99151445a26f1b`.

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_sdn_responses.html`, `_sdn_log.html`, `_sdn_apps.html`,
`_sdn_app_deploy.html`, `_sdn_export.html`, `_sdn_app_publish.html`, `_sdn_app_draft.html`,
`_sdn_analyse.html`, `_sdn_analyse_tools.html` and `_sdn_snapshots.html`, each place that draws
a person now draws them through the `people` filter, by display name (the name the person set,
else the part of their identity before the "@"): who started or stopped the loop and the
mode's words, each line of the loop's log, who dismissed or classified a response, who
published, reviewed, tested, drafted or holds an app, who exported, and who collected, asked,
checked again or corrected an analysis. In the same element and position, with no other word
changed; where the board draws an identity the built screen draws the name, a deviation logged
once for every screen (log: Display names: a person is drawn by display name on every screen).
One element is new: in Add an app as a Draft's preview (`_sdn_app_draft.html`), the commit's
message, whose trailers hold the identity, is under a closed disclosure "The commit's message,
as it is recorded (it names you by your verified identity)" (log: Board E2a built, 6). Every
other verdict stands.
Hashed again 2026-11-11 for C2995 (the operator's Lab 9 sitting, 2026-11-10: "Preview
steering…" stays enabled while steering "can't compile"; expected, in the operator's report,
"disabled with the reason on hover (no committed NSOT export)"; the same work order as the
Switches tab's: "the capture picker default and re-confirm; 'Differs from intent' says NetBox
changed; the OVS preview shows its transaction and 'already as intended'; Retire on observe
devices says what it does; credential profile slug as a dropdown"): `_sdn_dhcp.html` alone
moved. While the card's own read of the export and its compile refuse (the preview's first two
steps), Preview steering… and Edit settings…' Preview… are drawn greyed with the reason on
hover, and the notice under the head says what to do: "Export it from NetBox on the NSOT
export card above, then preview steering." when none is committed, "Correct it in NetBox,
export again on the NSOT export card above, then preview steering." otherwise, then "Preview
steering… is not offered until it compiles." A card that compiles is drawn as before. The
region row "D: can't compile" above; compared by reading the template against artboard B, with
no new shot (the templates then hashed
`8519b0cd49c02efdb9cb6bc0d3d85176a18108d9b390324817fb058941b73b94` before it).
Hashed again 2026-11-11 for C2985, C2675 and C2983 (a controller taken as it is; the operator
at the Lab 9 sitting: "every fix through Mercury ... No solution may require the CLI", and for
this item "a route for listen.conf's /opt/ryu-apps ExecStart through Mercury or the installer
(no hand edits); post-check bounds from today's measurements (Ryu up <=30 s after start;
switches back <=21 s after Ryu answers)"): `_sdn_app_deploy.html`'s plan card gains the REST
row and the OpenFlow listen's words in The target, the list "From the unit's own command line,
carried as it is" under the set (the region row "C: the unit's own command line, kept" below),
and its restart sentence names the two measured bounds with "measured" chips where the
placeholder chips were; nothing else moves. Compared by reading the template against artboard
C, with no new shot (the templates then hashed
`e75d957ea9190c37324a555591e6bb491c340eeb4c93f1187637d7a72aad0960` before it).
Hashed again 2026-11-20 for the Lab 9 hardware's step 5 (the operator: the Scan card offered only
the drop): a response awaiting a person gains, after its own Preview, one Preview the <action>
instead… for each other action the network's response policy allows for its rule (its own
fields; a rate limit's at the rule's default), and a faint "Not offered: <action>, since
<why>." for a source drop the protected set refuses, checked when the response was proposed.
The proposal's Preview, its fields and everything else draw as before; a deviation only there
(log: "Board SdnResponses built for the scan's response choice"). Compared by reading the
templates, with no new shot; the states are drawn by tests/test_sdn_scan_over_flood.py and
tests/v2_context.py's SDN operations provider (the templates before hashed
`5979afcf5dcea6904b0de16cca44b4c7493dc68873353fd2886589e453b8a4ec`).
Hashed again 2026-11-20 for the review of 94fa79c8 and the scan over the flood: a flood
incident of small packets from one source gains the same Watch its ports… beside its Preview,
drawing its card into the incident's own slot; a response's rate-limit fields start at the
answered rule's default (20 packets a second, a burst of 10, for a scan; 1,000 kbit/s, a burst
of 100, otherwise) where they started at kbit/s for every rule. No other region moves; a
deviation only there (log: "Board SdnResponses built for the scan tripwire, 2"). Compared by
reading the templates, with no new shot; the states are drawn by
tests/test_sdn_tripwire_route.py and tests/test_sdn_scan_over_flood.py (the templates before
hashed `117994ad38f96359eb7d15d4e791374de36f97fb5e44292f23b526fd8c9aeda9`).
Hashed again 2026-11-20 for the scan tripwire (Lab 9 A, the operator's go of 2026-11-20): a
watched High packet rate row (basis a rate, its switch's flows naming no transport ports)
gains Watch its ports… beside Rate-limit this source…, busy on itself ("Reading the switch…"),
drawn disabled with why where the row names no one source address, and under the row's
actions a slot its preview draws into: SDN › Flows' own operation card ("Preview: 16 requests
on <DPID>", What it does led by the tripwire's words, Exactly these requests, Verify, Send bound
to the hash), unchanged. A large-packet stream's row draws no such control. No other region
moves; a deviation only there (log: "Board SdnResponses built for the scan tripwire"). Compared
by reading the templates, with no new shot; the states are drawn by
tests/test_sdn_tripwire_route.py (the templates before hashed
`8b267eaf510e1ac8beb33ef8531949d50b1a0e8e52be11bf1ab21224c24adfcb`).
Hashed again 2026-11-20 for the Lab 9 hardware run's Responses items (the operator's queue 16,
17 and the preview's warning): `_sdn_responses.html`'s Proposed column and an opened incident's
Proposed line name the switch by its name (NetBox's, else the one it describes itself by, never
Open vSwitch's "None"), its datapath id on hover and drawn only where nothing names it; "Stops
by itself" names its time, "at <time>" in the viewer's zone with UTC on hover, where it drew an
age of a time still ahead ("just now"), as board F draws it; `_sdn_op.html`'s response preview
gains, above Send, a warning where the loop logged the threat no longer active: "No longer
active: the loop logged this threat as no longer active at <time>: no switch has shown it
since. Sending is still your choice; Dismiss on its row closes it without sending." No other
region moves; a deviation only in those (log: "The Lab 9 hardware's Responses items, the
switch's name and the inactive warning"); compared by reading the templates, no new shot; the
states are drawn by tests/test_sdn_ops_v2.py through the real routes (the templates before it
hashed `649b65de2275c883966604da2d9c2f0c56630b1b31f42cdde8fc53b3d2c69150`).
Hashed again 2026-11-20 for C4155 (the operator's B4 live run): `_sdn_analyse_tools.html`'s bar
gains **Prompts**, a select of the prompts in use and each trace-tool candidate, inside the
press's form, and the answer's head names the prompts it was asked with ("asked candidate v6
…"). No other region moves; a deviation only in those (log: "C4155, the trace tool's prompts
chosen on the card"); compared by reading the template, no new shot (the templates before it
hashed `45565be79d7722b3901824e6802205ff69b705f584eba7d604a51bd9cc035a84`).
Hashed again 2026-11-20 for the link card's Verify the reroute answering on the first press (the
operator's report from the Lab 9 hardware: it sat on "verifying" until pressed again):
`_sdn_responses.html`'s link card's Reroute line gains, under the verify's words, the read it was
judged on and its age ("judged on the flow tables read again on this press at <time> …", "judged
on the SDN reader's stored read at <time> …", or "the SDN reader's stored read at <time> … is N s
older than the failure detected at <time>, so it was not judged"), and, where the press's read
again failed, "Couldn't read the flow tables now: <why>." in place (warn), the card's chip then
"couldn't read now"; Verify the reroute's title names the read again. No other region moves; a
deviation only in those (log: "Board lab9-sdn F built on for the reroute's read again"); compared
by reading the template, no new shot; the states are drawn by tests/test_sdn_link_failure.py
through the real route (the templates before it hashed
`b836ec2534ca648a6154d153c019dd71359026d44de31565844117efb05c350f`).
Hashed again 2026-11-20 for C4150 (the operator's report from the Lab 9 hardware: a policy's
meter outlived its flows, listed with no way to remove it): `_sdn_view.html`'s Meters table gains
an unlabelled actions column, with Remove… only on a meter that reads "Mercury's, no flow uses
it" (warn), opening its editor in a row beneath as the Flows rows do; `_sdn_flow_form.html` gains
the `remove_meter` kind ("Remove Mercury's meter", one sentence, "Preview the removal"). No other
region moves; a deviation only in those (log: "C4150, Mercury's meter no flow uses"); compared
by reading the templates, no new shot (the templates before it hashed
`4e5ccbef173b2b2a9798eb88d0f9e21d4b0a1a9281e566c3711694b28d4dbc54`).
Hashed again 2026-11-20 for the hardware smoke test's follow-ups (C4124 and C4138, the operator's
reports from the Lab 9 hardware): `_sdn_responses.html`'s closed watching row says "nothing yet:
yours to rate-limit (open it)" where Rate-limit this source… is offered inside it, and "nothing:
a rate alone names no threat" as before where it is not; `_sdn_op.html`'s card no longer holds the
live redraw once its result is verified, so the region redraws by itself after a person's own
Send (a preview, a refusal and a result not verified still hold). No other region moves; a
deviation only in those words (log: "C4124 and C4138, the hardware follow-ups"); compared by
reading the templates, no new shot (the templates before it hashed
`1f109f105792d7dd9490cbee2a375b4901dc0c06a839862f30ba9507a313dc76`).
Hashed again 2026-11-20 for C4124 (the operator's decision: a High packet rate proposed by a
person): `_sdn_responses.html`'s watching row draws Rate-limit this source… on a High packet rate
of basis `rate` too, the control as board S-HR's large-packet row already draws it (C2313); its
"Why it is not called a scan or a flood" paragraph gains one sentence saying it is left to the
person, answered as the scan rule's, and that AUTO never acts on it; the button's title names the
rule it is answered as. No other region moves. A deviation only in that sentence (log: "Board
S-HR built on for C4124"); compared by reading the template, no new shot; the states are drawn
by tests/test_sdn_watch_propose.py through the real route (the templates before it hashed
`58c57f09341bff2f12975d1bdc0ae3436c202080810a6cf8a2f6d984e42211c2`).
Hashed again 2026-11-19 for C3930 (declared external flow owners): `_sdn_view.html`'s Flows
table gains a fourth owner, "external: <owner>", drawn as the others (a badge, its declaration
in the row's small line) with no Remove… in its row; the summary and each switch's counts add
"· N external" after the controller's own; one warning notice above the switches, only while a
declared owner is refused, names each with why. A deviation from board SdnFlows, which draws
three owners (log: "Board SdnFlows built for C3930"); compared by reading the template, no new
shot; the states are drawn by tests/test_sdn_external_owners.py through the real route (the
templates before it hashed `ac1bc68272fc8b90983b1762324f388faff233e7debe4fa581251c078cffe60e`).
Hashed again 2026-11-19 on the Lab 9 kit's hotfix branch (from 54cc732e), for 2ed6bd5b cherry-picked
there: every template above is byte for byte 2ed6bd5b's on main but `_sdn_app_deploy.html`,
which lacks 6a7d61f1's change (a controller taken as it is; not on this branch), so the
comparison 2ed6bd5b records below (C3001, by reading the templates) is that branch's tree's
too, and `_sdn_app_deploy.html` is as it was when last compared. Merged into main on 2026-11-22,
where 6a7d61f1's change is present.
Hashed again 2026-11-10 for C2905 (board authoring-from-words G, self-signed,
docs/STANDING_APPROVAL_LOG.md "C2905 W 1"): `_sdn_app_draft.html`'s preview draws a new version
of a registered app (the badge "a new version", The folder as the registered version's content
hash, Supersedes with its commit, Published chip and the highest registered, Files with its
counts and the Change and Was columns, removed files drawn as rows), the hash's line naming the
version it supersedes, and the result's sentence naming the superseded version and its counts;
the picker's paragraph and the control's hover say a folder Mercury registered is a new
version. A new app's preview is as compared before (its table iterates the same rows, each
added, with no Change or Was column). Compared by reading the template against artboard G,
region by region, with no new shot (the card's states are drawn by a click;
tests/test_draft_write.py and tests/v2_context.py draw each): the same, but the board's message
is shortened with an ellipsis where the built one is whole (same: the board says so by the
ellipsis). Nothing else on the tab moves (the templates then hashed
`f10cbf0812a7b5a52dbdc794ca7ae28c4851b5b30212e3f8c2a67d833281d801` before it). Merged with
the day's DHCP steering and B2 changes and hashed with them over the union.
| I (B4): Analyse with the trace tool | not drawn | its own card under the two, its press at its head with the AI mark (the task, model and cap on hover), busy on itself, off while no snapshot is kept, How does this work?; "the same snapshot", about what both calls cost, at most two calls, the hosts a trace can take | **deviation** (log: Board lab9-sdn I built for Lab 9 B4, 1) |
| I (B4): its findings | not drawn | B1's table and check's note, the evidence a read that ran may be cited by (`read:<n>`); Was this right? under it | **same** |
| I (B4): Tool calls | not drawn | each read in order: its id, operation and arguments, run, refused (its reason) or failed, what it returned in short, why the model asked; the loop's words and the send log's id | **deviation** (log: Board lab9-sdn I built for Lab 9 B4, 2) |
| I (B4): the comparison | not drawn | on the same snapshot, a row per technique: findings, found, missed, false positives (the code's rule on hover), calls and reads, cost | **deviation** (log: Board lab9-sdn I built for Lab 9 B4, 3) |
| I (B4): its states | not drawn | no host table, couldn't analyse, an answer about an older snapshot, the second pass not run and why, each in place | **deviation** (log: Board lab9-sdn I built for Lab 9 B4, 4) |
Hashed again 2026-11-10 ~06:3x UTC for Lab 9 B4 (board lab9-sdn I's trace-tool alternative, the
"I (B4):" regions above), compared by reading the template against artboard I, with no new
shot: `_sdn_analyse_tools.html` (new, in the compared list) draws Analyse with the trace tool, its
findings, its tool calls and the comparison; `_sdn_analyse.html` only includes it under its two
cards. Its states are held by tests/test_sdn_analyst_tools.py and the v2 walk's `_sdn_analyse`
provider, which now runs the trace tool too.
Hashed again 2026-11-10 for Lab 9 B1 (board lab9-sdn I, the "I:" regions above):
`_sdn_analyse.html` (new, in the compared list) draws Analyse this network, its findings and the
planted-issue sheet; `_sdn_view.html` only includes it on Flows.
Hashed again 2026-11-10 for Lab 9 B2 (board lab9-sdn E): `_sdn_tabs.html` gains the Policies
tab and `_sdn_op.html` a `policy` kind (its header, its Send target and a carried `policy`
field); SDN › Policies itself has its own record, docs/fidelity/sdn-policies.md.
Hashed again 2026-11-10 for Lab 9 B3 (board F of docs/boards/lab9-sdn.html, self-signed,
docs/STANDING_APPROVAL_LOG.md "Board lab9-sdn F"): `_sdn_responses.html` gains the Link failures
card, the loop's Run for and its "Stops by itself" line, the Link down row of the rules, the
capability matrix card with Read again, and the Code mark on a classification decided in code
(C2305). **Compared from the template and its rendering, not from shots:** the regions in "Board
F (Lab 9 B3)" at the foot of this record were read from the built template and the HTML that
tests/test_sdn_link_failure.py, tests/test_sdn_capability.py and tests/v2_context.py's
`_sdn_links_and_caps` render, beside the board's HTML; a shot at 1440, 1280 and 390 is the next
step (tests/test_board_shots.py plants no link card or matrix yet). Nothing else moves (the
templates then hashed `400a882041ef3e953c3123088261e5b42f3907aa53cc39283736239ab758b3af`).
Merged with the day's other SDN changes and hashed with them over the union.
Hashed again 2026-11-10 for Lab 9 Objective 2 (C2902; board lab9-sdn A): the SDN tabs moved into
their own partial, `_sdn_tabs.html`, which every tab's region draws, and gained Switches between
Controllers and Flows (its own record, docs/fidelity/sdn-switches.md). The tabs' row is
otherwise as compared: the same classes, order and current tab; no other region moved. The
same day's Add an app as a Draft (`_sdn_app_draft.html`, board authoring-from-words F) is in the
list too. The three were merged and hashed together.
Hashed again 2026-11-10 for C2904 (board lab9-sdn B's DHCP steering card, its regions "D:"
above): `_sdn_apps.html` includes `_sdn_dhcp.html` (new, in the compared list); nothing else on
the tab moves (the templates before it hashed `d5029510ce1c9ce2095a4056a92cfec6258ca1927d0231b91fe3079febb97ef8`).
Merged with B1's and Objective 2's changes the same day and hashed with them, over the union.
Hashed again 2026-11-09 for C2854 (board app-publish A to D, self-signed, docs/STANDING_APPROVAL_LOG.md
"C2854 P 1"): an app's Versions row draws a Draft's test state with Run its tests and Review and
publish…, and a Published one's self-review; `_sdn_app_publish.html` (new, in the compared list)
draws the run's answers, the preview with its one confirm, and Publish's answers. Compared by
reading the templates against the board's artboards, with no new shot; tests/test_app_publish.py
and tests/v2_context.py draw each state (the templates then hashed
`51d2180eb5e7d0dd38bc8ca5d371def5a54f533fffb4b0f0183e800d9a41f624`).
Hashed again 2026-11-09 for C2776 (the export's end hosts): `_sdn_export.html`'s kind names
gain "End hosts", so the preview's changes table and the result's Changed line name the new
kind; nothing else moves. Compared by reading the template against docs/boards/nsot-export.html,
with no new shot (the templates then hashed `00d1e7b9472f8e6a17fac85e5ce3ae41cd9f1ed3d240930b2c3719a7d93cbab3`).
Hashed again 2026-11-09 for C2852 (SDK option A, the operator's go of 2026-11-09): the plan card
draws the app SDK the request names after the files and before the configs ("The app SDK,
staged to /opt/ryu-apps/.sdk/<sha256>/", its hash and its one file), the region row "C: the
app SDK" below; nothing else moves. Compared by reading the template against artboard C, with
no new shot (the templates then hashed `cbb06ccd24311cf33aaad064e6545526cbdf7601b0a3e5c5853885cfb17f0d06`).
Hashed again 2026-11-09 for C2578 (board D of docs/boards/sdn-trace.html, artboard A's "SDN ›
Flows: the way in"): `_sdn_view.html`'s Flows filter gains **Trace a packet…** after Show, a link
to Topology › Path… on the Flow tables layer with its form open, its How does this work? beside
it; the board draws it beside the search, and the trace is compared in docs/fidelity/topology.md,
"The SDN trace (board D, sdn-trace.html)". Nothing else moves. Compared by reading the template
against artboard A, with no new shot (the templates then hashed
`3335260fc1f3d0be28248bba24d7f7d52847dfa283cb4c94d7f49396bccae9fc`, after C2854's Publish).
Hashed again 2026-11-10 for the operator's decision of 2026-11-10 (board authoring-from-words,
artboards D and F, revised and self-signed, docs/STANDING_APPROVAL_LOG.md "I-2 W 2"):
`_sdn_apps.html` includes, under the NSOT export card, `_sdn_app_draft.html` (new, in the
compared list): Add an app as a Draft… at rest with its (i) and where it adds to (or drawn
disabled, its reason beside it, for an https location or none set); the folder picker with
Preview adding it and Cancel; the preview (To, On top of, The folder, Files with each path,
bytes and sha256, The commit, Author, Then) with Add <name> as a Draft and Cancel and the hash
it is bound to; a refusal with Choose the folder again and Close; the result, registered (Open
<name>'s page) or not yet (Open the Code repository's card), with Close. Compared by reading
the template against artboards D and F, region by region, with no new shot (the board-shot
harness shoots pages, and the card's states are drawn by a click; tests/test_draft_write.py
and tests/v2_context.py draw each). Every region is the same but two: F draws the picker's
button as "Choose folder…" with the folder's name beside it, and the built card draws the
browser's own file input, whose words are the browser's (the board's note says so: same); D's
preview lists files with " · " between path, bytes and hash, and the built card draws them as a
table, as the Apps tab's tables are (a deviation of layout only, no control or field moves;
log: I-2 W 3). Nothing else on the tab moves.
Hashed again 2026-11-10 for Lab 9 Objective B2 (board lab9-sdn E, self-signed,
docs/STANDING_APPROVAL_LOG.md "Board lab9-sdn E"): `_sdn_tabs.html` gains Policies between Apps
and Responses (its own record, docs/fidelity/sdn-policies.md), and `_sdn_op.html` gains a
policy's kind: its preview headed as a re-apply's is ("Policy <id>: <words> on <DPID>"), its
Send posting to SDN › Policies' confirm with the policy carried beside the ask. A flow's, a
response's and a re-apply's card draw exactly as before; no other region moves. Compared by
reading the templates, with no new shot (the templates before hashed
`2be1dcca70c54bf8cb1c854fc300a977f85076c3a05dba42f861aa19c2ccec1e`).

Hashed again 2026-11-11 for the Lab 9 sitting's B1 failure (the operator's words, 2026-11-10: "on
the findings card's check line, beside 'N were dropped', add e.g. 'M evidence entries were whole
snapshot lines; their ids were kept'"; board lab9-sdn I): `_sdn_analyse.html` and
`_sdn_analyse_tools.html` each gain one clause at the end of the findings card's check line
("; 4 evidence entries were whole snapshot lines; their ids were kept") and one faint line under
a finding's evidence ("1 cited as a whole snapshot line; its id kept", the ids on hover), both
drawn only when the check cut an entry to its id (`analyst.check`'s `trimmed_ids` and a finding's
`trimmed`). With none cut, which is every state the board draws, both cards draw exactly as
before; no other region moves. Compared by reading the templates, with no new shot (the
templates before hashed `71b9a54445635b26f6a9bcd0d4d2d0b6c86cd57a8d5385de1d4cd095f1249159`).

Hashed again 2026-11-11 for Check this answer again (the operator's words, 2026-11-10: "A way
to RE-CHECK a recorded answer with no new call (the record keeps the answer's bytes). Show its
findings beside the original, and mark the planted sheet from the re-check, clearly
labelled."; board lab9-sdn I, which draws none of it): `_sdn_analyse.html` and
`_sdn_analyse_tools.html` each gain, under an answered findings card's Was this right?, one
small control, **Check this answer again** (busy on itself, "Checking…"; its hover says it
makes no AI call; its (i) opens the manual's section), and under it, only once the answer was
checked again, the re-check's region: "Checked again <time> by <who>, no new AI call: N
findings", its findings in the card's own table, and its check line. The planted sheet gains
one muted line above its table ("Found and missed are marked from the answer as checked again
… (no new AI call), not from its first check"), the trace tool's head the words "marked from
the answer as checked again (no new AI call)" after its found and missed counts, and the
comparison a faint line under a technique counted from a re-check; each drawn only when a
re-check is kept. A refusal is said in place ("Couldn't check again: <why>"). **What differs
in a state the board draws:** the answered findings card now ends with that one control;
everything else on both cards, and the planted sheet without a re-check, draws exactly as
before, and no other region moves. Compared by reading the templates, with no new shot; the
states are drawn by tests/test_sdn_analyst.py, tests/test_sdn_analyst_tools.py and the v2
walk's `_sdn_analyse` provider, which now checks both answers again (the templates before
hashed `f9d47fc90b95e69f7d3179823af50395f3516483215d79bcfa7aa22b62f5b8d5`). No region row is
added here: the control and its region are a deviation from artboard I that is the
operator's to sign, with its line in docs/STANDING_APPROVAL_LOG.md.

Hashed again 2026-11-11 ~07:5x UTC for C3001 (the Lab 9 sitting, B1's failure 1: "Collect now
shows its snapshot's id only in a hover text, History records no collection, and no screen
lists the kept snapshots"; board lab9-sdn I, which draws none of it): `_sdn_analyse.html`
gains, under the bar and its notices and above the two cards, (1) one small line once a
snapshot is kept: "Snapshot snap-<16 hex> [Copy] collected <date and time> UTC by <who>: N
switches, M flows" (the id as text in the card's mono face, Copy the page's own copy control;
"of the R read" after the flows when a switch's table was longer than the snapshot keeps),
(2) one warning line only when a collection could not be recorded for History, and (3)
**Kept snapshots (N), the newest collected <age>**, a collapsed disclosure in the style of
Changes to the sheet, drawn only while a snapshot is kept. Opened, it asks once for its rows
(`_sdn_snapshots.html`, a new fragment, added to the templates compared above): one muted
line ("Showing 1 to 10 of N, newest first…"), a table in the card's own table style
(Snapshot with Copy, Collected (UTC), Switches, Flows, Seal: holds, broken or unreadable with
why), and Older and Newer as plain links once more than ten are kept. **What differs in a
state the board draws:** with a snapshot kept, the card is two lines taller between the bar
and the cards (the snapshot's line and the collapsed Kept snapshots); the bar, both cards and
the trace tool's card draw exactly as before, and with no snapshot kept nothing is added.
`_sdn_op.html` gains one small line under a refusal, only when the protected set made it
(C2944, below). Compared by reading the templates, with no new shot; the states are drawn by
tests/test_sdn_snapshots.py and the v2 walk's `_sdn_analyse` provider, which now asks for the
list (the templates before, without the new fragment, hashed
`e75d957ea9190c37324a555591e6bb491c340eeb4c93f1187637d7a72aad0960`). No region row is added
here: the line, the list and its paging links are a deviation from artboard I that is the
operator's to sign, with its line in docs/STANDING_APPROVAL_LOG.md ("Board lab9-sdn I built
for C3001").

Hashed again the same day for C2944 (History › Export read 0 protected-flow refusals with
refusals made; boards SdnFlowEdit and SdnResponse): `_sdn_op.html`'s refusal ("Nothing was
sent: <why>.") gains one faint line under it, only when the protected set refused the press:
"This refusal is recorded in History, as you: what was asked and what of the protected set
refused it.", History a link to the network's SDN rows; or, when the record could not be
written, a warning line, "This refusal could not be recorded: <why>.". The result card of a
confirm the protected set refused draws the same line where it drew "Not recorded: nothing
reached the record." Every other refusal, every preview and every other result draw exactly
as before; no other region moves. Compared by reading the templates, with no new shot; the
states are drawn by tests/test_sdn_refusals.py. Its line in docs/STANDING_APPROVAL_LOG.md:
"Boards SdnFlowEdit, SdnResponse and lab9-sdn E built for C2944".

Hashed again 2026-11-11 ~08:3x UTC, C2944 again (the record is a verified person's):
`_sdn_op.html`'s line under a refusal by the protected set has a third form, drawn for a press
that is no verified person's, in the same faint style and never as a warning: "This refusal is
not recorded: a refusal's record is made for a verified person, and this request is not one.
Sign in, and a refusal like this one is recorded in History." The refusal above it is as it
was ("Nothing was sent: <why>."); a verified person's card and every other state draw as the
paragraph above says. Compared by reading the templates, with no new shot; the state is drawn
by tests/test_sdn_refusals.py's `TestWhoIsRecorded` (the templates before hashed
`766d4871749160737c7170820f86ea912ed361300fbe6e36e88768a57c4242ac`).

**Compared 2026-11-08 ~06:1x UTC for P6 (C2677): SDN › Apps**, beside the operator's signed board
`docs/boards/controller-app-deploy.html` (artboards A to L, signed 2026-11-07; copied into the
shots' boards folder and shot whole at 1440, 1280 and 390). Shots: `tests/test_board_shots.py::
test_sdn_apps` (`sdn-apps` at 1440, 1280 and 390 beside the board; `sdn-apps-app` (B) and
`sdn-apps-plan` (C, opened by a click on the app's page) at 1440 and 390; `sdn-apps-receipt` (H)
at 1440; `sdn-apps-drift` (J) at 1440 and 390). The data: Default with `deploy_op.Sources`
faked at its seam (tests/test_controller_deploy_op.py's `FakeSources`: one controller `ctl`,
two switches, one link, and a code repository with of_versions 1.0.0 and 1.1.0 Published),
after one deploy confirmed through the real routes, post-check and receipt store. The board's
data (ctl-1, five switches, four apps) is board data. `_sdn_view.html` changed only to add the
Apps tab, its heading and its region's arguments; the other tabs draw as before. The cards drawn
from a POST that the shots do not reach (D's refusals and the plan that changes nothing, E's
running card, F and G's results) are **later**: their behaviour is held by
tests/test_sdn_apps_v2.py and the v2 walk's provider (tests/v2_context.py `_sdn_apps`).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Apps tab | Controllers, Flows, Apps, Responses; Apps marked new | the same four tabs, Apps between Flows and Responses | **same** |
| Apps heading and line | "SDN · Apps" with its (i), "The apps the network's controller runs, deployed by Mercury from the network's code repository. Each deploy restarts the controller." | the same words; the (i) opens the manual's SDN page at Apps | **same** |
| A: the controller card's head | name, "runs Mercury's record" chip; Ryu version, unit, User, listen address and its NetBox Service, "5 of 5 expected switches connected" | name and chip (runs Mercury's record, differs from Mercury's record, can't tell, not read, no deploy through Mercury); unit and listen address only | **deviation** (log: P6 A: the controller card's line without Ryu's version, User and switch count) |
| A: the card's actions | Preview a deploy…, Read again, "read 40 s ago", How does this work? | Preview a deploy… (disabled, its reason on hover, while Mercury holds no record), the read's age, How does this work?; no Read again | **deviation** (log: P6 A: no Read again until the controller read is wired) |
| A: Last deploy | outcome chip, when, who, what changed, the slowest switch, its receipt, every deploy on History | the same | **same** |
| A: Rolls back to, on a miss | "the request before the last deploy" | what the controller runs by Mercury's record (the request a next deploy's miss rolls back to), or the drop-in before when none is recorded | **deviation** (log: P6 A: Rolls back to names the record's request) |
| A: Code repository and The host | the repository at its commit with Fetch now and its Settings link; the host with Open its device page and Open in NetBox | the repository line only when the registry gives it, no Fetch now; the host with Open its device page, no Open in NetBox | **deviation** (log: P6 A: no Fetch now and no Open in NetBox) |
| A: summary line | apps enabled, /health failing, a newer Published version, Drafts | the same counts, and how many differ from the record | **same** |
| A: the apps table | grouped by what to do, each row opening its app's page; no row buttons | the same columns and groups, with two more groups when they have rows (Differs from Mercury's record; Registered, not in the set) | **same** |
| B: versions and the one action | radio per version, Draft disabled with its reason, pins, On ctl-1, "Preview deploying 1.3.0…" disabled for the running version with its reason on hover, Compare, Open the review | the same, but no Compare and no Open the review | **deviation** (log: P6 B: no Compare and no Open the review) |
| B: what the version declares | controllers, OpenFlow, requires, REST, owns flows, egress, the compiled config | the same; Config says no start-time config is compiled yet | **later** (C2760, the config compiler) |
| C: the target, the set, the files | as drawn | the same, from the plan | **same** |
| C: each app's start-time config (C2760) | not drawn: the set's Files column says "its config file"; B's Config line names the compiled tables and links "the compiled config" | after the files, per app with a config: "<app> <version>'s start-time config, staged to /opt/ryu-apps/<app>/<version>.config.json" with a chip (new, changed, or the same as now against the record's last), the sha256 in the request, each switch's tables and the profile they were placed from, and the JSON masked; the Files cell adds "(changed)" or "(new)". Compared by reading the template against artboard C, not shot (tests/test_app_compile.py renders it) | **deviation** (log: D8-A 4: the plan draws each app's compiled start-time config) |
| C: the app SDK (C2852) | not drawn: the board predates the SDK's staging | after the files: "The app SDK, staged to /opt/ryu-apps/.sdk/<sha256>/", the hash in the request, on every app's import path, and its file with mode, bytes and blob. Compared by reading the template against artboard C, not shot (tests/test_controller_deploy_op.py builds the plan it draws) | **deviation** (log: C2852 A 1: the plan draws the app SDK it stages) |
| C: the unit's own command line, kept (C2675, C2985) | not drawn: the board predates a controller taken as it is | The target gains a REST row (where Ryu's REST is bound, in words: kept as the unit has it, or every address when the unit names none or already binds every address) and, when the unit's OpenFlow listen differs from NetBox's, that in words beside Listen; under the set, "From the unit's own command line, carried as it is": each app the unit loads that Mercury does not manage with a chip, "kept: <file>, loaded from <folder>, not managed by Mercury" or "replaced: …" by the set's app of the same name, its other flags, and a note on what a kept app is. Drawn only when the unit has any. Compared by reading the template against artboard C, not shot (tests/test_controller_keep.py builds the plan it draws) | **deviation** (log: C2985 C 1: the plan draws what it keeps of the unit's own command line) |
| C: conformance | per switch: profile entry, switch speaks, refuses a hello above, common, verdict | the same five, in the board's order; the common cell adds "; hello 1.3 is not above 1.3" when the entry names a limit, as the board draws it; the entry is said as its OS range in words ("arista_eos 4.17 to below 4.18"), where the board abbreviates it ("arista-eos 4.17"). Compared by reading the template against artboard C, not shot (C2710; tests/test_sdn_apps_v2.py draws it) | **same** |
| C: the drop-in, before and after | the render with the removed lines struck and the new ones marked | the same, the lines diffed | **same** |
| C: the restart and what must come back | bounds with their placeholder chips; expected switches, links and apps with a From column and Back when; what already fails | the same, without the From column; since 2026-11-11 the bounds are measured, so their chips read "measured" and the sentence names the two the post-check runs (Ryu answers within 75 s of the outcome's read, then all of these within 55 s of Ryu's first answer) | **deviation** (log: P6 C: the expected table without its From column) |
| C: before, and if it misses; the confirm | window, holds, sends, the rollback, the plan hash; Deploy…, Cancel, How does this work? | the same; How does this work? sits right after the confirm, before Cancel | **deviation** (log: P6 C: How does this work? before Cancel) |
| D: refusals, the moved plan, nothing to deploy | as drawn | built (the refusals in the plan's own words, the moved plan naming each moved part with both hashes, the redeploy offered); not shot | **later** (a shot of a card a POST draws) |
| D: the first deploy | a card of its own with "no rollback target" | the plan itself: a first deploy's rollback is the put-back of the drop-in before (K3 as the operator changed it), and with no drop-in before the plan and its confirm say "with no rollback" | **deviation** (log: P6 D: the first deploy is the plan with its put-back, K3 as changed) |
| E: running | the stepper and a per-switch Coming back table | the one stepper (tests/test_one_stepper.py), its steps in stages since C3163, with the post-check's counts on its step; no Coming back table; not shot | **deviation** (log: P6 E: no per-switch Coming back table while running) |
| F and G: results | each outcome's card with its controls | each outcome's card from the receipt, green only for deployed; Open the receipt, Back to Apps, Preview again, Preview a rollback… (on Unknown, the set before), Open its Needs attention row; no Read the outcome again, Read ryu-manager.service's log or Open of-hp-1 on SDN › Switches; not shot | **deviation** (log: P6 F and G: the results' read and open controls not built) |
| H: the receipt | the receipt with its sub-links (its receipt, the list, both texts, its outcome whole, the steps with their times) and Download, Open the controller | the receipt with its receipt-before link, Download the receipt (JSON) and Open the controller; the other sub-links not drawn | **deviation** (log: P6 H: the receipt's sub-links not drawn) |
| H: History | the deploys listed by day with a kind filter | History's own list, its kind filter "Controller app deploys" | **same** |
| I: Needs attention | the rows this operation raises and clears | the unknown-outcome row and a red row for a controller not back (rollback failed, not rolled back), each from the receipts and opening its receipt; the /health, switch, link, waiting-planned and drift rows wait on the controller's reads | **later** (C2677's rest: the rows drawn from the controller's reads) |
| J: drift | the card's chip, a table of both sides, Preview the redeploy…, Read again, can't tell | the same, without Read again | **same** |
| L: phone width | the plan full-screen, its confirm pinned; tables stacked | tables stacked, the confirm pinned at the bottom; the plan opens in place below the app's page | **deviation** (log: P6 L: the plan opens in place at phone width, its confirm pinned) |

**Compared again 2026-11-03 ~07:2x UTC for C2313** (a flood is a high packet rate of small
packets, the operator's decision, option (a)):
- **A watching row of one large-packet stream** draws "Why it is not called a flood: <its mean
  packet against the flood's size> (C2313). A large-packet flood is left to you: it is watched,
  and nothing is proposed. If another source sends to the same host, it is called one attack."
  This is where board S-HR's rate-only "Why it is not called a scan or a flood" stands, as a
  transfer's row does (C2278).
- **The rules table's Flood row** names the small packets and the large-packet exception
  beside its threshold, with the network's size line.
- **The same row draws Rate-limit this source…** (the operator's condition, option (i), the
  same day), before Dismiss. It is drawn disabled, saying why, when the network's response
  policy allows no rate limit for the flood rule, or when the stream names no source to act on.
  Pressing it makes the stream a response awaiting a person, drawn open.

Nothing else moves. Compared by reading the template against board S-HR's opened row (its order:
Detected, Why, What happens next, Proposed, Dismiss) and against the rules table's row, with no
new shot (no shot plants a large-packet stream). Its words are held by
tests/test_sdn_large_packets.py. A deviation: docs/STANDING_APPROVAL_LOG.md, "C2313 built".
Templates sha256 before: `bc0cb2fef244dde93643d613ad4acee2afc3c3528f79059082d5c034f5c33ec1`
(and `5cdaf423ea3d0f5e00664d6ba11d6e4dbe5cecbd90c5fffab2823102d89348fb` between the row's
words and its control, never committed).

**Compared again 2026-11-03 ~02:3x UTC for C2325** (SDN on a network with no controller): the
empty state's notice (board SdnControllers' "No SDN controller is connected to this network")
gains, where another network has a controller, "N other network(s) has one: Open <network>'s
SDN", a link to the same tab there; the Responses tab draws the same notice above its empty
loop. Compared by reading against the board's empty state: words and links in its one notice,
no new control, nothing else moves. Held by tests/test_sdn_v2.py and the v2 walk. Templates
sha256 before: `500b13123b9af7f70a3bc510a958cafb9e469e63fa8594189de1b70dfcd72f26`.

**Compared again 2026-11-02 ~23:5x UTC for C2279** (one attack on one target, PHASE8_PLAN
17.10): an opened incident that is a member of an attack draws "Part of the attack on <target>
with N other incidents (K sources: …), classified once on its first incident; each source's
response is confirmed or dismissed on its own." above its Ingress line; the rows are not
regrouped, and nothing else moves. Compared by reading the template against SdnResponses'
opened incident (its order: the title, Detected, Ingress, Source, the AI box, Proposed, the
actions), no new shot (no shot plants an attack; its words are held by tests/test_sdn_attack.py).
A deviation: docs/STANDING_APPROVAL_LOG.md, "C2279 built". Templates sha256 before:
`2006c910920997b6ab9655bb567382872f5482a26361a6657ad41b05291de260`.

**Compared again 2026-11-02 ~23:2x UTC for C2278** (a transfer is not a flood, PHASE8_PLAN
17.9): a watching row of a flood candidate with a transfer's shape draws "Why it is not called
a flood: <the transfer's words> (C2278). A transfer can still crowd a link: it is watched, and
nothing is proposed." where the board's "Why it is not called a scan or a flood" stands; every
other row is as compared above. Compared by reading the template against board S-HR's opened
row (its order: Detected, Why, What happens next, Proposed, Dismiss), no new shot (no shot
plants a transfer; its words are held by tests/test_sdn_transfer.py). A deviation:
docs/STANDING_APPROVAL_LOG.md, "C2278 built". Templates sha256 before:
`ad1864d30a8937ad5c5d5cb822852cb9be9958d716ec7d4094a2f152d4967c6b`.

**Compared again 2026-11-02 ~22:3x UTC for S-HR (C2238, PHASE8_PLAN 17.8 (b))**, beside
`SdnHighRate.dc.html` (board S-HR, canvas version 183, approved under the Phase 7 mode
2026-11-01) at 1440, 1280 and 390, from the new shot `sdn-responses-watching` (a High packet rate
from 192.0.2.2 on s2's port 2 at 1,240 packets a second, opened, and the IPv6 flood marked as
begun as one). `_sdn_responses.html` changed, region by region:
- **The summary line**: "N awaiting approval · N watching · …" **same**.
- **The counts**: the "1 watching" chip beside the severity counts **same** (a chip, not a
  filter link: a watching row has no severity to filter by).
- **The watching row**: Watching, High packet rate, the source, switches, age, "not asked",
  "nothing: a rate alone names no threat" **same**; above the incidents, as the board draws it.
- **Opened**: the title, the lower-confidence chip, the Detected line, Why it is not called a
  scan or a flood, What happens next, Proposed: nothing, Dismiss with this reason, the Needs
  attention line **same, with deviations**: the words say "flows that name no transport ports"
  where the board says L2-only or Ethernet-only (the rule fires on L3 flows too); "the flood
  rule has not fired for this port or source (its 30 s hold)" where the board says the hold
  "has not yet passed" (a hold can pass with no flood); "began as High packet rate" without
  "30 s earlier" (the gap is not known before the flood fires); "ends", the store's word, where
  the board says "clears"; the how-it-works link is the page's compact icon.
- **The flood row**: "Flood · began as High packet rate" **same**; opened, it adds "Began as High
  packet rate <time> (watching row <id>, joined into this incident when the flood rule fired)",
  where the board says only that its history says so.
- **Detection rules**: the High packet rate row **same**, its "Fires when" as above, and its
  Responses allowed column (the page's, which the board lacks) "none: watched, never answered";
  the scan's Needs is "L4 flows" alone **same**. The board's threshold inputs are board S3's
  form, as before.
- **Phone width**: the page's rows stack inside the card (390 shot), where the board's table
  overflows its box; **better than the board**.
Deviations logged: docs/STANDING_APPROVAL_LOG.md, "Board S-HR built". Templates sha256 before:
`d1cf77a86b143123c759e1298950c63f7062e87099f461ef066ee25da924ea30`.

**Compared again 2026-10-29 ~10:5x UTC for C2021** (an unauthorised flow's severity floor):
`_sdn_responses.html`'s AI box, after "severity <s>", says "(raised in code from the model's
<m>: the flow's effect sets the floor)" when the effect's floor raised the model's rating
(`closed_loop.apply_floor`), the floor's words on its hover; a severity the model gave is drawn
as before. The board draws the severity as the model's alone; the addition is a deviation
(docs/STANDING_APPROVAL_LOG.md, "SDN C2021: a severity the effect's floor raised is said on the
AI box"). Compared by reading the template against the board's AI box, no new shot (the
region stays **later**: no shot plants a classification); the rendered states are held by
tests/test_sdn_classify.py (`test_the_card_says_a_severity_the_floor_raised_and_the_model_s_own`).
Templates sha256 before: `5687d4f59d35ebe382829ad59398ad287c6dbe1fe7974d2d9db0f6ace13dc6e0`.

**Compared again 2026-10-28 ~22:1x UTC for C2002** (a port's detection names its source from
the controller's topology, and a person chooses among the port's hosts when there are
several): `SdnResponses.dc.html` revised in the agent's copy (scratchpad `boards-c2002/`,
based on C1999's revision; not yet on the canvas) with a states section, "Revised 2026-10-28 for
C2002", drawing the opened incident's **Source:** line in four states: one host on the port
(named, no picker), several (the picker, a required select limited to them, beside Preview),
none to act on (why, no Preview) and not read when it fired (the preview looks it up);
signed off under the Phase 7 mode (docs/STANDING_APPROVAL_LOG.md, "SDN C2002: SdnResponses
revised for a port's source and its picker"). Two templates changed: `_sdn_responses.html`
(the Source column's "one of N" and hover, the Source line, the picker in the preview's form,
the preview's form left out with none to act on) and `_sdn_op.html` (the preview's source
followed by how it was found or chosen). Compared by reading each template against the board's
four states, line for line (the words, the order under Ingress / Proposed at, the select's
placeholder and options, no hours field and no Preview with none to act on); the rendered states
are held by tests/test_sdn_source_from_topology.py (`test_the_card_draws_the_picker_one_host_
named_and_none_with_no_preview`), not shot: no `test_sdn` shot plants a port's detection.
Nothing else drawn moves: the incident shots' detections name their sources from their flows, so
no Source line is drawn on them. Row added below: A port's source (C2002). Templates sha256
before (with board FB's Was this right? below already in them):
`799e75516fa9c3b91247ab3bbc658e2ee32bf2eb9d6ae83ccc6c7a65d8989310`.

**Compared again 2026-10-28 (PHASE8_PLAN 16.11 item 1, board FB):** `_sdn_responses.html`
includes Was this right? (`_ai_feedback.html`) at the foot of the AI's classification box, a
person's or the loop's; not under "Couldn't classify". The control is board FB's and is compared
in its own record, docs/fidelity/ai-feedback.md; no region of this record changed, so none was
shot again. Templates sha256 before:
`f5de25c7c12e37b99af4efee2874b3208d4528ebed6eb8667d7b113a68193fe8`.

**Compared again 2026-10-28 ~17:1x UTC for C1999** (incidents: one attack on many switches is
one incident, one response at its ingress, the others seen also): `SdnResponses.dc.html` revised
in the agent's copy of the project folder (the per-response card replaced by "Incidents awaiting
a person": severity chips, a search, a compact table by severity then age, the first incident
opened, and a states section for the ingress not told, a filtered subset and the Needs attention
row; signed off under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md "SDN C1999: SdnResponses
revised for incidents"). The `sdn-responses` shots (1440, 1280 and 390) now plant two incidents:
the scan from 192.0.2.1 seen on three switches, its ingress s1 told from the topology, opened by
`?incident=<id>`; and a flood from 2001:db8:8::3 on one switch, its ingress not told.
`sdn-responses-held` and `sdn-responses-stale-held` open the same incident before pressing its
Preview, so the held card is drawn inside it. Read beside the board at 1440: the summary, the
card's head and words, the chips and search, the column heads, the row and the opened detail
line for line; one deviation, the opened incident's chip (below). At 390 the header row is
hidden and each row wraps in three lines. The stale and suspended shots are otherwise
unchanged. Rows changed below: Responses' summary, the incidents card and the opened incident
(new), the head, its actions, Needs attention, and the ingress-not-told and subset states (new).

**Compared again 2026-10-28 ~15:0x UTC for C2082** (the every-carried-field check sees the SDN
payload, `g`): one template line changed, `_sdn_responses.html`'s Allowed risk select, whose
options are now drawn from the view's `risks` (`modes.RISKS`, carried and drawn nowhere) instead
of written out; for low and medium the select renders byte for byte as before (checked by
rendering both), so no pixel moves. The payload trims (the stored read without its raw `value`,
the mode as `mode` and `words`, no `remove_why`, no expired count) change no drawing. Every
`test_sdn` shot taken twice, this change and the commit before it (8e01c4b6, through
scripts/nmas-control), and the page shots compared pixel by pixel: the only differences are the
run's own data (the log's and the stamps' times, "read 1 min ago" against "just now", a
response's cookie, wrapping one line in `sdn-responses-held`), and the top bar's AI chip caught
reading or read. No region's verdict changes.

**Compared again 2026-10-28 ~14:1x UTC for C2077** (a lost response a newer response already
answers: `_sdn_view.html` draws it **Answered**, naming the newer response, with no
Re-apply…): `SdnFlows.dc.html` revised in the agent's copy of the project folder (s2 draws a
Not in force line with Re-apply… and an Answered line, the newer response's flow installed and
the lost ones missing in its table, and a builder's note; signed off under the Phase 7 mode,
docs/STANDING_APPROVAL_LOG.md "SDN C2077"), and a new shot beside it, `sdn-flows-answered`
(1440, 1280 and 390): the lab above with the `sdn-flows-lost` data, then the awaiting scan
confirmed by a person as a newer drop of 192.0.2.1, recorded 30 s before the read for 600 s and
in the capture's table, read again. The shot refuses to run unless the page draws the answered
line and no Re-apply… form (its data once drew Not in force: the shot's lost record named no
rule, so nothing could cover it; both records now carry the scan rule, as every response's
does). At 1440 the Answered line sits under Add flow… where the board draws it, the newer
response's id with its operation beside it in faint, its action and source, its clock time in
UTC, "Nothing to re-apply." and the (i); at 390 it wraps above the table. The `sdn-flows-lost`
shots were taken again: unchanged (Not in force with Re-apply…). The page's Needs attention count
fell from 17 to 16 between the two (the lost response's row resolved, C2070; the confirmed scan
no longer awaits). The board draws both lines on s2 of four switches; the capture has one switch
and one lost response, so each state is shot on its own (`sdn-flows-lost`, `sdn-flows-answered`).

**Compared again 2026-10-28 ~09:3x UTC for C2003** (never a frozen page shown as current:
`_sdn_view.html` draws a hidden note under the tabs on every tab, which static/js/nmas_v2.js
`staleNote` shows past the region's promise, the SDN reader's page promise of 90 s, or while the
live channel is down): `SdnResponses.dc.html` revised with a states section drawing the note's
three states (signed off under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md "SDN C2003"), and
two new shots beside it, `sdn-responses-stale` (1440 and 390: past the promise, nothing open)
and `sdn-responses-stale-held` (1440: a preview open, a redraw held, then past the promise).
Each shot sets the note's stale moment in the past instead of waiting 90 s, so its "Last
updated" reads "just now" where the board reads "2 min ago". The `sdn-responses` shots are
otherwise unchanged (the note is hidden while the page is current); the board's states section
sits below its rules card as a section of states, not a place on the page: the page draws the
note where the section's note says, between the tabs and the summary.

**Compared again 2026-10-28 ~04:0x UTC, the three changes below merged** (C2001's hold and
C2018's re-apply each changed `_sdn_op.html`, compared apart in their own trees): the SDN shots
taken again from the merged tree (`tests/test_board_shots.py -k test_sdn`, 1 passed), and
`sdn-responses-held` (1440) and `sdn-flows-lost` (1440) read: the hold's note with Show it now
above the open preview, the Mode card's stage line and Turn AUTO on drawn disabled with its
reason, and the Not in force line with Re-apply… above s1's flow table, each as its region
below says; nothing else moved.

**Compared again 2026-10-28 ~03:1x UTC for C2001** (an announcement never takes an open card
away: `_sdn_op.html` and `_sdn_flow_form.html` carry `data-holds-live`, which static/js/nmas_v2.js
reads to hold the region's live redraw): a new shot, `sdn-responses-held` (1440 and 390, no
board), the scan's preview opened in place and the SDN announcement dispatched, the redraw held.
The markup otherwise draws nothing new (the attribute is not drawn), so the `sdn-responses` shots
are unchanged; the hold's note is one region, below, a deviation. The operation card itself
stays **later** against SdnResponse (this shot is the first click-driven one, and is not a
region-by-region comparison with that board).

**Compared again 2026-10-28 ~02:5x UTC for C2009** (AUTO only on a network marked lab,
PHASE8_PLAN 17.7's guard; `_sdn_responses.html`'s Mode card): the `sdn-responses` shots again
(1440, 1280 and 390, beside `SdnResponses.dc.html`), Default not marked, and a new shot,
`sdn-responses-suspended` (1440 and 390, no board: AUTO turned on while Default was marked lab,
then Default marked production). The three regions below are what changed; SdnResponses draws
no stage, so each is a deviation. The rest of the Mode card is as its row says.

**Compared again 2026-10-28 ~03:3x UTC for C2018** (a lost response: `_sdn_view.html`'s Not in
force line with Re-apply… on its switch, and `_sdn_op.html`'s re-apply card): Flows shot again
beside `SdnFlows.dc.html` at 1440, 1280 and 390 from the same test's new `sdn-flows-lost` shots.
The data is the lab above, plus a drop of 192.0.2.1 recorded two minutes before the read for 600
s and absent from the captured table, as after a switch restart, read again by the SDN reader.
The `sdn-flows` shots without it were compared too: unchanged, with no line drawn when nothing
is lost. The page's Needs attention count rose by the response's row (16 to 17 in the header).
The re-apply card is drawn by a click, as the other operation cards are: **later**, held by
tests/test_sdn_reapply.py and the v2 walk's provider (tests/v2_context.py `_sdn_reapply`).

**Hashed again 2026-10-27 for PHASE8_PLAN 17.1 S7** (the AI's classification and Classify on an
awaiting response, `_sdn_responses.html`): the two regions below compared by reading the
template against SdnResponses' region list, with no new shot; the classification's region is
**later** until a shot plants one, and Classify is a deviation.

**Hashed again 2026-10-27 for C1968** (the Lab 8 walk's step 10: a response stays awaiting a
person when its threat stops, and a refused classification is said with its call): the two
regions below compared by reading `_sdn_responses.html`'s awaiting card against SdnResponses'
region list, with no new shot; both are additions the board does not draw, each a deviation.

**Compared again 2026-10-27 ~18:0x UTC for C1971** (the loop's log, `_sdn_log.html`, added to
the templates compared, and its include in `_sdn_responses.html`): the loop's region read
against SdnResponses' log, with no new shot; its scroll, Run and Download log are a deviation.

**Hashed again 2026-10-27 ~19:1x UTC for the Lab 8 walk's objective 3.1** (the response policy:
each rule's allowed responses drawn in the rules table and set under it; a response proposed
with no action when the policy could not be read; `_sdn_responses.html`): the two regions below
compared by reading the template against SdnResponses' region list, with no new shot; both are
additions the board does not draw, each a deviation. The loop's log region is unchanged here
(its lines' words changed, not its markup).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | SDN under OBSERVE, between Topology and Logs | SDN between Topology and Show commands (Show commands, absent on the board, stays before Logs), with its icon | **same** |
| Heading and line | "SDN · Controllers" / "SDN · Flows" and the board's line | the same words, with the page's (i) to the manual's SDN page | **same** |
| Tabs | Controllers, Flows, Responses, each a link | Controllers, Flows and Responses, each a link (S8 to S10 built) | **same** |
| Controllers' summary | "2 controllers · 1 connected · 1 not answering · 4 switches · read 18 s ago" | the same shape, counted from the read ("1 switch"); the age on hover too | **same** |
| A connected card's head | name, connected chip, Test connection, Edit connection, (i) | the same; the (i) is beside Test connection, whose manual section it opens (the rule: "How does this work?" right after its control) | **deviation** (log: SDN S11: the card's info link beside Test connection) |
| Driver, Northbound, Southbound | "Ryu (ofctl_rest) · built", the URL and "TLS not used", the southbound and "informational" | the same | **same** |
| Version | "Ryu 4.34" | "not reported (Ryu's ofctl_rest reports no version)": the driver reads none | **deviation** (log: SDN S11: Version "not reported", Ryu's REST reports none) |
| Cluster role | "standalone (this driver reports no cluster)" | "not reported (this driver reports no cluster)": nothing read says standalone | **deviation** (log: SDN S11: Cluster role "not reported", never assumed standalone) |
| Switches | N connected, each DPID a link, "discovered via this controller, not adopted" | the same; each DPID opens its flows on Flows (`?q=<dpid>`), since the switch's own device page (board 5) is a later step; past 12, "and N more, on Flows" | **deviation** (log: SDN S11: a DPID opens its flows on Flows until the switch's device page) |
| Can | the capability chips, "read topology: not offered by this driver" | the same | **same** |
| Controller's own flows | "cookie 0", the note | the same | **same** |
| Last read | "18 s ago · flows, port stats and meters of 4 switches, 0 failed" | the same shape | **same** |
| Not answering | notice: since when, what failed, reads in a row, "flows below are as last read", "a row on Needs attention until it answers"; Driver; Switches at the last good read | the same, but no Needs attention sentence: that row is a later S11 step and the page does not claim it | **later** S11's Needs attention rows (controller unreachable) |
| Empty state | "No SDN controller is connected to this network. Add one in Settings › Integrations." with the link, nothing else | the same (tests/test_sdn_v2.py `test_the_empty_state_is_the_board_s`, not shot) | **same** |
| Not read yet | not drawn | a connection saved before the reader's next run: "Not read yet. The SDN reader reads every 30 seconds"; the store never read, or its last attempt failed, said above the cards | **deviation** (log: SDN S11: "not read yet" and the reader's own failures said) |
| Flows' summary | "4 switches · 61 flows: 3 Mercury's · 57 the controller's own · 1 unauthorised · 1 of Mercury's missing · 1 meter · lab-controller, read 18 s ago" | the same shape over the capture ("1 switch · 9 flows …"), every controller named | **same** |
| Granularity note | under the summary, once, when it limits a rule | under the summary, per switch whose flows are L2 or L3 only, in closed_loop's words (shot with the capture's L2 flows alone in tests/test_sdn_v2.py, not at 1440) | **same** |
| Filter | text, "Hide the controller's own flows" ticked, Show | the same | **same** |
| Trace a packet… (C2578; sdn-trace.html, artboard A) | beside the search, opening Topology › Path… on Flow tables with the form open | the same, after Show, with its How does this work? | **same** |
| Switches folded | a `<details>` per switch, the wrong ones open, chips (unauthorised, missing, as expected), counts | the same, kept open across redraws (`data-keep`) | **same** |
| A flow row | owner chip, priority, match, actions, packets, timeouts, cookie, Remove… (SdnFlowEdit: Edit… and Remove… on each flow row) | the same columns; the unauthorised row's why under its chip; Remove… on every flow and Edit… on Mercury's, each with its (i), each opening the editor in a row under the flow | **same** |
| Add flow… | SdnFlowEdit: "Add flow… sits on each switch in the list" | Add flow… with its (i) at the top of each opened switch | **same** |
| Mercury's flow | "Mercury's installed as expected", "Its response" link | the same chip and words; no response link (a flow's operation is read on History, not yet linked from its row) | **later** S11 (a flow's response linked from its row) |
| A lost response (C2018) | revised for C2077: s2's "Not in force" line, "Rate-limit the source (192.0.2.40): 1 flow (…0b) and meter 3 missing, 6 min 40 s of its hard timeout left (until 10:46 UTC)", Re-apply… and How does this work? | under Add flow…, one line per response the switch lost before its hard timeout: "Not in force", the response's action and source, what is missing (its flows' cookies, its meter), the time left and the expiry's clock time, then Re-apply… with its (i); the switch opens, as one with something wrong does; at 390 the line wraps above the table | **same** (drawn first as a deviation, log: SDN C2018; the revised board draws it) |
| A lost response answered by a newer one (C2077) | s2's "Answered" line (neutral): the lost response's action and source and what is missing, "and a newer response answers the same threat on this switch: response resp-… (operation sdnop-…), <its action and source>, in force until 10:52 UTC. Nothing to re-apply.", How does this work?; no Re-apply… | the same words and place (shot `sdn-flows-answered` at 1440, 1280 and 390): the badge muted, the operation in faint only when it differs from the response's id, the clock time with its full UTC time on hover, the lost response's operation and expiry on hover of its name; the (i) opens the re-apply section; its flows stay "Mercury's, missing" in the table with the reader's words, as the board's do | **same** |
| A record not installed | "Mercury's, missing" for one expired at its hard timeout, "nothing to do" | expired is "Mercury's, expired", neutral, not counted missing (S5's classify tells expired from missing); missing stays warn | **deviation** (log: SDN S11: an expired flow is "expired", never "missing") |
| The board's departure note | the unauthorised flow a Needs attention row | not drawn: that row is a later S11 step | **later** S11's Needs attention rows (unauthorised flows) |
| Meters | switch, meter, rate, packets in band, owner chip and "its response" | the same columns; the owner from the flows that use the meter; no response link | **same** |
| Phone width | each tab stacked: summary, cards, a flow row a block, tables scrolling in their box | the same; a controller's card keeps its whole list, stacked, where SdnPhone draws a one-line card | **deviation** (log: SDN S11: the phone's controller card keeps its fields) |
| Responses' summary | revised for C1999: "4 awaiting approval · 4 incidents seen on 56 switches · mode HITL · the loop running every 10 s" | "2 awaiting approval · 2 incidents seen on 4 switches · mode HITL · the loop stopped", counted from the shot's two incidents | **same** |
| Incidents awaiting a person (C1999) | a card headed "Incidents awaiting a person" with "by severity, then the longest waiting · one response each, at the switch the source enters by"; severity counts as filter chips, a search and Show; a table: Severity, Rule, Source, Switches, Age, AI verdict, Proposed; rows by severity then age | the same card, words and columns (1440 and 1280); the chips link to the filtered tab and redraw the region; each row a closed `<details>` whose summary is the row, opened by a click; at 390 the header row is hidden and each row wraps, its switch count saying "3 switches" | **same** |
| An incident, opened (C1999) | the detail under its row: "SDN scan from <source>, seen on 50 switches", the detection line "Detected … on <dpid>: …", "Ingress: the ingress switch is <dpid>: the controller's topology (read …) lists <source>'s host on its port 1. Grouped within 60 s, …", "▸ Seen also on 49 other switches · nothing is proposed there; …", the AI box, "Proposed: … on <dpid> …", the actions | the same lines in the same order, opened by `?incident=<id>` (Needs attention's link) in the shot; the seen-also list opens to one line per switch (its DPID, port, controller, time and words) in a box that scrolls; the AI box as the row above; the Proposed line, and the row's Proposed column, name the switch by its name (NetBox's, else its own description, never "None"), its DPID on hover and drawn only where nothing names it | **deviation** (log: The Lab 9 hardware's Responses items, the switch's name and the inactive warning, 1) |
| An awaiting response's head | revised for C1999: the incident's title with "seen on N switches" and a red severity chip "high" | the title as the board's; the chip beside it is the detection rule's confidence, labelled "confidence high" (its hover says it is not the threat's severity), since the severity is the row's first column and an unclassified incident has none | **deviation** (log: SDN C1999: the opened incident's chip names the rule's confidence) |
| The AI's classification | an AI-marked box: threat, severity, model and cost, evidence ids, the recommendation | when a classification is kept (S7, 2026-10-27): a box marked AI with the threat or "No threat", its kind and severity, by whom (the loop or a person) and when, the model and cost (the call's id on hover), the reasoning, the recommendation with its catalogue action, the devices named and the evidence ids cited; with none, one line naming who chose the action (the catalogue's default, chosen in code, and why no AI classification was made). Compared by reading the template against the board's list, not yet shot: the harness's `sdn-responses` shot plants no classification | **later** a shot with a kept classification (tests/test_board_shots.py) |
| A severity the effect's floor raised (C2021) | not drawn: the box's severity is the model's | after "severity high", "(raised in code from the model's medium: the flow's effect sets the floor)", the floor's words ("at least high: the flow diverts (its effect, decided in code from the switch's table)") on its hover; nothing added when the model's rating stands. Read from the template and tests/test_sdn_classify.py's rendered card, not shot | **deviation** (log: SDN C2021: a severity the effect's floor raised is said on the AI box) |
| Its actions | revised for C1999: Classify again, "for 600 s", Preview the drop traffic from the source…, a reason field and "Dismiss the incident (50 switches) with this reason", How does this work? | Classify (AI-marked) on its own line, then "for N s", Preview the <action>…, a reason field and "Dismiss the incident (3 switches) with this reason" ("Dismiss with this reason" on an incident of one switch), each with its (i); no control acts on more than its incident | **same** |
| A response whose threat stopped (C1968) | not drawn: the board's response awaits while its threat runs | "Inactive" and "Threat no longer active since <time>: the detection resolved, and this response still awaits your approval or dismissal", under the detection's line; the card otherwise unchanged, its classification kept | **deviation** (log: SDN C1968: a response stays awaiting when its threat stops) |
| A refused classification (C1968) | not drawn | the card's classification line says "AI classification refused: <why>; proposed by the catalogue default, <action> (AI call <id>)" and links "The refused answer in History" (the call) | **deviation** (log: SDN C1968: a refused classification said, its call linked) |
| Classify | not drawn: the board's box is filled by the loop | **Classify** (AI-marked, its hover the task, model and cap; disabled with the reason while AI cannot answer), and "Classify again" once a classification is kept, before Preview, with its (i) | **deviation** (log: SDN S7: a person's Classify on an awaiting response) |
| Mode | HITL and AUTO as radio rows, Reason, Until (a date), Allowed risk, Turn AUTO on… | the mode chip and its words; Reason, For (hours, at most 24), Allowed risk, Turn AUTO on; while on, who, why and until when, and Turn AUTO off | **deviation** (log: SDN S9: AUTO for N hours, not until a date) |
| Mode: the network's stage (C2009) | not drawn: the board's Mode card has no stage | one line under the mode's words: "This network is marked lab.", or "This network is not marked" (or "is marked pilot", "is marked production", or why its stage cannot be read); "AUTO is turned on only on a network marked lab until the AUTO production-readiness gate is complete" with a link to the stage on Settings › Integrations › SDN controllers (shot at 1440, 1280 and 390: not marked; at 1440 and 390: marked production) | **deviation** (log: SDN C2009: the Mode card says the network's stage) |
| Mode: Turn AUTO on off lab (C2009) | "Turn AUTO on…", pressable | on a network not marked lab, drawn disabled with its reason on the control, "Turn AUTO on (Not available: this network is not marked lab)", the server refusing it anyway, naming the stage and the gate; at 390 the button's words and its reason wrap side by side inside the card (shot at 1440, 1280 and 390) | **deviation** (log: SDN C2009: Turn AUTO on drawn disabled on a network not marked lab) |
| Mode: AUTO suspended (C2009) | not drawn | AUTO recorded on while the network is not marked lab: the AUTO chip and its words, the stage line, an amber notice "AUTO is suspended: it is recorded on, and nothing runs unattended while this network is not marked lab; each response awaits a person. Turn AUTO off, or mark the network lab.", and Turn AUTO off (shot `sdn-responses-suspended` at 1440 and 390) | **deviation** (log: SDN C2009: AUTO drawn suspended on a network marked otherwise) |
| A refresh held while a card is open (C2001) | not drawn: the board does not say what a refresh does to an open preview | while a preview, its result or refusal, or the flow editor is open in place, an announcement's redraw of the region is held; the card says at its top "Paused while you review this: newer data is waiting." with **Show it now** (busy on itself, "Showing…"; it closes the card and redraws, sending nothing); a typed reason holds as every page's field does (C459). Shot `sdn-responses-held` at 1440 and 390 | **deviation** (log: SDN C2001: a refresh held while an operation card is open) |
| Not current (C2003) | the states section: between the tabs and the summary, an amber notice "Last updated 2 min ago: no update has arrived in the 90 s it promises, so this page may be out of date." with Reload; "live updates stopped" in place of the cause while the channel is down; with a card open, no Reload and "a reload would close the card open below. Send or close it first.", or "newer data is waiting, held for the card open below" when a redraw was held; nothing while current | the same words and places on every SDN tab (shot on Responses: `sdn-responses-stale` at 1440 and 390, Reload wrapping under the words at 390; `sdn-responses-stale-held` at 1440, the note above the summary and the card's own "Paused while you review this" note kept); Reload a link to the tab's own page, Flows' filter kept | **same** |
| The loop | its state chip, "every 10 s · detect, classify, respond", Stop, the log | the same; stopped, "every N s" and Start | **same** |
| The loop's log | the latest lines, newest first, each line's time, step and words | one run whole (from its start line), newest first, in a box that scrolls; above it **Run** (each run by its job id, start time in UTC and line count) and **Download log** (the run as text); a line naming the lines drawn of the run's and its first and last times; past 2,000 lines the newest 2,000, said (C1971) | **deviation** (log: SDN C1971: the loop's log scrolls over the whole run, with Run and Download log) |
| Detection rules | the table with each threshold editable, Save thresholds…, the timeout line | the same table read-only, and the timeout line with the ceiling; no Save thresholds… | **later** S8's thresholds edited on this tab (until then written by `list_settings.write`) |
| Response policy (objective 3.1) | not drawn: the board's response takes the catalogue's action for its rule | a "Responses allowed" column in the rules table (each rule's allowed actions, its default marked), and under it **Response policy**: where it comes from, per rule a default select and a tick per other action that answers the rule, **Save the response policy** with its (i), refusals said beside it; a red notice when the policy cannot be read | **deviation** (log: SDN 3.1: each rule's allowed responses on the rules card) |
| A response with no action proposed (objective 3.1) | not drawn | "No action is proposed: the network's response policy could not be read when this was detected", in place of the Proposed line | **deviation** (log: SDN 3.1: a response proposed with no action when the policy is unreadable) |
| Needs attention | revised for C1999: the states section's row, one per incident: "SDN scan from 192.0.2.31 on Default, seen on 50 switches, awaits a person.", its incident, severity and ingress, and Open the incident | built (`attention.sdn_responses_source`) in the same words, DANGER when classified high or critical; compared by reading the row tests/test_sdn_responses_attention.py renders against the board's, not shot (no board-shot test renders Needs attention with SDN data) | **later** a landing shot with an SDN incident (tests/test_board_shots.py) |
| A port's source (C2002) | revised for C2002: the states section's four: "Source: 192.0.2.2, from the controller's topology: the one host on port 2, …" with no picker; "Source: not named: the controller's topology lists 2 hosts on port 2 (…). Choose which one beside Preview below; the preview refuses any other." with a required select "one of the 2 hosts on port 2…" listing exactly them, the Source column "one of 2"; "No source to act on: …" (amber) with no Preview and no hours field; "Source: not named: the controller's topology could not be read (…); the preview looks up the host on port 2 in the controller's topology now." | the same words, places and controls, compared by reading `_sdn_responses.html` against the board (the rendered page held by tests/test_sdn_source_from_topology.py); the preview card's source followed by "(chosen from the 2 hosts …)" or "(from the controller's topology: …)", as the board's note on state 2 draws it | **later** a shot of an opened port's detection in each state (tests/test_board_shots.py plants none) |
| Ingress not told, a filtered subset (C1999) | the states section: "Proposed at: the ingress switch cannot be told: …; proposed at <dpid>, the switch that saw it first."; "Showing 1 of 4 incidents, severity high. Show all" | the same words (`incidents.ingress`; the template's subset line); the shot's flood is an incident whose ingress was not told, drawn closed; neither state is shot opened or filtered | **later** shots of an opened ingress-not-told incident and a filtered table |
| The response's preview and result (SdnResponse) | the card in place: what it does, exactly these requests, what will not happen, Verify, checks, bound hash, Send N requests | drawn in place by a click: what it does, the detection and its checked parameters, exactly these requests, what will not happen, the warnings, Verify (its limit said), where the loop logged the threat no longer active a warning above Send naming when ("No longer active: … at <time>: no switch has shown it since. Sending is still your choice …"; log: The Lab 9 hardware's Responses items, the switch's name and the inactive warning, 2), the bound hash, Send N requests; the result: outcome, what was sent, Verify, counters, rollback, the record | **later** a click-driven shot (the harness shoots pages) |
| The flow editor (SdnFlowEdit) | the form, the prerequisite refusal, the preview, Edit's and Remove's words, Explain this flow table (AI) | the form, the refusal naming the field, the preview card; Edit's and Remove's words; no Explain (S19, after cost safety) | **later** a click-driven shot; Explain is S19 |
| Responses at phone width | stacked | the card's fields and buttons wrap inside it (390 shot) | **same** |

### Board F (Lab 9 B3): link failure, the capability matrix, the loop's run-for bound

| Region | Board | Built | Verdict |
|---|---|---|---|
| Link failures' place | F: the link card in the left column, the loop card beside it | its own card, "Link failures", under the incidents, full width; drawn only while a card is open (or the store cannot be read) | **deviation** (log: Board lab9-sdn F built, 7) |
| The card's head | "Link down: of-eos-1 port 3 to of-eos-2 port 3" and "awaiting approval" | "Link down: <dpid> port 3 (<name>) to <dpid> port 3 (<name>)" and its state chip (awaiting a person, verifying, rerouted, verified, not rerouted, cannot tell, couldn't read now) | **deviation** (log: Board lab9-sdn F built, 1) |
| Seen | the time, the port reported down and the link no longer listed, the reads | the time and the detection's words (the end that reported it and how, the controller listing it or not, the reads gone), its confidence | **same** |
| Traffic on it before, Backup | the rate and host pairs before; the backup path and no fast-failover group | Hosts behind it (each end switch's hosts by address, IPv4 and IPv6) and Reroute (the verify's words, who and when, Each host pair traced opening to every pair) | **deviation** (log: Board lab9-sdn F built, 2) |
| Proposed, Mode | a reroute of 6 flows; HITL with AUTO's network and expiry | no Proposed line (Mercury installs no reroute); Mode: HITL and its words, or AUTO verifying at each pass for at most 75 s | **deviation** (log: Board lab9-sdn F built, 1) |
| The card's actions | Preview the reroute…, Dismiss…, How does this work? | Verify the reroute (busy "Tracing…"), a reason and Dismiss with this reason, each with its (i); "Nothing is sent by either" under them | **deviation** (log: Board lab9-sdn F built, 1) |
| The fast-failover note | "On a switch with fast-failover groups … failed over in the data plane" | not built: no driver reads group features | **deviation** (log: Board lab9-sdn F built, 2) |
| The loop | Every, Stops by itself (at its time, run for N min, or at the AI day cap, or on Stop), Started | Started by whom and when; "Stops by itself at <time> (run for N minutes), or after M passes (K so far), or on Stop" while it runs, the time the board's "at 14:20 UTC" (the viewer's zone, UTC on hover; it drew an age, "just now", until 2026-11-20); stopped, the bound's line | **deviation** (log: Board lab9-sdn F built, 3) |
| Run for | 20 minutes, 5 minutes, 1 hour, Until stopped (at most 24 h) | 5, 20 (selected) and 60 minutes, beside every N s and Start | **deviation** (log: Board lab9-sdn F built, 3) |
| Stop, Download the run's log | both | Stop, and Download log on the log panel, as built before | **same** |
| Rules | in the loop card, with Answered by, Link down "new": "port down, or a link gone for 2 reads", "reroute; verify failover" | the Detection rules card's row: "a link the topology held: a port reports its link down, or the controller no longer lists it", "at once on a port down; 2 reads gone", "port descriptions and the controller's links; a fact, never classified", "the reroute verified (Mercury sends nothing)" | **deviation** (log: Board lab9-sdn F built, 4) |
| Edit thresholds… | the button | not built, as the rules card's row above says | **later** (the rules card's Save thresholds…) |
| The matrix's head | "What each switch can do", read from the controller (features, meter features, group features, table features), Read again | the same title and Read again (busy "Reading…", its (i)); read at <time> (description, meter features, table features), or "not read yet" | **deviation** (log: Board lab9-sdn F built, 5) |
| The matrix's rows | one row for ovs-1, ovs-2 together; OpenFlow 1.3 or 1.0, Tables, Meters, Fast-failover groups, Rewrite as chips | one row per switch (its name, or DPID, and its description); each column a chip, green yes, red none, amber not read (its words on hover); fast failover always not read, "group actions: yes" beside it where a table lists GROUP; at most 50 rows, the switches that cannot do something first, "N of M switches drawn" past it | **deviation** (log: Board lab9-sdn F built, 5) |
| When it cannot | rate-limit → drop, or meter at an OVS switch; reroute by flows; DNS via ovs-1; meters unread: rate-limit refused until read, drop offered | rate-limit → drop where the policy allows; meters not read: the rate limit's preview reads them, a drop offered; no rewrite; link failure: the reroute verified | **deviation** (log: Board lab9-sdn F built, 6) |
| The note | "Not read and none are different states" | the same words under the table, and the fallback in one line | **same** |
| A classification decided in code | not drawn | the AI box marked Code, "decided in code, no AI call", its reasoning the shape's figures; the table's verdict column marked Code (C2305) | **deviation** (log: Board lab9-sdn F built, 8) |
| Phone width | not drawn | the cards stack, the matrix scrolls in its box (`table-wrap`), not shot | **later** (a 390 shot) |

Compared again 2026-12-07 (C2842): `_sdn_responses.html`, `_sdn_apps.html`, `_sdn_dhcp.html` draw each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `dae5eaa8f71201cef7d23047bfafea3cb626d5364a20ec2a31a7595f835e43fe`.

Compared again 2026-12-08 (C4135): Flows' Analyse card draws one warning line under its bar when the latest kept snapshot was collected more than an hour ago ("This snapshot was collected 9 days ago: Collect now first, so Analyse reads the network as it is now."), in the card's existing `notice notice-warn` style, and not while a collection runs; a snapshot under the hour draws nothing new, so the board's Analyse region is unchanged at rest. Every verdict stands. Templates sha256 before: `f265310b0a1cd6cd9f20e31e7c5f198eb338b4cc9e0489a8149f16c22536f266`.

Compared again 2026-12-09 (C2710): the deploy plan's conformance table (`_sdn_app_deploy.html`) draws artboard C's five columns, each switch's profile entry, the versions it speaks, the hello limit, the common versions with the controller's hello against that limit, and the verdict; region "C: conformance" moves from **later** to **same**, read against the artboard, not shot. Every other verdict stands. Templates sha256 before: `f910913bb76c3bab260332cf32ccb4ee3b6f0470e44876dde33d10d2961d86be`.

Compared again 2026-12-17 (C2860): the NSOT export card (`_sdn_export.html`) reads NetBox in a job, so while a preview or a commit runs the card it was pressed on stays drawn with that control busy on itself, "Reading NetBox…" on the card at rest and "Committing…" on the preview, until the answer replaces it, as board nsot-export's callout says ("Busy on itself until the result replaces the card"); the busy commit draws no Cancel, since a commit under way is not taken back. Its colours, words and layout are the artboards' busy states, so every verdict stands, read against the artboards, not shot. Templates sha256 before: `38b76bb1a5bad51d7abf31238516f796db2c8cec85e9522579940cd4702357f9`.
Compared again 2026-12-18 (C4134: after Collect now, the card drew the new snapshot only on a reload): `_sdn_analyse.html`'s card carries `data-live-part`, an attribute only, so the region's next live redraw draws the card the server draws then; nothing drawn moves. Every verdict stands. Compared by the template's diff and `tests/test_sdn_collect_live.py` in a real browser, not by new shots. Templates sha256 before: `0153d49ed5dc2ee0ac1cdae550a1913dcb8b1977fa6bfc1138bd3be4ce5628c2`.
Compared again 2026-12-18 (C3543, "a title is a summary of at most 70 characters"): `_sdn_op.html`'s policy preview is headed by the policy's words, its id and the switch's DPID the faint line beside the heading; a response's, a re-apply's and a flows preview's headings are as before. And a link-down card on SDN › Responses is headed by each end's switch and port number ("Link down: <DPID> port 2 to <DPID> port 2", from the module, the template unchanged), the detection's words under it naming the ports. No region moves; every verdict stands. Compared by the template's diff and `tests/test_sdn_policies_v2.py`, `tests/test_sdn_link_failure.py`, not by new shots. Templates sha256 before: `0f10ab09043514e7b948a44306fbe3a2d7e2547ffe9a0e1314008782c6db80ba`.
Compared again 2026-12-18 (C3390): `_sdn_log.html`'s box carries `data-live-part` when it draws the newest run, so a live redraw brings the newest run's new lines after a person picks it; nothing drawn changes. No region moves; every verdict stands. Compared by the template's diff and `tests/test_sdn_log_live.py` in a real browser, not by new shots. Templates sha256 before: `bff007d66d25fdbdc11a4d7f05177762a10b54cd4d40894c4df8bee4ab28220f`.
Compared again 2026-12-31 (C2791): a controller app deploy's preview reads the controller host, the controller and each app's /health in a job, so `_sdn_app_deploy.html` draws two states the board does not: "Reading <controller>…" with an info chip, saying nothing is sent and that In progress keeps it, in the plan's slot until the job announces, then the plan (artboard C or D) in its place; and "No plan for <controller>" when the job stopped or this server no longer holds it, naming why and that nothing was sent. `_sdn_apps.html` loads a preview reopened from In progress, as it loads a deploy reopened there. The plan, its refusals and the redeploy are drawn as before, so every verdict stands; a deviation (log: C2791: the deploy's preview reads in a job). Compared by the template's diff and `tests/test_sdn_apps_v2.py`, not by new shots. Templates sha256 before: `6c6797d226bdfede95e1acc8e487647427d6e0a9f8be89b8d63ebbd1cafbbb93`.
