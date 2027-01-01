# Fidelity: the device page's Inventory tab (NetBox's record)

The device page's NetBox tab, now named Inventory (`/v2/device/<name>?tab=netbox`: what NetBox
holds about the device, who owns that record by Mercury's own provenance, and what NetBox lacks
of the device's committed saved config), compared region by region with its board (C1302: one of
the eleven screens no walk touched). Read from shots of the board and the page side by side, in
the same headless Firefox (`tests/test_board_shots.py::test_tab_netbox_and_neighbours`), on
tests/test_device_netbox.py's world: NetBox's real records of r3 and r6, captured read-only on
2026-10-01, the provenance writers' records (r3's a person's), and the netbox-lag reader's read.
The device page's shell (crumbs, header, the buttons beside More) is compared in
docs/fidelity/device.md.

Board: `redesign/DeviceNetBox.dc.html` ("Device: NetBox", 1440), on "NMAS redesign mockups", the
Services mockups NSOT_STAGE7_PLAN 1g signed off on 2026-09-30; `redesign/PhoneNetBox.dc.html`
is the sidebar's NetBox page at phone width, read for the tab's phone layout.
Shots: the board at 1440 and 1280 (`tab-netbox-board-*`), PhoneNetBox at 390; the page at 1440,
1280 and 390 (`tab-netbox-page-*`).
Compared 2026-12-29; compared again 2026-12-30 after C1375 (What NetBox lacks counts and lists
the prefixes the import would make): the page's shots at 1280 and 390 draw every region as the
table says. The shot's world is not judged, so the behind notice where the prefixes are counted
is not in the shots; its words are held by tests/test_netbox_after_intent.py (`TestThePrefixes`).
Templates compared: templates/v2/_netbox.html
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `77dd01e27e48edaef14f1bac5047109c616d8e68a97d5c70c6473645b014834c`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `8281cf992742ded19c271609bb91b2b4cd266bdd3c16bb7be597b39528cfda62`.
Compared again 2027-01-01 (C4738, the moved links wrapped): a link moved into a card's head sits in its own `card-head-how` span, and one heading a card's rows or controls (a DHCP section's, an SDN responses card's, the coverage legend's, the NetBox tab's limits line, the re-apply statement, the save result's heading) in a `how-head` span, where the browser reads it as a head's link, not as the control beside it. Nothing moves on the screen. Templates sha256 before: `41bdd2b8e7deeea2d589951bdd54a4db4575194096214aa7e68cad192b18879a`.
Templates sha256: `ed45f866b687711b43bb5a7daec51a11cec5885e35dd0f1e8517e24625218856`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The tab's name | NetBox, the sixth of eight tabs | Inventory, the fifth of five | **deviation** (log: Board device-header: a device's page as a hub, its health header, five tabs and the command bar) |
| The tab's frame | two cards side by side, the record and the interfaces | one section, no box, a rule above it | **deviation** (log: Stage 5 step 6: the device NetBox tab has no box.) |
| About the tab | "What NetBox holds, and who writes it" at the card's right | the (i), "About this tab", at the right | **same** |
| Who wrote it | "Written by: the NMAS's import, 30 Sep 09:05 from the golden of 09:02" | the provenance badge and its words ("person: A person's record: Mercury did not create it. Mercury updates the fields it imports and never deletes it.") | **same** |
| The record | rows Object (a NetBox link, site, role, platform), Primary address | the facts: Status, Role, Platform, Site, Model, Primary IPv4, Interfaces and IP addresses counted, Tags, Created, Last updated | **deviation** (log: A device's Inventory tab: NetBox's record as facts, its interfaces and addresses counted) |
| A platform NetBox holds differently | not drawn | a notice above the facts naming NetBox's platform, the inventory's, and that the inventory's is the one Mercury uses | **deviation** (log: A device's Inventory tab: NetBox's record as facts, its interfaces and addresses counted) |
| Config context | "masked: 2 credential positions hold no value" | not drawn | **deviation** (log: A device's Inventory tab: NetBox's record as facts, its interfaces and addresses counted) |
| Drift | "1 change made in NetBox directly", see it | "Mercury has recorded no write to this record", or its writes counted with the last one's time and person | **same** |
| Interfaces, addresses and cables | a table per interface: address, VRF, cable to | not drawn; what NetBox lacks of the committed saved config (interfaces, addresses, prefixes, cables), under What NetBox lacks, or that it holds all of it | **deviation** (log: A device's Inventory tab: NetBox's record as facts, its interfaces and addresses counted) |
| Open in NetBox | the record's NetBox link in Object | "Open in NetBox" under the facts, then when the record was read and how often | **same** |
| Read-only line | "Read-only. NetBox is written only by the NMAS's imports and onboarding; there is no edit here and no link to edit it in NetBox." | Import into NetBox… and Set status…, each previewed and confirmed once, and the line saying so | **deviation** (log: The device page's NetBox tab gains "What NetBox lacks" and Import into NetBox… (0f, C1344)) |
| Phone width | PhoneNetBox: the NetBox page's cards stacked | the provenance, the notice and the facts one under another, each fact's name beside its value, the buttons under them; nothing past the screen | **same** |
