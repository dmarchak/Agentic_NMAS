# Fidelity: Help (the manual's pages)

A page of the manual as built (`/v2/help/<page>`, here Deploy a change), compared region by region
with the manual's mockup (C1302: one of the eleven screens no walk touched). Read from shots of
the board and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_unchecked_screens`), on the browser layout test's world.

Board: on the first canvas ("NMAS redesign mockups"): `PersistRunningHelp.dc.html` (NSOT_GUI_BRIEF
10b, the manual's mockup, signed off 2026-10-02): a device page with the How it works panel
open beside a running persist, the panel drawing the manual's page ("Manual · Operations", the
title, what it does, the diagram, "The diagram in words", "The steps, in order", Open in the
manual, and "This panel and the manual are the same page: one source, two places"). The panel
and the page are one source; the side panel itself is compared on every page that opens it
(tests/test_v2_layout_in_a_browser.py `TestEveryHelpLinkRenders`). There is no phone board.
Shots: the board at 1440 and 1280 (`help-board-*`); the page at 1440, 1280 and 390
(`help-page-*`).
Compared 2026-12-29.
Templates compared: templates/v2/help.html, templates/v2/_helpnav.html
Templates sha256: `6e65cc0cb87594a961455778fd680ceff5f6570d6248939149c7d61a6d2b51ba`

The phone shot showed the manual's list of pages, some seventy, drawn open above the page a
person asked for, which starts a long scroll down (C4703). Fixed the same day by the
stylesheet alone: in one column the page comes first and the list after it (`.help-grid >
.help-body { order: -1 }`), so nothing needs a script to fold the list.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Sidebar | the sidebar of 2026-10-02, Help at its foot | the sidebar's nine destinations, Help at its foot, current | **deviation** (log: The fork's sidebar: nine destinations) |
| Where the page is drawn | the panel beside the page a person is on | the panel as drawn there, and the same page whole at its own address, the manual's list beside it | **same** |
| The manual's list | "Manual · Operations", one breadcrumb | the list of every page by part (Getting started, How it works), the page's own item current | **same** |
| Title | "How persist works" | the page's title ("Deploy a change") | **same** |
| What it does | one paragraph | one paragraph | **same** |
| The diagram | a diagram in the flow of the text | the page's diagram in the flow of the text, at the measure | **same** |
| The diagram in words | "The diagram in words: …" under it | the same, under it | **same** |
| The steps, in order | a numbered list, each step bold, then Read, Sent and Recorded | the same, each step its declared step, with what it reads, sends and records | **same** |
| Links between pages | none drawn | other manual pages linked in the text ("Remove lines", "Intent (shared settings)") | **same** |
| Open in the manual and one source | "Open in the manual"; "This panel and the manual are the same page: one source, two places." | the panel keeps both; the page is the manual itself | **same** |
| Phone width | no phone board | one column: the page first, the manual's list of pages after it (C4703) | **same** |
