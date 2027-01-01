# Fidelity: the device page's Neighbours

A device's Neighbours as built (`/v2/device/<name>?tab=neighbours`, drawn under Overview since
the five tabs: the adjacencies the device reports, by protocol, against the set its committed
intent implies), compared region by region with what its sign-off described (C1302: one of the
eleven screens no walk touched). Neighbours has no board of its own: NSOT_STAGE7_PLAN 1g step
(a) approved the device tabs by name on 2026-09-30 (`tests/signed_off_screens.py`), and the
Services mockups' device board (`redesign/Device.dc.html`) draws the tab in its strip and
nothing of its content. So the plan's words are its board: "Neighbours: CDP, OSPF, BGP, tunnels,
and each link's state. Per device", carrying C38: "the EXPECTED adjacency set, derived from
committed intent, against what the device reports". Read from the page's shots
(`tests/test_board_shots.py::test_tab_netbox_and_neighbours`, at 1440, 1280 and 390), on
tests/test_neighbours.py's world: the lab's real captured Prometheus answers (OSPF, OSPFv3 and
BGP for r3, hours old, so each protocol is its last good report), the adjacencies reader's read.
The device page's shell is compared in docs/fidelity/device.md.
Compared 2026-12-29.
Templates compared: templates/v2/_neighbours.html
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `cfad8f2d34f5589d421e66148a2eaa7cebfd8a68611b88ecbfd6d51593bb1d8e`.
Compared again 2027-01-01 (C4735, the operator's walk: r2's header read "0 neighbours up" beside "every check passes"): the adjacencies reader's view now carries the count up beside down and not seen, and the summary line above the tables draws it ("…not up on r3; 12 up.", or "…is up: 12 adjacencies."); words added to one line, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `858297da5da3d71b30ff442dd4803a65a3ecccb4d0c44b583bd299d0f5ac95d7`.
Templates sha256: `dfef497b8435d88f3dca381c950c1974520aef4d7448672a95ea99a47e1fa9a4`

The shot showed one defect, fixed in the change that wrote this record: the last-good line drew
"As of 04:12 MDT : r3's …", the flex row's gap between the time and its words (C4704); the words
are now one run beside the mark. It also showed a row's rule darker under the first cell than
the rest (C4707, registered, not worked).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Sign-off | Built | Verdict |
|---|---|---|---|
| Where it opens | a tab, Neighbours, the seventh of eight | under Overview, where the old address opens it, and from the Overview's Neighbours tile | **deviation** (log: Board device-header: a device's page as a hub, its health header, five tabs and the command bar) |
| The frame | a tab's card | one section, no box | **deviation** (log: Stage 5 step 6: the Neighbours tab's method one level down.) |
| The answer | the expected adjacency set against what the device reports | one sentence first: "Every adjacency intent implies for r3 that is measured is up", or how many are not up | **same** |
| By protocol | CDP, OSPF, BGP, tunnels | a heading per protocol the device reports (here OSPF, OSPFv3, BGP), each its own table in one column layout | **same** |
| Each link's state | each link's state | State: the state's badge and its word (up full, up established), RIP's last heard on hover | **same** |
| Neighbour and address | per device | Neighbour, linking the peer's own page when Mercury manages it ("outside management" otherwise), its address in code type, IPv4 and IPv6 alike | **same** |
| Via | not described | the interface, or the peer's AS for BGP | **same** |
| A last good report | not described | when a protocol's scrapes have failed since, a warning line "As of <time>: r3's <protocol> scrapes since then have failed, so this is its last good report", and each row "as of <time>" | **same** |
| When it was read | not described | "Read just now by Mercury's adjacencies reader, every 60 s." | **same** |
| How it is read | not described | under a closed "How these are read" | **deviation** (log: Stage 5 step 6: the Neighbours tab's method one level down.) |
| Phone width | no drawing | each protocol's table scrolls sideways inside its box, the sentence and the as-of lines wrap; nothing past the screen | **same** |
