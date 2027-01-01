# A plan of operations, approved once

![A plan of operations, approved once: the toolbar assistant may propose one of Mercury's plans with its parameters, which Mercury holds to the plan's schema; the preview shows every step previewed by its own operation, and one hash for the whole plan; you approve it with a reason; Mercury previews it again and refuses a moved hash, then runs each step in order through its own apply, verify and record; the first step that does not pass stops the plan, the steps after it do not run, and nothing is retried; the plan's outcome is recorded beside each step's own.](diagrams/plans.svg)

## Where it is

Ask the toolbar's **Assistant** for something one of Mercury's plans does, giving every value it
needs ("reserve 192.0.2.50 for printer-3, MAC 00:11:22:33:44:55, in subnet 20"), or to make a
change. When its answer names a plan, it says **Proposed for your approval** with the plan's
title, and the plan's card opens in place at once: each step previewed by its own operation,
and the plan's one hash. A change to a device's intent is drawn under its step as a diff: each
path, then the lines it removes (red, `-`) and adds (green, `+`) and how many stay, a single
value as its old and new. A plan the assistant names is only proposed. Mercury holds it to the
plan's own schema first (a plan it has, exactly its parameters, each of its shape); anything
else is refused, and nothing is drawn.

## The plans

- **Make a change: the steps named, in order**: the toolbar assistant's plan for a change you
  ask it to make, 1 to 10 steps, each one of these operations with exactly its own parameters:
  a change to a device's intent (any field intent models, held to its schema and to what is
  committed), a deploy of a device's intent (the deploy's own plan, merge-only), an interface's
  description, a DHCP reservation, or Add device's Create by ZTP; each as the plan below that
  holds it describes. A step that is none of these (a catalog operation is an incident's fix,
  never a change's), or a parameter its operation does not take, refuses the plan before
  anything is previewed: no command text reaches a device. A deploy after an intent change of
  the same device is computed from the intent that change would commit; a deploy after an
  interface's description (or Add device's Create) of the same device is refused, naming an
  intent change as the way, since that step's intent is not handed on. A deploy where whether
  it cuts Mercury's path to a device is not known is refused, as in an incident's fix: deploy
  it by hand with Deploy…, which says so.
- **Reserve an address for a client in the network's DHCP**: one step, the DHCP reservation, as
  DHCP › Reservations makes it: its own preview (its checks, what it does not do), then, approved,
  written, Kea reloaded, read back from Kea and recorded in the Kea owner's repository. A network
  that uses another network's Kea is refused, naming both.
- **Describe a link at both ends in intent**: two steps, an interface's description set in each
  of two devices' committed intent, each as the Configuration tab's edit makes it, on the version
  previewed, then read back. It deploys nothing: each device changes when its intent is deployed.

