# Fidelity: History › Query (C667, board A)

History's Query tab as built, compared region by region with its signed-off board (C650's
step). Read from shots of the board and the page side by side, in the same headless Firefox, the
page fed by the logs reader's value built from the real captures of the lab's Loki
(`tests/test_board_shots.py::test_history_query`).

Board: `AskLibrary.dc.html` (History › Query board A, "ask the history, starting from a
question", 1440 wide), signed off with boards B and C on canvas v31 (NSOT_STAGE7_PLAN 15.5 to
15.9). The board has no phone variant.
Shots: desktop 1440; phone 390 (the page held to a 390 px column, and its first screen).
Compared 2026-10-11. History's own page (heading, remote line, tabs) is board D's and is not
compared here; History stays on the fidelity check's UNCHECKED list until board D is.
Templates compared: templates/v2/history.html, templates/v2/_history_body.html, templates/v2/_history_query.html, templates/v2/_history_metric.html
Compared again 2026-12-24 (C1766): this record and history-metric.md had no hash line the fidelity check could parse, so neither was checked and both had drifted unseen. Board B's record is folded in below (History's Query tab draws board A's library and board B's answer from one body, `_history_body.html`), and both are compared again against the templates as they are: History's tabs are now Timeline, Query and Fleet snapshots, with Export a button above them (the Tabs row, its deviation the one history.md logs); every other region of board A and board B stands as written, board B's last compared 2026-12-17 (C3166). Compared by reading the templates, not by new shots.
Compared again 2026-12-28 (C1780, what the answers lacked (board ai-context-gaps, self-signed): History with only AI calls chosen gains a second closed fold under What it cost, What the answers lacked, by kind, read when opened (`_history_ai_gaps.html`, new): how many answers had a needs round, each need kind asked, found and not found, and the newest rounds, each opening its call. Compared with the board's A to C from shots at 1280 and 390 px (tests/test_board_shots.py `test_history_ai_gaps`: history-ai-gaps-page-1280 beside board A, -390 beside C, which draws the two cards shortened where the phone stacks them whole). Every other kind, tab and view draws as before; no region's verdict moved). Templates sha256 before: `75ba16bed17b849250ec8611774fa1b854fb9e00c3efcfe8d91ed16a4bbab1ed`.
Compared again 2026-12-30 (C870): `_history_body.html`'s Kind menu, drawn on the Timeline tab alone (`tab == 'timeline'`), draws a count beside each kind; the Query pages draws no Kind menu, so no region of this record moves and every verdict stands. Compared by the template's diff, not by new shots; the Timeline's own record: history.md. Templates sha256 before: `cda1ddc1dc6fa3a85f2a4b500b02866bc3040655a505a8609532852079783814`.
Compared again 2026-12-31 (C828): Ask your own in Code mode, with a PromQL query the metrics builder can form, gives its Builder switch the builder's address for that query; with any other, the box says "The builder can't read this back: <why>. Its Builder opens afresh.", board E3's words (a deviation, logged in STANDING_APPROVAL_LOG.md, "E3 metrics builder: Code mode reads back"). Every other verdict stands. Compared by the template's diff and tests/test_history_query.py `TestCodeModesBuilderSwitch`. Templates sha256 before: `26b6beebc89f9fec50941265fc766e87ceb42a43f846804878e973131f8d4063`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `fba3c90d676156d7db6d106b0f0ace53dd8c9e03740ca4c969208328d4a7665f`.
Templates sha256: `537210cf6c01fbfb3675dbed6cca46c0aae4cd1f6cba3fdeec55db7e438e0a91`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Tabs | Timeline, Query, Baselines, Authorisations; Query on | Timeline, Query, Fleet snapshots; Query on; Export a button above the tabs (compared again 2026-12-24) | **deviation** (log: History's Authorisations tab left its page with C708 (2026-10-12)) |
| Lede | "Ask the network's history. Pick a question, then a device and a time range; …" | the same words | **same** |
| What the history holds | one strip: "Metrics from 30 Aug: the last 90 days at full detail, older from the long-term store (5-minute, then 1-hour detail)"; "Logs: kept 2 years (… Logs retention, Settings)"; "Archived syslog files: kept 2 years (their own class)"; "read 2 min ago" | one strip: metrics' full-detail days from the setting, and whether a long-term store is set (else "nothing older is kept"); logs' retention from the setting and the store's first day from the logs reader; when the logs were read | **deviation** (log: C667: History › Query's coverage strip says only what Mercury measures): the metrics' first sample and the archive's class are not read yet |
| Ready-made questions | six cards, each a link to its answer | the same six in the same order, each a link: Syslog by device to board C's page, the other five to board B's layout (compared again 2026-10-11 after the last three were built) | **same** |
| Saved by your team | saved views, one pinned, and a dashed "Ask your own (PromQL or LogQL)…" | the network's saved views as cards, pinned first then newest, each its title (a link to the question as saved), "saved by …, when" and a pinned chip; Pin or Unpin and Remove… on each (the removal asked in place, saying only the link goes); "nothing is saved yet" with how to save when empty; the dashed Ask your own card, opening board B's layout (compared again 2026-10-11) | **deviation** (log: the saved views' controls) |
| Phone | (no phone board) | one column: the strip's parts and the cards stacked | **same** (the board's own 900 px rule) |

