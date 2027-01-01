# Fidelity: the device page's Intent tab (H, the one intent editor)

The Intent tab as built, compared region by region with its approved boards (C650's step), after
the operator's walk W1 (2026-10-16, steps 20 to 22 and 25, which edited s1's and s2's intent on
it and committed both; C444). Read from shots of the boards and the page side by side, in the
same headless Firefox, on the browser layout test's lab (`tests/test_profile_apply.py`'s: r2's
real captured configuration, its committed intent parsed from it by the real extraction, given
its syslog heartbeat first as a person does in `tests/test_intent_editor_v2.py`'s browser walk)
(`tests/test_board_shots.py::test_tab_intent`). The walk is a person's: the read-only card,
Edit, Loopback0's description edited (the deploy's other pending lines are the extraction's
heartbeat applet, never on r2's golden), an error typed and removed, the commit; then, apart,
another person committing a different line between the open and the commit. Read beside them:
the operator's W1 captures 24 (Editing s1's intent, opened at the bulk commit), 25 (Gi0/1's
description deleted: the diff, the Mode B notice, the checks) and 26 (Committed to s1's intent),
at about half desktop width.

Boards: on the "NMAS v2 mockups" canvas, page "7.4 Fleet" (A to M approved 2026-10-04):
`DevIntentEdit.dc.html` (H, THE intent editor in Document mode, signed off 2026-10-04, 1440),
`DevIntentFields.dc.html` (H's Fields mode, approved 2026-10-04, 1440),
`DevIntentStates.dc.html` (H's states: the read-only tab with Edit, an error, committed,
intent moved; approved 2026-10-04, 1440) and `DevIntentDiffs.dc.html` (H revised, C500,
approved on canvas v52 and built: every diff line its own row, one diff when they are equal,
both when they differ). The tab itself was approved with the device tabs on 2026-09-30
(NSOT_STAGE7_PLAN 1g). The boards draw r3 on 192.0.2.x; the lab here is r2.
Shots: each board at 1440; the page at 1440, 1280 and 390 in six states (`tab-intent-view`,
`-open`, `-edited`, `-error`, `-fixed`, `-done`), and `tab-intent-moved` and
`tab-intent-departs` (C884) at 1440.
Compared 2026-10-16.
Templates compared: templates/v2/_intent.html, templates/v2/_intent_edit.html, templates/v2/_intent_check.html, templates/v2/_intent_words.html, templates/v2/_intent_proof.html, templates/v2/_intent_secrets.html, templates/v2/_interfaces.html, templates/v2/_interface_form.html, templates/v2/_intent_tray_plan.html
Compared again 2026-11-13 (the operator's approved rule, "money shown as $"): `_intent_words.html` draws the drafting call's cost, in its three notices, through the `usd` filter (`modules.money.usd`, an exact amount). No element moves and no region's verdict moved; compared by the template's diff, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Money through one formatter"). Templates sha256 before: `88b16e5fd0b2ee63c061a5d8a0d1abad4235aaddc4c98b7c8c1156f00bee5f73`.
Compared again 2026-11-24 (the week plan's Stage 4, the toolbar assistant's hand-off, docs/design/assistant.md): `_intent.html` passes the Intent tab's `?words=` to `_intent_words.html` as *prefill*, and Change it in words' box holds those words before any draft, as F7-Q's box holds the decided sentence ("the box holding that sentence", same). Nothing is drafted or sent until the person presses Draft the change. No element is added or moves and no region's verdict moved; compared by the templates' diff, not by new shots; no deviation, so no log line. Templates sha256 before: `2c8805fe7dbaf6963556923f5495346c704dd048806fc9d791de0494d97c1a6e`.
Compared again 2026-11-27 (Stage 5 step 6, the survey's Intent tab line): the tab leads with its sentence, "r2's intent last changed <age>, in <commit> <subject>" (the commit's instant on the age's hover, where it is read from on the sentence's), above the heading and Edit, in place of "Last changed by <sha> <subject>. Read from the repository at HEAD, never from a file nobody committed." under them; the tab is a section with no box, the editor opened in its place keeping its own. Shot at 1366. Templates sha256 before:
`63ce12db55c649d1f8a9c814c9fbb32bc2e4d10c6cc13cdf73497f9c4f0b0e82`.
Compared again 2026-11-28 (C4305 (3)): in the editor's diffs a row that begins a top-level section (its line, or a section added or removed whole) is set apart from the rows above it by a gap (`dr-top`), so `line vty 0` never reads as part of the interface before it; no row, word or region moves, and every verdict stands. Templates sha256 before: `1189dc2d1c0061a021dca0fb47baa7e085f1cf3962cf25121060f135462f7955`.
Compared again 2026-11-29 (the operator's cost diet, C4388; board interface-actions A to C, `docs/boards/interface-actions.html`, drawn and signed off under the Phase 7 mode that day): the tab gains the Interfaces card under the document's section (`_interfaces.html`, with its form `_interface_form.html`, now compared here), its own region below; the document's section and every region above it are unchanged. Compared by the templates and their rendered HTML on the host's committed r2 and s1 (tests/test_interface_actions.py), not by new shots. Templates sha256 before (the six templates above without the two new ones): `649e1bc77bc1c5c15cd8a2220666ba26cad884ecb274b96feb612e70310ac2c3`.
Compared again 2026-11-29 (the review of 8c0672f19): a row whose state intent declares neither ("not set") offers Shut and No shut, each one's hover saying what it sets, where board A draws Shut alone: **deviation**, logged (docs/STANDING_APPROVAL_LOG.md, "Interface actions: both Shut and No shut where intent declares neither"); the form's element (`_interface_form.html`) carries `data-holds-live` and holds the plan's card in its place, so the redraw on intent's announcement waits while a form or a preview is under review, as the board's note says; Shut's and No shut's form in the assistant's answer says what it sets. No other region moves. Compared by the templates' diff and tests/test_interface_actions.py, not by new shots. Templates sha256 before: `05dda6bc5d17a724a6d4d07238d97fd0fa77f84eb556b960aa9114fb50eae8fe`.
Compared again 2026-11-29 (the full gate's browser tests on the squashed commit): the Interfaces card draws its one "How does this work?" in words beside its heading (C503: once per card; board A drew only the (i) beside each action), and at phone width (700 px and under) each interface is a wrapped block with its changes on their own line (board A drew the desktop table only; the Logs tables' pattern). Both **deviation**s, minor, logged with the card's line in docs/STANDING_APPROVAL_LOG.md ("Board interface-actions A to D"). No other region moves. Compared by tests/test_v2_layout_in_a_browser.py at 500, 1280 and 1366, not by shots. Templates sha256 before: `4c48800eb5b33f666b678c14b7807f07c9eeef950ea1fe95a3728101678b3bb6`.
Compared again 2026-12-03 (C4452 step 3 batch 1, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 1"): the edit's and the check's notices name "Remove lines" where they named Mode B. No control or region moves; the rows below that quote the old words read in the new ones, each a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `cdb53437c3fe29e951852e14258f3044c9a005d953324d60d43e74c6fecb8f97`.
Compared again 2026-12-03 (C4452 step 3 batches 2 and 3, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2", "The fork's words, batch 3"): "saved config" where it said "golden"; "Start intent from saved config…" where it said "Seed intent…"; "shared settings" where it said "layer". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `b5b82f1489da7cf0e89778fc5a2d14f307c85184c10a92d0e27bb61fcd43c831`.
Compared again 2026-12-04 (C4452 step 7, the fork only; docs/STANDING_APPROVAL_LOG.md, "Board device-header"): words only: the device page's menu is "More", so the intent page's next step reads "More › Start intent…" where it read "Actions › Start intent…". The tab itself is named Configuration in the bar (compared in device.md); no control or region here moves, and every layout verdict stands. Templates sha256 before: `a38185f60b86afcc81480c138fddbdd71835d4272c327eb0ea720a3810ec4954`.
Compared again 2026-12-04 (C4452 step 8a, the fork only; board device-config, docs/boards/device-config.html, signed off under the Phase 7 mode: docs/STANDING_APPROVAL_LOG.md, "Board device-config"). Shot from this tree in Firefox beside the board at 1280 and 390 (`device-config`, r2's real capture extracted and committed, Interfaces chosen, from tests/test_board_shots.py's `test_device_header`) and read region by region: under Change it in words, Sections and YAML as two views, Sections chosen: **same** as board A. The list of sections on the left, Device first, each with its count, the empty ones greyed "none": **same** as board A, but r2's document has 41 sections where the board draws 9, so the list runs the length of the page, and the empty ones are listed after the rest where the board keeps the document's order: both **deviation**s, logged with the board (a long document's list is long; empty sections last so the ones with values lead). The chosen section's table, `name` first, its keys as columns, one line per cell, scrolling sideways when wide: **same** as board A. Routing as a row per path: **same** as board B by tests/test_intent_sections.py, not shot. At phone width the list a row of chips above the section: **same** as board C. YAML draws the committed document as the row "The read-only card" below describes. The Interfaces card below draws interfaces a second time, with its actions: **later** (step 8c's form view takes its actions). Templates sha256 before: `723651a21d84d351b551024e3dc574ede880caeaad4afe5ff2eba4c747da85cc`.
Compared again 2026-12-04 (C4452 step 8c, its first part, the fork only; board device-config D, docs/boards/device-config.html, signed off under the Phase 7 mode: docs/STANDING_APPROVAL_LOG.md, "Board device-config D"): the Interfaces card's State column is Admin, and draws the admin state intent declares as one switch, Up and Shut, the declared side pressed and inert, the other side the button Shut or No shut was, previewing the same plan under its row; a port intent declares neither has neither side pressed and says "not set": **same** as board D. Edit description… and Access VLAN… in the changes column, unchanged: **same** as board D. The switch's one (i) after it where the two buttons each had one: **same** as board D. Compared by the templates' diff and their rendered HTML on the committed r2 and s1 (tests/test_interface_actions.py: each row's pressed side read against its declared state), and in the `device-config-tray` shot at 1280 below (r2's four interfaces, each "not set", Up and Shut both offered). Templates sha256 before: `aac84fc24332bd7d3b5d1d7156d54f2ec22d21995e3b0e3abd040c53129a6294`.
Compared again 2026-12-04 (C4452 step 8c, its second part, the fork only; board device-config E, signed off under the Phase 7 mode: docs/STANDING_APPROVAL_LOG.md, "Board device-config E"; `_intent_tray_plan.html` now compared here). Shot from this tree in Firefox beside the board at 1280 and 390 (`device-config-tray`, r2's real capture, Interfaces chosen, Loopback0's description typed into, from tests/test_board_shots.py's `test_device_header`) and read region by region: each plain value of the section a field holding intent's value, yes or no a choice: **same** as board E. The edited field marked: **same** as board E, but what it was is on its hover, not written beside it: **deviation**, logged with the board (a table's columns keep their width). Text fields first drew cut to their column (Loopback0's description read "nt identity x"); a text field keeps room for a sentence and the table scrolls sideways, the shot read again after the fix. The tray at the window's foot, "1 change" and its path, Discard and Preview and deploy with its (i): **same** as board E; at 390 the same, its buttons wrapping under the words. The device's hostname and platform in Device drawn, not fields: **deviation**, logged with the board. The plan drawn under the tray on Preview and deploy: **same** as board E, by tests/test_intent_sections.py's walk in Firefox (the plan's card, held from a live redraw), not shot. Templates sha256 before: `e0aec95774356bf9dc148dd4a2d65a0605a5640f0c6c4405ff8ebc286fa05d52`.
Compared again 2026-12-07 (C4375; board restore-or-keep B): `_intent_check.html` is drawn by Keep device's card too, its *keeping* set: its two diffs are headed "What Keep changes in <device>…", and its own Checks list and the acknowledgement of unmodelled lines are left to Keep's card (whose checks are Keep's stages, and which has no acknowledgement form). With *keeping* unset, as on this tab, nothing moves: every verdict here stands. Compared by the template's diff and the HTML tests/test_keep_device_v2.py and this tab's tests draw. Templates sha256 before: `fe93b04047f553bd8c1ac68dc0e24f4eaf9ea5d6d51ce4c0d7865009bfae7fd1`.
Compared again 2026-12-15 (C3290, the viewer's zone): `_intent_words.html`'s "Nothing drafted: …" draws the refusal's words through `times`, so a moment they say in UTC by name (the AI gateway's usage-limit refusal; `routes.v2.UTC_IN_WORDS`) reads in the viewer's zone by the one clock, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `23219a8dd4da7c7a751fe718a9df38f11a9691a0ad2af4e4f707da0954d90340`.
Compared again 2026-12-18 (C4562, "Human-facing means human-readable"): words only: `_intent_words.html`'s three notices name the drafting call's model as people name it ("Claude Sonnet 5.5", the `model_words` filter), its id on hover, where they named its id. No control or region moves; no region's verdict moved. Compared by the template's diff.
Compared again 2026-12-19 (C1783, board top-search F): each row of the Interfaces card (`_interfaces.html`) has an id, so the top bar's search can open a host's port, and the row it opened is outlined; nothing else is drawn differently and every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `eef32bad4f6f270f4baf8b3938e9f9993d54dc93261aa30bfd488d451954e34f`.
Compared again 2026-12-19 (C1430): `_intent_check.html` draws a warning above the checks when an edit drops a line Mercury may reach the device by: each line, why, and the tick the commit waits for. Board H has no such state; the deviation is one line in STANDING_APPROVAL_LOG.md, 2026-12-19. Every other edit draws what it drew. Every verdict stands. Templates sha256 before: `168c09e1a3daad70f288cb8432ec9148e2fea4fc0ccdf8c4a71e16158cf8b701`.
Compared again 2026-12-24 (C1228): `_intent_check.html`'s passing check says "every key is one intent reads where it sits", where it said "every interface key is one intent reads", narrower than the check C1183 made (`intent_edit.validate` refuses any key intent does not read where it sits, in all 31 sections). Words only, in the same line; no deviation. Compared by the template's diff and tests/test_intent_editor.py, not by new shots. Templates sha256 before: `8b3d091c406d948e9efe0506c78d01f88a19e8c4ff64f51bd9e3a5756fbb3df2`.
Compared again 2026-12-24 (C2202): the commit result draws the subject as committed (masked) in place of the typed line, and when masking changed it, one warn line saying the line held what reads as a secret and was committed masked; the board drew the commit result without that case (a deviation, logged in STANDING_APPROVAL_LOG.md). Every other verdict stands. Compared by the templates' diff. Templates sha256 before: `8f9867f81495dde9bae43b516923427fcf54e19fffed91924227273ad805d5b0`.
Compared again 2026-12-24 (C1142): `_intent_check.html`'s count of secret-bearing lines not compared now says why it matters, in the same sentence: a hand change to one would not show here, and the drift check compares the device's real values with its saved config. Words only, in the same line, drawn only when a line was masked; no deviation. Compared by the template's diff and tests/test_masked_lines_not_compared.py, not by new shots. Templates sha256 before: `d7064292fb2fd2c1cde2cf6ce98bfea21c8e1c4757037cf2584abe795751050f`.
Compared again 2026-12-24 (C1520): the editor's "Lines intent does not model" list draws each acknowledgement no unmodelled line needs any more after the unmodelled ones, unticked, with an amber "stale" badge on its row and "N stale" beside the heading, and one muted sentence under the first saying a deploy waits until it is dropped and that writing the ticked lines drops it; with none stale the list is drawn as before. Same place, rows and classes. Compared by the template's diff and tests/test_intent_editor_v2.py, not by new shots. Templates sha256 before: `d9117e52d3b817bae3d828abddde35dce599b1074bb094c0741c460735ccb35d`.
Compared again 2026-12-26 (C1949): in a commit that changes formatting only, the editor's "Lines intent does not model" list draws its checkboxes and its acknowledge button disabled, with one muted sentence under the list saying to commit the formatting first and acknowledge lines in a commit of their own; the list, its rows and their place are unchanged, and any other commit draws as before. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `589e3556bd98e82c471f38738b427420bb752fb163f695952be09da4e82413d8`.
Compared again 2026-12-31 (C901, the operator's walk W1): the document's lines are numbered beside it, as the board numbers them (a gutter scrolled with the text box and numbered again as lines are typed); the board's changed-line marks stay undrawn. The document row's deviation is narrowed to those marks and logged again; every other verdict stands. Compared by the templates' diff and the board. Templates sha256 before: `8a599efc5b2d7396a0bd9bc389e74cb07b6e013b5edf021cd1292d9643f6cb77`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `37cea031d20b3aea0f9f58c7d8b9e128f114f47687238daf43fc9b82ca3e292f`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `e2c04b33e3f5116e24d4dfb8318acf11ab6f2bb032c0d072e0341c1d8c892b54`.
Compared again 2027-01-01 (C4738, the same slice): its last adjustments (the Devices menu's one link at its foot, the interfaces card's per-row (i) gone, the re-subscribe card left for a hand) move no region further. Templates sha256 before: `886b9fdb787b0ba3be15cbb69c64270038530ee040b85f50b96a5adf5472e250`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `a550963285091f5440ad60e5f7dbf4832c3c71162508026547d3eab08aaffb04`.
Compared again 2027-01-01 (C4738, one per card, the fourth slice): each card's controls lose their own "How does this work?" and the card keeps one, in its head (`card-head-how`) or as its list's head (`how-head`), naming every page and section its controls start; a macro's one link is drawn where the macro is called. Nothing else on the screen moves. Templates sha256 before: `173d9f81e95c04796f8c6e084755ab784ed20d0f7203694389b8e7e57a717626`.
Templates sha256: `0fe319443f3da67157d5899cd230ad9f8fbf689a06e4935e8dd58acb20617964`

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_intent_edit.html`, `_intent_words.html` and
`_intent_secrets.html`, each place that draws a person (who a commit was made as, who last
committed the file, who set a typed secret) now draws them through the `people` filter, by
display name (the name the person set, else the part of their identity before the "@"), in the
same element and position; the confirm's "You are confirming as <name>." names the person the
same way. No region is added, removed or moved, and no other word changes. Where the board
draws an identity the built screen draws the name, a deviation logged once for every screen
(log: Display names: a person is drawn by display name on every screen). Every other verdict
stands.

**Compared again 2026-11-03 ~04:4x UTC for C2331 and C2332** (the operator's walk on r8): a
commit's result that names a reference with no value now holds the Secret references card
below its foot, the card the offer's Set value… opens (the result replaced the section that held
it, so the press had no target); and "What a deploy would send now" says a reference with no
value in words, "(no value: <ref>; a deploy is refused until it has one)", where it drew the
mask. Compared by reading against the boards the tab's record names (board H-S's card, its
regions unchanged; the result's other regions untouched): the card as the tab draws it, in the
place it held before the commit. Held by tests/test_intent_editor_v2.py and
tests/test_secret_refs_resolve.py. Templates sha256 before:
`4fd84f62f46f581f4c698ace3230b52a4a3a32b7db6c3638e8cfd8153ab9d942`.

**Compared again 2026-11-02 (C2299, board FC phase 2 (a)), by the template:** the Secret
references card reads the device's intent with its committed layers merged under it, so a
reference a layer names is a row like the device's own, and Set value… sets it for the device;
its empty state reads "…'s committed intent, and every intent layer it takes, name no secret
reference". With no layer nothing drawn changed; no region's verdict moved. Templates sha256
before: `c36b3cb09386ce20d22e3a387ca6a6b30623eb0e7ba1833fa6e4b6b4c6a099cf`.

**Compared again 2026-11-02 (C2283, board FC's FC3, `FleetChanges.dc.html`, approved with
changes 2026-11-01):** `_intent.html` draws, when the network has committed intent layers the
device takes, the layers by name with the commit that last changed each file (the file and its
subject on hover), and a Path, Value, From table of every value a layer supplies and each of
the device's own that overrides one ("this device (overrides network: corp.example)"); every
other section is named as the device's own in one line; a merge that cannot be made says so,
naming the path, in place of the table. With no layer the tab is unchanged. Shot
`tab-intent-layers` (1440, 1280, 390) beside FC3 at 1440: the table's three columns, its rows
(a tag layer's account, the device's own value over the network's) and "this device
(overrides …)" **same**. **Deviations**, logged in STANDING_APPROVAL_LOG: the head names each
layer's commit rather than one commit for one value ("Last changed by 5a1e2f0 … (the layer
commit that supplied users › lab)"); the From cell is text, not a link, until FC2's layer page
exists; the rows carry no Override here…, Use the layer's… or Edit… (phase 2's writes; Edit
stays the card's); the device's own sections are one line, not a row each; the network layer
reads "network", not "network default". Found while comparing: the Secret references card
lists only the device's own document's references (C2299). Templates sha256 before:
`c646b63fb30256202c2c6899fbd0836d40711adb229a65d7885991dac8eb4944`.

**Compared again 2026-11-01 (C2292), by the template:** the editor's head reads "opened at
commit <sha, 10> (its subject, its time), document <blob, 7>", the commit the committed view
and a deploy name, the document's own id labelled; the moved notice names each side's document
and the commit that moved it. Boards H and DevIntentStates draw "opened at c81d03e" alone: a
**deviation** in wording only, logged in STANDING_APPROVAL_LOG. Templates sha256 before:
`c7de06101538b630589d9924a6cdac4284f05dc154d57a2b702dab0914d155b8`.

**Compared again 2026-11-01 (C2288):** the committed result's footer takes
`_intent_deploy_offer.html` (included by `_intent_edit.html`): when the committed intent names a
secret reference with no value, "Before it can be deployed" names each with **Set value…** (the
Secret references card's write-only form, scrolled into view) and **Plan a deploy…** is drawn
greyed with its reason; re-read on `nmas:credentials`. Shot `tab-intent-done` again (1440, 1280,
390) beside DevIntentStates' state 2: the result's head, its two columns and Edit again / See it
in History **same**; the offer is a **deviation** (board H's state 2 draws Plan a deploy… alone),
logged in STANDING_APPROVAL_LOG. Templates sha256 before:
`3a4716458cf3c8b58a47f3be90adfae602c4cbf39c2d43091d41a372701c95b3`.

**Compared again 2026-11-01 (C2287):** `_intent_secrets.html` gains a fifth state, "the
device's value, as it keeps it" (a value the device keeps as typed, an SNMP community's, seeded
from its capture or carried by a verified deploy), coloured as held and counted with held in
the head; the purpose names an SNMP community and the enable secret. Shot `tab-intent-secrets`
again (1440, 1280, 390): the card's layout, controls and order **same**; the community's row
reads "SNMP community, RO" where it read "named in intent"; the fifth state is a
**deviation** from board H-S's four (STANDING_APPROVAL_LOG, 2026-11-01).

**Compared again 2026-11-01 (C235, board H-S, `DevIntentSecrets.dc.html`, approved under the
Phase 7 mode):** `_intent.html` includes the **Secret references** card
(`_intent_secrets.html`, which joins the templates compared) below the committed document, for
a device whose intent is not bootstrap only. Shot `tab-intent-secrets`
(`tests/test_board_shots.py::test_tab_intent_secrets`, on test_tab_intent's lab: r2's intent
parsed from its captured configuration, given an account `lab` and its syslog heartbeat in one
commit): the board at 1440, and the page at 1440, 1280 and 390, the card, Set value… opened
for `lab`, then the value stored.
- The card's head: the title, the count of references by state and the refusal sentence, How
  does this work? at the right. **same**, but the subtitle says "at HEAD" where the board names
  the commit (`9b02d11`): **deviation** (the card reads the document at HEAD and carries no
  sha; the document card above names the commit).
- The rows: reference, what it is for, the state's chip, Set value… (or "changes by Rotate
  only" for the account Mercury signs in with). **same** in order and controls; the purpose is
  the account and its privilege ("Account lab, privilege 15") where the board adds a human
  purpose ("the blind runs' temporary account"), and a held value carries no provenance
  ("rotated 3 d ago", "from its capture"): **deviation** (intent holds no purpose, and the
  store keeps no time per value). The table head is the app's table style, not the board's
  capitals: **deviation**. At 390 the Held column is hidden, as the board's own rule does.
- Set value…'s form: the title with the reference and the device, the write-only sentence,
  Cancel; the value and the value again side by side; Why, in one line, across; the checks;
  the capture-back sentence; Stores the value for r2 only; Store the value. **same**, but the
  checks are listed as rules with the confirming person, where the board draws a pass chip on
  each as typed: **deviation** (they are checked at Store, and a refusal names each that
  failed, drawn in the form; no value is posted before Store).
- After Store the value: the board draws it as a second card; built as a notice at the head of
  the same card, with the reference, its typed chip, who, just now, what the deploy does next
  and the commit that recorded it. **deviation** (in place, as every v2 action's result), the
  row's chip reading typed below it.
- Every other region of this record rendered as before. No other region's verdict changed.
  How does this work? sits in its own span at the head's right (C505's rule: beside the head's
  heading), where the board draws it; compared by the template, the shots' place unchanged.
Templates sha256 before: `72208aaa5435a15ff1e368ea12a0856ac024393ab2370ae85a430ce7243686e6`.

**Compared again 2026-10-28 (PHASE8_PLAN 16.11 item 1, board FB):** `_intent_words.html`
includes Was this right? (`_ai_feedback.html`) under a draft, one end's or both ends', after
"What left the host"; not under a question back or a refusal. The control is board FB's and is
compared in its own record, docs/fidelity/ai-feedback.md; no region of this record changed, so
none was shot again. Templates sha256 before:
`6c4cc6ac2f2074737b44e14e62b2587b4344bba725de144715bcabb61d49a070`.

Compared again 2026-10-17 (C1023) after "Open (commit) with your edit on it" (`_intent_edit.html`)
and Write the ticked lines into the document (`_intent_check.html`) became busy on themselves
while their request is out ("Placing your edit…", "Writing them in…"). At rest the page draws
the same words. Compared by the template and the page the tests draw
(tests/test_v2_busy_on_itself.py), not a new shot; no region's verdict changed.

Compared again 2026-10-16 (C522) after `_intent_edit.html` gave each of its cards one "How does
this work?" in words, in its head (C503's rule): editing (before Discard the edit, where board H
draws it), committed (beside the title, as board States draws it) and intent moved (before
Discard the edit, not drawn there on the board); the buttons inside keep the (i) alone. Every
`tab-intent-*` shot taken again at 1440, 1280 and 390 beside the boards. The editor's head and
the committed result rewritten, intent moved now a deviation; no other region's verdict changed.

Compared again 2026-10-16 (C884) after `_intent_edit.html`'s committed result changed: what a
deploy would send is drawn as rows (the lines it sends), and the lines only the device holds
apart, with Remove lines (Mode B)…. `tab-intent-done` shot again at 1440, 1280 and 390, and a
new shot, `tab-intent-departs` (1440): Loopback0's description deleted and committed. The two
committed regions rewritten and one added; no other region's verdict changed.

Compared again 2026-10-26 (feature 7, board F7, `IntentWords.dc.html`, signed off under the
Phase 7 mode): `_intent.html` includes **Change it in words** (`_intent_words.html`, which
joins the templates compared) above the committed document, for a device whose intent is not
bootstrap only. Shot `tab-intent-words` (`tests/test_board_shots.py::test_tab_intent_words`,
on the host's real committed s1): the board at 1440, and the page at 1440, 1280 and 390, the
row drawn and then a sentence drafted (hosted AI allowed, the adapter answering as planted).
- The row: the label with the AI mark, the box at the row's width, Draft the change (busy on
  itself), its (i); at 390 the button wraps under the box. **same** as F7.
- The draft: the notice with the model and cost; the changes in words; the editor's own check
  column (`_intent_check.html`, the same rows, pending lines and checks as an edit typed by
  hand); what left the host. As F7, but for the footer: F7 draws "Why, in one line" and Commit
  to s1's intent; built to the preview only (the overnight order), the notice says the draft
  is not committed and to make it with Edit. **later** (feature 7's commit step).
- Every other region of this record rendered as before; the row adds no control to the
  editor's own card. No other region's verdict changed.
Templates sha256 before: `5f031cd1606d366b6d41d2f97beeda3250dc19fd44cee44a1a584f56e26451b7`.

Compared again 2026-10-26 (feature 7's parts 1 and 2; board F7 redrawn under the Phase 7 mode,
canvas versions 146 and 147). `_intent_words.html` gained how the names were read, Mercury's
question with its candidates, a name the device lacks with its interfaces, "Already so"
(C1771), and the commit: Why, in one line; Commit this draft; Commit and plan deploy; Discard
draft; and the committed and refused results. Shots: `tests/test_board_shots.py::
test_tab_intent_words` on the host's real committed s1 (its walk: drafted from shorthand, a
name s1 lacks, which host port, the choice drafted, committed), at 1440, 1280 and 390, beside
F7 at 1440.
- **How your words were read** (F7 1): each phrase, the name it resolved to and how; and when
  the Topology read could not be used, that sentence too. **same**.
- **Which one** (F7 7): the question from s1's own intent, no call, the candidates as buttons
  named by their descriptions, and Both. **same**.
- **Not found** (F7 8): a name s1 lacks, its interfaces as buttons (every one, where F7 draws
  four and "…"), and s1's neighbours linked. **same**.
- **The footer** (F7 1): Why, in one line, starting from the sentence; Commit this draft and
  Commit and plan deploy, each with its (i); Discard draft. **same**; the earlier **later**
  closes.
- **Committed** (F7 1b): the commit, as whom, Source ai-draft with the call linked, nothing
  sent, Plan deploy… and its (i). The row keeps your words in the box, where F7 draws it
  empty. **deviation** (log: F7 committed: the words kept).
- **Not committed** (F7 1c), **Already so** (F7 1e): their tests are
  tests/test_ai_intent_change.py's (moved intent, a differing patch, the no-op draft); not
  shot. **same** by their rendered text.
- Board 5 now draws C1770's behaviour (another device's name is words; a draft changing it is
  refused, naming it). **same**.
Templates sha256 before: `91ee38590f13ff5f43224862e60ebe3b5d999643989b1730e746cafb31d93162`.

Compared again 2026-10-27 (C1693, board H-N, `IntentNormalise.dc.html` version 165 on the
canvas page "C1693", signed off under the Phase 7 mode; its five proof lines as the operator
clarified them the same day). `_intent.html` offers Normalise the formatting… for a
hand-formatted document; `_intent_edit.html` opens on Mercury's formatting; `_intent_check.html`
draws the proof (`_intent_proof.html`, which joins the templates compared) and the editor's
Commit again, out of band; the refusal and the committed result say what Normalise did.
Compared by the templates against the board and by the page the tests draw on r2's real intent
laid out by hand (tests/test_intent_normalise.py: the client's fragments, and the real
browser's walk: offered, proved, a planted keyed-hash mismatch stopping it with Commit disabled,
proved again, committed in place, not offered after). **Shots owed** (log: Tab intent:
Normalise's shots owed (C1693)): board H-N and `tab-intent-normalise` at 1440, 1280 and 390
are taken with the next run of tests/test_board_shots.py.
Templates sha256 before: `83d13c05b9150e6145fd0e0df0f2da0705ddfe03d867747cdbf83b56f7aa9862`.

Compared again 2026-10-27 (C1907 and C1908's draft; board F7-Q, `IntentWordsAsk.dc.html`,
version 168, signed off under the Phase 7 mode; the hash above written again after the
two-device commit's hidden fields changed, its patches carried in `patch`, the field the
confirm is bound to, with `pair` marking it: nothing drawn changed). `_intent_words.html` gained Mercury's questions
with their controls (two-ended with no managed far end, alternatives, an OSPF network with no
area, a description with no text: buttons, a field and Continue, Cancel, each busy on itself,
"no AI call, $0"), the sentence as decided, one draft of both ends of a link side by side with
the ends' match said and Commit both devices' intent, the two-device commit's result, and the
ends' mismatch refused. The open quote, the typed placeholder and a change no operation makes
keep the notice for Mercury's own answer (`w.by == 'mercury'`), which has no buttons (board
F7-Q's closing note: a refusal that leaves no choice has no controls). **Compared by the
template and the pages the tests draw** (tests/test_ai_intent_change.py's question, answer,
two-device draft, mismatch and commit tests), **not by shots: the board and page shots at 1440,
1280 and 390 are owed** (tests/test_board_shots.py has no F7-Q walk yet). The rows "F7-Q …"
below; no other region's verdict changed.
Templates sha256 before: `e3215e27e5d968fc927fbb012dd9d835c4fcc8748c59f6285cb2f0d5d9e73fff`.

Compared again 2026-10-27 (C1933, the operator's decision: a two-device draft is refused only
for a mismatch it creates or changes). `_intent_words.html` draws, between the two-device
draft's notice and the sentence as decided, one warning per mismatch already in committed
intent that the draft leaves as it is: "The ends already differ:" with the mismatch and "this
change does not touch it", or "This change may fail:" when the draft changes the same link's
trunk, tunnel, OSPF or OSPFv3 settings (`intent_words.ends_judged`'s bearing rule). Board F7-Q
draws the refusal only (Q1b), which stays as built for a mismatch the draft creates or
changes. Compared by the template and the pages the tests draw (tests/test_ai_intent_change.py's
created mismatch refused on r2 and r2b, and an existing one said beside the offered draft on s1
and s2; tests/v2_context.py's walk on r3 and r4), not by shots, which stay owed with F7-Q's.
The row "F7-Q Q1: a mismatch already in committed intent" added and Q1b's built words
narrowed; no other region's verdict changed.
Templates sha256 before: `0dcda5f7a26ed1b010602152368694e12fa34f6e8a106a288dab247e09e9ac39`.

Compared again 2026-10-27 (C1909, the paired deploy; board F7-Q, version 168, Q1's footer:
"Then Deploy opens the plan for r3 and r4, both ticked: one preview, one confirm by hash. Verify
reads the link (adjacency up on both ends, or the trunk forwarding), and if either end fails,
both are rolled back, and the receipt says what each end achieved"). `_intent_words.html`: the
two-device draft's footer says that sentence, its verify words narrowed to what is read (the
link's line protocol on both ends, and the adjacency across it when the change touches OSPF or
OSPFv3: a trunk's forwarded VLANs are not read, no capture of `show interfaces trunk` existing to
build the parser on); the commit form carries the draft's link (`link`); and the two-device
commit's answer offers **Deploy both ends…** (its (i) opening the deploy page's paired-deploy
section), which opens Devices › Plan a deploy with both devices ticked and the link carried, in
place of "Deploy each device from its page; the paired deploy (C1909) is not built yet". Compared
by the template and the pages the tests draw (tests/test_ai_intent_change.py's two-device commit
and the paired plan it opens; tests/v2_context.py's walk on r3 and r4), not by shots, which stay
owed with F7-Q's. The rows "F7-Q Q1: the footer" and "F7-Q Q1: committed both" rewritten; no
other region's verdict changed.
Templates sha256 before: `0bbb08471c76ae886906208b8ceeb0cc6a51a3460a3c45920627664a849cdb95`.

Changed 2026-10-28 (C1845, the egress mask on typed text): `_intent_words.html` draws
`_ai.html`'s new `typed_masked` note under the Change it in words row, only when something of
the sentence was masked before sending ("1 value was masked before sending: a pre-shared key.
The model read a placeholder in its place, and the value never left Mercury: leave secrets out
of your words."), and the box and Why, in one line then hold the sentence as sent. No board
draws it: the row "Change it in words: the masked-words note" below. Measured: the row's
responses with nothing masked (a draft, a name the device lacks) rendered from the templates
before and after are the same byte for byte but for each run's own values (a commit's sha and
its time), so no shot changes; the note's state is drawn by tests/test_ai_intent_change.py's
`test_a_pasted_secret_is_masked_and_the_person_told`, not shot. The hash written again.
Templates sha256 before: `9e9d8c6dbf2e7e96045faa0dcfb1d16a92c96b9501270e370d397e3602458092`.

Compared again 2026-10-28 (C2061: the editor's check as you type runs the commit's VLAN check).
`_intent_check.html` draws one more row under Checks, only for an edit that adds a VLAN to what
is committed: **pass** with where the answer came from (the platform table, or the device's
recorded answer to `show vlan id 1`), or **fail** with the commit's refusal word for word
("Refused at commit: this edit adds VLAN 40, and …"); while it fails, the Commit it draws
again out of band is disabled and says it waits until the VLAN check passes, as Normalise's
waits on its proof, the server refusing the commit too. Shots: `tests/test_board_shots.py::
test_tab_intent` with two new states, `tab-intent-vlan` (VLAN 40 added to r2, a router neither
declared nor measured here: the failing row and the Commit waiting) and `tab-intent-unvlan` (it
taken out: no row, the Commit offered), at 1440, 1280 and 390 beside board H at 1440; every
other state shot again and drawn as before. The row "Checks: the VLAN check (C2061)" added; no
other region's verdict changed.
Templates sha256 before: `49de73acce97f8a6027da947c0bb2e626fc46ec798e1462d93d0cd7c277e5ae8`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Tabs | Overview, Intent (on), History, Monitoring, Logs, NetBox, Neighbours | the same, Intent on, and Ask the device after Neighbours (tab:ask, its own sign-off of 2026-10-08, after this board) | **same** |
| The read-only card (H's state 0) | "Committed intent", Edit and How does this work?; last changed by the commit; what the network's monitoring profile adds | the same, the document drawn under it as the tab signed off on 2026-09-30 draws it, "Read from the repository at HEAD"; the tab's (i) above the card as on every v2 tab. The lab commits no profile, so the profile's line is compared by the template (`iv.profile.applies`, the board's words) | **same** |
| Who may edit | Edit only for a person who may commit; a bootstrap-only device offers Seed intent from Actions | the same, each said in words under the card when Edit is not drawn | **same** |
| The editor's head | "Editing r3's intent", the file, opened at the commit with its subject as a link and its age, "Nothing is written until you commit"; the mode toggle, How does this work?, Discard the edit | the same words, How does this work? and Discard the edit ("host_vars/s1.yml, opened at fe30bbd (host_vars: W1 walk: …, 28 min ago)" in capture 24); the opened commit's subject in words, not a link; Commit to s1's intent keeps an (i) beside it (C522: until then the head had no worded link and the card only that (i)) | **deviation** (log: Tab intent: the editor's head, its link in words (C522)) |
| Document or Fields | a two-way toggle in the head | not drawn: Document mode alone is built | **later** C907 (H's Fields mode, board J, not built; after cutover) |
| Fields mode (board Fields) | the fields intent models per interface, Add a setting from the platform's catalog, raw lines with their round-trip check | not built | **later** C907 (H's Fields mode, board J, not built; after cutover) |
| The document | a line-numbered editor, the changed lines marked, "valid · checked as you typed" above it, the label, the note on errors and secrets | a text box with the label and the note, its lines numbered beside it (C901, 2026-12-31: a gutter scrolled with the box and numbered again as lines are typed); no marked lines (capture 25: finding Gi0/1's item meant scrolling a plain box); the validity is the check column's (the error, or the diffs and checks) | **deviation** (log: Tab intent: the document's lines are numbered; changed lines are not marked (C901)) |
| An error as you type (state 1) | the line and column as a chip in the title, the card red, the line marked in the editor, the message under it, the diffs kept dimmed, Commit disabled "waits on line 15, column 13" | the check column becomes the error: "Line 3, column 10:" with the parser's words, the line quoted with a caret under the column, "The commit waits until the document is valid"; Commit stays drawn, and a commit then is refused naming the line and column, the chip in the title and the card red | **deviation** (log: Tab intent: an error is drawn in the check column) |
| What your edit changes | the section and its − and + lines | the same, each line its own row (board Diffs): `interface GigabitEthernet0/1`, `- description spare port` (capture 25) | **same** |
| The two diffs equal (Diffs 1) | one diff, "the same", "A deploy would send exactly this change", the golden and its age, nothing else pending | the same words; not reached by the lab (its extraction's heartbeat applet is pending on r2), compared by the template and tests/test_intent_diffs.py's `test_equal_diffs_are_one_with_the_line_saying_so` | **same** |
| The two diffs differ (Diffs 2) | both: from this edit with its count; "not from this edit" with each pending line labelled from the golden history; where each came from; against the golden, merge-only, the total | the same layout and labels ("never on r2: not yet deployed", each with its section) | **same** |
| The counts in Diffs 2 | 1 from this edit, 2 not from it, "3 lines in all" | "From this edit: 1 line", "not from this edit 3 lines", "3 lines in all": the pending count counts the new applet's header line, which the total leaves out | **deviation** (log: Tab intent: the pending count counts a section's header (a defect, register C650 follow-up)) |
| A deletion a deploy keeps | "A deploy will not remove what this edit deletes" with the line, and a link to Actions › Remove lines (Mode B)… | the same notice and lines (capture 25); "Actions › Remove lines (Mode B)…" is words, not a link, and "Mode B" is said to a person (C901) | **deviation** (log: Tab intent: the Mode B removal is named, not linked (a defect, register C650 follow-up)) |
| Lines not compared | "1 line not compared", which on hover | "3 secret-bearing lines could not be compared", in words | **same** |
| Checks | six: parses and names r3; the schema; no secret and every character accepted; the template renders it, approved; at commit, the version opened; a verified person | three: the first three as one row; the template renders it ("not yet" with a deploy's blocking reasons); at commit (captures 24 and 25). Who commits is the footer's: Commit is drawn only for a person who may commit, else the footer says so | **deviation** (log: Tab intent: the checks) |
| Checks: the VLAN check (C2061) | not drawn: six checks, none about a VLAN database | for an edit adding a VLAN, one row: "pass" naming the VLANs and where the answer came from, or "fail" with "Refused at commit:" and the commit's own words (shot `tab-intent-vlan`: r2, unknown, "run `show vlan id 1` on r2 … or name its device type in NetBox"); the footer's Commit disabled, "It waits until the VLAN check passes: take the VLAN out, or declare or measure r2's VLAN database." (as board States draws Commit disabled while an error stands); no row for an edit adding none (`tab-intent-unvlan`) | **deviation** (log: Tab intent: the VLAN check drawn with the editor's checks, and the Commit waiting on it (C2061)) |
| Lines intent does not model | not drawn | the lines a template cannot render, each with a tick box, "Write the ticked lines into the document" into its `unmodeled_ack` block (C481) | **deviation** (log: Tab intent: lines intent does not model, ticked to acknowledge) |
| Footer | "Why, in one line", "Commits the document as you, with its reason. Nothing is sent to r3.", Commit to r3's intent | the same, the reason required, Commit busy on itself ("Committing…") | **same** |
| Committed (state 2): the result | "Committed to r3's intent · done" and How does this work? (board States); the commit as a link, "as operator@example.com (verified), just now"; "Nothing was sent", a Departs from intent chip; Edit again · See it in History; Plan a deploy of these 2 lines… with How does this work? | the same title and links, How does this work? in the head (C522), Plan a deploy… with its (i) alone (C503's rule: words once per card); the commit's sha in words; the person without "(verified)" or a time; "it now departs from intent until a deploy sends the lines beside" in words, or, when the device also holds lines intent no longer has, that a deploy keeps them until they are removed (Mode B); Plan a deploy… without a count (capture 26; shots `tab-intent-done`, `tab-intent-departs`) | **deviation** (log: Tab intent: the committed result's words) |
| Committed: what a deploy would send now | the program: the section and the line it sends | the lines a deploy sends, each its own row under its section's line, marked +, and "Against its golden, merge-only, 3 lines" (shot `tab-intent-done` at 1440, 1280 and 390: the heartbeat applet and Loopback0's description). Until C884 a unified diff of the golden against the render, whose deletions read as sent (capture 26) | **same** |
| Committed: what a deploy keeps (C884) | not drawn (the committed state draws a deploy to plan) | the lines only the device holds, which a merge-only deploy never removes, apart under "What a deploy keeps: only r2 holds these" with Remove lines (Mode B)… beside them, Plan a deploy… staying primary (shot `tab-intent-departs`: Loopback0's description deleted). When a deploy would send nothing, the card is headed "How s1 now departs from its intent", those lines its only rows, "A deploy sends nothing: it is merge-only", and Remove lines (Mode B)… is its primary action, opening the device page's deploy card at the removal: the operator's fix (tests/test_intent_committed_departs.py on s1's real capture; not shot, this lab always has lines to send) | **deviation** (log: Tab intent: what a deploy keeps, with Remove lines (Mode B)… (C884)) |
| Intent moved (state 3) | "not saved"; you opened, it is now (a link), by whom, when and its subject, "Nothing was written"; your edit kept and their change side by side; Open with your edit on it, or Open alone when both change one line | the same, the new commit in words (shot `tab-intent-moved`; both forms: tests/test_intent_editor_v2.py's `TestCommitting`); How does this work? in the head before Discard the edit, which the board does not draw there, the Open button keeping its (i) (C522) | **deviation** (log: Tab intent: intent moved's head carries How does this work? (C522)) |
| Phone | no phone board; the board's columns stack under 900 p| Normalise: the offer (H-N A) | a warning notice in the card, "This document is hand-formatted." and its words, Normalise the formatting… inside it; How does this work? in words in the card's head beside Edit | the same notice and words under the last commit's line, only for a document that does not round-trip, Normalise the formatting… inside it with its (i) beside it (the control's own link, C503's rule; the head keeps Edit's); for a viewer who may not commit, the notice says who may normalise it, with no button | **deviation** (log: Tab intent: Normalise's (i) beside its button (C1693)) |
| Normalise: the editor's head (H-N B) | "r6 · Intent · editing", opened at the commit, "Mercury's formatting loaded; nothing written" | "Editing r2's intent", the file, opened at its blob, "Mercury's formatting loaded; nothing written." in place of "Nothing is written until you commit" | **same** |
| Normalise: the document (H-N B) | the lines whose formatting changed highlighted, "Highlighted: lines whose formatting changed (41 of 333). The document's data is unchanged." | the plain text box (C901's deviation stands) with Mercury's formatting in it, and under it "Mercury's own formatting of the committed document: N of M lines changed formatting", the data's sameness left to the proof beside it | **deviation** (log: Tab intent: Normalise's changed lines counted, not highlighted (C1693)) |
| Normalise: the proof (H-N B) | "Formatting only: proved", five lines each with ✓: the parsed document equal; the render byte-identical (318 lines); the device diff empty against the committed golden; the masked lines compared by keyed hash, 3 of 3 identical, their kinds named, "No value is shown or kept"; the new text round-trips | "Formatting only: proved" with its badge, the five lines in the board's words each with a pass badge, the counts measured (the render's lines, N of N, the kinds from the masking's labels), and a line of counts under them; the editor's Checks and any unmodelled lines stay below it | **same** |
| Normalise: the reason and the commit (H-N B) | the Reason field and Commit the formatting only under the proof in the right column, "One commit on r6's intent, as you, with your reason…" | the editor's own footer: "Why, in one line" and the Commit, drawn again by the check as Commit the formatting only with the board's words, disabled until the proof passes | **deviation** (log: Tab intent: Normalise's reason and commit in the editor's footer (C1693)) |
| Normalise: stopped (H-N C) | "Stopped: this is not formatting only", the render's differing lines as a diff, a masked line named by its line and masked text, "Its value is not shown", every differing line listed, Commit disabled | "Stopped: this is not formatting only" with its badge, each failing line with a differs badge in its own words, the refusal's notice, every differing line under where it differs (the render, the device diff, the masked lines), a masked line by its number and masked text with "Its value is not shown. Committing this could change the device's credential.", Commit disabled | **same** |
| Normalise: refused at the server | not drawn (the board's button is disabled) | the commit refused by the server whatever the page showed: the editor again, its refusal naming each failing line, and the proof drawn as when stopped | **deviation** (log: Tab intent: Normalise refused by the server (C1693)) |
| Normalise: committed (H-N D) | "r6's intent: formatting normalised, commit … by … at …, '…'. The render is unchanged. Change it in words is available now."; History · the commit's diff | the editor's committed card (its commit, subject and person as for any edit) with a notice "r2's intent: formatting normalised, proved before it was written. The render is unchanged. Change it in words is available now."; Edit again · See it in History, no link to the commit's diff | **deviation** (log: Tab intent: Normalise's committed result (C1693)) |
| Every commit in Mercury's formatting | not drawn | the document's label says it is "opened as committed, byte for byte, and committed in Mercury's own formatting"; the Checks say "Committed in Mercury's own formatting" when the typed text is laid out otherwise; the committed card says the data was kept without its comments and layout | **deviation** (log: Tab intent: every commit in Mercury's own formatting, said (C1693)) |
| F7-Q Q1: one draft, both ends (notice) | "One draft, both ends of the link r3 GigabitEthernet4 ↔ r4 GigabitEthernet4 · the ends match: …", the model and cost | the same words, the link and the ends' facts as Mercury read them ("both trunks, VLANs 10, 20, 30, native VLAN 1"), the model and cost; the sentence as decided under it when a question came first | **same** |
| F7-Q Q1: the two ends side by side | each device, "intent at <sha>", its intent's YAML lines (- and +) | each device and "intent at <sha>", the changes in words and the configuration lines the change makes (the editor's rows), stacked under 900 px | **deviation** (log: F7-Q Q1: each end drawn as the editor's changes) |
| F7-Q Q1: the footer | Commit both devices' intent, Discard; "Then Deploy opens the plan for r3 and r4, both ticked …, both are rolled back" | Why, in one line; Commit both devices' intent (busy on itself, its (i)); Discard draft; "One commit, as you, with your reason. Then Deploy both ends opens the plan for s1 and s2, both ticked: one preview, one confirm by hash. Verify reads the link (its line protocol on both ends, and the adjacency across it when the change touches OSPF or OSPFv3), and if either end fails, both are rolled back, and the receipt says what each end achieved" (C1909) | **deviation** (log: F7-Q Q1: the footer says what the link's verify reads) |
| F7-Q Q1: Why, in one line | not drawn | the commit's one line, required, starting from the sentence, as on every draft | **deviation** (log: F7-Q Q1: Why, in one line before the two-device commit) |
| F7-Q Q1: committed both | not drawn (the board's note); its footer: "Then Deploy opens the plan for r3 and r4, both ticked" | "Committed to s1 and s2's intent: one commit, <sha>, as <person> (Source: ai-draft, with the AI call). Nothing was sent to either device. Deploy both ends opens the plan for s1 and s2, both ticked: one preview, one confirm by hash; verify then reads the link, and if either end fails, both are rolled back." and **Deploy both ends…** (primary, its (i) on the deploy page's paired-deploy section), opening Devices › Plan a deploy with both ticked and the link carried; nothing is started (C1909) | **deviation** (log: F7-Q Q1: committed both offers Deploy both ends…) |
| F7-Q Q1b: the ends do not match | "Not drafted: the two ends would not match." and the mismatch named, red | the same words and colour, each mismatch the draft creates or changes naming both ends' values (C1933) | **same** |
| F7-Q Q1: a mismatch already in committed intent | not drawn (the board draws the refusal only) | the draft offered, and beside it, under its notice, a warning per mismatch the draft leaves as it is: "The ends already differ: s1 GigabitEthernet0/3 allows VLANs 10, 20, 30 and s2 GigabitEthernet0/3 allows VLANs 10, 20, already in committed intent; this change does not touch it", or "This change may fail: …; this change touches the link's trunk settings and may fail because of it" when the draft changes that family | **deviation** (log: F7-Q Q1: a mismatch already in committed intent, said beside the draft) |
| F7-Q Q1c: a far end Mercury does not manage | "One question first (no AI call, $0): h1 is not a device Mercury manages, so only s1's end, GigabitEthernet1/0, can be drafted."; Draft s1's end only, Cancel | the same words and buttons, "from s1's own intent" in the head | **deviation** (log: F7-Q: the questions keep F7's "from <device>'s own intent") |
| F7-Q Q1c: an unknown far end | not drawn on version 168 (the version 167 sign-off decided a device picker when no read names the far end) | each device of the network a button beside Draft s1's end only | **deviation** (log: F7-Q Q1c: a device picker when the far end is unknown) |
| F7-Q Q2 and Q3: alternatives | the facts and Which one?; a button per VLAN that can be added (one when only one can), the interfaces with their description and state, and Both | the same buttons; the facts in Mercury's words; Cancel beside them | **deviation** (log: F7-Q Q2 to Q5: the questions' words, and Cancel on each) |
| F7-Q Q4: an OSPF network with no area | Area 0 as a button, "Another area" field checked before Continue is enabled | a button per area the device's OSPF holds, the field and Continue; the field's pattern refuses Continue with no valid area, the server checking again | **deviation** (log: F7-Q Q4: the area checked on Continue) |
| F7-Q Q5: a description with no text | the question with the current description, a text box, Continue, "The text typed here is the value: it reaches the model as a placeholder" | the same, the text quoted into the decided sentence and held as a placeholder | **same** |
| F7-Q: after any answer | "the sentence the draft uses is shown as decided", then the draft as board F7 draws it; Cancel leaves nothing drafted | "Your words, as decided: <q>…</q>" over the draft (or the next question), the box holding that sentence | **same** |
| Change it in words: the masked-words note (C1845) | not drawn (no board draws what was masked of the sentence) | under the row, only when something was masked before sending: "1 value was masked before sending: a pre-shared key. The model read a placeholder in its place, and the value never left Mercury: leave secrets out of your words.", each kind (and line, for text of more than one line) in words, never the value; the box and Why, in one line holding the sentence as sent | **deviation** (log: C1845: the masked-words note under a typed AI row) |
| Interfaces (board interface-actions A) | "Interfaces", the count sentence ("4 interfaces in edge1's committed intent, 1 shut.", "Each change here is a plan: …"), the list open up to 12; per row the name, description (or "none"), the state as intent declares it (shut, no shutdown, not set), the mode with the access VLAN, IPv4 above IPv6, and Edit description…, Shut or No shut, Access VLAN… on an access port, each with its (i) | the same words and controls, the (i) opening the plan page's "An interface's common changes, with no AI"; each control busy on itself ("Opening…", "Previewing…") as the board's note says | **same** |
| Interfaces: a row whose state is "not set" (board interface-actions A, Loopback0 and GigabitEthernet4) | Edit description… and Shut | Edit description…, Shut and No shut, each one's hover saying what it sets ("Sets shutdown in intent and clears no shutdown", "Sets no shutdown in intent and clears shutdown") and that intent declares neither now | **deviation** (log: Interface actions: both Shut and No shut where intent declares neither) |
| An action's form under its row (A, C) | the field filled from intent, Preview the plan with its (i); a refusal above the field again, "No plan built: …" | the same; a value longer than any action takes is refused there by its length and the limit, never cut | **same** |
| The plan under the row (B) | the plan engine's own card: the title on the network, the two steps, the hash line, What its hash binds, the reason, Approve the plan named for the work | the plan card itself (`_plan_card.html`, compared in plan.md), its id the row's, inside the form's own element, which holds the card's redraw on intent's announcement (`data-holds-live`) as the board's note says | **same** |

Compared again 2026-11-24 (C2820's survey, item 9): in `_intent_edit.html` and
`_intent_check.html`, an edit's effect reads "so it now differs from its intent", the block's
heading "How <device> now differs from its intent", and the merge-only notice "differs from
its intent by them", in place of "departs from"; the same elements, positions and rows. Words
only: no region changed, no deviation. Compared by the templates' diff, not by new shots.
Templates sha256 before: `b047978dfd3784fbb79b49c26175b61b0b9788d9b792457c2c4f833cdbf49673`.

Compared again 2026-12-07 (C2842): `_intent_check.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `6548150d9cd71ed5467a65ebbff5413cc7bd1372703333cc9eef2f7c26a00bc0`.
Compared again 2026-12-31 (C1428 and C1064; board intent-jump, docs/boards/intent-jump.html, self-signed): tests/test_board_shots.py `test_tab_intent`'s `tab-intent-jump` shot at 1280 and 390 beside the board. Jump to and Find above the text, on one row at 1280 and wrapped at 390: **match**. An interface chosen puts its item's first line at the top of the text, selected, the gutter in step: **match**, once C4729 was fixed: the shot found the gutter (every line's number) stretching the text box to the whole document, so nothing scrolled and the chosen line was not brought into view; the gutter is now out of the flow and the box keeps its 40 rows. The line sits a few pixels below the box's top edge (its padding), where the board draws it at the edge: **deviation**, logged in STANDING_APPROVAL_LOG ("Board intent-jump"). The walk's "moved" state (intent moved under an open edit) did not draw in this run, a stale premise registered as C4730, not a change of these templates. Templates sha256 before: `ca8164cd4385747a3606d627fed61dbae78d6e71085a9f4d9e36d6282ed43d1b`.
