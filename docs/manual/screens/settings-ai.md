# Settings › AI

**Settings › Installation › AI** is where an admin decides which AI features may run with no
person pressing them, on which network, and within what caps. Open it from Settings, then
Installation, then the **AI** tab. It shows one network at a time; choose another under
**Network**.

## Hosted AI {#hosted-ai}

The first card, **AI (hosted)**, holds every installation-wide AI decision: the provider key
(**Replace…**, and **Test**, one small recorded call), the installation's day cap and when its
day begins (**Save**), whether hosted AI is allowed (**Allow**, or **Turn off**, by whom, when
and why), today's spend against the day cap, and each task's model, prices and
typical cost per call (measured; no cap: {{product}} sets no AI size limit of its own, and the
spending limits govern every call). While hosted AI is off, no AI call runs, background or pressed, whatever the
switches below say. While it is off the card opens with the four steps that turn it on: the
key, the cost terms, the spending limits and your reason. Every background feature's caps are within the day cap. The card moved
here from the Connections tab, which keeps one line linking to it. What its actions do, step
by step: [AI (hosted)](installation-settings#ai) and [The day cap](installation-settings#ai-cap).

## AI troubleshooting {#ai-troubleshooting}

AI troubleshooting is ONE control for each network: **Off**, **Manual** or **Automatic**.

- **Off**: nothing is offered or started; Mercury's own diagnosis still proposes a fix.
- **Manual**: the AI investigates only when a person presses **Start AI troubleshooting** on an
  incident's page.
- **Automatic**: Manual, and when Mercury's fix fails the AI investigates by itself, once per
  failure, within the network's spending limits. It only proposes; a person approves.

The second card, **AI troubleshooting**, holds every network's defaults:

- **AI mode**: every network's default, **Manual** (the default) or **Off**, for a network with
  no mode of its own. Each network's own choice is set on its AI troubleshooting card, below.
- **AI spend per incident**: $1.00 by default, for a network with no per-incident limit of its
  own. What one incident's AI calls have cost (every call of its investigations, one stopped
  or failed included), with what its calls in flight hold, is compared with its network's
  limit: a call whose hold what is left cannot pay is refused, naming both, and a start is
  refused when what is left cannot pay the least one call costs. It is a positive amount;
  there is no "no cap", and Mercury never raises it.
