# Fidelity: Monitoring › Alerts › History, past alerts and Build evidence (2026-10-26)

Board: `AlertsHistory.dc.html` (board P1-H, the alert history, the operator's order of
2026-10-26, item 4). It was drawn 2026-10-26 in the agent's copy of the mockups canvas's
project folder, to be published to the canvas "NMAS v2 mockups" on the page "P1, Monitoring ›
Alerts", and signed off under the Phase 7 mode (docs/STANDING_APPROVAL_LOG.md).

Shots: `tests/test_board_shots.py::test_monitoring_alerts_history` (`alerts-history-tab`,
`-open` and `-built` at 1440, 1280 and 390, beside `alerts-history-board` at 1440). They run on
test_device_v2's lab with tests/test_evidence_pack.py's inventory (r1, r2, r3). The data is the
captured state history of 21 Oct, 01:00 to 03:00 UTC (tests/fixtures/grafana/alert_history/),
backfilled by the real recorder and shown with **All** over all the history kept. The heartbeat
group is opened on r2's past alert, and Build evidence is pressed: its rebuilt pack is drawn over
the Loki and Prometheus captures. At 1280 and 390 the pack built at 1440 is kept, frozen, so the
row opens on the pack and not on Build evidence. The Loki capture is answered whatever the
window, so the shot's log lines are 15 Oct's, not 21 Oct's.
Templates compared: templates/v2/_alert_history.html, templates/v2/_alert_backfill.html, templates/v2/_evidence_pack.html, templates/v2/monitoring.html, templates/v2/_explain_block.html, templates/v2/_explain_beta.html, templates/v2/_explain_ask.html
Compared again 2026-11-13 (C3290, the words Python builds): a pack built from the alert history (`_evidence_pack.html`) is drawn under `{% filter times %}` (routes/v2.py), so each instant its sections' words carry ("Rebuilt afterwards: at …", an onset, a span read) is `_macros.clock`'s, in the viewer's kept zone with the UTC instant on hover; its kept log lines are marked `data-verbatim`; a logs window's parenthesis gives its length, not its ends again in UTC. No element moves and no region's verdict moved; compared by the templates' diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `153d55e035af1478ab211774744e00354348c470810e8fb0f03b6c28342d028a`.
Compared again 2026-11-13 (the operator's approved rule, "money shown as $"): `_explain_ask.html` draws the per-call cap, on Explain's hover and beside Explain again, through the `usd` filter (`modules.money.usd`, an exact amount: "$0.1251" as before, cents alone where it is a whole number of cents). No element moves and no region's verdict moved; compared by the template's diff, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Money through one formatter"). Templates sha256 before: `f0d61667b38987f873ac40ef98352d7a1104799a9ca419efb421bf55fc75cc42`.
Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; 7b0bb884, C3890): `_explain_ask.html`'s Explain again hover says a call costs "about" its measured typical cost, "the spending limits stop it", where it said "up to" the per-call cap; nothing drawn on the page moved. Shot again from this tree (`alerts-history-tab`, `-open`, `-built` and `alerts-history-rebuild-offered`, `-rebuilt`, `-kept`, `-older` at 1440, 1280 and 390, tests/test_board_shots.py's `test_monitoring_alerts_history` and `_rebuild`) and read region by region against this record's verdicts: every region's verdict stands. `AlertsHistory.dc.html` is the canvas's, not on disk, so the board was not re-shot. Logged once (docs/STANDING_APPROVAL_LOG.md, "AI cost words: a call's typical cost, not a per-call cap"). Templates sha256 before: `43ff386daff53e128a0e946b33e9a2e15777ef04637b32a2f5e2776d83d2f5ec`.
Compared again 2026-11-24 (C4031): `_explain_ask.html`'s Explain again line reads "A new call,
about $…" (the task's typical cost, no bound since 7b0bb884) where it read "up to", and
Explain's hover says the call is held to the spending limits where it said "capped"; words
only, the same elements, no deviation. Compared by the template's diff, not by new shots.
Templates sha256 before: `7d36ff0cdb1a04517c79dfd7f888789eda7e8e8cf8eace320618d45514472206`.
Compared again 2026-11-26 (Stage 5 step 6): a reason drawn right after a bold sentence's full stop starts with a capital (the `capital` filter, `words.capital`: a plain first word only, a file name or key left as it is), where it started lowercase ("... have not been read yet. its reader has not run yet"). No region moves; every verdict is unchanged. Templates sha256 before:
`5ed409b64c797f78b70c28486a3cfc7b4607c185e27ce8d1669f28b70248fd89`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `2609a76ca5a694d014604b3c9b77441e3eee9991cdef6080479cf10cbde9020c`.
Compared again 2026-12-04 (C4452 step 10a, the fork only): monitoring.html gains the Overview tab's branch, which this tab does not draw; this tab's heading and line are unchanged. Its tabs (`_monitoring_tabs.html`, compared in docs/fidelity/monitoring-overview.md) now lead with Overview and add Explore and Logs, so the "Heading and tabs" row is a deviation, logged there. No region of the history moves. Templates sha256 before: `5a8d0b9391ee3cfe80350649705490b6c0fa74a095c168152c2edccb7cbb3751`.
Compared again 2026-12-11 (C4274, Read Grafana's past in): the summary's limits line no longer ends "and Grafana's own state history is read in once (scripts/nmas-alert-backfill)"; under it, a new part (`_alert_backfill.html`, added to the templates compared) says per alert configuration whether Grafana's past was read in (not yet; when and for whom, with its last line; or where it stopped) in the same `limits` style, and offers Read Grafana's past in (a small button with its How link, busy on itself) while one was not; while the job runs the part says its latest line in the `op-wait` style. The board drew the limits line and no backfill control (the backfill was a host script then), so the part is a deviation, logged (docs/STANDING_APPROVAL_LOG.md, "Read Grafana's past in on History"). Every other region is unchanged. Compared by the templates' diff and the route tests' render (tests/test_alert_history_packs.py `test_read_grafanas_past_in_is_offered_started_and_said`), not by new shots: `AlertsHistory.dc.html` is the canvas's, not on disk. Templates sha256 before: `a6ff17eb1c1bdba9e0b04495d993f12cdca83814a656d656deebc569b4dcc7d5`.
Compared again 2026-12-11 (C2139): an SDN detection's episode row names its switch and controller as the Alerts tab's card does ("switch <dpid> on <connection>", from the episode's labels), where it said "no one device" for all 170 on the host, and its pack's reading line names the switch; the row's summary keeps its element and position, no region moves, every verdict stands. Compared by the template's diff and tests/test_alert_history.py's render, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, C2139). Templates sha256 before: `c7fd9955f0576a31604068083a1fce598c1376f21d47a3e103e3ad677fd609a8`.
Compared again 2026-12-18 (C3543, "a title is a summary of at most 70 characters"): in `_evidence_pack.html`, a section's h3 is its words alone; its count, key, state and provenance mark follow the h3 in the same summary, in the same order and type (the h3 is drawn inline, and the count keeps its 13 px). Nothing drawn moves; no region's verdict moved. Compared by the template's diff (tests/test_explain_card.py `test_each_section_s_heading_is_its_words_alone_its_marks_after_it`).
Compared again 2026-12-20 (Compared again 2026-12-19 (C3010): an SDN detection's row says its switch by its NetBox name, the datapath id on hover, and by the datapath id only where nothing names it; the sentence drawn while its pack loads says the same. Words only, the same elements. Compared by the template's diff, not by new shots. Every verdict stands.)
Compared again 2026-12-24 (C586): `history.html`'s opening comment no longer names the Oxidized divergences people authorised (they left with Oxidized, Phase 3 step 2b, 2026-10-08); a Jinja comment, so nothing drawn moves; no deviation. Compared by the template's diff. Templates sha256 before: `150d4873dd6fdfb9f06a9b67fe5a03d581b546cbfa6a409ae639f8c6a18b7920`.
Compared again 2026-12-24 (C4565, words only): a pack section's heading is drawn through `pack_heading` (`evidence_pack.heading`), so the diagnosis section is headed "Mercury's diagnosis: its runbook's ranked hypotheses, by kind" (61 characters, inside the title rule's 70) where it drew the 75 Explain's prompt names it by; every other section is headed by its words as before. Same place, shorter words; every verdict stands. Compared by the template's diff and tests/test_evidence_pack.py, not by new shots. Templates sha256 before: `150d4873dd6fdfb9f06a9b67fe5a03d581b546cbfa6a409ae639f8c6a18b7920`.
Compared again 2026-12-24 (C4241): a keyed run's answers (the save check a heal's confirm runs) offer no Compare with the last answer, since its secrets' fingerprints are its own; a comparison asked of one all the same says why in the line that otherwise says no earlier answer is kept (`reads_page.KEYED_NO_COMPARE`). Words in an existing line only, for a run no board draws; every region's verdict stands. Compared by the template's diff and tests/test_reads_engine.py, not by new shots.
Compared again 2026-12-24 (C3415, words only): a pack's logs window draws its length through the `window_words` filter, so a pack kept before C3290, whose words were the range in UTC ("21 Oct 01:00 to 21 Oct 03:00 UTC"), draws its length from its from and to, and a newer pack draws its words as before; nothing drawn moves and every verdict stands. Compared by the templates' diff and tests/test_evidence_pack.py, not by new shots. Templates sha256 before: `e18027a6277bafc1a97688f5bb54c477c80a9426bfb8b3b3b2a940b79616a3f2`.
Compared again 2026-12-25 (C1673): an episode of an earlier device of its name (retired, or before the current device's Create) draws "(an earlier device of this name)", muted, beside the device's name, why on hover; every other episode as before. Every verdict stands; no deviation (the board draws no retired device). Templates sha256 before: `d4fce7163d251262afc5f1ffc442783952c0d1196f841a432ca9b5f5bc75d224`.
Compared again 2027-01-01 (C4737, the operator's walk: the list named an "Intent tab" where the device page draws a Configuration tab): every link and sentence this record's templates draw that named the device's Intent tab now names it by the label the page draws, "Configuration tab" (the tab's address, `tab=intent`, is unchanged); words only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `05eb254b990f2f1891a569457448b7e33262464110d08b632e28d7c32cbad330`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `82c70f3fcb564c59963a9b81cf6e5454be5ae9110af3906aa8e886109c7faf23`.
Compared again 2027-01-01 (C4738, what the browser run found): a modal is a card of its own, so the self-healing mark's and the known-noise modal's links come back inside them; the evidence pack's one link names its Build again section again; the Update card's one link moves into its head, drawn while a wait is in force, where beside Update it was hidden with it. No region moves further. Templates sha256 before: `51658949fbf9ac151b47cf340097c7843d0558f148ed21d8236fabeae64b1019`.
Templates sha256: `2524e4db8fb9618302a539fa8be74c7dad674c2507e986dbc07d40e3bc39f385`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_alert_history.html` and `_evidence_pack.html`, an alert's state times, its resolution and Build evidence's "as of", and each evidence piece's times, are `_macros.clock`'s: the viewer's own time, drawn by the server in their kept zone, the zone named once on the screen, the UTC instant on hover, in the same element and position. Compared by the templates' diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `b233eb75c781d6440e0882e82c94de012b291d3dcc575cd8b4a2f5ae33654b5b`.

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_evidence_pack.html`, each place that draws a person (a
history piece's who, a silence's author, who last committed the intent, who a pack was built
from the alert history by) now draws them through the `people` filter, by display name (the
name the person set, else the part of their identity before the "@"), in the same element and
position; no region is added, removed or moved, and no other word changes. Where the board
draws an identity the built screen draws the name, a deviation logged once for every screen
(log: Display names: a person is drawn by display name on every screen). Every other verdict
stands.
Hashed again 2026-11-09 for the replan's item 4: `_explain_ask.html` and `_explain.html`, which
this record compares, draw the pack's own Explain task (`sdn_explain` for an SDN detection's
pack); a past alert's History row draws Explain's, unchanged. Nothing drawn here moves (the
templates then hashed `d04f002bea3ebc0723e0e761b973cf4ce6f862bf82b236d71e04a44f465debba`).
(2026-11-05, H16's second part: `_evidence_pack.html` gains Diagnose… beside Explain, compared
in docs/fidelity/alerts-explain.md the same day; drawn the same in a History row's pack.
Before: `620d7e7f1f4f7a63233264848b611eb6e972fc834aea7619241ebc88e540ed0f`.)
(2026-11-02, C2251: the Firing tab's count is its own fragment, `_alerts_firing_count.html`,
drawn in place and sent out of band with every redraw of the list; nothing drawn changed.
Before: `26501aacd926f311b47df871e9beeade70c97dba7c04478c75962290540eee4c`.)

