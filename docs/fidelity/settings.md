# Fidelity: Settings, a network's page

A network's Settings page as built (`/v2/settings/network/<name>`: the scope bar, the mode's
banner, the Integrations and Network tabs with a card per group, the Inventory source and
Delete cards, the New network card from the scope bar, the deleted network's page) and the top
bar's network picker that the walks used beside it, compared region by region with their
boards (C650's step), after the operator's walks W2 (2026-10-16, steps 30 to 40: Default's
Save from two tabs, the throwaway network W2 walk created, its inventory source changed and put
back, the picker, the delete) and W3 (2026-10-17, steps 5, 8, 9, 14, 15 and 38 to 43: W2 walk's
deleted page, W3 walk created, its source previewed, a tab drawn before the delete, two
deletes). No shot test exists for this page (tests/test_board_shots.py has none), so the page
as built is the operator's captures: W2's 23 (the stale tab refused), 24 (Default's Network tab
after the undo), 26 and 27 (the Inventory source on NetBox and back), 38 and 39 (W2 walk's page
with the picker open; drawn before C1029 made a deleted network's page); W3's 01 and 02 (the
deleted page at desktop and phone width), 12 to 14 (the source's preview and the card), 41
(the delete's result), 43 and 47 (the deleted page) and 44 (a stale tab's preview refused).
Installation (`settings_installation.html`) is its own page and its own record.

Boards: on "NMAS v2 mockups", page "P.8 Settings per network" (A to E approved 2026-10-05, F to J
redrawn and approved the same day): `SettingsNetwork.dc.html` (A to E: a network's
integrations, one card per group with its origin; B and C, a group's switch previewed; D,
Default's view), `SettingsGlobal.dc.html` (H, the scope bar; F, Installation, not this page;
G, Default counting who inherits, with the warning on a Default change),
`SettingsInherit.dc.html` (I, a network's creation and its standalone page; J, the switch
previewed) and `NetworkPicker.dc.html` (N, the picker, approved 2026-10-05). The 2026-10-10
lines "Board I's create form and a delete card" and "Board: a network's Inventory source card",
and the 2026-10-17 line "Board: a deleted network's Settings page" (board
`SettingsNetworkDeleted`, not in the local copy of the canvas this record was read beside, so
compared with the line's words), drawn under the Phase 7 mode.
Shots: the operator's captures above; the boards `SettingsNetwork`, `SettingsGlobal`,
`SettingsInherit` and `NetworkPicker` at 1440, rendered in the same headless Firefox (no shot
test to run them).
Compared 2026-10-17. Not reached by either walk, so not compared here: a group's switch
preview (`_settings_switch.html`, boards B, C and J2; neither walk pressed Its own or Not
applicable) and the mode's switch (J1's Make <network> standalone…, drawn but not pressed).
Compared again 2026-10-18 for C1160, by reading `_network_source.html`'s change against the
regions below and the card as tests/test_network_source_v2.py draws it (`TestWhatNetBoxLeftOut`,
a NetBox network on the shared fake), not from new shots: on a NetBox network at rest, the
status line now also counts the devices loaded with a warning and those no longer in NetBox
("2 devices, 2 skipped, 1 with a warning, 1 no longer in NetBox, read just now."), and under it,
each collapsed with its count, one group per field that skipped devices (its words and where it
is put right, then each device with the inventory's own reason), one per field that warned, and
one for the devices NetBox stopped returning (what refuses them and what stays on this host,
then each device, its address and since when). The stale badge now also reads the status's own stale flag. Today's
banner drew these lists; the 2026-10-10 source line drew none of them, so they are a new
region, a deviation (below). A network on its own list, the change's preview and its result do
not move, so every other verdict stands.

**Compared again 2026-10-27 (PHASE8_PLAN 17.1 S11):** `settings.html` now draws the network's
SDN controllers card (board SdnSettings, `_sdn_settings.html`) at the foot of the Integrations
tab, below the group cards, spanning the tab. The card is compared region by region in its own
record, docs/fidelity/sdn-settings.md, from tests/test_board_shots.py's `test_sdn`
(`sdn-settings-page-1440`); nothing else on the page moved, so every other verdict stands.

**Compared again 2026-11-03 (board H, part H9):** `settings.html` draws a third tab,
**Self-healing**, from its own template (`_heal.html`, compared region by region in its own
record, docs/fidelity/heal-policy.md, from tests/test_board_shots.py's `test_heal_tab`), in
place of the group cards on that tab, and on that tab only its subtitle adds "Self-healing is
each network's own: no network inherits it." (board H's own words). The Integrations and
Network tabs render as before; every other verdict stands.
Templates sha256 before: `522b41d09272a03d10ad7508be0fc483670041accb734ea6932379a46fa1f8de`.

**Compared again 2026-11-07 (board H, artboard N; H28):** the Network tab draws What AI may
send (`_ai_classes.html`) under the Inventory source card, spanning the tab; nothing else on the
page moved, so every other verdict stands. The card is compared with artboard N's right half
(docs/boards/heal-to-intent.html, approved by the operator 2026-11-03) from
tests/test_board_shots.py's `test_read_account_and_ai_classes` (`ai-classes` at rest, device
state off, and `ai-classes-on`, Turn on… pressed and a reason typed, at 1440, 1280 and 390), in
the regions whose names begin "N:" below.
Templates sha256 before: `e34da497422812f0ca947625e27ca014c8854d50b6f5d91d3194f61b2376feb3`.

**Compared again 2026-11-08 ~19:0x UTC (board code-repository, the operator's decision 8):**
the Network tab draws the Code repository card (`_code_repo.html`) after the Inventory source
card and before What AI may send, spanning the tab; nothing else on the page moved, so every
other verdict stands. The card is compared with docs/boards/code-repository.html (drawn and
counted as signed off under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md "D8-R 1") **by
reading the template against each artboard, with no new shot**: tests/test_board_shots.py has
no case for this card yet (C2858). Its states and answers are held by tests/test_code_repo_v2.py,
which draws each one. The regions whose names begin "CR:" below.
Templates sha256 before: `dca3439cdb4bf79093497aaa028d58e7dd61697a5047a93aad111545a5908549`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| CR: the card's place | A: after the network's source card, before What AI may send, spanning the tab | the same | **same** |
| CR: the head | A: Code repository with its (i), a chip (fetched, none set, not fetched, fetch again) | the same chips, and can't be read for a setting or record that can't be read; How does this work? at the head's right | **same** |
| CR: what it is | A: one muted line, each network's own, none inherited from Default | the same words | **same** |
| CR: the fields and Save | A: Location and Branch with their hints, Save with its (i) | the same; Save busy on itself ("Saving…") | **same** |
| CR: the last fetch and what it registered | A: Last fetch (commit, branch, when, who), Registered (versions of apps, Drafts until published, Open SDN › Apps), Not registered (each folder and why) | the same three lines; Registered counts the versions and apps without naming each | **same** |
| CR: Fetch now | A: the primary Fetch now with its (i) and what it does; the bound in a note | the same, the bound said in the words beside it | **deviation** (log: D8-R 3) |
| CR: nothing set | B: the notice, empty fields with their placeholders, Fetch now disabled with its reason on hover | the same | **same** |
| CR: not fetched | B: chip not fetched, Last fetch none yet, Fetch now | the same | **same** |
| CR: Fetch now's answers | C: fetched (what registered or moved), nothing new, failed (the copy keeps its commit), the setting changed since the fetch | the same four, each at the card's top, the failed one also kept in Last fetch with the last good one | **same** |
| CR: Save's refusals | D: each refusal in red naming the rule or both values, what was typed kept | the same | **same** |
| CR: Saved | D: Saved in green, saying to press Fetch now | the same words, drawn muted | **deviation** (log: D8-R 4) |
| CR: phone width | F: fields stacked, Save and Fetch now below | each name over its field, Save under each form, Fetch now below them (C2858's shot `code-repo-page-390`, after C4691) | **same** |
Templates compared: templates/v2/settings.html, templates/v2/_settings_menu.html, templates/v2/_settings_pick.html, templates/v2/_settings_mode.html, templates/v2/_settings_card.html, templates/v2/_settings_refused.html, templates/v2/_network_source.html, templates/v2/_network_create.html, templates/v2/_network_delete.html, templates/v2/_network_picker.html, templates/v2/_network_picker_items.html, templates/v2/_ai_classes.html, templates/v2/_code_repo.html, templates/v2/_settings_switch.html
Compared again 2026-11-24 (the week plan's Stage 5, every setting's description): `_settings_card.html` draws one line under each field and each fact, what the setting does in plain words, from `settings_schema.DESCRIPTIONS` through `_macros.setting_desc` (`.set-desc`, the secondary ink); `_ai_classes.html` draws the line of each setting a class row stands for (Topology, Device state) under its What; `_code_repo.html` draws it under Location, Branch and Who may publish. Nothing else moves and no region's verdict changed. Boards A, D, I and the code repository's draw no such line: a deviation, logged once (docs/STANDING_APPROVAL_LOG.md, "Settings: every setting's description"). Compared by the templates' diff and tests/test_settings_descriptions.py's render of every Settings screen, not by new shots. Templates sha256 before: `a7d6a3cfefea0cd4e622695dbd7508c565ad6e1a205e030f75ad24afe69afa36`.
Compared again 2026-11-24 (C2820's survey, item 25, the human-readable pass): `_settings_card.html`'s two save notices ("Saved: 1 field (…)" and "<card> saved by … : 1 field (…)") name each field as the card labels it, "URL", where they named its key, `grafana_url`, the keys on hover (the `setting_label` filter, `settings_page.field_label`, the label every field already carries); `_settings_switch.html`'s preview names each row's setting the same way. No element moves and no region's verdict changed; compared by the templates' diff, not by new shots (the boards are not on this machine). Logged once (docs/STANDING_APPROVAL_LOG.md, "C2820 item 25: Settings' save notices name fields, not keys"). Templates sha256 before: `21b46d7e95c9b7fd8e1de218adaaaf868464b899799da8c8b51d4786fee96e50`.
Compared again 2026-11-25 (Stage 5 step 2, the operator's GUI pick of 2026-11-25: C, "Document"): `settings.html` draws the page as C's document (design/proposals/C-document/settings.html is the board it is compared with now): the title with the network's mode beside it, one sentence counting the tab's groups as their cards say (`settings_page.sentence`), each card a section with a hairline above it and no box, and On this tab beside them (`settings_page.outline`); the Self-healing tab at the page's width. Shot in Firefox at 1366 (Branch's Network tab, its Self-healing tab) and 1000 (Remote's Integrations tab) and read region by region against C: the head, the sentence and the outline as C draws them; the scope bar, the mode banner and the tabs kept where C draws a search and a network picker; each group still its card's form where C draws a row with a toggle, and no save bar: deviations, logged once (docs/STANDING_APPROVAL_LOG.md, "Stage 5 step 2, Settings as one document (C), slice 1"). In `_settings_card.html`, a group set nowhere that runs on its built-in values draws its chip as "built-in values", neutral (C4264), and a standalone network's such group draws its values with "built-in default: <network> is standalone and sets none" where it said "nothing of it is read" (C4265); every other region of the cards above is unchanged. Templates sha256 before:
`7517b95b2c019bd1e57d58e439de56cbc12ce71f0c5e1e560a5c6b4e0100c155`.
Compared again 2026-11-25 (Stage 5 step 2, slice 2, C's search): `settings.html` draws Find a setting under the page's sentence and above the scope bar (`_settings_find_box.html`), as C draws its filter under its summary; what it matches comes under it (`_settings_find.html`): a count by where each is set, then each setting a link to its section on whichever page and tab it is set in, with what it does. Shot in Firefox at 1366 (Branch's Integrations tab, "retention" typed: 5 matches across two tabs) and read against C: the box and the count line as C draws them; C folds the sections that do not match in place and lists nothing, where this lists the matches across every page and tab (a setting is often on another tab than the one shown): a deviation, logged once (docs/STANDING_APPROVAL_LOG.md, "Stage 5 step 2, slice 2: Find a setting"). Nothing else moves. Templates sha256 before:
`13f3a2bc6f202b208520d2032eda5104a7c73b971579ba733b7e30bd03f8fbb3`.
Compared again 2026-11-25 (Stage 5 step 2, slice 4; C's toggles): `_settings_card.html` draws an on/off setting as On and Off side by side (two radios as one segmented control, the chosen side drawn from its radio), where it drew a select of "on" and "off"; it sends the same values. Shot in Firefox at 1280 (Default's Network tab, AI: the topology class) and read against C's settings rows: the toggle as C draws one, as words where C draws a switch: a deviation, logged once (docs/STANDING_APPROVAL_LOG.md, "Stage 5 step 2, slice 4"). Templates sha256 before:
`a40e645b57b519bd42d5be43ddea0e3a1f890facaf093de04ec39a0d8fea63f4`.
Compared again 2026-11-26 (Stage 5 step 6): a reason drawn right after a bold sentence's full stop starts with a capital (the `capital` filter, `words.capital`: a plain first word only, a file name or key left as it is), where it started lowercase ("... have not been read yet. its reader has not run yet"). No region moves; every verdict is unchanged. Templates sha256 before:
`82dec3be200b0c71ad2ffcfcf07e2b85f5d8e6976aa1ff0d2b42a90d6ae6867e`.
Compared again 2026-11-27 (Stage 5 step 6, the survey's Settings line, "One statement (deleted, or never existed), not both"): a network that was never one and was not deleted is said so in the subtitle ("is not a network"), the notice and the strip ("not a network") alike, where the subtitle and the strip said "no longer" and "deleted"; a deleted network's page is unchanged. Templates sha256 before:
`877e9ac07be363d599c2ff210e6a32b63a5147f3025cab83151a7cc644bae5d6`.
Compared again 2026-12-01 (C4431): in `_ai_classes.html` the Configuration row is a person class like Device state: off by default, Turn on… opening the same reason form (its label and button naming the class opened), Turn off once on, who turned it on under the chip; the callout names both classes. Compared by the template diff, not a new shot; the Configuration row below moves to a deviation (log: C4431: the Configuration class is turned on as Device state is). Templates sha256 before:
`581d810e863b3cf8e42a7e6d1a84d5369cfdc5b14f1e3e8f29625a65ae01f6ad`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `65fba2b62334c74e422765e705ee1b7c647e742385bac7ac82f7ec6c77096af7`.
Compared again 2026-12-03 (C4452 step 4 part 2, the fork `ux/redesign` only): the inherit-or-standalone switch's Checks part is drawn as Details (`op_details_rows`), folded to the checks' count while every check passes and open while one fails; its rows and the confirm are unchanged. A deviation logged (docs/STANDING_APPROVAL_LOG.md, "The fork's Details, step 4 part 2"). Compared by the templates' diff, not by new shots. Templates sha256 before: `61de35eff25aada30c2b3b925ce4e240a32a79454175d5090839f2aaa4ae8a33`.
Compared again 2026-12-04 (C4452 step 9c, the fork `ux/redesign` only): the network's Self-healing panel leaves this page for Incidents › Self-healing's Guards tab (board self-healing, its own record docs/fidelity/self-healing.md); `settings.html` no longer draws it, nor the wide page it asked for, and this page's Self-healing tab opens Guards there. The tab stays in the tab row, so every link to it lands. Every other region is unchanged; the Self-healing tab's regions are that record's now, a deviation logged (docs/STANDING_APPROVAL_LOG.md, "Board self-healing: Incidents › Self-healing, one control panel"). Compared by the templates' diff and tests/test_self_healing_v2.py, not by new shots. Templates sha256 before: `2e00086e25f6a4a97f9126c330dfdc18fb336cb6493d3ae4e332dfad085528a5`.
Compared again 2026-12-04 (C4452 step 11a, the fork `ux/redesign` only): the scope bar and the tab row leave the page for Settings' side menu (board settings-menu, its own record docs/fidelity/settings-menu.md): "This network" with the network's name, Change (board H's picker, `_settings_pick.html`, the scope bar's, unchanged but for New network… opening in the page's body) and each of its pages; "Mercury" with the installation's. The page's title names the network and the page shown ("Default · Integrations"). Every region below that places the scope bar or the tabs above the page reads in the menu beside it: a deviation logged with board settings-menu's row (docs/STANDING_APPROVAL_LOG.md, "Board settings-menu: Settings, one side menu"). No card, field or control moves. Compared by the shots of board settings-menu's record. Templates sha256 before: `13cec241618153b1c9de32dd77ea1230350b80c54c61594ee4206a5c4966db7c`.
Compared again 2026-12-05 (C4452 step 11b, the fork `ux/redesign` only): on the Integrations tab each card is one line, where its values come from, whether it works and one button, its switch and fields opening under the line (`_settings_card.html`; board settings-integrations, its own record docs/fidelity/settings-integrations.md). The Network tab's cards are unchanged. Every region below that draws an Integrations card's choice or fields reads under its line once opened: a deviation logged with board settings-integrations' row (docs/STANDING_APPROVAL_LOG.md, "Board settings-integrations"). Compared by that record's shots. Templates sha256 before: `c7eaa05b623c41ee3f0a72a1a9772393dd636a499b7168079d439b1a01d294c6`.
Compared again 2026-12-05 (C4452 step 11c, the fork `ux/redesign` only): a network's card no longer draws the three-way choice under its heading; a value it takes from Default says "from Default" with Override beside it, which opens the switch to its own at that value, and the group's other choices are links at the card's foot (board settings-inherited, its own record docs/fidelity/settings-inherited.md). A switch preview's own fields stand each under its label, the width of the part's column. Every region below that draws a card's choice reads as those links: a deviation logged with board settings-inherited's row (docs/STANDING_APPROVAL_LOG.md, "Board settings-inherited"). Compared by that record's shots. Templates sha256 before: `37309f5eb80d15e93e7b6e378721b6920b4bac600d457550d1e46223b0971538`.
Compared again 2026-12-05 (C4457): the notice for a network that is not one (deleted, or never one) draws its sentence through the shared macro `network_gone` (templates/v2/_macros.html), which holds the same words, so the Map draws the same case in the same words. The page renders the same; compared by the template's diff and the deleted-network tests, not by new shots. Templates sha256 before: `33873e46acc565247eb437ed68747dd0c9e6c9e5afb6504b43e0668bc5301e28`.
Compared again 2026-12-08 (C2438): `_network_delete.html`'s preview sentence "No device is contacted, and NetBox is not touched" adds, when the network's devices carry NetBox journal entries Mercury wrote, that they stay in NetBox as each device's record and Mercury stops tracking them ("the 3 journal entries Mercury wrote on its devices stay in NetBox …"). Words only, inside the preview's existing paragraph; no region moves, and every verdict is unchanged. Compared by the template's diff, not a new shot. Templates sha256 before: `7b2208a293efb0b44d4c5b836f1a8046b1b64236299d3a89d5ed0ccc61c5ca75`.
Compared again 2026-12-14 (C2324): in `_settings_card.html` a value a network never takes from Default (the fleet dashboard, `settings_scope.OWN_ONLY_KEYS`) says where its "from Default" would be "not set here, and never taken from Default (Default's names Default's devices): Override sets <network>'s own", and an inherited card holding one says "Every value here but the one never Default's is Default's." Words only, in the field's existing origin span and the card's existing foot sentence; no region moves, and every verdict is unchanged. Compared by the template's diff and tests/test_settings_inherited_values.py, not a new shot. Templates sha256 before: `c60dee6eafed5b3c964a2e340591dc7a3493bd17ae65c6b7306ea8fd8301b0ea`.
Compared again 2026-12-20 ((C3768, the same day): each card ends with one quiet line, who last changed its settings and when, each setting's own under it when opened, deviation (log: C3768: a settings card says who last changed it); every other verdict stands)
Compared again 2026-12-20 (Compared again 2026-12-20 (C1879, a network's logins move with its inventory's source): `_network_source.html`'s preview gains one sentence (how the devices would sign in, with counts) and up to four collapsed groups under it, the region "A move's logins" above; the card at rest, its form and its buttons are unchanged and no other region's verdict changed; compared by the template's diff and the card as tests/test_login_carry.py draws it, not by new shots (the board's line draws no such text). Logged once (docs/STANDING_APPROVAL_LOG.md, "Settings: a move's logins in its preview (C1879)").)
Compared again 2026-12-24 (C2570): the network picker's note says what a choice does where it is drawn: "Your choice is yours alone: it changes no one else's pages." for a verified person, as board N has it; where no one is verified (the laptop kit), "No one here is a verified person, so your choice makes this installation's current network, the one a page opens on when its address names none.", as the choice does there (C2559). Words only, the same note, no deviation. Compared by the template's diff and tests/test_network_picker.py, not by new shots. Templates sha256 before: `8592726aa6ee3429d64ba883cd9566799f645f6a504b35ce142cb2c460073e0b`.
Compared again 2026-12-24 (C1015): `_settings_refused.html`'s "Read <network>'s settings again", drawn in place of a refused card, opens the tab that card is on (`?tab=network` or `?tab=integrations`, `settings_page.tab_of`), where it opened the page's first tab, Integrations; the same button, words and place, no deviation. Compared by the template's diff and tests/test_stale_settings_form.py, not by new shots. Templates sha256 before: `f12489256453aa3a8f1dec36d61c3a7239393bb8800c6c3c3233da88bac2613a`.
Compared again 2026-12-24 (C2219): each row of the network picker carries a hover title, "Network: <name>, opening the same kind of page for it", so the row has words of its own beside its data (the network's name) and the manual's **Network** names it. Nothing drawn moves. Compared by the templates' diff, not by new shots. Templates sha256 before: `1187f2d4cd6f23ec5cb0502a5eb12511ba4ed57e742b73c4ab0c6c5e51881e23`.
Compared again 2026-12-24 (C938, words only): a Save that changes nothing says "Nothing changed: each field was as this card drew it, or already held what you typed.", where it said "every field already held what was sent", which was untrue for a field another person moved after the card was drawn: the card sends what it drew (`loaded`, CONCURRENCY_AUDIT R17), so that field is neither saved nor "already held". The same sentence in `_settings_card.html`, `_install_card.html`, `_notify_relay.html` and `_records_db_card.html`; nothing drawn moves and every verdict stands. Compared by the templates' diff and tests/test_stale_settings_form.py, not by new shots. Templates sha256 before: `430d530bd9b9cfa3e19079380bd2f5d30ea587499cbee3b1e8fa50aad99e4bcb`.
Compared again 2026-12-24 (C4661): settings-integrations.md and settings-inherited.md, the records of boards settings-integrations and settings-inherited (C4452 steps 11b and 11c), sat outside the fidelity check, so they are folded in here as their own sections below, their regions and verdicts unchanged, and `_settings_switch.html` (Override's preview, board settings-inherited B) joins the templates compared; `settings.html` and `_settings_card.html` were already here. Read against the templates as they are: the regions those two records drew are as written (the C4398 and C938 lines they carried changed no drawn region). Compared by the templates' diff, not by new shots. Templates sha256 before: `422f89367895a3c4f69342964910c7a65f362829e3118d4df465857bb161b2c5`.
Compared again 2026-12-25 (C1055): the Inventory source card's NetBox fields (the four filters, Credentials from, Read NetBox every) are drawn only while NetBox is the chosen source, by CSS on the select's checked option, and a network on its own list whose NetBox filter is stored says it is kept, unread, naming it (one small line under the device count). The board drew the NetBox source; its regions are unchanged while NetBox is chosen, so every verdict stands, the deviation logged in docs/STANDING_APPROVAL_LOG.md. Compared by the template's diff and tests/test_network_source_v2.py, not by new shots. Templates sha256 before: `2331bdc4fe8ea9e0c38fba503d259341674b3adfd748b7f2d39c8155a561f87f`.
Compared again 2026-12-25 (C1048): a card's Save refused for a value (another person moved it since, or it is not one the setting takes) draws the card again, its title, the refusal as a danger notice where the saved notice goes, and each typed value kept (never a secret), where the bare "Not saved" card replaced it; a form that never said what it drew is still refused in the bare card (C1015). The card's regions do not move; every verdict stands. Compared by the template's diff and tests/test_stale_settings_form.py, not by new shots. Templates sha256 before: `aa3500ff2908f9a19e602467f1d42b9cfb82898cae6ec0bc9788e4e652c4979b`.
Compared again 2026-12-25 (C1233): `_network_delete.html`'s refusal for the NetBox objects Mercury created for the network gains one link under its notice, "Open Source of truth › NetBox", to that network's NetBox page, where Remove from NetBox… and Stop tracking instead… are; the notice's words are unchanged, and a delete refused for another reason, or not refused, draws no link. Deviation (log: C1233: the delete card links to where its NetBox objects are removed); every other verdict stands. Compared by the template's diff and tests/test_list_delete_never_touches_netbox.py, not by new shots. Templates sha256 before: `f4f0412e64c078625878c8a1fd77a432723a0cef56053034ab60a940b2ae6f25`.
Compared again 2026-12-25 (C1282): the Inventory source card on a NetBox network with any skipped, warned or gone device draws a Find box above those groups ("Find a device by name or address"); a find narrows them on the server, says the subset ("Showing 1 of 4 skipped, warned or gone devices, those matching …", each kept group's summary "1 of 1 skipped …"), opens each group it keeps, drops one with no match, and offers "Show them all". The What NetBox left out region keeps its verdict, a deviation, its Find a further logged one (log: Settings › the Inventory source card's Find: C1282); every other verdict stands. Compared by the template's diff and tests/test_network_source_v2.py's `TestTheFindNarrowsWhatIsLeftOut`, not by new shots. Templates sha256 before: `0bfadb386723235c76831e3323218e8d85c758d4e6a7fb5b283977d5f78e21f7`.
Compared again 2026-12-25 (C1860): a switch to not applicable draws its confirm with the reason box, the reason's check drawn "at confirm" (it is judged when sent, apply planning again with it), where it was drawn failed with no confirm; with nothing to confirm (another check fails, or the viewer may not confirm) no reason box is drawn, so Enter in a lone field cannot post a switch the card does not offer. Deviation (log: C1860: the not applicable switch's reason comes with its confirm); every other verdict stands. Compared by the template's diff and tests/test_settings_v2.py's `test_c1860_the_reason_box_comes_with_its_confirm_and_never_alone`, not by new shots. Templates sha256 before: `f0222451aa48666d9489cdfe9c36a1573ce2837d52cc69673223a9b39e6cf709`.
Compared again 2026-12-25 (C1049): a network's settings card's form carries one more hidden field, `drawn_origins` (where each drawn value came from: set here, Default's, or unset), so a Save refused because another person moved a field says one unset when the card was opened as "unset ('…' by default)", never as a value a person set; nothing drawn moves, and the refusal's place and words are otherwise as before. Every verdict stands. Compared by the template's diff and tests/test_stale_settings_form.py's `test_c1049_…`, not by new shots. Templates sha256 before: `29e1e96e4e7e4c2a76ead084c1267eef0460798e83235a931999417c95320bf5`.
Compared again 2026-12-26 (C1052): Verify settle windows' field, on its card (Default's or a network's own) and on a switch's preview to its own, is a table where its JSON box was: a row per check verify waits on (OSPF, RIP, BGP, EIGRP, IS-IS, interfaces, an untouched interface down, routes), a column each for the first wait, the longest wait and the read interval, each cell a whole-seconds box with the built-in drawn faintly in it when the cell is not set, and one line under it saying so (`_setting_table.html`, drawn by `_settings_card.html` and `_settings_switch.html`; `.set-table` in nmas-v2.css). The field's label, its description, its origin line and the card's Save and notices keep their places; the board drew the JSON box, so the deviation is logged (docs/STANDING_APPROVAL_LOG.md). Every other verdict stands. Compared by the templates' diff and tests/test_settings_v2.py's `TestTheSettleWindowsTable`, not by new shots. Templates sha256 before: `998821b18d3eb8ec971941914ada6cb274dd8b16ce7e83ef39ecb3ffa0e08e39`.
Shot 2026-12-29 (C2858, the Code repository card): tests/test_board_shots.py `test_code_repository` shoots `code-repo` (Default, none set) at 1440, 1280 and 390 beside board code-repository, and `code-repo-fetched` (a location set and Fetch now pressed through the routes: one app registered) at 1440 and 390; compared with the CR regions above. **Nothing set (B):** the notice, the empty fields with their placeholders, Fetch now disabled with its reason: same, once C4691 was fixed. Before it the shot showed each field as one cell of the form's two columns (Location 170 px wide, Branch beside it, Who may publish's choice cut): fixed in this change, the fields under one another, each name in the label column as B draws them. **Set and fetched (A):** the fields, Save, Last fetch, Registered with Open SDN › Apps, Fetch now primary: same; Last fetch drew "its default branch" in code type, fixed in this change (C4692). **Phone width (F):** same (the row above). Who may publish (the publish policy, added after the board) stands under the fields with its own Save, as its record says. The card is a section with a hairline above and no box, as every Settings card since Stage 5 step 2 (logged).
Compared again 2026-12-29 (C4692): `_code_repo.html`'s Last fetch draws a branch's name in code type and "its default branch" in the sentence's type; nothing else moves. Compared by the `code-repo-fetched` shot and tests/test_code_repo_v2.py. Templates sha256 before: `df3aa269b535c2df60f35cea0ccebc65d676ab1e21996df92b4b9fbc4c5e6cac`.
Compared again 2026-12-29 (C4693): `_ai_classes.html`'s What AI may send stacks at phone width, each cell under its label (What, State) as every stacked table does, where its What column had crushed to a few letters a line; at desktop width nothing moves. Compared by tests/test_v2_layout_in_a_browser.py `TestWhatAIMaySendStacksOnAPhone` at 390 and the template's diff (a class and two labels). Templates sha256 before: `2ae4c1c68f172469334e77f2bf7aa280848975c5a29d8b43d7335a0ac9ac36e8`.
Templates sha256: `57618fc5587cabcac11e99b65bd5837bd1921ea10fefe3f30c3c151c944132b1`

**Compared again 2026-11-13 (C3290's last gap):** in `_ai_classes.html`, Device state's line
"turned on by <person> at <instant>: “<reason>”" is drawn through `times`, so its instant is
`_macros.clock`'s, the viewer's, its UTC on hover, in the same element and position. An
instant before a sentence's colon had been left by `times` and unseen by
tests/test_no_utc_drawn.py's scan; both now take it. Compared by the template diff, not a new
shot; no region moved. Templates sha256 before:
`ab3aab9f5da9d0ea3c6f6e9178f90188e365e612ad9b290faf2a359420c77063`.

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `settings.html`, a deleted network's time beside its age is `_macros.clock`'s, the viewer's own date and time, the zone named once on the screen, the UTC instant on hover, in the same element and position; nothing else moves. Compared by the template's diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `f2fe868369275da2bb37ae6b52713768b2c8bab8398e33be29206089210f127a`.

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `settings.html`, `_settings_mode.html`,
`_settings_card.html`, `_ai_classes.html` and `_code_repo.html`, each place that draws a
person (who deleted a network, who switched the mode and since whom, who declared or saved a
group, who turned a class of evidence on, who last fetched the code repository) now draws them
through the `people` filter, by display name (the name the person set, else the part of their
identity before the "@"), in the same element and position; no region is added, removed or
moved, and no other word changes. Where the board draws an identity the built screen draws the
name, a deviation logged once for every screen (log: Display names: a person is drawn by
display name on every screen). The Display names card itself is on Settings › Installation
(`settings_installation.html`), its own page, not this record's. Every other verdict stands.
Hashed again 2026-11-09 for C2854 (board app-publish E, self-signed, docs/STANDING_APPROVAL_LOG.md
"C2854 P 1"): the Code repository card gains Who may publish, its own form with its Save under
the location's, and Saved's words for it; nothing else on the card moves. Compared by reading
`_code_repo.html` against artboard E, with no new shot (the templates then hashed
`67b76a9c938bdef6614f9cb59c49d1b33f76cc8a2b237246993522d907f81323`).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | Settings current at the foot | the same (every capture) | **same** |
| Page head | "Settings", the network chosen by a select at the right | "Settings · <network>" with its (i) and a sub-line saying what the network's page holds and that the installation's settings are under Installation (W2 capture 39); the select replaced by the scope bar, as board H redrew it | **same** |
| Scope bar (H) | Installation (every network, what it holds) · Default (the base for N networks that inherit) · a network (its mode) · Choose a network ▾ | the same three parts with their lines ("every network (1) · NetBox, Proxmox, the records database", "the base for the 0 networks that inherit", "W2 walk inherits from Default") and Choose a network (W2 capture 39) | **same** |
| Scope bar's chooser beside the picker | H's chooser, N's picker in the top bar | both drawn alike, and the operator took one for the other in W2 (steps 33 and 35; C1054) | **deviation** (log: Settings: the scope bar's chooser looks like the top bar's picker (C1054)) |
| The mode's banner (I, J1) | "Branch-B is standalone: it takes nothing from Default. Since <when>, <who>." with its switch | "W2 walk inherits from Default." with Make W2 walk standalone… and How (W2 capture 39); no since or who | **same** |
| Tabs | Integrations, Network, Checks, AI, Server, Security posture, Diagnostics | Integrations and Network; the installation's tabs are on Settings › Installation (the sign-off's "Installation (F) is its own page") | **deviation** (log: Settings: a network's page has two tabs, the installation's on its own page) |
| A network's card (A, I) | the group's name, its origin chip, every field's value with where it came from, the three-way choice (Inherit from Default, Its own, Not applicable) | the same: "Grafana", "inherited from Default", the three-way choice with its (i), each field "<value> inherited from Default" or "built-in default, set nowhere", and "Every value here is Default's. A change in Default changes W2 walk's too." (W2 capture 39; W3 capture 12) | **same** |
| Default's card (D, G) | "set here" and "inherited by 12", the field editable, Save and Test; G's list of who inherits, own, not configured and not applicable | "set here" or "unset" and "inherited by 0" as chips, the field, "An empty field keeps what is stored…", Save with its (i), and "Inherited by 0" again at the card's foot (W2 capture 24); no Test on a group that cannot be tested | **deviation** (log: Settings: Default's card says inherited by twice and lists no one (a defect, register C650 follow-up)) |
| G's warning on a Default change | "Change Default's Grafana URL: 12 networks inherit this value…", bound, then the result naming the networks changed | not built: Default's Save writes at once (W2 step 31) | **later** NSOT_P8_DESIGN section 6 step 7's "Left": Default's change with G's warning naming who inherits it |
| Field labels | written labels (URL, API token, Token expires) | made from the keys: "Reads answer cap kib", "Netbox excluded VRFs" (W2 capture 24; C1051) | **deviation** (log: Settings: field labels are made from the keys (C1051)) |
| A structured value | not drawn | Verify settle windows a raw JSON text box (W2 capture 24), read as JSON on an inheriting network (W3 capture 12; C1052) | **deviation** (log: Settings: Verify settle windows is a raw JSON box (C1052)) |
| The saved line | "Saved for Branch by <who> at 04:52 UTC: 5 fields… See the record" in place of the card | in the card: "<group> saved by <you> just now: 1 field (reads_retention_days); every network that inherits <group> reads the new values." naming the key, not the label (W2 capture 24; C1050) | **deviation** (log: Settings: the saved line names keys, not labels (C1050)) |
| A stale save refused | a refusal naming what moved | "Not saved" in place of the card, its title and the value typed lost (C1048); Why "it was '30' when you opened it and is '31' now" for a field that was unset (C1049); Read Default's settings again opening the Integrations tab, not the field's (C1015) (W2 capture 23) | **deviation** (log: Settings: a stale save's refusal replaces the card (C1048, C1049, C1015)) |
| Back to inheriting, one field | "Go back to inheriting from Default…" per group | per group on a network's card (the three-way choice); on Default a field once set cannot go back to unset (W2 step 32; C1053) | **deviation** (log: Settings: a set field has no way back to unset (C1053)) |
| New network… (I, and the 2026-10-10 create line) | "New network": Name, Inherits from Default or Standalone, Create network | from the scope bar's chooser: Name, Preview, then "Create W2 walk: its records live in lists/w2_walk…", Create and Change the name; the network inherits, and its own page offers the switch (W2 steps 33 and 34) | **deviation** (log: Board I's create form and a delete card) |
| The network picker (N) | "Network Branch inherits ▾"; "Find a network (20)"; Recent · yours and All networks · 20, each with its mode as a chip; "this page"; typing narrows | "Network W2 walk ▾"; "Find a network"; each row its name and its mode in words ("recent · the base"); "Your choice is yours alone: it changes no one else's pages." (W2 capture 39); no group headings, no count, the mode not a chip | **deviation** (log: Settings: the network picker's rows carry their mode in words, under no headings) |
| Inventory source (the 2026-10-10 source line) | where its devices come from and how fresh; the change previewed by reading NetBox once; Refresh now | badged "its own list" or "NetBox"; "Its devices are its own list on this host: 0 devices." or "Its devices come from NetBox, filtered by status planned; read every 300 s…" with "0 devices, 0 skipped, read just now."; the fields; Preview the change with How; the preview "From its own list to NetBox… NetBox holds 0 devices for these filters." with Save the source and Cancel; Refresh now with its (i) and "Read from NetBox now: 0 devices, 0 skipped, 0 warnings." (W2 captures 26 and 27; W3 capture 12) | **same** |
| What NetBox left out (C1160) | not drawn: the source line names where its devices come from and how fresh | on a NetBox network at rest, the counts lead (skipped, with a warning, no longer in NetBox); then collapsed groups, each with its count: skipped by field ("1 skipped, not in the inventory: no primary IPv4 address; set one on the device in NetBox"), each device with the inventory's reason; loaded with a warning by field; and "1 no longer in NetBox", what refuses them and what stays on this host, each device with its address and "not returned since" (tests/test_network_source_v2.py's `TestWhatNetBoxLeftOut`; sixty skipped devices draw no name outside a closed group) | **deviation** (log: Settings: the Inventory source card names each skipped, warned and gone device (C1160)) |
| A move's logins (C1879) | not drawn: the 2026-10-10 line previews how many devices and how many skipped | in the preview of a move between its own list and NetBox: one sentence on how the devices would sign in, with counts, then collapsed groups: which device with which login, logins replaced or newer, logins not moved with why, and the list's devices NetBox does not return at their address | **deviation** (log: Settings: a move's logins in its preview (C1879)) |
| The NetBox fields on its own list | not drawn | with "its own list on this host" chosen, the NetBox filter fields stay editable, still holding "planned" (W2 capture 27, W3 capture 14; C1055) | **deviation** (log: Settings: the NetBox filters stay editable on its own list (C1055)) |
| Delete this network… (the 2026-10-10 delete line) | a preview of what it holds and where its data goes, then the name typed | "Delete W3 walk": "Removes W3 walk from every page; its data is moved aside on this host, never erased. A preview comes first.", Delete this network… with How; the preview (holds, where the data survives, the name typed); the result "W3 walk is deleted: … its data survives at lists_removed/w3_walk-<UTC>…" with Default's settings (W3 capture 41) | **same** |
| The deleted network's page (SettingsNetworkDeleted, the 2026-10-17 line) | the page head, the scope bar marked "deleted: it has left every page", one notice (when, by whom, its data's folder, kept) and nothing to act on; phone width stacked | "Settings · W2 walk", "W2 walk is no longer a network: it has no settings to show or change.", the scope bar with "deleted: it has left every page", one notice naming the time, who, and `lists_removed/<folder>`, kept; nothing to act on; stacked at phone width (W3 captures 01, 02, 43, 47) | **same** |
| The shell on the deleted page | the top bar as on every page | Needs attention's count reads "?" and the Integrations and Update chips are missing (W3 capture 01; C1113) | **deviation** (log: Settings: the deleted page's shell reads "?" and drops its chips (C1113)) |
| A tab drawn before the delete | each write answered in place, refused by name | "Couldn't load this card." with Try again; the reason ("'W3 walk' was deleted at …; its data is at …. Nothing was changed…") only on hover (W3 capture 44; C1119) | **deviation** (log: Settings: a stale tab's refusal hides its reason on hover (C1119)) |
| The top bar's network after a delete | names the network the page's requests go to, never the deleted one as if shown | a fresh load reads "Network Default" (W3 capture 01); the tab where the delete was pressed reads "Network deleted", amber (W3 capture 41) | **same** |
| N: Where it is | Settings · Default › Network | the Network tab of every network's page, under Inventory source | **same** |
| N: The card's head | "Settings · Default › Network: what AI may send" and How does this work? | "What AI may send" (the page's header names the network) and How does this work? | **deviation** (log: Board H built: What AI may send draws the reason only after Turn on…) |
| N: The table | Class, What, State, an action; four rows, Allowed, Topology, Device state, Configuration | the same four rows and words | **same** |
| N: Topology | on, Turn off | on or off from `topology_allowed`, no action in the card (its switch is the tab's AI: the topology class card) | **deviation** (log: Board H built: What AI may send draws the reason only after Turn on…) |
| N: Device state | off, Turn on… | off by default, Turn on…; on, who turned it on, when and why under the chip, and Turn off | **same** |
| N: Configuration | off: the classification marking is not built | off by default, Turn on… with a reason, Turn off once on, who turned it on under the chip, as Device state | **deviation** (log: C4431: the Configuration class is turned on as Device state is) |
| N: The reason | "Reason, to turn device state on for Default", at least three words, under the table | the same label and placeholder, drawn when Turn on… is pressed, with Turn device state on for Default and Cancel | **deviation** (log: Board H built: What AI may send draws the reason only after Turn on…) |
| N: The callout | off by default, on per network by an admin with a reason; off one click; every send logged in History › AI calls | the same without the AI calls sentence, which H26's record brings | **later** (H26: each send's row in History › AI calls) |
| N: A refusal and an answer | not drawn | refused in place naming why, the reason kept; Turn on's and Turn off's answers say who and that it was recorded | **same** |
| N: Phone | no phone board | at 390 the table scrolls inside its card and the reason's label sits above its field | **same** |

## Board settings-integrations: each card says whether it works (folded in from settings-integrations.md, 2026-12-24, C4661)

The Integrations tab's cards as built on the fork `ux/redesign`, compared region by region
with their board. Read from shots of the board and the page side by side, in the same headless
Firefox, the page fed by the settings tests' four networks (tests/test_settings_v2.py,
`networks`) and the integrations reader's value stored from the card tests' probes
(tests/test_settings_integration_cards.py, `_store`;
`tests/test_board_shots.py::test_settings_integrations`).

Board: docs/boards/settings-integrations.html (A, a network's Integrations; B, a failing card
opened by Fix; C, Default's card not set up, opened by Set up; D, the phone), drawn 2026-12-05
by the agent on the interface proposal the operator approved 2026-12-03 ("Approve all, but
implement as a fork") and counted as signed off under the Phase 7 mode
(docs/STANDING_APPROVAL_LOG.md, "Board settings-integrations").
Shots: Branch's Integrations at 1280 and 390; its Grafana opened by Fix at 1280; Default's Kea
opened by Set up at 1280. Compared 2026-12-05.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Integrations: A card's line | the name, where its values come from, the answer, one button | the same, the answer and button at the right; on a column too narrow for one line they wrap under the name, still at the right | **same** |
| Integrations: The answer | Connected, Failing, Not set up, Set, Not applicable | the same five, and Not checked yet when nothing is stored or the values changed since the last check; the check's time on hover | **same** |
| Integrations: Failing's reason | under the line, in red | the same, the probe's own words, masked | **same** |
| Integrations: The button | Change, Fix, Set up; Close once open | the same | **same** |
| Integrations: How does this work? | not drawn | the card's one, in words, after its button (C503's rule) | **deviation** (log: Board settings-integrations: each integration a card that says whether it works) |
| Integrations: Default's line | not drawn | "unset · inherited by N" or "set here · inherited by N", as its card said | **deviation** (log: Board settings-integrations: each integration a card that says whether it works) |
| Integrations: Opened (B, C) | the choice, the fields with where each came from, Save and Test | the card's own body, unchanged, under the line | **same** |
| Integrations: SDN controllers | not drawn | its own card, unfolded, at the tab's foot | **deviation** (log: Board settings-integrations: each integration a card that says whether it works) |
| Integrations: Phone (D) | each card's name, answer and button | the same, the from words beside the name, the answer and button under it | **same** |

## Board settings-inherited: an inherited value with Override where it is drawn (folded in from settings-inherited.md, 2026-12-24, C4661)

A network's settings cards as built on the fork `ux/redesign`, compared region by region with
their board. Read from shots of the board and the page side by side, in the same headless
Firefox, the page fed by the settings tests' four networks (tests/test_settings_v2.py,
`networks`; `tests/test_board_shots.py::test_settings_inherited`).

Board: docs/boards/settings-inherited.html (A, a network's card whose values are Default's,
opened; B, Override pressed on its URL; C, a card that is the network's own, opened; D, the
phone), drawn 2026-12-05 by the agent on the interface proposal the operator approved
2026-12-03 ("Approve all, but implement as a fork") and counted as signed off under the Phase 7
mode (docs/STANDING_APPROVAL_LOG.md, "Board settings-inherited").
Shots: Lab-3's Integrations, its Loki opened, at 1280 and 390; Override pressed on Loki's URL
at 1280; Branch's Integrations, its own Grafana opened, at 1280. Compared 2026-12-05.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Inherited: An inherited value (A) | the value, "from Default", Override | the same, its description under it as every setting has | **same** |
| Inherited: A value set nowhere (A) | "built-in default, set nowhere · Override" | the same | **same** |
| Inherited: The card's note (A) | every value here is Default's | the same words | **same** |
| Inherited: The other choices (A, C) | links at the foot: Not applicable… on an inherited card; Inherit from Default… and Not applicable… on its own | the same, small buttons, each with the switch's (i), the rule for every action | **deviation** (log: Board settings-inherited: an inherited value says where it comes from, with Override) |
| Inherited: Override pressed (B) | the switch to its own, every field from Default's value, the pressed one focused | today's preview (what changes, the fields, what will not happen, the confirm), the URL field focused, each field under its label the width of its column | **same** |
| Inherited: The three-way row | not drawn | gone | **same** |
| Inherited: Phone (D) | the value, its origin and Override wrapping under it | the same; the full-page phone shot leaves the monospace values' glyphs unpainted, a capture artifact: measured in the same Firefox at 390 (twice the pixels), each value is laid out at its row's start, 28 to 35 px wide, in the ink colour, visible | **same** |
