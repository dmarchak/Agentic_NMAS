# Import into NetBox, or remove

The import writes a device list into NetBox, built from each device's committed saved config: a
region and a site for the list, each device with its interfaces, addresses, prefixes, VLANs
and VRFs (its static routes are said as not imported: a route is not an allocation). Remove deletes what the import created, and only that. Both are
previewed by a dry run against the real NetBox and confirmed once; no device is reached and
nothing in git changes.

![The NetBox import and remove: a dry run reads NetBox and plans every write; the plan's hash is bound to a one-time confirmation; the confirm recomputes the plan and writes only if it is unchanged; every create is tagged nmas-managed and recorded, every update recorded with its before and after; Remove deletes only what is both tagged and recorded, after asking NetBox what each delete takes with it.](diagrams/netbox-import.svg)

## Two conditions for any write {#conditions}

Every write the tool makes to NetBox passes through one of three chokepoints (create, update,
delete), and each refuses unless both hold:

- **The master switch**, `netbox_allow_writes`, is on. It means "this instance may write to
  NetBox at all", is off by default, and is a saved setting (turned on by the "turn NetBox
  writes on with this confirm" box on a NetBox confirm, and off on Settings › Installation ›
  Connections, the NetBox connection card). Turning it on does not approve any operation.
- **The write declares its authority**: the confirmation it stands on. For the import and
  Remove that is the NetBox page's one-time confirmation, by the person who gave it. A write
  that names no authority is refused where it happens.

A dry run is always allowed, because it writes nothing.

## The import: preview {#preview}

