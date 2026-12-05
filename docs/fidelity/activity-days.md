# Fidelity: Activity's bars over the last 14 days (C4452, the UX fork's step 12b)

Activity's Timeline tab as built on the fork `ux/redesign`, compared region by region with its
board. Read from shots of the board and the page side by side, in the same headless Firefox, the
page fed by planted rows through the timeline's own row building (`history_sources._event`,
`_kept`) and the activity-days reader's own count of them (`activity_days.count`), held
(`tests/test_board_shots.py::test_activity_days`).

Board: docs/boards/activity-days.html (A, Activity at 1280; B, a bar pressed; C, the states; D,
the phone), drawn 2026-12-05 by the agent on the interface proposal the operator approved
2026-12-03 ("Approve all, but implement as a fork") and counted as signed off under the Phase 7
mode (docs/STANDING_APPROVAL_LOG.md, "Board activity-days").
Shots: Activity at 1280 and 390; a bar pressed (yesterday's) at 1280. Compared 2026-12-05. The
regions this board does not redraw (the remote's header, the tabs, the filters, the rows) stand
as docs/fidelity/history.md records them.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The heading (A) | Activity, the network's line under it | the same; the remote's header and the tabs then come before the bars, as the page drew them | **same** |
| The card's head (A) | Last 14 days, the records and those that went wrong, "counted 2 min ago" at the right | the same words, the age the shared stamp | **same** |
| The bars (A) | a bar per day, today last, its height the day's records | the same, each an SVG bar scaled to the busiest day | **same** |
| What went wrong (A) | red at a bar's foot | the same, by `history_sources.failed`, the rule the row's red badge uses | **same** |
| A day with nothing (A) | a thin grey line | the same | **same** |
| The days' labels (A) | the day of the month, Today last | the same | **same** |
| The key (A) | records, went wrong with examples, what a bar does | the same words | **same** |
| The callout (A) | the bars count every kind, device and person | not page text; the manual says it | **same** |
| A bar pressed (B) | the bar outlined, the list from the end of its day, "Back to the newest" | the same: the bar marked (`aria-current="date"`), Jump to filled with its day, the list's own count line and Back to the newest | **same** |
| Cut short (C) | "at least 800 records", "each bar is at least its height" | the same words, the count the reader's | **same** |
| A store unreadable (C) | its notice above the bars | the same words as the list's own notice for a store it lacks | **same** |
| Not counted yet (C) | "Not counted yet: Mercury counts the last 14 days every 5 minutes…" | the shared not-read-yet notice: "The last 14 days have not been read yet. Mercury reads them every 5 minutes, and this fills itself when it has." | **same** |
| Phone (D) | the bars across the width, a label every other bar, the age at the right | the same; the age wraps under the count at 390 | **same** |

Templates compared: templates/v2/_activity_days.html
Templates sha256: `549ea82a5b22fe17cf97883bbd2383dd19d9b6f3023d15e5a31d7e8ce6546394`
