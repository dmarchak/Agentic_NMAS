# Restore and re-apply a fleet snapshot

A restore sends a device back toward an earlier recorded moment: one device's saved config, or a
whole fleet snapshot across the devices you choose. It is a deploy whose target is the past
instead of intent, and it runs through the same pipeline. It changes each device's running
and startup configuration, its saved config, and its committed intent, which moves back with it.

![A restore in three bands. In the tool, the stored saved config and intent at the chosen moment are read through a reader that allows nothing else, and the program is the difference between that saved config and today's committed saved config; a person confirms it. The run reads the device, sends the program over SSH, reads it again and verifies against the moment's intent. One commit records the new saved configs and puts the moment's intent back for each device that succeeded.](diagrams/restore.svg)

## The preview

You start a restore from one of two places: the device page's **More › Restore from…**,
which opens the restore in place of the tab, listing that device's restore points (pick one,
then **Preview** it); or Configuration › [Fleet snapshots](history)' **Re-apply…**, which plans every
device the fleet snapshot holds as one batch on its own page. Each asks the server for the one
restore plan at that moment for those devices, and the server answers from git and the
credential store. The preview opens no device session:

1. **Choose the moment and the scope.** Read: the device's saved config now, its own
   `golden/<device>/<time>` tags, and every fleet snapshot that holds a saved config for it, from git;
   for each point, the account lines its saved config holds against those at HEAD. Sent: nothing.
   Recorded: nothing. Each point is marked current, refused, an account added back, or no
   saved config, before you click; a withdrawn or deleted fleet snapshot is not offered.
2. **Build each target.** Read: the moment's saved config and intent, through a reader that allows
   `golden/` and `host_vars/` and refuses anything else, and this list's inventory. Sent:
   nothing. Recorded: nothing. Templates, bindings and approvals are never read at the moment:
   they are code, and rolling them back to restore a network would revert template fixes.
   Each device left out is named with its reason: not in today's inventory; gone from NetBox
   for this list; no saved config at the moment (for a whole fleet snapshot, a device the fleet snapshot
   predates, which is left exactly as it is and makes the fleet snapshot a partial restore point);
   no committed intent at the moment; or the moment's intent no longer reproduces its own
   saved config through today's template, or names a secret the credential store does not hold.
3. **Ask about un-onboarding.** Read: nothing. Sent: nothing. Recorded: nothing. For a device
   that had no committed intent at the moment, its configuration cannot be re-applied while
   today's intent stays (the next plan would offer to undo the restore), so you are asked to
   leave it as it is (the default: nothing sent, nothing recorded) or to un-onboard it too
   (its configuration re-applied and its committed intent removed, in the same record). Choosing
   to un-onboard previews again with it, because a skipped device had no program to show.
4. **Authorise the lines that need a reason.** Read: the program's dangerous lines, and any
   line in a secret position the moment would add that the device does not hold (an old
   community, an account removed since). Sent: nothing. Recorded: nothing. Each such line asks
   for your stated reason beside it on the device's restore card (Re-apply… sends such a
   device to its own page, and restores the others); the preview runs again with them, and
   the reasons go into the hash. An account added back is
   never typed past: it is a line with its reason, like a dangerous one, and an account the
   device holds is never changed.
5. **Compute the program.** Read: the moment's saved config and the device's saved config as committed at
   HEAD. Sent: nothing. Recorded: nothing. The program is what the moment had and today's
   saved config lacks, each line under its section, built by the deploy's own builder; a running IP
   SLA operation the moment defines differently is deleted and defined again. It is ADDITIVE:
   lines are listed as `add` or `replace`, and residue (on the device, absent from the moment)
   is listed under its section and NOT removed. Blocks that cannot be re-applied at all
   (certificate chains, licence UDI, banners) are named.
6. **Check the gates.** Read: the program and today's saved config. Sent: nothing. Recorded:
   nothing. Each gate is drawn by name: a saved config at this moment; printable ASCII; credential
   unchanged (a line that would rewrite an account the device holds now refuses the device); no
   secret re-added (a credential or community the moment had and the device no longer holds
   waits for your reason, with its program shown); no other operation holds the device; and,
   at apply, the device and its stored capture unchanged. A fleet snapshot older than a rotation would otherwise put
   back a password the rotation retired.
7. **State the intent half.** Read: the moment's intent and today's committed intent at HEAD.
   Sent: nothing. Recorded: nothing. Each device says whether its intent is unchanged, will be
   set back to the moment's by a forward commit, or will be removed (un-onboarding).

On the device's card the confirm is **Re-apply N line(s) to <device>**, bound to the program
and the list shown; it needs a verified person. **Choose another moment** returns to the list
of restore points with nothing sent. When a gate fails or a reason is still owed, the card
says so in place of the confirm and offers **Preview it again**, which builds the plan
afresh.

