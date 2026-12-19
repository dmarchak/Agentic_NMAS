# Keep a device as it runs

Where a device departs from its intent and the device is right, its page's Overview offers **Keep device…** under *Intent against what it runs*, beside [Restore intent…](restore-intent). It makes the device's committed intent what the device runs now, from its saved config, in one commit as you. Nothing is sent to the device. Nothing is written until you confirm its preview.

![Keeping a device as it runs: the preview parses its saved config and merges it into its committed intent, keeping what a saved configuration cannot show; it shows the editor's two diffs and its checks; you confirm with a reason; the device is held, the merge is made again, and one commit records it as you. Nothing is sent to the device.](diagrams/keep-device.svg)

## The preview

The card opens in place of the tab. It reads the device's committed saved config and its committed intent, never the device itself, and says what the network's last drift check found since that saved config. Sent: nothing. Recorded: nothing.

**A saved config the device has left is not kept.** Where the last drift check found the device changed since its saved config, keeping would record what it ran before the change: the card refuses, and offers **Save running config…**, which has its own preview and confirm. Its result offers **Keep device…** again, and the change is then in what Keep takes. You type none of it.

The preview draws:

- **What changes in its intent**: the [Intent editor](edit-intent)'s two diffs, exactly: what Keep changes in the device's intent, and what a deploy would send to the device after this commit. When a deploy would send nothing, the device reads at intent once this is committed, and the card says so. When it would still send lines (a section the network's profile gives the device, or a line its template renders and the device lacks), the card says the device will not read at intent after this, names those lines, and the confirm button names them too.
- **Kept from committed intent**: what a saved configuration cannot show, and what the parser does not model, kept as committed: an up interface's `no_shutdown`, each secret reference renamed to the one intent names in its place, a switch's VLANs where its VTP mode keeps them out of the running configuration, and every key the parser does not model. What the device inherits from its network's layers and profile stays inherited, never written into its own intent.
- **The checks**, under **Details**, in the order the confirm makes them: `base`, its intent still the version the preview merged into; `busy`, the device held while it commits, another operation on it refusing this by name; `device`, the device in its network's inventory; `intent`, full intent, not only onboarding's bootstrap (Seed is the path for that); `saved`, its saved config still what it runs as far as the last drift check read; `parse`, its saved config parsed through its platform's parser; `format`, its committed intent round-trips through Mercury's formatting, so no comment or layout is lost; `profile`, what it inherits read, and left inherited; `reference`, each reference intent names where a line holds a secret is one a line can carry; `secrets`, each secret its saved config holds is the value Mercury holds for the reference intent names in its place, compared in memory, none shown; `clear`, no secret value in clear in the kept intent: no line in a secret's shape, and no value of 8 characters or more from its saved config standing anywhere else, a refusal naming the line and field it stands in (a shorter value, a word as often as a secret, is not looked for elsewhere, as the commit's own leak check does not); `validator`, the kept document passes the Intent editor's check; `moved`, what Keep commits is what the preview binds. A refused preview names its stage in Keep's own words, marks it failed, and the later checks not reached; it offers **Read it again**, or, where the saved config is behind the device, **Save running config…**, and **Edit intent…** for what Keep cannot take.
- **The kept document**: the whole `host_vars/<device>.yml`, masked, folded to its line count.

Where the device's intent is already what Keep would write, the card says **Nothing to keep** in Keep's words and offers Close: the difference the Intent check still shows is held outside the device's own intent (a section its network's profile gives it), and Keep never writes an inherited line into a device's own intent. A change made since the last drift check is not in the saved config either, so the card offers **Save running config…** there too.

## The confirm

**Keep <device> as it runs** needs a verified person and a one-line reason, the commit's subject. It is bound to the preview's hash: the kept document, the saved config it came from, the version of intent it was merged into, what a deploy would send and what the edit changes. The confirm holds the device, makes the merge again from the version previewed, and compares the hash: if any part moved, nothing is written, and the answer names each part that moved with both values. Then `commit`: one commit on the device's intent, as you, `Source: keep`, with `Kept-From: <device>@<saved config>` and what a deploy would send (`Deploy-Sends:` and each line, masked).

## Its result

- **Kept** (green): the commit is named, with nothing sent to the device and a link to History. The Intent section of the page redraws on its own; once a deploy would send nothing, it reads *matches*.
- **Not kept** (amber): the stage that refused it, in Keep's own words, the checks marking it failed and the later ones not reached, and **Read it again** (or **Save running config…**, as above).

## What it does not do

- It sends nothing to the device, and saves nothing on it.
- It does not record a device whose saved config holds a secret value other than the one Mercury holds for its reference: the reference is named, never the value.
- It does not take a device with no intent, or only onboarding's bootstrap: Seed is the path for those.
