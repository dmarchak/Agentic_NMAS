# Change an SDN switch's flows, and respond to a threat

Every flow and meter Mercury adds, edits or removes on an SDN switch goes one way, whether you
asked for it on [SDN › Flows](sdn#flows) (**Add flow…**, **Edit…**, **Remove…**) or confirmed a
response on [SDN › Responses](sdn#responses). Mercury talks to the switch only through its
controller; nothing logs in to the switch.

![A change to an SDN switch's flows, a person's or a response's: the plan reads the switch's flow table through its controller, checks OpenFlow 1.3's match prerequisites and refuses before any request exists, and renders the exact REST requests and the undo of each; you confirm, bound to their hash; holding the switch, the plan is made again and a moved hash sends nothing; each request is sent through the controller; Verify reads the table back, a meter's counters twice; a failed request or check rolls back what landed, newest first, and reads the table back; the run is recorded in the network's flow intent, and History shows it.](diagrams/sdn-flows.svg)

## What each change is

- **Add**: one flow, with Mercury's cookie (Mercury sets it). A flow already at the same table,
  priority and match is refused: OpenFlow would replace it without a word, so edit or remove
  that one instead.
- **Edit** (Mercury's own flows only): new actions are a **modify-strict**, the flow's match,
  priority, cookie and timeouts unchanged. A change of its match, priority or table, or of its
  timeouts (OpenFlow 1.3 keeps a flow's timeouts on a modify), is a **delete-strict** of the old
  flow and an **add** of the new one, as one operation; the preview says so, and a rollback puts
  the old flow back.
- **Remove**: a **delete-strict** by the flow's table, priority, match and its whole cookie,
  never a wildcard. The table-miss flow (priority 0, matching everything) needs
  `remove table-miss` typed: without it the switch stops asking its controller about new
  traffic. Removing a flow of the controller's own warns that a reactive application may install
  it again on the next matching packet.
- **A meter**: one meter, its bands checked against the switch's meter features (how many bands
  it allows, which band types, kbps or packets a second, a burst). A meter a flow still points at
  is not removed.

**OpenFlow 1.3's match prerequisites are checked first.** A field without the field it needs is
refused, naming both: `tcp_dst` needs `ip_proto` 6, `udp_dst` 17, an `ipv4_*` field `eth_type`
0x0800, an `ipv6_*` field 0x86dd, ARP's fields 0x0806, ICMPv4's `ip_proto` 1 and ICMPv6's 58, and
the rest of the specification's table. An address of the wrong family is refused too.

**Then the switch's own tables.** Open vSwitch takes any flow in table 0; a hardware switch may
keep table 0 for its own pipeline and hold only some fields in hardware. Mercury reads what each
of the switch's tables accepts and refuses a flow its table cannot hold, naming what was refused
and the table that takes it: "table 0 takes no APPLY_ACTIONS instruction. Table 100 takes it".
Set **Table** to that one and preview again. A switch that does not describe its tables is not
checked this way; the flow is read back after it is sent, as every flow is.

**No flow may touch what the network depends on, whoever writes it** (the protected set; a
person's flow here, a response, a re-apply alike). The plan refuses, naming the change, what it
compared and where NetBox says it:
- a flow covering the controller's channel: LLDP, the controller's addresses, OpenFlow's port;
- a flow meeting a **protected class**: traffic between management addresses (the prefixes
  holding the devices' management addresses), each switch's channel to its controller (the
  `openflow` Service), a Service tagged `mercury-protected` (DNS or DHCP, say), or a class the
  config context's `mercury.protected_flows` declares. A field the flow leaves unset meets every
  value, so `in_port=3` alone meets them all; a removal is refused only for a flow that names
  the class's own addresses or ports;
- a flow naming a protected port (by NetBox's `openflow_port`) or VLAN.

A class's owners (named in it) may write it. The writer is the code's, never the page's: a
response's and a re-apply's writer is `response`, and a flow sent from this page is a person's
whatever its request carries. **A response meets DNS's and DHCP's classes by its nature** (it
drops one source's address, every protocol), so it is refused on a network whose classes do not
name `response` among their owners. Naming it there is the network's decision. A response's
preview then says, for each class, which of the network's own flows serving it sit above it in
its table and take what they match first (a DNS punt on the host's port, say), and that the
class's packets those flows do not match are the response's; on an ArubaOS-Switch, whose DNS and
DHCP flows sit in table 200, past table 0, it says no flow of the class sits above it. The set
comes from the network's committed NSOT
export, or from NetBox read now; its hash is bound with the requests', so a NetBox change between
the preview and the confirm sends nothing. A network whose devices are not NetBox's guards the
controller's channel only, and the preview says so.

A refusal by the protected set is recorded for a verified person, at the preview or at the
confirm: who pressed and how they were verified, the switch, what was asked, and each
protected class, protected port or VLAN, or the controller's channel that refused it. The card
says "This refusal is recorded in History" and links it. It is a row on History under SDN flow
operations, and Activity › Export counts it under protected-flow refusals. A preview needs no
sign-in, so a press by someone not signed in is refused the same way, and it is not recorded:
the card says "This refusal is not recorded: a refusal's record is made for a verified person,
and this request is not one. Sign in, and a refusal like this one is recorded in History."
Any other refusal, such as a missing prerequisite, is drawn on the card and not recorded. A
response AUTO decided on and the protected set refused is kept with the response instead, on
SDN › Responses.

## The steps

1. `plan`: Mercury reads the switch's flow table (and its meters where a change touches one)
   through the controller, checks the change, and renders **exactly these requests**: the method,
   the path and the body the controller is sent, each with its undo. A refusal says what it
   compared, and nothing is sent.
2. `hash`: you confirm as yourself, with **Send N request(s) to <connection>** (a verified
   person's), bound to the requests' hash and to the flows they touch as
   they were read. At the apply the plan is made again; if the switch's table or the requests
   moved, nothing is sent and both hashes are named.
3. `hold`: the switch is held, so one change at a time reaches it; a second is refused, naming
   who holds it.
4. `send`: each request is sent through the controller, exactly as rendered. The controller's
   answer says the request was sent, not that the switch installed it.
5. `verify`: the table is read back (a few times, half a second apart): each flow added or edited
   is there with its cookie, match, priority, actions and hard timeout; each removed flow is
   gone; each meter is there with its band, or gone. A meter's band is then counted twice a few
   seconds apart: its drop count rising while traffic matches shows the limit working; a drop
   flow's packets are counted the same way. These counters are reported, never a failure: the
   traffic may simply not be flowing. **Testing traffic between the hosts is yours**: Verify
   checks installation and counters, and a probe that sends test traffic is registered for later.
6. `rollback`: a request the controller refused, or a check that failed, sends the undo of each
   request that landed, newest first, then reads the table back and says what came back. The
   card reads amber, naming the check and both values.
7. `record`: the network's flow intent keeps each flow Mercury added (its expected match and
   actions), edited, or removed, each meter, and the whole run: who confirmed it (or AUTO, with
   its reason), the requests and their hash, each answer, Verify's checks and the outcome.
   History shows it under SDN flow operations, collections and refusals.

## A response to a threat

A detection (a scan, a flood or an unauthorised flow) is answered by an action from the
response catalogue, chosen in code: **drop the source** (one flow dropping the source's packets,
risk low), **rate-limit the source** (one meter with a single drop band, and a flow through it
for every host the controller's topology lists, other than the source, so the meter caps all
the source's traffic on that switch: each host sent out of its own port when it hangs on the
switch, else out of the first link toward its switch; the scan's target first; the switch's
live flows give the ports only when the topology cannot be read, since a scan's own flows
expire within seconds; a host the topology cannot place, or one it does not list yet, is not
metered, and the preview names each under What will not happen, with the fact that only the
source's IPv4 traffic is metered; risk low), or **remove the unauthorised flow**
(delete-strict, and Mercury's own flow put back where it displaced one, for the time its hard
timeout has left, never its whole timeout again, and not at all once it has expired; risk
medium). A drop's or a rate limit's flows go in table 0 under the lowest flow there that serves
a protected class the source's match meets, and above every other flow below it that could take
the same packets: on an Arista whose forwarding is at 1000 and whose DHCP flows start at 1100,
at 1010; on an Open vSwitch server whose forwarding is in table 2, at 300. A flow above it that
serves no class (a drop of DNS over TCP at 1200, say) keeps taking what it matches, and the
preview names each such flow. Where no priority fits under a class's flows, it sits above them,
and the preview says that class's flows are not above it. Whether it may meet those classes at
all is their owners' (above).
Every flow a
response adds carries a hard timeout (600 seconds unless you set another in the preview, at most
the network's ceiling), so a mistaken response expires by itself; its meter is removed by Mercury
once those flows have expired. A drop or a rate limit acts on the detection's source; a
flood's comes from its port ([Where a port's source comes from](#port-source), below).

The action proposed is the rule's default in the network's **response policy** (SDN ›
Responses, the rules), chosen in code, unless an AI classification proposed another (below).
The policy also limits which actions each rule may take on the network: a preview or a confirm
of any other is refused, naming the action, the rule and what is allowed. When **a person
confirms** each response (the default), a response waits for you on SDN › Responses. In **AUTO**, which a person turns on for
one network with a reason and an expiry, the loop applies only actions within the allowed risk,
each recorded as autonomous with that reason and with who chose the action. Until Mercury is
cleared for production use, AUTO is turned on only on a network marked **lab** (its
stage, on Settings › Integrations › SDN controllers), and on each pass the loop checks the stage
again: a network not marked lab, or whose stage cannot be read, gets no unattended action, and
every response waits for you. **AUTO never acts on an inferred source:** a drop or a rate limit
runs unattended only on a source the flows themselves name. A detection whose source came from
the controller's topology ([below](#port-source)), or that names no single source (several hosts
on its port, or a topology not read when it fired, so the source would be looked up or chosen),
always waits for you, whatever the allowed risk, saying "the source was inferred from the
topology: a person confirms it" with the comparison it made: AUTO applies only a source the flows
themselves name, the flows entering that port name none, and where the source came from. It is a
row of Needs attention like any response awaiting you, and Mercury refuses an unattended confirm
of such a source too, sending nothing. **A source NetBox declares is not inferred:** where the
topology names one host on the port, and the network's committed NSOT export records exactly
one end host interface cabled to that switch's port (its datapath id and OpenFlow number),
holding the source's address and, where both know it, the same MAC, AUTO acts on it, its record
saying "NetBox declares it" with the host, the interface and the port. Two records made apart
agree, so a fabric whose flows match MAC addresses only can still respond unattended. Anything
else, or an export that cannot be read, waits for you as above. **When AUTO cannot preview its response** (the switch
is no longer on the controller, the connection is gone, the plan refused), nothing is sent and
the response waits for you as when a person confirms each one, its card saying "AUTO could not preview <action>: <why>"
and its Needs attention row naming that failure and that AUTO sent nothing; it clears when you
confirm the response or dismiss it. **When AUTO's confirm is refused before anything is sent**
(between its preview and its confirm the response policy or the connection was saved, the
switch left the controller, the switch's table changed so the plan's hash moved, or another
operation holds the switch), it is the same: nothing is sent, the response waits for you, its
card saying "AUTO could not confirm <action>: <the refusal>" in the refusal's own words, and its
Needs attention row naming it. A confirm whose requests reached the controller is not this: it
stays AUTO's response (verified, rolled back, or its rollback failed), and its log line says
which. Every response,
AUTO's or yours, writes one line to the loop's log: who applied which action on which switch,
the operation, and the resulting entries as Verify read them back.

### Where a port's source comes from {#port-source}

A flood, and High packet rate, judge a port, not a source, and only the traffic the port
**receives**: what its attached host sends into the switch, the source's side, which is where
a response acts. A port's outgoing traffic is not judged, so a flood is seen at the port it
enters by, never at the victim's port it leaves by: the victim is named as the flood's
destination wherever the flows entering the port name it (a choice, recorded: judging both directions would add a second
detection of one flood, at a port no response acts on). Their source is
the one address the flows entering that port name. Where those flows name none (they match MAC
addresses only, as the controller's application installs them after a ping), **the detection
names the host the controller's topology lists on that port** (the SDN reader's stored read of
the controller's hosts and links), by its address: its first IPv4 address, else its first IPv6
address that is not link-local. The detection says how ("from the controller's topology: the one
host on port 2, 192.0.2.2 (00:00:00:00:00:02)"), and both the card and the AI classification
read it, so the AI may propose acting on that host. A host listed there with no address to
match (only a link-local one, say) beside one with an address does not count against it, and is
named. When the topology cannot resolve the port to exactly one host, the source stays unnamed
and the detection says why:

- **several hosts** on the port: each is named with its address and MAC, and the card offers a
  **source** picker beside Preview, limited to those hosts. The preview is built for the host
  you choose (its address is in the requests the confirm's hash binds, and the preview says
  "chosen from the N hosts the controller's topology lists on port P: …"); a host that is not one
  of them is refused, naming it and the hosts listed, at the preview and again at the confirm,
  and the AI may name the hosts but never proposes one as the source;
- **no host** on the port, **no address to match**, or the port is **a link to another switch**
  (the source is not attached there; the switch it enters by names it): there is no host to
  choose, so the card says why and offers no Preview; dismiss it with a reason;
- **the topology could not be read** when it fired (not read yet, older than the SDN reader's
  promise, or the controller offering no topology): the preview looks the host up in the
  controller's topology again when you press it, and is refused saying why if it still cannot.

The source is matched in one family: a host named by its IPv4 address is dropped or rate-limited
by that address, so the same host's IPv6 traffic is not matched (and a host named by an IPv6
address keeps its IPv4 traffic and any other IPv6 address). **The preview says so under What
will not happen**, for a drop as for a rate limit, and names the host's other addresses as the
controller's topology lists them when you press Preview ("The controller's topology lists this
host (00:00:00:00:00:01) with the addresses 2001:db8:8::1, fe80::200:ff:fe00:1 (link-local):
traffic from them is not dropped by this response"). Where it cannot name them it says which:
the topology lists the host with no other address (it lists only addresses it has seen the host
send from), does not list the host, or could not be read, with why.

### A threat already answered {#already-mitigated}

A response does not stop a detection at once: a scan's sightings stay in its window (60 seconds
by default) after its source is dropped or rate-limited, so the same scan can fire again while
the response is working. **A detection that fires again while one of Mercury's responses holds
its source off is recorded, not proposed**: no card, no AI call, nothing sent, whether a person confirms each response or in
AUTO alike. The loop's log on SDN › Responses says it fired again while mitigated by response
<id> (the card you confirmed, or AUTO's operation) until <time>, the response's hard timeout.

A response holds a detection off when all of these are true:

- it drops or rate-limits a source, for the same rule, on the same switch;
- it is for the same source, in any spelling of its IPv4 or IPv6 address, or for the same
  detection (a flood over flows that match MAC addresses only names no address, and is held by
  its own port);
- its hard timeout has not passed;
- it is **in force**: every one of its flows is on the switch as the loop read it in that pass,
  and the SDN reader has not read its meter missing.

A response that matches but is not in force is **lost**: the detection is answered as new, and
its log line names the lost response and what is missing, beside its Needs attention row and its
**Re-apply…** on SDN › Flows ([Re-apply a lost response](#reapply)). One that has expired is
named too. The loop checks a held detection again on every pass: once its response expires or
is lost while the detection is still firing, the hold is released, the log says why, and the
detection is classified and answered as new in that pass. A held detection that resolves
releases its hold. **Across switches:** a response applied at its incident's known ingress
switch ([Incidents](#incidents)) holds the source off on every switch of the same controller,
since the source enters by that switch's port, so another switch's detection of the same rule
and source under it is already mitigated too. A response applied where the ingress could not
be told holds its own switch only.

### Incidents {#incidents}

One attack is seen by every switch on its path: the controller's application installs the
source's flows on each switch it crosses, so each switch's rule fires. Mercury answers it once.

1. **Grouped.** In each pass, the detections that fired and are not already mitigated are
   grouped by their rule and their source, the source compared in one spelling (an IPv4 or IPv6
   address compressed, a MAC address in lower case with colons). Only the scan and flood rules
   are grouped: an unauthorised flow is one flow on one switch, and a detection that names no
   single source (a flood or a High packet rate whose port neither its flows nor
   the controller's topology resolve to one host: [Where a port's source comes
   from](#port-source)) has nothing to tie it to another switch, so each is its own incident.
   **One exception, a link port.** A flood over flows that match MAC addresses only is named
   from the topology only on the switch where its host is attached; every switch behind it
   sees the same flood arrive on an inter-switch link port, which names no source. Its flows
   still carry the sending hosts' MAC addresses, so such a detection joins the one incident of
   the same rule (in the same pass, or one awaiting you within the window) whose source is one
   of those hosts, by its MAC or any address the controller's topology lists for it. It is
   listed under **Seen also**, its words saying which MAC its flows carry and whose host that
   is. With no such incident it stays its own; with several (more than one attack behind one
   link) it stays its own too, because the link cannot tell them apart. A response is never
   proposed at such a link port while the incident has a switch that names the source.
2. **The window.** The window is the rule's own, the one it fires within: the scan's
   `sdn_scan_window_seconds` (60 by default) and the flood's `sdn_flood_window_seconds` (30), set
   in the rules on SDN › Responses; there is no second setting. A detection in a later pass
   joins an incident still awaiting you when it is of the same rule and source and at most that
   window after the incident's last sighting: it is recorded as **seen also**, and nothing is
   classified or proposed. One later than that is a new incident.
3. **The ingress switch.** The response is proposed at the switch where the source's host port
   is: the controller's topology, as the SDN reader stored it on its last read (never a
   controller call in the loop), listing a host with the source's address or MAC on a port that
   is not a link's end. When exactly one such port is listed, on a switch whose rule fired, that
   switch is the ingress. Otherwise the ingress cannot be told (no source named, the topology not
   read now, no host or several ports listing the source, or the source on a switch that has not
   fired), the card says why, and the switch that saw it first (the earliest detection; on a tie,
   the first reported) is proposed.
4. **One AI call.** Classification runs once per incident, on the ingress switch's detection
   and its evidence pack, so 50 switches seeing one scan are one call, not 50.
5. **One response.** When a person confirms each response, one response awaits you, on one row of SDN › Responses and one
   row of Needs attention; in AUTO, the loop applies it once, at the ingress. The response's
   record keeps its incident (whether its switch is the known ingress, and how many switches
   saw it), which is what lets it hold the source off across switches (above).
6. **Inactive.** An incident is no longer active once none of its switches shows it: one
   switch's detection resolving while another's still fires keeps it active.
7. **One attack on one target.** Flood incidents that start in the same pass and send to one
   address are one attack on it. A flood from several sources at one host is one attack, not
   one incident per sender.
   - **Classified once,** on its first incident. The others carry that classification, said
     as such, with no AI call of their own.
   - **Each source keeps its own response,** with its own source. You confirm or dismiss each:
     each needs its own rate limit, and nothing confirms several at once. A member's parameters
     were checked on the first incident's evidence, so AUTO never acts on a member.
   - **On Needs attention,** the attack is one row naming the target, its sources and its
     incidents. On SDN › Responses, each member says what it is part of.
   - **Not attacks:** a pair of hosts that are each other's destination, and a transfer.

The loop's log names each incident seen on several switches in one line: the rule and source,
how many switches, the window, the ingress and the switches seen also.

No response, in any mode, may cover the network's **control channel**: a flow whose match could
carry LLDP (the controller's topology discovery), names one of the controller's addresses (its
connection's URL and southbound address, when each is an address; a prefix holding one counts),
or allows OpenFlow's port (6653, 6633, or the southbound address's own) is refused at the
preview and again at the confirm, naming the change and what it covers; nothing is sent. A
removal is refused only for a flow that names control traffic itself. Mercury does not know the
address each switch reaches the controller from, so a switch's own in-band control address is
not compared.

### High packet rate {#high-rate}

On a switch whose flows name no transport ports (they match MAC addresses only, or IP addresses
and no port), or whose flows that name one name no source address (a DNS punt matched by its
port, which shows no one source's destination ports), no scan can be counted by destination
port. There, a port receiving at least the
**High packet rate** threshold (`sdn_scan_fallback_pps`, 100 packets a second by default) is
its own rule, at lower confidence. A rate alone cannot tell a scan from a flood's first seconds
(the flood rule fires only after its 30-second hold) or from other heavy traffic, so Mercury
does not call it either:

1. **Nothing is proposed and nothing is asked.** No AI call is made and no response is
   proposed. It is **watched**: one row per incident on SDN › Responses, grouped by source as
   scan and flood are (within the flood's window), and one warning on Needs attention.
2. **It joins a flood.** When the flood rule fires for the same switch and port, or the same
   source, the watching row closes as "joined flood incident <id>", and the flood's incident
   says it **began as High packet rate** and since when. A rate on traffic whose flood already
   has a response is not watched apart.
3. **Or it ends.** When none of its switches shows the rate any longer, the row closes as
   "ended, never more than a rate".
4. **Or you dismiss it**, with a reason. It cannot be confirmed: there is nothing to confirm.
5. **Or, on a large-packet stream, you rate-limit it** (below): the row closes as "proposed
   by a person", and the stream is an incident awaiting you.
6. **Or, on a High packet rate itself, you rate-limit it** with the same **Rate-limit this
   source…**: it is answered and checked as the scan rule's, under the scan rule's response
   policy, and becomes an incident awaiting you. On a fabric that forwards by MAC address, this
   is how a scan is answered at all. Only a person makes it a response: AUTO never acts on a
   High packet rate, whatever its mode.

**A transfer is High packet rate too, not a flood.** When the flood rule's candidate port
receives a transfer's shape, it is watched the same way, never proposed:
- at most 4 TCP sessions carry 90% of its packets, at a mean of 500 bytes or more;
- on the same switch, a flow of the same pair the other way carries the ACKs, at 100 bytes or
  less and at least 30% of the data's packets.

The ports receiving that transfer's ACKs are watched too. The row says "Why it is not called a
flood" with the session it saw. A shape the flows cannot show (flows that name no TCP ports,
or no return flow read) is judged as a flood is. A transfer can still crowd a link, so it
stays on SDN › Responses and Needs attention until it ends.

**A flood is a high packet rate of small packets.** When the flood rule's candidate port is no
transfer, its mean received packet (its byte rate over its packet rate) is read:
- **Small packets** (the network's `sdn_flood_max_mean_bytes` or fewer, 200 bytes by default)
  are a flood, as measured floods are: an ICMP flood and an hping3 UDP flood each average about
  42 bytes.
- **Large packets** (more than that) from one source are one large-packet stream, such as an
  iperf UDP test at about 1,500 bytes a packet. It is watched as High packet rate with no
  response proposed, and its row says why. **A large-packet flood is left to you:** a rate and a
  size alone do not show one stream to be an attack.
- **Rate-limit this source…** on a large-packet stream's row is how you act on one. It makes
  the stream a response awaiting you, and nothing more:
  1. **Mercury checks four things:**
     - that you are a verified person;
     - that the row is still watched;
     - that the stream names a source to act on, or hosts on its port to choose among;
     - that the network's response policy allows `rate_limit_source` for the **Flood** rule.

     The stream is the flood rule's held candidate, so it is checked as a flood's response
     is: a policy that forbids rate-limiting floods forbids it here, and the control says so,
     disabled.
  2. **The response is proposed** at the switch the source enters by, where the controller's
     topology tells it: the rate limit at the catalogue's defaults, its why "proposed by
     <you> from a watched large-packet stream", its detection and evidence the watched
     one's. No AI call is made, and nothing is sent to a switch.
  3. **The watching row closes** as "proposed by a person". Firing again, the stream is that
     response's, and is not watched again beside it.
  4. **From there it is any response,** through the steps above: preview, confirm by hash,
     apply, Verify and the record.
- **Large packets from two or more sources to one host** are one attack on that host's total
  (each source counted once, at the port it enters by). Each port is a flood, and the incidents
  are grouped as one attack on one target ([Incidents](#incidents), step 7).
- A port whose byte rate was not read is judged on its packet rate alone.

These are the one kind of row Mercury closes by itself, and the row says so. Until 2026-11-02
this rate was the scan rule's fallback and was called a scan; on the Lab 8 walk it fired on a
flood's first seconds and on ordinary transfers alike.

## Declared external flow owners {#external}

Another program on the controller may install and keep its own flows: a team's own Ryu
applications that Mercury does not deploy or manage, for example. Declare each such owner in
NetBox, and Mercury treats its flows as that owner's:

- **Where:** a config context (named, for example, "Mercury external flow owners") whose data
  is `{"mercury": {"external_flow_owners": [ ... ]}}`, assigned to the network's devices as the
  protected flows' context is. NetBox merges it with the other `mercury` keys.
- **Each entry:** `name` (a slug), `owner` (who runs it, in words), `cookie` and `mask` (the
  cookies the owner's flows carry, written as hexadecimal: `"0x9a01000000000000"` under
  `"0xffff000000000000"` claims every cookie whose high 16 bits are 9a01), `reason` (what the
  flows do), and optionally `switches` (NetBox device names or 16-hex datapath ids; leave it out
  for every switch).
- **Then:** **Export from NetBox** on SDN › Apps and commit it. SDN › Flows and the closed loop
  read the committed export; a change made through the switch's own preview reads NetBox now
  when nothing is committed. With no export committed (or one that does not verify), the
  closed loop reads no declared owner, so their flows are judged as any other's: each pass
  says so in its log on SDN › Responses ("no declared external flow owners were read …"),
  until the export is committed.

**What it changes:** such a flow is drawn **external: <owner>** on SDN › Flows, with its
declaration under it and no **Remove…**. The unauthorised-flow rule does not report it. No
Mercury writer removes, changes or replaces it: a person's change, a response (proposed,
confirmed or automatic), a re-apply and a policy are each refused at the preview, naming the
flow, the owner and where it is declared. To override one of its flows, Mercury adds its own
flow at a higher priority, which is what a response does (it takes a priority above the highest
flow in its table, not Mercury's, that could match the same packets, under the flows serving a
protected class it meets).

**An entry that is not of its shape refuses only itself.** SDN › Flows names it and why, and its
flows are drawn as unauthorised until it is corrected and exported again; every other entry, and
every Mercury write, works as before. Refused besides a malformed entry: a mask of 0 (it would
claim every flow), a cookie with bits outside its mask, a range claiming cookie 0 (the
controller's own flows), a range meeting Mercury's own (its cookies' high 16 bits are 4d45), two
entries of one name that differ, and two entries whose ranges meet on a switch (each refused).

**An app Mercury deployed owns its flows the same way, with nothing to declare.** Its manifest's
`owns_flows` names the cookies its flows carry (`cookie_prefix` under `cookie_mask`), and
Mercury's own record of each controller's apps says which version runs where. Each running
version's flows are drawn **the app <name> <version>, deployed by Mercury** on SDN › Flows,
with no **Remove…**. The unauthorised-flow rule does not report them, and no Mercury writer
removes, changes or replaces them. The same rules as a declared entry apply, and a range that
breaks one is refused and said on SDN › Flows: a version Mercury's record runs and the registry
does not hold, versions of one app declaring different ranges, and an app's range meeting a
declared owner's (the declared owner stands). An app's range is corrected in the app's code
and deployed as a new version on SDN › Apps.

## Re-apply a lost response {#reapply}

A switch that restarts or reboots drops its flows and meters before their hard timeout, so a
response can stop working while its record says it is still in force. The SDN reader compares
each response's recorded flows and meter with what the switch holds, every 30 seconds. While a
response has something missing and its hard timeout has time left, **Needs attention** has a
row for it. The row names the network, the switch (its datapath id and the name it reports),
the response (its action, its source and its operation), what is missing, and the time left.
The row clears when the reader finds the flows installed again, or when the hard timeout
passes, the moment the response would have expired anyway, or when a **newer response answers
the same threat on that switch**. That happens when the threat is still there: its detection
fires again, the lost response no longer holds it off, so it is answered as new
([A threat already answered](#already-mitigated)), and you apply that newer response. Once the
newer one is in force, by the same test the loop uses (the same rule, the same switch, the same
source or the same detection, and every one of its flows and its meter in place as the reader
last read them), the lost one's row goes, and Needs attention's **What was checked** names the
lost response and the one answering it. A newer response for another source, another rule or
another switch, or one that is itself not in force, leaves the row up; so does a controller
that has not answered since, because whether the newer response is in force is then not known.

On [SDN › Flows](sdn#flows) a lost response answered this way is drawn **Answered**, naming
the newer response and until when it is in force, with no Re-apply…, judged by the same test
over the same SDN read the page draws.

The row opens the switch on [SDN › Flows](sdn#flows). There the response is drawn **Not in
force**, with **Re-apply…**:

1. `plan`: Mercury reads the switch's flow table and meters now. The preview puts back exactly
   the response's flows that are missing, and its meter if that is gone too (the meter first,
   so the flows can point at it). Each comes back as recorded: the same cookie, match, priority
   and actions. Flows still installed are left alone. A drop or rate limit put back still
   matches its one source address, so its preview says again, under What will not happen, that
   the same host's other family is not matched, naming the host's other addresses as the
   controller's topology lists them now (the sentence its own preview said; see
   [Where a port's source comes from](#port-source)).
2. `hash`: you confirm as yourself, bound to the requests' hash.
3. The hard timeout is **never extended**. Each flow goes back for the time its record has
   left, less 60 seconds, the time a confirm may take. A confirm more than 60 seconds after the
   preview is refused, naming both timeouts, and nothing is sent: preview again. A response
   with less than 60 seconds left is not re-applied: let it expire, or answer the threat again
   on SDN › Responses if it is still there. A response whose threat a newer response already
   answers on the switch, as read at the preview or again at the confirm, is not re-applied
   either: the refusal names the newer response, and nothing is sent. Putting the old one back
   would be a second answer to one threat (a drop beside a newer rate limit would drop what
   the newer answer only limits); this is what you see on a page drawn before the newer
   response was applied.
4. `hold`, `send`, `verify` and `rollback` run as for every change above.
5. `record`: the run is recorded as a **re-apply** of the response, naming the operation that
   first applied it, and it gets its line in the loop's log. The response's own records stand
   as they were, so it keeps the expiry it was applied with.

Mercury never re-applies a response by itself, in any mode. Doing that waits until Mercury is
cleared for production use. A flow you added yourself on SDN › Flows is not a response: when it
goes missing it is drawn **Mercury's, missing** on Flows, with no row and no Re-apply….

## Classify a detection with AI {#classify}

**Classify** on a response awaiting you asks a model what the detection is: whether it is a
threat, its kind (a port scan, a flood, an unauthorised flow, another, or none), how severe, the
hosts and switch it touches, what it recommends and why, and which catalogue action fits, with
its parameters and the evidence it rests on. It is one recorded AI call as you, capped like
every AI call; History lists it under AI calls. The rules found the detection; the model only
advises, and nothing is sent to a switch until you preview and confirm the response as before.

The loop can ask the same question by itself for each detection it finds, but only where an
admin turned the background feature **The SDN loop classifies each detection with AI** on for
this network, after seeing its estimate (calls a day from the network's own detection history,
and their cost), with its own day and month caps. It is off by default, and while it is off the
loop records the refusal, sends nothing and proposes the catalogue's default. **The screen that
turns it on, Settings › AI, is not built yet**: until it is, the feature stays off on every
network, and Classify is a press of yours.

When one pass finds several detections, the loop asks about them **at once, each its own call**,
up to a fixed number at a time, so the responses wait about one call rather than one call per
detection. Each detection's answer is its own: a call that fails, or one a cap refuses, leaves
only that detection without a classification (its rule's default awaits you, said), and the
others are classified as usual. Every call's hold (its counted prompt and its task's typical
answer), then its spend so far as it streams, is held against the caps while it is in flight,
so calls at once never pass a cap together; when the cap fits only some of them, the
ones that reached it first are sent. The log and the responses keep the order the rules found
the detections, whichever call finishes first: each detection's classify line names how long its
own call took, and the pass adds one line with the classify step's total.

**What an unauthorised flow does is decided in code, not left to the model.** When the rule
finds one, Mercury reads the switch's table as collected and says, in the detection's words and
as its **effect**, what the flow does to the traffic it takes, compared with the flow below it
that would take that traffic without it:

- **lifts**: it took the place of one of Mercury's drops or meters (the same table, priority and
  match, recorded and no longer installed), or sits above an installed one taking its traffic,
  and does not keep it: Mercury's mitigation is undone;
- **shadows**: the same, over a Mercury flow it replaces with other actions;
- **drops**: it has no output;
- **diverts**: it sends traffic out another port than the controller's own flow for that
  traffic does, without also sending it where that flow does (redirected, or sent to the
  controller only);
- **mirrors**: it still sends the traffic where the controller's own flow does, and adds a copy
  out another port, one the controller would not send it to (a confidentiality concern);
- **copies_to_controller**: it still sends the traffic where the controller's own flow does, and
  adds only the reserved port CONTROLLER (control-plane load and visibility: a copy to the
  controller is not a diversion while the original is still delivered). Where the flow keeps
  one controller flow's output but not others' (its destination is not a host the controller's
  topology lists, so it is compared with the flows to other hosts too), it reads **diverts** and
  its words say which part is still delivered and that whether its traffic is that part alone is
  not decided;
- **forwards**: it sends it where the controller's own flow does, changing it no more;
- **unknown**, naming why: a flow above it takes all its traffic first; it continues to another
  table or a group; it changes the packet where the controller's flow does not; or below it only
  the table-miss (which asks the controller) or flows that are not authorised would take it.

Traffic of the flow that only the table-miss would take is said to be the controller's to
decide. A Mercury flow it displaced goes into the evidence as a piece of its own, with its own id
(`intent:<connection>:<switch>:<cookie>`), what it was (its cookie, match, actions and timeouts)
and the response that installed it, so the model can cite it; the controller's flows the effect
names are sent beside the unauthorised flow. How severe it is is the model's to say, above a
floor the effect sets in code: a flow that lifts, shadows, diverts, drops or mirrors is at least
**high**, and one that copies to the controller at least **low** (its range is low to medium).
A lower rating is raised, and the classification shows the model's own rating beside it and
why; forwards and unknown set no floor.

1. `pack`: the detection's evidence pack, as kept when it fired, its hash checked. A pack that
   changed since, or none kept, is refused and nothing is sent.
2. `egress`: the flows and port rates are device state, read around the switches and hosts
   (the topology class), so they are sent only while both classes are allowed for the network
   (Settings › AI: device state is off until an admin turns it on with a reason); otherwise
   nothing is sent, and the card says why. The catalogue sent is only the actions the network's response policy allows for the
   detection's rule.
3. `ask`: one call through the AI gateway: the detection, its flows and port rates with their
   evidence ids, the names a device may be given, the network's response timeouts, and the
   response catalogue. The loop's call is refused unless its feature is on and within its caps.
4. `check`: Mercury checks the answer in code before anything of it is used: the action is in
   the catalogue, answers the detection's rule and is one the network's response policy allows
   for it (one outside it is refused, and the rule's default awaits you, never AUTO's); a
   source is one the detection saw; a flow is
   the one it names; a hard timeout is within the network's ceiling; at least one evidence id is
   cited, and every one cited was sent; every affected device is one the evidence names. An
   answer that fails is refused, saying which check, and the proposal stays as it was.
5. `propose`: the classification is drawn on the response's card (marked AI, with the model,
   the cost and the call) and its action becomes the one proposed, with its parameters filled
   into the preview. An answer that finds no threat, or proposes no catalogue action, leaves the
   action for you to decide, and the loop never applies such a response in AUTO.

**What it never does:** it never confirms, never sends a request, and never changes the
response's timeouts beyond the network's ceiling. A refusal from the gateway (hosted AI off, no
key, a cap reached) is drawn beside **Classify**, which is shown disabled with the reason while
AI cannot answer; Preview and Dismiss stay usable.
