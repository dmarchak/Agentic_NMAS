# Fidelity: A plan of operations (the plan engine's page and card)

The plan engine's page (`templates/v2/plan.html`) and its card (`templates/v2/_plan_card.html`),
compared region by region with the plan card's board, drafted for the review sitting and
self-signed under the Phase 7 operating mode (the build's board draft, `board_plan_card.md`;
logged in docs/STANDING_APPROVAL_LOG.md, C3648). Compared 2026-11-14 by the templates and the
pages tests/test_plan_engine.py and tests/v2_context.py's `_plans` draw (each state: refused,
the preview, running, a job that ended with no record, the result), not by shots: the board is
words, not an artboard. The page is the frame around the same card the toolbar assistant's
panel draws in place.
Templates compared: templates/v2/plan.html, templates/v2/_plan_card.html

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Page head | (the board's card is in the panel; the page is the frame around it) | the plan's title ("Describe the link"; "A plan of operations" only when neither its record nor its preview names one), the browser tab the same, since 93120b2f | **deviation** (log: A plan's own page is titled by its plan and names its devices) |
| Help | How does this work? beside the action | How this works in the head, and How does this work? beside Approve | **same** |
| Page lead | (none on the board) | "On <network>: each step through its own operation, in order, approved once."; once its steps name devices, "On edge1, edge2, network Default: …" | **deviation** (log: A plan's own page is titled by its plan and names its devices) |
| The preview's lead | "<title>." and the plan's words: N steps, in order, stopping at the first that does not pass, nothing retried | the same, "<title>, on <network>." | **same** |
| The steps | an ordered list, one line a step: its words, its own preview's title and change, what it does not do muted | the same (the plan's program, not progress: `plan-program`) | **same** |
| The hash line | faint: "The plan is bound to <hash>: if any step's own preview moves before you approve, nothing runs." | the same | **same** |
| The reason | at least three words, recorded with your name | the same | **same** |
| Approve | primary, busy on itself ("Starting…"), named for the work | "Approve the plan on <network>: <title>", busy on itself | **same** |
| Refused | danger notice "This plan is not offered: <why>", no button | the same, the words masked | **same** |
| Not run | danger "Not run: <why>" above the preview, the reason kept | the same, the words masked | **same** |
| Running | "Running the plan: <title>", redrawing itself on the run's announcement | "Running the plan: <title>, on <its devices>." (since 93120b2f no "This answer updates…"), redrawn on the run's and the device's progress, and once the run has kept its steps the incident card's stepper (`_inc_step.html`, `fixit.progress.plan_lines`; the operator's decision 7, 2026-11-18: "`_inc_step.html` is THE stepper" for plan runs): each step numbered, done ticked with its seconds, the running one live, the rest waiting | **deviation**, THE stepper, tests/test_one_stepper.py (log: The plan card's steps on THE stepper), and for the stepper it is drawn on, "A plan's run on the incident card's stepper" |
| A job with no record | (not on the board) | danger "The plan's job ended without a record: <why>", the redraw stopped | **same** (the review's addition: a run is never drawn running for ever) |
| The outcome | first, in its level: muted done, danger stopped | the same, and warning for a plan that passed and leaves its own approval (Add a device by ZTP), never green | **same** |
| The steps' ends | each step done, failed or did not run, with its own words | on the incident card's stepper (`_inc_step.html`, since 93120b2f, where it was `run_stepper`): one plain line a step, "✓ Set edge1 Gi1's description: step 1 of 2" done, "… step 2 of 2 not run" muted for a step after the stop, a failed step in its level with its own words (shot `debt-plan-result`) | **deviation**, THE stepper (log: The plan card's steps on THE stepper), and for the stepper it is drawn on, "A plan's run on the incident card's stepper" |
| What each step does (93120b2f) | not drawn | collapsed under the steps while running and in the result: each step's words and its device, and the lines its own run sent (masked) as a code block, else its parameters | **deviation** (log: A plan's own page is titled by its plan and names its devices) |
| The record line | who approved, when, the reason, the hash | the same | **same** |

Compared again 2026-11-14 when the run's steps moved onto THE stepper (CI #1720's
tests/test_one_stepper.py): the Running and The steps' ends regions.

Compared again 2026-11-14 (C3725, "everything the hash binds is shown in the preview"): one
region added under the hash line, collapsed, **What its hash binds** (the network, the plan,
each parameter, each step's operation and parameters, what its preview found, its own hash and
the plan's), drawn from the same hash's arguments (`plan_engine.bound_rows`); no other region
moves. Compared by the template diff and the card tests/test_plan_binds_drawn.py and
tests/v2_context.py's `_plans` draw, not by new shots. Templates sha256 before:
`75f51171da732c58aaa3b4208983f6b15bf2220f7f693b5c87e02d50dde9beaa`.

| Region | Board | Built | Verdict |
|---|---|---|---|
| What its hash binds (C3725) | (not on the board: the board draws the hash line alone) | collapsed under the hash line, one row a bound value, keys by their words, before Approve | **deviation** (log: Plan previews: what the hash binds) |

Compared again 2026-11-18 (the skip-mode debt, docs/FAST_LANE_DEBT.md; 93120b2f, "a plan's run is drawn on its incident's card, plain and numbered", and the operator's decision 7 of 2026-11-18): first shots of this page (the debt pass's `debt-plan-preview` and `debt-plan-result` at 1280 and 390, on the heal's lab with tests/v2_context.py's `_plans` preview of two steps planted and a run stopped at step 2 kept as its record), read region by region against this record's verdicts and the board's words. Moved: the page head and lead (the plan's title and its devices), Running and The steps' ends (the incident card's stepper, `_inc_step.html`, where they were on `run_stepper`), and one region added, What each step does; the preview's regions, Refused, Not run, A job with no record, The outcome and The record line stand. The board is words (`board_plan_card.md`), not an artboard, so there is no board shot. In progress reopens a run that is an incident's on its incident's card, not here (`plan_engine.run_page`). Logged (docs/STANDING_APPROVAL_LOG.md, "A plan's own page is titled by its plan and names its devices" and "A plan's run on the incident card's stepper"). Templates sha256 before: `3aab0145aed845b7a87f7c843ac13dd0fc79663749eebfce10463be4ec72af1a`.

Compared again 2026-11-24 (C3651): a run whose record says running and whose job this server
does not know (never started here, expired, or a restart mid-run) draws "Not known to be
running: its job … is not known to Mercury now …" in the running state's place, its redraw
stopped, beside the existing "ended without a record" notice; no element moves; compared by
the template's diff and tests/test_plan_engine.py, not by new shots; logged once
(docs/STANDING_APPROVAL_LOG.md, "C3651: a plan whose job is not known"). Templates sha256 before: `d63bddda8507cfe12625a33cfcf12557d3ceae7ba507df48bd3b1ff4f05ca0ff`.
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`db48627a1b7ac635d498166de8abd21af87aa3352f9bebe1fcfbfd57e796d317`.
Compared again 2026-11-27 (Stage 5 step 6, the survey's plan preview line): opened with no plan named, the card says "No plan was chosen: a plan starts from the page it acts on (a discovered device on Onboard, a link on Topology, a reservation on DHCP, or an incident's fix)." as the page's sentence, in place of the red "This plan is not offered: a plan is one of Mercury's (add-ztp-device, …), and '' was named"; a named plan the engine refuses is drawn as before. Shot at 1366. Templates sha256 before:
`14dfc0c27ffb987d7a4c00c74006d1fac4aa293936e3b6dfa5bfa3c831c214a8`.
Compared again 2026-11-28 (the assistant as a senior engineer: a change's plan presented in its conversation, board assistant-chat F): the card's id is the one its request names (`plans_v2.card_id`: `plan-card`, or `plan-card-<the answer's call>` in the assistant's conversation, which may draw several cards), and its Approve, its form, its reason's label, its What its hash binds and its running redraw are keyed by that id, so each card's Approve swaps its own card. Drawn with no card named, the page's markup is as it was. No region moves; every verdict stands; compared by the template's diff and tests/test_assistant_engineer.py, not by new shots. Templates sha256 before: `418ca3715a0e5a6be4222f5b8d757b29d63753ec87f7f0db7567f368c1d8c12d`.
Compared again 2026-11-28 (the review of C4329): a running card's redraw names its run and job, never the plan's parameters (a long change's would pass the access proxy's address limit); nothing drawn moves and every verdict stands. Templates sha256 before: `7cbb9e409f2c520fe31a103690e86e48a6194d414dd677be65efaadbed05e776`.
Compared again 2026-11-29 (board assistant-chat I and J, the operator's order of that day: a confidence score on every answer; re-evaluate a plan on another model): the chat's card only (asked by its answer's id with its own card id, `plans_v2._asked`) draws the answer's confidence between the steps and the hash line, "the same steps as the plan above" in the hash line of an answer asked again whose plan is the first's, and Ask another model… under Approve (compared in docs/fidelity/assistant-chat.md, regions I and J, by shots); the plan's own page, and a card asked with no answer, draw neither, and the preview, the hash, the reason and Approve are unchanged (the reason's form also carries the answer's id, so a refusal redraws the card as the chat drew it). Templates sha256 before: `cae90648b49c4a13f8ae0082831179b909adabe9fd2d11539226f507ba39caa8`.
Compared again 2026-11-29 (the full gate): the chat card's Ask another model… carries the AI mark before its button and the AI control's reason under its row (an AI control's press, tests/test_ai_controls.py; compared in docs/fidelity/assistant-chat.md, region I). The plan's own part of the card is unchanged and every verdict stands. Templates sha256 before: `9b719be6c8954e4bacbf8c869c95a931771c5d5482b246a4d2b495352d154bbd`.
Compared again 2026-11-29 (C4386, the operator's walk, step 6: "rewrite the 'This plan is not offered' refusals in plain words, leading with the reason and what to do … with the technical detail behind Details"): the Refused region leads with the reason and what to do in a person's words ("Mercury won't do this: Loopback0 carries <address>, the address Mercury reaches r2 on, so shutting it would cut Mercury off from r2. Change the management path from another route first."), the step's own words behind Details; a refusal with no plain words of its own keeps "This plan is not offered" and its words (a deviation from the board's "This plan is not offered: <why>", logged: "A plan card's refusal leads with the reason in plain words"). No other region moves. Compared by the template's diff and tests/test_plan_refusal_plain.py, not by shots. Templates sha256 before: `a07161cebb7fa3a5aa0411681d5484b245fdff74e74f2a930146f937619d6720`.
Compared again 2026-12-01 (C4411, the operator: "present intent changes as a diff"): an intent-edit step draws its change as a diff under the step's line (each path, then the lines removed in red and added in green, and how many stay; a single value as its old and new), in the same `op-diff` block DHCP's previews draw, where it said "path from [the whole list] to [the whole list]" cut at 80 characters. The board draws a step as one line of words; the diff under it is the deviation logged ("A plan's intent change as a diff"). Every other verdict unchanged. Templates sha256 before:
`9bd11f888474ae793c3b60f1b9f00c9ffab3afb5c9156b4db98e3d3a4a430307`.
Compared again 2026-12-20 ((C3698, the same day): the finished card's last line names the AI where it proposed the plan ("The AI, requested by <person> · approved by <person>"), else "Approved by <person>" as before, deviation (log: C3698: a finished plan's card names the AI that proposed it); every other verdict stands)
Compared again 2026-12-25 (C1103): a busy label of this screen's templates that said only "Starting…" or "Loading…" names its work ("Starting the plan…"; tests/test_v2_busy_on_itself.py `TestABusyLabelNamesItsWork`); busy words show only while a control's answer is out, which the board does not draw, so no region's verdict moves; no deviation. Templates sha256 before: `5b52d8c9533e329066808b2e4c55ceb0d2678c1cd7f66b606314859d8a6b3c1a`.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `2fd8212e0c6693632c2c92e2da1b9ce7843c34d0abd4e92b4f827ce566ac1eb0`.
Templates sha256: `b68b70192ab2bd4c70fb820a900aae73c3d7b843408fc3196eabde5f61008c41`