- **Add a device by ZTP**: one step, Add device's Create, as Devices › Add device makes it for a
  device by ZTP: its own plan (the hostname, platform, role, MAC, the address Mercury reserves
  and the domain), refused while Add device refuses it, naming why. A device behind a DHCP
  relay takes one more parameter, the relay's own address on the device's subnet: it is the
  device's bootstrap gateway and its DHCP option 3, held to Add device's own relay check (a
  subnet that is not relayed, or another address than the relay's, is refused, naming both).
  Left out, the device is on Mercury's own ZTP segment, with no option 3. Approved, Create holds the name, rebuilds its plan and refuses one that moved, then
  mints the device's one-time credential, commits its identity and intent, and writes its DHCP
  reservation; the device is then pending, and the plan ends "created and pending: Verify is
  its own approval", never green. **Verify is not in the plan**: it reads the device once it
  has booted and fetched its bootstrap, so what it does is not known when the plan is
  approved; it is its own approval, on the device's page. The one-time credential is
  Mercury's: minted at Create, never in a plan, never shown to the assistant.

## An interface's common changes, with no AI {#interface-actions}

A device's **Configuration** tab lists each interface its committed intent holds, under **Interfaces**:
its description, its admin state as intent declares it, its mode and access VLAN, and its IPv4
and IPv6 addresses. Each row offers the common changes, and no AI is asked for any of them:

- The **Admin** column is one switch, **Up** and **Shut**: the side intent declares is pressed
  and does nothing; pressing the other side draws the plan at once. Shut sets shutdown in
  intent and clears no shutdown; Up sets no shutdown and clears shutdown. A port whose state is
  **not set** (intent declares neither: the platform's own default) has neither side pressed,
  offers both, and each says on hover what it sets.
- **Edit description…** opens a small form under the row, filled with the description intent
  holds; **Preview the plan** draws the plan.
- **Access VLAN…**, on an access port only, opens a form with its VLAN (1 to 4094).

Each builds the same plan the assistant's change builds: **Make a change**, two steps. Step 1
changes the device's intent, its changes computed by applying intent's own patch to the intent
committed now (the value it holds, and the value it becomes), held to intent's schema and to
what is committed by the step's own preview; step 2 deploys that intent (the deploy's own plan,
merge-only). The plan's card draws in place under the row: each step's preview, the plan's hash,
a reason and **Approve the plan**, as on every plan. Nothing changes until you approve it. While
a form or a plan is open under a row, a change to intent made elsewhere does not redraw the
card over it: the card says newer data is waiting. A change intent holds already, an interface
intent does not hold, a VLAN on a port that is not an access port, or a value longer than the
change takes (it is never cut) is refused in place, naming what was compared.

Ask the toolbar's **Assistant** for one of these ("change the description of edge1
GigabitEthernet3 to uplink", "shut Gi3 on edge1", "put Gi1/0 in VLAN 20"), naming a device of the
network (or with its page open) and one of its interfaces, and it answers **Mercury does this
without AI** with the same form, filled from your words: no model is asked, nothing is spent,
and nothing is recorded as a gap in the manual. Anything else goes to the model as before.

## A section's values edited, through the changes tray {#intent-changes}

On a device's **Configuration** tab, **Sections** draws each plain value of the chosen section
(a piece of text, a whole number, yes or no) as a field holding what committed intent holds,
for a person who may commit intent. Typing in a field is a change; it goes in the **changes
tray** at the foot of the tab, which says how many changes it holds and their paths
(`interfaces.GigabitEthernet2.description`). The tray keeps its changes while you choose
another section, for as long as the browser tab is open and intent has not changed since;
setting a field back to what intent holds removes its change, and **Discard** removes them all.
A field you changed is marked, and says on hover what it was.

**Preview and deploy** draws the same plan an interface change draws, under the tray: step 1
changes the device's intent, holding every change in the tray, each one compare-and-set (the
value the field was drawn with, and the value it becomes); step 2 deploys that intent. Its
card has each step's preview, the plan's hash, a reason and **Approve the plan**. Nothing
changes until you approve it. If intent moved since the fields were drawn, the preview refuses,
naming the path whose value is no longer the one drawn. A value keeps its kind: a whole number
must be typed as one, and yes or no is chosen, never typed.

Not every value is a field: a value holding a secret (drawn masked), a value holding several
things ("2 items"), an entry's name, the device's hostname and platform, a path intent's schema
does not know, and a list of values such as NTP servers are drawn as they are. **Edit**, above
the sections, edits the whole document as YAML, as before. One plan holds at most 32 changes.

## What a refused command needs, configured for it {#prerequisites}

Some commands need a configuration the device may lack. A **configuration archive** is one:
the device rolls a change back on its own timer if Mercury's session is lost, and a timed
replace and a self-healing port bounce rely on that. When a command is refused because the
device has no archive, the refusal says so and offers **Configure it…** and **Cancel**:

- **Configure it…** reads `show file systems` on the device (one read; nothing is written or
  sent) and draws the plan in place: step 1 adds `archive` with `path <file system>mercury-arch`
  to the device's intent, on the device's default file system, as the lab's devices that keep
  one name it; step 2 deploys it, merge-only. If intent holds the archive already and only the
  device lacks it, the plan is the deploy alone. Approve the plan once, with a reason, and both
  run; nothing is sent before.
- **Cancel** closes the offer. Nothing is written, and the command stays refused.

The deploy is the device's intent, merge-only, so it sends everything intent holds that the
device lacks, not only the archive. When it sends more, the offer says so above the plan
("Its deploy also sends what intent holds and the device lacks (<device>: <each block>)"), and
every line is in the plan's preview: approve knowing what it sends.

