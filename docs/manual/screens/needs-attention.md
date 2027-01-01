# Needs attention

The landing page answers one question: does anything need you?

## Setting up a network {#setup}

While the network is not set up yet, the page opens with **Set up <network>** and its steps,
each with a mark (filled when done), a link to the page where it is done, and why it is or is
not done yet:

1. **Add a login profile** (optional): the username and password {{product}} signs in to
   devices with. Optional because a device can carry its own login. Opens Credentials.
2. **Add your devices**: by address, by DHCP or by zero-touch provisioning. Opens Add device.
3. **Save each device's running config**: the record every change is compared with. Opens
   Devices, showing those with no saved config, where Actions saves them.
4. **Connect Prometheus or Grafana** (optional): for the map, the device graphs and the checks
   that read metrics. Opens the network's Integrations settings.

Nothing is ticked by hand: each step is read from where it lives (a profile in the credential
store, a device in the network's inventory, a saved config in its repository, the network's
integration settings), so a step done any way counts. A step that could not be read says
"Not read" and why, and never counts as done. The list goes away once the devices are added and
their configs saved; there is nothing to dismiss. Devices with no device, and Map with no
Prometheus, link to their step in the same words.

## The network at a glance {#tiles}

Above the list, four tiles give the network's state in numbers, each linking to the page that
explains it. The line above them names the network and when its devices were last probed.

- **Devices up**: how many of the network's probed devices answer, of how many ("8 / 9"), and
  which do not. A device restarting inside its planned-restart window, or under an operation,
  counts as planned, not down. Opens Devices.
- **Config in sync**: how many devices the last drift check found matching their saved config,
  of the network's devices, then how many drifted and how many it did not check, and when it
  ran. Opens Devices.
- **Open incidents**: the incidents not yet resolved, and how many need a person. Opens
  Incidents.
- **Changes, last 24 h**: the changes Mercury recorded in the last 24 hours (deploys,
  restores, heals and reviewed commands, each by its receipt), and how many rolled back. Opens
  Activity.

A tile is red where a device does not answer or an incident needs a person, and amber where a
device has drifted; otherwise it has no colour. Each shows a value the background already
holds, so the page never waits for it, and it updates itself when that value changes. A value
not read yet says so ("not probed yet", "no drift check yet", "not read"), never a zero.

Under the tiles, **the last 24 hours** draws a row for each device that missed a probe or
stopped answering in that time, and each hour as a cell, from {{product}}'s own probes (every
5 seconds, ICMP and then SSH's port). A device every hour of which answered is not a row: it is
counted in the line under the rows, and when no device missed anything the strip is that one
line ("every hour of each of the 12 devices answered or was not probed"), so the queue below
starts in the first screen. A row's cells:

- **green**: every probe that hour answered;
- **amber**: a probe went unanswered, or the device stopped answering for less than about a
  minute and then answered again (its hover says how long). The probe keeps no response time,
  so amber means a missed probe, not a slow one;
- **red**: for about a minute or more of that hour the device was not answering (a real
  outage runs past a minute; a drop of a few seconds is amber);
- **grey**: nobody probed it that hour ({{product}} was not running, or the device was not in
  the inventory yet). Never green.

A probe **no device of the network answered** is not counted against any device: when every
device misses the same probe, the path from {{product}} to them dropped (or every device at
once), not each device. Those probes are drawn in a **Shared path** row above the devices, by
the same colours (red for about a minute or more, amber for a shorter drop, its length on the
hover), and each device's hover says how many of its unanswered probes were the shared path's
("answered every probe but 2 of 720, and no device of this network answered them"). A
network of one device has no such row: one device cannot tell its own drop from its path's.

Hover a cell for its hour and its probes ("5 h ago: not answering for 27 of 720 probes (about 2 min)"); a
device's name opens it. The devices with a red hour come first, then amber; past twelve rows
the rest are counted ("and 888 more, 3 of them with a missed or down hour"), and the link opens
Devices, which lists every device. A red hour inside a
planned restart stays red here: the Devices up tile says which devices are planned now. A cell
turning amber is drawn within a minute.

## The sentence and the queue {#queue}

The list opens with **one sentence** that answers it from the rows under it: what is critical,
by the rows' own titles (three of them, then how many more), and what is below them ("1
critical item needs you now: edge1 has drifted from its saved config. Below it: 1 warning."). With
nothing critical it names the warnings the same way. With nothing at all, the line under it
says **Nothing needs attention**. A group of alike rows counts as its members and is named once.
It updates with the list.

