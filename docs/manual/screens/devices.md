# Devices

Every device in the network, searchable and filterable: a box searches by name or address,
and two menus filter by intent state (each state with its count) and by platform (each named
in words, such as IOS-XE; hover a row's platform for its key). Under a search or a filter,
the list says "Showing N of M".

## The list {#the-list}

The list opens with one sentence from its rows: the devices to look at, named (not answering,
then differing from their intent), then the others counted by what is not known or not done
(under an operation, waiting to be onboarded, not probed yet, intent changed since measured,
changed on the device since measured, at intent when last read and not read since).
With none to look at it says **Nothing known to be wrong.**, and **All N answer and run their
intent.** only when each does. After a search or a filter it speaks of the rows shown. It
redraws with the list.

With more than 50 rows to draw, the list is grouped instead, in the same order: one fold per
group, headed by its count ("3 not answering", "890 answer and run their intent"). Each device
sits in the first group that holds it, so the counts add up to the rows shown, and the headings
take the sentence's place. The groups to look at (not answering, differing from intent) are
open while they hold 50 rows or fewer between them; the rest are closed until you open them. A
search or a filter that matches 50 or fewer draws the one list again.

Each row: the device's status (Reachable or Not reachable, from the reachability reader), its address
and platform, whether it was at its committed intent when it was last MEASURED and by
what, and when that was. Hover the time to see when its saved config last changed. Onboardings
still pending are rows too, and open their own page. A pending row says where its onboarding
has got to as its page does, from the onboarding-progress reader's last read: "reachable:
ready to Verify", a ZTP device's stage ("ZTP: fetched its config; not reachable yet"), or
"pending: not read yet", the stage's detail on hover and "read <age>" after it; a ZTP device's
address says ZTP. The list draws itself again when that reader sees a pending device move.

**Switches a controller reports.** On a network with an SDN controller, a line under the list
counts the switches its controllers report that no device here is: none carries their datapath ID,
in NetBox or in a configuration {{product}} made. Open it for each one's reported name, datapath
ID, controller and ports up, with **Its flows** and **Plan it in NetBox**
([Plan a device](netbox-import#plan-device)). {{product}} adds none by itself. A network with no
devices of its own says how many its controllers report. Read: what the SDN reader last stored,
never a switch or a controller.

**OpenFlow switches read through a controller only.** A switch NetBox marks for OpenFlow that
{{product}} cannot sign in to (NetBox gives it no management address, or it is left out of the
device list) is still one of the network's switches, so a second line under the list counts
them. Open it for a row per switch: its name (opening it on SDN › Switches) with why it is not a
device here, as the device list gave it; "OpenFlow switch via" the controller that lists it; its
datapath ID; Connected, or Not listed by a controller; its ports up; and **Flows** and
**Responses** where a device has Show commands. Until a NetBox network's device list has loaded
once, the line says so in place of guessing. A network with none of its own devices counts them
in its sentence. Read: the committed NetBox export, the SDN reader's stored switch list and the
device list, never a switch or a controller.

## Under a planned operation {#planned}

A device an operation is working on reads as that operation in its status, amber and linked
to the page whose card is the operation's: "Reloading · step 4 of 6 (wait) · back by ~18:12
MST", "Deploying · step 7 of 9 (verify)" (who started it is on hover). A device inside a
planned-restart window that is not reachable reads "Restarting as planned · back by ~…". A
device the operation's preview said Mercury loses its path to (a Reload's **What else goes
down**) reads "Unreachable as expected · edge1 reloading · back by ~…" while it does not answer;
one that still answers is drawn as reachable, since the prediction did not happen. "Back by" is
the operation's own window for its device, and the window's end plus the settle time (19
minutes) for a predicted one; inside that time Needs attention holds the same signals
([Restarting as planned](needs-attention#restarting-as-planned)). Past it, a device still down
is red, naming what it outlasted: "Not reachable · overdue after edge1's reload (back by 18:31
MST)"; each time is in your time zone, its UTC on hover. A device only being read (a capture,
show commands) is drawn as it always is. The list
redraws when a hold ends or a window is declared, and as an operation steps, at most once in 5
s, so a batch over a large fleet does not redraw it for every device's every step.

## Drained {#drained}

**Switched off for now:** in a network managed in band, the manager's own polling crosses data
interfaces at about the rate customer traffic does, so interface counters cannot tell a
drained device from a quiet one. No badge is drawn and no alert is held back until Drained is
measured from customer traffic by address. What follows is how it worked while it was on.

A **Drained** badge beside a device's name (and in its page's header) is MEASURED, never set
by hand: every interface that is up, not a loopback, not in a VRF, and not the device's
management path (the interface its saved config gives the management address) carried less than
10 unicast packets a second, in and out, for 3 minutes (a floor set above the manager's own
polling), read from the interface counters Prometheus already scrapes. Its words name each interface, its rates now and since
when it has been quiet. It goes when traffic rises again. A device with no saved config, or whose
management address is on no interface in its saved config (a loopback), is not judged, so it is
never drawn drained. Needs attention lists a Grafana alert on drained devices only under What
was checked instead of raising it as a row. Mercury's drained reader measures every network
once a minute; the list and the header draw what it last measured (the badge's hover says
when) and never ask Prometheus when the page opens. A measurement that failed keeps the last
good one, and the list says so.

A measurement is any save that read the device and compared it with its saved config: a capture,
a deploy's or restore's read after the push, and a Save all configs that found it unchanged (which
records its decision in a commit of its own, naming every device it read). The intent state
is the newest measurement's, read from that commit, never by reading the device now, and it
is drawn only while nothing that measurement was judged against has moved since. When the
device's committed intent, the network's monitoring profile or the template library has a
commit after it, the row says **intent changed since measured** instead, and its hover names
what changed, when, and what the measurement had read: the recorded "differs" or "at intent"
may no longer be true. When the network's last drift check read the device after that
measurement and found its running config differs from its saved config, the row says
**changed since measured**, amber, and its hover names when the check read it and how many
lines changed, for the same reason. An "at intent" whose newest evidence (the measurement, or
a later drift check that found the device unchanged) is older than 2.5 times the drift
check's schedule says **at intent when last read**, grey: it was true then, and nothing has
read the device since. A capture or Save all configs (see [Save running config and Save all configs](capture)) brings it
up to date. The device page's Overview shows the same state, from the same reading, while
its Intent check (which compares the saved config with intent now) agrees; when the check answers
otherwise, the Overview's Intent state says the check's answer, compared now, and names this
list's state as the list's until a capture or Save all configs measures it again.

A Save all configs that changed some saved configs before 2026-10-02 named only those devices, so an
unchanged device's read in it is not recoverable; its last measurement reads as the save
before.

## Status {#status}

Whether {{product}} reaches the device now, from the reachability reader's last read: it
probes every device of every network every few seconds (ICMP, or a TCP connection to port 22
where ICMP is not permitted), and judges by consecutive misses, so one missed probe is never
"not reachable". The list draws what the reader last stored; loading it probes nothing.

- **Reachable**: fewer consecutive misses than the threshold; "since" says how long it has
  held.
- **Not reachable**: the misses reached the threshold; "since" says when.
- **not probed yet**: the reader holds no answer for its address yet.
- **No login**: NetBox lists the device, but {{product}} has nothing to sign in to it with
  (no management address, or no credential it can use); hover it for which. No probe is
  made.
- **Pending onboarding**: an onboarding not yet verified; its Intent cell says where it has
  got to.
- **An operation's words**, such as "Reloading": the device is under a planned operation
  ([Under a planned operation](#planned)), linked to it.

## Intent {#intent}

Whether the device ran its committed intent when it was last **measured**: the newest
capture or Save all configs that read it records the answer in its commit, and the cell
draws that answer while nothing it was judged against has moved since. **Last measured**
says when that was and by what, or when the drift check last read the device and found it at
that saved config ("the drift check, its saved config unchanged"), whichever is newer; hover
it for when the saved config last changed and the measurement the answer came from. The cell
redraws when a saved config, intent, the monitoring profile or the template library moves;
it never reads a device.

- **at intent**: the measurement found the running configuration at its committed intent.
- **differs (+n -m)**: it found lines on the device that intent does not have (+) or lines
  of intent the device does not run (-); the device page compares it now.
- **intent changed since measured**: a commit to its intent, the profile or the template
  library came after the measurement, so its answer may no longer be true; hover for what
  changed and when.
- **changed since measured**: the drift check found the device differing from its saved
  config after the measurement.
- **at intent when last read**: at intent, but its newest evidence (the measurement or a
  later clean drift read) is older than 2.5 times the network's drift check schedule; drawn
  grey, never green.
- **not recorded at capture**: the measurement that read it recorded no answer for it.
- **no intent**: the device has no committed intent.
- **no saved config**: no capture of it is in the saved config history read; **no saved
  config in the last N saved config commits** when that read reached its bound.
- **pending**: a pending onboarding's row says where its onboarding has got to instead
  ([The list](#the-list)).
- **unknown**: what the answer depends on could not be read (the history, intent's
  commits, or whether intent moved since); hover for which.

## Startup {#startup}

What the hourly startup check last read of each device: **accounts saved** when every
`username` line of the running configuration was in startup, **accounts not saved** when one
was missing (a reload would boot without it), **unknown** when the check could not read the
device, **not checked** when the check has not recorded it, and **none** on a pending
onboarding's row, which is not onboarded yet. The check compares the
accounts only, so the column never says the whole startup matches running; hover a badge for
what the check found. An unreadable check record is said above the list.

## Selecting devices {#selection}

Tick devices and the bar above the list names them, with **Actions** and **Clear selection**.

The box in the table's head (in the bar, when the list is grouped), **Select the N shown**, ticks every row the list shows, in closed groups too, under the
current search and filters (a device pending onboarding has no tick, so it is never one of
them), and unticks them again; with only some rows ticked it shows a dash. The list draws
every device that matches, so with every row shown ticked the selection is **all matching**,
and the bar says so: "All 412 matching selected" under a search or filter, "All 900 selected"
without one. An action then receives the search and filters, never the names, and works out
the devices itself from them, the same way the list did; its plan or preview names how many
and each one, so a device that came to match since the list was drawn is named there before
anything is done. Untick one row and the selection is the ticked names again.

The Actions menu:

- **Plan a deploy for the ticked devices…** opens Devices › Plan a deploy: the page draws at
  once and its preview plans once it has drawn ("Planning 3 devices in the order chosen…"),
  each device's whole committed intent planned together, the devices in a rollout order you can change, each
  device's exact program and what it holds back, then one confirm. Drag a device by its grip,
  or use Earlier and Later (the keyboard's and touch's way): the order changes on the page at
  once and plans nothing, since no device's program depends on its place, and a device let go
  outside the list stays where it was. Leave out plans the batch again without that device.
  The confirm sends the order the list shows, and is refused unless it names exactly the
  devices confirmed. The batch runs as a job, one device at a time in that order, each
  verified and rolled back alone, and stops after repeated failures. While it runs, the
  preview says so and its controls do nothing; once it has ended, the preview says that. Merge-only: lines a device holds that its intent lacks
  stay; Remove lines is on each device's page. See [Deploy](deploy).
- **Save (<count>)…** opens Devices › Save for the ticked devices: each saves its running
  configuration to startup, is read back, and is recorded as saved config, one commit for the batch.
  You may leave the page once it is confirmed: **In progress** lists the Save once it ends
  (amber when only some devices were saved), and opens Save on its result.
  See [Save to startup and as saved config](save).
- **Change across the (<count>) ticked…** opens the change's form on Configuration › Intent
  for the ticked devices. Under **Where**, the change goes to each device's own intent (the
  default) or to shared settings every ticked device takes, which may reach devices beyond
  them; the plan names each. It is the same plan, one approval and run as a shared settings
  change: each device's program, previewed, approved once by its hash, committed once, then a
  canary and batches, the first failure stopping the run. See
  [Plan a shared settings change](fleet-change).
- **Run commands on the (<count>) ticked…** opens Run commands with the ticked devices chosen;
  nothing is asked until you press **Run** there. See
  [Run commands](show-commands#new-read).
- **Save every device of <network> (<count>)…** opens the same Save for every device in the inventory;
  it is Save all configs: it asks for a fleet snapshot, earned when every device was saved and recorded at
  its committed intent, and the result says which, or why not.
- **Save the devices of <network> with no saved config…** opens the same Save for every device of
  the inventory with no committed saved config, decided from the network's repository; the plan
  names each device it left out, and says so when none is left to save. See
  [the devices with no saved config](save#no-golden).

The rows ticked are kept when the list redraws.

## In progress {#in-progress}

While anything runs, **In progress** sits above the list: the same read as the top bar's In
progress chip, as a short list. Each row names the device, the operation, the step it is on (in
its stepper's words), who started it and since when, and opens its live stepper: **Open its
stepper** for a console run (an out-of-band onboarding, a survey or a kick-start: the run's own
page, since a device being onboarded may have no page yet), **Open its card** or **Open
<device>** for any other operation (the device's page). It redraws as operations step and end,
never by polling, and is absent while nothing runs; holds that cannot be read are said, never
drawn as nothing running. See [What is running now](getting-started#in-progress).

## Add device {#add-device}

**Add device…** opens a card above the list for a NEW device in this network (the top bar's
network picker chooses which). Fill in its name, platform and role, how it gets its address
(static, a DHCP reservation, or ZTP, where the tool reserves the address and serves the
configuration), the address, mask and MAC that source needs, the interface the address goes
on, a gateway when this host is not on the device's subnet (behind a relay, left blank it is
the relay's own address, and the review says so), the **Route option (3)**, the **Platform management port**
(optional: a separate port the platform manages itself on, apart from that address), and the
DNS domain. A platform not yet onboardable would be listed and disabled, with its reason; no
platform is held back today.

Above the fields, **Planned in NetBox** lists the devices NetBox holds as Planned that are not
in {{product}} yet, those in this network's part of NetBox first and the others folded under
them. **Use edge1** fills the form with what NetBox holds of it and says what is still to be
given. See [A device NetBox already holds](onboard#netbox-planned).

**Route option (3)** sits under Gateway and is drawn only while Address from is ZTP. It offers
**None (D4)**, the default, which sends the device no route option, and **The relay's own
address**, for a device behind a DHCP relay whose AutoInstall needs a route to fetch its
configuration from off its subnet; it is never a DNS server. Chosen for a device on a subnet this
host is on, the review refuses it. The review says which was chosen ("offering option 3
(routers) …" or "with no option 3"), and the reservation and its record keep it. See [ZTP behind
a relay](onboard#ztp-behind-a-relay).

**Out-of-band (console)** is the fourth source: for a Planned device whose console path NetBox
holds and whose console-server port Mercury has a record for (else it is disabled, its reason
and the link that fixes it under it). Chosen, every address field leaves the form: **Review the
plan** draws ONE review with everything derived and the exact console program, and one button,
**Onboard <device> through its console**, whose run creates the device, types its static
address, copies its bootstrap and waits until it answers SSH. See [Out-of-band onboarding: one
decision](onboard#out-of-band-onboarding).

**Discovered devices** opens the devices asking for an address on the ZTP segment that the tool does
not know, each with **Pick…**, which opens this card with the MAC it asked with: see
[Onboard devices: Discovered](onboard-discovered).

**Review the plan** creates nothing. It shows every reason the device cannot be onboarded at
once, and otherwise the startup configuration it will boot (with a placeholder for the
one-time password, which is generated at Create and never sent to the browser), what Create
will make, and what it does not do; **Change the fields** goes back to the form. **Create
<device>** builds the plan again holding the device's name, and refuses, naming each value
that moved, if it is not the plan you reviewed; it needs a verified person. The result says
the device is PENDING (created, never reached), and **Open <device>'s page** goes to its
pending page, where Verify, the bootstrap configuration and Abandon are; **Add another**
opens an empty form. A device whose console survey is recorded is offered its console card on
the result too, and on its pending page after (see [Out-of-band ZTP: through the
console](onboard#out-of-band-ztp)). See [Onboard a device](onboard).

## Adopt a device {#adopt}

**Adopt a device…** opens a card for a device the tool did NOT build: one already running,
with a working login somebody gives. Fill in its name, management address, platform and role,
and that login. Adopting adds the tool's own account, and the tool signs in with that from
then on; the login you gave is left as it is unless you turn on **store it as a hash (same
password)**. **Read it and preview** reads the device over the login and sends nothing: it
shows every check by name (each reason it cannot be adopted, all at once), the lines it will
send (masked), what a save makes permanent, and what it does not do. The password is never
drawn back, so **Adopt** asks for it again, with why; it needs a verified person, reads the
device again and stops, sending nothing, if it moved since the preview. The card follows the
run's steps and then draws each one's outcome. A run that stops can be run again from the
start: it resumes where it stopped, proving the account it added rather than adding it twice. An adopted device's result names what finishes
it, in order: **Seed <device>'s intent…** (the fidelity and one commit as its intent), then
**Export the emergency access backup…**. See [Adopt a device](adopt).

## A pending device's page {#pending}

A device created and not yet reached has no tabs: its page shows its onboarding state, its
address and how it gets it, and three actions (and, for a device onboarded through its
console, the console card), each answered in place.

**<device> onboarding progress**, with a ZTP, DHCP or static badge, says when to press Verify.
Its five steps (identity, first-boot config, confirmed, waiting for it, arrival) are on the one
stepper, and the time on Waiting for it counts from the device's Create. The card draws itself
again whenever Mercury's onboarding-progress reader sees something move (it reads every 10
seconds: a ZTP device's stage, and whether the device answers), and when anyone creates,
verifies or abandons an onboarding; nothing on the page polls. Once a ZTP device has fetched
its configuration (a static or DHCP device at once), the reader probes its address the way the
online dot does, ICMP and then a TCP connection to port 22, sending nothing and trying no
login: **Reachable: ready to Verify** says it accepted, with which probe and when; **Not
reachable yet** says it did not. For ZTP the card states the stop rule, "no fetch 15 minutes
after boot: stop", and marks it in amber once 15 minutes have passed since the device asked
with no fetch of its own: since its first request to the responder, else Kea's last
transaction with it for its lease (the tool cannot see the boot, only the device asking). A
device that has not asked yet is waiting for it to boot and ask, never marked, however long
ago it was created. The wait is also
listed in the top bar's In progress chip ([What is running now](getting-started#in-progress)),
until Verify or Abandon ends it.

Its last Verify or Abandon is drawn beside its facts, when there is one of its own: a run of
the same name before this device's Create (a retired device's Verify, an earlier onboarding's
Abandon) is that device's, never this one's, and stays in History.

- **Verify…** reaches the device and reads it (sending nothing), then shows what Verify will
  send; **Verify** confirms that preview. See [Onboard a device](onboard#phase-two-verify).
- **Get the bootstrap config…** shows the configuration the device boots with, its one-time
  password in the clear. It is a reveal: it needs a verified person and a reason, offered
  filled in as "to load <device>'s first-boot config" (change it if that is not why), and both
  are recorded.
- **Abandon…** shows what abandoning would remove, step by step, removing nothing; **Abandon**
  confirms it, and is refused, removing nothing, if what it would remove moved since you
  looked.
- **Console**, under the three, for a device onboarded through its console (out-of-band ZTP):
  when its console survey is recorded, **Kick-start <device> through the console…** (the survey
  found it factory-blank) or **Survey <device>'s console again…** (it did not) opens the console
  card in place, the same card Add device opens; with no survey recorded, the page draws the
  device's console path as Mercury read it with NetBox's Planned devices and offers **Survey
  <device>'s console…** when it has one, and draws nothing when it has none. A survey or kick-start draws its steps on the one
  stepper from the moment you confirm, each filled as it runs. See [Out-of-band ZTP: through
  the console](onboard#out-of-band-ztp). A device onboarded by the one-decision out-of-band
  run (Address from: Out-of-band (console)) is offered neither: its console was its run's, so
  **Console** says how its newest console run ended, and when, with **Open its console run's
  page** for its steps and record; its progress says the run sets it up, never "boot it".
