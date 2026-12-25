# Save to startup and as saved config

A device boots from its startup configuration, and the tool's record of it is its saved config. Save makes the two the same for the devices you choose: each device saves its running configuration to startup (its own `write memory`), the startup is read back, and the running configuration is recorded as its saved config, one commit for the batch. No running configuration is changed, so what the tool records and what a reboot brings back are the same.

![Save, from Devices: the plan reads only the tool's own records and sends nothing; you confirm its hash; each device is held, saves and is read back; the ones that matched are read for their running configuration and recorded in one commit, as you.](diagrams/save.svg)

Save runs from [Devices](devices): tick devices and choose **Actions › Save (<count>)…**, or **Save every device of <network> (<count>)…** from the same menu, or **Save the devices of <network> with no saved config…** (below). It opens Devices › Save, the plan, with its confirm.

## The devices with no saved config {#no-golden}

**Save the devices of <network> with no saved config…** chooses for you: every device of the network's inventory with no committed saved config. Read: the inventory, the manifest and the repository's committed tree (`HEAD`), a fixed number of reads whatever the fleet's size; a saved config file on disk that no save committed is not a saved config, so its device is chosen. Sent: nothing. Recorded: nothing. The plan says how many it chose of how many it looked at, and names in a group of its own each device it left out, with when its saved config was committed; those devices are never in the confirm. When every device already has a committed saved config, it says so, how many it looked at, and that no device was asked, and offers no confirm. The devices it chose are then planned, confirmed and run as any selection is (below): each is saved to startup as well as recorded, as every Save is, and a device the manifest does not know (never onboarded or adopted) is left out of the run before anything is sent to it. A saved config whose last commit carries no `Source:` trailer counts as a saved config here.

It is built from two operations that already exist, never a third copy of either: the device-side save and read-back are [Persist](persist)'s, and the record is [Save running config](capture)'s.

## The plan

1. **Plan** (`plan`). Read: the network's inventory (each device's address, driver, account and stored credential), the hourly startup check's last reading, the reachability reader's last reading and the holds; for every device of the network, also the repository's newest earned fleet snapshot and the manifest. Sent: nothing. Recorded: nothing. Each device chosen goes into one group:
   - **to save**;
   - **not reachable: left out**, when the last reachability reading had it not reachable;
   - **held by another operation: left out**, naming that operation and who runs it;
   - **cannot be saved from here: left out**, when it is not in the inventory, has no driver recorded or has no stored credential.

   The summary counts each group. For the devices to save, it says what the hourly startup check last read: whether each one's accounts (its `username` lines) were in startup. That check compares the accounts only, so whether the rest of startup differs from running is not measured; every device to save is saved whatever the check read. A device to save that missed its last probe at the reachability reading, or came back from not answering within five minutes before it, is named: its save may fail in a stall, so it is saved after the rest, one at a time. It is never left out, and the order is not part of the hash.

   For every device of the network, the plan leads with a warning when a Save would likely repeat the last fleet snapshot: the newest earned [fleet snapshot](baselines) still holds every committed saved config (no saved config has changed since) and every device to save had a saved config in it. It names when that fleet snapshot was taken, by whom, and its tag. The plan reads no device, so it says that whether a device has changed since is not known there; if none has, this Save records the same state again. The confirm is still offered.
2. **Confirm** (`confirm`). You confirm the plan's hash, as yourself, with **Save N device(s)** (a verified person's); **Back** returns to Devices with nothing sent. The hash binds each device to save with its address, driver and account. A plan that moved before the run (an address, a driver, an account, a hold or reachability) is refused with nothing sent, and the card offers **Plan it again** for the same devices.

## The run, in order

The run is a job: the page can close, and the card redraws in place as each device takes a step and when the run finishes, never on a timer. It is the batch stepper: a row per device showing the step it is in (save to startup, read back, read running, waiting for the commit, recorded) and the time each took, an overall bar of the devices through their turn, and the commit as its own last row, which waits for every device's turn. A device through its turn waits for the commit, still held, and is counted as such, never as running. Under 25 devices every row is drawn; from 25 the rows group (failed, running, waiting, through their turn), the first two open, with Find a device above them.

Before anything is sent, a device the network's manifest does not know (never onboarded or adopted) is left out, named: its saved config would have nothing to attach to. Then each device runs on its own worker, at most six at once (a device the plan named as missing a probe, after the rest, one at a time):

