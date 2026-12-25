# Drift

Drift is a difference the tool did not make: the device runs something its record does not
say it runs. This page says what the tool compares to find it, what it deliberately does not
count, and the two ways to resolve it, which mean opposite things.

![The three records and the comparisons between them: the device against its saved config is drift (the drift check); the saved config against intent is a departure from intent (every capture); the device against intent is what a deploy plan would send.](diagrams/drift.svg)

## Three records, three comparisons {#comparisons}

The tool keeps intent and the saved config for every device, and the device itself is the third
record (see [The model: intent, saved config, device](getting-started)). Each pair answers a
different question:

- **The device against its saved config** is *drift*: the device changed since the tool last
  recorded it. The [drift check](drift-check) asks this on a schedule, and the device page's
  **Since last capture** row shows its last answer, named for what it compares: a saved config is
  the record of the device's last capture, so this says whether it changed since then, never
  whether it is right.
- **The saved config against intent** is a *departure from intent*: what the tool recorded is not
  what the device should be. Every capture computes it, every saved config commit carries it as an
  `Intent-Match:` trailer, and the device page's Intent row shows it.
- **The device against intent** is what a deploy would send. A [deploy plan](deploy) splits
  its lines into the ones your edit asked for, the ones restoring a departure (lines the
  device had at a recent capture and lost since, named with the capture that first lacked
  them), and the ones already pending before it from an earlier edit never deployed.

A device can be clean on one comparison and not on another. A device at its saved config can still
depart from intent, and a device whose drift check is clean says nothing about intent at all.

## A captured out-of-band change is never clean {#out-of-band}

