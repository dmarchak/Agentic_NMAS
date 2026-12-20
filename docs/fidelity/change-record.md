# Fidelity: a change record drafted in the deploy preview (2026-10-29)

Board: `ChangeRecordDraft.dc.html` (CR, 1440; the mockups canvas "NMAS v2 mockups", page
"PHASE8_PLAN 16.11 items 1 and 3", version 174), drawn 2026-10-28 and signed off under the
Phase 7 mode (docs/STANDING_APPROVAL_LOG.md, "Board CR"). Its grey notes are notes for the
builder; its page is r3 with a three-line program, the built page r2 with the deploy tests' lab.

Shots: `tests/test_board_shots.py::test_change_record` (2026-10-29 ~09:0x UTC; the board at 1440
and 390, the page at 1440, 1280 and 390), on tests/test_ai_change_record.py's world (r2's real
capture: `lldp run` and a dangerous `shutdown` on GigabitEthernet3 to send, the reason typed;
the provider's planted answer): `change-record-offered` (the card as Plan a deploy… opens it),
`change-record` (Draft a change record pressed in the page, the htmx request carrying the card's
form), `change-record-stale` (the residue line then ticked for removal, so the card is planned
again with another program). The states the shots do not reach (hosted AI off, each refusal)
are compared by the template and tests/test_ai_change_record.py, and the AI control's states by
`ai_controls_check.check_screen`; the draft is reached by tests/v2_context.py's `_change_record`.
Templates compared: templates/v2/_change_record.html, templates/v2/_deploy.html
Compared again 2026-11-07 (C2700), by the template: `_deploy.html` draws The program through
`_macros.html`'s `program_lines` (a guide per level before a nested line, docs/fidelity/device.md
says it); the Change record part, its place and its foot are unchanged, so no region below moved.
Templates sha256 before: `052c3c83b90fcb6632fae9efdb21d43e6af59ccc23bf9e023bbffcf791cec650`.
Compared again 2026-11-13 (the operator's approved rule, "money shown as $"): `_change_record.html` draws the drafting call's cost through the `usd` filter (`modules.money.usd`, an exact amount: four places when it is no whole number of cents, as before; cents alone otherwise). No element moves and no region's verdict moved; compared by the template's diff, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Money through one formatter"). Templates sha256 before: `b58af4ae7e61b63a5c6ae9be23ea66133157ff8e59bbec903d223d204c0aa3c1`.
Compared again 2026-12-03 (C4452 step 3 batch 1, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 1"): the record's scope says "Lines removed:" where it said "Removed (Mode B)". No control or region moves; the row below that quotes Mode B reads in the new words, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `20d5e91b9e2e54f8b8a512045735e093b6d7590e9196e266aa4d5cb105d59c41`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `9618e378e96242aaf4c3808f2c6abbeb86486e34ddc959f675a462fb8221aa61`.
Compared again 2026-12-03 (C4452 step 4 part 1, the fork only): the deploy card's Operands and Checks parts are one Details part (`op_details` in `_macros.html`, compared in device.md); the change record's own regions, drawn below the card's form, do not move. Templates sha256 before: `385cd996c28841d221e655dd56922e3b21b5c756ca603cc115b9ba6029d545f6`.
Compared again 2026-12-04 (C4452 step 7, the fork only; docs/STANDING_APPROVAL_LOG.md, "Board device-header"): words only: the deploy card's Persist hint reads "from the More menu" where it read "from the Actions menu", the device page's menu renamed. The change record's own regions do not move. Templates sha256 before: `bd46204b7bfc942ce5b616169da6f777db3007b5cdde39522add83dde7e8d4b3`.
Compared again 2026-12-09 (C2763): the Rollback plan says each line a rollback would leave on the device, `Left on the device by a rollback, not undone: <line>, since <its measurement>.`, beside the program it would send (or in place of "Nothing to undo" when it sends none); a line no board state reaches (a negation measured harmful on the device's platform), drawn in the part's own small type; every verdict stands. Templates sha256 before: `d0422dfa0501f39cb97955056521cf835512d68402e053371c2ba1ea6b15d393`.
Compared again 2026-12-15 (C3290, the viewer's zone): `_change_record.html`'s "Couldn't draft: …" draws the refusal's words through `times`, so a moment they say in UTC by name (the AI gateway's usage-limit refusal; `routes.v2.UTC_IN_WORDS`) reads in the viewer's zone by the one clock, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `7f44611dd6d3c0e1ffd3f5a2588fb805187c382adb97885ad2fc991a4c89fe03`.
Compared again 2026-12-16 (C4234, no register row in a screen's words): the Advisory (beta) badge's hover says the recorded cases have not been run on the pinned model without naming the plan's section. A hover's words only; nothing drawn moves and every verdict stands; compared by the template's diff. Templates sha256 before: `7ef47c6671068a4482c04f1a283a7ae0c27c0d831986e249f1c0f33f1f515ff8`.
Compared again 2026-12-18 (C4562, "Human-facing means human-readable"): words only: the drafting call's line names the model as people name it ("Claude Sonnet 5.5", the view's `model_words`), its id on hover, where it drew the id with the name on hover. No control or region moves; no region's verdict moved. Compared by the template's diff.
Compared again 2026-12-18 (C3163): `_deploy.html`'s running card draws its stepper as the deploy's stages (Planned, Checked, Sending, Verifying, Done), its steps one level down; the change record's own parts are untouched and every verdict here stands. The stepper's deviation is recorded in docs/fidelity/device.md and docs/STANDING_APPROVAL_LOG.md. Compared by the template's diff (one argument to `one_run`). Templates sha256 before: `a763c0fc5f4d5e22c3ecf44b4b079f5216c4447cef057cfbcc97d0fc127d80d9`.
Compared again 2026-12-20 (C3177: a deploy, restore or reload opened from History after it ended draws the same card from its own record, headed with the operation the record names, and without What next, which is for the person who has just pressed the button. A card reached as the run ends is unchanged. Compared by the template's diff and tests/test_history_opens_kept_runs.py, not by new shots.)
Compared again 2026-12-20 (Compared again 2026-12-20 (C60): on a run's result card, the Recorded part gains one muted line under its words, saying the device and its neighbours are watched for ten minutes after (log: C60: a run is watched for ten minutes, and its record says by what.). The preview and every other region are untouched; compared by the template's diff, the line in the same element and style as the card's other muted lines.)
Templates sha256: `31d746ffb2c2816b0b377567a07583cd2bfbf73285168f31a9e3b59f9f9fe56c`

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_change_record.html`, the draft's "trigger person
(<who>)" and the text Copy as text copies now name the person through the `people` filter, by
display name (the name the person set, else the part of their identity before the "@"), in the
same element and position; no region is added, removed or moved, and no other word changes.
Where the board draws an identity the built screen draws the name, a deviation logged once for
every screen (log: Display names: a person is drawn by display name on every screen). Every
other verdict stands.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is drawn | the deploy preview's part "Change record", between Checks and the confirm | the same part, after Checks and before the foot (outside the card's form, the draft's call carried by it with `form="deploy-form"`) | **same** |
| Offered (1) | the AI mark, "Draft a change record", the (i), and the line "One recorded AI call as you, from this preview's program (masked) and checks; sends nothing to r3, and Deploy below is unchanged by it." | the mark (the AI controls' one hover: the task, its pinned model and its cap), the button, the (i), and "One recorded AI call as you, from this preview's shape and checks: no configuration value leaves Mercury. It sends nothing to r2, and Deploy below is unchanged by it." | **deviation** (log: Board CR built: the model is sent the program's shape, never the program) |
| Drafting | busy on itself, "Drafting…" | the same (`op-busy`) | **same** |
| The draft's head | "DRAFT by AI", "Change record: r3, deploy committed intent"; trigger person (who), the model and the call's cost, "this call in History" | the same, and "Advisory (beta)" beside the chip | **deviation** (log: Board CR built: the draft is labelled Advisory (beta) beside DRAFT by AI) |
| Summary (AI) | the model's sentence | the model's words, marked AI | **same** |
| Scope (Mercury) | 1 device, its platform, the interfaces, the intent file and commit | 1 device, its platform, the interfaces, the intent commit, the lines removed (Mode B); the network on hover | **deviation** (log: Board CR built: every fact the draft carries is drawn) |
| Risk (Mercury, AI) | the level chip, "Mercury's rule: …" naming the line needing a reason, removals, protocols; the model's reading | the same chip and rule (its counts and the line, "1 interface shut" when one is), the model's reading under it | **same** |
| Implementation (Mercury) | program hash, the line count, merge-only, "the lines copied from the program, never from the model", the stated reason | the same, the program's lines in a block as the preview draws them, each stated reason | **same** |
| Verification (Mercury) | FULL or QUICK and what is watched | the scope and why, its management families, each derived effect, each verify check with when it reads | **deviation** (log: Board CR built: every fact the draft carries is drawn) |
| Rollback plan (Mercury) | "On a failed Verify, Mercury undoes what landed…", the rollback's lines, the manual back-out through the golden | the same: the lines from `deploy.rollback_commands` over the program and the captured configuration, masked; the golden's commit now | **same** |
| Window and approver | "[your change window] · [your approver]: Mercury does not know these" | the same words | **same** |
| Status | "A draft for program …, not reviewed by anyone. It is not the change", Copy as text, Download (.md), AI Draft again | the same, and "What left Mercury: the program's shape in keywords, N section(s)…" (the shape on hover); Was this right? under the draft | **deviation** (log: Board CR built: every fact the draft carries is drawn) |
| Stale (3) | the notice naming both hashes, "Its Implementation and Rollback plan no longer match", Draft again; "a reason typed, a removal ticked" move it | the notice and Draft again as drawn, the old draft kept muted below; a ticked removal marks it at once (shot `change-record-stale`); a typed reason at the card's next re-plan | **deviation** (log: Board CR built: a stale draft stays drawn, muted, under its notice; a typed reason marks it stale only at the next re-plan) |
| Hosted AI cannot answer (4) | the control disabled, "Not available now: hosted AI is off for this installation." | the AI controls' one state, each kind (tests/test_ai_change_record.py through `check_screen`); the preview's reason box and Deploy drawn as ever | **same** |
| Refused by Mercury's check (5) | "Couldn't draft: the answer named no shutdown on GigabitEthernet3, which the program does not touch." The call is in History | "Couldn't draft: the answer named GigabitEthernet1, which the program does not touch. The call is in History."; another device and a quoted line likewise; an interface or device the preview's checks name is allowed | **deviation** (log: Board CR built: the words may name what the preview's own checks name) |
| The foot | "Bound to program …: if r3 or its intent moves before you confirm, nothing is sent. The change record is not part of what you confirm." Deploy | the same sentence added to the card's note; Deploy bound to the same hash with or without a draft (tests/test_ai_change_record.py) | **same** |
| After the confirm: the receipt | the receipt names the draft's call drawn for the confirmed program's hash | not built: the receipt names no draft | **later** (PHASE8_PLAN 16.11 item 3's receipt link, a register row to open) |
| A batch's one record | "drawn only on the deploy preview of one device or a batch (one record for the batch…)" | the device page's deploy card only; the batch preview draws no control | **later** (PHASE8_PLAN 16.11 item 3 on the batch preview, a register row to open) |
| Phone | the parts and the draft's sections stack, the buttons wrap | the same (CSS at 900 px; shot `change-record-page-390`) | **same** |

Compared again 2026-12-07 (C2842): `_deploy.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `288e3124274103dac081da7fbd14c70e21425e00772d56c9810edce811836563`.
