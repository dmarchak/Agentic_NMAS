# How a fleet snapshot is earned

A fleet snapshot is a restore point for the whole network: a tag, `baseline/<time>`, on the one
commit at which every device's saved config was recorded and every device was at its committed
intent. It is a claim about the network, so the tool takes one only when it has measured
that the claim is true, and records why when it has not.

![How a fleet snapshot is earned: every device in the inventory is read, each capture is compared with its committed intent, and only when every device was read and every one matches is the commit tagged baseline/<time>; otherwise the commit records the denial and its reason.](diagrams/baselines.svg)

## What the tag claims {#claim}

A fleet snapshot says: at this commit, the saved configs are the network, and the network is what intent
says it should be. Two conditions make that true, and both must hold:

- **Coverage.** Every device in the inventory was read in this save. A device skipped,
  unreadable or refused leaves the claim unproven, and unproven is a denial: a fleet snapshot
  cannot speak for a device nobody measured.
- **At intent.** Each capture matches the device's committed intent: the render of its
  intent (with what it inherits from the network's monitoring profile) reproduces what the
  device runs. A device with no committed intent cannot match, because nothing says what it
  should be.

Comparing a capture with its saved config would prove nothing, because the capture becomes the
saved config. Intent is the comparison that survives.

## The decision is recorded on the commit {#decision}

Every save that asks for a fleet snapshot records its decision in the commit itself, so the answer
can be read again later in [History](history):

- `Intent-Match:` says whether each capture matched its committed intent (`yes (N of N)`, or
  `no:` naming each device that departs and by how many lines).
- `Baseline: earned`, or `Baseline: denied:` followed by each reason: the devices not
  captured, and each device that departs from intent with the lines that decide it.

The tag is the fact; the trailer is the decision. A denied save still commits its saved configs,
and says why it earned nothing.

## Which saves ask for a fleet snapshot {#which}

- **Save all configs** (the fleet capture) always asks. A capture of one device never does: it makes
  no claim about the network, so it records no decision. See [Save running config and Save all configs](capture).
- **A self-healing repair never asks.** It repairs the devices it names and says nothing
  about the network: its commit records what was read (`Intent-Match:`, and
  `Devices-Measured:` when no saved config changed) and carries no `Baseline:` line, neither earned
  nor denied for the devices outside it, and its record says so, naming the devices in the
  commit and the inventory's size ("1 of 13 inventory devices"). One thing it still records:
  a repair whose program cut Mercury's path to a device writes that denial, as any deploy
  does. A safety record is never left out.
- **A deploy batch** asks, a deploy to one device included. Every targeted device must
  succeed; a device with nothing to send is still read back, because "nothing to send" was
  decided against a stored capture, not the device now. A device the deploy did not target
  is judged by its record instead: its
  newest measurement recorded it at its committed intent with nothing it was judged against
  changed since, and the last drift check read it without finding it departing from its
  saved config (or its capture is newer than that check). When every device outside the batch
  stands so, the deploy earns the fleet snapshot, and its commit names how each was judged
  (`Judged-Outside:`); otherwise it is denied, naming each device not targeted and why. If
  one of those devices' records changes, or another operation holds it, before the commit,
  the fleet snapshot is denied too. See [Deploy a change](deploy).
- **A restore** asks, and its claim is stronger: the network is back at the chosen moment.
  Every device in the inventory must be read back afterwards and compared, section by
  section, with that moment's saved config. Residue denies it: a merge cannot remove a line, so
  the network is not at that moment while residue remains. See
  [Restore and re-apply a fleet snapshot](restore).
- **The golden-state command** on the host asks, with an operational snapshot (see
  [below](#golden-state)). No v2 screen offers it.

## Nothing changed still decides {#nothing-changed}

A Save all configs where every device equals its saved config changes no file, and still makes the
decision. The tool records it as an empty commit whose subject says so (`golden: no
configuration changed; decision recorded`), carrying the same `Intent-Match:` and
`Baseline:` trailers and a `Not-Done:` line saying no saved config changed. If the decision was
earned, the tag goes on that commit. A denial is therefore never only a message on a screen:
its reason is in the history, and the save's preview says at the confirm that nothing will
be recorded but the denial.

A full capture with no departures earns the fleet snapshot even when nothing changed: every device
read, each equal to its saved config and at its committed intent. The same holds for a deploy
batch that covers the inventory, counting the devices outside it that stand at their intent
by their record. What still denies it is a fact about the network: a device not read (the
reason names it, or the count, "12 of 13"), a device that departs from its intent, a device
another operation holds, or a path the deploy cut.

A self-healing repair that changes no saved config records an empty commit too, with the subject
`golden: no configuration changed; measurement recorded`: what was read, and no decision.

## Two claims: configured, and configured and working {#golden-state}

A fleet snapshot records configuration, so a broken moment and a good one look the same. Every
fleet snapshot tag's message states which claim it makes:

- **configured**: every device's configuration captured, at intent. A fleet snapshot taken
  without an operational snapshot can make only this claim, and says so.
- **configured and working**: that, and every routing protocol each device's intent
  declares was up on that device at the same moment (OSPF neighbours FULL or 2WAY, BGP peers
  established, RIP sources heard). Only then does the tool add a second tag,
  `golden-state/<time>`, on the same commit.

v2 has no control that takes the working claim: no screen reaches the code that adds the
`golden-state/<time>` tag. It is taken only by the golden-state command on the host, which
reads and judges by default and commits nothing, and takes the fleet snapshot with its claim only
when told to commit. This is a known gap, registered to be built. The tag's message names each
device's state, each routing peer outside management (whose state the tool sees from one
side only), and what the snapshot does not read.

A fleet snapshot taken before fleet snapshots recorded their decision is drawn as **not recorded**,
never as earned: nothing says every device was at its intent.

## A withdrawn fleet snapshot {#withdrawn}

A fleet snapshot that records a state nobody should go back to (a deliberately broken device, for
instance) can be withdrawn. A withdrawal is kept in the tool's own table of withdrawn
fleet snapshots, keyed by the fleet snapshot's commit, with who decided, when and why. v2 has no control
to withdraw one: an entry is added to that table in the code (a known gap, registered to be built).
From then on:

- every restore route refuses it, whichever screen asked, and sends nothing;
- a device's list of restore points does not offer it;
- the Fleet snapshots tab draws it with its reason; once its tag is deleted it is no longer
  drawn. The commit and its saved configs stay in history.

## A fleet snapshot decays with every rotation {#decay}

A fleet snapshot is a moment, and moments contain credentials. After a rotation, every older
fleet snapshot holds the password the rotation retired. Re-applying one would change the account
the tool signs in with, so the restore refuses that line, and holds back any secret the
device no longer has until a person authorises it with a reason (see
[Credentials: rotate and persist](credentials-lifecycle)).

So the tool judges, for every fleet snapshot, whether it can still be re-applied:

- **usable**: not withdrawn, and re-applying it would change no device's credential. A
  device the fleet snapshot predates does not count against it: a re-apply leaves that device
  as it is.
- **unusable**: withdrawn, or it would rewrite some device's credential, named.

The judgement is a background reader (every 5 minutes, recomputed only when the
repository's head or its tags move), and History's Fleet snapshots tab draws it. When no fleet snapshot
can be re-applied, [Needs attention](needs-attention) shows one row per network, "No stored
fleet snapshot can be re-applied", with its action: take a current fleet snapshot (Save all configs captures
every device and earns one if each is at its committed intent). When the last Save all configs was
denied, the row reads "No stored fleet snapshot can be re-applied, and a new one cannot be earned
yet", names the denial and its commit, and its action is to resolve each difference from intent
the denial names first (change the device if intent is right, or edit intent if the device is
right), then Save all configs.

## What a fleet snapshot is not

- It is not proof the network works, unless it also carries a `golden-state/<time>` tag.
- It is not a NetBox backup. A fleet snapshot versions device configuration and intent, nothing in
  NetBox.
- It is never pruned. Per-device saved config tags are trimmed to a retention count; fleet snapshots
  and commits are kept.
