# Fidelity: Help › Update Mercury

The Update page as built (`/v2/update`), compared region by region with its design (C1302: one of
the eleven screens no walk touched). Update has no board: its sign-off (2026-10-02,
tests/signed_off_screens.py) is "reviewed IN USE: designed in docs/UPDATE.md, used on the host
repeatedly and corrected through C243, C244, C246, C268, C274, C279 and C285", so docs/UPDATE.md's
"How it works" (the preview's list, the confirm, "What it does not do") is its board. Read from
the page's shots (`tests/test_board_shots.py::test_unchecked_screens`, at 1280 and 390), on the
browser layout test's world: the host three commits behind, CI having passed the target, the
updater not installed in the test's folder (so four of the eleven checks do not pass), and a
running commit no repository holds (so whether a host step is owed cannot be read).
Compared 2026-12-29.
Templates compared: templates/v2/update.html, templates/v2/_update.html
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `da8f0411e7b0df27e0ef2016597e5030cefb83c1ab3106902fd48744695ee978`.
Compared again 2027-01-01 (C4738, what the browser run found): a modal is a card of its own, so the self-healing mark's and the known-noise modal's links come back inside them; the evidence pack's one link names its Build again section again; the Update card's one link moves into its head, drawn while a wait is in force, where beside Update it was hidden with it. No region moves further. Templates sha256 before: `41ecce9a2eb11300b686138d93b33863c4fb12466e98f4c9df326219adc495e7`.
Templates sha256: `8a5da2ffbc8e9a348b85cedf4aa223f972f6498a15d0f7efe3688f43102c8e54`

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | docs/UPDATE.md | Built | Verdict |
|---|---|---|---|
| Sidebar and title | the page Needs attention's Update… and Help › About open | Help current; "Update Mercury" and the (i); one line: CI decides what can run, a person decides when, the root-owned updater re-checks CI and rolls back a version that does not come up | **same** |
| The running commit and the target | "the running commit and the target: the NEWEST commit since the running one that CI passed" | "Update from <running> to <target>" heading the card, with the reader's age ("asked 2 min ago") | **same** |
| Check again | "Check again asks origin and CI now instead of at the reader's next run" | Check again beside the age | **same** |
| The commits between | "the commits between them" | What: "3 commits pushed and not running", one level down | **same** |
| Since when ahead | "since when origin/main has been ahead of the running commit" | "ahead since <when> (first seen by this reader, which asks every 60 s)" | **same** |
| CI's verdict for the target | "CI's verdict for the target, by nmas-deploy's own gate, naming which source passed it" | CI for the target: "passed", and which source said so | **same** |
| The confirm | "bound to a hash of what the preview showed… gated confirm, so a verified person is required" | "You are confirming as <person>."; Update to <target>, disabled while a check does not pass, with "Not now: 4 of 11 checks don't pass (…). Checks, below, says why."; How does this work? | **same** |
| The checks | the checkout clean, the updater installed as it must be, the host steps each "Done" | Checks, closed, "7 of 11 pass", "4 to look at" | **same** |
| What it does not do | "What it does not do" | What it does NOT do, closed, its one line beside it | **same** |
| A host step owed | "each Host-Step: trailer of the commits up to the target, a box per step" | when the commits cannot be read, a notice saying so and that it is not the same as none owed (this world's running commit is no commit) | **same** |
| Phone width | no drawing | the card's rows stacked, the confirm and its reason the screen's width, nothing past it | **same** |
