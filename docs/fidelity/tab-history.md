# Fidelity: the device page's History tab

The History tab as built, compared region by region with its approved board (C650's step), after
the operator's walk W1 (2026-10-16, steps 4 and 7, on s1 and s2). Read from shots of the board
and the page side by side, in the same headless Firefox, on `tests/test_device_v2.py`'s lab with
r3's records written by the real paths as `tests/test_device_history_v2.py` writes them: its
golden (r2's real configuration, Source: capture), an intent commit (the extraction), a failed
deploy receipt and a deployed one (`tests/test_board_shots.py::test_tab_history`). The same
records drawn on the History page are `history-real` in docs/fidelity/history.md, so the two are
compared on one set of rows. Read beside them: the operator's W1 capture 05 (s1's tab with the
walk's two reads at its top, among the fleet's measured, persist, intent, golden, receipt and
break-glass rows of the days before), at about half desktop width.

Boards: `HistoryTimeline.dc.html` (board D, 1280) on the "NMAS v2 mockups" canvas, page
"Coverage (built), templates, stepper, History", signed off 2026-10-03 and built (C369):
History as one timeline, "a device's History tab is this timeline filtered to the device: the
same reader, the same rows, the same drawing". The board draws the History page; this tab is
its rows. Before it: NSOT_STAGE7_PLAN 1g, step (a).
Shots: the board at 1280; the tab at 1280, 1440 and 390, its rows closed (`tab-history-rows`)
and the newest opened (`tab-history-open`).
Compared 2026-10-16.
Templates compared: templates/v2/_history.html, templates/v2/_timeline.html, templates/v2/_activity_views.html, templates/v2/_ack_withdraw.html
Hashed again 2026-11-11 for declared fault drills (the operator's decision of that day):
`_history.html`'s region also re-reads on `fault_drills` (a declaration made on the device),
so its "Fault drill declared" row appears without a reload. Nothing drawn moved; compared by
the template diff, not a new shot. Templates sha256 before:
`53a8b6f37937d8cddee580ff3b58e06d8c06ee1aca170e39e89459561bfb98e7`.
Hashed again 2026-11-12 (board E2a, the gate's findings): a row's "The identity as recorded"
is drawn after the row's own record, closed, with its key (`data-keep`), where it followed the
By line; nothing else on a row moves. Compared by the template diff, not a new shot. Templates
sha256 before: `5691061858da3dd121bbe823255a4b7a02ff0733c93d3b35a703905fcf610383`.
Hashed again 2026-11-12 (C3172, C3175: the operator's findings of that day): an opened row's
body gains **Open the card** for a run whose record keeps its steps (a self-healing run, a
telemetry re-subscribe or re-add), which replaces this tab with that run's card on the same
page; no board draws it: **deviation** (log: History rows open their run's card). A
self-healing row's closed "Details for the record" draws each person by display name. Nothing
else on a row moves. Compared by the template diff, not a new shot. Templates sha256 before:
`e9b6df42068ea6324e37a2f6c3f9223a0c3dff25dbd61e6fe2ad357731ff15ca`.
Hashed again 2026-11-12 (the incident page's first slice, the operator's item 5): in
`_timeline.html`, which this tab draws as History does, an opened self-healing row draws
**Open the incident**, a link to its incident's own page, beside **Open the card** (alone on a
decision that ran nothing); no board of this tab draws it: **deviation** (log: Board
incident-page F built for History, 1). Nothing else on a row moves. Compared by the template
diff, not a new shot. Templates sha256 before:
`0e2cffcd1a0461b1f655b1db15854992c3200f973ebf2c91e33540f82e992321`.
Compared again 2026-11-13 (C3290): `_timeline.html` draws a row's words, marks, detail, correction and record values through `people | times` (routes/v2.py), so an instant in them, and a record's value that is one ("Saved in Grafana"), is `_macros.clock`'s, in the viewer's kept zone with the UTC instant on hover. No element moves and no region's verdict moved; compared by the template's diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `1e67c43a40e0b35b97f7f065f0b7bfa651ba250e6928d3fd11fe4ed1c02f510d`.
Compared again 2026-11-13 (C3399): `_timeline.html`, which this tab draws as History does, draws a run of adjacent rows alike in kind, what, devices, who, outcome and marks as one closed row in the row's own place ("×N", the first and last times through `clock`), opening to each row drawn by the same `timeline_row` macro; a row with a commit or an AI call always stands alone. The tab's board draws one row per record: **deviation** (log: History: a run of alike rows is one row, ×N). Nothing else on a row moves; compared by the template's diff and the device tab's render (tests/test_history_grouping.py's device-tab test), not by new shots. Templates sha256 before: `4fc80791c3ace9bf178c4c29ae6f02690fc341ca9ad835b02bf6f86537699004`.
Compared again 2026-11-13 (the operator's approved rule, "no Device column on a device's own History tab"): `_timeline.html`, drawn with the device named (`here`, this tab alone), draws no Device heading and no Device cell, the list's grid one column fewer (`.hist-own`), its width given to What; what the cell said beyond this device joins the line's marks ("with" the other's name, "with 8 other devices", "every device", "fleet"). Board D draws the Device column on the tab: **deviation**, the Columns and Device regions below (log: A device's own History tab draws no Device column). No other region's verdict moved; compared by the template's diff and from new shots at 1280 (~/Documents/nmas-reports/captures/gui-overnight-2/fixes/3-tab-history-before.png and -after.png), the cells under their headings in a real browser (tests/test_v2_layout_in_a_browser.py). Templates sha256 before: `de9b8fbf6ebdacf05f77213869780a59e790f334b4d473cb0b9c297ae66da7db`.
Compared again 2026-11-13 (C3466; the operator's approved rule, "raw UTC anywhere left"): Jump to's day is the viewer's day in their kept zone, as every time on the tab is drawn. `_history.html`'s date field keeps its place, size and words, its accessible name now "Start the tab at the end of this day" (it ended "(UTC)"), and the count at a jumped-to day reads "Showing the N on or before <day>" (it ended "(UTC)"). The day's rows are that day's 00:00 to 24:00 in the viewer's zone (`history_sources.parse_day` with `routes.v2.viewer_zone`). No element moves; the Jump to region below is amended in its words and keeps its verdict and its log line; logged (docs/STANDING_APPROVAL_LOG.md, "Jump to's day is the viewer's day"). Compared by the template's diff and the tab's render in a zone ahead of UTC, one further ahead and one behind (tests/test_history_paging.py, `TestTheDayIsTheViewers`), not by new shots: the two changed strings are a hover name and five characters fewer in one line. Templates sha256 before: `8a33920182f299ecd0cef8f8ff36de02ad50eb990e41dcfaaef8cf3588f7bafc`.
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; 93120b2f, c4948c2c and 74303566): `_timeline.html`, which this tab draws as History does, opens a run's own home from Open the card (an approved plan's step: its incident's card; 93120b2f) and draws an AI call's "Show the prompt and the answer" busy on itself while its view loads (c4948c2c, its busy span corrected in 74303566); `_history.html` is unchanged. The AI call's view itself is compared in docs/fidelity/history.md. Shot again from this tree (`tab-history-rows`, `-open` at 1440, 1280 and 390 and `tab-history-ai-call-open` at 1280; tests/test_board_shots.py's `test_tab_history` and `test_history_ai_call`) and read region by region against this record's verdicts: every verdict stands. `HistoryTimeline.dc.html` is the canvas's, not on disk, so it was not re-shot. Templates sha256 before: `ed62780b1450d969d4cfbb0fa05e14b8e4f213bebac16c4d03eb83f9339368c5`.
Compared again 2026-11-24 (C3087): the shared timeline row (`_timeline.html`) draws an
operation's stored reads as buttons before its record, as docs/fidelity/history.md says; no
element moves. Templates sha256 before: `8bd7a58693d38b2b025b97f11b5e0b512723e0257bda40e9ae1ec294e04b76fd`.
Compared again 2026-11-24 (C2851): the tab's region hears `heal_decisions` too; its trigger
alone, nothing drawn moves. Templates sha256 before: `5df5280c1aaa5976fd27ec89059432687afdb5eba590a9ef8406eb5a22e00ce4`.
Compared again 2026-11-26 (Stage 5 step 6): the tab opens with C's sentence, its newest record ("r3's newest record, 2 min ago: Deployed: deployed."), never a count of a page of 50; the tab is drawn as a section, no box. One deviation logged (Stage 5 step 6: the History tab's sentence). Templates sha256 before:
`3effc06bbcc5eb45eb3848bed8126e89e552bc5cdcb54700e2e336735063d702`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `f6accafa5627e3150d54b78969b4f90bd86be639e8d466295806a0988534aff1`.
Compared again 2026-12-04 (C4452 step 7b, the fork only; board device-header D, docs/STANDING_APPROVAL_LOG.md, "Board device-header"; `_activity_views.html` compared here from now on): this tab is the Activity tab's first view, Changes; a row of two views, Changes and Logs, at its top, the one shown chosen, each opening the other in place with its address pushed: **same** as board D (shot from this tree in Firefox at 1280 and 390, `device-header-activity`, and pressed in tests/test_device_health.py's browser walk). Nothing below the views' row moves; every verdict below stands. Templates sha256 before: `0744072bb29f0b2f677c20b0163beeab221ac5735fed2b5fe806e3461adbbfb4`.
Compared again 2026-12-05 (C4452 step 12b, the fork only): in `_timeline.html` a row's red badge is the same rule as before, now called from Python (`row_failed(e.kind, e.outcome, e.marks)`, `history_sources.failed`, which Activity's bars count by), so no row's colour moves and every verdict stands; compared by the template's diff and tests/test_activity_days.py, not by new shots. Templates sha256 before: `383e5ac93af089191feac1524245b4621449b0c46b14ada507c08deb34d4e9e4`.
Compared again 2026-12-05 (C4459): `_timeline.html`'s `timeline_rows` and `timeline_page` take `days` (off by default), with which Activity's list heads each day; this tab passes none and draws as before (tests/test_activity_list.py's `test_draws_no_day_heads`). No region moved. Templates sha256 before: `38bc89d338d1b2ec702f7361c2b212c871c1f27fc25cd43fa47c36f471d445ac`.
Compared again 2026-12-08 (C2406): `_history.html`'s `hx-trigger` hears `nmas:history` alone, with a 2 s delay, in place of its ten data keys; History's timeline does the same. The attribute and its comment are the template's only change (`git diff`: those lines), and it draws nothing: the tab renders the same bytes but that attribute. Every verdict stands. Templates sha256 before: `579c60e5983eefd8d4b0dfeb62c4073050f90b42fd1996ec9f4c7dbba6d81c2d`.
Compared again 2026-12-11 (C1759): `_timeline.html`'s **Show the change** window carries `tl-window`, as History's does (one template draws both): an opened change takes its own full line under the row's links and its long lines scroll inside its box, never widening the tab. Nothing drawn moves before it opens; every verdict stands. Compared by the template's diff and History's browser test (tests/test_history_change_window.py), not a new shot.
Compared again 2026-12-13 (C4529): `_timeline.html`'s day heading carries `data-key="day-<date>"`, drawn only with `days`, which this tab passes none of, so it draws as before (tests/test_activity_list.py's `test_draws_no_day_heads`); no region moved, and every verdict stands. Compared by the template's diff, not a new shot. Templates sha256 before: `db7c1d9eaacba3b5fa634f70f0a954048d1ea514896bc5f63fa809814768aeb3`.
Compared again 2026-12-19 (C1793): `_timeline.html` names one more event kind, **endpoint**, drawn with the chip every kind has, in the muted colour; its rows are drawn as any other event's, and the kind filter's "What happened to a device" heading gains **Endpoints seen and moved**. The Timeline with no kind chosen leaves the kind out (log: Board top-search revised: G). No region moved and no other element changed; every verdict stands. Templates sha256 before: `a16f7fd6c9cdce8e524afe6821d914e92a1ded75cfd5c357e766a7251c210bce`.
Compared again 2026-12-20 ((C3698, the same day): the hover of Open the card on a row whose card is a page of its own says "This run on its own card, step by step, drawn from its record", since an approved plan's run now opens its plan's page beside an incident's; an attribute's words, and no region's verdict moved)
Compared again 2026-12-24 (C586): `history.html`'s opening comment no longer names the Oxidized divergences people authorised (they left with Oxidized, Phase 3 step 2b, 2026-10-08); a Jinja comment, so nothing drawn moves; no deviation. Compared by the template's diff. Templates sha256 before: `e2436c2837fb6f95dbabefb0af9a941f1700c8b2dee78db132d12b563a1f8173`.
Compared again 2026-12-25 (C1899): `_timeline.html`'s row kind badge carries a hover naming the store the row was read from and when that store was read ("From the receipts record, read <time>"; the rotation store is said as the credential record, since a save's persistence is kept there and is never drawn as a rotation, C362), its provenance on hover where only the opened row said it; nothing drawn moves. Deviation (log: C1899: a History row's provenance on hover); every other verdict stands. Compared by the template's diff and tests/test_history_one_timeline.py, not by new shots. Templates sha256 before: `e2436c2837fb6f95dbabefb0af9a941f1700c8b2dee78db132d12b563a1f8173`.
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work (Load more's "Reading more…"; tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `0517a1c4d5902177df75a2cd7404020e924e57e64701a6be716d8e7e669d213e`.
Compared again 2026-12-31 (C900): the device's History tab draws the same timeline as History, so a golden row's "Reveal <device>'s version…" opens the form asking why before it reveals (a deviation, logged in STANDING_APPROVAL_LOG.md, "Golden and bootstrap reveals ask a reason"). Every other verdict stands. Compared by the template's diff and tests/test_golden_reveal_v2.py `test_a_golden_row_offers_the_reveal`. Templates sha256 before: `c2770f1cdce93613a95f02aa92159be800fe87544d75df1abe98b7181c3dc979`.
Compared again 2026-12-31 (C901, the operator's walk W1): a row's Kind badge draws show commands, read account and privileged in words, and any other kind with its underscores as spaces, never a slug cut short ("show_comman"); an update that worked is never red, one that failed is. Words and a badge's colour only, nothing placed moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `0ce1c04eb6d5f8fb6656b001675a9720becec61077b408f388e4c77c15e595bc`.
Templates sha256: `aad38e0e08d30269236461d5bd25347222ae75b96df4d29650ad4706fed93aeb`

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_timeline.html`, each place that draws a person now
draws them through the `people` filter, by display name (the name the person set, else the
part of their identity before the "@"): a row's who, the words of its line and its marks, its
detail, its By, who acknowledged it, and an open record's values. In the same element and
position, with no other word changed; where the board draws an identity the built screen draws
the name, a deviation logged once for every screen (log: Display names: a person is drawn by
display name on every screen). One element is new: under an opened row's By, where the
recorded actor holds an identity, a closed disclosure "The identity as recorded" holding it
(log: Board E2a built, 6). A self-healing row's "Details for the record" stays as recorded.
Every other verdict stands.

Compared again 2026-11-11 (the operator's sitting on the lab's hardware, 2026-11-10), by the
template diff: the region and its reading are history.md's of the same date (one template,
`_timeline.html`, draws both): an OpenFlow configuration's opened row draws what it was built
from and each value before → after. A switch of the inventory is now such a row's device, so
its own History tab draws its configurations, where it drew none. No other region of this tab
moved. Templates sha256 before:
`cb6b6a2f9c5896acdd040474fa33560425c04a23bcfeb333f3592598defc3a7c`.

Compared again 2026-11-09 (C2773), by the template diff: the regions and verdicts are
history.md's of the same date (one template, `_timeline.html`, draws both): a self-healing row
whose change record was made draws **Download the change record (.md)** in its links line,
opened; **deviation** (log: Board H built: Download the change record (.md) in the opened History
heal row's links line). No other region of this tab moved. Templates sha256 before:
`55da93d6206537a2c77c6b99ad084f64e10c6955d498bf77139f21d1999f39bb`.

Compared again 2026-11-09 (C2817, C2809, C2823; the operator's templates, "right as drawn",
2026-11-09), by the template diff against mock 1's and mock 2's History lines (no new shot:
tests/test_heal_said.py draws the row and its mark through the real templates). A self-healing
row its decision ended leads with its plain line ("edge-b: “…” was added to the global
configuration. Mercury would have put it back itself, but Default is watching only (dry run),
so nothing was sent"); opened, the cause's facts come first, each at its time in the viewer's
zone, then what Mercury did or would do, then its Right / Wrong with the mark drawn on its
control, and last its record (ids, hashes, steps, policy) under a collapsed **Details for the
record**. Every other kind's record is drawn open, as before. **deviation** (log: C2817 12);
**deviation** (log: C2817 10); **deviation** (log: C2817 14). Templates sha256 before:
`6635a054ea2058be52da98aaa73bf3f7ec8f9b3de3a37f5209ed28bdaabc9422`.

Hashed again 2026-11-08 ~20:5x UTC for C2810, for one attribute: the timeline's foot in
`_timeline.html` carries `data-key="tl-foot"`, so the live merge keeps the foot Load more drew in
its place instead of drawing the first page's again; nothing drawn moves. Compared by reading
the diff, with no new shot. Before:
`66def9f4db13679f53fb9bf739786561e01a36db0306eb17ca29fd83ccdc37b4`.

Compared again 2026-11-07 (board H's amendment, H26), by the template diff: the regions and
verdicts are history.md's of the same date (one template draws both): `_timeline.html` draws
the kind `ai_read` and its three links; a device's History tab shows the reads of that device
only. **deviation** (log: Board H built: each AI read is its own History row beside its two
calls). No other region of this tab moved. Templates sha256 before:
`6cb8af5ab5e76f1b41b1f69fce3055f9b3d47a13357839959bf944c3341790dd`.

Compared again 2026-11-07 (board H, H9's rest, C2399), against board H's artboard C (its
dry-run record, heal-to-intent.html, 1440) and the shots `tests/test_board_shots.py::
test_heal_mark` (`heal-mark` at 1440, 1280 and 390: a real dry-run decision on edge-b, its row
opened and Wrong… opened with a reason typed; then Right pressed in the browser, "Marked right
by you" read in place): `_timeline.html` includes `templates/v2/_heal_mark.html` under a
self-healing row whose outcome is would heal (dry run). The board's "Was this the right fix?",
**Right** and **Wrong…**: **same** words and order. Drawn in the opened row under its steps, not
on the record's head as the board's card draws it, since History draws one line per record (the
large-fleet rule): **deviation** (log: Board H built: Right / Wrong in the opened History row).
Wrong… opens its reason in place, **Mark it wrong** beside it: **deviation** (log: Board H
built: Wrong… asks why in place). The board's **Open** is the row itself (it opens to the
record), so it is not drawn again: **deviation** (log: Board H built: no Open beside Right /
Wrong). The mark drawn once made ("Marked right by <who> at <when>"), and decisions that cannot
be read said, are states the board does not draw, compared by tests/test_heal_mark_and_held.py.
No other region of this tab moved. Templates sha256 before:
`a5d588173b044c71601e0698e8dd33400d45f9bb84866529cbe420608592579c`.

Compared again 2026-11-05 (board H's amendment, H16's second part), by the template diff:
`_timeline.html`'s kind table gains `diagnosis` ("diagnosis", info); a device's History tab
draws each diagnosis that read the device as every row is drawn, and a diagnosis's Open in
History opens this tab on that kind and day. Board D draws no diagnosis kind: **deviation**
(proposed log line: "History's Kind menu gains Diagnoses"). No other region of this tab moved.
Templates sha256 before: `214dd296b96752a04e1d7201319a31afb959325adff9fdbc5157dba1292b8814`.

Compared again 2026-11-04 (board H, H6), by the template diff: `_timeline.html`'s kind table
gains `heal` ("self-healing", info, danger when the heal rolled back, failed after sending or
was interrupted); a device's History tab draws its own heal rows as every row is drawn, opening
to the step log's record. Board D draws no heal kind: **deviation** (log: History's Kind menu
gains Self-healing). No other region of this tab moved. Templates sha256 before:
`7b314ecadcf851d85bb1abafb3d3b80f90f5a142fa6374ae78dd59b6d4cac273`.

Compared again 2026-11-02 (C2003), by the template diff: `_timeline.html`'s kind table gains
`stall`; a device's History never draws one (a stall is a page's, not a device's), so nothing
this tab draws moved. Templates sha256 before:
`110d8299643e1b3cc3a56c1481354e63f81695b7bc515f85dee0edcbd400604c`.

Compared again 2026-10-16 (C957) after `_timeline.html` gained one state: on a network with no
repository yet, the tab draws one muted notice above the rows, "No repository yet: the
network's first commit makes it. Until then the golden history, the intent history and the
saves that measured devices have nothing to show.", in place of three warnings that each
"could not be read". The state is on no board or shot. The rows rendered from `timeline_rows`
as it was and as it is, in five states each with and without a device: every byte the same.
No region's verdict changed.

Compared again 2026-10-17 (B8, W2) after `_timeline.html` gained the NetBox kind: "NetBox" in
words, a failed or partial row in danger. The NetBox source is the network's own record, so no
device's tab draws a NetBox row (`history_sources.netbox` reads nothing for a device). The rows
rendered from `timeline_rows` as they were and as they are, for 648 rows (every kind drawn
before, each with eight outcomes and three marks, half with a device): every byte the same.
No region's verdict changed.
Templates sha256 before: `db142f8ca85199c4ea2711c17bbd123ae0f2abceb54ff78158b9d7e4fb3a434e`.

Compared again 2026-10-17 (C1089) after `_timeline.html` gained the Grafana kind: "Grafana" in
words, a refused write in danger. Mercury's Grafana writes are the network's or the
installation's record, so no device's tab draws one (`history_sources.grafana_writes` reads
nothing for a device). The rows rendered from `timeline_rows` as they were and as they are, for
672 rows (every kind drawn before, NetBox among them, each with eight outcomes and three marks,
half with a device): every byte the same. No region's verdict changed.

Compared again 2026-10-18 (the operator's walk of 2026-10-18, B: r2's tab showed the newest 30
of 162 rows, and its last golden, 6 days old, sat behind daily Save All rows; the tab replaced
today's golden-history panel, which P7-27 removed) after `_history.html` gained, under the tab's
(i) and its link to the History page, the Kind choices one click away: a segmented row, All,
Goldens, Intent, Deploys and restores, Measured, unchanged, Restarts, each a link to the device
page's address (`?tab=history&kind=golden`, the page's network kept), the chosen one pressed. The
reader keeps the kind before its newest-30 cut, so every golden of the device is reached under
Goldens. The live redraw, the link to the History page and Show more carry the kind; a kind with
no record says "No record of the kind chosen (Restarts) for r3" with Every kind; a kind not known
is not applied and said by name above the rows. None of it is on a board. The tab rendered on
test_device_v2's lab from the template as it was and as it is (r3's, r9's with nothing recorded,
the fragment and the whole page): the rows every byte the same, the Kind row the only addition.
No shot was retaken: Firefox could not start in the runner where this was compared
(tests/test_v2_layout_in_a_browser.py skipped), so the row's wrap at phone width is the
stylesheet's, not measured. One region added, The Kind choices; Nothing's Built amended; no
other region's verdict changed.
Templates sha256 before: `f31a10073c4d25bda457f183ae439b3ae1f1860d9a8b290e25bda3504ff17756`.

**Compared again 2026-10-26 (PHASE8_PLAN 15.14):** `_timeline.html`, which this tab draws as
History does, gained an AI call's "Show the prompt and the answer" and its window, the kind in
words ("AI call"), and danger for a call that failed or whose answer its feature refused.
docs/fidelity/history.md's comparison of the same date holds the detail and the width defect
the first shot found and fixed.
- The tab shows the calls whose subject names the device (`history_sources.ai_calls`), with
  no "Open r1's History" link, since the tab is r1's own.
- Shot `tab-history-ai-call` at 1280 (r1's tab, the call opened and pressed): 1,268 px wide,
  the window inside the row.

Rows without a call render as before, but for the separator after a row's last device link.
Templates sha256 before: `e7d401c1a170eb7175b634fd212b32b48daa3281ac70e612c4c96179b585b80c`.

**Compared again 2026-10-26 (15.14 part B: paging for History and a device's History tab
alike):** the tab draws 50 rows (30 before), and both templates changed.
- `_timeline.html` as on History (docs/fidelity/history.md's comparison of the same date):
  each row's id, Load more at the foot of the rows, "No older record than these.", a store
  read only by its newest rows that a page could not reach named under them, Open what it
  produced on an AI call.
- `_history.html`: under the Kind choices, **Jump to** (a date field) and **Go**, a form to
  the device page's own address keeping the kind (`on=`); Load more's fragment is
  `/v2/device/<name>/history/more` and the address it pushes the device page's
  (`?tab=history&before=<time>~<id>`); at a place, "Showing the 50 before <stamp>" with Back
  to the newest; "Showing the newest 50 of N read · Load more, at the foot, reads the next 50"
  replaces "Showing the newest N of M · Show more on the History page", since the tab now
  reads further back itself. Its redraw keeps the place.

Board D draws "Showing the newest 12 of 41 · Show more" beside the filters and no date control.
No board shot was retaken (the canvas's copy was not to hand); the tab's Load more was
requested as a person's click would (tests/test_history_paging.py, `TestTheDeviceTab`: the next
50 drawn, the pushed address opening at the same place), and the browser row-overflow check
passed on `/v2/device/r2?tab=history` at its widths. "Show more" amended and a region added,
Jump to; no other region's verdict changed.
Templates sha256 before: `2934e519314ab53e8176939aaa571d6213519f0fb52d0cac0e41f1b17ebb0da2`.

Compared again 2026-10-26 (feature 7's part 2): `_timeline.html`'s opened commit row links "Open
the AI call that drafted it" when its commit carries an `AI-Call:` trailer, as
docs/fidelity/history.md records; drawn on board F7 (1d). Tested on this tab
(tests/test_ai_intent_change.py, the s1 History tab after a draft is committed). No other region
moved; the hash written again.
Templates sha256 before: `7328da4f83c4c0e398c04f9df2ed1b076511aee627b6828f65fcd7847f861286`.

Compared again 2026-10-26 (C1775): the tab's receipt rows link "Open the intent change it
deployed" and its intent rows "Open its deploys", as docs/fidelity/history.md records; drawn
on board F7 (1d, version 148). No other region moved; the hash written again.
Templates sha256 before: `6ad43af3c7ee8a5b19ba94eec4b614227e620e3b6371d977d445cfb246836108`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| One reader, two entry points | the tab is the page's timeline filtered to the device | the same reader (`device_page.history` calls `history_sources.timeline` with the device) and the same macro (`_timeline.html`'s `timeline_rows`); the tab's (i) and "The fleet's timeline, filtered to s1" above the rows (capture 05) | **same** |
| Columns | When, Kind, Device, What, Who | When, Kind, What and Who, a disclosure mark before each row; no Device column, every row being this device's (the operator, 2026-11-13) | **deviation** (log: A device's own History tab draws no Device column) |
| When | "03 Oct 10:52" | a v2 stamp ("1 min ago", "20 h ago"), the UTC time on hover | **same** |
| Kind | a chip per kind in words (golden, rotation, persist, restart, window, decision, update, acknowledged, commit, break-glass) | the same chips and colours for the kinds the board drew; a kind recorded since and not in the chip table is drawn by its code name, and "show_commands" is cut to "show_comman" by the column (capture 05; C901); a failed or stopped record drawn danger whatever its kind | **deviation** (log: History: a kind's chip shows its code name, cut to "show_comman" (C901)) |
| An update's colour | an "update" chip in the kind's own colour; red only for a failure | an "update" row is drawn danger whenever its outcome is not "confirmed", "done" or "ok", so a successful update ("updated") is red, the only red row of the walk (`_timeline.html`'s `failed` test; the operator's W1 capture 35; C901) | **deviation** (log: History: a successful update drawn red (C901)) |
| Device | the record's device, "fleet" for none, "r1–r4" for several | not drawn on the tab; a record that is also another device's says so in its line's marks ("with" the other's name, "with 8 other devices", "every device", "fleet") | **deviation** (log: A device's own History tab draws no Device column) |
| What | the record in words, its detail faint after " · " | the record in words, its marks faint after " · ", its detail in the opened row; an intent edit made on v2 reads "Intent committed (extraction)", the extraction's words, not the edit's (C895) | **deviation** (log: History: an intent edit on v2 reads as an extraction (C895)) |
| Who | the person, shortened | the person; how they were identified only in the opened row | **same** |
| An opened row | under the row at full width: "By operator@example.com, verified by Access · via the device page · 58 s"; the run's stages; Open r3's History · The commit | under the row at full width: the detail and the commit's sha, "By" the person as identified, the record's fields (Program, Commit), Show the change; on a golden row the sentence "A golden is a record of what the device ran when it was captured, not a target" and Reveal r3's version…; other devices' History links on a record of several; on an AI call whose subject names the device (15.14), the call's record and Show the prompt and the answer, its window as on History (`tab-history-ai-call`) | **deviation** (log: History: an opened row's links) |
| The fleet's rows | choosing a device keeps its rows and drops the fleet's | none on the tab: the fleet's own commits are read only without a device (`history_sources.fleet_commits`); records of several devices that include this one stay (the Save All's "measured" and the break-glass rows in capture 05) | **same** |
| Show more | "Showing the newest 12 of 41 · Show more" | "Showing the newest 50 of N read · Load more, at the foot, reads the next 50" above the rows, and Load more under the last, appending the next 50 in place and pushing the device page's address with the place; at a place, "Showing the 50 before <stamp>" with Back to the newest (15.14 part B; tests/test_device_history_v2.py's `test_a_cut_timeline_says_where`, tests/test_history_paging.py) | **deviation** (log: History: Load more by keyset and jump to date (15.14 part B)) |
| Jump to (15.14 part B) | not drawn | under the Kind choices, a date field and Go: the tab from the end of that day, the viewer's day in their kept zone (C3466; it was a UTC day, said "(UTC)"), the kind kept (`on=`); a day with nothing on or before it says "Nothing is recorded for r3 on or before <day>" with Back to the newest | **deviation** (log: History: Load more by keyset and jump to date (15.14 part B)) |
| The Kind choices | none: the tab is the timeline's rows, filtered to the device only | under the tab's (i), one segmented row of links: All, Goldens, Intent, Deploys and restores, Measured, unchanged, Restarts, each the device page's address with its `kind`, the chosen one pressed; kept by the reader before its newest-50 cut (30 until 15.14 part B), carried by the live redraw, the link to the History page, Load more and Jump to (the operator's walk, 2026-10-18, B; tests/test_history_kind_filter.py) | **deviation** (log: History tab: Kind choices one click away, Goldens first, the operator's walk of 2026-10-18) |
| Nothing, or a store unreadable | not drawn | "Nothing is recorded for r3 yet: no golden, no intent commit, no deploy"; under a kind with none, "No record of the kind chosen (Restarts) for r3" and Every kind; a kind not known is a notice above the rows, "Not applied: …"; a store that cannot be read is a notice above the rows (tests/test_device_history_v2.py, tests/test_history_kind_filter.py) | **same** |
| Phone | no phone board | each row's cells stacked in the row, the opened detail under them | **same** |

Compared again 2026-12-08 (C2971; the operator, 2026-11-10, "don't acknowledge r7's rows. They're not stale", with nothing that could take an acknowledgement back): an acknowledged restart's opened row draws **Withdraw…** (`_ack_withdraw.html`, included by `_timeline.html`) after its "Acknowledged by" line, as History does (docs/fidelity/history.md, the same day); once withdrawn the restart reads unacknowledged again. Board D draws no control under an acknowledgement: **deviation** (log: History: Withdraw an acknowledgement). No other element moves and no other region's verdict moved; compared by the template's diff and the render (tests/test_ack_withdraw.py), not by new shots. Templates sha256 before: `dd72b5677e4ac88dce9884c221de61cc4c96df85cde6f65b312c6ccc18673218`.

Compared again 2026-12-10 (C3545): a dry-run record's **Wrong…** (`_heal_mark.html`, included by `_timeline.html`) opens its reason, **Mark it wrong** and **Cancel** in a modal anchored to it (`_modal.html`), where it opened them in place; a refusal of a reason typed opens it again with the refusal inside. The deviation "Board H built: Wrong… asks why in place" is replaced (log: Board H built: Wrong… asks why in a modal); **Right**, **Wrong…** and their order stay **same**. No other region moved; compared by the template's diff and the render (tests/test_heal_mark_and_held.py), and the `heal-mark` shot opens the modal; the templates hashed here are unchanged.

Compared again 2026-12-23 (C3166, the timeline index): the tab and its Load more draw the device's sources as the timeline index holds them (the device held as its own view from its first ask), through the same code (`history_sources.timeline`), a source short of the page read on from its store as before; the newest line and the count line gain the hover "Read <time>", a newest read that failed draws one muted line above the rows, "The records as read <time>: the newest read failed, <why>", and the card also redraws on the index's announcement (`history_index`). Board D draws no hover and no such line: **deviation** (log: A device's History tab drawn as the timeline index holds it), as History's own (docs/fidelity/history.md, 2026-12-21 and today). No other element moves and no other region's verdict moved; compared by the template's diff and the render (tests/test_history_index.py), not by new shots. Templates sha256 before: `2b68dbf43dd4e307e3657c7fee6db3a3a90a464f3065f0cd815fa70ccef666f8`.
Compared again 2026-12-26 (C3440, words only): a page Load more appends whose first row is alike the last row above (one run the two pages split, since each page groups its own rows) draws one muted line above its rows, "The first row here goes on from the last row above: one run across the two pages."; the board's Load more drew no such line, and a page edge between rows that differ draws nothing new. Logged as a deviation (log: History › Load more: a run across the page edge, C3440). Compared by the template's diff and tests/test_history_paging.py `TestARunAcrossThePageEdge`, not by new shots. Templates sha256 before: `a15aa63208eb7ef0175df0e6f8064210a8ba322f2ed03f729d6d554e6d8f4060`.
