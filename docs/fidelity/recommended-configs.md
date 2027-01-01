# Fidelity: Monitoring › Profile's Recommended configurations (C4471)

The Recommended configurations region under Monitoring › Profile's profile card, as built on
main, compared region by region with its board. Read from the HTML tests/test_recommended_configs.py
draws through the real app (the profile page on the committed lab of tests/test_committed_before_p1.py,
r2's and s1's goldens as the host holds them; the press with each device's `show file systems` its
dialect's real capture), not from shots: no board
shot plants Coverage's rows for this region yet. The regions this board does not redraw (the
profile's sections table and Propose) stay unchecked under monitoring_profile.html
(tests/test_board_fidelity.py's UNCHECKED).

Board: docs/boards/recommended-configs.html (A, the row; B, the press: the plan's own card in the
slot; C, more devices than one plan holds and one that cannot be offered; D, refused in place; E,
approved), drawn 2026-12-06 by the agent on the operator's words of 2026-12-06 and counted as
signed off under the Phase 7 mode (docs/STANDING_APPROVAL_LOG.md, "Board recommended-configs").
Compared 2026-12-06.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later**.

| Region | Board | Built | Verdict |
|---|---|---|---|
| The heading (A) | Recommended configurations, under the profile's table | the same, an h3 inside the profile card after its table and note | **same** |
| The row (A) | the configuration's words, why, the count, the press | the same: "A configuration archive", its why, the badge "N of M hold it" (warn while any lack it, ok when none), the names when three or fewer lack it, else "N devices lack it", "· K not read" for goldens not read | **same** |
| Held in intent (A) | "· edge2 holds it in intent, deployed alone" | the same: the devices lacking it whose committed intent holds it, named when three or fewer, else counted | **same** |
| The press (A) | Add to the N missing it…, the How it works i beside it | the same; "Add to <device>…" for one; none when every device holds it; busy on itself ("Reading…") | **same** |
| The note (A) | one plan below, approved once by its hash | the same words | **same** |
| The plan in the slot (B) | the plan's own card under the card, its line naming the devices, those deployed from intent alone in brackets | the same: the slot sits under the profile card (outside the table an intent change redraws), the plan card's own steps, hash, reason and Approve, Cancel | **same** |
| The hash line (B) | "each deploy rolls back its own device on failure; the first that fails stops the rest" beside the hash | the plan card's own line, unchanged; the manual (How it works, plans) says how a plan stops | **deviation** (log: Board recommended-configs: the plan card's lines unchanged) |
| What else its deploy sends (B) | not drawn | "Its deploy also sends what intent holds and the device lacks (<device>: <each block>): every line is in the plan below", above the plan when a deploy sends more than the configuration (C4472, found walking it on the host) | **deviation** (log: Board recommended-configs and prerequisite-offer: the deploy's other blocks named) |
| More than one plan holds (C) | "N more lack it (…): a plan configures 5 devices at most…" | the same words | **same** |
| Not in this plan (C) | "Not in this plan: <why>" for the one device | the same line, every device not offered in it, their whys joined by "; " | **same** |
| Refused (D) | Couldn't offer it: <why>, Cancel | the same | **same** |
| Approved (E) | the plan card's result; the row counts again when the goldens move | the plan card's result state, unchanged; the table re-reads on `nmas:goldens` and `nmas:intent` | **later** (compared on the first live run) |

Compared again 2026-12-06 (C4471's slice 2; board recommended-configs-2, docs/boards/recommended-configs-2.html, A to C, self-signed under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md "Board recommended-configs-2"). Read from the HTML tests/test_coverage_deploy.py (`TestTheProfileRowsDeploy`) draws through the real app on its lab (r6 lacking its SNMP section, its real shape); not from shots. Templates sha256 before: `313cbf23ffb6fe45956da755b4865927a4a23aca6c7cd8b9e16d57abc878dbcb`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| A section's press (A) | Deploy to the N missing it…, How does this work? beside it, in a fifth column; none where every device holds it | the same; "Deploy to <device>…" for one; a link, as every way into the combined deploy is | **same** |
| The row's words (A) | "edge8, edge9 lack it", no pointer to Coverage | the same: the row's "Coverage offers it, and Apply sends it" gives way to the press | **same** |
| The note under the table (A) | each section in every device's intent already; a device lacking one needs only its deploy | "Each section is in every device's intent already; Deploy to… opens Coverage's combined deploy with the devices that lack it." | **same** |
| The page it opens (B) | Coverage's combined deploy, unchanged, every section each device misses named | the same page, its devices exactly the row's missing ones | **same** |
| Left out (C) | declined and not-rendered devices named in the row, never in the press | the same: `_held` never lists them as missing; a not-rendered row names the devices that lack it beside its badge | **same** |

Compared again 2026-12-17 (C4554: the counts are the coverage-fleet reader's held grid, Coverage's own, never computed while the page waits). Read from the HTML tests/test_monitoring_profile_v2.py (`TestTheCountsAreHeld`) draws through the real app on its lab; not from shots. Templates sha256 before: `a26db77e0016212a0bccf375f3eda31b48671af2b8169240457523a3b868ab78`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| On the devices, held (A) | "N of M hold it" from Coverage's reading | the same counts, from the grid the coverage reader holds; "Counted from Coverage's read <time>." under the note, and "These are the last good counts: <why>" when its newest read failed | **deviation** (log: Board recommended-configs: Profile's counts drawn from Coverage's held read) |
| On the devices, before the first read (A) | not drawn | "being read" in each measured row, and "Reading: <why>. Mercury's coverage reader reads each device's saved config at once after a commit and every 5 minutes, and the counts show when it lands."; never "no device it applies to" | **deviation** (log: Board recommended-configs: Profile's counts drawn from Coverage's held read) |
| Recommended configurations (A) | counted from Coverage's same reading | the same, from the held grid; the table is left out until the first read lands | **deviation** (log: Board recommended-configs: Profile's counts drawn from Coverage's held read) |
| The rows' re-read (E) | the table re-reads on `nmas:goldens` and `nmas:intent` | the same, and on `nmas:coverage`, the reader's own announcement when its grid moves | **same** |

Templates compared: templates/v2/_profile_table.html, templates/v2/_profile.html, templates/v2/_prerequisite_offer.html
Compared again 2026-12-30 (C972): the table's re-read and Propose from the connectors… carry the network the page draws (`list`), so a page opened for a network other than the active one re-reads and proposes for it; URLs' arguments only, nothing drawn moves. Every verdict stands. Compared by the template's diff, not by new shots. Templates sha256 before: `5075511316895b4c32d62cf236fa2273e2e8003869d9ab522430f71a64a140d6`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `066b48d96df1aa69d524fad8c12eebbe445f90a2cd0cc13f906b3b6a063cdc69`.
Templates sha256: `b6e98ac9dbc9c39d962036b22a7c5e68799851cbbfd1943fded0bd5c42f81095`
