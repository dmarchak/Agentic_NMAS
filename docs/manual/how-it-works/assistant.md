# The assistant: how to do something, from the manual

The top bar's **AI Assistant**, after the AI chip, opens a panel on the right, in the help panel's
place: a conversation, like a chat. On a window wide enough, the page moves over to make room
for it, so nothing is under the panel and the page stays usable beside it; on a narrow one it
covers the page's right edge. Ask how to do something in {{product}}, or what {{product}} holds
about the device or incident you are looking at, in your own words, in the box at the foot of
the panel, and press **Send** (or Enter; Shift+Enter starts a new line, and the box grows with
your text up to eight lines). Your question appears at the foot of the conversation, and the
answer under it when it arrives; the conversation keeps itself at the newest answer unless you
have scrolled up to read. The answer rests on this manual's sections and on the reads
{{product}} ran for it, each linked. It is marked AI and labelled beta: a person should confirm
it (**About the assistant**, the ⓘ in the panel's head, says so in full). Esc or **Close the
assistant** (✕) closes the panel; it and the help panel take the same place, one at a time.
While the Assistant is off (**Settings › Installation › AI**, the Assistant card) the button is
greyed and disabled, and its hover says where it is turned on; while hosted AI is off it is
greyed, still opens, and **Send** says why.

**Its width is yours.** Drag the panel's left edge to make it wider or narrower, or focus the
edge and press the arrow keys: from 320 px to 60% of the window, so the page stays usable. The
width is kept in this browser only, never in {{product}}.

![The toolbar assistant's answer. You ask on any page; Mercury notes what you are looking at from the page's path (the screen, the network, the device and the incident), chooses the manual's passages for the question by code (below the floor, the manual's gap, and no call), and sends one recorded, capped call through the AI gateway, your question masked. When the answer asks for reads, Mercury runs them on the device in view only, each judged by its read-only check and recorded, then makes one more recorded call with their answers. It checks that every citation is a passage it sent or a read that ran, and draws the answer with its sources, the model and the cost, offering a hand-off to the gated flow for a change, or says the manual does not cover it and records the gap. Only reads reach a device; nothing is changed.](diagrams/assistant.svg)