Once the archive is on the device, the refused command can run: self-healing decides again the
next time the port flaps. An offer Mercury cannot make (no default file system in the answer,
a read that fails, no committed intent) is said in place, naming what was compared.

The same offer covers many devices at once from Monitoring › Profile's **Recommended
configurations** ([Monitoring](monitoring#recommended)): **Add to the <count> missing it…** builds one
plan from each device's own offer, read concurrently, so each device gets its own intent change
on its own file system, then its deploy. A plan holds ten steps, so it configures five devices
at most; the rest are named and offered again once it has run, and a device that cannot be
offered is named and left out. Steps run in order and the first that fails stops the rest; each
deploy rolls back its own device on failure, and what ran before stays. The plan runs as the
diagram at the top of this page draws.

## Intent changes and their deploys, in an incident's fix

An incident's fix is a plan too, approved on the incident's page. Besides Mercury's catalog
operations, its steps may be these two, each held to the incident's own device, to Mercury
being allowed to change that device, and to planned work, holds and windows on it (a step on
another device, or under one of those, is refused, naming it):

- **Change a device's intent**: any field intent models, given as changes, each a field's
  path (`interfaces.GigabitEthernet2.shutdown`), the value intent holds there now and the
  value it becomes. Each value now must be what is committed, and the changed document must
  pass the Configuration tab's whole check, or the step is refused, naming the field and both values.
  The preview draws the change to the intent document and to its render, masked. Approved, it
  is committed as the Configuration tab commits an edit, as you, with your reason, on the version
  previewed, and read back from its commit. It sends nothing to the device by itself. What it
  takes out of intent stays on the device after a merge-only deploy, and the step names each
  such line.
- **Deploy a device's intent**: the device's deploy, planned as **Deploy…** plans it. After an
  intent change in the same plan, it is planned from the changed intent, so the program you
  approve is the one that change will send: its hash binds that exact program and the captured
  config it was compared with, and the preview draws the program, masked. When the step runs,
  after the intent is committed, the program is planned again from what is committed; if it is
  not the one you approved (another commit landed, or the device's capture moved), the step
  stops, naming what moved and both hashes, and nothing is sent. Then it deploys exactly as
  Deploy… does: merge-only, held, verified, rolled back on failure, with its receipt. A line
  comes off the device only when the step names that line's removal (Remove lines), and only where
  the removal's shape is measured; your reason at Approve is recorded as the reason for each
  line that needs one. A deploy that sends nothing, or would cut Mercury's path to a device,
  is refused.

The incident's page draws a fix holding these steps as it draws any other: each step checked
before it is drawn, in words, and everything its hash binds. A step that already ran in this
incident and failed is refused, naming that attempt, unless what it is compared by differs (an
intent change's changes; a deploy's removals and its program), which the step then names.
**Not built yet:** nothing proposes these steps yet (the AI's fix names catalog operations
only), so no screen offers them today.

## Saved plans: self-heal scripts and reusable actions

A command plan that ran and passed its own verify can be saved, its parameters left open:

- **As a self-heal script**, for one network: the plan, the problem it matches (only the
  classified problem's fields: its condition, cause, port role and whether the cause has
  cleared; never an alert's name or a raw line), and where each parameter comes from in that
  problem (the device from the problem's device, an interface from its object). It starts in
  **Dry run**: when an incident's problem matches, Mercury fills the parameters, previews the
  plan without asking the device, and records what it would have run on the script's own
  record. A person with self-healing rights promotes it; from then on, when it matches, it
  runs through the same runner, on that person's standing approval while they still hold
  self-healing rights (a promoter whose right was revoked authorises nothing, and the run
  is refused naming them), before the AI is asked,
  and an incident it heals says "Healed by saved script <name>: no AI used".
- **As a reusable action**, for every network: a named entry ("Bounce interface") that the
  catalog lists beside the plans Mercury ships, so it can be a step of a fix and the AI may
  propose it. Only an admin saves one.

**Who approves what.** Running a plan: any verified person. Saving or promoting a self-heal
script: a person with self-healing rights. Saving a reusable action, or adding a line's shape
to Mercury's rule for raw lines: an admin. Until the installation names who holds a right,
every verified person holds it. The AI may propose each of these and approves none.
**Where.** On an incident's page, at the foot of **Fixing it**, once a command plan has run
there and passed its own verify: **Save as a self-heal script** (tick the problem's fields it
matches on; the condition is always kept; how many open incidents it would match now is said;
each parameter is shown as it will be filled, a choice through a map you can read, and a
problem value the map does not name is refused by name when it fires) and **Save as a reusable
action** (its name and what it does). Below them, each saved script this incident's problem
matches, with **Promote <name>**, and the network's line shapes waiting on an admin, each with who
proposed it, why, and what its first run measured, with **Approve the shape**. A right you do
not hold is said beside its button, which is drawn disabled.

**Saving is the approval** (the operator, 2026-11-15). Once a fix verified, the incident's card
asks "Save this fix so Mercury handles it automatically?". **Save** saves it as a self-heal
script in **Automatic**, with the problem's name and its match ticked, promoted by you: it runs
when its match holds while the network's self-healing is on. If a new problem opened on the
fix's device or on a device cabled to it, from its start until ten minutes after it, and is still
open, the fix is not saved as Automatic: the card names that problem, and saves the fix as a Dry
run until it closes. An Automatic fix asks the same of its own last run before it runs again, and
waits for a person's **Run…** while such a problem is open. Before you press Save, the card
names how many other open incidents Save runs it on and their devices ("Save runs it now on 2
other open incidents, on edge1 and edge2"; "once self-healing is on" while it is not in Auto), read
from the same selection the retry below makes. **Customize…** holds the same form
with **Dry run** as a choice; untick a field of the match, or tick Dry run, and that line is
redrawn at once for what Save will then send. A fix is a **port fix** when its plan acts on an
interface (it takes an interface parameter), whatever problem it matches. Save makes
Automatic only a port fix for access ports, or a fix that acts on no port. Any other port fix
may be Automatic too, but only by a person accepting its risk (the operator's ruling of
2026-11-29, replacing 2026-11-28's access-only rule: "Any port fix is eligible for automated
code (not just access) as long as its human approved first. That is risk assumed by a person.
It should never be implemented automatically without human approval."): a port fix whose
match names trunk or routed ports, leaves the port role unticked or has none to tick (any
port, an uplink's too; a stuck, flapping, shut or down port, or a neighbour's problem, names
no role), or names a role Mercury does not recognise, is saved **Manual only**, and the line
says so before you press ("Saved Manual only: a fix for trunk ports is made automatic only by
a person accepting its risk, with Promote… once it is saved"). Its **Promote…** (and Make
this fix automatic?, and a fix page's Set Automatic…) states the risk, that it would run by
itself on those ports, uplinks among them, with the problem's own reason, and its press
accepts it: bound to that statement, that fix and its version, kept on the fix with who and
when, and refused if it accepted none, or another fix's or version's. A port fix stored
Automatic with no person's accepted risk (one the 2026-11-28 rule converted, or one a Save
made Automatic before 2026-11-29) reads Manual only, the change recorded once on the fix as
Mercury's under the ruling that converted it, and its run, if one is ever started, is
refused, naming why; Set Automatic… makes it Automatic again, stating the risk. Nothing in
Mercury makes a fix Automatic by itself: a fix stored Automatic with no person recorded as
promoting it reads Manual only the same way and runs nothing, and a press by Mercury's own
name is refused at the press. **Not now** puts the offer off for this incident, saving nothing,
and the card then says so in one line with **Save this fix…**, which shows the offer again.
Save saves what the card drew: if another fix verified on the incident, its problem's match
moved, or the other open incidents its line names changed, between the card being drawn and
your press, nothing is saved and nothing is started, and the card says what moved, both sides
named, to read again. **Promote** (and a fix page's **Set Automatic…**) says the same before
you press it, "Promote runs it now on 2 open incidents, on edge1 and edge2" (this incident among
them when it matches), and runs only on those; if they changed since it was drawn, nothing is promoted. Every saved fix is listed on
[Fixes](fixes).

**When a script fires.** After each self-healing decision that Mercury's own code cannot fix
(a can't-fix), and again before the AI starts by itself on an incident, every saved script of
the network whose match the incident's problem holds fires once for that incident, under
self-healing's mode: while self-healing is off, nothing; in Dry run, it records what it would
run; in Auto, an Automatic script runs, as a job of its own under **In progress** by
"Self-healing, saved script <fix> (approved by <person> at save)", and one in Dry run records.
Once one Automatic script has sent anything, the rest only record: one incident, one change. A
Manual only fix is never fired, only offered. A person's press (Start AI troubleshooting, Ask
the AI again, Modify…) fires none. A script never calls the AI. While it runs, its incident is
**Mercury working** with the run's step, and its verified run closes the incident Fixed
([Self-healing](heal#detect), step 8).

**What is already open when a fix is saved.** Saving a fix, or setting one Automatic, tries
again once each open incident that fix matches and that Mercury could not fix: standing on a
can't-fix, on a hold that no longer holds, or on a heal that did not heal. Each is sent back
for a fresh decision, every guard judged again on a fresh read, and the decision fires its
matching scripts, so in Auto the saved fix runs on it with no AI and no press. Switching
self-healing on does the same for every open incident, and every 24 hours while one stays
open. Each such retry is keyed by what started it (the save's own time, the switch-on's, the
day), recorded on the incident, and never made twice; nothing is retried while self-healing is
not in Auto. On the incident's own page, a matching fix is also offered to a person as **Fix
with saved script: <fix>** ([An incident's page](incident#bluf)).

**On a device's page.** A reusable action whose parameters one interface fills (a device and
an interface, as Bounce interface takes) is offered on the device's **Overview**, under
**Saved actions on an interface**: choose the interface, press **Preview <action>…** to read
what it sends and checks, asking nothing of the device, then **Run <title>**, bound to that
preview. It runs as a job, the device held, through the same runner as every command plan,
and its record is on History. Any verified person may run one.

**Not built yet:** the screen that sets who holds each right. Every saved fix, with its record,
is on [Fixes](fixes), and above them the network's [command shapes waiting on an
admin](fixes#shapes), with a link to each other network that has some.

## Approve the plan

**Approve the plan on <network>: <title>** takes a reason of at least three words, recorded with
the plan and each step. You approve the whole plan once, by its hash, which names the network
it acts on: a plan previewed on one network is refused on another. Everything that hash binds is
drawn before you press: open **What its hash binds**, under the plan's hash line, for the
network, the plan, each of its parameters, each step's operation and parameters, what each
step's preview found (a reservation's subnet, from Kea) and each step's own hash. Who can approve it: a
verified person, as for any confirm. While it runs the card says which step it is on; a step
that broke while it ran is said as failed, whether it landed unknown, never as not run.

## The steps

1. `approve`: the plan is previewed again, every step by its own operation, and its hash compared
   with the one you approved. A plan that moved (a step's own preview changed, or refuses now) is
   refused, naming both hashes; nothing runs.
2. `step`: each step in order, `step-1`, `step-2` and so on. Each one's own preview is read
   again, and must be the one approved; then its own apply, which checks its own hash again, its
   own verify and its own record. **The first step that does not pass stops the plan**: the card
   says which and why, and the steps after it say they did not run. Nothing is retried: another
   try is another approval.
3. `record`: the plan's outcome, beside each step's own record, on History. An intent change's
   commit and a deploy's receipt each name the plan's run and, for a plan the AI proposed, who
   asked for it; the accountable person stays the one who approved.

## What it ends with

The card in the assistant's panel draws the outcome first, then each step and what it did. A plan
stopped part-way leaves the steps before it done (each is its own operation's change, put right
as that operation's own is), and names the step that stopped it.

**What it never does.** No plan takes a secret, and the assistant never types one. The
assistant's plans send nothing to a device: each step is an operation that writes Mercury's own
records (Kea's reservations, committed intent). Only an incident's fix sends to a device, and
only through Mercury's own operations: a catalog operation, or a deploy of intent as Deploy…
sends it. The AI acts under its own identity, with an engineer's role: it may propose a plan
and draft an intent change, and it never changes a setting, a user or role, a credential or a
notification, and never approves anything. A plan the AI proposes holding a step a person
would take through one of those is refused before it is drawn, naming why. Add a device by ZTP's Create also commits the device's
identity and mints its one-time credential, which Mercury stores and never shows; it has no
rollback: **Abandon** on the device's page is its undo.
