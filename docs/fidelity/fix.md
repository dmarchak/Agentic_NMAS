# Fidelity: a fix's own page (2026-11-18)

Boards: `docs/boards/fix-bpdu-guard.html` (artboards 1 and 2: the page as it opens and Run…
pressed; approved by the operator 2026-11-16 with six changes, C3849 pieces 3 and 4; Delete…
and Restore… inside How it runs by the operator's decision the same day) and
`docs/boards/fix-manual-controls.html` (screens 1 and 3: Run on an open incident, Edit… in the
Contents fold; approved 2026-11-16 with two corrections). The page was built in skip mode
(a61bb071, da740aa1, fc937efe, 74303566, 0d669827, 639a6b1f) and is compared here for the first
time, by the skip-mode debt pass (docs/FAST_LANE_DEBT.md).

Shots: the debt pass's own (an untracked shot beside tests/test_board_shots.py, its shots in the
operator's debt folder), on the heal's lab with the BPDU guard fix saved in Dry run from a
verified run (tests/test_saved_plans.py's match and fills): `debt-fix` at 1280 and 390 beside
`debt-fix-board` (fix-bpdu-guard.html whole at 1280 and 390); `debt-fix-set-automatic` at 1280
and 390 (How it runs opened, Set Automatic… and Delete… open) beside
`debt-fix-set-automatic-board` (fix-manual-controls.html whole); `debt-fix-run` at 1280 and 390
(Run… pressed); `debt-fix-edit` at 1280 (Edit… pressed); `debt-fix-builtin` at 1280 (the
built-in errdisable-recover's page). The shots' world holds no committed intent, so Run…'s card
says why it cannot offer a port; its layout is what is compared.
Templates compared: templates/v2/fix.html, templates/v2/_fix_how.html, templates/v2/_fix_run.html, templates/v2/_fix_contents.html, templates/v2/_fix_form.html
Compared again 2026-11-24 (C3860, the operator's review of 2026-11-16): Run… on a fix that
matches no open incident draws one plain message, "No open incident needs this fix right now.",
with "Or choose a device and interface…" (board fix-manual-controls screen 1's own link) and
Close, where it drew that line above a device and interface form; the region is the same card,
narrower in what it holds, as the operator asked, no deviation to log. Compared by the
template's diff and tests/test_fixes_routes_rights.py's browser case, not by new shots.
Templates sha256 before: `3854a50b173d38410725a4952003eb9d9bb18c178bcdfb494ffc6292a6a8d592`.
Compared again 2026-11-25 (C4261): Set Automatic…'s form draws one more line under its verified
run, what it runs on now ("Set Automatic runs it now on N open incidents, on <devices>", or
"It runs on no open incident now"), with the digest its press is bound to as a hidden field.
The board drew the form with no such line: a deviation, logged (docs/STANDING_APPROVAL_LOG.md,
"Promote and Set Automatic name what they run on (C4261)"). No other region moved. Compared by
the template's diff and tests/test_fixes_routes_rights.py's Set Automatic tests, not by new
shots. Templates sha256 before:
`6846e56e47df66e3f90eced5797956d98cca3ae1b43c660c784a527e2e96095e`.
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`b44713e5451132ece10d4766ab9d922f9de525739b0abde295d00a0a8a383e07`.
Compared again 2026-11-27 (C4304, the fix choice, board docs/boards/fix-choice.html): How it
runs draws one muted line where Set Automatic… is never offered, "Set Automatic… is not
offered: <name> matches any port (its match names no port role), so it stays Manual: …" (a
deviation from board fix-bpdu-guard, logged: "A fix's page says why Set Automatic… is not
offered for a fix matching any port"); and Set Automatic's verified-run line says what the fix
would then do by itself in the incident card's words (`fix_page.automatic_form`'s *then*), the
same fact, one wording. No other region moves. Compared by the template's diff and
tests/test_fix_choice.py, not by new shots. Templates sha256 before:
`239a207f452d8a6ba63ca4fa3be3f6ba434e58da467d5dd76bca83bbb6285f3f`.
Compared again 2026-11-29 (C4366, the operator's ruling of 2026-11-29, replacing 2026-11-28's
access-only rule): the muted "Set Automatic… is not offered" line is gone, since every matched
fix's How it runs offers Set Automatic…; for a fix whose match is not access ports its form
draws one more line under what it runs on, "The risk: It runs by itself on <scope>, not only
access ports, so on uplinks too: …; making it Automatic, you accept that risk.", its digest a
hidden field the press sends (a deviation from board fix-bpdu-guard, logged: "Set Automatic…
states the risk its press accepts for a fix that is not access ports"). No other region moves.
Compared by the template's diff and tests/test_fix_choice.py, not by new shots. Templates
sha256 before: `ba0a17635648de11b61f1395be13684dab7a011e2faadfa10060ae335c504a69`.
Compared again 2026-11-29 (C4385, the operator's walk, step 8): How it runs draws one row of
buttons under the modes' list, Set Dry run and Set Manual only for each mode the fix is not in
(Dry run only for a fix with a match), each one press with its (i), the reason drawn under
them for a viewer without the self-healing right; Set Automatic… is unchanged below (a
deviation from board fix-bpdu-guard, logged: "A fix's How it runs offers every mode it is not
in"). No other region moves. Compared by the template's diff and tests/test_fix_mode_lower.py
and tests/test_confirm_buttons_drawn.py, not by new shots. Templates sha256 before:
`6e5a1e896368b7e8a533abac9e16cbec1db7ae095b8a7001ba6c58d4c4b28ee8`.
Compared again 2026-12-18 (C3543, "a title is a summary of at most 70 characters"): a built-in command plan's name, the h1, is its words' first clause cut at the first colon or bracket (`command_plan.name_of`), where it was cut at the colon only, so one plan's h1 ran to 136 characters past its one-line ellipsis; the sentence it summarises is on the h1's hover. The BLUF card keeps its three one-line rows (R5); no region moves; no region's verdict moved. Compared by the template's diff (tests/test_fixes_page.py `test_a_built_in_plan_s_name_is_a_summary_and_its_page_leads_with_it`).
Compared again 2026-12-20 (C3849 (2026-12-20): `_fix_how.html` gains the sharing line and its one press, under the modes.)
Compared again 2026-12-20 (C3849 (2026-12-20): `_fix_how.html` gains the sharing line and its one press, under the modes.)
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work ("Starting the run…"; tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `8196816823614ab34985143ca73c009e4e84f0caa5b16f277e815dd5a9e29eb0`.
Compared again 2026-12-25 (C1102): each submit button of this screen's GET forms (the form's Remove and Add a line…) is busy on itself while its answer is out, with its own busy words ("Removing…", "Adding a line…"; tests/test_v2_busy_on_itself.py `test_c1102_every_get_form_s_submit_declares_its_busy_words`); busy words show only while an answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `1d643678296289a9d3b4ff5f206f4e0faa15dc3068b73d02527b0c8db517633a`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `0b53b62754f6d5b4adfa887d5b9a3db07899e81dd3816b51598894362f018fde`.
Compared again 2027-01-01 (C4738, the moved links wrapped): a link moved into a card's head sits in its own `card-head-how` span, and one heading a card's rows or controls (a DHCP section's, an SDN responses card's, the coverage legend's, the NetBox tab's limits line, the re-apply statement, the save result's heading) in a `how-head` span, where the browser reads it as a head's link, not as the control beside it. Nothing moves on the screen. Templates sha256 before: `0c998955870ff75edffbe0dd06c6a11d4cdf7008f4b33ea73ab8eb6d3fd9bd43`.
Templates sha256: `36085c91f468914b92b7414f403a00e683be85ef125a8d8ad8d1ca99ca23acad`

Compared again 2026-11-18 (the skip-mode debt's carried-fields pass, 67b90db3): in
`_fix_run.html` the Run button posts to `c.post.url`, which `fix_page.run_card` builds with
`url_for` from the endpoint and arguments the template named before. The info mark's hover
names the whole hash (`pv.hash`) where it named its short form, and the button's own hover still
names the short form. Nothing drawn moves: no element, no words on the page, and no region's
verdict below changes. This was compared by the template's diff, not from new shots. Templates
sha256 before: `6287387518bd3753b23e7d1bbf84632402c46be2c765abc08812093dbfab9445`.

Checked by tests/test_board_fidelity.py since 8e954585 (`"fix.html": "fix.md"` in `RECORDS`).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Breadcrumb | Fixes / Saved / <the fix's name> | the same, Built-in or Deleted for those | **same** |
| The BLUF card | its name and (i), "Recovers …" (what it fixes), the mode's badge and how it runs with its record ("4 runs, all verified"), Run… and its (i), "Saved from incident hi-0412" | the same lines: "Fixes: a switch port err-disabled by BPDU guard, on an access port", Dry run "records what it would do on a matching incident and changes nothing by itself · version 1 · no run recorded", Run…; the saved-from link drawn when the fix was saved from an incident (the shots' fix was saved from a run alone) | **same** |
| The folds | Contents, Origin, Record, How it runs, each folded (artboard 1 draws two open to show what they hold) | the same four, folded | **same** |
| Contents | what it sends in config mode, never saved, as a code block; the parameter said; Checks before; Verifies after | the same, headed "Contents · version 1" (its version, fix-manual-controls screen 3) | **same** |
| Edit… (fix-manual-controls screen 3) | inside Contents: the form in place, "Saved in place (same version)" (name, description, the match) and "A change here saves version 2" (lines, checks, verifies), Save as version 2 and Cancel | the same sections in place in the fold, "Contents · version 1, editing"; the button reads Save until a change makes it a new version | **same** |
| Origin | folded: where it was saved from | the same | **same** |
| Record | one line a run, numbered, its outcome and verify, Open the run; dry-run records counted | the same, "Record · no run recorded" with none | **same** |
| How it runs | the ways a fix runs, this one's marked; what changed it and when; Delete… and Restore… inside it (screen 3) | the same: Automatic, Dry run, Manual only, the fix's marked "(this fix)", Changed; What its checks cannot prove on a port that is down; Delete… with its reason and Delete this fix | **same** |
| Set Automatic… (in How it runs) | not drawn: fix-manual-controls says in words that a fix "can be set Automatic only after its first verified run (the self-healing right)" | a fold inside How it runs: "Version 1 verified on run 2ede0478, Nov 15 03:00. Automatic, it runs by itself on a matching incident while Default's self-healing is in Auto, on your standing approval of this version's plan.", Set Automatic and its (i); "Not yet: <why>" and the button disabled before a verified run; the right a viewer lacks said beside it | **deviation** (log: A fix's Set Automatic…, a control no board draws) |
| Run… (artboard 2, fix-manual-controls screen 1) | the card in place under the BLUF, before the folds: Run on an open incident (each matching incident a choice), Or choose a device and interface…, the program as it will be sent, Checks first, Then verifies, Run on <device> <port> and Cancel | the card in the same place, "Run this fix"; when nothing can be offered it says why with Close (shot `debt-fix-run`: no committed intent in the shots' world) | **same** |
| A built-in's page | not drawn | read-only: no Edit…, How it runs says how it runs from code and the network's settings; a built-in command plan has Run… (the operator, 2026-11-17) | **same** (the board's own words: "A built-in fix is read-only") |
| Phone | not drawn | the folds stack full width; Run…'s card the same | **same** |

**Compared again 2026-11-25 (C3859, the operator, 2026-11-16: "on the fix page, Delete as a
visible secondary button, not hidden inside the How it runs fold"):** by the template diff, not
by new shots. In `_fix_how.html`, Delete… (Restore… for a deleted fix) leaves the How it runs
fold: under it, in the same card, a secondary button opening the same reasoned confirm, its
words, rights and answer unchanged. It opens by itself when the page is opened from a Fixes
row's Delete… (`?delete=1`).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Delete… (C3859) | board fix-bpdu-guard's How it runs fold held Delete… | a visible secondary button under the fold, the same confirm | **deviation** (log: C3859 Delete… visible on the fix page and on each Fixes row) |

Compared again 2026-12-07 (C2842): `_fix_run.html`, `_fix_form.html` draw each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `ba290b77ed4f0d110e9b2f39bc7dce2d946e2d62872b0ef76dc7bf773563eb88`.

**Compared again 2026-12-20 (C3849, the operator, 2026-11-16: "sharing to all networks as an
option, off by default"):** by the template diff, not by new shots. In `_fix_how.html`, under the
modes, one line says which networks may run the fix, with one button beside it.

| Region | Board | Built | Verdict |
|---|---|---|---|
| Who may run it (C3849) | the network the fix was saved on, in Origin; no control | one line under the modes and Share with every network, or Stop sharing; on another network neither, nor any mode, Edit… or Delete… | **deviation** (log: C3849: a fix's How it runs shares it with every network.) |
