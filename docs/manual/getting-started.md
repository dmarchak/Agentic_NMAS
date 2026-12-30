# The model: intent, saved config, device

{{product}} keeps three things about every device, and almost everything it does moves one of them
toward another. Learning which operation moves which is most of learning the tool.

## The three records

- **Intent** is what the device SHOULD be: a YAML document per device, committed to the
  network's git repository (`host_vars/<device>.yml`). A change is made by editing intent and
  committing it, never by configuring the device and copying what it has.
- **The saved config** is what the device WAS, the last time the tool recorded it: its running
  configuration, captured and committed (`golden/<device>.cfg`). It is a record, not a wish.
- **The device** is what IS, right now. Nothing the tool stores can be trusted to equal it
  without reading it again.

![Intent, saved config and device, and the operations that move each: a deploy moves the device toward intent; a capture moves the saved config toward the device; seeding moves intent from the saved config.](diagrams/intent-golden-device.svg)

Three operations connect them, and each moves exactly one record:

- **Deploy** moves the device toward intent (see [Deploy a change](deploy)).
- **Save running config** (and its fleet form, Save all configs) moves the saved config toward
  the device, writing nothing to it (see [Save running config and Save all configs](capture)).
- **Seed** moves intent from the saved config, once, for a device that has no intent yet (see
  [Start intent from saved config](seed)).

## Which network you are looking at {#network}

The top bar names the network every page shows: **Network** and its name. Opening it lists every
network, your recent ones first, each with its mode in the picker's words ("the base" for
Default, "standalone", "inherits", "differs from Default", or "its settings cannot be read"),
and a box to find one by name. Choosing one opens the same kind of page
for that network, its address carrying `?list=`, so a copied link shows the same network to
whoever opens it; from a device's page it opens that network's Devices, and from a network's
settings it opens the chosen network's settings.

The choice is yours alone. It is remembered for you, as the verified person you signed in as,
and never moves anyone else's pages: two people can look at two networks at once. A page whose
address names a network shows that one, whatever you chose.

On an installation with no verified person (the final SDN lab's laptop kit, whose identity
exception opens the gates), there is nobody to remember a choice for, so choosing a network
makes it the installation's current network: every page with no network in its address shows
it, and so do the jobs. History records it as "the installation's current network set", with
who chose it ("unverified") and how that was established ("none").

A page keeps the network it was opened on. Everything it does after it is drawn names that
network: each part it redraws when something changes, each row you expand, each button, each
link and each filter. So the label, the network the picker marks and what the page shows are
always the same one, and choosing another network in a second tab changes nothing on this one
until you open a page there again. If the network is deleted while its page is open, the label
reads **deleted** (its name on hover), and anything the page then asks for is refused, naming
that network: nothing on it is answered for another network. Choose a network to go on.

Some pages are the same for every network: the manual, About, Update and the installation's
settings. A link to one of them from a network's page carries that network along, so its top bar
keeps naming it and its links back (History, Devices and the rest) open the same network again.
If that network is deleted in the meantime, the page shows your own choice instead; it is never
refused.

## What is running now {#in-progress}

An operation keeps running when you leave its page, so the top bar of every page says what is
running and what finished while you were elsewhere. With nothing running and nothing waiting
for you, the top bar shows nothing. Otherwise it shows the **In progress** chip:

