# The device page

Everything about one device, addressed by its name and its network:
`/v2/device/<name>?list=<network>`, or the network the app is showing when the address names
none. Every link, tab and action on the page keeps that network, so the page never switches to
another network's device of the same name; a confirm sent from a page of another network does
nothing and says so. When the address names no network and the name is not in the network
shown, the page says which other network holds it, with the link, or lists each network that
does; an address that names a network where the name is not says only that. Its title names
the device and, beside it, its platform in words and its model (hover either for where it came
from); under the title, its address, the account the tool signs in as and its network.
Beside them, the two everyday actions as buttons, and **More** for the rest.

## Actions {#actions}

The two everyday actions are buttons beside the device's name: **Plan a deploy…** and **Save
running config**. Everything else is under **More**, one menu in groups, each headed by the
question it answers: **Change what it runs** (Start intent from saved config, Restore from,
Remove lines, Run a privileged command), **Undo a change** (Revert intent, Retry rolled-back
change), **Startup and sign-in** (Rotate credential, Persist, Accept new host key), **Restart
it** (Reload, Declare a planned restart, Verify again), **Check and test it** (Check drift now,
Diagnose, Declare a fault drill), and Retire alone at the foot. Every action runs here: the
menu holds its items and nothing else (a heading is no item: it takes no click), each offered
item and each button says on hover when to use it (Save running config records what the
device runs as its saved config in Mercury; Persist saves it to startup on the device; Check
drift now reads whether it has departed from its saved config), and a button is offered or
greyed by the same rules as a menu item. An action's card opens over the
page, the tab you were reading dimmed behind it and left as it was; its **Cancel**, or
**Close** once its result is drawn, puts the page back, and so does Escape. A click on the
dimmed page does nothing, so a preview is never lost to a stray click. A card opened from its
own address (a Needs attention row's link, or a page reopened on a running operation) is drawn
in the tab's place. Revert
intent and Retry rolled-back change are offered only while a rollback blocks a change on the
device; an item that is not offered is greyed and says why in a few words on hover. **While
a run holds the device** (a deploy, a heal, a rotation, a re-subscribe, anything that takes
it), a banner under the device's name says so across the page, "<device> is held: <run> since
<time>, by <who> · **Open the run**"; Open the run opens the page on that run's card. In the
menu every item that would change the device is greyed and reads "Not offered: held by <run>
since <time>" on hover, because the server refuses a second operation on a held device, by
name, and never queues it. **Check drift now** and **Diagnose** stay offered: they are reads.
The banner goes and the items return by themselves when the run ends. **An observe-only device** (NetBox's rendered config context sets
`mercury.management` to `observe`) is read, captured and drift-reported, and offered nothing
that changes it: a banner under the device's name, where the held banner goes, names the
state and where NetBox set it ("observe (the device's local config context)"), and Plan a deploy, Restore from, Remove lines,
Rotate credential, Persist and Run a privileged command are greyed, each saying why on hover;
every one of them is refused by the server too, naming the key. **Reload** opens its card, and
the card's first gate, "Mercury may change it", fails on an observe-only device: observe means
Mercury changes nothing on it, its running state included (a router's reload takes down what it
serves). To reload one through Mercury, set it to **Managed** first (its NetBox tab, **Set management…**). No
onboarding is accepted at an observe-only device's management address either (its primary IPv4
or IPv6, or its out-of-band address), whatever name it is given. **A host** (its role's
`mercury_kind` is `host`, a Linux host Mercury manages services on) is offered no Save running config or
Start intent from saved config either: it has no saved config. **Save running config runs here**: its card takes the place of the
tab you were on, reads the device, and shows what its saved config would become, against the saved config
now and against committed intent, with the checks and the confirm bound to that read; once you
record it, the same card shows the commit, who and when (the read's timings on hover), what is
still true against intent, and what to do next. **Persist and Rotate run here too**: Persist's card says what the save sends and then reads, what it will not do, its operands and checks, and after the save whether the startup config carries the credential; Rotate's reads the account's line, shows the plan with the new password never shown, and after the confirm waits for the rotation and draws its result with the one next step. **Plan a deploy runs here as well**: its card shows the exact program from committed intent, each dangerous line waiting on your stated reason, the lines left on the device (tick one to remove it, with its own reason), what will not happen, the operands and checks, and the confirm bound to that program. While it runs, the card shows the pipeline's stages (done with their times, the one running with what it waits on); after, the result from its receipt, and if verify failed and rolled back, its two ways out (Revert intent, Retry with a reason). **Restore from runs here**: its card lists the moments the device can be restored from (its saved config now, its older saved configs and the fleet snapshots holding it, each with the message recorded with it and its credential state), then the chosen moment's program, each line waiting on your stated reason (a dangerous line, an account the moment adds back), what stays on the device, the operands and checks, and the confirm bound to that program; it runs as a job, as the deploy does. **Revert intent and Retry rolled-back change run here**, offered only while a rollback's block stands on the device (otherwise each row says why): Revert's card starts on the commit the rollback undid, shows the intent document after the revert, what it will not do (nothing is sent to the device) and the confirm bound to that commit; Retry's shows the blocked program and offers its confirm once you state why the change was right after all, recorded as you say it. **Remove lines** opens the deploy's card at its lines left on the device, highlighted, because removals are made as part of a deploy: tick the lines to remove there, and anything intent adds is sent with them. A device holding nothing removable opens nothing: the row says so in place. A row stays open and busy on itself until its card arrives, and a click made while the page is still loading is kept and carried out once it has. A card refused because another operation holds the device says who, and reads again when the tool announces that operation finished; a Rotate card freed by a rotation that ran meanwhile shows that rotation's result, never a second offer to rotate. Cancel or Close puts the tab back. **A Save running config, Rotate, Plan a deploy, Restore or Reload you left running opens again here** (a Save running config's preview too, once its read is done and you have not seen it): the page opened while one runs on the device, or after one finished that you have not seen, shows its card in place of the tab, saying it was reopened and when, whether you came from the top bar's In progress chip, a bookmark or the Devices list ([What is running now](getting-started#in-progress)). **Start intent from saved config runs here**: its card shows the intent document that would be committed (the first lines of the change, the whole document one click below), whether the template reproduces the device (a line it does not model is named, and blocks a deploy until modelled or acknowledged), the device's own lines (its self-signed trustpoint, certificate bodies and licence UDI, never blocking and never intent), and the confirm bound to the seed; after it, what stays true and the Configuration tab or a deploy plan as next steps. **Retire runs here**: its card asks why, lists what retire changes in order, what is generated and so dropped (with when), what survives (with how each is removed) and its checks, and refuses until a break-glass export holds the device's current credential, pointing at Credentials; after it, the result says what was dropped and what is still to remove, and the device's address shows its retired record from then on. **Run a privileged command… runs here** (Tier 2): its card offers clear counters and clear arp-cache on one of the device's own interfaces (the management one never offered), clear logging and undebug all, reads the before-state, and confirms with your reason; the result shows before and after and the verdict ([Run a privileged command](privileged)). **Reload… runs here**: its card reads the device and draws five checks by name (it boots what it runs, its saved config and intent, startup carries Mercury's credential, the boot image, nothing holds it) with what else Mercury loses reach to while it restarts shown first; you confirm with a reason; the run declares its planned-restart window before anything is sent, then reloads, waits and checks it came back running what it ran, on the one stepper ([Reload a device](reload)). Every action under Actions runs here. How each works:
[Deploy a change](deploy), [Save running config and Save all configs](capture), [Remove lines](removal),
[Persist](persist), [Rotate a credential](rotate), [Start intent from saved config](seed),
[Restore and re-apply a fleet snapshot](restore), [Revert or retry after a rollback](revert-retry),
[Run a privileged command](privileged), [Reload a device](reload), [Retire a device](retire).

A device whose SSH host key changed has its new key accepted on its page: **Accept new host key…** on the More menu,
offered only while {{product}} holds a key the device answered with and it refused (otherwise
it says why), Needs attention's row, and a Reload's **Review the new key** each open the
new-key card in place of the tab ([Accept a device's new SSH host key](rekey)). A device whose last reload ended not
verified offers **Verify again…** on the same menu, after Reload… (otherwise it says why), as
its Needs attention row does: it opens the Reload card's offer ([Reload a device](reload)).
**Declare a planned restart…**, after Reload…, offered on every device (it sends nothing),
declares a window over the device starting now, before a restart Mercury does not make: its
card takes how long (15 minutes to 4 hours), why, and whether the device comes back with
new SSH host keys, names the far end of each of its links the window also covers, and
answers in place; while a window holds the device the card leads with it and offers **End
the window now** with a reason ([Declare a planned restart](planned-restart)).
**Declare a fault drill…**, after Diagnose…, offered whenever no drill is open (it sends nothing), declares BEFORE
you inject a fault that an incident on this device within the next 1 to 15 minutes is a drill:
its card takes the expected fault as a choice (a fix kind, or **No fault (testing the drill
itself)**) with an optional detail, the minutes (10 by default) and a reason if you want one,
and **Declare the drill** answers in place (a press with no fault chosen is refused at the
choice, in the card) with the drill's end ([Declare a fault
drill](fault-drill)). While a drill is open on the device the same row reads **End the fault
drill (until HH:MM)**: one press ends it early, once its fault is healed, and answers in place
("Fault drill fd-… ended at HH:MM; incidents from now are real"); a new drill can then be
declared ([Ending it early](fault-drill#end)). The **Drained** badge beside its name in the header is switched
off for now (see [Devices](devices#drained)).

## Overview {#overview}

The tab opens with **one sentence** from what it draws under it: whether the device answers (or
the operation it is under, or that it is not probed yet) and how it stands against its intent
(the Intent check's answer now first), then the checks that need a look, those not known yet and
those not checked ("edge1 is reachable and runs its intent. Every other check passes." only
when each says so). It moves with them. Under it, one quiet line says how old its two readings
are: when reachability was last checked and when what the device runs was last measured (or
that neither has happened yet); hover either for its exact time. Its records (committed intent,
saved config, the profile it inherits, the last measurement) and the Intent comparison are
read in the background, every ten minutes and at once when a commit, a drift run, the inventory
or settings move them, so the tab draws at once; the same line says when they were read, and
redraws itself when a read moves them. Before the first read each says **not read yet**, never
"none"; a read that failed keeps the last good one, saying why.

Then three **health tiles**, each a value the background already holds, each a link to where
its question is answered:

- **Reachable**: whether it answers and since when, and its last 24 hours, a cell an hour, as
  on Home's strip (green every probe answered, amber a probe missed under its threshold, red
  not answering, grey nobody probed that hour); hover a cell for its count, the value for the
  last probe's result. It opens the Monitoring tab.
- **Config**: how it stands against its intent, the Intent check's answer now ("compared now",
  with the lines that differ counted) before the last measurement's; when the two differ it
  says the state the Devices list shows until a save measures it again. It opens Intent
  against what it runs, below.
- **Neighbours**: how many adjacencies its intent implies are up, and how many are not, by
  protocol, as the Neighbours tab draws them, which it opens.

A tile whose value is not read yet says what is missing, never a zero. Uptime, CPU and the
interfaces are not drawn: nothing holds them per device, and a device's uptime is its own
clock's word.

Under them, across the tab, **Intent against what it runs**: the **Intent** check (below) as a
section of its own, its answer beside the heading (**matches**, **departs** or **not known**),
then the check's words (which say the counts), the lines that differ folded one level down under
**The N lines, both directions, masked** (it stays open across a redraw once you open it), and,
for a drifted device, what to do. It is drawn
there once; the other checks follow under **Checks**. Where it departs, **Restore intent…** under
it opens its preview in place of the tab: it makes the device exactly its intent, removing the
lines only the device holds, once you confirm ([Restore a device to its intent](restore-intent)).
Beside it, **Keep device…** does the opposite: it makes the device's intent what it runs, from
its saved config, in one commit once you confirm, sending nothing to the device ([Keep a device
as it runs](keep-device)).

What the tool knows about the device, each fact with where it came from: its last saved config,
its committed intent, the monitoring profile it inherits, when it was last measured (its intent
state, "intent changed since measured" when its intent, the profile or the template library has
moved since, "changed since measured" when the drift check read the device after it and found it
differs from its saved config, "at intent when last read" when nothing has read it for 2.5
times the drift check's schedule, and whether it answers are the tiles above), and its checks: **Since last
capture** (the drift check's), **Intent** (whether its saved config matches its intent now), **Reboot-safe** (whether the hourly
startup check found its startup config carrying its credential, or, when a Persist or save read
startup back after that check's run, what that read-back found, naming both and their times), **Credential** (where its login
comes from: a login of its own, a list's, a profile's such as "the default profile", or its own
row in a local inventory; how long since Mercury last rotated it, or "never rotated by Mercury", and when its profile's rotation policy
next makes it due; see [on a schedule](rotate#scheduled)) and **Alerts**. For a network that
takes Default's monitoring profile, the profile line does not yet name Default's (a known
gap, registered to be built).

**Since last capture** is the network's last drift run's word on the device, the device
against its saved config, named for what it compares (a saved config is the record of its last capture):
unchanged at the last run, skipped, or changed, with how many lines it differs from its saved config
by. It never says whether the device is right: that is **Intent**. When its last capture took
in a change made outside Mercury that departs from intent by a line no rule explains, the row
says so and is a warning, never a pass: "unchanged at the last run, but its last capture
(`<commit>`) took in a change made outside Mercury that differs from intent (1 line in intent
not on the device, 1 line on the device not in intent): changed out-of-band, by console per SYS-5-CONFIG_I; it is not at its intent (see Intent)" (how it was
changed is the device's own log line, kept with the capture; see
[Drift](drift#out-of-band)). A drift record that cannot be read says **unreadable** with the
reason: whether the device is at its saved config is then not known, which is neither unchanged nor
"no drift run recorded". A changed row opens, in place, onto three parts, read when you open it
(nothing is read from the device):

- **The lines**: the difference the drift run kept, its saved config (`-`) against what it ran (`+`),
  every line masked as every other screen masks configuration (a value in a secret's position
  reads `<redacted:…>`; how many lines carry one is said). The run that kept them is named, and
  when the last run counted a different number of lines the part says the device may have moved
  since: the drift queue keeps the first run's difference while its item waits. Once the item
  is withdrawn, closed or expired (48 hours), the lines are not kept, and the part says why.
- **What its log says**: the device's own lines since its saved config was recorded (at most 30 days
  back, newest first, 50 at most) in which it was configured (`%SYS-5-CONFIG_I`,
  `%SYS-5-CONFIG_P`, a logged command) or restarted (`%SYS-5-RESTART`, `%SYS-5-RELOAD`), each
  at the time Mercury received it, the device's own time on hover (a clock IOS marks as not set
  is said, and so is how far that time is from the receipt, past a minute). They are what Mercury's logs reader keeps (each device's configuration lines for 30
  days), never asked of Loki when the row opens; while the reader is still reading back the part
  says from when it holds them. Loki not answering is "Couldn't load", never "no lines"; the
  Logs tab has every line.
- **What to do**: keep it (**Save running config**, its saved config becomes what it runs), put intent back
  (**Plan a deploy…**) or remove lines (**Remove lines…**), each opening the device
  page's own card as its buttons and More menu do. A deploy is planned against the saved config, and a
  drifted device has moved since it, so capture first: a deploy planned before is refused at
  apply with nothing sent ([Deploy a change](deploy), [Save running config and Save all configs](capture),
  [Remove lines](removal)).

**Intent** names the lines on the device that intent lacks and the lines in intent the device
lacks, masked. Where a rule explains some of them, the row says so after its lines, each class
with its count ("By rule: 2 lines: VLANs a VTP server switch keeps in vlan.dat, never in its
configuration; 1 line: not explained by a rule"). Where no rule explains any of them, the row
says **No rule explains this difference**, so a departure nothing accounts for is never read as
one a rule does. The rules: VLAN lines intent has on a switch
whose VTP mode is server or client (such a switch keeps its VLANs in its VLAN database and never
prints them, so its saved config cannot hold them; the mode is read from the saved config's capture header
or its `vtp mode` line, and when neither says, the VLAN lines stay unexplained); a section
holding the same lines in another order (in an access list or route map that order is a real
change); a line Mercury does not model, said with where it is carried: verbatim in intent's
not-modelled list, or only in the device's saved config (a line on the device that intent does not
carry at all, kept by adding it to intent's not-modelled list or removed in a Remove lines plan); and
the device's own self-signed certificate. A class explains a difference and never clears it: the row stays a
departure until the saved config matches intent. Whether a VTP switch has a VLAN is read with
`show vlan id <N>` in [Show commands](show-commands).

## Configuration {#intent}

The **Configuration** tab (its address still `?tab=intent`) holds the device's intent, its
interfaces and its secret references.

The device's intent as committed (a file edited on the host but never committed is never
drawn), its last intent commit, and what the monitoring profile adds. **Edit** opens the
editor in place of the document: checked as you type, what your edit changes and what a deploy
would send, the lines the template does not model with a tick to acknowledge each, and the
commit with your reason. **Jump to** and **Find** above the text reach an interface or a
section of a long document without scrolling. Nothing is sent to the device until you plan a deploy. A device whose
intent is only onboarding's bootstrap has no Edit: seed it first. See
[Edit a device's intent](edit-intent).

**Sections and YAML.** The document is drawn by section: a list of its sections on the left,
each with how many entries it holds ("none", greyed and listed after the rest, when it is
empty), and the chosen one on the right. The document's top-level values (its hostname, platform and the rest) are the first
section, **Device**. A section that is a list of entries, such as Interfaces or Users, is a
table, a row per entry, its name first, scrolling sideways when wide; a section of settings, such as Routing, is a row per setting, named by
its path (`ospf.process_id`); a list of values, such as NTP servers, a row each. A value that
holds more than one thing says what it holds ("2 items"). **YAML**, beside **Sections**, draws
the document itself. A section and the YAML view each have their own address, so a link opens
them. Both are drawn from the same masked document. For a person who may commit intent, each
plain value in **Sections** is a field: an edit goes in the **changes tray** at the foot of
the tab, and **Preview and deploy** draws the plan that changes intent and deploys it (its
"How does this work?" opens the plans page's part on the tray). **Edit** edits the whole
document as YAML.

**Where each value comes from.** When the network has committed shared settings the device
takes (the network's, and each site's, role's and tag's its inventory gives it, merged in
that order with the device's own last, which wins), the tab names those shared settings, each
with the commit that last changed its file, and a table of every value they supply (**From**
"tag blind-lab") and each of the device's own values that overrides one ("this device
(overrides network: …)"). Every other value is the device's own, in the document below; Edit
writes there, never in shared settings. What a template renders and a deploy sends is the
shared settings merged with the device's own. Two shared settings of one rank that set one
value differently cannot be merged: the tab says so, naming the value, and nothing renders for
the device until one of them changes. With none, the tab is as it was. The **Secret
references** card lists a reference shared settings supply beside the device's own, and
**Set value…** sets it for this device.

A document laid out by hand cannot be patched, so the tab says "This document is
hand-formatted" above it and offers **Normalise the formatting…**: the editor opens on
Mercury's own formatting of it, nothing written, and its check proves the change is formatting
only (the parsed document equal, the render byte-identical, the device diff empty, the masked
lines identical by keyed hash, the new text round-tripping) before **Commit the formatting
only** is offered. Any line that differs stops the commit and is listed, masked. See
[Normalise the formatting](edit-intent#normalise).

**Interfaces**, under the document, lists each interface the committed intent holds: its
description, its state as intent declares it, its mode and access VLAN, and its IPv4 and IPv6
addresses, with a count of those shut and the access ports first (a device of more than 12
interfaces opens the list on a press). Each row offers **Edit description…**, **Shut** or **No
shut** (both where intent declares neither, each saying what it sets), and, on an access port,
**Access VLAN…**, with no AI: each draws a plan under its row,
an intent change computed from the intent committed now and then its deploy, approved by its
hash with your reason like every plan. See
[An interface's common changes](plans#interface-actions).

**Change it in words** (marked **AI**), above the document, drafts a change from a sentence
("shut G4", "describe the host port as desk 4", "add VLAN 40 named LAB") and shows it in the
editor's own preview: how your words were read, the changes, what a deploy would send, the
checks. When a name could mean several ports, it asks which first. Nothing is written until
you press **Commit this draft** (or **Commit and plan deploy**, which opens the deploy
preview next); **Discard draft** drops it. It changes this device only, and only the
interfaces, VLANs and networks your sentence names. See [Change it in words](intent-in-words).

**Secret references**, below the document, lists every secret reference the committed intent
names (an account's, the enable secret's or an SNMP community's reference, or one under
`secret_refs`: every one a deploy resolves), what each is for, and whether Mercury holds a
value for it: the device's own form, the device's value as it keeps it, typed and waiting for
its deploy, held for the network, or no value. It never shows a value. A deploy that needs a reference with no
value is refused before anything is sent. **Set value…** beside a reference opens a write-only
form: the value twice and why, in one line. It stores the value for this device only, records
who, when and why (never the value), and sends nothing to the device; the next deploy sends
it. The account Mercury signs in with is not set here: it changes by Rotate only. Nor is the
read-only account (`read-account:profile:<profile>`): its name and password are the profile's,
set on Credentials, one for every device ([the read-only account](credentials#read-account)).
See [Set a secret reference's value](set-secret-value).

## Activity: Changes {#history-tab}

The **Activity** tab holds two views, chosen at its top: **Changes**, this section (its
address `?tab=history`), and **Logs** (`?tab=logs`, below).

The tab opens with one sentence: the device's newest record, when and what (its newest of the
kind chosen, when one is). Under it, the History page's timeline filtered to this device, over
all time. It is the same reader
drawing the same rows, so the two can never disagree; the link at the top opens the History page
filtered to the device. The tab has no Device column, every row being this device's; a record
that is also another device's says so in its line (the other device by name, "with 8 other
devices", or "every device"). It shows the newest 50 records; **Load more**, under the last, reads
the next 50 older than it and draws them in place (busy, "Loading…", until they arrive), and the
device page's address takes the place it reached (`before=`), so Back and a shared link return
there, with **Back to the newest** above the records. **Jump to** a day and **Go** start the tab
at the end of that day (UTC; `on=`), keeping the kind chosen. Paging works as on the History
page: [Load more and Jump to](history#timeline).

From the first time a device's tab is opened, Mercury keeps the device's records in the
background, read again a couple of seconds after an operation records something and at least
every 5 minutes, for an hour after the tab was last opened, so the tab and **Load more** draw at
once; hover the newest line for when they were read. The first opening, and a page deeper than
the rows kept, read the stores when you ask. If the newest background read failed, a line above
the rows says so and why.

Above the records, one click chooses a kind: **All**, **Saved configs**, **Intent**, **Deploys and
restores**, **Measured, unchanged** or **Restarts**. The kind is chosen before the newest 50 are
cut, so the device's saved configs are all reachable under **Saved configs** even when a daily Save all configs has
written a newer "measured" row every day since. The choice is part of the page's address
(`?tab=history&kind=golden`), so it survives a reload and can be shared, and the link to the
History page carries it. A kind with no record for the device says so ("No record of the kind
chosen (Restarts) for edge1"), with **Every kind** beside it; a kind the tool does not know is not
applied and is said by name above the records.

It holds every record the tool keeps about the device:

| Kind | What it is |
|---|---|
| saved config | a saved config commit, naming its workflow (capture, save, deploy, restore) and who |
| measured | a save that read the device and found its saved config unchanged |
| intent | an intent commit, with who and which operation made it |
| receipt | a deploy, restore, removal or rollback, with its result |
| restart | a restart, planned or not, with the device's own reason |
| window | a planned-restart window declared for the device |
| rotation | a credential rotation, its persistence or a recovery, with the step it stopped at if it failed |
| persist | the device's own save, and whether its startup config read back carrying the running credential; a save never claims a rotation |
| retry | a retry authorised after a rollback, with the reason |
| privileged | a privileged command (Tier 2) run on it, with before and after |
| reload | a reload, with who, why, its window and each step's outcome |
| onboarding | an onboarding or adopt run, with its result |
| acknowledged | a Needs attention row acknowledged, with who and why |
| hostkey | an SSH host key kept, replaced or forgotten for it, or a planned window's new keys |
| reveal | a secret or configuration of it revealed, with who |
| show commands | a Show commands run that read it |
| heartbeat | its heartbeat alert rule re-measured |
| approval | a queued action approved or rejected |
| break-glass | an emergency access backup exported that holds this device (the row names how many devices it holds) |
| cut off | an operation whose process ended mid-run, found when the hold was cleared |
| self-healing | a decision, heal or action on it, with Open the card and Open the incident |
| diagnosis | a diagnosis that read it |
| fault drill | a fault drill declared or ended on it |
| AI read | a read an AI analysis or troubleshoot asked of it, with whom it signed in as: Mercury's account by default, or the read-only account under Settings › AI's hardened choice |

A record that could not be read is said above the timeline: the timeline lacks it, which is
not the same as nothing having happened. On a network with no repository yet, the tab says so
once instead ("No repository yet: the network's first commit makes it"), naming the device's
records the repository will hold: its saved config and intent histories and its measured saves.

Each entry is one line: when, its kind, its device or devices, what, any marks (corrected, acknowledged, crash file, record known
wrong, failed) and who. Open it for the full record underneath: the reason, each step and its
result, the correction or acknowledgement with who and why, and how the person was identified.
A failed rotation, save, onboarding run or deploy is drawn red.

A record known to be wrong is never rewritten. It is drawn as what is known, marked
**corrected** or **record known wrong**, with what it recorded and why underneath. For
example, saves recorded before 2026-10-03 carried a rotation's state, and are drawn as saves.

Every operation that can change a device declares which of these records it writes, and the
test suite fails when a new one declares none, so an operation's result is readable here later,
not only on its result card now.

A restart is found where the device's uptime counter fell (SNMP, read each minute), never by
subtracting its uptime from the clock: a slow device clock runs its uptime slow too, so that
subtraction places a restart hours from where it was. Each shows the device's own reason for
its last reload and the crash file it saved, if any, and whether it was planned: the tool's own
reload is, and so is a window the tool was told about beforehand. The device's own
**Reload…** declares its window itself; a restart made any other way (a power
cycle, a console reload, a rebuild) is declared beforehand with **More › Declare a planned
restart…** ([Declare a planned restart](planned-restart)). Anything else is
unplanned, and is also on Needs
attention for seven days. When Mercury sent the device a change around an unplanned restart
(recorded from 15 minutes before it last answered to 15 minutes after it was back), both name
that change, how many lines it sent and when: near in time is not proof of the cause, and it is
the first thing to read. A device that is down is not read, so its readings around a restart
have a gap as long as the restart; the restart is found by comparing its newest reading with
the one read before the gap, however long it was gone. While a planned window lasts, the
header reads "Restarting as planned · by … · back by ~…" in place of "Not reachable"; under a
running operation, the operation and its step ("Reloading · by … · step 4 of 6 (wait) · back by
~…"), linked to its card; predicted out of reach by another device's reload, "Unreachable as
expected · edge1 reloading · back by ~…", linked to edge1's page; still down past that time,
red, "Not reachable · overdue after edge1's reload". The states are the Devices list's
([Under a planned operation](devices#planned)).

## Performance {#monitoring-tab}

The **Performance** tab (its address still `?tab=monitoring`). Opened by its address, the
device's page draws at once and the tab reads Grafana once the page has drawn ("Reading
<device>'s dashboard from Grafana…").

What the device is monitored by, and its dashboard. **Monitored by** opens with its answer:
that the device is configured for everything the network uses; or, when the network's
monitoring profile supplies something it lacks, **Apply monitoring profile…**, which opens the
preview of exactly what would be sent ([Apply a monitoring template](monitoring-templates));
or why the profile cannot be applied. Under it, each integration the network uses and what the
device's committed saved config holds for it (Coverage's own cells, in words): configured, missing,
excluded with why, not applicable. It is this device's row of the read Coverage draws: Mercury's
coverage reader reads each device's saved config at once after a commit and every 5 minutes,
and the line under the rows names when; until its first read of the device the card says
**Reading** with why, never that nothing monitors it. Below it, the panels of the device dashboard that select this
device, drawn here, with the same range controls as Monitoring's Dashboards. A panel that does not apply (telemetry on a switch that
streams none) is folded, with why. A panel folded by a rule about the device's model is
folded only once Grafana finds no series for its queries for this device in the last hour; if
one is found, the panel is drawn. Each hidden panel's line says one reason, its provenance (the
rule's measurement, a condition with this device's values) on hover. These checks, and whether
the dashboard's device variable lists the device, are asked of Grafana by {{product}} in the
background for every device, every 5 minutes and at once after a commit of its configuration or
intent, so the tab never waits on them; the line's hover says when they were checked, and
before the first check every panel is drawn, the tab saying the checks are not read yet. An empty panel says what it asked and that nothing matched ("No series matched
ifHCInOctets{device="edge1"} in the last 1 h."), with the dashboard's own explanation on hover;
one a known platform limit explains (vIOS reports no memory pool or platform CPU) leads with
that reason instead, the query on hover. A range longer than the live store keeps (90 days by
default) is read from the history store when one is set (Thanos, for example), and each panel's
foot line says so; with none set, such a range is refused, naming the setting. While the page
is visible each panel asks for its answer again every 30 seconds (a metric has nothing to
announce it): an unchanged answer draws nothing, and a changed one with the same series
updates the chart in place, its read time with it, so the chart never empties and an open
hover stays; only an answer with other series, or an error, draws the panel afresh.

For a device whose committed intent declares telemetry subscriptions, **The collector's side of
<device>'s streams** opens on a click (never on the tab's load). It shows the same reads the AI
makes for a lost stream:
- for each subscription, the collector's sessions from the device on Mercury's host, with bytes
  received and the time since the last receive;
- whether the stream has data in Prometheus now, by the lost-stream alert's own query ("2 series
  with a sample in the last 90 s", or none, which says the stream is lost);
- under them, the collector's own log: its newest lines in the last hour, from the journal of
  the service listening on each receiver. They are masked as typed words are, so a password,
  token or secret named anywhere in a line is hidden, not only in a configuration's shape.

If Prometheus can't be asked, or the collector's service can't be told, it says why.

## Activity: Logs {#logs-tab}

Activity's second view, **Logs** (`?tab=logs`).

The device's syslog for the last 24 hours, from Loki (its SNMP traps are read elsewhere: see
[Logs](logs)). Heartbeats are folded into a count; an
error that names the heartbeat is still listed. Identical lines next to each other (the same
mnemonic, severity and words; their times aside), or lines alike but for the numbers in their
words, are one row, **×N** (or **×N alike (numbers differ)**) with the first and last
times, opening to each line with its received and device times; the mnemonic and the device
time are never broken inside. When a line's device time is a minute or more from when Mercury
received it, how far is said beside it ("(34.3 h behind, read as UTC)"), measured on that
line: IOS names no year, so the year nearest the receipt is taken; a line naming no zone is
read as UTC, IOS's default, and says so; one in another zone is not converted.

The tab never waits on Loki: Mercury's logs reader reads Loki every 5 seconds, every device in
one ask, only what arrived since its last line, and keeps each device's last 24 hours (at most
200 lines). The tab draws what it keeps, says when it was read, and redraws itself when a line
arrives. Just after Mercury starts the reader is still reading back: the tab says from when it
holds lines and fills itself as it reads further back. A refresh that failed keeps the lines
last read and says so.

Which of Loki's jobs holds the syslog is read from Loki, never set: every job whose lines carry
a device's syslog form (its own name, its time and a mnemonic) in the last 24 hours, asked at
most once an hour. When no job holds one, the tab says so in place of the lines.

## Inventory {#netbox-tab}

The **Inventory** tab (its address still `?tab=netbox`): the device as NetBox records it.

The device's NetBox record, and who owns it: {{product}} created it, {{product}} adopted it, or a
person's. {{product}}'s recorded writes to it are listed, and **Open in NetBox** opens the
record there. A device NetBox does not hold says so.

The record is {{product}}'s NetBox reader's read, not a question asked while the tab waits: it
reads each device's record at once after a NetBox write, an import or a deploy and every 5
minutes, and the line under the record names when. Until its first read the tab says
**Reading** with why, never that NetBox holds nothing; if its newest read failed, the tab keeps
the last good record and says why.

Below the record, whether NetBox holds what the device's committed saved config describes, as the
reader last compared them (with when): "NetBox holds less than edge1's committed
configuration: 1 interface, 2 addresses, 1 cable to add", with **What NetBox lacks** listing
each one. A prefix NetBox lacks is the network's, so it is counted on the first device by name
whose saved config holds it, and said there only. Otherwise it says NetBox holds them, or why it is not known (NetBox not configured,
the network not in NetBox). The same comparison is a [Needs attention](needs-attention) row.

**Import into NetBox…** previews the import of this device alone. It is the NetBox page's own
import, scoped to the device, against the real NetBox and writing nothing. Its card draws
below the record. From your press until it draws, the button says **Starting the dry run…**.
The card lists every object it would create or change, including each cable from LLDP between
this device and another managed device, and each LLDP neighbour it does not make a cable to,
with why. Confirm with **Import**: the plan is recomputed for this device and compared with
the one you saw, and only then written ([how](netbox-import#one-device)). Removing stays on
the NetBox page.

When a retired record (Decommissioning) still holds the device's management address, the
import's card says so, naming the record, and offers **Free <address> from <record>…**. Its
own preview lists each address on that record: deleted if {{product}} created it, otherwise
unassigned and kept in NetBox, with the record's primary addresses cleared. Confirm with
**Free <address>** (busy as **Freeing…**). The card then offers **Preview the import of
<device> again…** ([how](netbox-import#free-address)).

**Set status…** sets the record's NetBox status: choose one of NetBox's statuses (Active,
Offline, Planned, Staged, Failed, Inventory, Decommissioning) and press it. Its own preview
shows the status now and the status set, writing nothing. Confirm with **Set status** (busy as
**Setting…**): the record is read again, refused if its status changed, written, and read back
([how](netbox-import#set-status)). The assistant can propose the same change as a plan, which
you approve.

**Set management…** sets whether {{product}} may change the device: **Managed**, or **Observe
only**, which it reads and never changes. Its preview says what follows and writes nothing;
confirm with **Set management** (busy as **Setting…**)
([how](netbox-import#set-management)). It is offered on a network read from NetBox.

## Neighbours {#neighbours}

Opened by the Overview's **Neighbours** tile (`?tab=neighbours`), under the Overview tab.

The routing adjacencies the network's committed intent implies for this device, against what
Prometheus last read from its routing tables (OSPF, OSPFv3, BGP): up, down with its state,
unexpected, or not measured. RIP and RIPng keep no neighbour table, so their rows come from
what the device hears, as the RIP reader last read it (every 5 minutes, two show commands on
each device whose intent runs RIP): up when this device hears the neighbour, not heard (and
whether the neighbour still hears this device), a speaker intent does not explain as
unexpected, and not measured when the reader could not read the device or its last read is
older than its promise. While an operation holds the device (a deploy, say), the reader does
not ask it: the rows keep the last read, with its time, while that is within the promise, and
otherwise say the device was not asked while it was held. Opening the tab opens no session to
the device.

For RIP and RIPng the **State** column says only the state ("up"); hover it for the rest:
RIPng's link-local next hop and the interface it is heard on, and RIP's last update before
the read with the timeout it is judged against. That timeout is the device's own RIP invalid
timer where the RIP reader read it from `show ip protocols`, else IOS's default of 180 s, and
the hover names which. A RIP neighbour whose last update is past half that timeout (more than
90 s of the default) reads **up · last heard <age> before the read** in the warning colour,
so a neighbour going quiet shows without hovering.

The tab never waits on Prometheus: Mercury's adjacencies reader reads the whole fleet's routing
tables every 60 seconds (four asks, whatever the fleet's size) and keeps each device's view;
the tab draws what it keeps, says when it was read, and redraws itself when the reader reads
again. Before its first read the tab says it is reading and fills itself when it has. A
refresh that failed keeps the view last read and says so, with when that was.

**Reported** is when the device's routing table was read. A protocol counts as measured when
any of its scrapes in the last 5 minutes answered, so one failed scrape does not blank it; but
when the newest value is older than a scrape and its timeout (90 seconds), the scrapes since
have failed, and the protocol says **As of HH:MM** above its table, each row "as of" its
time: the last good report, never shown as what the device holds now. Needs attention says
the same on a link it judged from such a report.

## Ask the device {#ask-the-device}

**The command bar** at the foot of every view ("<device> ›", a command, **Run**) asks the
device without leaving the page: Run starts the read as the card below does, and the card,
reading, takes the view's place. A command that needs a reason, or that the policy refuses,
answers in the card, with its reason field or the refusal. **Saved sets and recent reads**,
beside Run, opens the card without running anything (its address `?tab=ask`, under the
Overview tab).

Ask the device a Tier 1 command and read its answer here: a `show`, a bounded `ping` or
`traceroute`, `dir` or `more` of its own storage, `verify /md5`, a `send log` line, or a
terminal setting ([the command policy](show-commands#tiers)). Type a command, or pick one of
the common reads or a saved set. The command is checked as you type: a command outside Tier 1
(`reload`, `copy`, `clear counters`, `| redirect`, anything no tier holds) says beside the box
which tier it is in and where to go instead, and **Run** stays off; a `send log` at level 0 to
3 brings a reason field under the box, and **Run** stays off until the reason has three words
(the reason is recorded with the read and shown beside its answer); a command known to be heavy (`show tech-support`, `show logging`
unfiltered) says what it costs. **Run** reads the device now, busy on itself until the answer
arrives, which appears in place: masked as a saved config is, with how long it took, and who and
when on hover. An answer longer than the network's cap is kept to the cap and says it was cut.
A discovery device (one Mercury has no driver for and only reads) is asked only what its own
discovery capture list holds, each command whole, never Tier 1's reads ([how a read is
checked](show-commands#the-steps)).

A read takes no hold on the device, since it changes nothing: a device another operation holds
(a deploy, a fix that is running) is read on its own session beside it, so you can check a
running fix, and a read never refuses another operation.

**Recent reads** lists the device's latest runs, yours and others' (and the agent's, for the
person it acted for), each with its outcome; **Open** draws one again. A read an operation or
a heal made as part of its own run is not listed here: it is in that operation's record
([How Show commands works](show-commands#an-operations-reads)).
**Compare with the last answer** shows the lines that changed since the device last answered the same command.

Nothing here changes the device: there is no configuration mode and no free-form session. Every
read is recorded. How it works: [Show commands](show-commands).