- **AI device reads sign in as**: **Mercury's account** (the default), in which the reads the AI
  asks of a device sign in exactly as Show commands does, through the same protections (a read
  of one of the AI's command families, held whole by Mercury's allowlist, its addresses and
  interfaces checked against the device's
  saved config and intent, each read on Activity › Reads with whom it signed in as); or **The read-only
  account (hardened)**, in which they sign in as the device's read-only account
  ([Credentials](credentials#read-account)) and a device without one is refused by name. The
  read-only account is offered only while every device holds it and its newest probe passed:
  otherwise it is left out of the choices and the note names the devices that do not, and a
  Save that sends it anyway is refused, naming them, with nothing changed.

**Save** writes what you changed, recorded with who, when, and each value's old and new, and
drawn on History. How the section uses them: [AI troubleshooting](fixit-troubleshoot#the-cap).

## Features a person presses {#pressed}

The **Features a person presses** card has one switch for each AI feature that runs only when
somebody asks: **Ask in words**, **Explain an alert**, **Change intent in words**, **Draft a
change record**, **Classify an SDN detection**, **Analyse an SDN network** and **Draft an SDN
policy from words**. All are on until you turn one off.

**Save** takes effect at once, for every person and every network. A call already running
finishes. While a feature is off, its button stays where it is, disabled, with the reason and
a link to this card beside it, and a request from a page opened earlier is refused and
recorded. Each save is recorded with who, when, and what went from on to off.

Three things are not here. The Assistant and AI troubleshooting each have their own control on
this page. The SDN loop's automatic classification is a background feature, so turning off
**Classify an SDN detection** stops people's requests and not the loop's. And **Test** on the
first card always works, since it is how you check the key.

## Read-only account {#read-account}

The **Read-only account** card holds one switch, **Let the read-only account ping and
traceroute**, off by default. On, the read-only account's lines
([Credentials](credentials#read-account)) gain `privilege exec all level 3 ping` and
`privilege exec all level 3 traceroute`, which removes ping and traceroute from levels 0 to 2
for every account on the device; the AI's reads then ask a sourced ping and a bounded
traceroute. Off, neither line is written and the AI's ping is the plain one, which answers at
privilege 1. **Save** changes no device: the lines reach a device only by a deploy, whose
preview names each line and what it removes. The save is recorded like every card's.

**AI troubleshooting on a network**, at the top of the section below, for the network chosen:

- **Off / Manual / Automatic**: one press each, busy on itself until its answer, recorded with
  who and when. The line under it says what the choice does, and whether it is the network's
  own or the installation's default. With Automatic off and open incidents it would start on,
  one line says so: "Also starts on N open incidents, about $X".
- **Spending limits**: per incident, per day and per month, for this network. The per-incident
  limit starts from the installation's; the day and month limits from twice the estimate. The
  day limit is within the installation's day cap, which every AI call is held to.
- **The estimate**, beside the limits: calls a day (how often Mercury's fix failed on this
  network in the last 7 days, times the three calls an investigation is expected to make: an
  estimate only, since an investigation ends when a pass adds no new evidence or at a cap),
  the cost per call (measured, or its stand-in said as such) and a month. **Save limits** with **I have read the estimate**
  ticked sets the limits and acknowledges the estimate, recorded; this is the one place the
  estimate is acknowledged, so turning Automatic on does not show it again.
- **What the acknowledgement binds**: the limits and the cost per call it showed, never the
  calls a day, which move with every new failure and are drawn as they are now. It holds until
  a limit changes or the measured cost per call passes 1.5 times the acknowledged figure.
- **Automatic is refused until the limits are acknowledged, and while that no longer holds**:
  a limit changed another way, or the cost per call past 1.5 times, is named in the refusal,
  which links here. Turning Automatic on then starts on every open incident it lists, each
  once, as its own job under **In progress**, in your name, planned against every cap before
  any starts; one past a cap is refused, and its incident's page names the cap.
- **What would Automatic start, and why…**: for audit, read-only: each open incident it would
  start on, why, its estimate, and how many fit under each cap held against the network's
  limits, opened in place, with **Close**. It has no Turn on: Automatic is turned on only here,
  with **Automatic**, or with the control strip's switch.

Turning Automatic off goes back to Manual at once; an investigation already running finishes.
The limits stay acknowledged. How each step runs: [The control strip's AI switch](heal-batch#ai-toggle).

## Background features {#background-features}

Each background feature Mercury knows is a row, except automatic AI troubleshooting, which is
the AI troubleshooting card's **Automatic** above, and the AI analysis of what self-healing
could not fix, retired into AI troubleshooting's investigation: its row is drawn only while it
is still on somewhere, so it can be turned off, and analyses it kept stay readable on their
incidents.

- **The feature and its state.** **off** (never turned on, or turned off); **on**, with who
  turned it on, when, and the date its approval ends (an approval lasts 14 days); **stopped by
  its day cap** or **month cap**, with when, until that day or month ends or an admin raises
  the cap; **approval ended**, when its 14 days have passed and its calls are refused until an
  admin turns it on again.
- **Trigger:** what makes it call the model, and how many calls one finding makes. The SDN
  classify calls once for each detection a rule fires.
- **Caps:** its own day and month caps on this network, with today's and this month's spend
  and their share of each cap.
- **Estimate against actual:** the estimate accepted when it was turned on, a day's dollars,
  beside the average day's actual spend over the complete days since (up to 30).
- **Its controls:** **Turn on…** when it is off (the estimate opens in the row), **Change
  caps…** and **Turn off** when it is on. Each answer is drawn in the section, and a refusal
  names what it compared.
- **Its approval's end.** From 3 days before an approval ends, the row says so and offers
  **Turn on again…**: the current estimate opens in the row, and accepting it approves the
  feature for another 14 days from then (its caps typed again, recorded as a turn-on). Needs
  attention raises a row for it at the same time
  ([Needs attention](needs-attention#sources)); it stays, saying the approval ended, until
  the feature is turned on again or off.

**What would Automatic start, and why…** lists, read-only, every open incident on this network
Automatic would start on: one whose fix ran and did not fix it, a problem Mercury has no fix of
its own for, or a heal held by a guard a person resolves (for example guard 4, the device's
saved config departing from its intent). Each row names the device, the incident's title (a link to
its page), why ("held by guard 4: …", "Mercury's fix was rolled back") and about what its
investigation costs. The line above them reads "Starts on these N open incidents, about $X";
the line under them says how many fit under each cap, held against the network's limits ("2 of the 4 fit under the caps; the later 2 would
pass this feature's day cap"). With none to list it
says "No open incident to start on". Turning Automatic on starts every one of them, in that
order, within every cap; after that, every new failure starts by itself
([Starting by itself](fixit-troubleshoot#automatic)).

A feature on another network that its cap stopped is named under the list, so an admin sees it
without choosing that network.

What each action does, step by step: [Turn a background AI feature on or off](ai-background).

Every page's top bar shows the same spend: the AI chip, and the spend panel it opens, list each
feature on with its spend and **Turn off**, the same action as here
([What AI is spending](getting-started#ai-spend)). Turning one on is only here.

If the record of AI calls cannot be read, the section says so, each feature's spend is
unknown, and the gateway refuses every background call until it can be read.

## Answers said wrong {#answers-said-wrong}

The last card reviews every **No** a person gave under an AI answer (**Was this right?**). It
leads with the counts (to review, accepted as case drafts, dismissed, said right); filter by
status and by feature, or search a call's id, a person or their words. Each row is collapsed to
its feature, who, when, what was wrong and its status; open it to read the call, the answer as
received (masked), what was wrong and what others said of the same call, then **Accept into a
case draft…** or **Dismiss…**. Nothing here calls a model or changes an answer or a check.

What each action does, step by step: [Was this right? and the review](ai-feedback#review).

## Who sees amounts {#amounts}

Under Background features' opening words, a line says who sees what the chosen network's AI
costs: everyone who can make AI calls (the default), or the people the admin right names
(Settings › Installation › Access and identity). It is each network's own switch, **AI:
amounts to admins only**, set on that network's Settings card; the line's link opens it. With
the switch on, a person who is not an admin sees the AI chip's colour and "AI on" with no
figure, and every other amount on Mercury's screens as "(amount hidden)": the spend panel,
History's AI calls, Needs attention's spend rows and this tab. History's Download is made for
you as the screens are, so it shows each cost as "(amount hidden)" too, and its amounts line
says why. Nothing is removed from the record: the switch decides what a person is shown, not
what Mercury keeps. While the admin right names nobody, every verified person
holds it, so the switch hides nothing and the line says so.
