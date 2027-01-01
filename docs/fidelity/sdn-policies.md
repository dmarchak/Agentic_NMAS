# Fidelity: SDN › Policies (2026-11-10)

Board: `docs/boards/lab9-sdn.html` artboard E (1440), self-signed under the Phase 7 mode
2026-11-10 (docs/STANDING_APPROVAL_LOG.md, "Board lab9-sdn E (SDN › Policies, Lab 9 B2)").
Board S9 (SdnPolicies), which artboard E says holds the tab, the compiled flows and the effect
in words, is not in docs/boards: the preview is SDN › Flows' operation card (boards SdnResponse
and SdnFlowEdit, docs/fidelity/sdn.md). Its yellow dashed notes are the board's annotations.

**Compared from the templates and their rendering, not from shots.** tests/test_board_shots.py
has no case for this tab yet, so the regions below were read from the built templates and the
HTML tests/test_sdn_policies_v2.py's Lab 9 world renders (the NSOT export with end hosts and the
protected DNS and DHCP Services, Ryu's captured topology, FakeRyu behind the real Ryu driver)
and tests/v2_context.py's `_sdn_policies` provider (every answer state, the preview and its
result, the committed list), beside the board's HTML. A shot at 1440, 1280 and 390 is the next
step of this record.

Templates compared: templates/v2/sdn_policies.html, templates/v2/_sdn_policies.html, templates/v2/_sdn_policy_answer.html, templates/v2/_sdn_op.html, templates/v2/_sdn_refusal_kept.html, templates/v2/_sdn_tabs.html
Compared again 2026-11-13 (C3290, the words Python builds): `_sdn_op.html` is drawn under `{% filter times %}` (routes/v2.py), so each instant an SDN operation's words carry (a flow's hard timeout, a refusal's time) is `_macros.clock`'s, in the viewer's kept zone with the UTC instant on hover; its request line is marked `data-verbatim` (the request as sent). No element moves and no region's verdict moved; compared by the template's diff and the walk's render (tests/test_no_utc_drawn.py), not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Local times: the words Python builds"). Templates sha256 before: `44de5b7ad9a63298de43ea7b7eabd7734d1dfb568cf865f02df56b8358d835c0`.
Compared again 2026-11-13 (the operator's approved rule, "money shown as $"): `_sdn_policies.html` draws the pinned model's per-call cap ("at most … a call") and `_sdn_policy_answer.html` an answer's cost ("One AI call, …") through the `usd` filter (`modules.money.usd`, an exact amount), in place of a "$" typed before the number. No element moves and no region's verdict moved; compared by the templates' diff, not by new shots; logged once (docs/STANDING_APPROVAL_LOG.md, "Money through one formatter"). Templates sha256 before: `4eccdcc695bdfc18ddd29eb78730b30af14c7c6070b725bd536af6bff184ee86`.
Hashed again 2026-11-20 for the Lab 9 hardware's Responses items (the shared operation card):
`_sdn_op.html`'s response preview gains a warning above Send where the loop logged its threat no
longer active (docs/fidelity/sdn.md); a policy's preview is never a response's, so nothing drawn
on Policies changes (the templates before it hashed
`f38387ec38228e6b4dffce1eab5d3d2f8a82566f75aca79612dcd1301b1d1e30`).
Hashed again 2026-11-20 for C4138 (the shared operation card): `_sdn_op.html` no longer holds the
live redraw once its result is verified; nothing drawn on Policies changes (the templates before
it hashed `3eae1be550a87e4c038cb416c543f1aaf5f194a50789cea9c6386127b3b92d78`).
Hashed again 2026-11-22 for the merge of the Lab 9 kit's hotfix branch into main: main's
templates with the two `_sdn_op.html` changes above; nothing drawn on Policies changes (the
templates before it, main's, hashed
`3894edfb5841d59908c2c56202fb91257d4e73df9e572c244bdc39b3f1d9b389`).
Compared again 2026-11-24 (C2968, the operator's layout of 2026-11-10): Describe a policy's
label sits above its field (the shared stacked field, `.heal-field`, where History's grid label
had left it inline beside the textarea), the field four rows, the card's width and resizable;
what the model returns and its cost directly under it, the cost "about … a call, its typical
cost; the spending limits govern" (it said "at most", C4031's class); then Draft the policy
and How does this work?. With no readable committed export Draft is disabled, its reason on
hover, the field still editable. The same card and its regions, laid out as the operator
described; compared by the template's diff and tests/test_sdn_policies_v2.py, not by new shots
(the boards are not on this machine). Templates sha256 before:
`22f2f4f4dd4dea5c1cbbf8a53bbe6b4660cd5d624b3df0e0d1c3ebc0174bb295`.
Compared again 2026-11-27 (C4286): the policy field's words and its AI mark are one line, the mark beside the words at its own size; as the stacked label's own child it had stretched to the field's whole width (a full-width teal bar). Shot at 1366 in the suite's world; no other region moves. Templates sha256 before:
`54e15dcf4b61f9331c94abf2afb54230ef9793a0d00992c9899be34e99531f1e`.
Compared again 2026-11-30 (Stage 5 step 6, the survey's Policies line: "lead with 'No policy can be drafted yet: export first'; the form as a section"): with no committed export, the page's sentence under its tabs says "No policy can be drafted yet: <network> has no committed NSOT export to check one against. Export it from NetBox on SDN › Apps." (the link), where a warning box said it; Describe a policy and Committed policies are sections with a rule above each and no box (the stylesheet), the preview in their slot keeping its card; Draft's hover points at "the sentence above". Every region's content and order unchanged; the board's card frames are the deviation logged ("SDN › Policies leads with its sentence"). Templates sha256 before:
`a78c07864a27b4fced227f9256aafcd3938febab7d5ee5590317f76d4f449bae`.
Compared again 2026-12-15 (C3290, the viewer's zone): `_sdn_policy_answer.html`'s refusal and `_sdn_op.html`'s "Classified:" draw their words through `times`, so a moment they say in UTC by name (the AI gateway's usage-limit refusal; `routes.v2.UTC_IN_WORDS`) reads in the viewer's zone by the one clock, its UTC on the hover. No element moves and no region's verdict changed; compared by the template's diff, not by new shots. Templates sha256 before: `37763f999abdae3a1f40734127960057bcd0a9e8acf57fcd0c4f6f6a7aea368c`.
Compared again 2026-12-18 (C3543, "a title is a summary of at most 70 characters": the preview's heading ran to 117 on the walk): the preview card's heading is the policy in its words; its id and the switch's DPID are the faint line beside it ("policy <id> on <DPID>, nothing sent yet"). The preview region's verdict stays **deviation**, now headed "<words>" with "policy <id> on <DPID>" beside it; every other region stands. Compared by the template's diff and `tests/test_sdn_policies_v2.py`, not by new shots. Templates sha256 before: `f84b229168c167d0269eaadb2ca1e2ce1e11d41dc9ea8fb89fbb73393303f097`.
Compared again 2026-12-19 (for one addition in the shared operation card: a response against a host a person declared never targeted draws a warning and one required field, Why answer it anyway, above Send (C2010). A policy's card never has it, so no region here changed.)
Compared again 2026-12-20 ((C1913, Withdraw… and Put back…, shot at 1280 and 500 on tests/test_sdn_policy_standing.py's world, one policy whole and one read without a flow): each Committed policies row has Withdraw…, and a policy its switch lost part of a Not in force badge with what is missing and when it was read, and Put back… before Withdraw…; either opens the shared operation card in a row of its own under the policy, headed "Put this policy back" or "Withdraw this policy", with the policy's own words and one line of what it does. The card's regions are as they were. The Committed policies region's row below is amended; no other region's verdict moved)
Compared again 2026-12-20 (C1913: Withdraw… and Put back… open the one operation card headed "Withdraw this policy" or "Put this policy back", the policy's own words on the line under it, where the heading carried them and ran past its width. No other region moves. Compared by the template's diff and tests/test_sdn_policy_standing.py; the card was shot before this change of heading.)
Compared again 2026-12-24 (C4145): every answer in Describe a policy's answer slot also empties the slot under it (`#pol-op`, an out-of-band swap), so a confirmed policy's "Done, verified" leaves when the next draft's answer lands; nothing new is drawn, and every verdict stands. Compared by the template's diff. Templates sha256 before: `0aabe30c6a9303c8aaaed543550e901f95583cf476453af299ad50b9742e1f54`.
Compared again 2026-12-24 (C3039): the operation card's `refusal_kept` macro moved, unchanged, to `_sdn_refusal_kept.html` (now among the templates compared), so DHCP steering's refused card draws the same sentence when a preview the protected set refused was recorded, not recorded, or could not be; `_sdn_dhcp.html`'s refused card gains that one line under its refusal, as an operation's refused card has it. No other element moves and no region's verdict changes; compared by the templates' diff and the HTML tests/test_dhcp_steer_v2.py and tests/test_sdn_refusals.py draw, not by new shots.
Compared again 2027-01-01 (C4738, the operator's "One per card"; board how-per-card, self-signed): the cards this screen draws without a header link keep one "How does this work?" each. It is the card's link in words, beside its button as before, and where the card offers more than one operation it names them all (opened, the side panel lists them). The (i) beside each of the card's other buttons is gone. A **deviation** from the boards these screens were built to; each region is otherwise as it was (log: Board how-per-card, one link per card). Compared by the templates' diff and tests/test_manual.py's per-card rule, not by new shots. Templates sha256 before: `970154f17ed7a59476bd426bdcb26f0edca112fb74176115535289d91f227433`.
Compared again 2027-01-01 (C4738, the same slice, narrowed): the templates whose one kept link would sit in another branch of an `{% if %}` than a control it names went back to their link beside each control, and wait for a pass that keeps one link per branch. Those are the DHCP view, credential profiles, the settings and network-source cards, the intent tab's cards, NetBox's job card, SDN's responses, policies and view, the pending device's actions, and others. No region moves further. Templates sha256 before: `00b7a71990a17efc823315011cca8e96769272ba786cca81768df2ec6cf344d2`.
Compared again 2027-01-01 (C4738, one link per branch, and links hoisted to the card): a card whose states are branches of one `{% if %}` keeps one link in each branch; where two links were drawn together, the card's one link moves to its header or to a line every state draws (the section headers of DHCP, the NetBox tab's limits line, the coverage legend, the approval rights, credential profiles, pending device, NetBox job, fix and background AI headers, the re-apply confirm's statement, the save result's heading, each SDN responses card's heading), naming every page its controls start, and the links beside each control and in each row go. No region moves further. Templates sha256 before: `0a7ea9a4403caac3b184fdef85f81e766cc4367cb4a5d72a29fc61247bdb1e72`.
Compared again 2027-01-01 (C4738, no link once a row): a "How does this work?" drawn beside each row's control (a lease's Release, a conflict's Exclude, a switch's Verify now and Preview the fix, a policy's Withdraw, a snapshot's Analyse, a store's Move, a device's Pick or Capture, a person's display name, a command's Group again, a line shape's Approve, a message's Known noise) is now one link in the card's or section's head (`how-head`, `card-head-how`), or one line above or below the rows. Nothing else on the screen moves. Templates sha256 before: `7854b2aad32d1f3b874c48a02fa530817c17f5320d16da37ce16ea8f1b66a6ee`.
Templates sha256: `a892573eba25393733114783355917d53e0cf1bd777d7afb40cb69b6fe501d6a`

**Compared again 2026-11-11 (board E2a, display names):** by the template's diff against the
regions below, not from new shots. In `_sdn_policies.html`, the policies table's "by" column
now draws the person through the `people` filter, by display name (the name the person set,
else the part of their identity before the "@"), in the same cell; no region is added, removed
or moved, and no other word changes. Where the board draws an identity the built screen draws
the name, a deviation logged once for every screen (log: Display names: a person is drawn by
display name on every screen). Every other verdict stands.
Hashed again 2026-11-10: the answer card draws Was this right? under an AI-drafted policy (the
shared control every AI answer carries; none under an answer Mercury gave in code).
Hashed again 2026-11-11 ~07:5x UTC for C2944 (History › Export read 0 protected-flow refusals
with refusals made): a refusal by a protected flow gains one small line inside its notice,
under "Nothing was sent.": "This refusal is recorded in History, as you: the policy asked and
each protected flow that refused it.", History a link to the network's SDN rows; or, when the
record could not be written, "This refusal could not be recorded: <why>.". `_sdn_op.html`
gains the same line under a preview or a confirm the protected set refused (its words in
docs/fidelity/sdn.md). Every other answer, the checked policy, Mercury's question and every
other refusal draw exactly as before; the region row "Refused by a protected flow" keeps its
verdict, and this line is not on the board. Compared by
reading the templates, with no new shot; the state is drawn by tests/test_sdn_refusals.py
(the templates before hashed
`81b6b0f3113f1385439001d83816385b8caa5fee91cf61317bbfa230137da7f2`). Its line in
docs/STANDING_APPROVAL_LOG.md: "Boards SdnFlowEdit, SdnResponse and lab9-sdn E built for
C2944".
Hashed again 2026-11-11 ~08:3x UTC, C2944 again (the record is a verified person's): the line
has a third form, drawn for a check again or a preview pressed by someone who is no verified
person, a plain small line and never a warning: "This refusal is not recorded: a refusal's
record is made for a verified person, and this request is not one. Sign in, and a refusal like
this one is recorded in History." The refusal itself reads as it did; `_sdn_op.html` draws the
same words under its own refusal (docs/fidelity/sdn.md). Compared by reading the templates,
with no new shot; the state is drawn by tests/test_sdn_refusals.py's `TestWhoIsRecorded` (the
templates before hashed `53a714066f063b0a7b4d51f6796053bdec23404e9d402cf8a08c15ffc35b4cae`).

A verdict is **same**, **deviation** (its line in docs/STANDING_APPROVAL_LOG.md, named) or
**later** (a later step of the plan, named).

| Region | Board | Built | Verdict |
|---|---|---|---|
| Page head | "SDN (i)" | "SDN · Policies (i)" and the tab's sub-line, as every SDN tab is built | **same** (SDN's one page head, log: Board lab9-sdn A built, 9) |
| Tabs | Controllers, Switches, Flows, Apps, Protected, Policies (on), Responses | Controllers, Switches, Flows, Apps, Policies (on), Responses (`_sdn_tabs.html`) | **later** (Protected is an artboard of its own, not built) |
| Describe a policy | the words box, Draft the policy (AI), "Haiku 5.5 (this network's economy tier) · about $0.001", How does this work? | the same box and button with its AI mark (its hover the task, model and cap), busy on itself; "Claude Haiku 5.5 (the economy tier) · at most $0.0015 a call" and the committed export's short hash; How does this work?; disabled with the reason when hosted AI cannot answer | **deviation** (log: Board lab9-sdn E built, 1) |
| Checked against NetBox and the network | Hosts named, Where it applies, Conflicts with installed flows, Committed policies, Protected flows; "Checked. Preview the flows…" | the same five rows in the same order, each name's resolution, the switch's platform and placement; the policy's rules above; "Checked. Nothing has been sent." with Preview the flows… | **deviation** (log: Board lab9-sdn E built, 2) |
| Which h1? | "isolate h1": two hosts named h1, a button each and Neither, "asked before any AI call" | "Which db?": the stem of db-1 and db-2 (or a host and a tag), Draft with <host> each and Neither, "asked before any AI call", the AI mark | **deviation** (log: Board lab9-sdn E built, 3) |
| Impossible | a rate limit at a switch with no meters, the capability matrix linked, "Compared: the action rate-limit against of-eos-1's features", Drop instead…, Rate-limit at ovs-1 instead… | the same words and both offers (each checked again in code, no call), the meter features read from the controller now, no matrix link | **deviation** (log: Board lab9-sdn E built, 4) |
| Contradictory | the two parts named, "the second part blocks what the first allows", "Compared: the two parts' matches; the allow lies inside the block. Say which should win, or ask again." | the same, each part in words and both matches named; also against a committed policy, naming it | **same** |
| Unknown host | "block h9": "NetBox holds no host h9 and the controller has not seen one. Compared: the name against 14 NetBox hosts and 12 controller-learned hosts." | the same sentence, the network's own counts | **same** |
| Refused by a protected flow | the classes covered named with their source, "Compared: the policy's match against 4 protected flows; 2 covered", a narrowing | the same, each class with its invariant and NetBox source, and a narrowing the schema can state | **deviation** (log: Board lab9-sdn E built, 5) |
| The callout | "The model returns a structured policy only (…); names resolve in code; every check above is code. Its answer never reaches a switch unchecked." | the same sentence under the words box | **deviation** (log: Board lab9-sdn E built, 6) |
| Committed policies | not drawn (board S9) | a card: each policy's id, words, rules, switch, flows, who and when, with Withdraw… on each and, where its switch was last read without part of it, Not in force and Put back… (C1913) | **deviation** (log: Board lab9-sdn E built, 6) |
| The preview | "board S9's preview: the flows, the REST bodies, the effect in words, confirm by hash" | SDN › Flows' card headed "<words>", with "policy <id> on <DPID>" beside it (until 2026-12-18 "Policy <id>: <words> on <DPID>", C3543): What it does, Exactly these requests, What will not happen, Verify, Send bound to the hash; its result in place | **deviation** (log: Board lab9-sdn E built, 7) |
| Phone width | not drawn | the cards stack as every SDN tab's do; not shot | **later** (the record's shot) |
