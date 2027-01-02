# Apply a monitoring template

Monitoring is configured the same way on every device by the network's monitoring profile:
one committed document with a section each for SNMP, syslog (the heartbeat is part of it),
NTP, LLDP, CDP, telemetry and IP SLA, and one beside them for the management sources: TFTP
and the SSH client leave from the interface syslog and SNMP traps leave from
(`syslog_source_interface`), so a file Mercury serves a device reaches the address Mercury
knows it by. Each section is derived from the monitoring tools themselves (the connectors in
Settings), and each device inherits it, its own value winning where it has one. Applying the
profile sends a device the profile's lines it lacks, and nothing else.

![Applying the monitoring profile: Coverage reads each device's committed saved config; the preview plans each ticked device's profile-only program from its stored capture and sends nothing; one confirm starts a batch that deploys one device after another, each through the deploy pipeline, and records one saved config commit and a receipt per device.](diagrams/monitoring-templates.svg)

## Where you see it

Monitoring > Coverage shows every device against eight columns: SNMP, Syslog, Heartbeat, NTP,
LLDP, Telemetry, IP SLA and Mgmt sources, each read from the device's committed saved config (never
from the device). A cell reads configured; configured and not reporting, saying where it is
looked into; missing, saying whether the profile supplies it; missing because the device's
template does not render the section the profile supplies (never offered for a deploy); for
IP SLA, missing with the number of probes committed to its intent and not yet sent, or
measured from the device that probes it; declined, with who, when and why
([Decline a monitoring section](decline-section)); excluded by the device's intent, with the
reason; not applicable, with why (the profile scopes the section to other platforms or
roles); not used, when the network has no connector for it; or unknown, when the saved config
cannot be read. CDP is a profile section with no Coverage column. A box for
**Deploy missing templates…** is drawn only where it has something to send; any other device
has no box, and says why on hover.

A network with no monitoring profile of its own that inherits its settings from Default takes
Default's committed profile, and its devices are covered, planned and deployed against it;
Monitoring › Profile says so. Proposing a profile for that network gives it its own. A network
that does not inherit, with no profile of its own, has none, and Coverage says nothing can be
deployed until one is proposed.

