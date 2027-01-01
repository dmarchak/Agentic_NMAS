# Fidelity: Map, the map fills the page (C4452, the UX fork's step 12a)

The Map page as built on the fork `ux/redesign`, compared region by region with its board. Read
from shots of the board and the page side by side, in the same headless Firefox, the page fed by
the topology tests' stored read built from the real captures (tests/test_topology_v2.py,
`_store`; `tests/test_board_shots.py::test_map_canvas`).

Board: docs/boards/map-canvas.html (A, 1280 with the drawer open; B, the drawer closed; C, ?
opened; D, the phone), drawn 2026-12-05 by the agent on the interface proposal the operator
approved 2026-12-03 ("Approve all, but implement as a fork") and counted as signed off under the
Phase 7 mode (docs/STANDING_APPROVAL_LOG.md, "Board map-canvas").
Shots: the Map at 1280 (the drawer open), at 1280 with the drawer hidden, at 1280 with ? opened,
and at 390 on the Map tab. Compared 2026-12-05. The regions this board does not redraw (the
links, chips, icons, a link's card, the path, the what-if) stand as docs/fidelity/topology.md
records them.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The canvas (A) | the map from the top bar to the window's foot, no page margin | the same; measured in the browser, the map's box runs from the top bar to the window's foot | **same** |
| The toolbar (A) | one floating bar: Map, Find, Protocols, Path…, What-if…, View, ? | two floating cards, one under the other: the name, its summary and Find, then the controls; a row of seven controls and the summary do not fit one line at 1280 beside the drawer | **deviation** (log: Board map-canvas built: the Map), the log's 1 |
| View (A, callout) | Ports, Labels, Snap to grid, Weak points, Reset layout | the same five, in a popover under View | **same** |
| The zoom (A) | −, 100%, + at the bottom left | the same | **same** |
| The minimap (A) | bottom right, the part in view outlined | the same; it shows, it does not move the map | **deviation** (log: Board map-canvas built: the Map), the log's 2 |
| The drawer (A) | Needs attention on the map at the right, its filters, the weak points, Close in its heading | the same cards as the page's column, in a drawer down the right edge; Hide is a button above it at the top right | **deviation** (log: Board map-canvas built: the Map), the log's 3 |
| A link's card (A) | in the drawer when a link is selected | on the map, beside the link, as today | **deviation** (log: Board map-canvas built: the Map), the log's 4 |
| The drawer closed (B) | the map the whole width, "Needs attention (2)" at the top right | the same, the count a badge | **same** |
| ? opened (C) | the legend, the lines and the icons, the zoom's words, a link to Help | the same, with dragging and the labels' words | **same** |
| A path (A) | hop numbers on the map | the path panel under the toolbar, the path's links glowing, as today | **deviation** (log: Board map-canvas built: the Map), the log's 5 |
| The first fit (A) | the map fitted to the space beside the drawer | fitted to the canvas, the toolbar floating over its top | **deviation** (log: Board map-canvas built: the Map), the log's 6 |
| Phone (D) | the tabs, the Map tab's map | the same; only the heading's word changes | **same** |

Templates compared: templates/v2/topology.html, templates/v2/_topology_map.html
Compared again 2026-12-05 (C4457): a network that is not one has its own state, `no_network`: one muted notice in Settings' words in place of the map, where the page answered 500 (docs/fidelity/topology.md's line of the same date). `_topology_map.html` gained that branch and the state in its two lists of states with no canvas; nothing this board draws moved. A state the board does not draw (log: "C4457, the Map for a network that is not one"); compared by the template's diff, not by new shots. Templates sha256 before: `7bf1d9f9338c0b582b4aee1f8e4636d5e18fc794a3fb5e4fcf78abc778840895`.
Compared again 2026-12-19 (Compared again 2026-12-19 (C2027): `_topology_map.html` draws three things more, on a network with a controller only: Take out's choices gain a group, Control, with each controller and Mercury's own host; the Taking out panel has their words; and a switch that loses its only controller is marked "no controller" where a device is marked "cut off". A controller that is some switches' only one is a weak point's entry and SPOF tag, as a device's. A weak point's entry draws its title, which for a device is its name as before. No artboard draws a controller's loss; logged (docs/STANDING_APPROVAL_LOG.md, 2026-12-19). A network with no controller renders as before, and every verdict stands. Compared by the template's diff and tests/test_topology_control.py, not by new shots.)
Compared again 2026-12-20 ((C2578: board D's remainder): the map's **?** legend gains one line, the traced path and how many other copies the answer holds, only while a flow-table trace with copies is shown; the forms' hidden fields leave the trace's new filter out. Nothing this board draws moved.)
Compared again 2026-12-24 (C1363): the phone's Devices tab is headed "Devices by class", which is how its groups are formed (the legend's classes; no bands since C661), where it said "Devices by band". Words only; every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `65e43ebe6decf71560e216e90c0eceb5cc44f171f0006ee87c83ff4764c0a861`.
Compared again 2026-12-25 (C1035): the attention panel's "Apart on purpose" group is drawn open and every group's summary draws a disclosure marker (the topology record's line); nothing the map-canvas board draws moves. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `817c753ebe93cbf3d6ee79234bb2ff89231f8ecd5f4eacf0e324063f161385ff`.
Compared again 2026-12-25 (C1557): every form posting into the map's region holds its request slot (`hx-sync`, the topology record's line); an attribute only, nothing the map-canvas board draws moves. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `3c4057f70b761a5906c4a8810f095a39ad48038b4cce3c6333b3a23eb5ec6cbf`.
Compared again 2027-01-01 (C4738, one per card, the fourth slice): each card's controls lose their own "How does this work?" and the card keeps one, in its head (`card-head-how`) or as its list's head (`how-head`), naming every page and section its controls start; a macro's one link is drawn where the macro is called. Nothing else on the screen moves. Templates sha256 before: `4c06b02008ad6b0b8c4d1fc8bfb2ae98608ecd41d9f223636841794f65f2fb38`.
Templates sha256: `dcec952882d27b5571d2c1011675a4472d32b8212757d1295553cfd40038684b`

Compared again 2026-12-07 (C2842): `_topology_map.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `83a5e28d16c210c47e84c5d4c6efd7bf24adf4fe01c74a76f367a9035c65b10a`.
Compared again 2026-12-12 (C2415: Path… traces an IPv6 To): the running trace's one line names `show ipv6 cef <To>` for an IPv6 To and `show ip cef <To>` as before for an IPv4 one; the template's diff is that one expression, and nothing the map-canvas board draws moves. Every verdict stands. Templates sha256 before: `944b8a06f41fc947b544961684ca6d5f417b7b87345ab660c420fe3a16aa990a`.
Compared again 2026-12-18 (C3543, "a title is a summary of at most 70 characters"): the h1 is Map and its info link alone, the list's counts and reading time the same line beside it in a wrapping row (`.topo-title`), so the header bar over the canvas reads as before, and Path's heading names the trace with its answer the bold line under it. Compared by the template's diff and `tests/test_topology_v2.py`, not by new shots. Every verdict stands. Templates sha256 before: `2db14c7c44be20569b5921b59ba48d5acd3a23bc9d508e8d67638d6e50b14e2d`.
