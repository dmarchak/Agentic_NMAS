# Start intent from saved config

A device that was just onboarded has only bootstrap intent: a hostname, logging and secret references, no interfaces or routing. It cannot be deployed to until it has full intent. Seeding gives it one, once, by parsing its committed saved config into an intent document and committing that document. Nothing is sent to any device and no saved config changes.

![Seeding: the tool reads the device's committed saved config from the repository, parses it through the platform's parser and template into an intent document, shows it as a diff against the intent committed now, and on your confirm stores the secrets in the credential store and commits the document; the device is never contacted.](diagrams/seed.svg)

You start it from the device's page, under Actions (Start intent from saved config…), for that device: its card opens in place of the tab, and the confirm and the result happen in the same card. The operation can also take a whole list (every device whose intent is absent or only the bootstrap), but no screen offers that yet.

## The preview

Nothing here opens a session: the saved config is read from git.

1. **The committed saved config is parsed**. Read: the device's saved config as committed at HEAD (never a working file), and the template the list's library binds to it for its platform. Sent: nothing. Recorded: nothing. The platform's parser turns the configuration into an intent document; the template renders that document back, and the two are compared to see what the template reproduces.
2. **The document is shown**. Read: the intent committed now. Sent: nothing. Recorded: nothing. It is drawn as a diff against what is committed, with what the template cannot reproduce named line by line (lines it does not render, lines it renders that the device lacks, and unmodelled lines), and the secret references that would move into the credential store. A device the template does not fully model is still seeded; its deploys stay blocked until those lines are modelled or acknowledged in its intent. The lines the device generates for itself are listed apart, as the device's own, and never block: its self-signed trustpoint (named after its chassis and regenerated at boot), every certificate body, and the licence UDI (its serial). They are never intent and never in any program, so a device that regenerates its certificate is never sent the old one.
   **The read-only account comes with it.** Where one of the device's profiles names a read-only account (Credentials › Profiles) and the saved config does not hold it, the document gains that account at its level, with the lines that let it run Mercury's reads, so nobody adds it to a new device later. The card's **Read-only account** part says so and lists what is gained; the device itself gets the account at its next deploy. An account the saved config already holds is left as it is, at whatever level. Where none can be added, the part says why: no profile names one, or the device holds one of the lines at another level.
3. **Only absent or bootstrap-only intent is offered.** Read: the committed intent's state (never committed, bootstrap only, or full; unparseable intent counts as full). Sent: nothing. Recorded: nothing. A device with full intent is shown and not selectable: seeding over it would replace what the device should be with what it is, erasing every intended change not yet deployed.
4. **The hash**. Read: nothing more. Sent: nothing. Recorded: nothing. You confirm, with **Seed <device>'s intent** (a verified person's), a hash of the document and of the saved config it came from, so a saved config whose only change is a secret value (which the document holds only as a reference) still moves the hash. A device another operation holds is drawn as not selectable, naming the holder.

## The apply

The apply holds every confirmed device for the whole apply, so a capture or a deploy cannot rewrite a saved config while it is parsed. A device another operation holds is refused alone, naming the holder.

1. **Parsed again**. Read: each device's committed saved config, as in the preview. Sent: nothing. Recorded: nothing. A device whose seed hash moved since the preview is refused, naming both hashes; one that has gained full intent meanwhile is refused too.
2. **Secrets stored**. Read: nothing. Sent: nothing. Recorded: each secret value from the parse in the credential store, under a key scoped to this list and device. The document itself carries references, never values, and writing it refuses one that would carry a value. A value inside a line the document keeps whole is a reference too: an interface's OSPF, OSPFv3 or VRRP key, an OSPF virtual link's or OSPFv3 area's key, a BGP neighbor's password, a terminal line's password, an SNMPv3 user's passwords, and an SNMP host's or access-listed community. Each is printed back from the credential store when intent is rendered.
3. **One commit**. Read: nothing. Sent: nothing. Recorded: each seeded device's intent file, and one commit of exactly those files, as you, with `Source: seed` and one `Seeded-From:` trailer per device naming the saved config commit it came from. If the commit fails, each written file is put back as it was committed (or removed, when nothing had been), and each secret stored in step 2 is put back as the credential store held it (or removed, when it held none), and the result says so. A device whose secrets cannot all be stored, or whose document is refused, keeps none of them and is not committed.

From then on the device's changes are deploys (see [Deploy a change](deploy)). A result that seeded the device names its intent commit, and **Show what was committed** opens that commit's change in place, masked, as History draws a commit. It offers its next steps: **Open the Configuration tab**, to read the seeded document, and **Plan a deploy…**, which opens the device's Deploy card. When the seed added the read-only account, it offers **Deploy it and check the account…** first: the [rollout](read-account-rollout), open on this one device, which deploys the same intent, signs in as the account before the change is saved, and rolls back if it cannot.

## What seeding does not do

- It sends nothing to the device and reads nothing from it.
- It changes no saved config.
- It never replaces full intent: that is changed by editing intent.