**Compared again 2026-10-29 (C2174, an alert firing on its data's absence):** the heartbeat
and telemetry rules' "Alerting (NoData)" episodes are fired, their state words kept, so the
21 Oct slice's summary reads 23 fired (now "fired and cleared", the answer card's item 4(a)), 18 pending never fired, 0 read no data, 0
could not evaluate (before, 12 fired and 11 read no data: 3 heartbeat and 8 telemetry
episodes), and the heartbeat and telemetry
groups are drawn under Fired. `_evidence_pack.html`'s alert piece gains one clause on such a
pack: "The fault is the data's absence: **no heartbeat received for 750 s from r2** (the rule's
no-data state is Alerting: no data is its alert)."
- **Shots:** `tests/test_board_shots.py::test_monitoring_alerts_history` (2026-10-29 05:5x UTC,
  at 1440, 1280 and 390 beside the board at 1440): the counts as above; r2's rebuilt pack opened
  with the clause after its rule, kind and state, on one line with the condition's times at 1440
  and 1280, wrapping at 390 with no sideways scroll. `::test_monitoring_alerts_history_rebuild`
  was not shot: it fails before its shot on the tree as it was, its awaited pack id written for
  schema 5 while this release builds 6 (a finding of its own, reported with C2174).
- **Verdict:** a **deviation**, the one new clause (log: "P1 Alerts and P1-H: an alert firing on
  its data's absence"); the counts and groups are the same regions holding other numbers, **same**.

Templates sha256 before: `1b15c99544e66eb30ab02e734c315d42faa50fc4dcaec42da50b3dadcf56b6ec`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Heading and tabs | "Monitoring · Alerts", the (i), its line, Dashboards, Coverage, Profile, Alerts (on) | the same, the line naming both views; the tabs since 2026-12-04 Overview, Dashboards, Explore, Logs, Alerts (on), Coverage, Profile | **deviation** (log: Board monitoring-overview: Monitoring › Overview, Mercury's own charts first) |
| Firing and History | a two-way switch, "Firing · 2" and "History" (on) | the same switch, History on; Firing carries its count only on the Firing view | **deviation** (log: P1-H: Firing's count on History) |
| The summary | "142 alerts fired and resolved in the last 7 days · 9 devices · 12 with an evidence pack" | the same words, from the range chosen ("in all the history kept"), and "in the N shown" under All | **same** |
| Counts by outcome | four chips: fired and resolved, pending never fired, read no data, could not evaluate | the same four, the same colours | **same** |
| Where it came from | the reader's start, Grafana's state history's oldest, "times are Grafana's" | "Transitions as Grafana timed them, never a device's clock: 93 kept, the oldest from 6 d ago" (the reader's start when it has recorded one; the moved count once retention moved any) | **same** |
| The filter | search, every rule, device, last 7 days, Fired or All, Show | the same six, in a row at 1440 and 1280, wrapping at 390 | **same** |
| Groups | each rule a closed card: its name, its count resolved, its devices | the same; "ended" in place of "resolved" under All, which includes alerts that never fired | **same** |
| A row | device, fired and resolved (duration), onset, the pack chip, the labels | device and network, fired (or began) and resolved (duration), an outcome chip when it did not fire, the pack chip, the labels; the onset is in its pack | **deviation** (log: P1-H: the row's onset in the pack) |
| A row with no pack | the notice, Build evidence, "How does this work?", the AI mark and Explain disabled with "build it first" | the same, the notice in plain words under the states line | **same** |
| The states it passed through | not drawn | the row's body opens on each state Grafana named, with its time | **deviation** (log: P1-H: a past alert's states listed) |
| Build evidence pressed | busy on itself; the rebuilt pack replaces the row's body | the same ("Building the evidence…"; the pack drawn in the row's body) | **same** |
| The rebuilt pack | its own card: title, "rebuilt afterwards", built when, as of when, by whom, hash; Explain on the right | the pack line in the row: "rebuilt afterwards", built, as of then, the trigger naming who and when, resolved, hash; Explain under it | **deviation** (log: P1-H: the rebuilt pack in its row) |
| Each section's mark | captured (quiet), rebuilt (chip, from what), cannot be rebuilt (chip, why) | the same, the words in full under the heading; the Intent check's commit named | **same** |
| The sections folded | each a closed disclosure | drawn open, as the Firing pack's are | **later** C1769 (the sections folded) |
| AI off | Explain disabled, the reason and the AI card's link | the same, on the row and in the pack | **same** |
| Nothing in range; unreadable | "No alert fired and resolved…" with counts; a danger notice naming why | compared by the template and tests/test_alert_history_packs.py (`test_an_unreadable_history_is_said_never_a_quiet_list`), not shot | **same** |
| The group's cap | "the newest 100 of a group are drawn: filter above" | the same words, at the group's foot | **same** |
| Phone | not drawn | at 390 the filter wraps, rows and the pack stack; no sideways scroll | **same** |

**Compared again 2026-10-27 (C1849 to C1851, pack schema 5):** `_evidence_pack.html`, which this
record compares for the rebuilt pack drawn in its row, gained the other alerts section and the
health line's "network model as it is now" words; the regions above are unchanged, the pack's
own regions compared in docs/fidelity/alerts-explain.md ("Compared again 2026-10-27"), its
deviation logged there. Shot by `tests/test_board_shots.py::test_monitoring_alerts_history` at
1440, 1280 and 390: the rebuilt pack in r2's row draws both, and stacks at 390.

Templates sha256 before: `884ffcabec64bcb6ea029b2f008a329b7e9cfae2749988ba450f708e05f96e38`.

**Compared again 2026-10-27 (C1862, Build again):** `_evidence_pack.html`, drawn in a row's
body, offers Build again on a pack of an older schema and names the other pack of the same
alert (the regions are described in docs/fidelity/alerts-explain.md, "Compared again
2026-10-27 (C1862 ...)"); `_alert_history.html`'s pack chip names the pack's schema and when it
was built on hover.
- **Shots:** `tests/test_board_shots.py::test_monitoring_alerts_history_rebuild` (2026-10-27
  02:45 UTC, the list's redraw after the press waited for; `alerts-history-rebuild-older`, `-offered`, `-rebuilt` and `-kept` at 1440, 1280
  and 390, beside `alerts-history-rebuild-board` at 1440), on this record's lab with r2's past
  alert keeping a pack of schema 4. Offered: the row opens on the schema-4 pack, "Kept with
  schema 4; this release builds schema 5. It holds no other alerts around the onset, ..." then
  Build again, its (i) and its words, above Explain. Rebuilt: the pack built again in place,
  "built again from the alert history by test-person@example.invalid ... in place of pack
  ep-… (schema 4), which stays kept", "Built again from pack ep-… (schema 4, built just now),
  which stays kept" and Show it, and the other alerts section second. Kept: Show it draws the
  schema-4 pack again, "built again" and "Built again as pack ep-…-s5 (schema 5 ...)", no other
  alerts section. At 390 each stacks, no sideways scroll. `::test_monitoring_alerts_history`
  shot again at the same time: unchanged but the chip's hover.
- **Verdict:** **deviation** for the two new regions (the board draws no pack of an older
  schema and no second pack of one alert); their lines are in docs/STANDING_APPROVAL_LOG.md
  ("P1 Alerts and P1-H: Build again on a pack of an older schema", "P1 Alerts and P1-H: the two
  packs of one alert"). No other region's verdict changed.

Templates sha256 before: `b7fba315b8648fb0ecde6d529dd9b76ee31a43b7f5fc37cdab68f2dca52717e9`.

**Compared again 2026-10-27 (C1852 and C1853, the operator's Walk 2):** the list is no longer
redrawn under a person. While a row whose pack was loaded is open, or while Build evidence,
Build again or Explain is being answered, the alerts reader's redraw waits. The open row says
so under its summary, with **Show it now**; beside an action in flight, the row says the newer
data shows when the action answers. The pack's Explain moved into `_explain_block.html`
(compared in docs/fidelity/alerts-explain.md), so this record compares it too.
- **Shots:** `tests/test_board_shots.py::test_monitoring_alerts_history_rebuild` (2026-10-27
  05:03 UTC, at 1440, 1280 and 390 beside `alerts-history-rebuild-board` at 1440). Build
  again's response names `alerts`, so the list is asked again. The shot `-rebuilt` is taken
  once that redraw has been held. Under r2's summary, "Paused while you work: newer data is
  waiting." stands on one line with Show it now, an outline button, at its right; the pack
  built again sits below it in place. At 390 the words wrap and the button goes under them,
  with no sideways scroll. `::test_monitoring_alerts_history` was shot again at the same time,
  with its regions unchanged.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The list paused while a row is open | not drawn (the board draws no redraw) | "Paused while you work: newer data is waiting." under the open row's summary, with Show it now (the newer list at once, the open rows opened again and their packs loaded again); closing the rows draws the newer list by itself | **deviation** (log: P1-H: the list paused while you work) |
| The list waiting on an action | not drawn | "Newer data is waiting; it shows when this answers." beside Build evidence, Build again or Explain while it is busy on itself; compared by tests/test_explain_kept.py's `test_a_refresh_mid_explain_keeps_the_row_and_the_answer_lands` in Firefox, not shot (it lasts only while the call is in flight) | **deviation** (log: P1-H: the list paused while you work) |

Templates sha256 before: `a925cd86203963b4018366e10c65bb932ad196e7d81abe616a267ad9a07caef8`
(over the three templates compared before `_explain_block.html` was added).

**Compared again 2026-10-27 (C1896, the monitoring side, pack schema 6):** `_evidence_pack.html`,
drawn in a row's body, gained the `observer` section and names it on a pack of an older schema
and in Build again's words (the regions are described in docs/fidelity/alerts-explain.md,
"Compared again 2026-10-27 (C1896 ...)"). Compared by the template and
tests/test_evidence_observer.py; not shot (held under the memory rule of 2026-10-27; the shots of
`::test_monitoring_alerts_history_rebuild` are owed). **Verdict:** a **deviation** for the new
region, its line in docs/STANDING_APPROVAL_LOG.md ("P1 Alerts: the monitoring side over the
window"); no other region's verdict changed.

Templates sha256 before: `a925cd86203963b4018366e10c65bb932ad196e7d81abe616a267ad9a07caef8`.

**Compared again 2026-10-28 (C1867, an SDN detection's evidence):** `_evidence_pack.html`, drawn
in a row's body, gained the branch for an SDN detection's pack (its switch in the head, its
alert section's source as SDN detection, its `sdn` section's pieces in words and the meters its
flows name; regions described and compared in docs/fidelity/alerts-explain.md, "Compared again
2026-10-28 (C1867 ...)", against board AlertsSdnEvidence). A Grafana alert's pack, the only kind
History rebuilds, draws as before. **Shots:** `::test_monitoring_alerts_history` (2026-10-28
~20:5x UTC, at 1440, 1280 and 390 beside P1-H): every region as before.
`::test_monitoring_alerts_history_rebuild` fails waiting for its rebuilt pack's row, and fails the
same with C1867's product files put back to the last commit's (run through `scripts/nmas-control`),
so its shots are still owed, as before. **Verdict:** **same**; no region of P1-H changed.

Templates sha256 before: `c8e11756f7bea09cf0613c7b4c3b07ca0a577525aa7e1a0b9ba58284ea7d06d3`.

**Compared again 2026-10-29 (Explain's ship ruling of 2026-10-29, condition (b): Advisory
(beta)):** a past alert with no pack draws, under its disabled Explain and "Explain reads the
alert's evidence pack: build it first.", the whole label (`_explain_beta.html`, added to the
templates compared): the chip "Advisory (beta)", "81% of recorded cases reliable in measurement
(2026-10-29, 21 cases, 10 runs).", How was this measured? and "A person should confirm.", before
the AI-off reason when there is one. A row's pack, opened, draws Explain's block, whose label is
compared in docs/fidelity/alerts-explain.md. P1-H draws no label; the region is drawn by the
revised `AlertsExplain.dc.html`, part 8 ("Revised 2026-10-29: Explain Advisory (beta)"), and
compared against it.
- **Compared:** by the template and tests/test_explain_beta.py's
  `test_a_past_alert_with_no_pack_draws_the_whole_label_beside_its_explain` (History through the
  real route, every past alert's row); **not shot**: `::test_monitoring_alerts_history` needs
  `AlertsHistory.dc.html` in the boards folder, and this comparison's folder held only the
  revised AlertsExplain (the canvas's project folder read for it held no AlertsHistory), so its
  shots at 1440, 1280 and 390 are owed.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A past alert's disabled Explain, its label | AlertsExplain revised, part 8: the whole label under Build evidence and the disabled Explain | the same words and order, under the row's Build evidence form | **same** |

No region of P1-H changed.

Templates sha256 before: `3ed477210b497088fef46b7446a101f1c453d6ab4d2dc487b59711db24f4b0e6`
(over the four templates compared before `_explain_beta.html` was added).

**Compared again 2026-10-29 (alert states, C2173's first step; the operator's order of
2026-10-29, item 4a):** nothing here fires now, so nothing is red: the summary reads "N alerts
fired and cleared", each group's chip "N cleared" (or "N ended" under All) neutral where it was
red, each row "cleared <time>" (or "ended, its clear not recorded"), the outcome chip of a fired
alert neutral; a row's pack, opened, says "Cleared" for its end and draws its other alerts
firing then amber and cleared neutral. "resolved" is drawn nowhere an alert's end is. The page's
subtitle (monitoring.html) says "fired and cleared". Explain's control, in a row with no pack,
is now drawn by `_explain_ask.html` (added to the templates compared), its words and label as
before. P1-H draws "resolved" and a red count; the regions are drawn by `AlertsExplain.dc.html`
revised again, part 12 ("Revised 2026-10-29: the answer card first"), and compared against it.
- **Compared:** by the templates and tests/test_explain_card.py's
  `test_nothing_that_has_stopped_firing_is_red` and `test_no_alert_s_end_is_drawn_as_resolved`
  (History through the real route, Fired and All, with the 21 Oct slice); **not shot**:
  `::test_monitoring_alerts_history` needs `AlertsHistory.dc.html` in the boards folder, which
  is in neither canvas index, so its shots at 1440, 1280 and 390 stay owed.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The summary and a group's count | AlertsExplain part 12: "12 alerts fired and cleared", "7 cleared" neutral | the same | **same** |
| A row's end | part 12: "fired 3 h ago · cleared 2 h ago (54 min)" | the same | **same** |
| An opened pack's end and its other alerts | part 12: "Cleared …"; firing then amber, cleared neutral | the same | **same** |

Templates sha256 before: `088fd539a74d8b0d2d3aa4b0b16e976dd8f54957143530ef0fec54c387084166`
(over the five templates compared before `_explain_ask.html` was added, as C2174 left them;
the card was first compared over `1b15c995…`, before C2174).

**Compared again 2026-10-29 ("WHO, guaranteed in code", the operator's order of 2026-10-29
(c)):** `_evidence_pack.html` draws, under a differing Intent check's words, "The lines, masked:
N lines" and the lines (each "+ " or "- ", one to a line), or, on a pack of an older schema,
that they are on the device's Intent tab; then who last committed the intent, or no record of
who. A rebuilt pack on History draws its Intent check the same way. No other template here
changed.
- **Compared:** by the template and tests/test_explain_who.py's
  `test_the_pack_card_draws_the_lines_and_who_committed`. **Shots:**
  `tests/test_board_shots.py::test_monitoring_alerts_history` (2026-10-29 06:2x UTC, on the
  combined tree: C2174, the card and WHO; at 1440, 1280 and 390 beside `AlertsHistory.dc.html`
  at 1440, the copy C2174 shot against): "23 alerts fired and cleared", each group's "N ended"
  neutral, r2's rebuilt pack (schema 7) opened, its sections collapsed with their counts, its
  Intent check "nothing to read" (the shot's lab holds no intent, so the new region is not in
  the shot). `::test_monitoring_alerts_history_rebuild` fails before its shot, as C2174
  reported (its awaited pack id written for an older schema).

| Region | Board | Built | Verdict |
|---|---|---|---|
| A pack's Intent check | the check's state alone | the lines masked, one to a line, and who last committed | **deviation** (log: P1 Alerts and P1-H: the intent difference's lines and who committed the intent, in the pack) |

Templates sha256 before: `55a592a4bcf91f66543ccb3c50e6f377ca6f69f904785a3aab61d1eaba8f1f95`
(the card alone, before C2174 and WHO; never on main: they land together, on top of C2174).

**Compared again 2026-11-01 (C2176, the neighbours' evidence, schema 8):** the same template
change as docs/fidelity/alerts-explain.md's entry of this date: a pack's twelfth section, what
its one-hop neighbours logged and recorded; an older pack's line adds "It holds nothing of what
its one-hop neighbours logged and recorded around the onset"; Build again's words add "the
neighbours' changes". **Not shot here:** the board copy this record was shot against
(`AlertsHistory.dc.html`) is not among the canvas's published files today, so the comparison
is by the template, tests/test_evidence_pack_neighbours.py's
`test_a_pack_of_schema_7_is_drawn_as_it_is_and_says_it_lacks_them`, and the Alerts tab's shots
of the same template (alerts-explain.md).

| Region | Board | Built | Verdict |
|---|---|---|---|
| A rebuilt pack's sections and its older-schema line | eleven sections; the older line's two clauses | twelve; a third clause for the neighbours | **deviation** (log: P1 Alerts and P1-H: the neighbours' evidence, a section of its own) |

Templates sha256 before: `f8803871ac5e952685719a419ff643b276e64be36d4f84ffaf848f2cf364c0be`.

Compared again 2026-12-18 (C2192): a pack built from History (Build evidence) whose alert fires on its data's absence says so in its closed alert section's summary ("· the fault is the data's absence: <what was absent>"), as docs/fidelity/alerts-explain.md records; nothing else in the region moves. A **deviation** (log: Board AlertsExplain, the alert section's summary names the data's absence). Compared by the template's diff and `tests/test_no_data_is_the_fault.py`, not by new shots. Templates sha256 before: `85dcd254d845281274d8d524d1ebf34206c26f3840e3a904f04d4d7d6c1f55dd`.
