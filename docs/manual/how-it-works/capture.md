# Save running config and Save all configs

Save running config moves the saved config toward the device: it reads what each device runs
now (a fresh copy of its running config, a capture) and records it as that device's saved
config in Mercury. It writes nothing to the device: saving to the device's own startup
configuration is [Persist](persist)'s. Save all configs is the same record across every device in the network,
and it is the one that can earn a fleet snapshot; on the new pages it is **Devices > Save** for every
device of the network ([Save](save)), which also saves each device's startup first. A capture
changes nothing on a device: it reads, and it writes one commit in the list's repository.

![A capture in two bands. In the tool, a person starts the preview; each device is read over its own SSH session, at once, and each read is judged, then compared with the device's saved config and its committed intent. After the person confirms, every device is read again and one commit records the saved configs, with a fleet snapshot tag only when the whole fleet matches its intent. Nothing is sent to any device.](diagrams/capture.svg)

## The preview

You start a capture from the device page's **Actions > Save running config** (that device, its
card drawn in place of the tab). The same card is opened by a drift row's
**Save <device>'s running config…** on Needs attention, by **Save running config** under Keep
it in the Overview tab's drift detail, and by **Save <device>'s running config…** beside a device the template editor's check could not validate for want
of a saved config. The card posts its device to `/v2/device/<name>/capture/start`, which
starts the job, and its confirm reaches the apply through `/v2/device/<name>/capture/confirm`.
Every device of a network at once is Devices › Save (see [Save](save)), which reads and
records each device the same way; the devices with no committed saved config are one of its scopes,
**Actions › Save the devices of <network> with no saved config…** (see [Save](save#no-golden)),
which saves each one to startup as well as recording it.

1. **Start the job.** Read: this list's inventory. Sent: nothing. Recorded: a job in the server's memory (a restart loses
   it, and asking for it then says so). The request answers at once with the job's id, so no
   request waits on a device: a fleet read one device after another took longer than the
   100 s the edge allows a request.
2. **Read every chosen device now.** Read: on a fresh SSH session per device, opened with the
   credential its inventory row holds, `enable` and then `show running-config`, sent once,
   waited for up to `nsot_config_read_timeout`, never sent again on that session; the session
   is closed after the read. Up to 16 devices are read at once, so a fleet read takes about as
   long as its slowest device. Sent: nothing beyond the read. Recorded: progress for the
   in-flight panel ("read 3 of 9 device(s); waiting on …"), and each device's connect and read
   times in the app log. When the job ends it announces over the page's live channel and the
   page fetches the preview by its id. The card has no Check now control: if the channel is
   down, the page's live note says live updates stopped, and the card fetches the preview
   once the channel reconnects.
3. **Judge each read.** Read: the read and the device's committed saved config. Sent: nothing.
   Recorded: nothing. A configuration that came back stitched together (two `end` lines or
   none, not ending with `end`, a device prompt, an echoed command, two `hostname` lines,
   another device's hostname, or more than 1.6 times the size of its last saved config) is refused
   with "the device's output could not be read reliably", and nothing will be recorded for it.
4. **Compare each capture twice.** Read: the committed saved config, and committed intent rendered
   through the device's bound template with the monitoring profile merged and secrets in
   memory. Sent: nothing. Recorded: nothing.
   - Against the saved config: what would change in the record. A regenerated self-signed
     certificate is labelled as one line, not drawn as hex.
   - Against committed intent: whether the device is at intent, or departs from it, line by
     line.
   - The structure: a capture with fewer of some section (interfaces, terminal lines) than its
     saved config needs your reason, unless committed intent renders the smaller structure.
5. **No fleet snapshot from one device.** Read: nothing more. Sent: nothing. Recorded: nothing.
   The card says so: "No fleet snapshot is taken: one device is not the fleet". A fleet snapshot is
   earned only by Devices › Save when it saves every device of the network together, and
   only when every device was read and every one matches its committed intent (see
   [Save](save)). A one-device capture that changes nothing cannot be confirmed: the card
   says there is nothing to confirm.

## The confirm and the apply

On the device page's card, **Record <device>'s saved config** posts that one device's capture hash,
as the preview showed it, and its list. The apply reads the device again, so it runs as a job:
the card says at once that it is reading the device again and will record it only if it is the
one you confirmed, its stepper on the record step, and the result replaces it when the job
ends. Leave the page meanwhile and **In progress** lists it, running and then finished until
you open it; the device's page reopens the card on its result, in the page itself, and asking
Save running config again there draws the new card in its place, so the page holds one card
and its confirm answers in it. A structure that
shrank without committed intent explaining it needs your reason: the card names that check
and asks for the reason beside its confirm, which carries it. A reason that is not the shape
of one (a few words, not a copy of the change) is refused before anything is read; with none,
the save refuses the device and records nothing. The reason is recorded on the commit's
`Structural-Change:` line as yours, and the result says so. The apply needs a verified person
(the request's Cloudflare Access assertion, from a trusted peer), who is the actor recorded
below.

1. **Hold the devices.** Read: the device lock. Sent: nothing. Recorded: a lock per device
   until the commit is made. A device another operation holds is refused alone, by name,
   because a capture taken while a deploy or restore changes it would record a half-made
   state.
2. **Read each device again.** Read: `show running-config` on a fresh SSH session per device,
   at once, judged as in the preview. Sent: nothing. Recorded: nothing. A device whose capture
   hash moved since the preview is refused alone, naming both hashes; a device that cannot be
   read is refused alone with its reason. Nothing is recorded for either.
3. **One commit.** Read: the reads just taken. Sent: nothing. Recorded: one commit in the
   list's repository, as you, with `Source: capture` (or `save_all` for the fleet), an
   `Intent-Match:` trailer saying whether each device matched its intent, any reason you gave
   for a smaller structure, a `Comments-Only: <device>` line for a device whose read differs
   from its saved config in comment lines alone (recorded as the device holds them, and said
   so on the preview and the result, since a comment changes nothing on the device), and a
   `golden/<device>/<time>` tag per changed saved config. Each saved config
   is checked again as it is written; a device that fails is left out of the commit and named
   with its own reason, never another device's.

   A device whose saved config changes to something that departs from its intent by a line no rule
   explains took in a change made outside Mercury (by hand at its console, say), and the
   commit says how: before it is made, that device's own log is read (Loki, one ask per such
   device, all at once) for its `%SYS-5-CONFIG_I` lines since its previous saved config, and the
   commit carries `Out-Of-Band: <device>: by console per SYS-5-CONFIG_I, received <time>:
   <the line, masked>`. A log with no such line says so, and a log that could not be read
   (Loki not configured, or not answering) says that, never "no change". The saved config's history
   marks the commit "captured, differs from intent (1 line in intent not on the device, 1 line
   on the device not in intent); changed out-of-band, by console per SYS-5-CONFIG_I", and the device page's **Since last capture** check says the capture
   took the change in, never "unchanged" as a pass (see [Drift](drift#out-of-band)).
4. **Decide the fleet snapshot.** Recorded: for a whole-fleet save, a `Baseline:` trailer. Every
   inventory device read and recorded (or unchanged), and every one at its committed intent,
   earns `Baseline: earned` and the tag `baseline/<time>`; anything less records
   `Baseline: denied:` with the reasons. When no saved config changed, the decision is still
   recorded, as an empty commit, so a denial is never only a message on a screen.
5. **Publish.** Sent: the commit to the list's remote by `git push` where a remote is set,
   and each changed saved config, masked, to the S3 archive where one is configured. Recorded: the push's outcome. The
   post-commit hooks run in the background and never hold the commit.
6. **Close what the capture answers.** Recorded: for every device recorded or found
   unchanged, each pending drift item is withdrawn, naming the commit, and the last drift
   check's rows for it are answered. Then the device locks are
   released, and the result is drawn from the outcome of each device. The commit is the
   record: the History page and the device page's History tab read it back.

On the device page's card, a recorded saved config that departs from intent is drawn with what to
do next, each opening its card on the device page: **Keep device…** (make its intent what it
runs, taken from the saved config just recorded, with nothing typed), **Edit intent…** (choose
by hand what intent holds), **Remove lines…** when the device holds lines intent does not, and
**Deploy intent…** or **Restore from…** when intent holds lines the device lacks. Nothing is
sent until that card's own confirm. A preview that could not be confirmed, or a result that
recorded nothing, offers **Preview it again**, which reads the device afresh.

## What a capture does not do {#what-a-capture-does-not-do}

- It sends nothing to a device: no configuration mode, no `write memory`. Saving the running
  configuration to the device's startup is [Persist](persist).
- It does not change intent. A device that departs from intent is recorded as it is, marked
  `Intent-Match: no` (and `Out-Of-Band:` when no rule explains the departure), and cannot be
  part of a fleet snapshot; deciding which side is right is yours.
- It does not compare the startup configuration, only what the device runs now.

## Why it works this way

The saved config is a record of the device, so it is read from the device, never derived. And a
fleet snapshot claims the whole network was at its intent at that moment, so it is measured, never
granted because a save happened.
