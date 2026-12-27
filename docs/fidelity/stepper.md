# Fidelity: THE stepper (the one progress display, 2026-10-12)

The operator, 2026-10-12: "the stepper you built for Save All (C605: one row per device, its
steps with times, an overall bar, the commit as its own last row; horizontal on desktop, the
vertical step-by-step on phone) was agreed as THE progress display for every multi-step or
multi-device operation, but only Save All uses it." One component since: `modules/run_stepper.py`
(the model), `templates/v2/_run_stepper.html` (`run_stepper`, the one macro), `.run` in
`static/css/nmas-v2.css`, `static/js/nmas_stepper.js` (the running step's clock). Each operation
keeps its own step names beside its code and hands the component rows. tests/test_one_stepper.py
holds that every operation page uses it, or is named with why not, and that no page draws
progress any other way.

**The incident card's runs** (the operator's decision 7, 2026-11-18, C3975): "`_inc_step.html` is
THE stepper" for the AI and plan users. An AI investigation, an approved plan's run and a saved
script's run, on an incident's card or a plan's own page, are drawn by
`templates/v2/_inc_step.html` (its steps in `run_stepper.step`'s model; 93120b2f moved plan runs
onto it); only `_fixit_section.html` and `_plan_card.html` include it
(tests/test_one_stepper.py, `INCIDENT_STEPPER`), and every other operation page keeps
`run_stepper`. This record's comparison is of `run_stepper` and stays as it was.