## Board B: a metrics question (folded in from history-metric.md, 2026-12-24, C1766)

The metrics answer as built, compared region by region with its signed-off board (C650's
step). Read from shots of the board and the page side by side, in the same headless Firefox,
Grafana answering with a real capture (`tests/fixtures/grafana/dsquery/throughput.json`; a
different question's series, so its legend names labels the board's would not)
(`tests/test_board_shots.py::test_history_metric`, shot once the chart has drawn).

Board: `AskMetric.dc.html` (History › Query board B, "Interface errors and discards over time",
1440 wide), signed off with boards A and C on canvas v31. The board has no phone variant.
Shots: desktop 1440; phone 390. Compared 2026-10-11. History's own page is board D's and is not
compared here.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Crumb and title | "Query › Interface errors and discards over time"; the title | the same, with the network | **same** |
| Actions | Copy the link; Save this view…; How does this work? | Copy the link; Save this view… (a title asked in place, saved for the network, said where it went); the title's info link (compared again 2026-10-11) | **same** |
| Device, interface | two selects (s3; Every interface, Gi1/1) | the same two, Every device first; an interface asked of one device only, its names read from the series | **same** |
| Range | 24 h, 7 d, 30 d, 180 d, 1 y, beside the selects | the same five, on their own row under them | **deviation** (log: the range row) |
| Chart | the Monitoring chart component: title, step and points, labelled axes with units, the crosshair with each series' value, a shaded "no data before …" | the Monitoring chart component (uPlot, the same island): title, axes in the unit, the cursor; the step and points and the read time in its foot | **deviation** (log: C667 board B: the metrics answer reuses Monitoring's chart and path as they are): the shaded first day waits on the metrics' first sample being read |
| Coverage | where the range starts, the history's first day, which store answers which part | which store answers (the live store's days; past them the long-term store, or a refusal naming the setting when none is set) | **deviation** (log: C667 board B: the metrics answer reuses Monitoring's chart and path as they are): no first sample is read yet |
| Source | the counters, every 60 s, Prometheus and Thanos | the counters, every 60 s, read from Prometheus through Grafana | **same** |
| The query | "The query (PromQL), editable" | "The query (PromQL), editable": the question's PromQL in a box with Run; your query is drawn by the same chart, carried in the address, the title chipped "edited" with the question's own shown beside it and a way back (compared again 2026-10-11) | **same** |

## Board A's "CPU and memory trend", in board B's layout (2026-10-11)

No board draws this answer; board A lists the question and board B draws a metrics answer, so
it takes board B's layout with what differs: per device, no interface select; two series per
device (CPU, and memory's Processor pool share) on one percent axis; a **Covers** line saying
memory is drawn only where a device's scrape carries a memory pool (measured on the host: the
routers carry one, the switches none). Shot at 1440 and 390 (`history-metric-cpu`, the same
Grafana capture standing in for the answer). **deviation** (log: CPU and memory in board B's layout).

## Board A's last three questions, in board B's layout (2026-10-11)

Routing neighbour changes, Restarts and Telemetry rates take the same layout as CPU and memory:
per device, no interface select, a **Covers** line saying what each counts. Neighbours draws
the established adjacencies per protocol (OSPF full, OSPFv3 full, BGP established); Restarts
the uptime counter's falls per step, with **Mercury's restart record** under the chart (each
restart planned or not, its window and the device's reason, and the record's first day);
Telemetry the IOS-XE telemetry series each device holds, by YANG model for one device. The
neighbour question's "per neighbour" (board A) is per protocol on one device. Not shot
separately: the layout is the CPU shot's, and the record's region is a list in the card style.
**deviation** (log: the last three questions in board B's layout).

## Board A's "Ask your own (PromQL or LogQL)…", in board B's layout (2026-10-11)

Board A draws only the dashed card. It opens board B's layout with no question: no device or
interface select, the range row, a query card first (the language, the query, Run, its
bounds said), then PromQL drawn by the same chart, or a LogQL line query drawn as board C's
lines table (received time, the stream's labels, the line, masked; the newest 200 over at most
30 days). Nothing is asked until a query is written. **deviation** (log: Ask your own in board
B's layout).

## The page draws at once; its two Grafana and Loki reads are parts (2026-12-17, C3166)

The page asks no source on its load. With a device chosen, the interface select is drawn at
once with the chosen interface kept and "listing its interfaces…" beside it, and its choices
arrive from a part the page asks for once it has drawn (one instant Grafana query); a list it
cannot read says why beside the select, where it said it after Show before. Ask your own's
LogQL answer is drawn in place of "Asking Loki: your query's answer is drawn here" by the part
its slot asks for (one bounded Loki query_range); the answer's card is as compared above. Not
shot again: the regions are the same, filled a moment after the page.
