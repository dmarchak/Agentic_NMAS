# DHCP

The network's DHCP server, Kea: its subnets, every lease it has given, and its reservations,
under Services, the network services Mercury drives; a reservation is a statement of intent, with the leases as the
evidence beside it. The page names its network (`/v2/dhcp?list=<network>`) and draws what the
DHCP reader last read from Kea's Control Agent; it never asks Kea while you look. The reader
reads every five minutes, and the page redraws by itself when Kea's answer changes. Its
heading names the view open, **DHCP · Subnets**, **Leases**, **Reservations** or
**Exclusions**, one tab each.

## What it is for {#what-it-is-for}

Seeing which address a host holds and why: a lease is a fact about a client; a reservation is
a statement of intent. Onboarding by DHCP or ZTP writes a reservation; see
[Onboard a device](onboard).

## Whose Kea {#whose-kea}

A Kea server has one owning network: the network where its connection is set in
[Settings](settings), never a network that inherits it. A network that inherits Kea shows
Default's Kea, and Default owns it. Every change to a Kea, a reservation, a subnet or an
exclusion, and onboarding's ZTP reservations (`dhcp/ztp-reservations.yml`), is recorded in its
owner's repository and published with the owner's remote, so its
history stays in one place whichever network you look from, and deleting a network that only
inherited Kea takes none of it away. A network whose Kea is its own keeps its ZTP
reservations in that Kea's ZTP file, and the ZTP responder serves every network's ZTP
reservations, each from its Kea owner's file.

Changes are made on the owner's DHCP page. On a network that inherits Kea, the page says so
under its heading ("Branch uses Default's Kea"), links to the owner's DHCP page, and draws Kea's
subnets, leases, reservations and exclusions with no Add, Edit, Remove or Exclude. Preview and
Confirm reached there by address are refused, naming both networks ("Branch uses Default's Kea …: a change to it is made on
Default's DHCP page"), and nothing is written. Settings refuses a second network setting the
same Kea as its own, naming the network that already has it.

## The read {#read}

When there is nothing to draw, the sentence under the heading says why, before whose Kea it
is: **The DHCP server has not been read yet** (Mercury reads it every 5 minutes, and the page
fills itself when it has), or **The DHCP server can't be shown** because Kea is not configured
for the network, with a link to the network's Settings › Integrations, where its Kea is set.
When what Mercury last read cannot be read, a red notice says so and nothing is drawn.

Under the counts, the page says which of Kea's services were read (`dhcp4` for IPv4, `dhcp6` for
IPv6), Kea's version, and how old the read is. Each family is read on its own. One that Kea did
not answer is drawn as it was last read, with its error and its age, and never blanks the other.
One that has never been read is said so, never drawn as empty.

## Subnets {#subnets}

