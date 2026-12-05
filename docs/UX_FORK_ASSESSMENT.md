# The UX fork's assessment (C4452, docs/UX_FORK.md step 13)

The operator, 2026-12-03: "Approve all, but implement as a fork. The final product will be
assessed as to whether it joins main or is left out." This is that assessment, written for the
operator, who decides. The branch is `ux/redesign`, merged forward from main at ca34366c
(main's 971e3f38; main moved only by handoff documents since the fork began at 20c06329). The
fork was never deployed.

## The verdict

**Recommended: join main.** The fork does what the proposal set out to do where people find
their way: 17 sidebar items become 10, a device's 8 tabs become 5, Settings' 10 tabs become one
menu, and a network's Settings page falls from 83 controls and 5,794 px to 22 controls and
2,091 px. It changes nothing in the safety model: the same 281 route gates, and the
device-operation modules changed in words only. Its tests were corrected with measurements;
one bound was lowered, by its named trailer. The suite passes on its head, and CI is green on
the fix before it.

**Four costs come with it, each measured below and none a reason to leave it out:** Home and a
device's Configuration tab are taller than main's; every device tab carries about 24 more words
and 4 more controls (the health header and command bar above every tab); three slices left
parts of their step unbuilt; and the merge is large (649 files). Each is registered or listed
here, to be worked after the merge.

The decision, and the merge itself, are the operator's.

**Decided, 2026-12-05: joined main.** The operator: "Merge the fork into main". Merged forward
as a8d41d6f (no conflict). The four costs are now worked as findings on main, and C4452 closes
once they are.

## What was measured, and how

`tests/ux_measure.py` (a measurement, not collected by the suite: run by naming it, with
`NMAS_UX_MEASURE` naming the folder it writes to)
walks every page either side's sidebar reaches, each destination opened so its sub-items show,
and every tab row and Settings menu those pages draw, on the browser layout test's planted lab
(networks Lab and Default, devices r2 and r6) at 1280 px in Firefox. It ran once on the fork
and once on a worktree of main at 971e3f38, each measuring the other side's pages too. Per
page: the words and visible controls of the main region (sidebar and top bar excluded), the
page's height, and whether a picture of at least 300 by 100 px opens the first screen; and a
full-page shot of each page on each side (82 a side, kept with the operator's reports, not in
the repository).

On main it reproduces the proposal's own numbers of 2026-12-02: 17 sidebar items; Settings ›
Installation › Connections at 1,485 words and 4,985 px (the proposal: 1,489 and 4,985).

**What the planted lab cannot show.** Its readers have not run, so the pages the fork turned
into pictures (Activity's 14 days, DHCP's subnet bars, the Run commands grid, Monitoring's
Overview charts, Home's 24-hour strip) draw their "not read yet" states on both sides, and the
Map answers 500 on both (the planted lab has no topology). Each of those pages was compared
with its board instead, with data, in its fidelity record (docs/fidelity/), and a deviation
from a board is a line in docs/STANDING_APPROVAL_LOG.md. The planted lab's Home also leads with
the first-run checklist, which a set-up network does not draw.

## The navigation

| | main | the fork |
|---|---|---|
| Sidebar | 17: Needs attention, Devices, History, Incidents, Fixes, Monitoring, Topology, SDN, Show commands, Logs, Intent, Templates, NetBox, DHCP, Credentials, Help, Settings | 10: Home, Devices, Map, Incidents, Monitoring, Configuration, Activity, Services, Help, Settings (each opens its pages as sub-items) |
| A device's tabs | 8: Overview, Intent, History, Monitoring, Logs, NetBox, Neighbours, Ask the device | 5: Overview, Configuration, Activity, Performance, Inventory |
| Settings | a network's page and an installation page, each with a row of tabs | one side menu: This network, Mercury |
| Top bar | 5 interactive controls, the status chips each drawn in the bar | 6 interactive controls: Live, Integrations, Self-healing and Update folded into Status, whose dot is their worst; the AI chip kept (the operator, 2026-12-04) |

Every old address still answers (a redirect where a page moved), so links, bookmarks, Needs
attention rows and History records keep working.

## Every page, words, controls and height

57 pages drew on both sides. Across them: median words 146 → 164; median controls 3 → 4,
total 573 → 494; median height 814 → 867 px, total 101,451 → 98,745 px.

Where the fork is shorter:

| Page | main | the fork |
|---|---|---|
| Settings › a network (Integrations) | 1,186 words, 83 controls, 5,794 px | 423 words, 22 controls, 2,091 px |
| Settings › Mercury › Diagnostics | 1,292 px | 1,164 px |
| Settings › Mercury › Platforms | 1,028 px | 919 px |
| Settings › Mercury › Console | 1,099 px | 991 px |
| Monitoring › Profile, a proposal | 356 words, 1,299 px | 317 words, 1,209 px |
| A device's Configuration tab | 956 words | 385 words (sections, not raw YAML) |

Where the fork is taller, the costs:

| Page | main | the fork | Why |
|---|---|---|---|
| Home | 387 words, 1,234 px | 549 words, 1,643 px | the four health tiles and the 24-hour strip above the inbox, and in this unset-up lab the first-run checklist; the inbox starts about 400 px lower |
| A device's Configuration tab | 1,995 px | 2,878 px | the section list beside the chosen section, every section's table drawn below it |
| Settings › a network (Network) | 5,987 px | 7,289 px | each inherited value drawn with "from Default · Override" in place of the three-way row, the field under its label at the column's width |
| Settings › Mercury › Connections | 4,985 px | 5,537 px | the side menu narrows the column the same cards stand in |
| Every device tab | | +24 words, +4 controls | the health header (Reachable, Config, Neighbours) and its two buttons above every tab |

New pages: Monitoring › Overview, Incidents › Self-healing, Settings › System health (Mercury's
own rows, moved off Home: 1,301 words, 4,964 px in this lab, where every reader is unread).

"A picture first" stays at 3 of 57 in this lab (the three Help pages with diagrams), for the
reason above: the fork's new pictures draw only with data. They were compared with their boards
with data instead.

## The safety model

- **Route gates:** `modules/route_gates.py`'s `GATES` holds the same 281 entries on both
  sides, each with the same gate: the two tables, imported and sorted, are identical. None was
  removed or added.
- **Device operations:** the fork's changes to `modules/preview_confirm.py`,
  `modules/pipeline.py`, `modules/nsot/deploy.py` and `modules/operation_stages.py` are 111
  lines removed and 111 added that are the same code once their strings are removed: words
  only (the proposal's renames, "saved config" for "golden" and the like).
- Every device change is still previewed as its exact program, confirmed by hash as a verified
  person, applied holding the device, verified, rolled back on failure and recorded. A card's
  evidence moved under one Details disclosure, which opens itself while any check fails.

## Tests and CI

- **The suite:** every commit on the branch passed the full gate (14 steps, full scope), but
  the merge from main, which the gate has no path for: it went through the hooks and CI.
  GitHub's CI is green on 68970900 (run #2472). Run #2474 on the merge, ca34366c, was running
  when this was written. The local gates passed throughout, but CI was red for six runs
  (2b0d03e to d0e3ec4), C4454: Platforms' Remove button ran 11 px past its card at 1366 px on
  CI's fonts. It was fixed in 68970900 and is closed. C4455 (the status dot's test raced a live
  read once) is open, UNKNOWN.
- **How the tests changed:**
  - 106 premise corrections, each naming what was measured (`Premise-Corrected:`).
  - 65 tests that guard existing behaviour (`Guards-Existing:`).
  - 10 `Test-Weakened:` trailers, each with its reason:
    - six entries of the drawn-context ledger following their regions; its ceiling stands at
      363 against main's 364;
    - one browser walk that skips where no browser starts, as its neighbours do;
    - one test replaced by its successor: the Auto chip is now inside the Status menu;
    - one list entry whose control v2 now owns.
  - **One bound was lowered:** the log tail's token cells' width floor, from 3 × 70 + 5 to
    3 × 64 px. The logs folded across the whole window draw 64 rows (measured 212 px with the
    runs opened). That is the one test the fork made weaker; its trailer names it.
- **Controls:** every slice's new tests were shown able to fail. Each slice ran 5 to 9
  controls through `scripts/nmas-control`, each failing its aimed test; a control that
  survived got a test.
- **The test files:** 201 changed, 7,085 lines added and 1,697 removed.

## What was not built

- **Activity:** day headings in the list, filters that apply at once, the Unverified chip,
  and Export as a button (12b).
- **Services:** DHCP and SDN as two tabs under Services (12c).
- **Run commands:** the pick's three steps in a row with saved sets as cards; Run commands as
  a tab under Devices, with the bulk bar opening it; a device's command bar in place of Ask
  the device; Test the logging path moved to System health (12d).
- **The top bar:** one search for devices, pages and commands. The bar keeps its device search.

**Worked after the merge, 2026-12-05** (the operator: "work on closing out those findings"):
Activity's four parts were built (C4459). Services keeps DHCP and SDN as the destination's
sidebar sub-items, by decision (C4460). Run commands' pick became three steps with saved sets as
cards. Devices' Actions opens it with the ticked devices, and Test the logging path moved to
System health (C4461). A device's command bar is the one step 7c built, and Run commands is the
Devices destination's sidebar sub-item, as C4460 decides for Services. The top bar's box became
the one search (C4462). The costs above were worked as C4455, C4456 and C4457.

## Merging it

- **Size:** 649 files changed, 16,055 lines added and 4,246 removed, against main at 971e3f38.
  The merge from main is clean (`git merge-tree` found no conflict, and the merge commit
  ca34366c needed no resolution).
- **Joining main** is a merge of `ux/redesign` into main (never a rebase: the branch is
  pushed). It needs its CI on the merged sha and a deploy by the usual bar.
- **After the merge:** the four costs above are worked as findings; C4452 closes then.
- **Left out:** the branch stays as it is, and main is untouched.
