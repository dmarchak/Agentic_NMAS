# Fidelity: the top bar's AI chip and the spend panel (C1843, 2026-10-28)

Boards: `AiChip.dc.html` (AI1, 1440: the chip's eight cases) and `AiSpendPanel.dc.html` (AI2,
1440: the panel opened from the chip, its Needs attention rows, the unreadable and amounts-hidden
panels), the mockups canvas's page "C1843: AI cost safety", versions 159 to 164, signed off
under the Phase 7 mode 2026-10-27 (docs/STANDING_APPROVAL_LOG.md, "Boards AI1 to AI5"). Their
grey notes are notes for the builder.

Shots: `tests/test_board_shots.py::test_ai_spend` on tests/test_settings_ai_v2.py's world (hosted
AI allowed, a $1.50 day cap, a key set, the fake feature on for Branch through the real route,
$0.80 spent today by the viewer, another person, an evaluation run and the feature): `ai-chip`
at 1440, 1280 and 390 beside AI1; `ai-spend` (the panel opened by a click) at 1440, 1280 and 390
beside AI2; and page shots alone of the chip red (80%), with no day cap, AI off, and the panel
with the record unreadable. Below 488 px a shot holds the page to the phone's width as a column
inside a wider window, so its media queries are the window's: the chip's phone forms and every
other item's are measured instead by tests/test_v2_layout_in_a_browser.py
(`test_the_ai_chip_fits_at_its_widest_and_its_panel_opens_on_the_screen`, 320 to 1280 px, with
In progress and Update available at their widest), and the words of every state by
tests/test_ai_spend_v2.py.
Compared 2026-10-28. Compared again ~11:2x UTC: the chip's mark renamed `ai-chip-mark` (the
same rules; `ai-mark` is the AI control mark's, and the two had collided, failing
test_ask_in_words_with_hosted_ai_off_in_a_browser in the gate); the shots taken again
(ai-chip-*, ai-spend-*), nothing moved.
Compared again 2026-10-28 ~11:5x UTC for C2056 (AI2's second region, Needs attention): the
installation-wide day-cap rows, the estimate's 150% row and Open the spend panel built
(`attention.ai_spend_source`, `_attention.html`'s `ai_spend_panel` control, nmas_v2.js
`aiSpendOpen`). `spend_view.py` changed only in reading "AI off" from `spend.hosted_on`, the one
answer the chip, the panel and Needs attention share; nothing it draws moved. A new shot,
`ai-attention-page-1440` and `-390` (Needs attention in the same world, $0.80 of the $1.50 day
cap: the 53% warning row, its Open the spend panel pressed and the panel open over the page),
read beside `ai-spend-board-1440`'s Needs attention region; the other shots taken again, nothing
moved. The region split in two below: the AI spend rows (a deviation) and an approval expiring
(still later, C1953's).
Compared again 2026-10-28 ~15:0x UTC for C2084 (the provider's workspace usage limit, which no
board draws): `spend_view.py` gained the chip's state `unavailable` (red, "AI unavailable until
1 Nov 00:00 UTC", "unavailable" at phone width, its hover the shared words, the provider's own
and what lifts it) and the panel's note above what was spent (`hosted`, the shared words), and
`_ai_chip.html` only its comment. New page shots: `ai-chip-unavailable-page-1440` and `-390`,
`ai-spend-unavailable-page-1440` and `-390` (the panel opened, its note), and
`ai-attention-unavailable-page-1440` and `-390` (Needs attention's row), the hold recorded as
the provider's refusal of 2026-10-28 at a clock before its moment, then cleared; the chip fits
in the bar at 1440 beside the integrations strip as the 80% chip does. The other shots taken
again, nothing moved. Three rows added below, each a deviation.
Compared again 2026-10-28 ~19:5x UTC for C2123 (the operator's report: 176 evaluation runs
listed by name ran the panel past the screen, and no screen said which background feature was
on), against AI2 **revised** (the agent's copy of the project folder, logged "C2123:
AiSpendPanel revised to the figures at a glance"): `spend_view.panel` draws evaluations as one
line (`evaluations`, the count of runs and their total) with "each in History", the Background
line "Background, N features on" or "none on", and a feature at a glance (its month, its caps'
month figure and who turned it on dropped from the panel; Settings › AI draws them);
`spend_view.chip` ends its hover and its reader's label naming each feature on with its
network; `.ai-spend .ai-menu` holds the panel to the window (`max-height: calc(100vh - 76px)`,
its own scroll). New page shots: `ai-spend-many-runs-page-1440` and `-390` (176 runs planted,
$0.001 each, the panel opened: one Evaluations line, the panel inside the window). The board
shot `ai-spend-board-1440` read beside `ai-spend-page-1440` and the many-runs shots, region by
region: the Today lines, the feature card and the foot the same; the rows below changed to
match. The other shots taken again, nothing else moved. That the panel fits the window and the
page scrolls closed is measured by tests/test_ai_spend_v2.py
(`test_the_panel_stays_inside_the_screen_and_the_page_scrolls_in_a_real_browser`, 1440 x 900,
1440 x 520 and 390 x 844).
Compared again 2026-10-28 ~22:4x UTC for C1953 part 1 (the AI (hosted) card moved from
Connections to Settings › Installation › AI): `spend_view._why_off`, AI off's hover, names
"Settings › Installation › AI, the AI (hosted) card" where it named Connections, which is
nearer board AI1's case 5 ("An admin turns it on in Settings › AI"). Every shot of
`test_ai_spend` taken again: nothing drawn moved (the hover is not shot; its words are
tests/test_ai_spend_v2.py's). No row below changes.
Templates compared: templates/v2/_ai_chip.html, templates/v2/_ai_spend.html, templates/v2/_ai_parts.html, modules/ai/spend_view.py
Compared again 2026-11-13 (the operator's approved rule, "money shown as $"): `_ai_spend.html`'s own amount macro draws through the `usd` filter (`modules.money.usd`, the one formatter) in place of formatting in the template; a figure reads as it did ("$0.65", "$1.50"; under a cent, four places), and the chip's words, built by `ai/spend.py`, go through the same function. No element moves and no region's verdict moved; compared by the template's diff and from new shots at 1280 (~/Documents/nmas-reports/captures/gui-overnight-2/fixes/2-ai-spend-before.png and -after.png); logged once (docs/STANDING_APPROVAL_LOG.md, "Money through one formatter"). Templates sha256 before: `158dba33bedb58292979ad3aed54466b2c47c7b9396e12e263076e2cd928a023`.
Compared again 2026-11-24 (C2820's survey, item 25, the human-readable pass): `_ai_spend.html`'s Turn off answer names the feature by its words ("Turned off for Branch: Self-healing analyses what it could not fix", "Already off for Branch: …"; the `ai_feature` filter over `background.FEATURES`' words, the ones the panel's feature rows draw), its key on hover, where it led with the key ("heal_analysis turned off for Branch"). No element moves and no region's verdict changed; compared by the template's diff, not by new shots (the boards are not on this machine). Logged once (docs/STANDING_APPROVAL_LOG.md, "C2820 item 25: Settings › AI names features, not keys"). Templates sha256 before: `507fa1d099b1efa6a503495a0f607d7cf6e9a989c5b4a773346b8cba373a5075`.
Compared again 2026-12-14 (C3290, the viewer's zone): the chip's hover, label and words (`_ai_chip.html`) say the instants they carry (the provider limit's moment, the record's read) in the viewer's zone as plain words through `times_text`, where they said "1 Nov 00:00 UTC" and "Read … at HH:MM:SS UTC"; the panel's note (`_ai_spend.html`) draws the limit's moment through `times`, the one clock, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `aee9228300e27e80e48723140bd14b17dc79b67c0e91fbf251273df7096636dd`.
Compared again 2026-12-20 (C1953, the AI spend history (board AI4): History with only AI calls chosen gains a closed fold above its list, What it cost, by feature, by who asked and by day, read when opened (`_history_ai_spend.html`, new), shot at 1280 and 500 px and read; the spend panel's foot link takes the board's own words, its amount and bar macros moved to `_ai_parts.html` unchanged. Every other kind, tab and view draws as before)
Compared again 2026-12-21 (C1953 part 3, who sees amounts): `spend_view.chip` draws board AI1's case 7 for a viewer the network shows no amounts to ("AI on · N background on", its colour, no figure), and `_ai_spend.html` opens with AI2's "Amounts are shown to admins on network <name>"; the two Amounts hidden rows below move, the panel's a deviation for its hidden figures, logged. Nothing else moves. Compared by the templates' diff and tests/test_ai_amounts_seen.py's render, not by new shots.
Compared again 2026-12-24 (C3560, words only): a level's heading over a group of alike items whose members differ in level names its less severe items by their own level inside its rows note, "Critical · 3 in 1 row (2 warning among them, grouped with alike items)", so it agrees with the summary's counts by level; a heading whose items share its level is unchanged, and the row that raised it found no such group in the landing world. Same place, same classes; every verdict stands. Compared by the templates' diff and tests/test_attention_alike.py, not by new shots. Templates sha256 before: `72a33d10e3f7d53d351857e1478627dda16c0b92b0289f4414a5ebbc326a3450`.
Compared again 2026-12-25 (C2132): the Evaluations line's "each in History" opens History on its "AI evaluation calls" filter (`kind=ai_evaluations`), the evaluations' calls alone, where it opened every AI call; its words, element and place are as before, so no region's verdict moves. Compared by the template's diff and tests/test_ai_spend_v2.py, not by new shots. Templates sha256 before: `72a33d10e3f7d53d351857e1478627dda16c0b92b0289f4414a5ebbc326a3450`.
Compared again 2026-12-28 (C1780): `spend_view.py`'s `history` reads its range and network through one helper, `_counted_calls`, which the new `gaps` (History's What the answers lacked) shares, so both folds count the same calls; `history`'s answer is the same for every input (tests/test_ai_spend_history.py, unchanged, passes). `nmas-v2.css`'s rules for What it cost's fold also name the new fold's, in selector lists. Nothing this record compares draws differently, and every verdict stands. Compared by the diffs. Templates sha256 before: `653b44d7eb88fa517f27e8c26b3227c89aa7e41ed616e4dab788eaef650def1c`.
Compared again 2027-01-01 (C4738, a list entry keeps its section): a card's one link may name a page's section (`page#section`), and the list panel opens that section. AI spend's card keeps its one link in its header, naming the getting-started page's AI spend section and the background AI page; the out-of-band onboarding card keeps its header link, naming its section of the onboarding page and the NetBox import page; the links beside each control go. The Fixes card draws the link macro, which now reads a section from its first entry, and draws no differently. No region moves further. Templates sha256 before: `65a8bef7b54871439ae8d450e72b1bab3f8938553174df5b66817c11ffc5e392`.
Templates sha256: `bfb920a79d04b521de2dfed9d1e355afc04f06c21ca1576e7f48574ed2eb0031`
Templates sha256 before: `4a67e6a59a47a0ddf5637a79603fea1bcfca3b7a254de43e988bea7f902e49c7`.

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_ai_spend.html`, who turned a feature off is now drawn
through the `people` filter, by display name (the name the person set, else the part of their
identity before the "@"), in the same element and position; no region is added, removed or
moved, and no other word changes. Where the board draws an identity the built screen draws the
name, a deviation logged once for every screen (log: Display names: a person is drawn by
display name on every screen). Every other verdict stands.

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Where the chip is (AI1) | in the top bar of every page, after the integrations strip and before Live | in base.html's bar, so every v2 page carries it; on the fork (C4452) after In progress and before the Assistant, the integrations strip and Live in the Status menu after it | **deviation** (log: The fork's top bar: one Status menu, the theme in the user's menu) |
| Neutral (AI1 case 1) | the mono "AI" mark, "$0.42 today · 0 background on", neutral, a pill | the same | **same** |
| Its hover (AI1 case 1) | "$0.42 in 9 calls since 00:00 UTC (the day cap's boundary), of the day cap $5.00 (8%). Read from the record of AI calls 4 s ago, priced from Mercury's table as of 2026-10-01; the provider bills what is spent." | the same words, "since midnight <zone>" and the read's clock time in UTC in place of its age | **same** |
| Amber and red (AI1 cases 2 and 3) | amber from 50% of the day cap, red from 80% | the same thresholds (`spend.WARN_AT`), the same colours from the tokens, dark values included | **same** |
| No day cap (AI1 case 4) | neutral, "no cap" beside the figure | the same | **same** |
| AI off (AI1 case 5) | grey "AI off"; on hover who turned it off and when | grey "AI off"; on hover which is off (hosted AI not allowed, or no key), where it is turned on, and that nothing is sent | **deviation** (log: AI chip built: AI off's hover says why, not who turned it off) |
| The record cannot be read (AI1 case 6) | red "AI spend unknown", on hover why and that every call is refused, never $0 | the same | **same** |
| Amounts hidden (AI1 case 7) | "AI on · 1 background on", the colour kept | the same, for a viewer the network's switch AI: amounts to admins only shows no amounts; the hover says why and names the switch | **same** |
| Laptop and phone widths (AI1 case 8) | in full at 1280; the figure and its colour at 390, the count in the panel | in full above 1100 px; the figure at 1100 px and under; the mark alone in its colour at 400 px and under; Update available and In progress give way beside it | **deviation** (log: AI chip built: compact at 1100 px and under, the mark alone at 400 px and under) |
| How the chip stays current (AI1's lead) | read when a page loads and on each recorded call (`nmas:ai_calls`), never on a timer | read on load, on `ai_calls` (every route that calls the gateway declares it, and the SDN loop announces it after a classify) and on `settings` (Turn off, the master switch, the day cap) | **same** |
| The panel opens (AI2's lead) | under the chip on whatever page, Esc or the chip closes it; read when it opens and on each recorded call while open | the same, and the panel's × closes it too; read only while open (nmas_v2.js `aiSpendPanel`) | **same** |
| The panel's head (AI2) | "AI spend", How does this work?, × | the same; the link opens the manual's What AI is spending | **same** |
| Today (AI2, revised for C2123) | the figure; "of the day cap $5.00 · 52% · 31 calls"; a bar marked at 50% and 80%; Yours today; People's presses; "Background, 2 features on"; "Evaluations, 176 runs · each in History" with their total, no run by name | the same; "Background, none on" with none on; "each in History" opens History on AI calls (`kind=ai_calls`) | **same** |
| The panel's height (AI2, revised for C2123) | held to the window, scrolling within; the page beneath scrolls once it is closed | `max-height: calc(100vh - 76px)` and its own scroll at every width (under 860 px as before, fixed beneath the bar); measured at 1440 x 900, 1440 x 520 and 390 x 844 with 176 runs | **same** |
| The chip's hover names the features on (AI2, revised for C2123) | "… 1 background on: The SDN loop classifies each detection with AI, on Lab." | the same words at the end of the hover, and the reader's label "…; background on: <feature>, on <network>"; the chip's words keep the count | **same** |
| The reset (AI2) | "resets at 00:00 UTC, in 18 h 23 m" | "resets <the viewer's time> (00:00 UTC)", the words every AI screen uses, no countdown | **deviation** (log: Spend panel built: the reset without a countdown) |
| Daily average (AI2) | the last 7 and the last 30 complete days, a day | the same | **same** |
| This month (AI2) | "(October, 26.2 of 31 days)"; the figure of $155.00, the cap's basis; a bar with the projection lighter; "At this rate, by 31 October" | the same | **same** |
| A background feature (AI2, revised for C2123) | its words, its network, Turn off; its trigger with calls per finding; "Today" against its day cap with its share; "Estimate" beside the actual over N days and their ratio; no month, no who turned it on | the same; Turn off with its (i), busy on itself | **same** |
| A stopped feature, a feature near a cap, none on, AI off (AI2) | a stopped feature with its chip and a line "Stopped at 04:02 UTC. It resumes when …"; none on said; the others not drawn | the stopped feature the same (a month cap's stop says the month's end); at 50% or 80% "at 50% of a cap"; with none on, where one is turned on; AI off said above what was spent | **deviation** (log: Spend panel built: states and answers the board does not draw) |
| Turn off (AI2) | one click | Settings › AI's own route and gate (`settings_v2.ai_off`, `?answer=panel`), its answer drawn in the panel: turned off, already off, or not changed with why | **deviation** (log: Spend panel built: states and answers the board does not draw) |
| The foot (AI2) | prices' date; "The provider bills what is spent; its own limit is the backstop."; "Every AI call, with spend by feature, person and day" · Settings › AI | the same words; the link opens History on the AI calls, where board AI4's costs stand above them since 2026-12-20 (C1953) | **same** |
| The record cannot be read (AI2) | the notice, never $0; the features on, each refused, with Turn off | the same, each feature on its own row with its Turn off | **same** |
| Amounts hidden (AI2) | "Amounts are shown to admins on network Default" | the same line at the panel's head, and each figure below it "(amount hidden)" in place | **deviation** (log: Settings › AI: who sees amounts is the network's own switch, named here) |
| The panel at phone width (AI1 case 8) | full width beneath the bar | the screen's width under the bar at 860 px and under, scrolling within | **same** |
| Needs attention: the AI spend rows (AI2's second region) | "AI spend is at 52% of the day cap" (warning) and "at 82%" (critical), each with both amounts and Open the spend panel, clearing at the day's reset (the 50% one "or when acknowledged"); a feature stopped by its day cap, with Settings › AI; a feature "running at 367% of the estimate it was approved at" with both amounts a day, with Review, clearing under 150%, when accepted again or turned off | "AI spend is at 53% of the day cap ($0.80 of $1.50)" (warning from 50%, critical from 80%: `spend.WARN_AT`, the chip's), its cause both amounts to four places, since midnight in the cap's zone, and what happens at the cap; "AI spend reached the day cap ($1.50 of $1.50)" (critical) at or over it; "<feature> on <network> is running at 150% of the estimate it was approved at ($0.1500 a day against $0.1000)" (warning, from `spend.OVER_ESTIMATE_AT`); each feature's 50%, 80% and stopped rows as before; every one with Open the spend panel (in place, the page unmoved), a feature's with Settings › AI's Open… beside it; the day's rows clear at the cap's midnight or when the cap or hosted AI moves them, never by an acknowledgement | **deviation** (log: Needs attention's AI spend rows built: no acknowledgement, a cap-reached row, and Settings › AI beside the panel on a feature's rows) |
| Needs attention: an approval expiring (AI2's second region) | "The approval of SDN classification on Lab expires in 3 days", with Settings › AI | not built: C1953's (an approval's end three days ahead) | **later** (C1953) |
| The provider's workspace usage limit: the chip (C2084) | not drawn (no case of AI1) | red, "AI unavailable until 1 Nov 00:00 UTC" ("unavailable" at phone width), its moment in UTC; on hover the words every AI screen shares, the provider's own words and that the AI (hosted) card's Test still asks; AI off still "AI off" | **deviation** (log: C2084: the provider's workspace usage limit on the chip, the panel and Needs attention) |
| The provider's workspace usage limit: the panel (C2084) | not drawn | the shared words as the panel's note above what was spent (where AI off's is), the moment in UTC only, then "Nothing is sent to a model; what was spent before is below." | **deviation** (log: C2084: the provider's workspace usage limit on the chip, the panel and Needs attention) |
| Needs attention: AI spend uncapped (2026-10-29) | not drawn (rule 10c then said no standing spend row) | while hosted AI is on and the installation's day cap is unset, one warning row "AI spend uncapped: the installation's day cap is unset", its cause naming who unset it, when and their reason from the settings record, its action setting a cap on the AI (hosted) card with Open the spend panel and Open… to the card; clearing only when a cap is set. Compared by `attention._ai_uncapped_row` and tests/test_ai_spend.py; no template changed and no shot draws it | **deviation** (log: Needs attention: AI spend uncapped, a standing row while no day cap is set) |
| The provider's workspace usage limit: Needs attention (C2084) | not drawn | one critical row: the shared words; the provider's refusal (call, time, HTTP status, its words); the action (an admin raises the limit in the provider's console, then Test on the AI (hosted) card; or wait until the moment), Open the spend panel and Open… to the card; clearing at the moment, or when a call is answered, or with hosted AI off | **deviation** (log: C2084: the provider's workspace usage limit on the chip, the panel and Needs attention) |
