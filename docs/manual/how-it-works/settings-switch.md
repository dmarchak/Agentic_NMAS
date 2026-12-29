# Inherit or stand alone: switch a network's settings

Every network either **inherits from Default** or is **standalone**. A network that inherits takes Default's value for any setting it does not set itself; a standalone network takes nothing from Default, so a setting it does not set is *not configured for this network*. Each group of settings (Grafana, Prometheus, Loki, Kea and the rest) also chooses for itself: **inherit from Default**, **its own**, or **not applicable**. The network's choice is only where a group starts until it chooses. Switching either is previewed, confirmed by you and recorded. Nothing is sent to any device.

![Switching a network's settings: the preview reads the network's settings and Default's and shows each group or setting today and after, a secret only as set; you confirm against the preview's fingerprint; the switch reads both again and refuses, naming what moved, if either changed; then it writes the network's own settings file and appends who, when and what changed to its settings record, which keeps any value removed. No device is contacted.](diagrams/settings-switch.svg)

You start it on the network's Settings page: **Make *network* standalone…** or **Change to inheriting from Default…** on the banner under the scope bar, and on a group's card **Override** beside a value it takes from Default (its own, starting from Default's values, the preview opened at that value), the other choices' links at its foot, or **Configure <group>…**. The preview opens in place of the banner or the card; the confirm and the result happen there.

## The steps

1. `preview`: the network's settings and Default's are read, and what the switch changes is drawn. Read: the network's own settings file and Default's settings. Sent: nothing. Recorded: nothing. For the network's mode, each group that still follows the mode is listed today and after: becoming standalone names exactly the groups inherited today that become not configured ("Grafana, Loki and Kea are inherited from Default today; after this they are not configured"); inheriting again names what the network picks up. A group with a choice, values or a declaration of its own stays as it is, and the preview says so. For one group, each of its settings is drawn today and after with where the value comes from; a secret is drawn only as set or unset, and a URL carrying a credential is masked.
2. `confirm`: you confirm as a verified person: for the network's mode, **Make <network> standalone** (naming how many groups become not configured) or **Inherit from Default** (naming how many groups it picks up), and **Cancel** returns to the banner. Read: nothing more. Sent: nothing. Recorded: nothing yet. The confirm carries the preview's fingerprint, which binds what the preview showed of today. For a group, the confirm names the choice: **Inherit Default's <group> for <network>**, **Save <group> for <network>**, or **Declare <group> not applicable** (each adding what it removes, when the network had its own values). *Its own* takes the group's values in the same card, starting from today's (a secret is never drawn back: an empty secret keeps the stored one, and an emptied field is not set here any more); *not applicable* takes a reason there, drawn with its confirm: the reason's check reads "at confirm", because it is judged when sent, and where the switch cannot be confirmed no reason box is drawn.
3. `check_again`: the network's settings and Default's are read again and the plan is made again. Read: both, under the settings lock and the network's own lock. Sent: nothing. Recorded: nothing. If anything the preview showed has changed, nothing is saved and the refusal names each row as previewed and as it is now. Values you typed are checked against each setting's type here, and a Kea URL that another network already sets as its own is refused, naming that network: a Kea has one owning network ([Whose Kea](dhcp#whose-kea)).
4. `write`: the network's own settings file is replaced whole. Read: nothing more. Sent: nothing. Recorded: the network's mode, the group's choice, its values (a secret encrypted) or its declaration of not applicable with who, when and why. The file is owner-only from creation. Default's settings are never written by a switch.
5. `record`: the switch is appended to the network's settings record. Read: nothing. Sent: nothing. Recorded: who, how that was established, when, from what to what, and every value removed or replaced, as it was stored (a secret still encrypted), so going back can restore it. The result says so if the record could not be written; the switch is made either way. The result offers **See its settings**, the network's page as it now stands.

A switch or card that cannot be drawn or made is refused in place, "Not saved", with why (for a moved preview, both values), and **Read <network>'s settings again** (**Read the installation's settings again** for the installation's own) to start from what is stored now.

Readers and pages use the new settings at their next read: a standalone network's unconfigured group is not read at all, and its pages say "not configured" for it.

## Save a card {#save}

A card whose values are set here (each of Default's cards, and a network's group that is its own) takes its fields in place, with **Save** and **Test**. Default's values are what every network that inherits the group reads, and the card counts them.

1. `check`: what was sent is checked. Read: the group's settings as they stand. Sent: nothing. Recorded: nothing. A field that is not the card's own group is refused; a group the network inherits or declared not applicable is refused, naming its state, because its values are not saved there (making it the network's own is its switch, previewed above). An empty field keeps what is stored: a secret is never drawn back into the form, and a value holding a credential is not shown, so leaving either empty never wipes it. **Replace…** opens a set secret's field.
2. `write`: only the fields you changed are written. Read: what the card showed when you opened it, against the settings now, under the settings lock. Sent: nothing. A field you left as it was is not written, so a change another person made to it since stands; a field you changed that another person also changed since is refused, naming what it was when you opened the card and what it is now, and nothing is saved. Recorded: Default's values in the installation's settings (a secret in the secrets store, encrypted), or a network's in its own settings file (owner-only, a secret encrypted). Each value is checked against its setting's type; a refusal names the setting. A Kea URL that another network already sets as its own is refused, naming that network, Default included ([Whose Kea](dhcp#whose-kea)).
3. `record`: the save is appended to the network's settings record. Read: nothing. Sent: nothing. Recorded: who, how that was established, when, the group and the names of the fields written, never their values. Saving what is already stored writes nothing and says "Nothing changed".

## Test a connection {#test}

**Test** asks the integration the card configures, with the values saved (save first: it tests what is stored, not what is typed). It changes no setting. The result is drawn in the card, passed or failed with what the service answered. The S3 archive's Test asks four things in order and names the first that fails: its bucket answers, a probe object is written, read back byte for byte, and its size stated. The probe is overwritten each time and never deleted, since Mercury's key cannot delete. The top bar's integrations and Needs attention ask the S3 archive only whether its bucket answers, and write nothing. The Monitoring profile's Test reads the snmp_exporter file's auth module (never showing the community), asks Telegraf's listener and each NTP server, and says syslog and SNMP traps are one-way and cannot be tested from here.

## Create a network {#create}

**New network…**, at the foot of the Settings menu's **Change** list, opens in place of the page:
a name, a preview, then **Create**.

1. `check`: the name is checked as the folder it derives (`lists/<name in lower case>`). Read:
   the networks registered and the folders on this host. Sent: nothing. Recorded: nothing. A
   name another network has, a name whose folder another network uses ("Branch 3" and "Branch-3"
   share `branch_3`), or a folder that already exists with no network registered for it is
   refused, naming it: every page finds a network's records by that folder, so a second name
   for it would read another network's data.
2. `create`: the network is registered with an empty inventory on this host. It inherits every
   group of settings from Default; its Settings page offers the rest. Sent: nothing to any
   device or service.
3. `record`: who, how that was established, when and the name, in the installation's settings
   record.

The preview's button is **Create <network>** (a verified person's), bound to the preview;
**Change the name** returns to the form. The result offers **Open <network>'s settings** and
**Its devices**, the network's Devices page (empty until devices are added to it).

## Delete a network {#delete}

**Delete this network…**, on a network's own Settings page (Network tab; never Default's, the
base layer), opens a preview: the devices, committed saved configs and commits it holds, its remote if
it has one, and where its data goes. To delete it, type its name and press
**Delete <network>** (a verified person's); **Cancel** closes the preview with nothing
changed. Once it is deleted the card offers **Default's settings**.

1. `check`: the preview is read again and compared. Read: the network's inventory, its
   repository and its remote record, whether any of its devices is held or its drift run is in
   progress, and the tool's record of the NetBox objects it created for the network. Sent:
   nothing. A name typed differently, a preview out of date, or an operation running on the
   network refuses, naming it, and nothing changes. So does a network the tool created NetBox
   objects for, naming them, or one whose record cannot be read: deleting a network never
   deletes NetBox objects, and with the network gone nothing could remove them. Remove them
   first on Settings › NetBox (Remove from NetBox…), or forget them there with Stop
   tracking instead…, which deletes nothing in NetBox: the tool forgets what it created for the
   network, and NetBox keeps every object with its nmas-managed tag. When the record holds a
   type whose cascade has not been measured (a region, a site, a VRF, a prefix, a VLAN, a
   tunnel), Remove cannot delete them, and the refusal says the way through is Stop tracking:
   the network's Remove from NetBox…, then Stop tracking instead…, then delete the network.
   The refusal links to that network's NetBox page, where both are.
   The NetBox journal entries self-healing wrote on the network's devices never refuse it:
   the tool never deletes a journal entry (each is its device's record of what was done), so
   the preview counts them, says they stay in NetBox, and the delete forgets them.
2. `move`: its folder is moved to `lists_removed/<folder>-<UTC time>` beside the networks,
   inside its repository's lock. **Nothing is erased:** its saved configs, intent, receipts and
   history survive there, and its remote, if it has one, keeps its copy.
3. `unregister`: the network leaves every page and every scheduled job, and the network list
   records its delete (the name, its folder, when, and where its data went). A person who had chosen
   it in the Network picker sees the installation's network instead: the one a page shows when
   its address names none and its person has chosen none. Nothing sets the installation's
   network (it is Default unless chosen before the old interface's list bar left); deleting the
   network it is makes it the earliest-registered network left.
4. `record`: who, how that was established, when, the name and the folder its data went to,
   in the installation's settings record. No device is contacted, and NetBox is not touched.

A deleted network stays deleted: its Settings page says when it was deleted and where its data
is, with no actions (see [A deleted network's page](settings#deleted)); every write naming it
is refused by name; and the one place the tool makes a network's folder never makes a deleted
network's under `lists/` again, for a page's read or a job's, so a later network of the same
name starts empty. It stays deleted even once its folder under `lists_removed/` is removed: the
network list's record of the delete says so, not the kept folder. A network created again
under the same name is a network again, and the record of the old one's delete goes.

## Where a network's devices come from {#source}

**Inventory source**, on every network's Network tab, says where its devices come from: its own
list on this host, or NetBox, through filters (site, role, tag, status), with the network whose
list its NetBox devices take credentials from, and how often NetBox is read again (60 s to a
day). **Preview the change**, then **Save the source**; **Refresh now** reads NetBox for a
NetBox network at once, as the schedule does anyway.

At rest, a NetBox network's card leads with its counts: the devices loaded, how many NetBox
holds that were skipped, how many loaded with a warning, how many NetBox no longer returns, and
when NetBox was last read. Under them, each in its own group, closed until opened, with its
count:

- **Skipped, not in the inventory**, one group per cause (no management address: no OOB IP and
  no primary IP of either family, IPv4 or IPv6; a platform
  Mercury does not map, no login that resolves), each saying where it is put right, then each
  device with the inventory's own reason. Nothing acts on a skipped device; the rest of the
  network loads as usual.
- **Loaded with a warning**, one group per cause (a role NetBox does not classify, a platform
  taken from the default driver), each device with its warning.
- **No longer in NetBox**: the devices a refresh no longer found for these filters, each with
  its address and since when. They have left the network's inventory, so no list or operation
  offers them, and drift checks, rotation and restore refuse them by name; their saved configs,
  backups and history stay on this host. Each comes back when NetBox returns it again.

1. `check`: the change is checked and previewed. Read: the source as configured and, for NetBox,
   NetBox itself once with the new filters, through the inventory's own fetch: how many devices
   it holds for them, and which would be skipped and why (no address, no platform Mercury
   knows). Sent: nothing anywhere. A filter that is not a NetBox slug, a credential network
   that is not one with its own list, an interval out of bounds, or NetBox with no filter at
   all (every device NetBox holds) is refused, naming it. The confirm carries the preview's
   fingerprint and is refused, naming both, if the source, or a login that moves with it,
   changed since.
2. `logins`: when the network moves between its own list and NetBox, its devices' logins move
   with it. Moving to NetBox, each login the list holds becomes that device's own on
   Credentials, replacing one already there, and the list keeps its copy. Moving back, a login
   changed meanwhile, such as a rotated password, is written into the list's row. Each is read
   back where it was written; if one is missing, the source is put back and the refusal names
   the device. A login is left, with its reason, when the list's row holds none, when this host
   cannot open it, or when another network's device uses the same address. The preview says how
   each device NetBox returned would sign in, and which of the list's devices NetBox did not
   return at their address. No value is shown or recorded.
3. `write`: the network's source file is written.
4. `refresh`: its cached inventory is dropped, and for NetBox read again now, so every page
   shows the new devices.
5. `record`: who, how that was established, when, the network, its new source and the devices
   whose login moved, in the installation's settings record. Nothing is written to NetBox; no device is contacted. A
   network's own list on this host is kept when it moves to NetBox, and read again if it moves
   back.

Renaming a network is not offered: every page finds a network's records by the folder its name
derives, so a rename must move the folder and every record that names the network.

## What a switch does not do

- It contacts no device and changes no configuration.
- It never changes Default's settings, or another network's.
- Becoming standalone deletes nothing: values set here stay, and a group's own choice stands.
