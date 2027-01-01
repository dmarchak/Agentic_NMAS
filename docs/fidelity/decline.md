# Fidelity: Decline… and Undo decline… (C718, 2026-10-13)

Board: `CoverageDecline.dc.html` (canvas page C603, "C718", APPROVED by the operator
2026-10-13), boards A to D at the desk's width. Shots: tests/test_board_shots.py `test_decline`
(`decline-page` and `decline-card-page` at 1440 and 390, beside `decline-board`). The page is
fed r2's real intent (tests/test_decline's lab): a section declined through the real apply (Mgmt
sources, which r2's golden does not configure), r2's IP SLA as a row not in intent (planted,
the lab having no IP SLA policy), then the Decline… card opened as its button opens it, its
reason typed. The board draws no phone width; at 390 the rows stack (label, why, then the
controls) and the card's parts sit one above the other, as every op card does.
Templates compared: templates/v2/_decline.html, templates/v2/_coverage.html, templates/v2/ip_sla.html
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`2dec582d06e53b2efd7399ffcbc51d97f79c219aabf80711ca4e77600de6e32d`.
Compared again 2026-11-26 (Stage 5 step 6): the grid is drawn under its counts with no box, and each device's platform in words ("IOS-XE") with its key on hover. One deviation logged (Stage 5 step 6: Coverage unboxed, platforms in words). Templates sha256 before:
`003d99869c90af78e15a8054895359511150f1ffe0a45afc87570de8dbb352e8`.
Compared again 2026-11-27 (Stage 5 step 6, the survey's IP SLA line): for an active network Mercury holds no list of, the page says so once, under its tabs, in words ("IP SLA probes can't be shown for <network>: Mercury holds no network by that name") in place of The policy's and Suggested probes' two boxes, each of which said "no list named '<network>'". Shot at 1366 in the survey's world; no other state moves. Templates sha256 before:
`e8055bafbc044463033b4d57b4fd075085a467b20eb925647c04b4d8289337ef`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's Coverage line: "shorten the 4-line legend"): in `_coverage.html` the legend under the grid names each mark on one line, its meaning and what its cell opens on the mark's hover; the declined mark reads "declined by a person", who, when and why still on the declined cell's hover and its link to the Undo decline row unchanged. Decline… and Undo decline… and their cards do not move. Compared by the template's diff and tests/test_coverage_grid.py's legend test, not a new shot. Templates sha256 before:
`60ee4eca0d6065283e6bc43622ae2e38008201f0d86a8c0cea221ff9a7277a1b`.
Compared again 2026-11-30 (Stage 5 step 6, the same layout pattern as Monitoring › Profile and Coverage): IP SLA's parts (The policy, probes not on their device, re-tunes, Suggested probes) are drawn with a rule above each and no box (the stylesheet's `.tab-body > section.card.ipsla`); Decline…'s card keeps its own; the templates are unchanged, so their hash is too. Every region's content and order unchanged; the board's card frames are the deviation logged ("IP SLA as sections").
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `ba7dfd69966c44c294f9a4787bbcb9ae5a0d0741e82f8bc32a9bd59af890b2d1`.
Compared again 2026-12-09 (C1362): in `_coverage.html` the profile's line under the summary, for a network that takes Default's profile, names it ("The monitoring profile, Default's, which <network> inherits: commit …"), its commit now logged in Default's repository where it was empty; the same element and position, a network with its own profile drawn as before. Every verdict stands. Templates sha256 before: `b40de76fa75fb3541b8556c8398a1da95effb1ffc5419bc91757ab88cda5b47b`.
Compared again 2026-12-14 (C3290): in `ip_sla.html` an unsent change's "Its last send failed at …" draws its instant by the one clock, in the viewer's zone with its UTC on the hover, where it said "2026-10-21 06:35:30 UTC". Words only, nothing moves; compared by the template's diff and tests/test_ip_sla_policy.py. Templates sha256 before: `af624173648548349d75a166a33cf5653cce6d9bdd9ab93bcb15ebadcccec865`.
Compared again 2026-12-14 (C3290, C4541): in `_coverage.html` a declined cell's hover and spoken label say when in the viewer's zone (`times_text`) and who by display name (`people`), where they said "declined by <email>, 2026-10-13 14:05 UTC"; in `ip_sla.html` a declined device's Not suggested line draws its instant by the one clock and its decliner by display name, where it said the recorded email and the UTC date. Words only, nothing moves; compared by the templates' diff and tests/test_decline.py. Templates sha256 before: `5489f903f7af602b1f73eaf98f22e64b96bdc6c642e465851393885aa86bc5a4`.
Compared again 2026-12-17 (C3166): Coverage's grid is the coverage-fleet reader's held read, so `_coverage.html` gains one muted line under the profile's line, "Read <time> by Mercury's coverage reader, at once after a commit and every 5 minutes" (with "This is the last good read" and the failed read's why when its newest read of the network failed), and one state before the reader's first read of a network, "Reading: <why>…", drawn in the summary's place with no grid. The summary, the grid, its legend and every control are unchanged and do not move; an addition in words (log: "C3166: Coverage draws the coverage reader's held grid"). Compared by the template's diff and the page's render (tests/test_coverage_page.py, tests/test_coverage_grid.py), not a new shot. Templates sha256 before: `4b857e5090684ba562eeb53235282879cb43292bc06a9ba4f5fcba252976570f`.
Compared again 2026-12-25 (C870): in `_decline.html`, while another operation holds the device, one warn notice above the confirm says what holds it (`device_ops.busy_text`, as the apply and coverage previews draw it) and that the decline is refused while it does; with nothing holding the device the card is as before. One deviation logged (docs/STANDING_APPROVAL_LOG.md, "C870"). Compared by the template's diff and the card's render (tests/test_decline.py), not a new shot. Templates sha256 before: `65a0b5f6a5bc551251f09033ed3483bb4825b31d42b65360967616beaa49f97c`.
Compared again 2026-12-31 (C901, the operator's walk W1): Coverage's and the IP SLA page's counts are in words with their verbs ("1 device runs no probe", "2 devices hold"), never "device(s)"; the words only, nothing placed moves, and every verdict stands. Compared by the templates' diff. Templates sha256 before: `0c76ac6e5ec4c3da30a44d7345b8a8a146594431ed2d86eadde93101ae5c96b3`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the second slice converts the operation cards and settings cards this screen draws (42 templates, among them `_reload.html`, `_restore.html`, `_rotate.html`, `_seed.html`, `_revert.html`, `_persist.html`, `_privileged.html`, the break-glass, DHCP and update-step cards). The "How does this work?" beside each button is gone, and each card keeps its one header link. Where the card offers more than one operation, that link names all of them (opened, the side panel lists them). A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `bb4f9d8c302f318eff6905a2e0601f46859e0a2eec83a7362478aac19f3d40a3`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `e145d66ad6cf482a107d2d245130531ac575560f6067dc7ee0d1482f7feabba1`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `0869a58f09df85191e5f13c8dc986b7d126bf3440ec8dc84ad095092a0d45a40`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `e145d66ad6cf482a107d2d245130531ac575560f6067dc7ee0d1482f7feabba1`.
Compared again 2027-01-01 (C4738, the moved links wrapped): a link moved into a card's head sits in its own `card-head-how` span, and one heading a card's rows or controls (a DHCP section's, an SDN responses card's, the coverage legend's, the NetBox tab's limits line, the re-apply statement, the save result's heading) in a `how-head` span, where the browser reads it as a head's link, not as the control beside it. Nothing moves on the screen. Templates sha256 before: `6913efe31938051a77eb3557294772f8387287108ce994735bf4bf23a4b2357c`.
Compared again 2027-01-01 (C450; board devices-at-scale D, self-signed): past `device_list.GROUP_OVER` (50) devices `_coverage.html` draws the grid as one fold per group (`monitoring_coverage.groups`) and the not-in-intent and declined table in its two parts (`monitoring_coverage.decline_groups`), each part and group the same macro as the ungrouped grid and table; the select-all box moves above the groups. At 50 or fewer nothing moves. Shot (tests/test_board_shots.py's `test_devices_at_scale`, `coverage-at-scale` at 1280 and 390, Save's lab holding test_scale's 900 devices) and read against the board's D; two region rows added below, each **same**. Logged once (docs/STANDING_APPROVAL_LOG.md, "Board devices-at-scale"). Templates sha256 before: `db4bc5b0069ee0824662208f13a37123d9ef53b6740820991e96c08ea210ce2d`.
Templates sha256: `596c23d3f289807d567bf81f250e05515803cc513fceabbf0f86ad95c92371d8`

**Compared again 2026-11-12 (local times, docs/UI_RULES.md "One time zone per screen"):** in `_coverage.html`, a declined section's "Declined by …, <time>" is `_macros.clock`'s, the viewer's own date and time drawn by the server in their kept zone, the zone named once on the screen, the UTC instant on hover, in the same element and position; nothing else moves. Compared by the template's diff, not a new shot; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times"). Templates sha256 before: `6d288ff1ce3e89ba264ef82d8c82f5a1679c1b653ea152e1f3eb911b6c3c9cc4`.

**Compared again 2026-11-11 (board E2a, display names):** by the templates' diff against the
regions below, not from new shots. In `_decline.html` and `_coverage.html`, each place that
draws a person (who a decline is recorded as, "Declined by") now draws them through the
`people` filter, by display name (the name the person set, else the part of their identity
before the "@"), in the same element and position; no region is added, removed or moved, and no
other word changes. Where the board draws an identity the built screen draws the name, a
deviation logged once for every screen (log: Display names: a person is drawn by display name
on every screen). Every other verdict stands.
Hashed again 2026-11-08 ~20:5x UTC for C2810, for one attribute: each device row of
`_coverage.html` carries `data-key` (its stable key, which the live merge matches rows by), so
a live redraw changes only the rows that changed; nothing drawn moves. Compared by reading the
diff, with no new shot. Before: `471a9bc42cf0dbccd6342dc1b17640db8d44930d0be4766a448e790b837fa366`.

Compared again 2026-10-21 (C1491, the tuning sprint): `ip_sla.html` gained a section above the
suggestions, "Probes off the policy's frequency". It lists each probe that intent holds at
another frequency than the policy's, with its own ticks and commit, posting to the same commit
route. Its subtitle no longer says changing a running probe waits on staged run 9 (the
re-create, C290, is built). No region of this board changed: the Decline… and Undo decline…
controls, the suggestions' legend and the Not suggested list are as before. The new section is
not on this board, so it is a deviation (below). It was compared by the template and
`tests/test_ip_sla_policy.py`'s `TestTheFrequencyPath`, not a new shot: words and a ticked list
in the page's existing form.

Compared again 2026-10-21 (C1499, the overnight run): `ip_sla.html` gained a section above the
frequency section, "Committed, not yet on the device". It lists each device whose committed IP
SLA intent its configuration does not run (a send that failed after the batch committed),
saying what intent holds and what the device runs, its last failed send's reason, and "Retry
<device>", a link to the same scoped preview for that device alone. No region of this board
changed. The new section is not on this board, so it is a deviation (below). Compared by the
template and `tests/test_ip_sla_policy.py`'s `TestACommittedProbeNotOnItsDeviceStaysListed`,
not a new shot: words and a link in the page's existing card style.

Compared again 2026-10-18 (C1305, the operator's walk): Coverage's grid draws a declined cell as
its own "declined" mark (who, when and why on hover) linking its row in this table, which now
carries the anchor `decl-<host>-<section>`; a not-applicable cell draws "n/a"; the legend
names both, no "blank". The board's rows are unchanged; the grid is C603's, and the link from
cell to row is a new region, a deviation (below). Compared by the template and
tests/test_decline.py's `test_coverage_draws_every_cell_s_meaning_and_the_profile_counts_the_decline`,
not a new shot: words and a link.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The summary | "7 of 9 devices fully covered · 1 not in intent (add to intent, or decline)"; after, "· 1 declined" | the same words appended to Coverage's summary | **same** |
| A gap's row | its device, "Not in intent" and the section, why in the IP SLA page's words, "r6's intent has none" | the same, the why the IP SLA page's own suggestion for the device | **same** |
| Fix it here | Add to intent… and Decline…, each with its (i) | the same; Add to intent… opens the IP SLA page for the device, where its commit is | **same** |
| Where the rows sit | the rows are Coverage's table | under Coverage's grid and its legend, the grid being C603's to redraw | **deviation** (log: C718: the not-covered and declined rows sit under Coverage's grid) |
| The card's head | "Decline IP SLA on r6", How does this work?, Cancel | the same | **same** |
| Why | the reason, "recorded with the decline and shown wherever r6's IP SLA is drawn (three words or more)" | the same words over a full-width box; typing asks again | **same** |
| The intent change | `host_vars/r6.yml`, one commit as you; the entry section, reason, by, at | the same, the entry's keys in intent's sorted order (at, by, reason, section) | **deviation** (log: C718: the decline's intent lines in alphabetical order) |
| Nothing is sent | "Nothing is sent to r6: … no program, no hold and no verify. The decline lives in r6's committed intent, where the profile and Coverage already read exclusions." | the same words | **same** |
| Checks | a verified person; three words or more; no IP SLA operation in intent (refused, naming them, when there are) | the same three, each pass or fail; a failing one holds the confirm back and says why | **same** |
| The confirm | "Bound to r6's intent as previewed: if it moves before you confirm, nothing is committed." "Record the decline in r6's intent" | the same, after who is confirming | **same** |
| Declined on Coverage | "Declined", the section, "Declined by <operator>, <date> UTC: "<reason>". Not a gap: the summary counts it as declined, never as covered or missing." Undo decline… | the same words and control | **same** |
| Declined on the IP SLA page | a row of its probe table: "Declined by …" · Undo decline…, "no probe" | a line of the page's Not suggested list: Declined, who, when, why, Undo decline… | **deviation** (log: C718: the IP SLA page's declined device in its Not suggested list) |
| A declined cell on the grid (C1305) | not drawn: the board draws the rows | its own "declined" mark, who and why on hover, linking its row here | **deviation** (log: Coverage: a declined cell is its own mark, linking its Undo decline row (the operator's walk, 2026-10-18)) |
| Committed, not yet on the device (C1499) | not drawn: the board predates it | a section above the frequency section, each device whose committed probes its configuration does not run: intent's frequency and target against the device's, its last failed send's reason, and Retry <device> to the scoped preview of that device alone | **deviation** (log: IP SLA: a committed probe its device does not run stays listed with Retry) |
| Probes off the policy's frequency (C1491) | not drawn: the board predates it | a section above the suggestions, each probe's frequency now and after with its cost, ticked, and its own commit; the preview's re-create refused until the delete is measured | **deviation** (log: IP SLA: probes off the policy's frequency get their own section) |
| Undo decline… | the same preview with the entry removed, "Afterwards r6's IP SLA reads Not in intent again", the decline's commit kept, "Remove the decline from r6's intent" | the same | **same** |
| The grid past 50 devices (C450) | devices-at-scale D: the summary line as today, then a fold per group in its order (not reporting, a saved config unreadable, a template missing, fully covered), each headed by its count, the ones to look at open while they fit, fully covered closed; one box above them, "Select the N devices with a missing template" | as drawn: at 900 devices on Save's lab, every device covered, one closed fold "900 fully covered" under the summary and the no-profile notice (shot `coverage-at-scale-page-1280`); the box above the groups is drawn only when a row is offered, and pressed ticks every offered row, in closed folds too (`tests/test_devices_groups.py`) | **same** (log: Board devices-at-scale) |
| The table under the grid past 50 rows (C450) | devices-at-scale D: not in intent, then declined, each a fold with its count, open while the open rows fit | as drawn: "900 not in intent" closed (shot `coverage-at-scale-page-1280`) | **same** (log: Board devices-at-scale) |
