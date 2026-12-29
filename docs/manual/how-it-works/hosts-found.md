# Add the hosts found to NetBox

Mercury already reads where every end host is: each switch's MAC table, ARP and IPv6
neighbours, the DHCP leases, and the hosts each SDN controller has learned. The **Hosts found**
card compares those hosts with the end hosts NetBox holds, and adds the
missing ones for you, so nobody types them in. Mercury never signs in to a host or manages one:
NetBox only records that it is there, and on which port. A switch that an operation (a deploy,
say) is holding is not asked while it is held: the hosts last seen on it keep that place.

The card is on [SDN › Apps](sdn#apps) for a network with an SDN controller, and on
the [NetBox](netbox) page for one without. It is drawn only where the network's devices
come from NetBox.

![Adding the hosts found to NetBox: Mercury reads NetBox's records and where each host is seen; it plans each new host by its MAC, and you tick and name them; you confirm, bound to the hash of exactly that; both sides are read again, and a host that moved since stops the write and is named; each host is then written to NetBox in turn, and a host that fails part-way is removed again; the run is recorded on History. Nothing is sent to a switch, a controller or a host.](diagrams/hosts-found.svg)

## The steps

1. `read`: Mercury reads the network's records from NetBox (its devices, interfaces, cables,
   addresses and prefixes) and where each host was last seen. Both are reads, and they run in the
   background: the card says **Reading NetBox…** until the preview replaces it.
2. `plan`: each new host, matched by its MAC, becomes what the preview draws. You choose which to
   add and what to call them. Each change draws the preview again, with the hash of exactly that.
3. `confirm`: you confirm, as yourself. Both sides are read again first. If a host has moved to
   another port, or NetBox has changed, nothing is written and the card says what moved.
4. `write`: the hosts are written one after another. A host that fails part-way has what was made
   for it removed again, so NetBox never holds half a host, and the others are still added.
5. `record`: the run is on [History](history) with who confirmed it and what became of each host.
   Each object is also kept in Mercury's record of what it created.

## The groups on the card {#groups}

The card compares again every five minutes, and at once after a NetBox write made through
Mercury. It leads with how many hosts are not in NetBox; each group opens on its own, and the
search box finds a host by its name, its maker, its MAC, its address or its switch.

| Group | What it means |
|---|---|
| New | The host is on a port of yours, and NetBox has no end host with its MAC |
| Moved | NetBox has the host on another port than the one it is seen on |
| Conflicts with NetBox | The port is cabled to something else in NetBox, or the address is another end host's |
| Can't place | NetBox has no switch, or no interface, that matches where the host is seen |
| Not seen lately | No read has seen the host within the network's endpoint limit (24 hours unless you change it). Nothing is deleted: time alone never changes NetBox |
| Already in NetBox | The host is on the port NetBox has |
| Left out | A device's own MAC, a gateway address routers share, a port that leads to another device, or a port with more than three MACs, which is likely a switch or an access point |

## The preview {#preview}

**Add <N hosts> to NetBox…** draws one row a host, ticked, with the name it would get and everything
it becomes:

- **A device** with the role End host, tagged `mercury-end-host`, at its switch's site. It gets no
  platform and no primary address, and Mercury's inventory leaves the tag out, so it never joins
  your devices.
- **An interface**, `eth0`, with the host's MAC. From NetBox 4.2 a MAC is a record of its own;
  before that it is the interface's own field, and the preview says so.
- **Its addresses**, IPv4 and IPv6, each with the length of the NetBox prefix that holds it. With
  no such prefix it is a /32 or a /128, and the row says so. A link-local address is shown on the
  card and never written. An address NetBox already holds, given to nothing, is given to the host.
- **A cable** to its switch port. When several hosts share a port (a phone with a PC behind it)
  none of them gets one, because a port in NetBox takes one cable.

The proposed name is the one the host's DHCP lease gives. When there is none, or it is taken, the
name is the maker of its network card and its MAC, such as `dell-f48e38000003`. The maker comes
from IEEE's public registry, which Mercury carries with it, so no MAC is sent anywhere to be
looked up. A MAC the registry does not list, and one a phone or laptop made up for itself, gives
`host-` and the MAC. Type another name, or untick the host, before you confirm. One confirm adds at
most 100 hosts.

A host whose address NetBox has on another device is not offered, and the preview says which.

## The confirm {#confirm}

Confirming writes to NetBox, so it needs a verified person with the approve right. If NetBox
writes are off, the confirm offers to turn them on. The preview's token lasts five minutes; after
that, preview again.

If NetBox answers 403 for MAC addresses, the preview stops and says so: in NetBox, give the user
of Mercury's token view and add on **MAC address**. Moving a host's cable needs change on
**Cable**: without it NetBox refuses the change, and the result says so.

## The result {#write}

Each host reads as added or failed, with NetBox's own words for a failure. On SDN › Apps, **Export
from NetBox next** takes you to the [NSOT export](nsot-export) card: commit the export, and SDN's apps and
policies know the new hosts.

## A host that moved {#moved}

**Update its cable…** beside a moved host previews that one change: its cable goes from the port
NetBox has to the port it is seen on. The cable as it was is kept in Mercury's record of NetBox
changes. A host with no cable in NetBox gets one.