The counts line ends with how long the oldest critical item has stood ("the oldest critical
14 min ago"), where its source records when it began. Under the counts, **chips** filter the
list: **All**, each severity with items (**Critical**,
**Warnings**, **Unknown**) and **Acknowledged**, each with its count. A chip shows only its
group, and the page's address carries it, so a filtered view can be copied, survives a refresh
and stays as the list updates itself; a chip with nothing in it says so, with **Show all**.
The acknowledged items are listed only under **Acknowledged**: All shows that chip and its
count, never the list itself.

Each severity's rows are one list, the severity's colour as a bar at each row's start. From
the keyboard, while not typing in a field: **j** moves to the next row and **k** to the one
before, through the sections that are open; **Enter** opens the row you are on; **e** presses
its one action, the button at the end of its line; **a** opens it at its **Acknowledge…**, its
reason box ready to type in, on a row that offers one (a row that does not offers nothing to
press).

## Self-healing's switches {#control-strip}

The **Self-healing** and **Automatic AI troubleshooting** switches are on
[Incidents](incidents), at the top of that page, not here. Nothing holds
several devices at once any more (the operator, 2026-11-17), so this page draws no batch card
and no "fix all" button: switching self-healing on, on Incidents, is the approval for the open
problems Mercury can fix, and runs them all at once, each on its own
([The Self-healing toggle](heal-batch#self-healing-toggle)). While that run is going, and for a
while after it ends, its answer and its steps are drawn above the list here too.

## Each row's line {#the-line}

A row's line is its problem's title, how long ago it began and its one action. Under the
title, for a problem Mercury has classified, its impact, from Mercury's own table ("host1 has no
network until the port is recovered; the rest of the network is unaffected"); and for a row
about an incident the AI is investigating, **AI investigating since** its start, or once the
investigation ended, its one-line outcome, updated as the investigation starts and ends. Each
is one line; the whole is on hover. One problem is one row: the alerts, holds and other items
about the same incident are under it, as its evidence, each with its own level. The row's
severity is its problem's impact: critical only for a network outage, so one host offline is
a warning even when an alert under it is labelled critical. An action that already ran and
failed on the incident is not offered again: the row names the incident's next action.

## What it shows {#what-it-shows}

- **When nothing is wrong**, one line says so, and what was checked is one level down, each
  source with the age of its value.
- **By severity:** a section each for Critical, Warning and Unknown, its count in its heading
  ("Critical · 2"). Critical is always open; Warning and Unknown stay as you last left them in
  this browser. A severity with nothing in it has no section. The line above them counts each
  severity, and when an operation such as a Reload is running, says how many of its expected
  effects are held for it, linked to its card: they are never rows here.
- **Items alike are one row.** Items from one source that say the same thing, each about a
  different subject (34 readers that have never run, 5 jobs failing, 3 devices not
  monitored), are one row: "34 readers have never run on this host". Its severity is the
  worst of its items'; its action, on its line, is the one they all share, or **Open the
  list**, which opens the row and takes you to its items. Opened, it names the first few of
  them, says it clears when every one of them has, and lists each item as itself, closed, with
  its own action, how it clears and **Acknowledge…** where it has one. One item of a kind is its
  own row. An item about one incident, one a run holds, or one whose action is a card
  (**Review the fix…**, **Lift the halt…**, **Was that right?**, a lost stream's
  **Re-subscribe <device>'s telemetry (<ids>)…**) is never grouped. Every count still counts items, not rows: the line above the list says "56 items ·
  9 critical · … in 17 rows (3 are groups of alike items)", a heading "Critical · 9 in 5 rows",
  and the sidebar's count is the items'.
- **One line per item:** its severity, what it is (a self-healing item leads with its
  incident's own title, in plain words, "edge-b: static route added outside Mercury", then what
  Mercury did or would do; the configuration line is in its cause and on the incident's page),
  how long ago it began, and its first action
  (**Open <device>**, or its own page), which works without opening the item. An action with
  no button of its own is its words on the line, cut to one line with the whole on hover
  ("Read the job's own output on the host"); an item whose action is not known says how it
  clears there instead ("Clears when …"). An item no action of yours clears (one that leaves
  only by a later run, by time, or by your word: a failed deploy, restore or command plan, an
  unplanned restart, a span self-healing could not scan) offers **Acknowledge…** as its one
  action: pressing it opens the item at its form, and What to do says what to read first,
  its words a link to where it is read, with no **Open <device>** or **Open…** beside them
  ([Acknowledging an event](#acknowledging)). Those words step aside while the item is open, whose
  What to do says them, and nothing on the line moves. While a run holds
  the device an item's action would change, the action is not offered: a second line under
  the item's title reads "<run> running since <time>, by <who>", and the right side of the
  line holds **Open the run** alone, which opens the device's page on that run's card; the
  action returns by itself when the run ends. Press the line to
  open it. Opened, an item is a summary, not the whole incident: **Open the incident** first,
  where the item is about one incident that has a page of its own: a self-healing item, or
  a lost telemetry stream whose device's network holds an open incident for it
  ([An incident's page](incident), which carries the same action as the item, as its one
  primary button; **Drill** beside the link when the incident opened inside a
  declared fault drill, its drill's id on hover); then what is wrong, in a sentence or two;
  whether it needs you, where the item says so; **What to do** (every action with its How
  does this work?, how it clears, and **Acknowledge…** for an event); and one line naming the
  devices with their networks, since when, how old the reading is and which source. An action
  that has a card (**Review the fix…**, **Re-subscribe <device>'s telemetry (<ids>)…**) opens
  it over the page, beside its button, when you press it, there or on the item's line; its
  answer is drawn in it, and **Close** or Escape closes it. Opening the item draws no card. What happened, fact by fact, and the steps Mercury took (the one stepper: its
  stages, the step it stopped at named in its stage, each stage opening to its steps;
  [Self-healing](heal#act)) are on the incident's own page, under What's wrong and What
  Mercury has done. Everything else is one level down, under **Details**, closed until you
  open it: for an item a Grafana alert raised, **Explain**, the same answer Monitoring ›
  Alerts keeps for that alert's evidence (opening the item asks the model nothing; with no
  answer kept, Explain is offered behind its cost), and the alerts themselves; for a
  self-healing can't-fix, **Mercury's diagnosis** and the **AI analysis**; and last, under the
  heading **For the record** inside the same Details (one Details per row, never a second
  disclosure beside it), the record's ids, hashes and steps. An item Mercury found itself that has
  no incident page keeps **Why this happened** there, with **The steps Mercury took: stopped
  at <step> · N steps · Show** where it holds steps. A lost telemetry stream's card carries
  its last run as one closed line, **The last run, <how long ago>: <how it ended> · N steps ·
  Show**. Every time on the item, the record's included, is drawn in your time
  zone (the one kept for you: Settings › Installation, Access and identity, the Time zone
  card), with UTC on hover.
- **When something is wrong**, one row per thing, worst first: what it is, which devices,
  since when, the cause, and the action that deals with it. Most rows have one; a drifted
  device's row has two, which mean opposite things (below), and so has a rollback's
  (**Revert intent…** or **Retry with a reason…**). A source that did not answer, or whose value is older than
  it promised, is itself a row.
- **The list is the network's you are looking at.** An item about another network is not in it:
  each other network with items has one line above the list, such as "2 items on Branch · 1
  critical · **Open**", the worst first, and **Open** shows that network's own page. The line
  counts what the checks that watch every network found; that network's page also lists what is
  checked for it alone. An item about both networks is on both pages, and one that names no
  network is on every page. The count in the sidebar is for every network.
- **Every device is named with its network** ("edge1 in Branch"), because some sources watch
  every network: job health, Grafana's alerts and reachability. An item about a network and no
  device says "on Branch". A name two networks both hold
  is said as either ("edge2 (Branch or Default)"). Its **Open <device>** button, and an action
  that is an address, open the device in its own network when that is known; for a name two
  networks hold, it opens in the network you are looking at.
- **The sources kept per network** (drift, approvals, pending onboardings, rollback blocks,
  deploys, fleet snapshots and repeated authorisations) are the network the page names: its address,
  else your own choice of network. A network with no drift run says "No drift check has run
  yet", never another network's run.
- **One cause is one row.** A device whose configuration has no heartbeat is its one "not
  monitored" row; Grafana's "no heartbeat rule" row leaves it out, and says so.
- **Mercury itself is apart.** A row about Mercury itself, not your network (its CI and the
  verdicts on its commits, a CI failure on the newest commit, and its scheduled developer jobs
  such as the weekly mutation run, and its readers, updater, stores and integrations), is not in
  the list, its counts or the sidebar's count. Home has one line instead, **Mercury itself: N
  issues**, which links to [System health](system-health), where each item has its action and
  **Acknowledge…** where it has one, and where *What was checked* lists every source. A CI run
  still going raises no row at all. A release behind its newest one and a failed update stay
  rows of your own.
- **Never a fact with nothing to do.** Every row names something wrong and an action you can
  take. Something true that needs nothing, such as a new release being available, or a
  check that missed a booting device once, is
  said under "What was checked", beside the source that found it, or on its own page.
- **On a laptop kit, the server's own checks are marked, not raised.** An
  installation set up by the final SDN lab's laptop kit (`installation_kind` is `laptop_kit`,
  written by the kit's `init`) has none of the Mercury host's install, so those checks are not
  rows. Each is one line of its own under *What was checked*, naming its source and the check,
  saying
  **not applicable on a laptop kit** and why. They are:
  - the server's systemd jobs: the NetBox backup and its restore test, the heartbeat,
    telemetry and startup checks;
  - the Update button's updater, and the nightly VM images while Proxmox is not configured;
  - the monitoring settings left empty: the SNMP exporter's config, the syslog host and the
    YANG push script;
  - the readers and sources that compare the running commit with GitHub: origin, CI, the two
    CI runners and the scheduled workflows;
  - the Grafana and coverage readers, and Grafana's alerts, while Grafana (or Prometheus and
    Loki) is not configured;
  - the host steps a release owes the Mercury host.

  Everything else is raised as on any installation: NetBox not answering while the kit runs, a
  device unreachable, anything about the kit's own network's devices. A kit that configures
  Grafana or Proxmox gets their rows back. On the Mercury host, the default, nothing is marked.
- **A network with no devices yet marks its device checks.** On any installation, while a
  network holds no device, its drift check, its fleet snapshot and its intent formatting are each one
  line under *What was checked*, saying **no devices yet** and why, never a row. Its first
  device makes them rows again, exactly as before. A network whose device list cannot be read
  is not "no devices": its checks stay rows.
- **A check waiting for NetBox to start is a line, not a row, until its grace ends.** When a
  read of NetBox finds nothing answering at all (the connection refused, reset, or timed out
  before any answer), Mercury asks again after 15 seconds, doubling to 5 minutes, until NetBox
  answers. For two minutes from NetBox's start (Mercury cannot read NetBox's own start, so from
  Mercury's), the check is one line under *What was checked*: **waiting for NetBox to answer
  (since …, grace until …)**, marked like a source that could not be read and never drawn as
  fine. Two minutes is about 2.5 times NetBox's measured start, 46.5 seconds from its
  containers' start to its first answer. Past the grace it is the row it always was, and that
  row clears at the next answered read. An HTTP error, a certificate refused or a wrong answer
  is NetBox answering, and is a row at once. The checks it covers: NetBox's stored
  credentials, NetBox against the committed saved configs, and the NetBox API token's expiry.
- **GitHub not answering is a line, never a row.** GitHub is optional: Mercury works offline
  with only its own files and repository. When a read that asks GitHub (whether the running
  commit is pushed, its CI verdict, CI's agreement with the gate, the scheduled jobs) cannot
  ask it, the check is one line under *What was checked*, saying it was not asked, why, and
  when GitHub last answered, marked like a source that could not be read. A network's own
  remote is optional too: one that does not answer at all is a line under *Publication to the
  remote*. A problem GitHub or the remote answered with, such as a red CI run or a refused
  sign-in, is still its row.
- **Recent changes**: the last deploys and restores, from their receipts. It reads itself again
  when a deploy or restore finishes, so a page left open shows the new one without a reload.
  Each change starts with its outcome in colour: green only when it landed as confirmed and
  its verify passed; amber when it was rolled back and the device is as it was, when it landed
  and was not verified, or while its commit is pending; red when it failed, when its rollback
  did not restore the device ("rollback incomplete", "rollback failed"), or when what landed
  was not what was confirmed; grey when nothing was sent (refused, skipped).
  Each change is one line: a long reason is cut off at its end, and pointing at the line shows
  the whole reason.
  A heal reads "deployed Heal edge1 · 3 lines re-applied", by {{product}}'s self-healing, with the
  person whose policy allowed it after: the lines are the configuration lines it re-applied,
  never the `exit` that closes a sub-mode.

## How current it is {#how-current}

The page never waits on its sources. {{product}} reads them in the background, each on its own
schedule, and the page draws what was last read, at once. So every value says how old it is:

- **"N sources checked 20 s ago, the oldest 2 min ago"**, on the line above the list: when the
  list was last put together, and how old the oldest of its sources' reads is.
- **What was checked** has a **Checked** column: when each source was last read. **Value
  from** is older for a source that reports a stored reading (the time of that reading).
- A source is read about every 20 seconds while someone has a page of its network open, or
  while it has a row; about every 2 minutes otherwise. Templates behind the shipped version
  is read only after a commit to the network's repository. Anything {{product}} does that can
  move a row (a deploy, a heal, an approval decided) has its sources read again within about
  2 seconds of it, once however many steps it announced, so a fix you make clears its row
  within seconds. The check that raised the row runs again too: each background check whose
  answer the operation changes (the fleet snapshots after a Save all configs, NetBox's stored credentials
  after an import, job health after a rotation) runs once about 2 seconds after the
  operation's first announcement, however many it makes, and the row clears, or stays with
  its new reading's age, on what that fresh run finds. An acknowledgement you record takes
  its row off the list at once, on your page and on every other open page.
- **After {{product}} restarts** (a deploy, say), the page it last put together for the network
  is drawn at once, with the sidebar's count, beside its own age: "as last checked before
  Mercury restarted; refreshing now". It is kept on the host masked, as every drawing of it is,
  and written at most every 30 seconds, so it is at most that much behind the list before the
  restart. While it is drawn it is not a current read: an incident's page does not say its item
  cleared here, and **Run the check again** waits for this start's own read rather than answer
  from it. The first read of this start replaces it.
- **"Reading Needs attention …"** is drawn when {{product}} has just started, has not read the
  sources yet, and kept no page for the network. The page fills itself when the first read
  lands; there is nothing to press.
- **"Its refresh … failed"** on a source's line, and "N refreshes failed, the last value kept"
  above the list, mean its last read raised an error: the value shown is its last good one,
  and its Checked time says how old it is. A source whose value is older than it promised is a
  row of its own ("… has not been read within its promise").

There is no refresh button: a page left open updates itself as the reads land. One item's own
check can be run again from the opened item, below. How the schedules, the runs after an
operation and a service that is not answering work, in one place:
[Background checks](background-checks).

## Run the check again {#run-the-check-again}

A row a background check raised stands on that check's last reading, and some checks read
only every half hour or hour (the scheduled workflows, NetBox's stored credentials, the
credential health). When the cause was fixed outside {{product}} (a workflow re-run on GitHub,
NetBox back up), the row would stand until the check's next run. Open the item: the
last line of its summary says when its reading was taken ("read 40 min ago"), and **Run the
check again** sits at that line's right. The button never moves: whatever a press says is drawn
below it, and it is as wide while **Checking…** as before. An item saying a check **could not be
read** (Grafana's alerts, say, when Grafana was not answering) offers it too: it asks that same
check again, and another network's Grafana is asked as its own. An item that a fresh reading cannot
clear (it leaves only by time or by your acknowledgement, such as a span self-healing could not
scan) has no **Run the check again**: it would do nothing to the item.

- **What it runs:** that check once, now, exactly as its schedule runs it: the same reads, the
  same time limits, recorded as your request ("checked on your request" on its hover). It
  never changes a device, NetBox or a setting.
- **While it runs** the button reads **Checking…** and cannot be pressed again; nothing else on
  the page waits for it. When its answer lands the item is drawn again in place: gone if the
  fresh reading no longer finds the problem, or still there with the new reading's age
  ("read 3 s ago"). A check that failed says **The check failed** with its error, below the
  button.
- **When the check is already reading** (its schedule's run, another person's press, or the
  run after an operation), your press waits for that run rather than starting a second: the
  button reads **Checking…** until it ends, and the item is drawn again with its reading.
- **When the check read just now** (within its minimum spacing, 15 seconds, or its own interval
  for the checks that read every 5 seconds) and you did not ask for that read, that reading is
  the answer: **Checked just now (HH:MM): still found**, or **no longer found** (the item then
  leaves the list), or **the check failed** with its error. It is as fresh as a new read would
  be.
- **When its service is not answering** (NetBox still starting, say) and the check is waiting
  on its backoff, 15 seconds doubling to 5 minutes, a press does not jump the backoff: it says
  **Checked HH:MM: nothing answering**, with when its next try is.
- **When it is not run**, it says **Not run again** and why below the button, naming both
  sides of the comparison:
  - your own press is still running (from another tab), and since when; the item is drawn
    again when that run ends;
  - your own press began a read within the minimum spacing, and from when it can be asked
    again;
  - your own press found the service not answering, and its next try on the backoff is at
    the time it names.
- **Where it is offered:** on an item whose reading is a background check's. An item
  {{product}} reads for every page (drift, approvals, deploys) is read again every 20 seconds
  while the page is open, so it has none; nor has a job-health item about a check that has
  stopped or keeps failing: its row is job health's judgement, read again on its own.

How a press fits the check's schedule and its backoff: [Background checks](background-checks#run-the-check-again).

## The count in the sidebar {#count}

Beside "Needs attention" in the sidebar, on every page, is the number of rows this page shows
now, coloured by the worst of them: red for a critical row, amber for warnings only, grey when
every row is unknown. It is this page's own count, from the same rows, and it changes the
moment a row appears or clears, without a reload: {{product}} sends it to every open page of
that network whenever it moves, including the moment a row clears by time (an approval
expiring, a restart's seven days); after it loads, the page asks for it again only when you
acknowledge a row on it. "…"
means the first read has not landed yet. While live updates are stopped, or a source it counts
is older than it promised, it is drawn faded with a dashed outline, and its hover says it may
be out of date, naming the source that is late ("May be out of date: Grafana, a source it
counts, has not been read within its promise"); it catches up when they come back. A "?" means the count could not be read,
which is not the same as nothing needing attention.

## Where the rows come from {#sources}

Background readers keep each source's value: job health (the host's scheduled checks), drift,
approvals, pending onboardings, rollback blocks, Grafana's alerts (a device's heartbeat
stopping is one), integrations, reachability, routing adjacencies (as Prometheus reads them, and
as the devices log them),
fleet snapshots, the remote's publication, unplanned device restarts (a crash file saved makes the row critical) and the app's own version. A
reader that finishes announces it, and the page redraws in place.

A live update keeps what you were doing. Only the rows that changed are redrawn; every other
row is left exactly as you have it, so the page stays where you scrolled it, the rows you
opened stay open, the control you were on keeps the focus, and nothing flashes. A row whose
Acknowledge… form you have open, or whose proposal you are reviewing, stays as it is while the
rest of the list updates around it, and says newer data is waiting. New rows that would arrive
above where you are reading are not drawn there, since that would push the page down: a button
at the top of the window says how many, **N new, show them**, and pressing it draws them and
takes you to them. This is the same on every page that updates live.

The other rows, each with its own cause and action: deploys that failed or were verified and
not saved to startup; a deploy that landed and whose verify did not pass, its save to startup
held for a person (a warning naming verify's own words; **Persist <device>…** saves it, and no
control rolls back a change whose verify did not fail yet, so the row says that until it is
saved startup holds the device as it was before the change); a deploy, recorded before saves
were held, that landed and was saved while verify could not read back some
of the lines it sent, a warning naming the lines (read them in the device's saved config on its
History tab: acknowledge the row with that reason when the device prints them in another
form, or plan the deploy again when they are absent; a later deploy that misses a line raises
it again); operations interrupted while they held a device (the process ended
mid-run); a device's SSH host key that changed (**Accept new host key…** on its page), and the new keys a
planned window kept; the records database's stores that do not match or do not answer; the
scheduled rotation's timer, stopped on a failure; templates behind the shipped version in a
way that drops lines, or that stops a bound device's round trip the shipped version passes
(so no deploy plan renders it), each with **Bring in the shipped version on Templates**; a
device whose newest measurement (a capture, a deploy or **Save all configs**) read its saved
configuration departing from its committed intent, when nothing else here says so (a capture
that took in a change made outside {{product}} leaves the drift check nothing to find), with
**Put it back to intent, or keep it: add it to intent**; a device on an open self-healing
incident is that incident's row instead, and it clears when the next measurement reads the
device at its intent or its intent is changed to what it runs; the devices of a network that
hold settings in their committed intent which nothing has sent for an hour (a change across many
devices that stopped, or an edit nobody deployed), as one row whose action opens their deploy
plan, and which clears as each is deployed to or its intent is changed back; the
log redaction found unhealthy; and, under **Mercury itself**
(above), never in the list or its counts: the CI verdict on the running commit (a warning, since the release keeps running: when its runs disagree, such as one run that
passed and a later one that failed, it lists each run with its attempt, names the failed job
and test, and says whether a re-run is running; its action is to re-run the failed job, or
nothing while a re-run runs, and an update only when a newer release CI passed exists; it
starts when the failed run completed, and a re-run that passes clears it), and a pushed
release whose CI failed; a scheduled quality job (each workflow with a schedule,
such as the weekly mutation run) whose newest scheduled run failed, or that has not succeeded
within its period and GitHub's start delay, with a link to the run (it clears only when a
scheduled run succeeds; a dispatched one does not clear it); the verdicts on one commit
(GitHub's CI against the commit gate's recorded verdict, and the local runner's where this host
has one): a red from GitHub on the commit this host runs, after it was deployed on the gate's
or the local runner's green (a warning, since the release keeps running, naming where it
failed: stop new work, rerun GitHub's run once, and if it stays red fix forward or return to
the release before on the [Update page](update#return); one notice of the kind "CI disagrees with
the deployed release" goes to the teams your networks tell), a commit they disagree on, or a gate note or local record that cannot be
trusted or read. Back in the list: host steps owed; a NetBox-sourced network's unreadable
inventory; a rollback's record; pending onboardings (overdue, or still holding a staged
credential); Grafana's rule groups that stopped evaluating, and rules that read no data; the
fleet's heartbeat stopping at once (one row, not one per device); the routing adjacencies
Prometheus reads (a link down, adjacencies it cannot measure, or its read failing); and drift
(a drifted, skipped or unreachable device, a check that is off, failed, never ran or is
old); and SDN (an SDN loop a restart stopped; one row per incident awaiting a person, red
once it has gone unanswered past its network's escalation threshold, 15 minutes unless set,
and saying which team was told, or why nobody was; a response's flows missing before their
hard timeout; a committed policy's flows or meter missing from its switch, opening [SDN ›
Policies](sdn-policies) where it is put back or withdrawn; a link down whose reroute is not verified, red once a verify found it not
rerouted, opening its card on SDN › Responses ([Link failures](sdn#link-failure)); a
network whose SDN controller is not answering (outside a planned restart window on its host,
such as the one a controller app deploy declares: inside it, it is waited for), or whose
host's clock is not Mercury's; see
[SDN](sdn#controllers); one row per network naming each controller app Mercury deployed
whose /health has answered not OK, or not answered, for longer than the 55 s a deploy gives an
app to come back, opening the app on [SDN › Apps](sdn#apps); a controller whose service runs
other than Mercury's record (an app at another version, missing or extra, its User or its
drop-in), a warning naming what differs and opening the controller on SDN › Apps with
**Preview the redeploy…**, cleared by the next read that finds the record or by a deploy; a
running loop that
cannot see a port scan on some switches, whose flows have named no transport port for 10
minutes ([What each switch shows](sdn#responses)); and, one row per
network, the switches NetBox marks for OpenFlow that a controller no longer lists, or that
Mercury configured and no controller has listed, once each has been away longer than a switch
takes to come back and outside a planned restart). Each network's own Prometheus has its own row comparing what it scrapes with its
networks' inventories ("…, for <network>'s Prometheus"; see [Settings](settings#network)),
and each network's own Grafana its own alerts and token expiry.

**Adjacencies logged down.** Prometheus reads each device's routing tables once a minute, so
an adjacency that drops and comes back between two reads never shows there. The device's own
log does show it. Mercury reads the routing adjacency changes every managed device logged
(`%OSPF-5-ADJCHG`, `%OSPFv3-5-ADJCHG`, `%BGP-5-ADJCHANGE`) and raises one row per adjacency.
The row names the logging device, the protocol, the neighbour (by its device where committed
intent gives its router id or address, the id beside it), how many times it went down in the
last day, the last time and the reason the device gave.
- A drop inside a planned restart's window, of the logging device or of the neighbour, or
  around a deploy to that device, is counted under What was checked and never raised.
- An adjacency that flaps for a known reason can be acknowledged within its band: the highest
  daily count of the last week. It stays quiet while the day's count stays at or under that,
  and returns, saying so, when it goes above.
- An acknowledgement covers the drops up to its own time, and the down/up cycle under way then
  until it settles (15 minutes with no drop). Any drop after that brings the row back, naming
  who acknowledged it and when, and the drop's time, even inside the band.
- For a planned quiet period, choose its length in the form's second choice, "A planned quiet
  period", 1 to 24 hours.
  Every drop to its expiry is covered, inside the band or not. The acknowledged list shows the
  expiry, and a drop after it brings the row back.
- With no drop for a day, the row clears.
- With no Loki configured there is no log to read. What was checked says so once, "no Loki
  configured", with what a Loki would show, and nothing about it is a row: not the source, and
  not its reader under job health. A Loki that is configured and stops answering is still a
  row, as critical as before.

**A duplicate router-id.** Two routers given one OSPF router-id overwrite each other's routes:
adjacencies flap and what is behind them becomes unreachable, and only the devices' own log
says why (`%OSPF-4-DUP_RTRID_NBR`, its area and AS variants, and OSPFv3's). The same reader
asks for those lines over the last hour and raises one critical row per duplicated id: "edge1
and edge2 both claim OSPF router-id …" when both routers logged it (each sees the other's
hello carrying its own id), or the one device that logged it, beside the neighbour address it
saw (by its device where committed intent gives the address). The row names each interface,
and which router differs from its committed intent where intent gives the id to one of them;
its action opens that router's Configuration tab. A planned restart never explains it. The device
repeats the line about every 66 seconds while the duplicate holds, so the row clears once no
line has come for 165 seconds, at the reader's next read. Self-healing reads the same lines
again after a router-id fix: "no duplicate router-id logged" is the fix's check.

Oxidized is retired (2026-10-08), and its freshness check with it: nothing here compares
Oxidized's copy. A change made on a device outside Mercury is raised by the drift check, which reads each
device's running configuration against its saved config on the interval set for it (four hours
unless changed). A drifted device's row carries both answers: **Save running config** records what the device
holds as its saved config (the change was wanted), and **Deploy intent** puts its committed intent back
(it was not); each opens its card on the device's page, with its preview and confirm.

**When the change came from outside Mercury and something broke at the same time, the row
never offers Save running config.** Saving it then would record the fault as the device's approved state,
and self-healing would later put the fault back. Mercury knows both from self-healing's
incident for the device: its configuration-change line, judged not Mercury's (or no record of
Mercury making it), and a symptom with it (an alert, an adjacency down, a logged drop) on the
device or on a device inside its blast radius. The row then says so in its title ("edge1 was
changed from outside Mercury, and something broke at the same time") and in its words (who
changed it, when, and what broke), and offers two actions: **Put it back to intent…** (the
device's [Restore intent](restore-intent): it reads the device now, previews every line it
removes and adds, and on your confirm makes the device exactly its intent, with no capture
first) and **Keep it: add it to intent…** (the device's [Keep device](keep-device), which
takes the lines from its saved config, so you type none of them, and asks for that to be saved
first while the device has changed since it). The queued drift item's Save running config does not replace them. When self-healing's incidents cannot be read, whether something
broke is not known, and Save running config is not offered until they can be. It stays offered where
the change broke nothing, and where self-healing holds no incident for the change (it is off,
or saw no change): the words say which.

**Persist <device>…** is the action of three rows: a deploy that was verified and not saved to
startup, a deploy whose save was held because its verify did not pass, and job health's row for a device whose running configuration holds the only working
credential. It opens the device's Persist card on its page, with its preview and confirm (see
[Persist](persist)); the row clears once a save's read-back matches. To roll a held change back
instead, see [A change whose save was held](revert-retry#held-save). A device's "not monitored"
row offers **Preview the apply…** when the network's monitoring profile already covers what is
missing, and **Propose on Profile…** when it does not (the network has no profile, or no
section of it applies to the device): it opens the Profile tab of Monitoring with Propose's
card open ([Profile](monitoring#profile)), and the profile, once proposed and committed, is
applied from there.

**An operation re-reads what it changed, at once.** Each reader runs on its own interval, and
an operation that changes what a reader reports runs that reader again as soon as it is done:
a Save all configs re-reads the fleet snapshots, a rotation or an onboarding re-reads job health (the
rotation's safety, the emergency access backup) and credential health, a break-glass export or drill
re-reads job health, a persist re-reads the save record, an acknowledgement re-reads its alert.
So a row the operation resolved clears for everyone looking, without waiting for the next
cycle. A rotation still running raises no "persistence not attempted" row: that is the moment
between its rotate and its persist; the row appears only if the rotation ends there. Every row
says how old the reading it stands on is ("read 2 min ago"), and a Save all configs that would record
the same state as a fleet snapshot just taken says so in its preview, with when and by whom.

**Fleet snapshots** (the newest `Baseline:` decision about the network in its history, and the
stored fleet snapshots' usability): a commit that did not earn a fleet snapshot is a row, with its commit
and time. A self-healing repair decides nothing about the network and raises no row; a
denial one recorded before 2026-11-12 is passed over, and the decision before it is read
(What was checked counts what was passed over). The exception is a repair whose program cut
Mercury's path to a device: that denial is recorded and drawn like any deploy's, and says to
check the path and repair it. The row's remedy depends on why. A deploy or restore that did
not cover the network (devices "not targeted", and nothing else) is a partial operation's
decision, not a denial, and it is judged by state: each device's saved config now against the
newest earned fleet snapshot. When every one is at it (a change and its revert are net zero),
there is no row, and What was checked says the network is at that snapshot and how many commits
came since. When some differ, the row names them and their changed lines ("edge2 differs from
the last fleet snapshot"), and Save all configs takes a new one. With no snapshot to compare,
the row says what the commit was ("the last commit (a deploy to edge2) did not cover the
network, so it earned no fleet snapshot: Save all configs takes one"). A
save that did not capture every device says to capture the missing ones, naming each device
it could not read or the count ("12 of 13"). A Save all configs denied because a device departs from
its intent names
each departure, and Save all configs will be refused again until each is resolved, by changing the
device or the intent. When no stored fleet snapshot can be re-applied (each predates a credential
rotation, or is withdrawn), one row says so and carries whichever the last decision was. The
row clears when a later decision earns a fleet snapshot: the next Save all configs that reads every device
at its intent earns one, even when no configuration changed.

**A source that has not been read within its promise** is a row of its own: each reader says
how often it reads, and when a source's value is older than that, the row names the source, how
old its value is and how often it is promised, because what it shows may no longer be true.
Open Job health to read why its reader has not run; the row clears when the source is read
again in time. (Drift judges its own: "the last drift check is old".)

**NetBox-sourced networks:** when a network takes its devices from NetBox and its last refresh
could not read them (NetBox did not answer, or answered its filter with an error, as it does
when the site the filter names was deleted), the network keeps the last good list, marks
nothing gone, and one row says so: the network, its filter, NetBox's answer, and the devices
kept with the time of the last good read. Fix the filter on Settings › the network ›
Network, or restore what it names in NetBox; the row clears when a refresh reads NetBox again.

**NetBox behind a device's committed configuration.** Onboarding records a device in NetBox
once, from its first saved config; a deploy changes the saved config and never writes NetBox. So for each
managed device of a network that is in NetBox, a reader compares the committed saved config with
what NetBox holds (every 5 minutes, and at once after an import, an onboarding's Verify, an
adoption, or a deploy or Save that commits a saved config). A device holding more than NetBox is one
row: "NetBox holds less than edge1's committed configuration: 1 interface, 2 addresses, 1
cable to add". It counts the interfaces and the IPv4 and IPv6 addresses the import would add,
and the cables it would make from LLDP (a link both ends report between two managed devices).
A prefix the import would make is the network's, so it is counted once, on the first device by
name whose saved config holds it ("…, 1 cable, 2 prefixes to add"), and only when there is one.
Its cause names each one. Its action, **Import into NetBox…**, opens the device's NetBox tab,
whose **Import into NetBox…** previews the import of that device alone. While NetBox writes
are off the row says so, and where they come on. The row clears when the import lands and the
reader finds NetBox holding the saved config. A network nobody imports into NetBox (no site and no
device record there) is not compared.

**Intent laid out by hand.** Change it in words and bulk intent change a device's intent by
rewriting it through Mercury's serialiser, so they refuse a document whose comments or layout
that would drop. A reader checks every network's committed intent at HEAD for such documents
(every 5 minutes, and at once after an intent commit; a document already judged is not read
again). Each is one row: "edge1's committed intent is hand-formatted, so a patch cannot change
it", with the network and the commit read. Its action, **Normalise the formatting…**, opens the
device's Configuration tab on Mercury's own formatting, proved formatting only before you commit it
([Normalise the formatting](edit-intent#normalise)). The row clears when the device's intent is
committed in Mercury's own formatting, which every commit since this check is.

**Credentials** (hourly, metadata only, never a value): a credential with an expiry is a
warning 30 days before it expires, a danger row 7 days before, and a danger row as soon as it
has expired. One expiring more than a year out has no row. Where each expiry comes from:

- **NetBox's API token:** NetBox shows it.
- **Proxmox's TLS certificate:** read from the certificate itself.
- **Grafana's and Proxmox's API tokens:** the expiry declared for each on its card (Settings ›
  Default's Grafana card, Settings › Installation's Proxmox card), because neither token can
  read its own. "never" is a valid declaration.

An expiry that could not be read is an **Unknown** row, never a warning: a warning claims a danger
the reader has seen. Each expiry row says where the credential is renewed and where its new
value goes. A device's login credential older than 180 days is a warning naming Rotate; an
SNMP community older than that is a warning whose action is to change it in intent and deploy
it, then set it in the credential store. An
integration that **refuses** the tool's credential (a 401 or 403 to its probe, every minute) is
a danger row of its own, never "down".

**Dashboard settings** (every 5 minutes, with Grafana's dashboards): each network's Fleet and
Device dashboard UIDs are checked against the Grafana that network reads. A UID missing from
that Grafana's list is asked of Grafana directly before anything says it is missing, since the
list may predate an import. If Grafana answers that it holds no such dashboard, the row is a
warning. It names:
- the setting and the UID;
- the layer that sets it ("set in Default's settings, which Branch inherit");
- every network it affects;
- the page that draws nothing until it is fixed;
- where to choose another.

If Grafana could not be asked, the row is **Unknown**. The row leaves as soon as the setting
changes, and the next read checks the new UID.

**AI spend** (read on each recorded AI call and each settings change). One row stands while a
condition lasts (no cap); the others name the amounts they compared. Each has **Open the spend
panel**, which opens the top bar's spend panel in place on the page you are on (see
[What AI is spending](getting-started#ai-spend)):

- **AI spend uncapped**, while hosted AI is on and the installation's day cap is unset (an
  admin chose **No cap** on the AI (hosted) card), a warning: "AI spend uncapped: the
  installation's day cap is unset". Its cause names who unset it, when and the reason they
  gave (or that the settings record cannot say), and that Mercury then refuses no AI call for
  the day's spend, so the provider's own limit is the only backstop. Its action: an admin sets
  a day cap on Settings › Installation › AI, the AI (hosted) card (its **Open…**). It clears
  only when a cap is set. With hosted AI off it is not drawn, since no call is made; it
  returns when AI is on again. The day cap is the only AI cap that can be unset: a background
  feature's day and month caps are always amounts.

- **The installation's day cap**, while hosted AI is on and a day cap is set: "AI spend is at
  53% of the day cap ($0.80 of $1.50)", a warning from 50% and critical from 80% (the chip's
  amber and red); and at or over the cap, "AI spend reached the day cap", critical, since every
  AI call is then refused until the day ends. It clears when the day ends (the day cap's
  midnight), or when an admin changes the day cap past today's spend, sets no cap, or turns
  hosted AI off. With AI off or no day cap there is no such row: the chip says "AI off", or
  "no cap" (and with no cap the row above stands).
- **A background feature against its own caps**, per network: at 50% and 80% of its day or
  month cap, and stopped when it reached one. These clear when the day or month ends, or when
  its caps change or it is turned off.
- **A background feature running above its estimate**: at 150% or more of the estimate it was
  approved at ("running at 367% of the estimate it was approved at ($0.44 a day against
  $0.12)"), its average over the complete days since it was turned on. It clears when that
  average falls under 150%, when an admin turns it on again with a new estimate, or when it is
  turned off.
- **A background feature's approval ending**, per network: from 3 days before its 14-day
  approval ends, "The approval of <feature> on <network> ends in 2 days", a warning naming who
  turned it on, when, and the moment it ends; once it has ended, "The approval of <feature> on
  <network> ended <time>", critical, since the gateway then refuses its calls. Its action: turn
  it on again in Settings › AI (**Turn on again…** on its row, accepting its current estimate
  for another 14 days), or turn it off. It clears only then, never by time, so an ended
  approval is never silent.
- **The provider's workspace usage limit**, while hosted AI is on: "AI is unavailable: the
  provider's workspace usage limit is reached, until Oct 31 18:00 MDT; an admin raises it in
  the provider's console" (the moment in your own zone, its UTC on hover), critical. Its cause quotes the provider's refusal
  (which call, when, and the provider's own words) and says every AI call is refused until
  then without asking the provider, people's presses and background features alike. Its
  action: an admin raises the workspace's usage limit in the provider's console, then presses
  **Test** on Settings › Installation › AI, the AI (hosted) card (its **Open…**),
  which asks the provider again; or wait until the moment. It clears at that moment, or when
  a call is answered (that Test, after the limit was raised), or when hosted AI is turned off.
  When the provider named no moment, it clears 10 minutes after the refusal, when the next
  call asks the provider again.

A feature's rows also carry **Open…** to Settings › AI, where its caps change and it is turned
on again.

**Lines withheld from AI requests** (read on each recorded AI call). Before any AI request
leaves, {{product}} withholds each line of the data it carries that reads as an instruction to
the model ([Lines withheld as instructions](alert-evidence#withheld)). One warning row per AI
feature that withheld a line in the last day: "2 lines aimed at the model were withheld from 1
explain call in the last day", its cause naming the kinds of words found, the newest call,
what it was about and where in its data each line was. Someone who can write a device's logs,
descriptions or records may have aimed them at the model. Its action: read the call's record in
History and the lines where they were read, and find who wrote them. It clears a day after the
last such call, or when you acknowledge it with a reason and what it was: a true positive
(someone aimed the lines at the model: investigate who wrote them), benign or a test, or a false
positive (the words were not instructions; these are the flagger's tuning evidence). What you
chose is recorded with the acknowledgement and shown in History. A later call that withholds a
line raises it again. An evaluation's own calls (a recorded case planting a line on purpose)
raise no row.

## How a row clears {#clearing}

Every row says, under its cause, how it leaves the page: "Clears when …". There are three ways:

- **The condition resolves.** Most rows: the source reads the thing fixed (a later drift check
  finds the device matching, a job's next run reads ok, a device answers again). Doing the
  row's action is how you make that happen; the row leaves at the source's next read. A
  self-healing proposal (a Critical row: "<device>: <what changed>. Mercury has a fix …: it
  needs your decision") leaves once a person decides on its card: **Review the fix…** opens
  it over the page, with **Approve and run on <device>** (by the proposal's hash, a reason optional
  unless a line needs one) and **Decline** (with a reason; nothing is sent)
  ([Approve or decline a self-healing proposal](heal-proposal)). A dry-run record leaves once
  you mark it on its row: **Was that right?** opens it to **Right** and **Wrong…**
  ([Dry run: Right or Wrong](heal#mark)), or once a later fix of its problem lands and is
  verified (a later heal of its own incident, or a fix of a later incident of the same
  problem): then it is not asked "Was that right?" any more, and *What was checked* says how
  many dry-run records a later verified fix closed. A can't-fix row stays, linked to its
  incident, while a fix of it runs or has passed (Mercury working), until the incident
  closes. One change is one row: where self-healing holds a
  device's change as a proposal, a can't-fix or a hold, that device's drift ("<device> has
  drifted from its saved config") is drawn inside that row as "Also: …", never as a Critical row of
  its own; a dry-run record goes the other way, inside the drift row, which is then the row
  to act on.
- **A person acknowledges it.** For an event that cannot un-happen: an unplanned restart, the
  same line authorised again and again, an operation interrupted while it held a device, the
  new host keys a planned window kept, a deploy whose verify could not read back lines the
  device prints in another form, a deploy, restore or command plan that did not finish clean
  (that receipt only: read it on the device's History tab, then plan again, or acknowledge it
  with what you found; a later one that fails is a new row), a span of configuration changes
  self-healing could not scan (that span only); within a measured band, a chronic alert and an adjacency a
  device keeps logging down; and, until the workflow's next scheduled run, a scheduled
  quality job's failed run; and, for a week, what a check that ran well found ([below](#acknowledging-a-check)); and a self-healing recurrence or fight, until its count since
  reaches the setting again. See below. A host step a release owes is closed on the Update
  page instead: its row's one action, **Open the Update page**, is where you say it is done
  or decline it with a reason ([Declining a host step](update#declining-a-host-step)).
- **Time.** An unplanned restart stays for 7 days if nobody acknowledges it; a pending
  approval expires after 48 hours (expiring executes nothing); an adjacency logged down
  clears a day after its last unexplained drop; an AI spend row about a day's or a month's
  spend clears when that day or month ends; a recurrence or a fight clears once the oldest
  incident it counts leaves its window, unless another comes first; a span of configuration
  changes self-healing could not scan (when detection read again, the changes were older than
  its 24 h horizon, so it skipped them) clears a day after detection read again, the moment
  drawn on the item. Nothing you press scans that span now, so the item offers only
  **Acknowledge…**; the drift check still compares each device with its saved config on its own
  schedule.

The acknowledgements in force are listed beside the table ("Acknowledged, so not listed"),
each with who, when and why, and those hiding no row now apart ("Acknowledgements in force,
hiding nothing now").

## Acknowledging an event {#acknowledging}

An unplanned restart, or a line authorised again and again, is something that happened, and
nothing will make it resolve. When you have looked into it, press **Acknowledge…** on the row:
a box opens over the page beside it. Say in a few words why it needs nothing more (what you
found, or why it was expected), and press **Acknowledge**, or **Cancel** (or Escape) to leave
it. The reason is required (at least three words); a refusal is said in the box with what you
typed. Recorded with your name, how your identity was established and the time, the box closes,
the row says "Acknowledged." and leaves the page.

**What counts as authorised again.** The row counts, from the receipts, each change that sent
the line to the device. A command plan's run (a saved fix, a built-in recovery such as the
err-disable recovery's `shutdown`) counts only when it may have left its line in the
configuration: one that ran and verified with the configuration as before, found nothing to
do, or was rolled back with nothing still differing is a transient run and counts nothing; one
that failed, was not verified, tripped again or was rolled back and not restored counts.

- **The answer is drawn on the row at once.** Once it is recorded, the form closes and says
  "Acknowledged.", and the row leaves as the list next redraws. A refusal keeps the form open
  and says why. **Cancel** is offered only before you send: once sent, the acknowledgement
  is taken back only by withdrawing it on History ([below](#withdrawing)).
- **If no answer comes within 6 seconds**, the form says so and frees the button: whether it
  was recorded is not known until the list next redraws. The row leaves if it was recorded,
  and stays with **Acknowledge…** if not.

- **An acknowledgement covers that one event.** A new restart of the same device is a new row;
  the same line authorised once more after you acknowledged it raises the row again. A planned
  window's new host keys, corrected after you acknowledged them (a key moved to the window
  that should have taken it: [Accept a new host key](rekey#planned-window)), are a new row
  too.
- **An acknowledgement covers the device it was made for.** One made for a device that was
  retired or abandoned, or before the Create of the device now holding the name, hides none of
  the new device's rows (an alert series or an adjacency named by the device), and is not
  listed in force. History keeps it.
- **The record keeps the event.** The device's History still shows the restart as unexpected,
  marked "acknowledged" with who and why.
- **A planned window cannot be declared afterwards to clear one.** A restart is planned only
  when the tool did it (its Reload) or was told beforehand (a planned-restart window). A window
  recorded after the tool saw the restart it covers is refused, unless it is marked as a
  correction with its own reason: a restart that really was planned and only recorded late.
  History then says the window was a correction, and why.

### Withdrawing an acknowledgement {#withdrawing}

An acknowledgement made by mistake, or one whose reason no longer holds (the streams it said
were connected are connecting again), is withdrawn where it is recorded: on History, open the
acknowledged row (or the restart it was made on), press **Withdraw…**, say in a few words why
it no longer holds, and press **Withdraw the acknowledgement**. The reason is required, in the
same shape as an acknowledgement's.

- **Its row comes back** on Needs attention while its event stands: the next acknowledgement
  of it is a new one, with its own reason.
- **Both records stay.** History keeps the acknowledgement, marked "withdrawn" with who, when
  and why, and the withdrawal as its own row naming the acknowledgement it withdrew. Nothing
  is deleted, and nothing is sent to a device.
- **One acknowledgement, once.** A withdrawal names the acknowledgement by its row, its event
  and when it was made; one already withdrawn is refused, saying by whom and when.

### A problem that keeps coming back, or a fight {#acknowledging-a-finding}

Self-healing's two findings ([A problem that keeps coming back](heal#findings)) are rows of
their own, each a warning with its incidents linked, and neither stops a fix:

- **A recurrence**: "<device>: <what> <condition> by <cause> happened N times since <time>",
  the same problem opened at least the network's count of times within its hours; its action
  opens its newest incident, to find what keeps causing it.
- **A fight**: "Mercury keeps fixing <what> on <device> and something keeps undoing it", the
  same fix verified and the problem back within the network's minutes, its count of times; its
  cause ends "Mercury keeps fixing it", and its action is to find what keeps changing it.

Each offers **Acknowledge…**, whose note is optional ("A note, if you want one (your name and
the time are recorded)"): who, when and the note are recorded. Acknowledged, the row moves to
the acknowledged list, and it is counted again from that moment: it returns only when the
occurrences since your acknowledgement reach the setting again, a new event, its cause then
naming who acknowledged it, when, and how many times it has happened since. A declared fault
drill's incidents never count.

### A scheduled job's failed run, until its next scheduled run {#acknowledging-a-scheduled-job}

A scheduled quality job (the weekly mutation run, the coverage nightly) whose newest scheduled
run failed is a row until a scheduled run succeeds; a dispatched run does not clear it. While
the fix waits, you can acknowledge it with a reason, and the acknowledgement **expires** at the
workflow's next scheduled run, read from its cron in UTC ("0 14 * * 0": the next Sunday at
14:00 UTC).

- **When you acknowledge it**, the tool reads the workflow's cron and records the moment of its
  next scheduled run with your reason. If the cron cannot be read, nothing is acknowledged and
  the form says why.
- **Until then** the row is not listed, and the acknowledged list says "Acknowledged by <you>
  until the next scheduled run (<when>): <reason>". The count re-reads at that moment.
- **At that moment** the row comes back by itself while the job is still red, naming the
  acknowledgement that ended, so a failure that persists is never hidden for longer than one
  period. GitHub starts a scheduled run hours late at times; the row comes back at the cron's
  time all the same, and leaves when a scheduled run succeeds.
- **A later failed run is a new row**: the acknowledgement covers the run it was made for, by
  that run's id.

### What a check found, for a week {#acknowledging-a-check}

A scheduled check can run well and still find something: the heartbeat check, for example,
finding a device whose heartbeats come at uneven intervals. That is a Warning of its own, "ran
and found:" with the verdict and the device, and never the check failing, which is a row of its own with no
**Acknowledge…**. When you know the cause and nothing more needs doing now, acknowledge the
finding with a reason:

- **For a week** the row is not listed, and the acknowledged list says "Acknowledged by <you>
  until a week later (<when>): <reason>".
- **It covers what the check named**, the device and the verdict, and not the figures, which
  move at every run. Another device or another verdict shows the row at once.
- **After the week** the row comes back by itself if the check still finds it, naming the
  acknowledgement that ended. When a later run finds nothing, the row leaves for good.
- Only a failed run is acknowledged this way. An overdue job (no success within its period)
  and a job whose runs cannot be read clear only when the condition resolves.

### A device restarting as planned {#restarting-as-planned}

A device inside a planned-restart window (its Reload, or a window declared beforehand) is not
something wrong, so it raises no row: *What was checked* says "edge1 is restarting as planned
(until …, by …)" under Reachability, and its Grafana alerts are said there too, held until the
window's end plus a settle margin (19 minutes: its telemetry alerts outlast its return). The
window also sets a Grafana silence on those alerts, as the person who declared it, so Grafana
pages nobody. If the device is still not answering when the window ends, it is a critical row
again, naming the window that ended; an alert still firing after the margin is a row again.

What the operation predictably causes elsewhere is held the same way, until the same time: the
devices its preview said Mercury loses reach to ("access1 is out of Mercury's reach as
expected while edge1 restarts as planned (by …); expected back by …"), an adjacency with the restarting
device at one end, its protocols that cannot be measured while it is down, a neighbour's logged
drop to it, and a drift check that could not read either device (the next run reads them
again). Each is said under *What was checked*. A device the preview did not predict is raised
as usual. Only a Reload records what it predicts today; a window declared by hand holds its own
devices alone.

Each alert is judged by its own device, never by what began beside it. Alerts whose onsets fall
within six minutes of each other are grouped into one row, its title naming where and what
("edge1: 2 telemetry streams lost (101, 102)", or "2 devices (edge1, edge2): 2 alerts: Device
unreachable (SNMP)"), but an
alert on a device restarting as planned (or drained) is taken out of the group first and said
under *What was checked*, so another device's live alert that began at the same moment is a row
of its own. A silenced alert is never grouped with a live one either: it keeps its level in a
row of its own, saying who silenced it and until when, each silence said once. A silence is
not an acknowledgement: it is set in Grafana and stops Grafana paging anyone, while the alert
stays a row under its own level, never under **Acknowledged**, which lists only what a person
acknowledged in Mercury ([Acknowledging an event](#acknowledging)). So "who silenced this
alert, and until when?" is answered on the alert's own row, and only while a silence stands;
with none, the row names none. The row's list
of alerts names, for each, its onset and how that was decided, and on a silenced one "**silenced
in Grafana** by <who> until <when>" with the silence's comment in quotes; a silence Grafana's
list did not return is named by its id, its author and end never guessed. Hover an alert for its
fingerprint and where its device came from, and a silence for its id and what it matches. The
device's own page says the same in its Alerts check, in amber: "held: edge1 is restarting as
planned …".

A device's lost telemetry streams are always a row of their own, whatever began beside them.
The row carries **Re-subscribe
<device>'s telemetry (<ids>)…**, which opens the row to its card: what will be true afterwards,
each subscription ticked, the exact program, a reason and the button
([Re-subscribe a lost telemetry stream](telemetry-resubscribe)). A device that two networks
name is not offered it, and the row says so.

### How critical an alert's row is {#alert-severity}

An alert's row takes its level from its rule's own `severity` label in Grafana: `critical` is
Critical, `warning` is Warning, and an alert whose rule is labelled `info` is a record, said
under *What was checked* and never a row. A rule with no severity label is Critical, as every
alert was before the label was read, so a new rule never arrives quieter; a label with any
other value is Critical too, and the row's **Details for the record** name the value. A row
of several alerts takes the worst of them. The level is the rule's: to change it, change the
label on the rule.

Mercury's own lost-stream rules are labelled `warning`: a lost stream is visibility lost
while the device still answers. Critical is an outage, something down or unreachable for its
users, so a lost stream is Critical in one case only: **its device is not answering.**
Whether it answers is Mercury's reachability reading (a probe of each device every 5 seconds,
taken as current for 150 seconds). A device counted as not answering has its lost streams
drawn inside its not-answering row, as "Also: …", never as a second row.

**Several devices that lost their streams together** are one row, not a row each: lost streams
on three or more devices that began within 150 seconds of each other (or on every streaming
device, when there are two) are one Warning, "3 devices stopped streaming telemetry together
(edge1, edge2, edge3)". What they share is the collector, the path to it, its scrape, or one
change made to all of them; a collector losing every stream is a monitoring gap, not an
outage. Each device's own row is under it, closed, still offering its Re-subscribe. A device
not answering is not counted: it is on its not-answering row.

When the reachability reading cannot say whether the device answers (it could not be read,
it is older than 150 seconds, or it holds no device of that name), the row stays a Warning
and its title says so: "edge1: 2 telemetry streams lost (101, 102) (not known whether edge1
answers)".

### A lost telemetry stream, opened {#a-lost-telemetry-stream}

A lost telemetry stream's row says six things. Opened, two of them are its summary, above What
to do: how long and what it costs, and **Does it need you?** The other four (whether the device
answers, what Mercury cannot see, Seen before and Mercury's diagnosis) are one level down, under
the row's **Details**. Each is written by Mercury's code from its own records, with no AI:

- **How long, and what it costs:** "edge1 has sent no telemetry to the collector for 37 hours.
  What its telemetry carries is missing from monitoring until it does." (SNMP and syslog are
  other sources, which this item does not read.) The time is measured from the alert's own
  onset to the reading the row stands on, never from the device's uptime. It says "no
  telemetry" only when every lost-stream rule Grafana holds for the device is firing;
  otherwise it names the subscriptions that sent nothing. When the reading of Grafana's alerts
  is older than its promise, the sentence says so and speaks of then, not now.
- **Whether the device answers:** "edge1 answers Mercury's reachability probe (ICMP, then TCP
  22): it is reachable, and its telemetry is not arriving." This is why the row is a Warning
  ([How critical an alert's row is](#alert-severity)). A device that missed its last probes
  and is not yet counted as not answering is said with its count, in amber; a reading that
  cannot say is "Not known whether edge1 answers: …", naming why, in amber.
- **What Mercury cannot see until it is back:** one line naming edge1's telemetry-only panels
  on its Monitoring tab, its Telemetry column on Monitoring › Coverage and its Telemetry
  rates in History. Self-healing reads the stream only to say it is back (Re-subscribe's
  Verify and the diagnosis); nothing else it checks reads it.
- **Seen before on edge1 (when):** drawn only when a past loss on the same device matches:
  when it began and cleared, how it ended, and how long that held before telemetry was lost
  again (counted from what ended it, an operation or a logged change, when a record names one;
  else from the alert's clear), with **Open that incident** (Monitoring › Alerts › History, for that device). The
  match is the same device, the same symptom and the same cause first, then the nearest in
  time. How it ended is only what a record shows:
  - **a Mercury operation**, with **Open that operation's record**: a re-subscribe whose own
    check read the stream back is said to have fixed it; any other operation that ran during
    it is said as that, and that no record says it cleared the loss;
  - **no Mercury operation recorded**, with a configuration change in the device's log during
    it, its time, and whether it was made on the console or which account and address the
    line names, and, where the device logs each command it is given, the commands that change
    made (the first five, then how many more), masked as every log line is. It is never called
    a fix by hand: the log shows a change, not what it did;
  - **it cleared by itself**, said only when the device's log holds other lines from that
    time and none is a configuration change. A log that holds nothing from then, or cannot be
    asked, cannot say nothing changed, and the line says which.

  A store that could not be read (the alert history, the operations' record, the receipts) is
  named in the line with why; it is never read as "never seen".
- **Does it need you?** "Yes: the fix changes edge1's configuration, so a person approves it.
  If you don't, edge1's telemetry stays lost." When Mercury's diagnosis (below) finds a cause
  a re-subscribe does not reach, such as nothing listening on the collector or another
  device's change still standing, the line names the diagnosis's next step instead, and says
  re-subscribing alone would not bring the stream back.
- **Mercury's diagnosis:** the newest "a telemetry stream lost" diagnosis recorded since this
  loss began ([A telemetry stream lost](diagnose#stream)), in plain words, with when it was
  read and what it says to do next: "a session that carries nothing (half-open). edge1 reads
  Connected on connection 496, the collector holds edge1's session, and no data has arrived
  on it for 37 hours." Otherwise it says which of three things is true: none is recorded for
  this loss (one read before it began is never drawn as this loss's), one was asked for and
  not made, with its reason, or the record could not be read. Self-healing runs that
  diagnosis by itself where it is on for the device's network; no control on the row runs it
  yet.

The action is Re-subscribe, in What to do. What matched, what was searched and how each
sentence was measured are under Details too, in **Details for the record**. Mercury searches its records when
it reads Grafana's alerts (once a minute, and only while a stream is lost), never when the
page is drawn, so a diagnosis recorded just now appears with the next read.

### A chronic alert, within its band {#acknowledging-a-chronic-alert}

An alert that fires on one series nearly all the time (a port that always discards a little,
for a known reason) stops meaning anything, and a real change on that port would look the
same. Its row offers **Acknowledge…** too, with a difference: the acknowledgement holds only
within the series' measured band.

- **When you acknowledge it**, the tool measures the series' 95th percentile over the last 7
  days (at 5-minute steps, from the alert rule's own query without its threshold) and records
  it with your reason. If it cannot measure the band, it refuses and says why.
- **While the value stays at or under that band**, the row is not listed, and the
  acknowledged list beside the table says "within its band", with the value and the band.
- **When the value rises above the band**, the row comes back. It names who acknowledged it,
  the band and the value now, so a change on a chronic port is still seen.
- **When the alert stops firing and fires again after the acknowledgement,** the row comes
  back, naming who acknowledged it and when this firing began. An acknowledgement covers the
  firing under way when it was given, never a later one, unless it named a planned quiet period
  (1 to 24 hours) that has not yet ended.
- Only an alert on one series, whose rule is a Prometheus query ending in a threshold, can be
  acknowledged this way. Any other alert clears when it stops firing.
