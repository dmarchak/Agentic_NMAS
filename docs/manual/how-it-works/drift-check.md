# Check drift

The drift check reads every device in the network and compares its running configuration with
its committed saved config. It changes nothing on any device and nothing in the repository: it
records what it found, names every device it could not check, and queues one item for each
device that has drifted, for a person to resolve. What drift is, and what does not count, is
on [Drift](drift).

![The drift check: the inventory is the population; each device is skipped with a reason, read once, or found unreachable; each read is compared with the committed saved config; a drifted device queues an approval item; the run is recorded and every device lands in one bucket.](diagrams/drift-check.svg)

## The run, step by step

The same run serves the schedule and Check now, on the Drift checks card of Settings ›
Diagnostics. A run is for ONE network, named, and the schedule runs every
network on its own: each has its own next run (its last run plus the interval), its own on/off
switch and its own record, whichever network the tool is showing. The interval is the
installation's (the card's schedule) unless the network sets its own, **Drift check** on its
Network settings tab (minutes, 0 for the installation's); a changed interval moves that
network's next run at once, counted from its last run. The card has a row per
network, and its Check now and Turn off or Turn on act on that row's network.

1. **Take the population from the inventory.** Read: the network's inventory, every device in
   it. Sent: nothing. Recorded: nothing. The inventory,
   not the saved config store, is what is checked, so a device without a saved config is named instead of
   being absent. An empty inventory ends the run with "Inventory is empty, nothing to check".
   Three kinds of device are outside config drift and are named with their reason, never
   read: a host (a Linux server Mercury manages services on has no saved config); a device with no
   login; and a device whose platform Mercury keeps no saved config for (an Arista or ProCurve
   switch, an Open vSwitch server: Mercury keeps a saved config only for a platform whose
   configuration it parses). See [the buckets](#buckets).
2. **Set aside what cannot be checked.** Read: whether the device is stale, and its saved config as
   committed in git. Sent: nothing. Recorded: the device and its reason in the run's
   "not checked" list. Four reasons: no longer in NetBox for this list (a stale device of a
   NetBox-sourced list, which nothing acts on); the saved config is refused (a file nothing
   committed, or a commit with no `Source:`); no saved config yet; held by an operation (a
   deploy, a restore or another operation is changing the device, so its saved config and
   its running config may stand either side of that change). A held device is named with
   what holds it, and the next run reads it.
3. **Read the device.** Read: one `show running-config` per device, up to six devices at
   once. Sent: that one show command, nothing that changes the device. Recorded: nothing yet.
   The read is judged before it is compared: output that came back stitched together (a
   second `end`, a prompt, an echoed command, another device's hostname, or far larger than
   its saved config) is refused as unreliable, and that session is closed and never read again. A
   device that cannot be read, or whose read is refused, goes to the run's unreachable list
   with the reason. A device an operation took while it was being read is set aside as held
   (step 2), never compared.
4. **Compare with the saved config.** Read: nothing new. Sent: nothing. Recorded: nothing yet. Both
   sides lose the lines that change with nobody changing anything, and the device's own
   self-signed certificate (see [What counts as drift](drift#what-counts)); the rest is
   compared line by line, in order.
5. **A clean device closes what is stale.** Read: the approval queue. Sent: nothing.
   Recorded: every pending drift item for that device, queued by an earlier run, is withdrawn
   with the reason (this run found the device at its saved config under the current rules). A
   withdrawn item is neither approved nor rejected.
6. **A drifted device queues one item.** Read: the approval queue. Sent: nothing. Recorded:
   one pending approval item (`update_golden_config`) naming the device and carrying the diff
   (its first 200 lines). If the device already has a pending drift item, no second one is
   queued.
7. **Account for every device.** Read: nothing. Sent: nothing. Recorded: nothing yet. Each
   device lands in exactly one bucket, and a device that landed in none is reported as a
   defect in the checker, never dropped from the total.
8. **Record the run.** Read: nothing. Sent: nothing. Recorded: the run's result and its time
   in the list's drift state, which the Drift checks card, Needs attention and the device page
   read.

## The buckets {#buckets}

Every device in the inventory ends the run in one of these:

- **Clean**: read, and the same as its saved config. The run names each clean device and when it
  was read, so a self-healing incident standing on that device's departure ends on the read
  ([Standing](heal#standing)); a device the run did not read ends nothing.
- **Drifted**: read, and different from its saved config, with the number of diff lines.
- **Not checked**: stale, saved config refused, or no saved config, each with its reason.
- **Unreachable**: the read failed or could not be trusted, with the reason. The device may
  have answered: a refused read is listed here too, so read the reason.

A device outside config drift (a host, a device with no login, a platform with no saved config) is
in none of them and is not counted in M below: the summary names it after "Not in config
drift", and Needs attention says how many there are and why under What was checked, never as
a row, because there is nothing to compare and nothing for a person to do. Its page's Since
last capture row reads "not in config drift, never checked" with the reason.

The summary always states the coverage, "checked N of M", where N counts clean and drifted
devices and M is the inventory. "All 7 checked device(s) clean (checked 7 of 9)" is a
different sentence from "checked 9 of 9", and the other two are named after it. A regenerated
self-signed certificate is named in the summary as not drift.

## Scheduling {#schedule}

- **The interval** is one setting for the installation, 4 hours by default, set by the Drift
  checks card's Every and Save. Saving it rebuilds every network's next run from its last run
  and the new interval, and the change is recorded with who made it.
- **The first run** after the tool starts, on an install that has never run a check, is 5
  minutes after start. After that, the next run is the last run's time plus the interval, so
  the schedule survives a restart.
- **The next run's time is kept in memory.** Editing the state file does not move it; Check
  now does.
- **Check now** starts the network's check at once, in the background, and the card redraws
  when the run is recorded. It refuses while a run of that network is already in progress, by
  anyone and from any process (the scheduled run, another person's Check now, a script),
  naming when it started, what started it and which process; one run per network at a time.
  A row whose run another process holds reads "checking now" and says who. A scheduled run
  that finds one in progress tries again a minute later.
- **An unreadable state file pauses the schedule.** The network's row reads "unreadable" with
  why; nothing is written over the file (a refused write keeps a copy beside it), and the
  schedule resumes once the file is readable again or moved aside. A run whose result cannot
  be recorded is not shown as done: the row stays "unreadable".
- **Each network is checked on its own.** Its state (last run, switched off or on) is kept per
  network, and the schedule runs every network that is due, whichever network the tool is
  showing.

## After a planned operation {#after-window}

A run that meets a device inside a planned window (it is restarting, or the operation said it
would be out of reach) cannot read it, and that is the operation's effect: no row is raised for
it. Once the window and its settle time are over, the schedule reads that device again by itself,
within about a minute, instead of leaving it unread until the next run. It is read once: what
that read finds is its drift row, clean, drifted or not readable, and a device still not
answering is raised then. The read is recorded as {{product}}'s, after a planned operation. While
the network's checks are switched off, nothing is read.

## Switching it off is recorded {#disable}

Each network's row on the Drift checks card has **Turn off** or **Turn on**. Switching it off records
when and by whom (the verified person, when there is one), in the drift state and in the
installation's settings record, and the row shows who and when. While it is off, Needs
attention carries a row saying so, naming who switched it off, with a link to the card.
Switching it back on schedules the next run one interval from then.

## What the queue does with a drift item {#queue}

- **Saving the device's running config closes its item**: its Needs attention row offers
  **Save <device>'s running config…**, which opens the Save running config card on the
  device's page, where a capture reads the device again now and records nothing until you
  confirm (see [Save running config and Save all configs](capture)),
  and **Deploy intent to <device>…**, which puts intent back instead. The queued diff is what the check saw at the
  time, context only, never sent or recorded. (Today's Approvals tab, with its Approve and
  Approve all, left with the AI family on 2026-10-14.)
- **An item is withdrawn** when a later run finds the device clean, or when a saved config is
  recorded for the device (a capture, Save all configs or a deploy). Recording a saved config also marks that
  device clean in the stored run, saying by what and when, without reading it again.
- **An item expires** 48 hours after it was queued. Expiry never executes anything.

Restoring the device from its saved config is the other resolution, and it is not queued: it is on
the device page (see [Two ways to resolve drift](drift#resolve)).

## Where the result shows

- **Needs attention** draws one row per device the last run did not clear: drifted (danger,
  with a queued item folded into it), not checked (warning, with what to do), unreachable
  (unknown). It also draws the checker's own state: switched off, never run, a failed run, or
  a last run older than two intervals. A device with no saved config is asked for a capture; an
  observe-only one is asked for a capture alone, since Save also writes its startup
  configuration, which observe refuses. The devices outside config drift are one sentence
  under What was checked.
- **The device page's Overview** shows the Drift row for that device from the same stored run.
- **The Drift checks card** (Settings › Installation › Diagnostics) shows each network's last
  run, its summary with the coverage on hover, the next run and the schedule.

No page reads a device to draw a drift row: every row comes from the stored run.

## Check drift now, one device {#one-device}

The device page's **More › Check drift now…** opens a card that reads that one device now,
the same read and comparison the scheduled run makes, of it alone: the read-only way to
confirm a revert from the device itself. Its **Check drift now** is busy until the read
answers, and the card says what it found: at its saved config, differing by some changed lines, or
why it could not check.

- What it found is merged into the network's stored run: the device's drift row clears, or
  says the lines that differ and when the device was read. The other devices' entries and the
  network's schedule are left as they were.
- A run of the same network already in progress refuses it by name; the run reads the device
  too.
- It sends nothing to the device but the read, and changes neither its saved config nor its intent.

## What the check does not do {#not}

- It sends nothing that changes a device, and writes nothing to the repository.
- It never compares with intent: a clean device can still depart from its intent.
- It never resolves drift. Save running config or restore is a person's choice, previewed and
  confirmed.
- It does not record since when a device has differed, only when the check saw it.
- A run does not check devices outside the network it names; the schedule runs each network
  on its own.
