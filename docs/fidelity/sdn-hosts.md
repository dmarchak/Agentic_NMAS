# Fidelity: SDN › Apps, Hosts found (C2973)

The Hosts found card on SDN › Apps and what opens in its place (the preview, a moved host's
cable, the refusals, the result), compared region by region with its board.

Board: text only, kept with the operator's reports (host-discovery-board.md), signed off under the
Phase 7 mode 2026-11-10 (docs/STANDING_APPROVAL_LOG.md, "Board host-discovery"). There is no
drawing to shoot beside the page, so each region's words and controls are read against the board's,
and the page is shot alone.
Shots: the card at rest with New, Moved and Left out open, and the preview with one of two hosts
unticked, at 1280 and 390 (`tests/test_board_shots.py::test_sdn_hosts`). Compared 2026-12-20. Two
things the shots showed were fixed the same day: the time the switches were read was missing, and
the tables were squeezed at 390, where each row now stacks.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is | SDN › Apps, above the NSOT export; the NetBox page for a network with no controller | the same, on a network whose devices are NetBox's; on the NetBox page it is the chosen network's card, below the job card | **deviation** (log: C2973, Phase 2, 1) |
| The lead | how many hosts are not in NetBox, then those there and those left out | the same, with how old the comparison and the reads are | **same** |
| The groups | New, Already in NetBox, Moved, Not seen lately, Left out, Can't place, Conflicts, each closed with its count | the same seven, those that need a person first | **same** |
| New's columns | name, MAC, addresses, seen on, first and last seen | the same; a link-local address shown, "not written" | **same** |
| Find | by name, MAC, address or switch | the same | **same** |
| Nothing new | "Every host on the fabric is in NetBox", no button | "Every host on <network> is in NetBox.", no button | **same** |
| A read that failed | said in place with Read again, the last good kept with its age | said in place, the last kept; it is tried again by itself | **deviation** (log: C2973 built, 2) |
| Can't place | the switch, the port, and Open the switch in NetBox | the switch and the port, no link out | **deviation** (log: C2973 built, 2) |
| Left out | links, ports with more than 3 MACs, a device's own MAC | the same, and a gateway address routers share | **deviation** (log: C2973 built, 4) |
| The preview's lead | what will be true afterwards; nothing sent | the same | **same** |
| Each host's row | ticked, its name to change, what it becomes | the same; the proposed name is the DHCP lease's when it gives one | **deviation** (log: C2973 built, 1) |
| A host nothing names | host-<MAC> until the vendor table lands | its maker and its MAC, the maker's full name beside the MAC; host-<MAC> with no maker | **deviation** (log: C2973, Phase 2, 2) |
| The totals and the undo | each kind's count; removed from the NetBox page | the same, with the device type, role and tag | **same** |
| The hash | beside the button | on the button's hover, as every v2 confirm draws it | **same** |
| NetBox writes off | refused, the preview still drawn | the preview says so and offers the box that turns them on, as every NetBox confirm does | **same** |
| Something moved | refused naming both ports, Preview again | the same | **same** |
| The result | each host added or failed, never green over a partial, then Export from NetBox | the same | **same** |
| A moved host | one host's preview: from, to, the old cable kept as the before | the same | **same** |
| A stale host | marked here and on the export card; nothing deleted | marked here | **deviation** (log: C2973 built, 3) |
| Phone | not drawn | each row stacks, its labels beside the values | **same** |

Templates compared: templates/v2/_sdn_hosts.html
Compared again 2026-12-20 (The card carries only what it draws, and its buttons' words are written where they are drawn; nothing on the screen moved.)
Compared again 2026-12-20 (Compared again 2026-12-20 (C2973, Phase 2): the card is drawn on the NetBox page too, where it says nothing of controllers or the NSOT export; a host's maker is drawn beside its MAC. The shots showed the heading indented from the card's text, on both pages; it now lines up.)
Compared again 2026-12-20 ((C2973): each group's rows and count are handed to it by name; nothing on the screen moved.)
Compared again 2026-12-25 (C4658): Hosts found's tables carry `stack-table`, the one phone-width shape of every stacked table, where they drew a copy of Analyse's block; below 700 px their labels are 80 px with a 6 px gap (were 76 px), nothing else moves, and nothing at desktop width. Every verdict stands; compared by the template's diff (a class) and the stylesheet's. Templates sha256 before: `1aa28890d9dd918a765e7615cc712537cc497184e0cca1bac977a54b584d1bd2`.
Templates sha256: `d0d8a86825fd9662a4f09f2c06bd3388d51c56f3fc0c30c034d4a768ab85dad5`
