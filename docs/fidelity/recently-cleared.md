# Fidelity: Recently cleared

Needs attention's rows that went away, and which rows were open at a moment (C1319, C2703), as
built, compared region by region with board recently-cleared
(docs/boards/recently-cleared.html, artboards A to D), drawn and self-signed under the Phase 7
mode (docs/STANDING_APPROVAL_LOG.md, "Board recently-cleared"). Read from shots of the board
and the page side by side, in the same headless Firefox
(`tests/test_board_shots.py::test_recently_cleared`: the page at 1280, the page with a moment
picked, dark, and at 390), in the landing walk's world (`_landing_world`) with a record planted
by `tests/test_attention_cleared.py`'s `plant`: three rows cleared, one by each way (resolved,
by time, acknowledged with its reason), one that turned from warning to critical before it
cleared, and one still open. Compared 2026-12-30.
Templates compared: templates/v2/attention_cleared.html, templates/v2/_attention_cleared.html
Templates sha256: `4019f910978f7f2a5de91d54e42aa2a93040864a8de596a7a209779901e3b414`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The heading (A) | "Recently cleared" with How does this work?, and one sentence under it | the same words; How does this work? is the (i) at the heading's right, as on every page (`doc_head`, `info('recently-cleared')`), not a link at the end of the sentence | **same** |
| The head line (A) | "Last 24 hours 12 rows cleared", then "sighted 20 s ago" at the right | the same, the range's words bold, the count muted, the age by `stamp` with the record's last sighting on its hover; "matching" is added when a level or search narrows it | **same** |
| The counts (A) | 8 resolved, 3 by time, 1 acknowledged, each with a muted gloss ("its source read clean") | the three counts, number bold then its word; the gloss is each group's own heading line below, so each fact is said once | **deviation** (log: Board recently-cleared) |
| The filters (A) | Range (24 hours, 7 days, 30 days all kept), Level (Every level, Critical, Warning), Search | the same three in one GET form with Show; Level also offers Unknown, a level Needs attention draws | **same** |
| The groups (A) | Resolved, By time, Acknowledged, each a closable group with its count and why, the first open | the same (`details`, the first open, the group asked for by Show them open too) | **same** |
| A cleared row (A) | its level, what, its source, its device, came, cleared and how long it lasted | the same, in one grid row; the level is drawn as Needs attention's own rows draw it (the word in its level's colour, `.att-level`), where the board drew a pill; its hover lists its changes ("Warning to Critical at …") | **same** |
| An acknowledged row (A) | in Acknowledged, folded | the row says "Acknowledged by <who>: <reason>" under its words, from the record | **same** |
| More rows (A) | "5 more Show them" under a group's first rows | the same, past 20 rows; a group opened by Show them draws up to 500 and says how many older stay hidden | **same** |
| Open at a moment (B) | a time in the viewer's zone and Show; "3 rows were open at 09:42 · 1 critical, 2 warning", then each row | the same; a time the form cannot read is refused in place naming the text and the form it reads | **same** |
| A level not known (B) | "Not known" in the level's place for a row opened before its level was kept | the same, its hover saying why; the count line adds "N at a level not known" | **same** |
| Before the record (B) | not drawn | a moment before the record's first sighting says so, with that sighting's time: nothing before it was kept | **deviation** (log: Board recently-cleared) |
| Nothing sighted yet (C) | a muted notice: the record fills itself from its first assembly | the same | **same** |
| Unreadable (C) | a warning naming the error; no cleared row shown; kept aside, a new one started | the same | **same** |
| Dropped rows (C) | "Showing the last 30 days, the whole record: 214 older cleared rows were dropped" | the same, under the filters when the whole record is shown | **same** |
| The phone (D) | the counts stacked, each row on two lines | at 390 the counts stack, and each row draws its level and words on one line, its device and times on the next (the 640 px rule); the filters wrap two to a line | **same** |
| Dark | not drawn | the theme's tokens | **same** |
| Live | not drawn | the region redraws itself on Needs attention's announcement (`nmas:attention`), its filters and moment kept | **same** |