1. **Read the list's inventory.** Read: every device in the chosen list (or in every list,
   for import-all), or the one device a device page's NetBox tab names
   ([one device](#one-device)). Sent: nothing. Recorded: nothing. A list with no devices is
   refused, and so is a device the list does not hold, naming both.
2. **Read each device's committed saved config.** Read: the saved config as committed in git, never the
   device. Sent: nothing. Recorded: nothing. A device with no saved config, or one the tool refuses,
   is reported with its reason and not imported.
3. **Run the real import with every write captured.** Read: NetBox, every lookup the real
   import makes (a device's interfaces and their addresses in one read each, kept up to date
   with what the import makes). Sent: nothing to a device, nothing written to NetBox. Recorded: nothing; a
   preview does not overwrite the record of the last real import. Each create is planned with
   a placeholder id, and a shared object is planned once, not once per device. Each update
   reads the object as NetBox holds it first, so the plan says each field it changes with its
   value before and after ("scope_id 3 → 7"), or that it changes nothing. The values are the
   ones the modification record keeps: masked, and a value too long to keep (a config
   context, say) only by its size and digest. This is why the preview count is the executed
   count.
   Then the cables, from LLDP ([cables](#cables)): each one planned as a create, labelled by
   its two ends.
4. **Bind a one-time confirmation to the plan.** Read: nothing. Sent: nothing. Recorded: a
   confirmation held in the tool's memory, bound to a hash of every planned create and update
   and to this operation and list, valid for 5 minutes and usable once.
5. **Draw the preview.** Each create and update by name, the fields each update changes with
   their before and after as the modification record keeps them (masked, a long value by its
   size and digest), the updates that change nothing, what was deliberately not modelled (for
   example addresses in an excluded VRF, `netbox_excluded_vrfs`, and every static route: a
   route is not an allocation, so it stays in intent and the saved config and is never a
   prefix), each LLDP link not made a cable with why, and the gates.

## What a device's record carries {#what-it-carries}

Most of a record comes from the saved config's own lines. Four things come from elsewhere, because
the saved config cannot say them:

- **A leased management address.** An interface that says `ip address dhcp` holds no address
  the saved config can name. For a device onboarded with a DHCP or ZTP address, the import reads the
  address and prefix length that onboarding's Verify recorded from Kea's lease (the committed
  manifest), and puts them on the device's one `dhcp` interface, as its primary address. A
  device with several `dhcp` interfaces outside a VRF is not guessed: no interface gets it. An
  IPv6 lease is never recorded (DHCPv6 is not supported), so only IPv4 is placed this way.
- **The platform of a record it creates.** The device's dialect comes from the inventory,
  never from the config text, and the record gets the platform NetBox already holds for that
  dialect, by the platform map's slug (`cisco-ios-xe`, `cisco-ios`). The config text's reading
  is used only when NetBox holds none. An update never changes a record's platform: NetBox owns
  it.
- **A routed dot1Q subinterface** (`Gi3.10` with `encapsulation dot1Q 10`) is a `virtual`
  interface under its parent, with its addresses, and never an untagged VLAN. Its VLAN, set as
  802.1Q tagged, is the one in a VLAN group scoped to the device's own site. If the site's
  groups hold none (or the token cannot read VLAN groups), no VLAN is set, another site's VLAN
  of the same number is never used, and the preview names the refusal. The interface and its
  addresses are still written.
- **A retired record holding the address.** If a Decommissioning device (a retired one) still
  holds the device's management address, the import says so, naming that record, and its
  preview offers **Free <address> from <record>…** ([below](#free-address)).

## Cables from LLDP {#cables}

A cable is a link that LLDP shows from both of its ends, between two managed devices of the
network. The import never asks a device for its neighbours. It reads LLDP as the
[Topology](topology) reader last stored it: both ends' `lldpRemEntry`, as Prometheus scraped
them, joined into one link per pair of ports.

1. **Read the stored links.** Read: the Topology reader's last read, while it is within its
   promise. Sent: nothing. Recorded: nothing. If it was never read, or is older than its
   promise, no cable is planned. The preview says why. The devices' interfaces and addresses
   are imported as usual.
2. **Choose the links that are cables.** Each link touching a device imported now, whose two
   ends are both managed devices of the network and both report it, is a cable. Every other
   link is reported in the preview, never made. A neighbour that is not a managed device is
   "not a managed device of this network: reported, no cable". A link only one end reports is
   "only edge1 reports it".
3. **Find both ends in NetBox.** An end imported now is its interface as just planned. An end
   imported earlier is found by its device's name at the network's site, and its interface by
   name (LLDP's short form, Gi2, matches GigabitEthernet2). An end NetBox does not hold is
   reported: "import edge2 first", or "edge2's NetBox record has no interface Gi3".
4. **Make the cable** through the same create as every other object. If the link's own cable,
   joining both ends, is already there, it is found and nothing is made. If an end is cabled
   to some other port, no cable is made, and the preview lists the link with why: the port
   is already cabled to that other port, naming both ports and the cable. The import's
   result counts it as a write that did not land for that device, with the same why. When that port's device is
   Decommissioning, it is a retired record's cable: one the tool made, kept by a retirement
   before Retire deleted cables, is taken away by Remove from NetBox… on this page; any
   other (one the tool did not make, or made before it tagged cables) stays until it is
   removed in NetBox. A new cable is labelled by its two ends
   ("edge1 Gi2 to edge2 Gi3"), tagged `nmas-managed` and recorded as created, so Remove can
   take it away again.

Onboarding's and adoption's own NetBox records make no cable. Their confirm is not the
import's preview, so cables come only from an import.

## One device {#one-device}

**Import into NetBox…** on a device page's NetBox tab previews the import of that device alone.
It is how the device's record is brought up to its committed saved config after its intent is
deployed: onboarding records it once, from its first saved config, and a deploy never writes NetBox.
It is the same import, with the same preview, confirmation and records. The differences:

- **Its plan is one device's:** that device's interfaces, addresses, prefixes and VLANs, and the
  cables between it and the network's other managed devices that NetBox already holds. The
  network's region, site and VRF are read, and created only if missing.
- **The confirmation is bound to that one-device plan.** At the confirm, the plan is computed
  again for the same device. A confirm of the whole network with this preview's token computes
  a different plan, and is refused.
- **Its result becomes the network's last import** on the NetBox page ("1 of 1 device(s)
  imported into NetBox …"): the result of that one device, not of the whole network.
- **The device's Needs attention row** ("NetBox holds less than …") clears when the import
  lands. The import wakes the reader that compares the saved configs with NetBox, and it finds NetBox
  holding them.

## Free an address a retired record holds {#free-address}

Retire frees a device record's IP addresses when it sets the record to Decommissioning. A
record retired before Retire did that still holds them. When the import of a device finds
that device's management address on such a record, its preview names the record ("192.0.2.9/30
is held by edge1-retired-21 (NetBox device 21, Decommissioning)") and offers **Free <address>
from <record>…** (here, Free 192.0.2.9 from edge1-retired-21…). It works the same on the NetBox page's import and on a device page's
NetBox tab, and for an IPv4 or an IPv6 address. The import of every network does not offer it:
import the network or the device.

**Preview.** Pressing **Free <address> from <record>…** starts its own preview, in the same
card. It writes nothing.
1. **Read the record.** Read: the NetBox device the import named, by its id. A record that is
   not Decommissioning is refused, naming its status: an address a working record holds is a
   conflict a person resolves. A record that cannot be read is refused too, which is not the
   same as "it holds nothing".
2. **Read its addresses.** Read: every IP address on the record's interfaces. A record that no
   longer holds the address is refused, naming what it holds now. Each address is placed by
   the delete rule Remove and Retire use. An address the tool created (tagged `nmas-managed`
   AND in the created record) is deleted. Any other is unassigned: it stays in NetBox's IPAM,
   assigned to nothing.
3. **Bind a one-time confirmation** to a hash of the writes: the record's primary addresses
   cleared, each delete and each unassign. It is valid for 5 minutes and usable once.
4. **Draw the preview.** Each write by object and id, the record and its status, the address,
   the counts, and the gates.

**Confirm and apply.** **Free <address>** confirms as the verified person. A service or an
unverified caller is refused before anything is read.
1. **The permit box and the master switch**, as for the import.
2. **Hold the network.** One NetBox writer per network: an import or removal running for it
   refuses this, naming who.
3. **The confirmation is consumed**, and the record is read again. If it is no longer
   Decommissioning, or no longer holds the address, the refusal names both, and nothing is
   written. If its addresses changed in any other way, the refusal names both hashes.
4. **Write, as Retire does.** The same code as Retire's NetBox step: the record's primary
   addresses are cleared first (NetBox will not move an address that is a device's primary),
   then each of the tool's addresses is deleted and each other one unassigned. Each write goes
   through the write gate with this confirmation as its authority. Recorded: each update's
   before in the modification record; a deleted address leaves the created record. The record
   itself is kept, Decommissioning, with its name and history.
5. **Read back.** Read: the record's addresses. It must hold none. An address still there is
   named, and the result is not drawn as done.
6. **The result is recorded** in the card's job record: who confirmed it, when, and each address
   deleted or unassigned. It is drawn in place, and read again from the same card. The card
   then offers **Preview the import of <device> again…**: the import is never run by this.

## Set a device's status {#set-status}

A device's NetBox status (Active, Offline, Planned, Staged, Failed, Inventory,
Decommissioning) can be set from its page's NetBox tab, or by a plan the assistant proposes and
a person approves. Nothing else on the record changes, and no device is reached.

**Preview.** Choose the status and press **Set status…**. Its card draws below the record. It
writes nothing.
1. **Read the record.** Read: NetBox's device named exactly as the device. A device the
   network's inventory lacks, a status NetBox does not name, no record, several records of that
   name, or a record that cannot be read is refused, naming which. A record already at that
   status is refused too: there is nothing to write.
2. **Bind a one-time confirmation** to a hash of the write and of the status the record holds
   now. It is valid for 5 minutes and usable once.
3. **Draw the preview.** The write by object and id, the status now and the status set, and the
   gates.

**Confirm and apply.** **Set status** confirms as the verified person. A service or an
unverified caller is refused before anything is read.
1. **The permit box and the master switch**, as for the import.
2. **Hold the network.** One NetBox writer per network: an import or removal running for it
   refuses this, naming who.
3. **The confirmation is consumed**, and the record is read again. If its status changed since
   the preview, the refusal names both hashes and the status now, and nothing is written.
4. **Write.** One PATCH of the record's status, through the write gate with this confirmation
   as its authority. Recorded: the status before, in the modification record.
5. **Read back.** Read: the record. It must hold the status set, or the result says it did not
   land.
6. **The result is recorded** in the card's job record: who confirmed it, when, the status
   before and after, and what NetBox read back. It is drawn in place.

**From a plan.** The assistant may propose a change whose step is **netbox-status** (a device
and a status). The plan's preview runs step 1 above and draws the write; the person approves
the plan once by its hash, and the step reads the record again (refused if it moved), writes
through the same code, and reads back. The master switch must already be on: a plan never turns
it on.

## Set what {{product}} may do with a device {#set-management}

**Observe only** is a device {{product}} reads, saves the configuration of and reports drift on,
and never changes: every deploy, restore, self-healing action and reload refuses it by name.
**Managed** is every other device. The mark is NetBox's, `mercury.management` in the device's
config context, and it is set from the device's NetBox tab. It is offered for a network device
of a network read from NetBox: a network with its own list carries no mark, and a host is never
changed whatever it says. No plan and no AI step sets it.

**Preview.** Choose **Managed** or **Observe only** and press **Set management…**. It writes
nothing.
1. **Read the record.** Read: NetBox's device named exactly as the device, with its rendered
   config context. No record, several, one that cannot be read, or a device already so marked is
   refused, naming which.
2. **Bind a one-time confirmation** to a hash of the write, which holds the whole of the
   device's own local config context data: its other keys are sent back as they are.
3. **Draw the preview.** The write, what {{product}} may do with the device afterwards, and where
   the mark now comes from. When a config context NetBox assigns (by site, role or tag) gives
   it, the preview says the device's own mark wins over that one, for this device alone.

**Confirm and apply.** **Set management** confirms as the verified person, as Set status does:
the permit box and the master switch, one NetBox writer per network, the confirmation consumed
and the record read again. A mark or any other key of that data changed since the preview is
refused, and nothing is written.
1. **Write.** One PATCH of the record's local config context data, through the write gate.
   Recorded: that data as it was, in the modification record.
2. **Read back.** Read: the record, as NetBox renders it, and the network's inventory, so the
   mark is in force when the result is drawn. An inventory that could not be read again is said
   as **set, not in force yet**, never as done.

## Plan a device {#plan-device}

The import builds records from saved configs, so it cannot make one for a device {{product}} has
never read. **Plan a device…**, on each network's row of the [NetBox page](netbox), makes that
record: a **Planned** device with its site, role, type and platform. It reaches no device, so it
also serves a platform {{product}} has no driver for. Add device's **Out-of-band (console)** links
here when NetBox holds no device by the name you gave.

**The form.** Read: the sites, roles, manufacturers, models and platforms NetBox holds. Nothing is
written. Site, role and platform are chosen from those; the network's own site, and the roles
Router, Switch and Firewall, are offered as new when NetBox has none. A manufacturer or a model may
be typed, and one NetBox does not hold is made with the record. A role with no kind set says so:
its `mercury_kind` in NetBox is what tells {{product}} a switch from a router. The management address, with its prefix length (IPv4 or IPv6), and its interface are optional, as the
platform is. A network whose inventory is NetBox shows the device only once it has an address.

**Preview.** Press **Preview this device…**. It writes nothing.
1. **Read what it needs.** Read: every device by that exact name, and every address object at the
   address given. A name NetBox holds already, whatever its status, an empty field, and an address
   another device holds are each refused, naming both.
2. **Run the write dry.** Every object the record needs and NetBox lacks is drawn as its own line.
3. **Bind a one-time confirmation** to a hash of those writes.

**Confirm and apply.** **Plan <device>** confirms as the verified person, as Set status does: the
permit box and the master switch, one NetBox writer per network, the confirmation consumed, and
NetBox read again. Anything that changed what would be written is refused.
1. **Write.** The site, manufacturer, model and role that were missing, then the record, then its
   interface, address and primary address, through the write gate. Recorded: each object created,
   tagged and kept as {{product}}'s.
2. **Read back.** Read: the record by its name, with its address. A network whose inventory is
   NetBox reads it again at once, and the result says whether it now holds the device.

A write that stops part-way says what it made. With no record yet, previewing it again finishes
it; with the record there and its address not, **Plan its address…** does.

**From a plan.** When something is not in NetBox, the assistant may propose a change whose step
is **netbox-device** (the name, site, role, manufacturer and model, and optionally the platform
and the address with its interface). The plan's preview runs the two preview steps above and
draws what the write makes; the person approves the plan once by its hash, and the step reads
again (refused, naming both hashes, if anything moved, such as a device of that name made
since), writes through the same code, and reads back. The master switch must already be on: a
plan never turns it on. The modification record's authority names the plan's run, and for a
plan the assistant proposed, who asked for it.

Cabling its console port is still done on its page in NetBox.

## Plan a device's address {#plan-address}

A device being onboarded through its console takes its management address from its **Planned**
record in NetBox. When that record has none, the onboarding's review offers to plan one, so
nobody has to open NetBox to finish the job. The device is not reached.

**What is offered.** The review follows the record's cable in NetBox to the interface at its
other end, takes that interface's prefix from committed intent, and offers the one address on it
that neither intent nor NetBox holds. A switch's goes on `Vlan1`, a router's on its cabled port.
When no cable leads to a known prefix, or the prefix has no free address or more than one, the
review says which, offers none, and you type the address with its prefix length (IPv4 or IPv6)
and the interface.

**Preview.** Press **Plan this address…**. It writes nothing.
1. **Read the record and the address.** Read: NetBox's device named exactly as the device, and
   every address object at that address. No record, several, a status other than Planned, a
   primary address already set, and an address another device holds are each refused, naming
   both.
2. **Run the write dry.** The interface is created only if the record has none by that name; an
   address NetBox holds unassigned is used, never made twice.
3. **Bind a one-time confirmation** to a hash of those writes, and draw them, object by object.

**Confirm and apply.** **Plan this address** confirms as the verified person, as Set status does:
the permit box and the master switch, one NetBox writer per network, the confirmation consumed,
and the record and the address read again. Anything that changed what would be written is
refused, and nothing is written.
1. **Write.** The interface, the address on it, and the record's primary address, in that order,
   through the write gate. Recorded: each object created, tagged and kept as {{product}}'s, so
   retiring the device frees it.
2. **Read back.** Read: the record. Its primary must be the address planned. A write that stopped
   part-way is said as partly planned, with what was written; previewing it again finishes it.

Then press **Review again** on the onboarding. An address for a device already working is not
planned here: it is the device's own, and the import reads it.

**From a plan.** The assistant may propose a change whose step is **netbox-address** (the
device, the address with its prefix length, and the interface), for a Planned record without
one. The plan's preview runs the preview steps above; the person approves the plan once by its
hash, and the step reads again (refused if the record or the address moved), writes through the
same code, and reads back. The master switch must already be on: a plan never turns it on.

## The import: confirm and apply {#apply}

1. **The permit box, if ticked.** Recorded: `netbox_allow_writes` turned on, as a saved
   setting, and who turned it on and with which confirm, in the installation's settings
   record. This is the only thing the box does. [Verify](onboard) and [Adopt](adopt) draw the
   same box, so a fresh install's first device can be brought in.
2. **The master switch** is checked. If it is off, the confirm is refused and nothing is
   written.
3. **The confirmation is consumed.** It is spent whether or not it is valid, so it can never
   be replayed. A refusal says which case it was: already used, expired (with its times), or
   not one this server issued (the server restarted since the preview).
4. **The plan is computed again** with a second dry run, and its hash compared with the one
   confirmed. If NetBox changed in between, nothing is written: preview again.
5. **The import runs** in the background, shown on the in-flight panel. Read: NetBox. Sent:
   nothing to a device. Recorded: in NetBox, the region, site, config template and list VRF,
   then each device one after another (devices share objects that are created on first use,
   so they are written in order). Each write carries the person who confirmed and the
   confirmation it stands on.
6. **The result is recorded** as the list's import record, which the NetBox page's network row draws:
   devices created and updated, every write that did not land (`complete` is false if any),
   what was skipped, and the notes (for example a site the tool did not create, which it uses
   and does not move). The import's own record (its job, kept by the NetBox page) names who
   confirmed it and when it started and ended, and History's timeline draws it from there, as
   a **NetBox** row on the network's timeline, never another's.

Each prefix is placed at the site of the device it is seen on: that device's NetBox record's
own site (a record planned in another site keeps it, and its prefixes go there), else the
list's. NetBox 4.2 and later hold a prefix's site as its scope. NetBox answers each write with
the prefix as stored, and a prefix stored without the site sent is a write that did not land,
named with both values. A prefix the tool created that has no site yet (those created before
2026-10-16 were stored without one) is given that site by the next import, previewed as an
update that changes `scope_id, scope_type`. A prefix a
person made, or one already placed elsewhere, is never moved.

A prefix seen on an SVI (`Vlan10`) or a subinterface (`encapsulation dot1Q 10`) carries that
VLAN, IPv4 and IPv6 alike, found as the interface's own VLAN is: an SVI's at the network's
site, a subinterface's in its device's site's VLAN group. A VLAN the import cannot place is
named in the preview, as above, and the prefix is made without one. A prefix the tool already
holds with no VLAN is given it by the next import, recorded with its before; one a person made,
or one with a VLAN set, is never changed.

## What each write records {#records}

Four records, each answering one question, kept apart so that none can be read as another:

- **Created** (`netbox_created_ids.json`): every object the tool created, per list, with who
  and on what authority. Every object created on a taggable endpoint (regions, sites, devices,
  interfaces, VRFs, prefixes, VLANs, addresses, tunnels) also carries the tag `nmas-managed`.
  A create whose tag cannot be ensured is refused, because an untagged object is one Remove
  can never act on.
- **Modified** (`netbox_modified.json`): every update, with each changed field's value before
  and after, masked, with who and on what authority. An update that changes nothing records
  nothing; one whose before-state could not be read is recorded as unknown. An update never
  tags an object and never makes it removable.
- **Adopted** (`netbox_adopted.json`): objects that already existed when a device was
  [adopted](adopt). Written by adoption, never by the import, and never removable.
- **Removed** (`netbox_removals.jsonl`): every Remove, what it deleted, left alone and could
  not delete, and who; and every [Stop tracking](#stop-tracking), with each entry it forgot.
  History's timeline draws each as a **NetBox** row of its network, in the words its result
  is drawn in here.

Each of the four can be moved to the records database (Settings › Installation › Connections,
Record stores; see [The records database](records-database#move)): created, modified and
adopted as documents, removals as a log of lines. Once moved, it is kept there, and the file
named above is kept read-only for a release.

## Remove: preview {#remove-preview}

1. **Read what the tool created for this list.** Read: the created record. Sent: nothing.
   Recorded: nothing. If it holds nothing, nothing is safe to remove, and the preview says
   that objects created before the record existed must be removed in NetBox.
2. **Read each recorded object from NetBox**, innermost first (tunnels, addresses, prefixes,
   VLANs, interfaces, devices, VRFs, sites, regions). Read: the object by id. Sent: nothing.
   Recorded: nothing. Each lands in one place:
   - *could not be read*: not gone, so neither deleted nor forgotten, and the preview cannot
     be confirmed;
   - *already gone* (NetBox answered 404): named; only a real Remove drops it from the record;
   - *no `nmas-managed` tag*: left alone, treated as a person's;
   - *tagged and recorded*: planned for deletion.
3. **Ask NetBox what each delete takes with it.** Read: the objects that hang off each planned
   delete. Sent: nothing. Recorded: nothing. NetBox deletes some objects with their parent
   (an interface takes its addresses; a device takes its interfaces). The preview names each,
   and names in capitals any the tool did NOT create. For a type whose behaviour has not been
   measured (tunnels, prefixes, VLANs, VRFs, sites, regions), or a question NetBox did not
   answer, it says so, which is not the same as nothing.
4. **Bind a one-time confirmation** to a hash of the planned deletes, as for the import.
5. **Offer Remove only when every answer is in.** Remove is offered only when every recorded
   object was read, and what NetBox takes with each planned delete was established. Otherwise
   the card says **Remove is not offered**, with the comparison and both sides of it: for
   example, "what NetBox's database takes with each of the 4 delete(s) must be established,
   and 1 answer(s) could not be: ipam/prefixes: what a delete takes with it has not been
   measured on this NetBox". **Read again** previews the removal anew. A confirm sent without
   the card is refused the same way, and nothing is deleted. **Stop tracking instead…** stays
   offered: it deletes nothing. A check that did not establish its answer reads **not
   established**.

## Remove: confirm and apply {#remove-apply}

The permit box, the master switch, the confirmation and the recomputed plan work as for the
import. Then each planned object is deleted, in order. A deleted object, and one NetBox says
is already gone, is dropped from the created record; a delete NetBox refuses is named with its
reason and stays recorded. Then NetBox is **read back**: each object deleted, and each one
the confirmed preview said would go with them, read by id. The result counts them (gone, still
there, not read), and is never green while one is still there or not read; each is named,
deleted or taken. A read by id cannot see an object NetBox took beyond the relationships the
tool has measured (an interface's addresses, a device's interfaces), and the result says so.
The removal is written to the removal record, read-back included, and drawn from it, so
it can be read again from the NetBox page (a network's recorded removals).

The Remove card has a second choice, **Stop tracking instead…**, which deletes nothing: see
the next section. Its third is **Close**, which leaves NetBox and the tool's records as they
are.

## Stop tracking {#stop-tracking}

Stop tracking deletes nothing in NetBox. The tool forgets the objects it created for the
network: they stay in NetBox with their `nmas-managed` tag, but no longer in the created
record, and Remove can never act on them again, because removal needs both. It writes the
tool's own record, never NetBox, so the master switch and a NetBox authority are not among its
gates. The confirmation, the re-read and the verified person are.

**Preview.** Pressing **Stop tracking instead…** on a Remove card starts its own preview.
1. **Read what the tool created for this network.** Read: the created record
   (`netbox_created_ids.json`), this network's entries only. Sent: nothing; NetBox is not asked.
   Recorded: nothing. A record that cannot be read refuses the preview, which is not the same
   as "it holds nothing". If it holds nothing, the preview says there is nothing to forget and
   offers no confirm.
2. **Bind a one-time confirmation** to a hash of exactly those entries, valid for 5 minutes and
   usable once.
3. **Draw the preview.** The count, and the counts by type. Each object by type, id and name,
   collapsed under its count when there are more than 20. Where the data survives (NetBox keeps
   every object, and the removal record keeps each entry forgotten). That nothing the tool can
   do afterwards takes it back: a later import finds these objects in NetBox and updates them,
   and an update never records an object as created. That the network's last import result is
   cleared from this page.

**Confirm and apply.** **Stop tracking** confirms as the verified person; a service or an
unverified caller is refused before anything is read.
1. **Hold the network.** One NetBox writer per network: an import or removal running for it
   refuses this, naming who, and nothing changes.
2. **The confirmation is consumed**, as for the import.
3. **The record is read again** and hashed. If it changed since the preview (an import recorded
   another object, say), the refusal names both hashes and the count now, and nothing is
   forgotten: preview again.
4. **Forget exactly the confirmed entries.** Recorded: the created record drops those entries
   and no others, so an entry added since the preview stays. The network's last import result
   is cleared.
5. **The result is recorded** in the removal record as a stop-tracking removal, with who, when
   and each entry forgotten, and drawn from it: on the card, and later under the network's
   Removals.

## What the import and Remove do not do {#not}

- The import deletes nothing. Remove is its own operation.
- Stop tracking deletes nothing and sends nothing to NetBox; it changes only the tool's
  created record, and cannot be taken back from the tool.
- Neither reaches a device: everything is built from committed saved configs, and cables from LLDP
  as the Topology reader last stored it.
- The import never invents a neighbour: a link to a device that is not managed, or that only
  one end reports, is reported and never made a cable.
- Nothing the tool only updated or adopted is ever deleted: Remove needs an object the tool
  created and tagged.
- Remove never deletes the `nmas-managed` tag itself, or every object carrying it would become
  unremovable.
- Deleting a network never deletes NetBox objects: Settings' Delete this network… refuses a
  network that still owns recorded objects, naming them, until they are removed here.
- The confirm checks that NetBox has not changed the planned writes. What NetBox would take
  with a delete is asked at the preview, not again at the confirm.
