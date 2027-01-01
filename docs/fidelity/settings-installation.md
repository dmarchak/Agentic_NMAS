# Fidelity: Settings › Installation (Mercury's own settings)

Settings › Installation as built (`/v2/settings/installation` and its tabs, now the side menu's
"Mercury" pages), compared region by region with its boards (C1302: one of the eleven screens no
walk touched). Read from shots of the boards and the page side by side, in the same headless
Firefox (`tests/test_board_shots.py::test_unchecked_screens`), on the browser layout test's world
(tests/test_v2_layout_in_a_browser.py `served`: test_profile_apply's lab, two networks, no
NetBox, Proxmox or records database set, the integrations reader not yet run).

Boards: on the second canvas ("NMAS v2 mockups"): `InstallCards.dc.html` (board F3, the cards
with every setting a control, signed off 2026-10-09 with the TFTP root retired), its Records
database card `RecordsDbCard.dc.html` (board F2, approved 2026-10-09 with the operator's three
conditions) and `InstallTabs.dc.html` (board F4, the four remaining tabs, signed off
2026-10-10). Board F (2026-10-05) is the page F3 redraws. There is no phone board.
Shots: the boards at 1440 and 1280 (`settings-installation-board-*`,
`settings-installation-records-board-1440`, `settings-installation-diagnostics-board-*`); the
page's Connections at 1440, 1280 and 390, Diagnostics at 1440 and 1280, Access and identity and
Platforms and roles at 1280, Console servers at 1280 and 390.
Compared 2026-12-29.
Templates compared: templates/v2/settings_installation.html, templates/v2/_records_db_card.html, templates/v2/_records_stores.html, templates/v2/_install_access.html, templates/v2/_install_platforms.html, templates/v2/_diag_redaction.html, templates/v2/_diag_drift.html, templates/v2/_diag_inflight.html, templates/v2/_diag_log.html, templates/v2/_console_servers.html
Compared again 2026-12-31 (C901, the operator's walk W1: "device(s)/group(s)"): each count this record's templates draw says its noun agreeing with it ("1 line", "3 lines") through the `counted` and `plural` filters, a button's label ("Deploy 3 lines to r2") by its own ending, never "line(s)"; a word's ending only, no region moves and every verdict stands. Compared by the templates' diff. Templates sha256 before: `5eff391d2a716156bfd37aecf0193e60abfb41e0c688bb8b1e5ffff3956322ba`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `9defa61f7d1373c744ce858744dcf8135fef56072e543323ac35634587e02fa3`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `3725e50e2dc2a51ee1e8a63afa41c1849dad2f8fc302342686bf9bbe501e8ee8`.
Compared again 2027-01-01 (C4738, no link once a row): a "How does this work?" drawn beside each row's control (a lease's Release, a conflict's Exclude, a switch's Verify now and Preview the fix, a policy's Withdraw, a snapshot's Analyse, a store's Move, a device's Pick or Capture, a person's display name, a command's Group again, a line shape's Approve, a message's Known noise) is now one link in the card's or section's head (`how-head`, `card-head-how`), or one line above or below the rows. Nothing else on the screen moves. Templates sha256 before: `c6771dde9ad7a7053bcb55de7386c80e01b70908fdfe19497c917ff2ff87a6e7`.
Templates sha256: `d83c6df84a0f27d48a3321bf5fe05cbed359025683879c9b214b2ef9c4689e66`

The shots showed three defects, fixed in the change that wrote this record: Connections' sentence
put two connections in the singular ("NetBox connection and Proxmox has not been read yet",
C4701); the gates table broke each action's name inside the word ("Approv / e", C4702); and,
on History's Re-apply (its own record, docs/fidelity/reapply.md), C4700.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar and menu | the sidebar with Settings current; a tab row: Connections, Access and identity, Platforms and roles, Server, AI and workflow, Diagnostics | the sidebar; beside the page Settings' one side menu, "This network" (the network and Change, its four pages) over "Mercury" (Connections, Access and identity, Platforms and roles, Console servers, Diagnostics, AI, Notifications, System health), the page's item current | **deviation** (log: Board settings-menu: Settings, one side menu) |
| Head | "Installation" and the banner "These settings apply to every network (20)…" in a callout | "Mercury · Connections" (each page its own name), "every network" beside it, the banner's words as the document's paragraph | **deviation** (log: Stage 5 step 2, slice 3: Settings › Installation as a document.) |
| The sentence | none | one sentence from each connection's stored health, the one to act on first ("NetBox connection and Proxmox have not been read yet.") | **deviation** (log: Stage 5 step 2: Installation's sentence.) |
| Find a setting | none | a search box over the page, its matches linked to where each setting is set | **deviation** (log: Stage 5 step 2, slice 2: Find a setting.) |
| The cards | a grid of boxed cards, two across | sections one under another, a hairline above each and no box, at the reading measure | **deviation** (log: Stage 5 step 2, slice 3: Settings › Installation as a document.) |
| Records database (F2) | not configured: Host, Port, Database, Role, Password, Save and Test, "Test needs a host and a password. Empty host: Mercury's records stay on files" | the same fields, each with its words under it; Password "not set" with Replace…; Stores on it; Save, How does this work?, Test; the line about the database down; who last changed it | **same** |
| NetBox connection | URL, API token "set" with Replace…, Auth scheme, Verify TLS, Writes allowed "on" with Turn off, Save, Test, (i) | the same controls, labelled in words ("Token sent as", "Check the certificate"); Writes allowed its state and how it is turned on, here "off", set by a confirm | **deviation** (log: C2820 item 26: Installation's fields labelled in words.) |
| Proxmox | URL, Node, Token with Replace…, Token expires, Verify TLS, Backup VMs, Backup storage, Save, Test | the same, in words ("VMs whose backups are checked", "Check the certificate"); Token expires a date field | **deviation** (log: C2820 item 26: Installation's fields labelled in words.) |
| Commit author | Name, Email, Save, the Actor: trailer's line | the same | **same** |
| Server | its own tab: Bind, Port | a section on Connections: Listen address and Port, each saying it takes effect at the next restart | **deviation** (log: Settings › Installation: Server's card on Connections, its tab gone) |
| Record stores | a table, a store per row | a block per store: where it is kept, its last check, Move to the database… | **deviation** (log: C2610: a block per store) |
| No-change windows | not drawn | a section: daily times when no scheduled change may start | **deviation** (log: C1317 fixed in Phase 7: no-change windows a setting) |
| Other credentials | not drawn | a section: each credential Mercury does not hold, by name and expiry day | **deviation** (log: C1496: Other credentials, a card on Settings › Installation) |
| Outside services | not drawn | a section: Ask GitHub, one switch | **deviation** (log: the Outside services card, one switch, Ask GitHub) |
| Access and identity: the gates (F4 A) | read-only: Action, Means, Verified identity, A person, Origin, Record this decision | the same columns, each cell's setting described under its badge, the origin in words; why it is read-only under the table; each action's name one line (C4702) | **same** |
| Access and identity: Cloudflare Access, Service tokens, You | three cards | three sections, the same facts | **same** |
| Platforms and roles (F4 B) | the platform map editable (a row per entry, Add, Remove), Preview changes, the roles read from NetBox | the same, with each entry's NETCONF and the default driver | **same** |
| Console servers | not on F4 | its own page in the menu | **deviation** (log: Console servers: a tab of Settings › Installation, not a sidebar item) |
| Diagnostics (F4 D) | redaction, drift checks, in flight, the app's log | the same sections, each with its age and its action | **same** |
| Phone width | no phone board | the menu's items above the page, the sections one under another, every field the screen's width | **same** |