The profile itself is made by **Propose from the connectors…** (Monitoring › Profile, opened
from Coverage's notice or from Needs attention when there is none): the tool derives each section from the connector
settings, cross-checks the fleet's committed intent and names any device configured
differently, and commits the profile as you, `Source: profile`, once you confirm its hash.
Nothing is sent to a device by proposing.

## What Apply does

Apply is a deploy scoped to the profile's lines (see [Deploy a change](deploy)):

1. **Choose the device.** On a device's Monitoring tab press **Apply monitoring profile…**,
   or on Needs attention a profile row's **Preview the apply…**. Read: nothing yet. Sent:
   nothing. Recorded: nothing. The device travels in the page's address to the preview.
   Coverage has no profile-only apply: its **Deploy missing templates…** sends the profile's
   missing lines together with the IP SLA probes committed to intent ([below](#combined)).
2. **The preview.** The page draws at once, its preview planning once it has drawn ("Planning
   2 devices in the order chosen…"). Read: each device's committed saved config (the capture the plan computes
   against), its committed intent and the committed profile. Sent: nothing; no device is
   contacted. Recorded: nothing. Each device's plan is the deploy plan with scope `profile`:
   the lines it would send (masked), the profile's lines already in place, the device's own
   intent changes held back (never sent by this action), and each OLD monitoring line the
   profile supersedes, with a box to remove it (Remove lines) and a field for its reason. A device
   with nothing to send leaves the order. With more than one device, **Earlier**, **Later**
   or a drag by a device's grip reorders the page and plans nothing (no program or hash
   depends on the order); **Leave out** plans again, reading "Leaving out…", and every control
   on the preview waits until the new plan is drawn. Once the batch is confirmed it runs in the
   order you confirmed, so these controls are disabled, saying so, and a note above the order
   says the batch is running; open the page again to plan another.
3. **Confirm.** Read: nothing. Sent: nothing yet. Recorded: nothing yet.
   **Apply to N device(s) in this order** (**Deploy to N device(s) in this order** when the
   preview deploys intent) is the confirm; it needs a verified person, and is drawn disabled
   with the reason otherwise. It carries each device's capture and program hashes in the
   order shown, and the removals with their reasons. The server answers at once and starts
   the batch as a job, as you, and the button becomes **Started: its progress is below**,
   disabled, so the same batch cannot be confirmed twice.
4. **The batch.** Read, Sent and Recorded: as each device's pipeline below. One device after
   another, in your order, each program computed again at apply and refused alone, with
   nothing sent to it, if its hash moved. The page shows each device done, running or not
   reached as the job announces it over the live channel, then the result from the
   receipts. Sequential on purpose: a bad change stops after the first device it breaks.

Each device runs the deploy's pipeline, its stages in the order the code declares them:

1. **NetBox** (`netbox_query`). Read: whether NetBox is configured, from the settings;
   nothing is asked of NetBox. Sent: nothing. Recorded: nothing.
2. **The confirmed program** (`template_render`). Read: nothing. Sent: nothing. Recorded:
   nothing. The program you confirmed is used as it is; nothing is rendered again here.
3. **Dangerous lines** (`ci_gate`). Read: the program. Sent: nothing; no session is open
   yet. Recorded: nothing. A dangerous line, or a ticked removal, must carry the reason you
   gave.
4. **Before** (`pre_snapshot`). Read: over SSH, the running configuration (kept for a
   rollback), routing neighbours, routes and interfaces. Sent: only show commands.
   Recorded: nothing yet.
5. **Something to send** (`config_diff`). Read: the program against that read. Sent:
   nothing. Recorded: nothing. A device that already holds every line is refused here.
6. **Send** (`deploy`). Read: the device's replies. Sent: the profile's lines, in
   configuration mode, merge-only, then any removal you ticked. Recorded: the time of the
   push, which verify's BGP watch counts from.
7. **After** (`post_snapshot`). Read: the same facts, on a new SSH session. Sent: only
   show commands. Recorded: nothing yet.
8. **Verify** (`verify`). Read: the two snapshots and the new lines read back. Sent:
   nothing, unless verify fails and the rollback sends the undo. Recorded: the verdict. A
   program that touches only management sections (logging, SNMP, NTP, users, terminal
   lines, banners, the TFTP and SSH source interfaces) gets the quick verify: no wait for BGP's hold
   time. LLDP, CDP, telemetry or the heartbeat's applet get the full one. Either way, each new
   line is read back.
9. **Save** (`save_startup`). Sent: `write memory`, only once verify passed. Recorded: whether
   it saved.
10. **The saved config** (`save_golden`). Read: the configuration after the change. Sent: nothing.
   Recorded: the batch's captures as ONE saved config commit, as you, after the last device.
11. **The record** (`audit_log`). Read: nothing. Sent: nothing. Recorded: the run's audit
    file, whatever happened; and, after the commit, a receipt per device (what was sent, the
    checks that ran, any rollback), shown on the device page's History tab.

## Deploy missing templates {#combined}

Coverage's **Deploy missing templates…** sends each ticked device ONE program: every template
it is missing, the profile's lines and the IP SLA probes committed to its intent, sent,
verified and rolled back as one. Nothing else in its intent is sent, and nothing on a device
is removed. It is the deploy above with scope `templates`:

1. **Choose the devices.** On Coverage, tick devices (a box is drawn only where something can
   be deployed) and press **Deploy missing templates…**. Or, on Monitoring › Profile, press a
   section's **Deploy to the <count> missing it…**: the same page opens with exactly the devices
   that lack that section (never one that declined it, or whose template renders none of it).
   Either way each device is sent every section it misses, not only the one you pressed for.
   Read: nothing yet. Sent: nothing. Recorded: nothing.
2. **The preview.** Read: each device's committed saved config, its committed intent, the
   committed profile, and Coverage's stored reading of which templates are missing and which
   are configured and not reporting. Sent: nothing; no device is contacted. Recorded:
   nothing. The page draws at once ("Planning one program for each of the <n> devices
   chosen…"), and the preview, with the heading's count of the devices it sends to, follows
   once each device is planned. A card per device in the order they will go: the templates its program holds, the
   program itself (the first device's open, the others one click down), its checks, with the
   operands they compared on hover, and each template that is configured but not reporting,
   named with **Diagnose it on <device>**. A template not reporting is never part of the deploy: its
   lines are already on the device, and the cause is looked for on the device's page.
   **Earlier**, **Later** and **Leave out** plan the deploy again, busy on the button while it
   plans; once the deploy is confirmed they are disabled, since it runs in the order confirmed.
3. **Confirm.** Read: nothing. Sent: nothing yet. Recorded: nothing yet.
   **Deploy to N device(s), in this order** is the confirm (it needs a verified person, and is
   drawn disabled with the reason otherwise); **Back** returns to Coverage with nothing sent.
   The confirm is bound
   to the programs on the screen: if a device or a template changed since, that device is
   refused, with nothing sent to it, naming what moved. The server answers at once and starts
   the deploy as a job, as you.
4. **The deploy.** As the batch above, one device after another in your order, each through
   the deploy's pipeline, then one saved config commit and a receipt per device, with two
   differences:
   - **Verify reads every line it sent back,** quick or full. A line the device does not show
     fails verify, and the device's whole program is rolled back: one change, rolled back as
     one, never a device left with part of its templates.
   - **The first device that fails stops the rest,** whatever failed: its push, its verify,
     or a program that moved since the preview. The devices after it are not attempted, and
     the result says so. (Other deploys stop after repeated failures.)
5. **The arrival watch.** Read: Coverage's stored reading, each minute (it reads Prometheus
   and Loki itself; the watch asks nothing of its own). Sent: nothing. Recorded: nothing; the
   watch is in memory with the job. For 15 minutes after the batch, each template a deployed
   device was sent is watched for its first data: SNMP's and IP SLA's first scrape, the first
   syslog line, the first heartbeat, telemetry's first series. The result shows each as it
   arrives, with its time and how many seconds after the batch, and anything still missing
   at 15 minutes says so, with a link to the device tab where its cause is looked for. NTP and
   LLDP are device state, not an arrival, and are said as not read. It never blocks and never
   rolls back: the configuration that read back stays. The 15 minutes is about 2.5 times the
   slowest expected arrival (a 5-minute heartbeat and a 1-minute reading); the first real
   deploy's arrival times are its measurement.

### Why arrival is watched after the batch {#arrival}

Waiting for each device's data inside its verify would add 5 to 6 minutes to every device
(the heartbeat fires every 5 minutes, and the reading is taken once a minute), and could
never see SNMP: a device's scrape target is written only after the last device, when the
batch's saved config commit wakes the targets keeper, which rewrites from the committed saved configs the
target files of the Prometheus that serves the device's network (Default's, or the network's
own), in the targets directory that network's settings name. So the batch deploys and verifies what it
sent, and arrival is watched afterwards, as a report, not a gate.

## The heartbeat

Each device runs an applet that logs a heartbeat line on a timer (the profile's syslog
section sets the interval, from the syslog connector's heartbeat seconds), sent by syslog
to the log store (Loki). A Grafana alert
rule per device, with a window measured from that device's own arrivals, fires when the
heartbeat stops; the tool reads Grafana's alerts every minute and the stopped heartbeat is a
Needs attention row. An hourly check on the host (`nmas-heartbeat-check`, a systemd timer)
re-measures each window; when a device's rate has moved, job health raises a row whose
action opens the re-measure, which writes new rules as you and names the one host step that
installs them in Grafana. The page draws the re-measure as Mercury's heartbeat reader last
measured it, with when, so opening it waits on nothing (a measurement takes about 14 s for a
dozen devices). The reader reads every 15 minutes, and at once after intent, the inventory or
a setting is committed: each time it compares the installed rules, and it measures from Loki
again only when what the windows are measured from has moved (the devices told to heartbeat,
a device's restarts, where its own arrivals begin or its platform, the syslog job, the
interval) or the measurement is 4 hours old. A window is measured from a week of arrivals, so
in 4 hours it barely moves, and the page's "Measured" says how old the windows are. When the newest measurement refused (Loki not answering for every device, say), the
page draws the last good one and says why. Its Write column is ticked for each device whose
check fails.
**Write the ticked windows** is the confirm, drawn only when a window needs writing. Only
the ticked devices' windows are written; every other device keeps the rule Grafana runs now.
At the confirm, each ticked device is measured again, and if its window moved since the
preview, nothing is written and the refusal names both windows. A heartbeat arriving
elsewhere in the fleet does not move the confirm. That host step is still a person's: an
automatic re-measure and install is decided, and not built.

A window is measured from the device's own life only. Loki holds a device's lines under its
name, so a device that took a retired or abandoned device's name, or any device since its
Create, is measured from the arrivals, configuration changes and restarts after the newest of
its name's retirement, abandoned onboarding and Create. A new device has few of its own, so its
window is provisional until it has heartbeated for a few hours, and the rule says so.

## Propose the profile {#propose}

On Monitoring › Profile, **Propose from the connectors…** derives each section from the tool
that consumes it, and the fleet's committed intent is the cross-check. Nothing is sent to a
device.

1. **Derive.** Read: the connectors in Settings, every device's committed intent, the committed
   profile. Sent: nothing. Recorded: nothing. Each section is new, changed, as committed, or not
   proposed with why (its connector not configured; the devices holding two or more versions of
   its shared fields, when the tool never picks one: see the next step). The card says how many
   devices' committed intent it cross-checked, and names each device it did not read with why (a
   device with no full committed intent): those are not cross-checked, and not counted in what
   changes on the devices.
2. **Choose a version, where the devices differ.** Beside such a section the
   card offers one control per version, **Use the version held by edge1, edge2**, naming the
   devices that hold it. Pressing one previews the proposal again with that version chosen
   (Read: as in step 1; Sent: nothing; Recorded: nothing): the section is proposed, and the card
   says "You chose the version held by edge1 (its id)" and what every other device would gain
   and keep ("core1 gains: snmp ifmib ifindex persist"). The choice is part of the proposal's hash and the
   confirm carries it; another control changes it. A version no device holds now (a link kept
   from before the fleet changed) is said, "Not applied", and never chosen for you.
3. **Measure what reaches the devices.** For each new or changed section, each device it applies
   to is rendered through its own template with and without it: a template that renders none
   of it is named, since the section would reach that device's intent and never its
   configuration (bring in the shipped template on Templates).
4. **Confirm.** You commit as yourself, bound to the proposal's hash and any version you chose:
   if intent, a stored value, the committed profile or the choice moved since the card showed
   it, nothing is committed and the card is drawn again, saying what moved.
5. **Commit.** The profile, one commit, `profile: proposed: …`, as you; a chosen version is in
   its subject ("chosen: snmp as held by edge1"). Then Coverage shows each section missing
   where it is, and its **Deploy missing templates…** sends it.

## Changing (awaiting the operator's sign-off, 2026-10-02) {#changing}

Each section becomes a template with its own settings (Settings > Monitoring templates),
Coverage's cells each offer Deploy for one template, and IP SLA's probes are generated by its
template and committed with it in one commit. This page is rewritten when that is built.

## Save a template's settings {#save}

Nothing saves a template's settings yet: there is no Settings > Monitoring templates page,
and no template exists apart from the profile's sections. Two saves exist today that come
closest:

1. **The connectors** (Settings > Integrations > Monitoring profile). Read: nothing. Sent:
   nothing. Recorded: the syslog settings (host, trap level, origin id, source interface,
   heartbeat seconds), snmp_exporter's file and auth module, the trap host, Telegraf's
   listener and the NTP servers, in the app's settings, validated. Nothing is committed: the
   next Propose derives the profile from them. **Test** checks what can be checked.
2. **IP SLA's policy** (Monitoring > IP SLA, reached from Coverage's IP SLA cells). Read: the
   committed profile. Sent: nothing. Recorded: the profile's IP SLA section (its targeting,
   and its frequency, 10 to 3600 s) committed
   as you, `Source: profile`, refused if the profile moved since the page showed it. The
   page's **Set the policy** (**Change the policy** once one is set) commits it; it adds no
   probe by itself. The probes it suggests are a SECOND commit, into the chosen devices' intent
   (`Source: ip-sla`), and are sent by Coverage's [Deploy missing templates](#combined) or by
   the scoped apply (scope `ip_sla`, "Send the IP SLA probes") the IP SLA page opens once
   they are committed, never by the profile's Apply.
   **Commit the ticked probes to intent, then preview sending them** makes that commit for
   the probes left ticked, as you, and then opens the scoped apply's preview; nothing is sent
   until that preview is confirmed. Coverage reaches the page for the devices that run no
   probe with **Suggest IP SLA probes for them…**. Each of these commits needs a verified
   person; a refusal is drawn beside the button, and nothing is committed.

   **A probe that already runs at another frequency than the policy's** is listed in its own
   section, "Probes off the policy's frequency". Each shows its frequency now and after, and
   its cost on the device. The frequency is the platform's when the policy names one, else the
   network's. Ticked probes are committed to their devices' intent the same way (`Source:
   ip-sla`), by **Commit the ticked frequencies to intent, then preview sending them**, and
   sent by the same scoped apply.

   A probe that runs cannot be edited in place, so the preview's program deletes it and creates
   it again from intent. That is refused, naming its removal probe, until the delete
   (`global.ip-sla-operation`) is measured on the device's platform.

   **A probe committed and not on its device** stays listed in "Committed, not yet on the
   device". The batch commits intent before it sends, so a device it failed to reach already
   matches the policy in intent while it still runs its old probe. Each row says what intent
   holds and what the device runs, with the last failed send's reason, and
   **Retry <device>** opens the same preview for that device alone: a new program and a new
   confirm, never the old batch's. The row clears when the device's configuration carries its
   intent. The batch's own card offers the same **Retry <device>** for each device it did not
   deploy.

   The targeting is one of four. **Upstream** probes what each device depends on: its static
   default gateway, else its routing peers, else the next hop of its widest static route, so
   a network whose devices differ (one with a static default, one running only RIP, one
   reached by a static route alone) gets a probe for each. **Peers** probes the routing peers
   its intent implies (OSPF, BGP and RIP), one probe per shared network; **gateway** only the
   static default route's next hop (a management VRF's default never counts); **none** probes
   nothing. A device the targeting names nothing for is listed with the reason. A path between
   a switch and a router is probed from the router, sparing the switch.

The signed-off design (not built) says: each template's settings live with it in Settings >
Monitoring templates, one compact row each; IP SLA's are its targeting, its frequency and its
CPU note. Saving a template commits it and the per-device lines it generates (IP SLA's probes,
in each device's intent) as ONE commit. Nothing is sent until a deploy.
