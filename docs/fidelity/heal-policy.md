# Fidelity: Settings · <network> › Self-healing (2026-11-03)

Board: `heal-to-intent.html`, artboard A (1440), docs/boards/heal-to-intent.html, approved by the
operator 2026-11-03 ~19:5x UTC (docs/STANDING_APPROVAL_LOG.md, "Board H approved by the
operator: heal to intent (Lab 10)"). Its yellow callouts are notes for the builder.

Shots: `tests/test_board_shots.py::test_heal_tab` (`heal-tab` at 1440, 1280 and 390: Default
marked lab, in dry run confirmed with a reason, one Tier 1 kind allowed, a team told with every
event; `heal-tab-change` at the same widths: Change mode… pressed, Auto chosen, its expiry and a
reason typed, What this changes and the confirm drawn in place), NMAS_BOARDS_DIR set to
docs/boards. The states the shots do not draw (a network not marked lab, a refusal, Turn off's
answer, the kill switch stopped and its resume card, Who is told's refusals) are compared by
the templates and tests/test_heal_tab_v2.py.
Templates compared: templates/v2/_heal.html, templates/v2/_heal_change.html, templates/v2/_heal_preview.html, templates/v2/_heal_resume.html
Compared again 2026-11-13 (C3290, the words Python builds): `_heal.html` is drawn under `{% filter times %}` (routes/v2.py), so the policy's Set time, AUTO's expiry and the analysis' "turned on …" and "approval ends …" are `_macros.clock`'s, in the viewer's kept zone with the UTC instant on hover, where modules/heal_page.py wrote "20 Nov 18:00 UTC" (it now writes the instant; the typed "Auto until" field keeps its own form); the change's preview (`_heal_preview.html`) draws its Mode row's before and after ("Auto until …, then dry run") through the `times` filter. No element moves and no region's verdict moved; compared by the template's diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `e46799b907c6edc567067ac1793092456ddd9a3641c9e277111ce668a643d7d8`.
Compared again 2026-11-13 (the operator's approved rule, "raw UTC anywhere left"; C3158, the review's "…until 2026-11-18T11:49:00Z"): `_heal_preview.html`'s confirm button ("Turn on Auto for <network> until …") draws Auto's expiry through `_macros.clock` ('date'), in the viewer's kept zone with the UTC instant on hover; the preview's summary and a gate's detail (`_preview_parts.html`, not a compared template) through `times`. `_heal.html` is unchanged: the whole tab is drawn inside `times` already (C3290), so its Confirmed notice, Mode row and policy history draw the expiry by the clock as before. The preview's program still lists each stored value as stored, the instant among them: a program is quoted. No element moves and no region's verdict moved; compared by the template's diff and its render (tests/test_heal_tab_v2.py, through the real preview and confirm), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `53afc6031e7998bd65bac0bfe25f303331cac6822ace9ddb35922f3d69a591ba`.
Compared again 2026-11-13 (the GUI review's item 7, C3158; the operator's rules of 2026-11-12, approved for building 2026-11-13; provisional, operator review pending): shot again (`heal-tab` and `heal-tab-change` at 1440, 1280 and 390, tests/test_board_shots.py, NMAS_BOARDS_DIR docs/boards; `heal-tab-change` now chooses Auto in the mode's dropdown and its 24 h quick choice) and compared region by region with artboard A. Moved: the mode card's Change mode… is the mode's dropdown, whose choice opens that mode's change as a modal anchored to it (Change Auto's expiry… while Auto is in force); each fix kind's toggle is a real control, the setting in force a pressed button and the other a button opening that one change as a modal (the spans that looked pressable and did nothing are gone); Change fix kinds… and each hard stop's Edit… open their change as a modal anchored to them, so the right column no longer gains a card that pushed Hard stops down; Auto until is quick choices (1 h, 2 h, 4 h, 8 h, 24 h, 7 days) and a date-time picker in the viewer's zone, named, with the UTC beside it, converted once by the server; Auto's confirm names its limit in the viewer's time with the zone ("until Nov 18 04:49 (America/Denver)"; the one clock's date form, not the brief's "Mon 18 Nov"). Every route keeps its gate, preview and record; no region is added or removed, and the verdicts that moved are the mode card's actions, the change card and the confirm's words (logged once: docs/STANDING_APPROVAL_LOG.md, "Self-healing: the toggles and the mode are the controls, every change a modal"). Templates sha256 before: `0b3286ddf246cc4a610167e3fb313c7f5484b53c17f0d82a50683ecb9afa7aa9`.
Hashed again 2026-11-23 for the merge of rulings-words (C4029, the operator's debt ruling of
2026-11-18: "Mode must offer Auto wherever the policy allows it", 42da468f): `_heal.html`'s
Network stage line drops its parenthetical "(Auto is allowed only on a network marked lab, ...)"
and Mode's options lose a second parenthetical of the same retired rule; no region moves.
Compared by the template diff, not by new shots (owed in the full pass, docs/FAST_LANE_DEBT.md).
Templates sha256 before: `455516ff4556a71207f2141145b95be9c0b61e72d638d086397ab4d2a9830949`.
Compared again 2026-11-24 (the week plan's Stage 5, every setting's description): `_heal.html` draws one line, what the setting does in plain words from `settings_schema.DESCRIPTIONS` through `_macros.setting_desc`, under the Mode (and Auto's expiry while Auto is in force), Set and Network stage rows, under Fix kinds' lead (the two kind lists), under each hard stop's label (each setting it shows), under Who is told's Team and Sent for, and above the stop everywhere control. Nothing else moves and no region's verdict changed. Artboard A draws no such line: a deviation, logged once (docs/STANDING_APPROVAL_LOG.md, "Settings: every setting's description"). Compared by the template's diff and tests/test_settings_descriptions.py's render, not by new shots. Templates sha256 before: `7f997a162e2d2d4adcfed10dfb15a40244deb368c0927541b1763511e3d3f1e5`.
Compared again 2026-11-24 (C2820's survey, item 27): Fix kinds' tier chips say who fixes the kind in words ("Mercury by itself", "A person approves", "No configuration fix", "A person only"), the tier's number on hover, under a column headed "Who fixes it" where it said "Tier"; the security row (Tier 2, always proposed) says "A person approves", where it drew "4 never"; the lead and the change's note name no "Tier 1" or "Tier 2". The same cells: no element moves. Artboard A draws numbered Tier chips: a deviation, logged once (docs/STANDING_APPROVAL_LOG.md, "C2820 item 27: who fixes each kind, in words"). Compared by the template's diff and tests/test_heal_tab_v2.py's render, not by new shots (owed in the full pass, docs/FAST_LANE_DEBT.md). Templates sha256 before: `92d9fcd96fb6824e8c9b1de9fb737f6ef90739c83480416529f5799c09d6eb3a`.
Compared again 2026-11-24 (C3480, "no control moves when its result appears"): Who is told's
Save answer, saved or refused, is drawn after its form, where it was drawn above it, so Save
and the fields no longer move 50.8 px down when the answer appears (C3468's measurement). The
answer moves below its form within the same card; logged once (docs/STANDING_APPROVAL_LOG.md,
"C3480: Who is told's answer below its Save"); compared by the template's diff and
tests/test_heal_tab_v2.py, not by new shots. Templates sha256 before: `cd74ba464f9a862c832e9138a6c6d65f36facf1a11489b7afa98fc2b3b2d5003`.
Compared again 2026-11-24 (C2405): the tab redraws itself live (`hx-get` of its own GET on
`settings`, which every policy change announces), the stop and resume cards a press opens are
held through that redraw (`data-holds-live`), and the policy's history entry keeps its open
state (`data-keep`); markup only in attributes, nothing drawn moves, no deviation. Compared by
the template's diff and tests/test_heal_tab_v2.py's browser cases, not by new shots. Templates
sha256 before: `0d4433cc04c4705694cc8cc0a7612e257c16d25c29abcad9f60e904fcb8652f3`.
Compared again 2026-11-26 (C4278): text drawn with a capital first letter goes through `capital` (`words.capital`), never Jinja's `capitalize`, which lowered every letter after the first (a person's reason, a network's or product's name). No region moves; every verdict is unchanged. Templates sha256 before:
`2d75d5f6ac6a625a04234b58f920b9f75459c7b22ff3495dcc34d59ce6f26d71`.
Compared again 2026-12-03 (C4452 step 3 batch 2, the fork only): words only, from the fork's Words table (docs/STANDING_APPROVAL_LOG.md, "The fork's words, batch 2"): "saved config" where it said "golden". No control or region moves; a row below that quotes an old word reads in the new one, a deviation in words only, logged there; every layout verdict stands. Templates sha256 before: `44be42d9dfa542d4de898bed22508ee8a7bba4a54dd7f9a8a9d8643e25a3fe19`.
Compared again 2026-12-04 (C4452 step 9c, the fork only): the panel's templates are unchanged; the panel is drawn on Incidents › Self-healing's Guards tab in place of Settings' tab (board self-healing, B), shot there in Firefox (`test_heal_tab`, its page that tab now, and `test_self_healing`'s `self-healing-guards`). The "Where it is" and "The scope bar" rows move, a deviation logged (docs/STANDING_APPROVAL_LOG.md, "Board self-healing: Incidents › Self-healing, one control panel"); every region of the panel itself is unchanged.
Compared again 2026-12-18 (C3158, the operator's rule of 2026-11-12): the kill switch's Stop self-healing everywhere… and Resume self-healing… open a modal anchored to them (`_modal.html`), never a card drawn into the tab's right column: Stop's asks why and stops at one press; Resume's draws its preview as it opens (`_heal_resume.html`, routes/heal_v2.resume_preview), a refused confirm opening it again with the refusal and the reason typed. The Stop self-healing everywhere… row below moves, its deviation logged again (docs/STANDING_APPROVAL_LOG.md); every other region is unchanged. Compared by the template's diff and tests/test_heal_tab_v2.py (its real-browser case opening the Stop modal through a live redraw), not by new shots.
Compared again 2026-12-19 (for one sentence: the stop's dialog says SDN AUTO stops with it (C2016). No region, control or colour changed.)
Compared again 2026-12-24 (C3467): History of this policy says each mode in words ("confirmed dry run", "turned off (was Auto)"), the stored key on hover, where it drew the key ("confirmed dry_run"). Words only; every verdict stands. Compared by the template's diff and tests/test_heal_tab_v2.py, not by new shots. Templates sha256 before: `0074b80cd8151bae77e70e22b30972c25e2f019e7be202d402b2235cb917e2f2`.
Templates sha256: `f385ea8a1da2814e54e68d4771b70df9c43b8364d11768257405c9b2e830353e`

**Compared again 2026-11-12 for C3196 (the BGP session clear listed twice):** by the template's
diff against the Fix kinds region, not from new shots. The table and the change card draw a
kind in both policy lists once, at the tier its network gives it (Tier 1 on a network marked
lab, as the shots' Default is; Tier 2 elsewhere), where they drew it in both tiers; the change
card carries that kind's setting in the other list as a hidden field, drawn nowhere. The
board's table draws each kind once, so the region is closer to it; no region is added, removed
or moved, and every other verdict stands.

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_heal.html`, each place that draws a person (who
confirmed the policy, who made each change in its history, and the words "stopped everywhere
by", "Now: … by" and "Turned off" that name one) now draws them through the `people` filter, by
display name (the name the person set, else the part of their identity before the "@"), in the
same element and position; no region is added, removed or moved, and no other word changes.
Where the board draws an identity the built screen draws the name, a deviation logged once for
every screen (log: Display names: a person is drawn by display name on every screen). Every
other verdict stands.

**Compared again 2026-11-07 for C2647:** Who is told's "AI analysis of a can't-fix" row, fixed
text written before H8 ("the advisory analysis is not built yet"), now draws the background
feature's state on the network (`heal_page._analysis`). Compared by the template diff against
artboard A's row (no new shot; tests/test_heal_auto_diagnose.py draws its off and on states).
One deviation, logged (the table's row below). Every other region is unchanged. Templates sha256
before: `e262f3db593745e410226930d83cc5e334fb3bbb51de8161a422ec0b71412edd`.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where it is | a third tab, Self-healing, beside Integrations and Network, the page's subtitle adding "Self-healing is each network's own: no network inherits it." | on the fork (step 9c), Incidents › Self-healing's Guards tab, for the page's network, the sentence kept; Settings' Self-healing tab opens it there | **deviation** (log: Board self-healing: Incidents › Self-healing, one control panel) |
| The scope bar | Network ▾ with Settings › Installation | on the fork, the page's network as every Incidents page chooses it, no Settings scope bar | **deviation** (log: Board self-healing: Incidents › Self-healing, one control panel) |
| The mode card's head | "Self-healing on Default" and the mode chip | the same; the chip reads off, dry run, Auto, not in force, stopped everywhere or cannot be read | **same** |
| Mode | "Dry run: every step but the apply…" | the same words, and under them the mode now in words from `heal.policy.current` ("Now: dry run, by …: <reason>") | **deviation** (log: Board H built: the mode's why in words under the Mode row) |
| Set and Network stage | when, by whom (verified), the reason; lab with the gate's words | the same | **same** |
| Would have healed | 7 · right 6 · wrong 0 · 1 unmarked | not drawn: no dry-run record is kept until the step log | **later** (H6, the step log and its dry-run records) |
| Production's bar | "2 days of 30 and 7 events of 100, at 1% wrong or fewer" | the bar's terms, "30 days and 100 dry-run events, at 1% wrong or fewer", without the counts | **later** (H6, the counts from the dry-run records) |
| Policy fingerprint | `pol-3f9c2a81` | the policy's 16-hex fingerprint, and the confirmed one beside it when they differ | **deviation** (log: Board H built: the policy fingerprint as the policy holds it) |
| The mode card's actions | Change mode…, Turn off, History of this policy (a link), How does this work? | the mode's dropdown (Off, Dry run, Auto; the mode in force chosen) with its (i), Change Auto's expiry… while Auto is in force, and Turn off (only while the mode stored is not off); History of this policy opens in place, the policy's own records | **deviation** (log: Self-healing: the toggles and the mode are the controls, every change a modal) |
| Fix kinds | the table with Tier chips, a toggle per kind, the Lab scenario column, Tier 3's tooltip | the table with the chips and each toggle drawn as the control: the setting in force a pressed button, the other a button opening that one change as a modal; Tier 3's and 4's why as a note in the row; no Lab scenario column; each chip says who fixes the kind in words, its tier on hover | **later** (H6 and H11: a kind's lab scenario is its dry-run and AUTO records); the chips' words a **deviation** (log: C2820 item 27: who fixes each kind, in words) |
| Change fix kinds… | the button | the button, opening its modal with a tick per Tier 1 kind ("Heal: …") and per Tier 2 kind ("Propose: …"), previewed and confirmed as a mode change | **deviation** (log: Board H built: the fix kinds changed by ticks in the change card) |
| The change card | Off, Dry run, Auto; Auto until; Reason | a modal over the page anchored to the control that opened it (the dropdown, a toggle, Change fix kinds…, Edit…), never a card in the right column; Off and Dry run previewed as they open; Auto until is quick choices (1 h to 7 days) and a date-time picker in the viewer's zone, named, with the UTC beside it; Auto offered disabled, saying why, on a network not marked lab; a refused confirm opens it again with the refusal and what was sent | **deviation** (log: Self-healing: the toggles and the mode are the controls, every change a modal) |
| What this changes | Mode, kinds that heal, kinds proposed, devices it may act on (with a count) | the same rows, a row for each hard stop that moves, "(unchanged)" where now and after agree; the devices row without a count | **deviation** (log: Board H built: What this changes names no device count) |
| The confirm | "Turn on Auto for Default until 20 Nov 18:00 UTC", Cancel, the pipeline paragraph | the same words for its kind, Auto's limit in the viewer's time with the zone named ("until Nov 18 04:49 (America/Denver)"), the pipeline paragraph on Auto, each refusing check above it, who is confirming and the fingerprint, the six parts one level down; Cancel at the modal's foot | **deviation** (log: Board H built: the confirm with its refusals, statement and six parts) |
| Hard stops and guards | each guard's value, default and Edit… | each value with where it comes from (set, lab default, default) and its default; Edit… opens that stop's change as a modal anchored to it; "two reads" not drawn (no setting holds it) | **deviation** (log: Board H built: each hard stop's source beside its value) |
| The always-on guards | planned work, held devices and windows; a rolled-back heal | a person's planned work and no-change windows; a device another operation holds, waited for; no rolled-back heal row (it halts nothing since round 2); and no grace, devices-at-once or largest-heal row among the hard stops | **deviation** (log: Self-healing: the hard stops round 2 retired are no longer drawn) |
| Who is told | the team named, its counts, the five events, the AI analysis chip, Save | the team chosen from a list (nobody, or a team), its counts, the five events, Save | **deviation** (log: Board H built: Who is told chooses its team) |
| The AI analysis of a can't-fix | "off for Default", Settings › Installation › AI | from the background feature's own switch on the network (C2647, 2026-11-07): "off for Default" and that an admin turns it on in Settings › Installation › AI after its estimate; "on for Default" with who turned it on and when, its caps, when its approval ends and its measured label; "approval ended", "on, hosted AI off" and "stopped at its cap" each said; then the link and its (i) | **deviation** (log: Board H built: the AI analysis line says its switch's state in words) |
| Stop self-healing everywhere… | the danger button, alone | the button; pressed, a modal anchored to it says what stopping does and asks why (never required) with Stop self-healing everywhere and Cancel; while stopped, every network's tab says so with Resume self-healing…, which opens a modal anchored to it holding its preview and confirm with a reason (C3158, 2026-12-18) | **deviation** (log: C3158: the kill switch's Stop self-healing everywhere… and Resume self-healing… open in a modal) |
| Answers in place | not drawn | Confirmed…, Turned off, Not saved: … (what was typed kept), Saved for Who is told, each in its card | **deviation** (log: Board H built: each answer drawn in its card) |
| Phone width | not drawn | the two columns stack: the mode, the kinds, the hard stops, Who is told and the kill switch; a change's modal fills the width less its gutters and scrolls inside itself; tables scroll inside their cards | **deviation** (log: Board H built: the tab's phone width) |

Compared again 2026-11-24 (C2820's survey, item 9): in `_heal_preview.html`, "Devices it may
act on" reads "with a golden that differs from intent" in place of "departs from"; the same
cell. Words only: no region changed, no deviation. Compared by the template's diff, not by new
shots. Templates sha256 before:
`7daad0dda2cec19fcdc7c002339d1cfbae39c034d4232ba1fd73a3d073e90e3b`.

Compared again 2026-12-07 (C2842): `_heal.html`, `_heal_change.html` draw each row a person ticks, opens, types or chooses in with `data-key` by its record, so a live redraw keeps that state on its own row when a row arrives above it; an attribute only, nothing drawn moves (the template's diff is the keys alone). Every verdict stands. Templates sha256 before: `cc74b848746416a714acb9bcaab78fc851942122016c08762a32c8fe8e9e3843`.
Compared again 2026-12-11 (C3551): `_heal_change.html`'s UTC beside Auto until's picker declares itself (`data-utc-of`, naming the picker its `for` names), so the UTC scan leaves the one UTC the operator's rule puts there; an attribute only, nothing drawn moves. Every verdict stands. Templates sha256 before: `7ec4643d6052420deac46b4fc89b3d5414673be38b912bfef1c45099a21157da`.