1. **Hold** (`hold`). The device is held for `save`, so no other operation runs on it meanwhile, and it stays held until its record has landed (below). A device another operation took first is left out, named with its holder; the rest go on.
2. **Save** (`save`). Sent: the device's own save, `write memory`, on a session signed in with the credential the inventory holds.
3. **Read back** (`read_back`). Read: `show startup-config`, and the running configuration's `username` lines, on the same session. The device is persisted only if startup carries every one of them, verbatim. Recorded: a persist row in the rotation record, as you (`via: save`), the same row [Persist](persist) writes, so job health's rotation row and the device's History read it. A device whose read-back did not match was saved, but is **not recorded**: the record would claim what a reboot would not bring back.
4. **Read running** (`read_running`). Read: the device's running configuration, by Save running config's own read, judged as one configuration, while the device is still held, so what is recorded is what it ran when it saved. A read that fails is named, and that device is not recorded. A device read to record ends its turn **still held**, waiting for the commit; a device that will not be recorded (its read-back did not match, or its running configuration could not be read) is released at the end of its turn.

When every device has had its turn:

5. **Record** (`record`). Recorded: one commit of every saved config that changed, as you: `Source: save` for a selection, which never asks for a fleet snapshot. **Save every device of the network** is Save all configs, `Source: save_all`, and asks for a [fleet snapshot](baselines): it is earned when every device of the inventory was saved and recorded and each is at its committed intent, and denied otherwise, with the reasons. The decision is recorded even when no saved config changed (a commit of its own, naming every device read), and an earned fleet snapshot is tagged then too: a network already in sync is the strongest evidence there is. A device whose saved config already matched is "saved; its saved config already matched". A device whose saved config changes to something that departs from its intent by a line no rule explains took in a change made outside Mercury: read first, its own log since its previous saved config (Loki, one ask per such device, all at once), and recorded with the commit, an `Out-Of-Band:` line saying how its log says it was changed (by console per `%SYS-5-CONFIG_I`, the line masked), that it has no such line, or that the log could not be read, as a [capture](capture) records it. Save all configs' fleet snapshot judgement reads every device's committed intent and Mercury's stored secrets as of one moment: Save holds every device it judges until the commit, so no rotation can be storing a new secret for one of them meanwhile (a rotation stores the device's new secret before it commits the intent that renders it), and the judgement itself denies the fleet snapshot over any device it judges that another operation holds, naming the device and its holder. **A capture is recorded only over the saved config it was read against:** every operation that takes a device's hold is refused while Save holds it, and when anything else committed a device's saved config after its read and before this commit, that device is "saved to startup; not recorded", naming both commits and the one that moved it, and the newer saved config stands; press Save again to record what it runs now.
6. **Release** (`release`). Every device still held is released once the commit has landed, however the run ended.

## What waits for what {#waits}

Save never waits for another operation: a device another operation holds is left out at the plan, or at its turn, named with its holder. While Save holds a device, from its save until the commit has landed, every other operation on that device is refused, naming the Save, and never queued: a deploy, a restore, a capture, a reload, a Persist and a rotation from the device's page. A scheduled rotation's timer starts no run while Save (or any other operation) holds any device it would rotate; its next tick, five minutes later, tries again ([rotation on a schedule](rotate#scheduled)). A person's **Rotate due devices now** skips each held device at its turn, named, and rotates the rest.

## The result

The card leads with the count saved and recorded and whatever was not, its colour partial when any device was not. For the whole network it then says the fleet snapshot's outcome: "fleet snapshot earned" with its tag, or "No fleet snapshot" with each reason (a device not saved or not recorded, a device departing from its committed intent). Each outcome is a group, the ones to act on open: not recorded because the read-back did not match, not recorded because the running configuration could not be read, held, not answering, cannot be saved from here. **Retry the N not saved** opens Save for those devices, planned again. The commit is named, and History holds it.

## What Save does not do

- It changes no running configuration: each save carries the running configuration exactly as it is, including anything not in committed intent.
- It does not record without saving. A single device's [Save running config](capture), on its own page, records a hand change before you decide.
- It rotates no credential, and writes no boot file anywhere but each device.
- Nothing re-reads a device's startup configuration after the run until the hourly startup check runs.