**The program comes from the saved configs; the device is compared before anything is sent.** The
program is the difference between the moment's saved config and today's saved config, never the device as it
runs now. At apply the device's running configuration is read and compared with today's saved config
(as a deploy's `pre_snapshot` does, and on the read a device with nothing to send already gets):
a device changed by hand since its capture is skipped as drifted with nothing sent, its result
naming the lines that differ, rather than restored over a program that does not know about the
change. To undo a hand change, save its running config first (see [Save running config and Save all configs](capture)),
then restore from the point before the change; a line the hand change added is residue, which
only a [removal](removal) takes away.

## The run

On the device page, the confirm starts the restore as a job holding the device, in the list
the card was drawn in (never whichever list is active), and the card shows the pipeline's
stages as they run, then the result from the receipt. It answers at once, so a restore that
waits out BGP's hold time is never cut off by a proxy's time limit. From History's
Re-apply…, the confirm starts one such job for the devices that can go as they are, carrying
the capture and command hashes the page drew. Either confirm needs a verified person (the
request's Cloudflare Access assertion, from a trusted peer). Then, as for a deploy: the
targets are built again, each
program and its hash recomputed and compared (a mismatch refuses that device, nothing sent),
the devices are held, and a device with nothing to send is read once over SSH and its
pipeline does not run.

Each other device runs the deploy's pipeline (see [Deploy a change](deploy#the-run-stage-by-stage)
for the commands each stage sends and reads):

1. `netbox_query`. Read: the device's NetBox record, only where NetBox is configured. Sent:
   nothing. Recorded: whether NetBox answered. Nothing it reads changes the program.
2. `template_render`. Read: the confirmed program. Sent: nothing. Recorded: nothing. No
   template is rendered at all: the target is the stored configuration.
3. `ci_gate`. Read: the program. Sent: nothing. Recorded: nothing. Each dangerous line must
   carry your authorisation and reason; a secret line re-added is checked by the target's own
   gate, which runs on every path.
4. `pre_snapshot`. Read: over SSH, the neighbour tables, interfaces, routes and running
   configuration. Sent: nothing. Recorded: the pre-change snapshot, for a rollback.
5. `config_diff`. Read: the program and the running configuration. Sent: nothing. Recorded:
   the counts. Refuses a program the device holds in full, or one adding more than 200 lines.
6. `deploy`. Sent: the program in configuration mode over SSH, not saved to startup yet. Recorded:
   the push time.
7. `post_snapshot`. Read: the same facts on a new SSH session. Sent: nothing. Recorded:
   nothing yet.
8. `verify`. Read: the snapshots, and the device again in the settle windows. Sent: nothing.
   Recorded: the result, for the receipt. It checks what the MOMENT's intent declares, so a
   protocol the restore was meant to bring back is checked, not assumed; for a moment that
   predates the device's intent, only what was running before is checked. A failure rolls the
   device back exactly as a deploy does (see
   [When verify fails](deploy#when-verify-fails-the-rollback)). In a restore of several
   devices the run stops there: the devices after it are not attempted, each row saying so, and
   the team named under the network's Who is told is told once.
9. `save_startup`. Sent: `write memory`, only once verify passed (a restore that fails verify
   never reaches startup). A verify that did not pass without failing holds the save for a
   person, as a deploy's does (see [Deploy a change](deploy#the-run-stage-by-stage)): the card
   says it is held, with verify's words, and that Persist… on the device page saves it.
   Recorded: whether it saved, or that it was held and why.
10. `save_golden`. Read: the post-change running configuration. Sent: nothing. Recorded: the
   capture, staged and handed to the batch.
11. `audit_log`. Recorded: the run's audit entry, as for a deploy (the latest per device).

Then, once for the batch:

- **One commit.** Recorded: the new saved configs of the devices that succeeded, with
  `Source: restore` and `Actor:` you, and, in the SAME commit, the moment's committed intent
  written back verbatim for each of those devices (`Restored-Intent:`), or removed where you
  chose to un-onboard (`Un-Onboarded:`). Until the commit, that intent is staged in
  `.nsot/staging/restored_intent/`. A device whose restore failed keeps today's intent, because
  device and intent move as one unit, so the next deploy does not offer to undo the restore.
- **Publish**, as for a deploy: pushed to the remote where one is set.
- **Receipts**, one row per device, with the action `restore` and the moment named; an approval
  item that handed off to this restore is closed only for devices that succeeded. Each is
  watched with its neighbours for ten minutes after, as a [deploy](deploy)'s is.

## The fleet snapshot the restore earns

A restore earns a new fleet snapshot only if EVERY device in the network is measured equivalent to
the chosen moment afterwards, however it got there: pushed, already matching (read once for
that reason), or needing one line. A device not measured, one that failed, or one still
differing denies it. Residue denies it: a merge cannot remove a line, so the network is not at
that moment while residue remains. As for every fleet snapshot, each capture must also match its
committed intent, and the decision is recorded in the commit's `Baseline:` trailer.

## A withdrawn fleet snapshot

A fleet snapshot someone withdrew (it recorded a broken state) is refused wherever it is read: the
preview and the apply answer with the reason it was withdrawn and send nothing, and the
Device page's chooser does not offer it. The withdrawal is recorded with who decided it and
why.

## What a restore does not do {#what-a-restore-does-not-do}

- It removes nothing: residue stays. Removal is chosen on a deploy, line by line (Remove lines).
- It does not read the device to compute the program, so it does not undo a change made on the
  device since its last capture: that device is skipped as drifted, with nothing sent.
- It never rolls back templates, bindings or approvals, and never rewrites an account's
  credential.
- It does not re-apply certificate chains, licence UDI or banners.