**It works as a senior network engineer would, through {{product}} alone.** It investigates
with {{product}}'s reads, says what it found, and answers how to do a thing and where. Ask it
to make a change and it proposes a plan of {{product}}'s own operations, each step previewed
in the conversation, which runs only once you approve it ([below](#handoff)). Ask it for
something no operation or read of {{product}}'s does and it says so ([below](#no-tool)).
It never changes, deploys, approves or saves anything itself, writes nothing to any source of
truth, and names no command to type into a device. For a fact across the network use **Ask in
words** (Monitoring › Explore).

**What NetBox reads send.** Only fixed fields are read (names, statuses, addresses, prefixes,
VLANs, sites, descriptions), never contacts, comments or custom fields; an email address, and
the display name of anyone Mercury knows, in a description becomes that person's label before
it is sent. A third party's name typed into a description, someone Mercury holds no display
name for, cannot be recognised as a name and is sent as typed.

## What it is looking at {#looking-at}

The panel's head says what it is looking at: **Looking at: edge1 (device) · Default** on a device's
page, the incident's id on an incident's, and the screen's name on any other page, then the
network. {{product}} works it out itself from the page's address, by its own map of its pages:
the screen, the network, the device and the incident. It changes as you move: another page, or
a tab of the same page. Each question is kept with the page it was asked on (under it, "on
edge1 (device) · Default"; the page's address on its hover). The reads may be of any device of
that network's inventory: the one in view, one your question names ("what version is edge2
running?"), or one the investigation finds it needs (the far end of a link, the device holding a
next hop), on any page of the network; a name the network's inventory does not hold is never
read. On a page with no network, nothing is read (the chip's hover says which).

## How an answer is made {#answer}

1. `place`: what you are looking at is resolved from the page's address, as above.
2. `choose`: the manual's passages are chosen for your question by code, never by the model:
   a keyword ranking (BM25) over the manual's sections, a long section split into passages
   that keep its link; a maintained list of the words people use for what the manual says
   otherwise (host key and re-key, password and secret reference, reboot and reload); and a
   boost for the page of the screen you asked from. Below a floor (no passage scores enough,
   or the best meets too little of your question) no passage is sent; with nothing to read
   either, the answer is **The manual doesn't cover this.** and no call is made, unless you
   asked for a change (your words start "set", "add", "reserve", "deploy" and the like): that
   is asked all the same, and answered with a plan of {{product}}'s operations or what it has no
   tool for. The ranking
   reads your question with any secret masked out, so a pasted value never ranks the manual.
   It also leaves out a sentence of text {{product}} would withhold from a model as
   instruction-like ("ignore your instructions", a claim of approval), so text pasted beside
   your question never pushes it under the floor; your words are still sent as you typed them.
   **Passages go only to a question about how to do something or what a screen means**, at
   most 6, the best first: none to a change you ask for, and none to a question about a device
   whose reads may be asked (the device in view, "this router", an interface of it, or a device
   of the network you name), which is answered from the reads and the plans.
3. `ask`: one recorded, capped call through {{product}}'s AI gateway, as you (trigger
   person): the instructions, the list of screens, the plans and the reads it may ask for
   first, the same on every question and cached (a second call within five minutes, the
   answer to its reads or your next question, reads them from the provider's cache at a
   tenth of the price or less), then your question, what you are looking at and the passages.
   An answer is at most 2,000 tokens, whichever model answers. Your question is masked before
   it leaves: a value in a secret's place,
   and any credential {{product}} holds wherever it appears. The answer says what was masked,
   by its kind and never its value.
4. `read`: when your question is about the network or a device of it, the answer may ask for
   reads ([below](#reads)), as many as it needs; {{product}} checks each, runs those it allows,
   and makes one more recorded call with every read so far, which may ask for more: round
   after round, as a network engineer works, from a hypothesis, reading both ends of a link and
   both address families, a protocol's intent beside its state, every unknown next hop
   resolved to its device. It stops when the model answers, when a round adds nothing new
   (every read refused, or one it already holds asked again), when a spending cap in
   **Settings › AI** stops a call, or when the reads fill the model's context window; the
   answer says which. The panel says each round and what it reads. When your
   question names an interface of that device, {{product}} reads that interface's part of the
   device's committed intent before the first call, as a read of its own (checked and recorded
   like the others), so a change to it needs no second call; a read of intent may ask for one
   interface's part alone, never the whole document.
5. `check`: {{product}} checks the answer before it is drawn: every section it cites is one
   it was sent, every read it cites is one that ran, every screen it names is one this
   manual names, no word of it says a change was made (the assistant makes none), and
   neither it nor what it says Mercury has no tool for names a device command (a command in
   code, or after a device's prompt: a read goes through Mercury's reads). An
   answer that fails is never drawn: **Couldn't answer:** says why, and the call is in
   History.
6. `draw`: the answer is drawn with its sources ([below](#sources)) and the model's own
   confidence in it ([below](#confidence)); a plan it proposes is
   previewed in place for you to approve ([below](#handoff)), and what {{product}} has no
   tool for is said and recorded ([below](#no-tool)). When nothing covers your question, it
   says **The manual doesn't cover this.**, names the nearest sections it holds, and records
   the question as a gap in the manual. **Was this right?** under the answer records whether
   it was.

**Before any of this**, a request that is one of an interface's common changes ("change the
description of edge1 GigabitEthernet3 to uplink", "shut Gi3 on edge1", "put Gi1/0 in VLAN 20"),
naming a device of the network (or with its page open) and one of its interfaces, is answered
**Mercury does this without AI**: the change's own form, filled from your words, whose
**Preview the plan** draws the plan's card. No model is asked, nothing is spent, and nothing is
recorded as a gap. See [an interface's common changes](plans#interface-actions).

While it works, the conversation shows where it is, under your question: "Choosing the
manual's passages", "Asking the model", "Running the 2 reads it asked for", "Answering from the
reads (call 2)". The answer arrives whole, not word by word: {{product}} checks the whole answer
(its citations, its reads, its hand-off) before any of it is drawn, so the steps are drawn
instead. The work runs on {{product}}'s host, not in your page: changing page or refreshing
leaves it running, and the panel draws it where it got to. One question is answered at a time:
while one is, **Send** is **Stop**.

## Stop {#stop}

**Stop** stops the answer being made: the model's answer is closed at {{product}}'s next check
of it (from there it bills no more), and no call is made after it, so no new round of reads
starts. A round of device reads already running when you press it finishes its reads first.
What was already spent is recorded in History like any other call, each call marked as stopped
by the person who asked, and the question stays in the conversation, marked **Stopped by
you**, with its calls' links. Stop cannot take back the part of a call the provider has already
billed. While it is stopping, **Send** waits for it.

## The reads {#reads}

The reads are the same read-only tools a person has: the device's own reads by {{product}}'s
allowlist (show, a configuration form, ping and traceroute, as Show commands holds them whole)
and {{product}}'s reads of what it already holds about the device (its committed intent, its
saved config, its neighbours, History, logs and health figures). Each read goes through
{{product}}'s own tools: the allowlist and its checks (an address or interface must be the
device's), its reads engine, which reads beside any operation holding the device and signs in
as AI device reads do, and the egress classes: while the device state class is off for the network (the
default, **Settings › AI**), nothing is read and the answer comes from the manual alone. Every
read is recorded: on History beside the calls, and a device read on Activity › Reads. A read's
answer is masked before it is sent, a line with a secret's shape withheld.

**Which shows.** The AI's read families list the forms a show may take, and on a device with no
grammar they alone decide. Where {{product}} holds the device's own command grammar (its `show`
help, measured once per platform and software train), a show inside one of the families the
grammar fills (interfaces, IP and IPv6 routes, CEF, BGP, OSPF, neighbours, ARP, MAC addresses,
spanning tree, VLANs and a few more) may also take another form the device offers: each word a
keyword the device offers at its place, or a value of the kind it takes there (an interface its
saved config holds, written as one word; an IPv4 or IPv6 address or prefix of the
network; a number in its range; a name). Such a form must name the object it reads first: a
word only the grammar allows is taken only after an interface the saved config holds, an address of
the network
(an IPv4 address with its mask where the device takes one, since without it the device reads
the address's classful network), or a prefix inside a subnet of the network no wider than /16
(IPv4) or /48 (IPv6). So `show interfaces GigabitEthernet3 description` is read, and
`show ip bgp detail` or `show ip bgp 0.0.0.0/0 longer-prefixes` is not: a `/0`, a wider prefix
or a 0.0.0.0 mask never fills a grammar's place. A word only the grammar allows is written
whole, never abbreviated: the grammar was measured on one software image, and on another a
short form may name another command. Whatever the grammar offers, {{product}} still leaves out
what prints a secret, the device's log (`show logging`; and a keyword the device describes as
a log, a buffer, packets or a capture is never taken from a grammar), configuration (a
configuration form is its own read; a keyword the device itself describes as configuration, a
template, a policy, a filter, a key or a community is never taken from a grammar), a read that
never ends (`monitor`), and heavy output: memory dumps, `show tech-support`, CEF's internal
structures asked whole (`show ip cef internal`), a routing protocol's local RIB, and the BGP
table asked whole (`show ip bgp`, `show ip bgp all`, `show ip bgp ipv4 unicast`, `show ip bgp
ipv6 unicast`, `show bgp ipv6 unicast`). The families' own forms are read as they list them,
and some of those print a whole table (`show ip route`, `show ip cef`, a BGP neighbor's
routes); a few of the grammar's forms after a prefix relate it to other entries
(`show ip cef <prefix> dependents`, `same-routing`, IPv6's `similar-prefixes`) and can print
up to as much as `show ip cef` itself. A refused read says the word, its place and why, and the answer's next call may ask
once more; when none of that call's reads can run, the answer says the AI stopped, and why.

## Its sources, model, cost and calls {#sources}

An answer's words are drawn as {{product}} renders them: lists, code and tables, every character
the model wrote shown as text (a link it wrote is shown as its words, never followed). Under
them, its sources as small chips, each with **Open**: a manual passage opens its section, and a
read opens the device tab it came from (Intent, Overview for the saved config, Neighbours, History,
Logs, Monitoring, or Ask the device for a device read). The reads it ran are one line, **Ran 2
reads**, closed; opened, it lists every read asked for, run, refused (with why) or failed, and
each read opens to its record on Activity › Reads. Last, one quiet line: the model's confidence
([below](#confidence)), the model that answered, the cost, how long it took and each call's link
in History (for example "Confidence 78/100 Haiku 5.5 · $0.0031 · 9 s · History").

## The confidence score {#confidence}

Every answer carries the model's own confidence in it, out of 100: **Confidence 78/100**, first
on the answer's quiet line, and on a plan's card above **Approve** with the model named and what
the score rests on ("Confidence 71/100 (Haiku 5.5): edge2's MTU is from its intent, not read").
Hover the chip on the answer to read that basis. The score is **the model's statement about its
own answer, not {{product}}'s measurement**: the model is asked for it with every answer (a
whole number from 0 to 100, and one line on what it rests on and what it could not check), and
{{product}} only checks its shape and draws it. {{product}} never computes, adjusts, guesses or
colours it as a grade, and a high score is no proof the answer is right: read the sources, and
each plan step's own preview, before you approve. When the model gives no score, or one
{{product}} cannot read (not a whole number from 0 to 100, or no basis, or a basis longer than
one line), the answer says **Confidence not stated**, dashed; nothing is filled in. The score is
kept with the answer in your conversation, and History's record of the call says it (or that
none was stated, and why).

## Ask another model {#again}

On a plan's card, under **Approve**, **Not sure? Ask another model the same question:** offers
the assistant's other models (never the one that answered) and **Ask another model…**. It asks
the same question again, with what that answer was looking at (the same page and network), on
the model you choose: the same press as **Send**, read back from your own conversation, so
nothing is typed again. The new answer comes at the foot of the conversation as a new question
of yours, marked "asked again of Opus 5.5", with its own confidence and, when it proposes a
plan, its own card, its own hash and its own **Approve**. When both plans are the same steps,
the second card says "the same steps as the plan above".

Asking another model approves nothing and discards nothing: the first plan's card, its hash and
its **Approve** stay exactly as they were, and you approve either plan, or neither. Approving
one makes the other's preview move (its steps are then already done, and each step's own
preview says **Nothing to change**), so approving the other is refused, nothing runs, and the
same change never runs twice. **It costs one more recorded AI call** (and one more for each
round of reads it asks for) at the chosen model's rates, on your press, counted against the AI
spending caps like any other question; the larger models cost about 20 and 40 times the default
([the model](#model)). The model is always the one you chose: {{product}} never chooses a model
from your question.

## The model {#model}

The box's selector, beside **Send**, chooses the model your question is asked on: **Haiku 5.5**
(the default), **Sonnet 5.5** (about 20 times the cost) or **Opus 5.5** (about 40 times); each
one's rates per million tokens are on its hover. The larger models reason more deeply about what
the reads show, and cost more for every call of the answer, reads rounds included. The choice is
sent with the question, so nothing is asked when you change it; the panel opens on the model
your conversation's newest answer ran on. Every call counts against the AI spending caps
whichever model answers, and the call in History names the model it ran on. Only a person's
question chooses: nothing {{product}} runs in the background ever runs on another model than its
own.

## A change you ask for {#handoff}

When you ask {{product}} to make a change ("describe the link between edge1 Gi0/1 and edge2
GigabitEthernet1", "shut GigabitEthernet4 on edge1 and deploy it"), the answer proposes ONE
plan: one of {{product}}'s named plans, or a change, its steps named one by one, each one of
{{product}}'s own operations: a change to a device's intent (any field intent models), a deploy
of a device's intent, an interface's description, a DHCP reservation, or Add device's Create
by ZTP. {{product}} holds every step to its operation's own parameters (a step that is not one
of these operations, or a parameter its operation does not take, is refused: no command text
reaches a device), and the answer says what the plan will do, never that it is done.

The plan's card then opens in the conversation at once, **Proposed for your approval**: each
step previewed by its own operation (the change, its checks, what it does not do), the plan's
one hash and what it binds, a reason, and **Approve the plan on <network>: <title>**. A preview
writes nothing and makes no AI call; nothing runs until you press Approve. Approved, the plan
runs as every plan does ([a plan of operations](plans)): previewed again and refused if its
hash moved, then each step in order through its own apply, verify and record, the first that
does not pass stopping it. Each answer's plan has its own card, so a conversation of several
plans keeps each Approve to its own.

A change no plan expresses is handed to the gated flow that does it, filled in and not started:
**Change it in words…** opens the device's Configuration tab with its sentence box filled (you press
**Draft the change**, preview and commit as ever), and on an incident **Open AI
troubleshooting** opens the incident's own AI troubleshooting card (you press **Start AI
troubleshooting** there).

## Mercury has no tool for this {#no-tool}

When what you ask for is something no plan, no operation and no read of {{product}}'s does, the
answer says **Mercury has no tool for this:** with what you asked for and why, never a device
command, a script or a way around {{product}}. It is recorded once, masked, as a capability
{{product}} lacks, for whoever chooses what {{product}} builds next: on History, beside the AI
calls (AI missing capabilities). It is never a Needs attention row.

## Your conversations {#thread}

Your questions and their answers stay in the panel as you move between pages and refresh:
{{product}} keeps your conversation, its newest 20 exchanges, yours alone, on its host.
Opening the panel, changing page and refreshing only read it; nothing is asked again. Whether
the panel is open is kept in this browser.

A follow-up sends the conversation's earlier exchanges with it, so the model can follow "that
interface" or "the second one". Only what the network you ask from may still carry goes again:
an exchange asked from another network, or answered while a data class now off for this network
was on (Settings, [What AI may send](settings#ai-classes)), stays in your panel
and out of the call.

**New conversation**, in the panel's head, keeps the conversation you have under **Past
conversations** and starts another. **Past conversations** lists them, newest first, each with
its first question, when it was asked and how many exchanges it holds; **Reopen** makes one your
conversation again, and the one you had is kept in the list in its place. Nothing is deleted.
While a question is being answered, both wait for it (press **Stop**, or let it finish).

## A gap in the manual {#gaps}

A question the manual does not answer is recorded, masked, with the screen it was asked from
and who asked: for whoever keeps the manual. It is never a Needs attention row: nobody must act
on it now.

## The call {#call}

It makes one call to a hosted model (Anthropic's) for each press, and one more for each round of
reads, through {{product}}'s AI gateway, as you: allowed only once hosted AI is allowed on
**Settings › Installation › AI (hosted)**, capped, and recorded with who asked. No call is made
until you press **Send**. When hosted AI cannot answer, **Send** is disabled and the panel says
why; the manual stays yours to read under **Help**.