The counts lead: how many subnets (IPv4, ZTP's among them, and IPv6), leases and
reservations. **Add a subnet…** opens a card in place for a new one ([how it
works](dhcp-subnet)). Its **For ZTP onboarding** checkbox, unticked by default, adds an IPv4
subnet for devices onboarded by ZTP behind a relay: its reservations are written by Add device,
never on this page, and it carries no gateway or DNS option, so a value in Gateway (3) or DNS
servers (6) is refused at the preview ([how it works](dhcp-subnet#add-for-ztp)). Once Kea runs
it, its line is marked ZTP and Held by Mercury, with **Edit…** and **Remove…**: an edit never
gives it a gateway or a DNS server (D4), and its removal is refused while onboarding holds a
reservation in it, naming how many ([how it works](dhcp-subnet#edit-relayed-ztp)).

One line per subnet, as Kea runs it, answering first how full it is: its prefix, a bar of its
pools' addresses in use, the count ("2 of 101 in use"), and, on a subnet Mercury holds,
**Edit…** and **Remove…**. The bar is red, and the count says "full", only when every pool
address is leased; no other threshold is drawn. A subnet with no pool has no bar and says why
(ZTP's subnet: "no pool: ZTP answers only its reservations"); where the pools' size cannot be
read, the count is the leases alone.

A line opens to the subnet's panel: its **Pools as set**; its **Gateway** (Kea's option 3,
beside the first-hop address intent gives it; for IPv6, the routers intent has advertising on
it); its **DNS** servers ("(global)" when taken from Kea's global level); its **Lease time**
(valid, preferred, renew and rebind; "–" where Kea has none, as IPv4 has no preferred
lifetime); Kea's id for it and how many addresses are reserved in it; and **Held by**: who
writes the subnet, Mercury, ZTP's posture (changed only where onboarding sets it), or Kea's own
file (not yet moved, below). When every subnet has the same holder, the note under the list
says so once ("Every subnet is Mercury's: …") and no panel repeats it.
"The same as Kea's global" says a subnet's times equal the server's; Kea reports a subnet's
times filled in from the global ones, so the page never claims more than that. Where Kea
computes renew and rebind from each lease's own lifetime (`calculate-tee-times`), the cell says
the shares, "renew at 50% · rebind at 80% of each lease", rather than two fixed times.

A client class can carry its own lease time, and it beats the subnet's: the note under the list
names each such class, whom it serves and its lifetimes. `mercury-reserved` serves every client
with a reservation, in every subnet: 7 days (IPv6 preferred 3.5 days), so a reserved host rides
out a week of Kea being down. A pool address takes Kea's global lifetime, 4 hours (IPv6
preferred 2 hours), so a client that leaves frees its address within hours. On the management
(ZTP) subnet every client takes a class's lifetime: a reserved device the reserved class's 7
days, because a lapse there cuts Mercury off the device, and an unreserved one the discovery
classes' 5 minutes. A client learns a new
lifetime at its next renewal, so a change reaches a long-held lease only when it renews. One
host step put these in place (`scripts/host-steps/e19-dhcp-lifetimes.sh`), proving nothing else
moved, as the subnet move below did.

The count is the active leases against the size of the pools. ZTP's subnet, the one this
host is on, is marked ZTP: its pools are the discovery range, so its count is the devices
asking, and beyond them it answers only the reservations onboarding writes. A subnet added for
ZTP behind a relay is marked ZTP too, and its count says what its leases are: "1 reserved, 1
other", the leases a reservation names for their client (onboarding's devices) and the rest.
Never "asking": Onboard devices › Discovered lists only clients on the segment Kea listens on
(the discovery classes match a request with no relay, `giaddr` 0.0.0.0, from a client with no
reservation), so a relayed client is never there.

Under each pool's range is what the pool is for: the description kept with it in Kea (in the
pool's `user-context`), or, for ZTP's discovery pools, the vendor class it serves. A pool on a
subnet Mercury holds that has no description says so, and Edit… adds one: the **Pool
description** field (at most 80 printable characters; empty removes it). The description alone
is a change Kea reloads with, and changes no lease. A pool split by an exclusion keeps its
description on every piece.

Kea's subnets start out written by hand in Kea's own files. Before Mercury first changes one, a
single host step (`scripts/host-steps/c529-step5-subnet-files.sh`, run once on the host) moves
every subnet, each with its reservation file, into Mercury's own files (`nmas/subnets4.json`
and `nmas/subnets6.json` beside Kea's configuration), unchanged, and Kea's files then include
them. It takes a dated copy of Kea's configuration and lease files first, and proves nothing a
client sees changed: Kea's running configuration, every reservation and every lease are read
before and after and must be equal, with Kea's own configuration hash unchanged; otherwise it
puts Kea's files back and says what moved. Each subnet's **Held by** says whether it has run:
a subnet still in Kea's own file reads so.

## Leases {#leases}

Every lease, grouped by subnet. A group is collapsed until opened, and opens by itself when it
has something to look at: an identity holding several leases (a client that asked again and was
given a new address each time), or a lease from the pool to a host that has a reservation for
another address. **Find** matches an address or delegated prefix, MAC, DUID or hostname; **Show** narrows to leases
sharing an identity, those not in the inventory, or those expiring within a day. Either shows a
part and says how much of the whole. ZTP's subnet's line counts the devices asking and names
onboarding's Discovered list; a subnet added for ZTP behind a relay reads "ZTP behind a relay",
its leases counted with how many are reserved ("2 leases, 1 reserved"), and each reserved
lease carries **reserved** in **Kea's lease**, as in any subnet.

A **delegated prefix** (DHCPv6 prefix delegation, IA_PD: a router given a whole prefix to
number its own networks from) is drawn in **Address** with its length, as
`2001:db8:8000:100::/56`, and Find matches it in that form; an address (IPv4, or a DHCPv6 IA_NA
address) is drawn as it is. Release lease… names the prefix with its length, and its checks
look for a reservation of the prefix itself (Kea's `prefixes`), never of its first address.

An IPv4 lease is held by its MAC, an IPv6 lease by its DUID, and an IPv6 lease also shows its
**IAID**, the identifier of the client's address association: a client that asks with a new IAID
each time is given a new address each time, which is how one DUID comes to hold several. A
client that installs its address with no lifetime ("forever", as Linux does for DHCPv6) keeps
using it whatever Kea's lease says, so a lease ending or being shortened changes nothing on the
host. A reservation for the address the host uses is the fix: the host is given that address
every time it asks. A hostname that names a device of
the network links to its page. **Kea's lease** is its lifetime and when it ends. **As the host
holds it** is the client's side, which Kea cannot see: for a host Mercury does not reach it says
"not readable", never blank; reading a managed device's own lease is designed and not built yet.

## Reservations {#reservations}

Each reservation, with what it does now: **in use by it** (a client with its identity holds the
address), **held by another client**, **unmatched** (no client has asked with its identity, and
one under its hostname asked with another, as a host rebuilt with a new MAC does), or **no
request yet**, or **not used** (Kea's `reservations-in-subnet` or `reservations-global` is off
where it would apply, the setting named). A reservation kept at Kea's global level is listed as
its own group and counts in each subnet that turns the global ones on. Reservations Kea keeps in
a hosts database are not in its configuration: the page names the database above the tabs and
counts only the configuration's.

**Add a reservation…** reserves an address for one client in a subnet; each reservation's
**Edit…** changes the client it waits for, its address or its hostname, and **Remove…** takes it
away, saying what survives. Each opens a card in place: the change, its checks by name, what it
does not do, and a confirm with your reason, bound to the preview; the result is read back from
Kea and recorded in the network's repository (`dhcp/reservations.yml`; [how it
works](dhcp-reservation)). **Edit…** is the action for an **unmatched** reservation. ZTP's
reservations are written by onboarding and changed there. A reservation kept at Kea's global
level, written by hand in Kea's own file, is shown and not changed here; one in a subnet
still in Kea's own file is changed once the subnet move above has run.

## Exclusions {#exclusions}

Kea has no excluded-address setting, so exclusions are Mercury's own record
(`dhcp/exclusions.yml`), each range with its reason and where it came from, and Mercury shapes
the pools around them when it writes Kea: you set one range per pool, and Kea is given the
pieces. The tab has two parts:

- **Conflicts**: a static address committed intent assigns to an interface that lies inside a
  pool without being excluded, with the pool, the device and interface that assign it, and
  whether it is leased now; **Exclude <address>…** excludes it. Found from the DHCP reader's
  read of committed intent each run, of every network this Kea serves; an interface in another
  network than the page's is named with it. NetBox's assigned addresses are not compared yet.
- **Exclusions**: each range, its subnet, its reason, its source (who and when) and whether it
  is in a pool ("yes: the pool is split around it", or "outside the pool today; kept out if it
  grows"), with **Remove…**; **Add an exclusion…** above it. "Nothing is excluded." when there
  is none.

A reservation for an excluded address is allowed: a fixed address kept out of the pool. Each
change is previewed and confirmed as a verified person ([how it works](dhcp-exclusion)).
