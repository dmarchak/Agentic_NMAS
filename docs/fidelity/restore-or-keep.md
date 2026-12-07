# Fidelity: Restore intent's card and the Overview's action (C4469, slice 3)

Restore intent as built, compared region by region with its board. Read from the HTML
tests/test_restore_intent_v2.py draws through the real app (the device page on test_capture's
lab: r2's real captured configuration and committed intent, the preview's reads the real
captures tests/test_restore_intent.py uses, r2 departing by one line), not from shots: no board
shot plants a Restore job yet. The Overview's action is compared here; the rest of the Overview
is tab-overview.md's.

Board: docs/boards/restore-or-keep.html (A, the Overview with a departure and the two actions;
B to D, Keep device; E, Restore intent's preview; F, the path without configure replace; G, the
run and its two ends; H, at intent; I, the incident card), signed off 2026-12-06 under the Phase
7 mode and amended to Restore's measurements the same day (docs/STANDING_APPROVAL_LOG.md, "Board
restore-or-keep"). Compared 2026-12-06.
Templates compared: templates/v2/_restore_intent.html
Templates sha256: `c849584d61ec3d0651298776373f77559cc8a7d5415adec2c98f62578bf5a905`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later**.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Restore intent… (A) | under Intent against what it runs where the device departs, busy on itself ("Opening…"), its How does this work? beside it, one line saying what it does | the same, in the Intent section where its check departs (warn or danger); none where it matches or is not known | **same** |
| Keep device… (A) | beside Restore intent…, drawn alike | not built: Keep's screen is the design note's item 3 and 4 | **later** (item 3's screen, Keep device) |
| The lines one level down (A) | "The 6 lines, both directions, masked", folded under the Intent row | the Intent row as it draws today, its lines inline; the preview draws the replace's own lines | **later** (item 4, the screen's Overview diff) |
| Where the preview opens (E) | a modal anchored to the action, the page faded behind | the device page's operation card in place of the tab, as Reload's and every device operation's, Cancel returning to the tab | **deviation** (log: Restore intent's preview is the device page's operation card) |
| What changes on the device (E) | `-` removed, `+` given, masked; the counts; the printed defaults named as not a difference | the same, from the Intent check's own comparison, every line (never the check's first 20); open up to 20 lines, folded to its count past them; each class's reason under it | **same** |
| The file (E) | folded, "The file edge1 is given, 212 lines, masked:" and its name | the same words, its line count and its name on the device's default file system | **same** |
| In order (E) | every step, each device command exact, the rollback and the record | the same, the module's own `steps` (the hold and the read again first, then the rollback file, the fetch, the replace with its timer, verify, the rollback line, the record) | **same** |
| What survives (E) | the removed lines in the golden by its commit and in the running configuration read before, in History; Keep device… named | the removed lines in the earlier saved configs in History and in the rollback file kept on the device while it is not back; no commit named, Keep not named | **deviation** (log: Restore intent's preview is the device page's operation card) |
| The checks (E) | four pass rows, one "this restore", three "at confirm" | the module's nine checks by name with what each compared (pass, fail, at confirm), a tenth failing where it cannot be compared with its intent, and the verified person, under Details, folded to their count and open while one fails | **deviation** (log: Restore intent's preview is the device page's operation card) |
| The reason (E) | "Why restore edge1? (recorded with the restore)" | the same words, required | **same** |
| What the confirm binds (E) | "Bound to restore <fingerprint>: the file, the golden it was compared with and intent's version" | "Bound to restore <fingerprint>: the file, what <device> runs, intent's version and how the file travels" (the fingerprint binds the running read, not a golden, since the review's M3) | **same** |
| Cancel and the confirm (E) | Cancel; "Restore edge1 to its intent", busy "Starting the restore…" | the same words; the confirm in the danger colour, as Reload's | **same** |
| Running (G1) | the one stepper in the Intent section, five stages (Planned, Copying the file, Replacing, Checking, Done), neither action shown | the one stepper in the card, the run's four declared steps (Rollback file, Fetch the file, Replace, Verify), each noted as it begins; the card holds no action while it runs | **deviation** (log: Restore intent's preview is the device page's operation card) |
| Verified (G2) | the row reads matches; "Restored, verified at 14:07: … by Sam. Open the run · Its receipt · <golden>" | the chip "Restored, verified at intent" in green (amber "Restored, NOT recorded" when its receipt or saved config was not written), the run's words, its steps with when each began, the receipt's id and the new saved config's commit; the Overview's row reads matches once the run announces | **deviation** (log: Restore intent's preview is the device page's operation card) |
| Rolled back (G3) | the one failure said once, what the rollback achieved, both actions back | the chip in amber (rolled back) or red (NOT rolled back, or not verified), the run's words saying what the rollback achieved, the kept rollback file named, Read it again | **deviation** (log: Restore intent's preview is the device page's operation card) |
| No configure replace (F) | the file to startup and a reload, its window first | not built: no managed platform lacks configure replace (C4468) | **later** (C4468, a platform without configure replace) |
| At intent (H) | at intent, printed defaults only: neither action | the Overview offers nothing where the check matches; a preview read at intent says "is at its intent: there is nothing to restore" and offers no confirm | **same** |
| The incident card (I) | the choice on a departure's incident card | not built | **later** (item 4, the incident card's buttons) |

Compared again 2026-12-07 (C4478): under What changes, one quiet line names what the file keeps as the device holds it, because intent cannot hold it ("Kept as <device> holds them, since intent cannot hold them: <each block's header>"), drawn wherever the device holds any. The board's E draws no such line, since its file was only intent's render. Compared by the template's diff and the HTML tests/test_restore_intent_v2.py draws, not by new shots: **deviation** (log: Board restore-or-keep: what the file keeps from the device named). Every other verdict stands. Templates sha256 before: `782744684946140fcaee593e4082756e673998cdc99565879f8e670bd5738896`.