A change made by hand (at the device's console, say) and then captured is part of the saved config,
so the drift check finds nothing changed since that capture. That is never drawn as a pass.
When a device's last saved config is a capture (Save running config, Save, Save all configs) whose commit recorded it
departing from intent, and a line of that departure is one no rule explains now (see the
Intent row on the [device page](device-page#overview)), the **Since last capture** row is a
warning: "unchanged at the last run, but its last capture (`<commit>`) took in a change made
outside Mercury that differs from intent (1 line in intent not on the device, 1 line on the
device not in intent): changed out-of-band, by console per
SYS-5-CONFIG_I; it is not at its intent (see Intent)". How it was changed is the device's own
word, read from its log when the capture was recorded and kept in the commit's `Out-Of-Band:`
line ([Save running config and Save all configs](capture)); the saved config's history marks the commit the same way. The
warning clears when the departure does: intent adopting the line, or a deploy that removes it
bringing the device back and a capture recording it. A departure only rules explain (a VTP
switch's VLANs, order only, a line Mercury does not model, the device's own certificate) is not
an out-of-band change and is not flagged.

## What counts as drift {#what-counts}

The drift check compares the running configuration with the committed saved config, line by line,
in order. Before comparing, it removes from both sides the lines that change with nobody
changing anything:

- blank lines and lines that are only `!`;
- the banner a read starts with (`Building configuration`, `Current configuration`);
- the change and save comments (`! Last configuration change`, `! NVRAM config last updated`,
  `! No configuration`), and the header lines the tool writes at the top of a saved config
  (`! Saved config`, `! Saved:`, `! Source:`);
- every other comment line (`!` followed by words, outside a banner), said in one line when
  the comments differ: a device writes some itself (a licensing state, for instance);
- `version`, `ntp clock-period` and `upgrade fpd` lines;
- the device's own self-signed certificate (below).

Everything else is drift, including a line that only moved: the comparison is ordered.

The check runs every 4 hours by default (Settings › Installation › Diagnostics sets the
interval), the first run 5 minutes after the app starts. A device a run could not read because it
was restarting as planned is read again once its window is over
([after a planned operation](drift-check#after-window)).

## A regenerated self-signed certificate is not drift {#certificate}

A device with secure HTTP or RESTCONF on makes its own self-signed certificate
(`crypto pki trustpoint TP-self-signed-<digits>` and its certificate chain), and makes a new
one when it boots without one. The new one has a new body and often a new trustpoint name,
with nobody having changed the configuration.

So the comparison removes the device's own `TP-self-signed-<digits>` stanzas from both sides,
and says in one line that the certificate was regenerated instead of drawing its hex. Only
that trustpoint is removed: a CA-signed trustpoint is configuration somebody chose, and a
change to it is real drift. The saved config itself still records the certificate verbatim.

## What drift is not {#not}

- **Not a judgement of which side is right.** The check finds a difference; it cannot know
  whether the device or the record is the one to keep.
- **Not a departure from intent.** The drift check never reads intent.
- **Not timed.** A drift row says when the check saw the difference, never since when it has
  existed.
- **Not fixed by anything automatic.** Nothing resolves drift without a person confirming a
  preview.

## Two ways to resolve drift {#resolve}

Each way moves one record toward the other, and each asserts something different. Both are on
the device page. The Overview's Since last capture row, when it has changed, opens in place: the lines the check kept (masked,
cut at 200 lines), what the device's log says about the change, and three choices: **Keep
it** (**Save running config**, the first way), **Put intent back** (**Plan a deploy…**, which sends what
intent holds and the device lacks) and **Remove lines…** (the lines the device holds
and intent lacks, only those you tick, each with a reason). Restore, the second way, is on the
device's More menu.

**A change from outside Mercury that broke something is never offered Save running config** (the
operator, 2026-11-09). When self-healing's incident for the device holds its configuration
change, judged not Mercury's, and a symptom at the same time (an alert, an adjacency down, a
logged drop, on the device or inside its blast radius), capturing would record the fault as
the approved state, which self-healing would later put back. The device's drift card and its
[Needs attention](needs-attention) row then offer two actions: **Put it back to intent…** (the
device's [Restore intent](restore-intent), which reads the device now and makes it exactly its
intent, so it needs no capture first) and **Keep it: add it to intent…** (its
[Keep device](keep-device), which takes the lines from its saved config, so you type none, and
asks for that to be saved first while the device has changed since it), and say whose change it was, when, and what broke. Save
running config stays offered where the change broke nothing. Where self-healing holds no
incident for the change, Needs attention's own rows count the same way: when another of its
rows says something is wrong with the device now (it is not answering, an alert fires, an
adjacency is down, or a flap or a duplicate router-id is logged), the drift row and card offer
Put it back to intent and Keep it, and say why Save running config is not offered.

1. **Save the running config as the saved config** ([Save running config and Save all configs](capture)). Asserts:
   *the device is right, and the record was behind it.* The device is read now, the change is
   previewed against the saved config and against intent, and the confirm records it as you.
   Capturing a change nobody made on purpose makes it part of the record; one that departs
   from intent is marked as taken in out-of-band ([above](#out-of-band)).
2. **Restore the device from its saved config** ([Restore and re-apply a fleet snapshot](restore)).
   Asserts: *the record is right, and the device moved away from it.* The saved config is re-applied
   through the deploy path. It is merge-only: it sends back lines the device lost or changed,
   and a line the device gained is reported as residue and left in place. Removing it is its
   own operation ([Remove lines](removal)).

A queued drift item is a [Needs attention](needs-attention) row. Nothing approves it: it
closes when a capture records the device's saved config (the first way, still previewed and still
confirmed), or expires after 48 hours, and its expiry does nothing.

## Resolving a departure from intent {#resolve-intent}

When a capture or the device page shows the saved config departing from intent, the tool names the
ways out and what each asserts. It never offers one as a single click.

- **A line on the device that intent lacks:**
  - *Remove it from the device* (Remove lines, ticked in the deploy plan with a stated reason, then
    capture). Asserts the device is wrong and intent is right. Sent only where the platform
    was measured to remove exactly that line; otherwise the plan refuses it, naming why, and it
    is removed by hand.
  - *Adopt it into intent* (edit intent and commit the line). Asserts the device is right and
    intent will deploy it from now on. A deliberate edit: a hand change adopted by reflex
    becomes what the tool calls intended.
- **A line intent has that the device lacks:**
  - *Deploy it.* Asserts intent is right and the device is behind it.
  - *Remove it from intent* (edit intent). Asserts the device is right and intent was wrong.

A device whose intent, monitoring profile or template changed after it was last saved, and which
no deploy has reached for an hour, is named on [Needs attention](needs-attention): "edge1 holds
settings in intent that nothing has sent". A change across many devices that stopped leaves one
on every device it never reached. There is one row for each network, however many devices, and
its action opens the deploy plan with them chosen.
