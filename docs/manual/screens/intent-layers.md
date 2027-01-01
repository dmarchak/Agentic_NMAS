# Intent (shared settings)

The network's shared settings: values several devices share, written once. Shared settings are
for the whole network, or for one site, role or tag the inventory gives its devices (NetBox's,
read with the inventory). Each is one file in the network's intent repository
(`layers/network.yml`, `layers/site-<slug>.yml`, `layers/role-<slug>.yml`,
`layers/tag-<slug>.yml`), committed as a device's intent is. The page reads only what is
committed, and it writes nothing.

## How shared settings merge {#merge}

What a template renders for a device, and what a deploy sends, is its shared settings merged,
then the device's own intent: network first, then site, role and tag, then the device, a later
one winning. A section of settings merges setting by setting; a list of named entries (accounts
by name, VLANs by number, SNMP hosts by address) merges entry by entry, so a tag's account joins
the device's own accounts; a single value, or a list of plain values such as the NTP servers,
from later shared settings replaces an earlier one whole. An empty value never replaces one.

Shared settings carry only what several devices can share: never `interfaces` or `routing`,
which describe one device's cabling, and never a secret's value, only its reference. Two shared
settings of one rank (two tags a device carries) that set one value differently cannot be
merged: nothing picks between them, so the devices that take both render nothing until one of
them changes. The page lists each such value above the list, naming both, both values and the
devices. A network with no shared settings renders exactly as before.

## The page {#page}

The shared settings, on the left, are drawn as a stack: a band for each rank in merge order,
Network, Site, Role and Tag, each later band winning over those above it, and Device at the
foot, winning over every layer: each device's own values, on its Configuration tab. Each
shared settings sits in its rank's band with how many devices it reaches and how many values it
sets; a rank with none says so ("No site settings."). The chosen one, on the right: the group
it follows and its devices (the names, or a count that opens to them past twelve), its file and
the commit that last changed it, and a table of its values. **Devices it reaches** counts the
devices whose render takes each value, and names each device that overrides it, by its own
value ("this device") or later shared settings; it opens to the two lists, **Get it** (the
devices whose render takes the value) and **Override it** (each with what overrides it). The secret references the shared settings name are listed with what each
is for; a value is held per device and set on each device's Configuration tab, under Secret
references, which lists the shared settings' references beside the device's own.

When the inventory cannot be read, the page says so and counts no device under any shared
settings: no group is taken from an earlier read. The page re-reads when intent is committed.

Each device's own Configuration tab shows the other side: which shared settings it takes and where
each of its values comes from (see [the device page](device-page#intent)).

## Changing shared settings {#change}

**Edit…** beside a value, **Add a value…** below them and **Add shared settings…** under the
list open the change's form above the list; **Plan the change** plans it for every device the
shared settings reach and draws the plan in place, sending nothing and writing nothing (see
[Plan a shared settings change](fleet-change)).

Below the plan, **Approve and run: canary first** commits the shared settings once and runs the
change, the canary first, then batches, the first failure stopping it (see
[the approval and the run](fleet-change#run)).

You may leave the page while a plan or a run works: **In progress** lists it while it runs and
once it ends (a run paused after its canary amber, waiting for your **Go on**), and opens this
page on it, its card above the list.

## Not yet {#not-yet}

Removing a value comes after a removal's shape is measured on each platform. A stopped run
does not yet raise a Needs attention row, and the run's card does not yet offer Plan again,
Undo or the record: each device's receipt is on its History.