Boards: `SaveProgress.dc.html` (C605, the desk, 1440) and `StepperPhone.dc.html` ("the one
stepper at phone width: vertical", 390), on the mockups canvas. Shots: tests/test_board_shots.py
`test_stepper` (`stepper-save` at 1440 and 1280, `stepper-phone` at 390), Save's running card
built by the real code from rows marked as its job keeps them. Compared 2026-10-12.
Compared again 2026-10-12: the model gained `at_step` (an operation that knows its step and notes
no trail: Capture's read, onboarding's lifecycle); nothing the macro draws moved, so no region's
verdict changed.
Compared again 2026-10-12, with the last pages: the model gained `summary` and the macro
`run_summary` (the card's bar and counts alone, for Show commands and the logging-path test,
whose rows are their answers: the same `<progress>` bar and counts line as the card, so the
bar's and the counts line's verdicts stand), and `at_step` a `device` flag (a NetBox job's
subject is a list, drawn unlinked). Update draws the macro's markup and its script sets each
step's state as the updater reports it (the app restarts part way, so no redraw can); the
classes it sets are the macro's own.
Retaken 2026-10-13 (the operator's overnight list, item 12; `test_stepper` at 1440, 1280 and 390,
the templates unchanged since the hash below): every region's verdict stands. One defect in
the words, not the layout, registered as C741: the running step's note (drawn under the step on
the phone, the hover on the desk) ends "(last done: read_back)", the running step's own code
name said as done, and the counts line says "1 waiting their turn" where the board says "its
turn". The phone page's full shot is 488 px wide because that is Firefox's narrowest window; the
page is held to 390 as a column, not scrolling sideways.
Retaken 2026-10-13 for C741's fix (`test_stepper` at 1440, 1280 and 390): the counts line says
"1 waiting its turn" (one row its turn, several their turn, as the board), and the running
step's note says what it waits on with no "(last done: ...)" of its own name; a finished part
of a step noted as it ends is said in words ("last done: original session"). Nothing the macro
lays out moved; every region's verdict stands.
Compared again 2026-10-22 (C1541): the model's `finished` takes `partial_at`, the key of the
step that did not pass, so a deploy whose verify did not pass draws its Verify step partial and
every other step done (it drew the last step partial and Verify done). The step's partial state
and its class are the macro's own; nothing the macro lays out moved, so no region's verdict
changed. Read from the diff, not a new shot.
Compared again 2026-10-22 (C1579, the console survey and kick-start): the model's `single` takes
`device`, False for a row whose device has no page to link to yet (a survey before Create), and
`from_stepper` keeps the note of a step already in the card's shape (a route that hands its
template only what it draws). The row's name is drawn unlinked, as a non-device row's already
is; nothing the macro lays out moved, so no region's verdict changed. Read from the diff, not a
new shot.
Templates compared: templates/v2/_run_stepper.html, modules/run_stepper.py, static/js/nmas_stepper.js
Compared again 2026-11-13 (the incident page slice's "one duration everywhere"; the operator's
test of the incident page, 2026-11-13: "Done's "6 min 34 s" vs TIME TO REPAIR's 399 s … Both
from the same two recorded times"): modules/run_stepper.py `duration_words`, the stepper's one
duration format, reaches days ("3 d 19 h 50 min", a zero part left out) where it stopped at
hours ("91 h 50 min"), and the unused `span_words` is removed. A stage's duration under an hour
reads as before; `_run_stepper.html` and `nmas_stepper.js` are byte for byte as they were. No
element moves and no region's verdict moved; read from the diff and tests/test_incident_page.py
`TestOneDuration`, not a new shot. Templates sha256 before:
`a82cbd147df52169bbb5deabf632f524d7bdc5f221da10146da1cd15ab19294e`.
Compared again 2026-11-13 (the GUI review's item 6, C3454, and its heal card findings HC1 and
HC2; the operator approved it 2026-11-13; provisional, operator review pending): a stage's
sentence is at most `STAGE_SAID_WORDS` (12) words, cut with an ellipsis, the operation's own
sentence whole one level down (`run-stage-long`, above the stage's steps) and a failure's why
whole on its step's line; a failure's why is said once, by the first stage that failed, and a
later stage that failed says its state alone, the told words left out of its steps' lines; a
decision that worked and hands the work to a person (a heal's can't-fix) is the new `needs`
state, "needs a person", its mark and border amber (`--warn-mark`), its step's words amber
(`--warn`), never red. Nothing else the macro lays out moved; the heal's Decided stage names
its fix in plain words (`said.fix_title`). Read from the diff and the pages
tests/test_incident_titles.py and tests/test_run_outcomes.py draw, not a new shot; logged
(docs/STANDING_APPROVAL_LOG.md, "Incident page: each fact once"). Templates sha256 before:
`ab3c2064ea0636b7c9fb3603ac87749f266a8f7e7d0ba2a175c6701366e3b019`.
Compared again 2026-11-15 (C3715): the step lines, a step's hover and its note name each
person by display name; no element moves. Compared by the template's diff
(tests/test_actors_drawn_by_name.py); logged once (docs/STANDING_APPROVAL_LOG.md, "Records name
people by display name on every v2 screen (C3715)"). Templates sha256 before:
`7e5b020eaff14e1fe23ae92d02ab2bd4af1964084912c46c2b7f81ecbd1c0566`.
Compared again 2026-11-15 (the operator: "no red "Check guards failed" ... for a decision
working as designed"; R2; C3738, C3540): modules/run_stepper.py gains the `held` state, a guard
or hold stopping a decision (a heal's held, halted, off: `run_card.DECISION_HELD`), "held by a
guard, as designed", its mark and border `--ink-3` and its step's words `--ink-2`, never red;
the steps after it are not reached, and its stage says "Held at <step>", its why on the step's
line one level down. It is the `needs` state's precedent (2026-11-13, above) for the other
decisions that worked. `_run_stepper.html` and `nmas_stepper.js` are byte for byte as they
were; nothing the macro lays out moved, so no region's verdict changed. Read from the diff and
tests/test_incident_page_once.py (`TestADecisionWorkingAsDesignedIsNeverRed`), not a new shot.
Compared again 2026-11-18 (the skip-mode debt pass, 517393ba, C4028): modules/run_stepper.py's
`from_record` draws a step declared after the current one "waiting" (an open ring), where it
drew "skipped", while a heal waits on its symptom: the board's Marks row ("an open ring
waiting") now holds for that case too. `_run_stepper.html` and `nmas_stepper.js` are byte for
byte as they were; nothing the macro lays out moved, so no region's verdict changed. Read from
the diff and tests/test_run_progress.py (`TestAHealLive`), not a new shot.
Templates sha256 before: `5963585698efd022a2c1b16561f510750d1fece881e74abbd551fdd64aebff08`.
Compared again 2026-11-24 (C3087, its card half): a read under a step that the read engine kept draws "its answer" after its line, opening the stored, masked answer on its run page, where the card that draws the stepper names its network (the heal run card, the re-subscribe card); words added at a line's end, nothing moves; compared by the template's diff and the v2 walk, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "C3087: a run card's reads open their answers"). Templates sha256 before: `39c23955013a41004d99bb4e2fabd1ce7a25810d29a44d6630ffc13744ca7e82`.
Compared again 2026-11-25 (C3977, In progress's line for a run): `run_stepper.current_words`,
the one line In progress draws for a running run, names the run's newest DECLARED step and its
place ("Apply · step 6 of 12") where a step the run did not declare (a deploy's own inner
stage inside a plan's apply) came last, where it named that inner stage with no place. The
stepper the cards draw (`from_record`, `_run_stepper.html`, `nmas_stepper.js`) is byte for byte
as it was; no region's verdict moved. Read from the diff and tests/test_run_outcomes.py
(`test_an_undeclared_inner_step_never_takes_the_run_s_place`), not a new shot. Templates sha256
before: `76c0bdf9ddcc61abea5fbe95bd276b224902d94ea2944a41bd69f2904f533602`.
Compared again 2026-12-14 (C3290): a step's hover (its title, or a running step's "waits on …") says an instant in it in the viewer's zone (`times_text`), where out-of-band onboarding's "until 00:20:00 UTC" was Python's. A hover's words only; nothing drawn moves; compared by the template's diff and tests/test_run_progress.py. Templates sha256 before: `73e15df40450d5789db09a0807d9d3325212a1c83d218d3d9301a39995c93e9c`.
Compared again 2026-12-18 (C3163): `run_stepper.single` draws a one-device job's card as its operation's declared stages (`device_actions.job_stages`: a deploy, a restore, a rotation, a reload), each stage's time from its steps' (`_timed`), through the stages macro the heal and the re-subscribe already use; a card whose operation declares none is drawn as before. The board's single row of steps becomes one row of stages, each opening to those steps: a deviation, logged in docs/STANDING_APPROVAL_LOG.md (the operator's directive of 2026-11-12). Compared by the module's diff and the HTML tests/test_reload_v2.py and tests/test_job_stepper.py draw. Templates sha256 before: `abc37654c34ed457af76f4a0d91e69f5ec57ff1514c89b4ec7603f25f55acecc`.
Compared again 2026-12-20 (C3163, C4593: the stages of C3163's first slice now also serve the console survey, kick-start, out-of-band onboarding, phase two of onboarding, Retire and an SDN app's deploy; a run of four steps or fewer keeps its plain rows. A stage that failed says "Stopped at <step>: <why>" where it said the step's name and "failed". A time over a minute reads in minutes and seconds ("2 min 5 s"), on the server and in the script alike, where it read in bare seconds. No mark, colour or width moves. Compared by the template's diff, tests/test_job_stepper.py and tests/test_one_stepper.py, and the shots of an out-of-band run and of Retire's result at 1280, 1440 and 500.)
Compared again 2026-12-20 ((C3977, C3768): a heal's symptom and record read pending, not "not needed in this run", while the tail it runs first is under way, as the board's pending column draws a step still ahead; every other verdict stands)
Compared again 2026-12-20 (C3163: each device's row of a run over many devices (a batch apply, the rollouts, the scheduled rotation) draws its operation's stages across in place of its steps, the same cells, marks and times as the board's steps, with **Every step** under the row, closed: **deviation** (log: "C3163's rest: a run over many devices draws each row as its stages"). Mercury's own update draws the same, its script setting each. A failed step no longer carries what it was waiting on as its note. Save's rows, the boards' own example, take four steps and are drawn as compared, so every verdict below stands. Shot at 1280 and 500: one row of five cells on the desk, down on the phone)
Compared again 2026-12-20 (C4597): a finished step's start is the time its own trail recorded, so a stage begins when its first step did, never a second late from a rounded duration. Nothing drawn moves.
Compared again 2026-12-27 (C4678): `run_stepper.from_stepper` carries that start onto the card's step, so a one-device job's card (`single`) reads it too, where C4597 reached only the stepper itself. A stage's time can move by the one second it was late; no mark, colour, width or word moves, and every verdict stands. Compared by the module's diff and tests/test_job_stepper.py and tests/test_reload_v2.py. Templates sha256 before: `fb0e156d11e44f91f65b23fb5e57d38f9ec3280a1c0900f1177709c3a9285dba`.
Templates sha256: `6582d08039336f570ce4b7ed4e76d4313baf1539be56318757980e6bc3a307fe`

**Hashed again 2026-11-11 after the operator's test of the first slice on the host** ("2. Say
the failure once. The red summary box and 'Failed at' carry it; the steps list shows each
step's one-line outcome, with its checks only under the failed step, collapsed. 3. The
stepper: short labels (2–4 words: 'Read intent', 'Hold r7', 'Remove 101', 'Wait 10 s',
'Re-add', 'Verify 101', 'Record'), the long text on hover or in the list below. No full
sentences in the step columns."). For a run drawn from its own record: a step's column says
the operation's short label (`labels`, from its `STEP_LABELS`) and its hover the declared
words; "Failed at: <label>" names the step and says why only where the card it is on has no
summary of its own (`summarised`); The steps taken is one line a step, and what a step that
did not pass read sits under that step alone in a closed list ("What it read"), a step that
passed showing none. The boards' steppers (a deploy, a save, a rotation) declare words of one
to four words already and are drawn as compared: every verdict below stands. Compared by the
diff and the markup tests/test_run_progress.py and tests/test_run_outcomes.py draw, not a new
shot. Templates sha256 before:
`7aa46f83f71efe6575ad2042a50ccea96537c183cfdaf198c59bb03d8962b62a`.

**Hashed again 2026-11-11 for the live stepper** (the operator, that day: "live waits with a
countdown, and each verify read as it happens"; "Every state shown must be the run's real
current step"). The script gains `waitWords`: a step's declared wait counted down from when
it began and the length the server sent ("6 s left of 10 s"; a bound, "up to 150 s: 96 s
left"; at zero "its 10 s are up; waiting for the next step"), in the words the model's `_wait`
draws first. The model draws what a step read compactly (`_lines`, `reads_words`): its final
checks, or while it runs the newest read of each check, then one line saying its reads, and
the macro puts every read in a closed list one level down ("The N reads", newest first),
because a verify makes up to 120 reads and a card never draws one long expanded list. A run
that stopped without recording its end marks the steps after its last as not reached
(`cut_short`). Nothing the boards draw moved, so every verdict below stands; the countdown and
the reads are not on SaveProgress or StepperPhone: **deviation**, logged in
STANDING_APPROVAL_LOG ("The one stepper, live"). Compared by the diff, the markup
tests/test_run_progress.py draws and its real-browser test, not a new shot. Templates sha256
before: `a27b07c753dc627a9888e391591c24b779dd0f6c4012f169e25fb9cad993778f`.

**Hashed again 2026-11-11 for the operator's request of that day** ("a long operation shows a
stepper, with the current step, each step done, failed or pending, live waits with a countdown,
and each verify read as it happens, like sending configs"; "Every operation and heal ends with
a visible outcome on its card and under 'Finished' (success / partial / failed, with the steps
taken)"). The model gains a run drawn from its own recorded steps (`from_record`,
`record_card`, `current_words`) and the macro two regions UNDER the rows, drawn only for such
a card: the step to read first (a failed step in red, else the running one with what is left
of its declared wait, with its own words and each read it made) and **The steps taken**
(every step as recorded, its state in words, its time; open once the run ended). A step also
says its state in words to a screen reader, and a step the run passed without needing is drawn
muted ("not needed in this run"). Nothing the boards draw moved: the bar, the counts, a row,
its marks and its steps are laid out as before, so every verdict below stands. Neither new
region is on SaveProgress or StepperPhone: **deviation**, logged in STANDING_APPROVAL_LOG ("The
one stepper draws a run from its own recorded steps"). Compared by the template diff and the
pages tests/test_run_outcomes.py draws, not a new shot. Templates sha256 before:
`8b51e27c3aaee9e3d0ac8931411e3d0d3fd42364e585fa3944ebd28bf85fa5e9`.

**Hashed again 2026-11-12 for the operator's F1 smoke test of r3** ("TOO MANY STEPS: a person
cares about progress, not mechanics. The stepper shows FIVE stages ... each with one plain
sentence, its time and its state ... Each stage expands to its detailed steps"; "ONE stepper";
"A linear stepper (one row, wrapping cleanly), not a grid with gaps"; C3159 to C3163). A run
drawn from its own record is drawn as its operation's STAGES (`stages`; the heal's Detected,
Decided, Fixing, Checking and Done, the re-subscribe's Planned, Removing, Re-adding, Checking
and Done) in place of its row, its lead and The steps taken, which the macro no longer draws.
Region by region against the regions below, for such a card only (a Save, a deploy, a rotation
and every other operation's stepper are drawn as compared, every verdict below standing):
the bar, the counts and the groups are not drawn (one run, as before); the row is ONE row of
stages, edge to edge, each its mark (as a row's), its name, one sentence and its time, the
running one counting and its declared wait counting down in its sentence; a stage opens to its
steps, one line each (the step's short label, its state in words, its time, its one-line
outcome), what a step that did not pass read under it alone, closed, and a step's own sub-steps
under it (the deploy's stages inside a heal's Apply); a failed stage names its step and why in
one line (where the card has no summary of its own), and the run's last stage is never green
over a partial or a failure. Phone: where the card is under 640 px wide the stages run down,
one under the other, each with a bar on its left (a container query: the card's width, never
the window's). Neither SaveProgress nor StepperPhone draws stages: **deviation**, logged in
STANDING_APPROVAL_LOG ("The one stepper draws a run's stages"). Compared by the diff, the
markup tests/test_heal_stages.py, tests/test_run_outcomes.py and tests/test_run_progress.py
draw, and tests/test_heal_stages.py's real-browser measure at 1280 and 500 px (one row; then
each stage under the one before, nothing past the edge), not a new shot. Templates sha256
before: `3f5612d6866a357041f8b278b27f6d3de8fc76c01792ac8e83c7df1610056927`.

**Hashed again 2026-11-12 for C3164** (the operator: "the restored heartbeat is the applet heal's
symptom"), for modules/run_stepper.py alone: a step's `wait_for` (what a wait waits for: here the
device's heartbeat) is carried from the record to the stage, which says it in its own sentence
("Waiting for <device>'s heartbeat · up to N s: M s left", the same countdown and separator every
symptom wait draws), and is stripped once said. No template changed; every region **same**.
Compared by the diff and the card tests/test_heal_heartbeat_symptom.py draws through the real
app, not a new shot. Templates sha256 before:
`9b358470254f3de36ae38c30a3337b26a63429f23c73f51cf4f966af28715fb9`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan).

| Region | Board | Built | Verdict |
|---|---|---|---|
| The bar | one bar: done green, running blue | one `<progress>` bar, done green: the strict CSP refuses an inline width, so the running segment cannot be drawn (as Save's bar already was) | **deviation** (log: the one stepper's bar is one colour) |
| The counts line | "2 through their turn · 6 running · 1 waiting · 0 failed", failed red when any | the same order and words (each operation may name its groups, Save's "through their turn, waiting for the commit"); a partial or a not-reached said only when there is one | **same** |
| A row | its mark, the device linked, its steps across, its time at the right | the same; the state also in words for a screen reader | **same** |
| Marks | a tick done, a turning ring running, an open ring waiting | the same; a failed row red, a partial one amber | **same** |
| A step | its bar, its words, its time | the same; times in whole seconds where the board has tenths (the step builder has always rounded) | **deviation** (log: the one stepper's times are whole seconds) |
| The running step's note | not drawn on the desk | on the desk it is the step's hover and for a screen reader, the row one line high; drawn under the step on the phone | **same** |
| A failed step | red on its row, with the device's own words | the same, the words under the steps | **same** |
| Waiting its turn | the row's one line, the cap named | the same, in the operation's words | **same** |
| The commit | its own last row: "waits for every device's turn", "not started" at the right | the same (any operation's own last row: Save's commit, the batch's goldens and receipts) | **same** |
| At scale | from 25 rows: groups (failed, running, waiting, done) collapsed, Find a device | the same, from 25, failed and running open, the search filtering rows and never counts | **same** |
| Phone: steps | down, the current one with what it waits on | the same, below 640 px | **same** |
| Phone: rows | a finished or waiting row is its one line; the running row opens; its time beside its name | the same; a failed row opens too, to show the step that failed | **same** |
| Phone: state words | a chip ("done", "running", "waiting its turn") before the name | the mark, with the state in words for a screen reader | **deviation** (log: the one stepper marks a row's state, as on the desk) |

## The survey (2026-10-12): every operation that runs steps or devices

| Operation | Page | Before | Now |
|---|---|---|---|
| Save (one or many) | `_save.html` | C605's stepper, its steps across at every width | the one stepper |
| Deploy, one device | `_deploy.html` | `job_stepper`, a list down at every width | the one stepper |
| Deploy several: Devices' Deploy, the monitoring profile's Apply, IP SLA's Send, Coverage's Deploy missing, History's Re-apply | `_apply_job.html` | one line per device, "being applied" | the one stepper: the pipeline's steps per device, their times kept when each ends |
| Restore | `_restore.html` | `job_stepper` | the one stepper |
| Reload, and Revert by reload | `_reload.html` | `job_stepper` | the one stepper |
| Rotate a credential | `_rotate.html` | `job_stepper` | the one stepper |
| Adopt | `_adopt.html` | `job_stepper` | the one stepper |
| Update | `_update.html`, `nmas_update.js` | its own stepper, drawn by script | the one stepper: the updater's steps (`update_op.STEPS`, `run_card`), each one's state set by the script from the updater's record (`drawSteps`), the row's group with them |
| Capture | `_capture.html` | "Reading now" | the one stepper: its declared steps (`CAPTURE_STEPS`), the read running for the job's time |
| Onboarding and first boot | `pending.html` | its own five-step list | the one stepper: board M's five steps (`onboard.LIFECYCLE`), "Waiting for it" running with the ZTP stage as its note; each step's explanation kept under it as text |
| Verify, onboarding's arrival | `_onboard_pending.html` | a busy button, then the result | one request; its result on the one stepper: phase two's nine steps (`onboard.PHASE_TWO_STEPS`, `phase_two_run`), the step it stopped at (`stopped_at`) failed with its reason, the rest not reached |
| NetBox import and removal | `_netbox_job.html` | "phase, n of m devices" in words | the one stepper: the phases `netbox_client` reports (`netbox_jobs.PHASES`, `run_card`), an import's re-check done first, the step's counts as its note; the card redraws as the phase moves (`op_progress.on_phase` announces `netbox`), never on a timer |
| Show commands runs | `_sc_result.html` | a bar and counts, then the answers grouped | the component's bar and counts (`run_summary`): devices answered, still reading, failed; the rows are the answers (below) |
| The logging-path test | `_lp_result.html` | two bars and counts | the component's bar and counts, "Lines sent" then "Lines received"; the rows are the arrivals (below) |
| Persist | `_persist.html` | a busy button, then the result | one request, so nothing to watch while it runs; its result on the one stepper: the stages it reached (`persist_op.STEPS`, the hold's trail kept), finished as its outcome says |
| Retire | `_retire.html` | the result, its done and remaining steps as lists | one request; its result on the one stepper: the plan's steps (`retire.STEP_WORDS`, `result_run`), already done, done, failed with its error, or not reached; a refusal before any step draws none |
| Template approve | `_template_op.html` | the result | does not fit (below) |
| DHCP writes (subnets, reservations, exclusions) | `_dhcp_subnet.html`, `_dhcp_reserve.html`, `_dhcp_exclusion.html` | the result, its steps in prose | one request; its result, done or refused, on the one stepper: the one write path's five steps (`dhcp_page.WRITE_STEPS`, `write_run`; each apply notes the step it reached), a failure with what the rollback did. The refusal's first words follow the step reached (C723) |

Not counted: a preview's program and gates, a settings card's Test results and setup steps
(`set-steps`: what a confirm will do, or a check's outcomes, not progress over time); Seed's,
Revert's and Retry's intent commits, template edits and bulk intent, which have no device step
to watch; today's (v1) operations, which retire at cutover; the background readers, which no
person starts.

## Where a stepper does not fit

Each is in tests/test_one_stepper.py with the same reason (`DOES_NOT_FIT`, `SUMMARY_ONLY`), and
in docs/STANDING_APPROVAL_LOG.md.

- **Template approve** (`_template_op.html`): Approve's check runs in its request, holds no
  device and sends nothing, so there is no running state to watch; its per-device rows are the
  comparison's evidence, every line that failed and where to clear it (board B), where one step
  per device would draw every row done beside a result that says pass or fail. Approve and
  Revoke are a commit each.
- **Show commands and the logging-path test: the bar and counts, not rows of steps**
  (`run_summary`). A Show commands run has one step per device (ask, read the answer), so a row
  of steps says nothing the bar does not; its rows are the answers, grouped where alike (boards
  C, D and C2). The logging-path test sends one line per device and then watches Loki for it:
  its rows are the arrivals with their delay (board F), and its two phases are the bar's two
  labels.

Compared again 2026-12-07 (C2842): `_run_stepper.html` draws each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `4381a77f82f70ee5da705649b846a9a09b347cb4b59f78f8618b94447d5541c4`.
