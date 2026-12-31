# Fidelity: Monitoring › Explore, the question as a sentence

The UX fork's step 10b (C4452, branch `ux/redesign` only; docs/UX_FORK.md row 10), as built,
compared region by region with board monitoring-explore (docs/boards/monitoring-explore.html,
artboards A to C), drawn and self-signed under the Phase 7 mode on the interface proposal the
operator approved on 2026-12-03 (docs/STANDING_APPROVAL_LOG.md, "Board monitoring-explore").
Read from shots of the board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_monitoring_explore`: the metrics builder asked the builder
board's question at 1280 and 390, and the "for" slot pressed at 1280), each once the answer had
drawn. The answer is the builder tests' stand-in for the lab Prometheus
(tests/test_history_ask_metrics.py, its captures of 2026-10-15); the board's own example
question (input errors for routers) is drawn with example names, the page's with the capture's.
At phone width the shot narrows the page after it has drawn (Firefox's narrowest window is 488
CSS px). Compared 2026-12-04.
Templates compared: templates/v2/_monitoring_explore_head.html, templates/v2/_monitoring_tabs.html, templates/v2/history_ask_metrics.html, templates/v2/history_ask_logs.html
Compared again 2026-12-04 (C4452 step 10c, board monitoring-logs): Monitoring's Logs tab is marked current on the Logs page, which now draws the tabs; on this page nothing drawn moves. Compared by the template's diff. Templates sha256 before: `2a8dc36ff579eb040c4a0f5b063a5331968fa937ec636b8cd8ae09696406114d`.
Compared again 2026-12-21 (C3166, the page waits on nothing): the metrics page draws Monitoring's heading and tabs at once and the builder (the sentence, the query, the answer) as a starting slot, "Reading <network>'s metrics from Prometheus…", replaced by the same builder once the page has drawn; every region's verdict stands once it has answered (history-ask-metrics.md logs the deviation). Compared by the template's diff. Templates sha256 before: `be204c519bf5638bb5444b47acffea8aa61e78ca2c72cf13913eee49e58c8ad7`.
Compared again 2026-12-31 (C1528): Monitoring's tab strip gains Heartbeat after Coverage (the Heartbeat windows page as a tab, board heartbeat-tab); nothing else in the compared templates moved, so this page's tabs region gains one tab and every other verdict stands. Compared by the templates' diff. Templates sha256 before: `39f346b7e8367db6cd8da7fe80197522b8f7be41ff1d80277cc4afa086452dd6`.
Templates sha256: `708d994e5d45852538a27a168789c3e2dda978bf194f35e1208281c0fb16206b`

The builder region itself (its rows, the query, the answer) is compared in
docs/fidelity/history-ask-metrics.md, and the logs builder's in history-ask-logs.md; this record
holds the page around them and the sentence.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is (A to C) | Monitoring, its Explore tab | the metrics and logs builders at their addresses under History › Query, drawn under Monitoring's heading and tabs; the sidebar's Explore and Monitoring's Explore tab open the metrics builder | **same** |
| The heading (A, B) | "Monitoring" | "Monitoring · <network>" with its how link, and a line saying what Explore asks, as the Overview's heading | **same** |
| The tabs (A, B) | Overview, Dashboards, Explore, Logs, Alerts, Coverage, Profile, Explore underlined | the same seven, Explore marked (`aria-current`) | **same** |
| The sentence (A) | "Show [Input errors] for [routers] over [7 days] by [interface]", each slot boxed | "Show [what] for [which devices] over [the range] by [the grouping]", the builder's own choices, each slot boxed; a slot no one chose dashed, its words the builder's default | **same** |
| Ask, Sentence and Code (A) | Ask and a Sentence/Code switch at the sentence's end | Ask at the builder's foot and the Builder/Code switch in its head, where the builder draws them | **deviation** (log: Board monitoring-explore: Monitoring › Explore, the question as a sentence) |
| The PromQL and Start from (A) | the query under the sentence; Start from's questions beneath | the builder's query box and its Start from row, as the builder draws them | **same** |
| The answer (A) | a chart with its legend and age; the builder's table | the builder's answer, as compared in history-ask-metrics.md | **same** |
| A slot pressed (B) | the "for" slot filled, its choices in a popover under it | the slot opens its row in the builder below (Devices), outlined, the address naming it | **deviation** (log: Board monitoring-explore: Monitoring › Explore, the question as a sentence) |
| The logs builder | not on this board | under the same heading and tabs, Explore marked; no sentence | **deviation** (log: Board monitoring-explore: Monitoring › Explore, the question as a sentence) |
| The phone (C) | the slots stacked, one to a line | the sentence one slot to a line below 640 px | **same** |
| History › Query's questions | not on this board | at their address under History's tabs, each opening the builder here | **same** |
| Logs folded in | not on this board | the Logs tab opens Monitoring › Logs, compared in docs/fidelity/logs-tail.md (slice 10c) | **same** |