- **"2 running"** (blue, with a dot): operations running now, in every network, by anyone.
  Opening the chip lists each one: the device, the operation, the step it is on (in its
  stepper's own words, "step 6 of 6"), who started it, and since when; one that has made no
  progress for too long carries a red "no progress: may be stuck". One run is one row: a
  self-healing run and a telemetry re-subscribe are named for the run (**Self-healing**,
  **Re-subscribe telemetry**), and the step shown is the newest step the run itself recorded
  by its short label ("Wait 10 s · step 7 of 11"), so a row never sits at
  "starting"; such a run counts as stuck only when neither its hold nor its own steps have
  moved for ten minutes. **Open its card** opens
  the device's page, which shows that operation's card where it runs; a console run (an
  out-of-band onboarding, a console survey or kick-start) has **Open its stepper**, its own
  page, since a device being onboarded may have no page yet. Devices draws the same list above
  its device list while anything runs; an operation that holds
  no device (a NetBox preview, a Save of many devices) is listed without one; one a page started
  that reopens its card there (the read-only account's rollout preview and run, a probe, on
  Credentials) has **Open its card**, which opens that page with its card, and once it finishes
  it waits under **Finished, not opened yet** like a device's. A device being
  onboarded is listed too, as **Onboarding: waiting for it**, from its Create until Verify or
  Abandon ends it, with where it has got to ("leased not fetched", "reachable: ready to
  Verify"); **Open <device>** goes to its pending page.
- **"In progress unread"** (or a count marked **unread**): the tool could not ask which
  operations are running, or could not read what runs in a network. It says so, and that this
  is not the same as none running: an operation may be in progress there.
- **A cross, a warning sign or a tick, with a count**: an operation a device's page started
  that finished while you were elsewhere, with its outcome in its card's own words. Red wins:
  one failed operation makes the chip red, a partial one amber, and it is green only when every
  finished one is clean. **Open the result** opens the device's page on that run's result (the
  one you pressed it on, never only the device's newest), and **Dismiss** takes it off your
  list without opening it; its record stays in History either way. Each is kept for you, so
  the entry does not come back on any page, after a reload or after Mercury restarts, and the
  chip's count no longer counts it. It is kept only for you: someone else who has not opened or
  dismissed it still has it on their chip. A result you saw on its card while the app ran (on
  the device's page) also leaves your list until the app restarts. A
  **self-healing run** is listed the same way, as **Self-healing**, for every person until each
  has opened it, since no person started it; a **telemetry re-subscribe** as **Re-subscribe
  telemetry**. Each says how many steps the run recorded, and its result opens with the outcome
  first and its stages under it ([Self-healing](heal#act)). A self-healing run is
  never anyone's: it is **by Mercury's self-healing · policy set by <name>**, never "you".
  A card the page opens for a run you left says whose run it is and when, in your zone: "Your
  run, started 13:01", or "<name>'s run, started 13:01", and "finished … while you were
  elsewhere" once it has. An **AI troubleshooting** investigation is listed the same way: its
  badge says how it ended (**plan proposed**, **no plan**, or **failed**) and its line the
  reason in a few words, then "Details on the card" ("The AI was not asked. Details on the
  card"); **Open the result** opens the incident's page, whose Fixing it card says the whole
  reason, kept with the incident, so it is there after any reload. Every line in the list is
  one line: a longer one is cut with "…", and its whole words are on its hover.
- **Unread**: the tool could not read what runs in a network. That is not the same as nothing
  running there, and the chip says which network and why.

The chip reads again the moment an operation starts or finishes, at each step, and when a
device is released, over the live connection; it never asks on a timer. A finished result is
kept for 30 minutes, in the running app's memory: after that, or after the app restarts, it is
in History (the list's last link, which names the network History opens on: the chip lists
every network's operations, History one network's), and a state an operation left behind (a rotation not yet
persisted) is a Needs attention row. A **re-subscribe** is also listed from its record: the
person who started it has it under **Finished, not opened yet** for a day after it started,
until they open it or dismiss it, whether or not Mercury restarted in between. What each person
opened or dismissed is kept in a small store of its own; when that store cannot be read, the
list says so and lists every finished run, **Open the result** opens the page without keeping
anything, and **Dismiss** is refused, saying why. With nobody verified looking (no access
proxy), there is no one to keep it for: **Open the result** opens the page, and there is no
**Dismiss**.

A device's page opened while that device has an operation running, or one finished you have
not seen, opens THAT card in place of its tab, wherever you came from: the chip, a bookmark or
the Devices list. A card that was refused because another rotation held the device shows that
rotation's result when it ends, never a fresh offer to rotate again.

## What AI is spending {#ai-spend}

The top bar of every page carries the **AI chip**, after **In progress** and before the **Assistant**,
so what AI costs is seen where you work, not only in Settings. It is never blank:

- **"AI $0.42 today · 1 background on"**: what the AI calls recorded today cost, and how many
  background features are on (features that call the model with no person pressing, such as
  the SDN loop's classify). Its colour is today's spend against the installation's **day cap**:
  neutral below half, **amber** from 50%, **red** from 80%. Hovering it says how many calls
  that was, since when (midnight in the day cap's time zone), its share of the cap, when it was
  read, and the date of the price table it was priced from; with a background feature on, it
  then names each one and its network ("1 background on: The SDN loop classifies each
  detection with AI, on Lab"). At the cap the chip's words stay
  the same and the next call that would pass it is refused, naming the cap and the spend.
- **"no cap"** beside the figure: an admin chose no day cap, so the chip stays neutral; each
  background feature's own caps still apply, and Needs attention shows "AI spend uncapped",
  naming who chose it, when and why, until a cap is set.
- **"AI off"**: hosted AI is not allowed for the installation, or no provider key is set.
  Hovering it says which. Nothing is sent to a model.
- **"AI spend unknown"** (red): the record of AI calls cannot be read. Today's spend is then
  unknown, never drawn as $0, and every AI call is refused until the record can be read.
- **"AI unavailable until Oct 31 18:00 MDT"** (red; the provider's moment in your own zone):
  the provider refused a call because the
  workspace's own usage limit is reached. That limit is not Mercury's day cap: an admin sets
  it in the provider's console, and the provider says when access returns ("You will regain
  access on 2026-11-01 at 00:00 UTC"). Until then every AI call is refused, people's presses
  and background features alike, in the words "AI is unavailable: the provider's workspace
  usage limit is reached, until *the moment, in your time with UTC beside it*; an admin raises
  it in the provider's console". {{product}} refuses them itself and does not ask the provider
  each time, across all its processes. Hovering the chip shows the provider's own words. It
  lifts at the moment the provider named, when the next call asks the provider again. To lift
  it sooner, an admin raises the limit in the provider's console, then presses **Test** on
  Settings › Installation › AI, the AI (hosted) card. That one press still asks the
  provider, and any answer clears the limit for every feature. When the provider names no
  moment, {{product}} asks again after 10 minutes.

At phone width the chip keeps today's figure and its colour; the number of background features
on moves into the panel.

**Pressing the chip opens the spend panel** in place, on whatever page you are on; pressing it
again, the panel's × (**Close the spend panel**), or Esc closes it. The panel is the figures at a glance; each call's detail
is in History. It stays inside the screen, and when it holds more than the screen, it scrolls
within itself. The panel shows:

- **Today:** the spend, against the day cap with its share and the number of calls, a bar
  marked at 50% and 80%, and when the day's count resets; **yours today** (the calls you made);
  and today's spend by what started it, one line each: people's presses, the background
  features (how many are on, or none on), and **evaluations**: how many evaluation runs made
  calls today and what they cost together. **each in History** beside it opens History on AI
  evaluation calls, every run's calls and no one else's, one row per call.
- **Daily average:** over the last 7 and the last 30 complete days (today is left out, since it
  is not over).
- **This month:** month to date against the month's cap, which is the day cap times the month's
  days (the most the day cap lets a month spend), and what the month will come to by its last
  day at the rate so far.
- **Background features on:** each one by name, with its network, its trigger (what makes it
  call the model, and how many calls one finding makes), today's spend against its own day
  cap, the estimate it was turned on with beside its actual average day since, and **Turn
  off**; with none on, it says so. A feature its cap stopped says so, when it stopped and when
  it resumes. Its month against its month cap, and who turned it on and when, are on
  **Settings › AI**.
  **Turn off** is one press; it is the same action as on **Settings › AI**, recorded the same
  way, and its answer is drawn in the panel (see
  [Turn a background AI feature on or off](ai-background#turn-off)). Turning a feature **on** is
  only on Settings › AI, after its estimate.

Every figure is Mercury's own, from the record of AI calls, priced from the dated price table
in Mercury's code: **the provider bills what is actually spent**, and the provider's own
spending limit is the backstop. A call still in flight is not counted until it is recorded,
seconds later; while it runs, its hold (its counted prompt and its task's typical answer), or
its spend so far once it streams, is held against the caps so calls at once never pass them
together. The chip reads again on each recorded call and on each settings change,
over the live connection, and the panel reads again on each recorded call while it is open;
neither asks on a timer. An evaluation run from a host script records its calls in another
process, so they appear at your next page load or the next call recorded here.

**Needs attention raises a row only when someone should act:** today's spend at 50% and 80% of
the day cap, and once it is reached; a background feature at 50% or 80% of its own caps, or
stopped by one; a background feature running at 150% or more of the estimate it was
approved at; and the provider's workspace usage limit, while it holds. Each names both
amounts (the limit's row, the provider's words and the moment) and has **Open the spend
panel**, which opens this panel in place (see [Needs attention](needs-attention#sources)).
Mercury never raises a cap.

**Every AI call, with spend by feature, person and day**, at the panel's foot, opens History on
the AI calls, where [What it cost](history#ai-cost) has the last 7 or 30 days.

Who sees the amounts is not a choice yet: everyone who can make AI calls sees them.

## Self-healing in Auto {#self-healing-auto}

While any network's self-healing runs in **Auto** ({{product}} applies the fixes its policy allows
with no person), the top bar's **Status** dot turns amber and its menu carries a
**Self-healing** line, "Self-healing: Auto until Nov 14 18:00", the time in your own zone, with UTC on hover; an Auto with no expiry,
the Self-healing switch's own, says "Self-healing: Auto until turned off". With more than one
network in Auto it says how many ("Auto on 2 networks until …") and names the one whose Auto
ends first (one until turned off comes after every Auto with a time), the others on hover.
Selecting it opens that network's control strip at the top of
[Incidents](incidents), where its switches are. It reads the mode that is in
force, not only the one set: an Auto that has expired, is not confirmed, or is held by the
installation's stop switch is not Auto, and the chip goes the moment Auto ends; it reads itself
again once, at the first expiry, and an Auto until turned off gives it nothing to read again
at. In dry run or off nothing is
drawn: status is shown in the top bar by exception, and the sidebar is navigation only.

## Search {#search}

**Search devices, endpoints, pages and commands** is the box in the top bar (a button that opens
it, at phone width). As you type, its answers open under it in four groups: **Devices** of the
network the page you are on names (a name starting with what you typed first), **Endpoints**
(the hosts on its switches' ports, below), **Commands** (such as **Save all configs…**, **Run commands…** or **Export activity…**, found by their words
and the words they are known by, such as "write memory" or "backup"), and **Pages** (the
sidebar's). Text starting `show ` is offered to Run commands, filled in. A command opens where
it is done, never does it: Save all configs… opens Save's plan, which still asks you to confirm.
↑ and ↓ choose, Enter opens the chosen answer, and Esc closes them. With nothing found, Enter
opens a device of the name typed. The answers come from what {{product}} already holds; no
device or service is asked. Pressing `/` anywhere outside a field puts the cursor in it.

To find which port a host is on, type its hostname, its IPv4 or IPv6 address, or its MAC in any
common format (`aa:c1:ab:99:f6:e2`, `aac1.ab99.f6e2`, `AA-C1-AB-99-F6-E2`), whole or in part. The
answer says the device, the interface, the VLAN and when the host was last seen there, "edge1
GigabitEthernet1/0 · VLAN 10 · last seen 3 h ago", and opens that interface on the device's
Configuration tab. Past the network's `endpoint_stale_after_hours` the place is marked **stale**:
where the host was, perhaps not where it is. A host on a switch only its SDN controller knows, and
one seen on no port, open the Map. {{product}} reads the switches' MAC tables on a schedule. When the
network's endpoints have not been read, an address or a MAC says so instead of finding nothing.

Type a host's whole hostname, address or MAC and a fifth group, **Where it was before**, names the
places it held earlier, newest first, each with when it was first and last seen there. An answer
opens History's **Endpoints seen and moved** for that device. An address or a MAC also finds a host
no switch sees any more, and one whose switch was retired. {{product}} keeps these moves from the
release that began recording them, for the network's `endpoint_history_retention_days`.

Two more groups follow Pages. **Settings** finds a setting by the words of its label, its
description or its group ("drift", "backup window") and opens the card it is set on; a setting
no screen sets is not offered. **Incidents** finds the network's incidents by title, device or
id, the open ones first, each opening its own page. Both come from what {{product}} already
holds, as the Incidents list does; when the incidents cannot all be read, the answers say so.

## The rest of the top bar {#top-bar}

- **Search**: the box that finds devices, endpoints, pages and commands ([Search](#search), above).
- **Status**: one dot, and the word at laptop width, for what {{product}} itself is doing; it
  opens a menu of **Live updates** (whether this page hears changes as they happen:
  Connected, or lost and reconnecting), **Integrations** (how many of the configured
  integrations answered at their last probe, each failing one named on hover), **Self-healing**
  (only while a network is in Auto, above) and **Update available** (only while one is
  installable, [the update](update)). The dot takes the worst of them: red while the live
  connection is lost, amber while an integration is down or its probe is stale or a network
  is in Auto, the accent while an update waits, green when all is well. Esc or a press
  outside closes the menu.
- **Your name and the theme**: the menu under your name holds the theme, **System** (follows this device's setting),
  **Light** or **Dark**. The choice is kept in this browser only.
- **The name chip**: who {{product}} established you are, by your display name (the name set
  for you in Settings › Installation › Access and identity, else the part of your identity
  before the "@"), with "Signed in through Cloudflare Access as <name>" on hover. When you are
  not identified it reads **Not identified** and is a
  button: its hover, **<reason>: <note>. Click to check again.**, says why and that you can
  look but a gated action will refuse, and pressing it asks again, so a sign-in made since
  shows without reloading the page.
- **Open the menu**, at phone width, where the sidebar is a drawer: it opens the sidebar.
- **The help panel**: an info link opens its manual page in a panel beside what you are doing;
  **Close the help** closes it.

## Times {#times}

Times on every screen are in your time zone (your browser's, kept on your first visit; [Time
zone](installation-settings#time-zone)), named once beside the screen's first time; hover over
any time for the same instant in UTC, as the records keep it.

## Everything is read from what is committed

Every reader takes intent and saved configs as COMMITTED in git, never a file edited on the host's
disk. A file nobody committed governs nothing, so the record you can see in History is the
record the tool acts on.

## Merge, not replace

A deploy ADDS the lines intent has and the device lacks, and changes nothing else. A line the
device has and intent lacks is reported as residue and left in place. Removing a line is its
own operation, chosen line by line (see [Remove lines](removal)).

![Merge versus replace: a merge sends only the lines intent has and the device lacks, and leaves the device's other lines in place; a replace would remove every line intent does not name, which {{product}} never does.](diagrams/merge-and-mode-b.svg)

## Preview, confirm, result

Every operation that changes a device or the record works the same way:

1. **Preview.** The tool computes exactly what it will send and record, reading what it needs
   now, and shows it: the program, the gates it checked, and what it will NOT do.
2. **Confirm.** You confirm that preview. The confirm is bound to a hash of what you saw: if
   anything moved between the preview and the confirm (the device, intent, a template), the
   tool refuses and sends nothing, and you preview again.
3. **Result.** What happened, device by device, drawn from the record the operation wrote,
   so you can find it again later in History.

A button that asks for something says so on itself from the moment you press it: it greys out
and its words change to what is running (**Starting the dry run…**, **Probing…**,
**Approving…**) until its answer is drawn in place, and then it is itself again. While it says
it is working it cannot be pressed a second time, so one press starts one run.

Nothing you click goes quiet. When an answer cannot be drawn (the server refused without a
card, did not answer, or answered with nothing for that place), the place it would have
appeared says what could not be loaded, for example **Couldn't load the 6-hour view.**, and
keeps what it showed. Point at the words for the technical reason; **Try again** asks once
more. When the server refused with a reason that asking again will not change (the list it
named was deleted, say), the notice says that reason after its words and offers no **Try
again**. The notice sits in that place, below the control you used, so the control itself
never moves.

Every page also checks that it arrived as the tool sent it. If something between the tool and
your browser added scripts (a proxy rewriting pages, or a browser extension), the top of the
page says **This page arrived changed**, names each script, and says what to turn off.

## A fleet snapshot is a moment

A fleet snapshot tag (`baseline/<time>`) names one commit at which every device's saved config and
intent were recorded, and says what that moment EARNED: whether every device was measured at
its committed intent.

![What a fleet snapshot contains: one commit holding every device's saved config and every device's intent, named by the tag baseline/<time>, with what it earned recorded on the commit.](diagrams/baselines.svg)

Re-applying a fleet snapshot sends each device what it lacks from that moment (see
[Restore and re-apply a fleet snapshot](restore)). Credentials are always the ones held NOW:
a fleet snapshot older than a rotation would otherwise put back a password the rotation retired.

## Who did it

Every commit carries an `Actor:` and how that actor was established
(`Actor-Verified: access` for a person signed in through the tunnel, `host-shell` for a
command run on the host, `none` when neither could be established). Anything that changes a device or exposes a secret has a person
behind it.
