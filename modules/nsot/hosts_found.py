"""Hosts found (C2973, the operator's feature of 2026-11-10): the end hosts the network itself
shows, compared with the end hosts NetBox holds, so nobody types them in by hand.

**Two sides, both read elsewhere, compared here** (`compare`, pure):
- what is seen: the endpoint layer (`modules/endpoints.py`), each MAC with its addresses, the
  switch port it is on and when it was last seen there. It already reads every switch's MAC
  table and each controller's hosts, drops a MAC learnt on a trunk or an uplink, and leaves out
  a host whose own port is down (board "Hosts found", decision 1);
- what NetBox holds: the body of an NSOT export (`export.body_of`): the devices, their
  interfaces and cables, and the end hosts (`export.HOST_TAG`).

**Each MAC ends in one group**, in this order:
1. ``left_out``: a MAC NetBox holds on one of the network's devices, or a virtual router's
   (`VIRTUAL`); a port NetBox cables to
   another of the network's devices (a link); and a port with more than `PORT_MACS` MACs
   (decision 2: a switch or an access point behind it), one row a port;
2. ``known``: NetBox has the host, on the port it is seen on;
3. ``moved``: NetBox has it somewhere else, or records no cable for it;
4. ``unplaced``: its switch or its port is not one NetBox records;
5. ``conflicts``: the port is cabled to something else in NetBox, or an address is another
   end host's;
6. ``new``: proposed.
And ``stale``, a host last seen longer ago than the network's `endpoint_stale_after_hours`, or
one NetBox holds that no read has seen: said, and time alone changes nothing in NetBox
(decision 5).

**What a new host becomes** is `proposal`'s: its name (the name its DHCP lease gives, when that
is a free host name; else its card's maker and its MAC, ``dell-<MAC>``, by IEEE's registry,
`modules/nsot/oui.py`; else ``host-<MAC>``, decision 6), each address with the length of the NetBox
prefix that holds it, and its cable. A link-local address is shown and never proposed. Two or
three hosts on one port (a phone with a PC behind it) are each proposed with no cable, since a
port in NetBox takes one.
"""

import ipaddress
import re

#: More MACs than this on one port is a switch or an access point behind it (decision 2).
PORT_MACS = 3
#: A name a host may take: NetBox's device name, in a host name's own letters.
NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]{0,62}[A-Za-z0-9])?$")
#: The MACs routers share for a gateway address: VRRP (IPv4, IPv6), HSRP (version 1, version 2,
#: version 2's IPv6) and GLBP. No end host has one.
VIRTUAL = ("00:00:5e:00:01:", "00:00:5e:00:02:", "00:00:0c:07:ac:", "00:00:0c:9f:f",
           "00:05:73:a0:", "00:07:b4:00:")
GROUPS = ("new", "moved", "conflicts", "unplaced", "stale", "known", "left_out")


def mac_name(mac: str) -> str:
    """The name of a host nothing names: its maker's and its MAC, ``dell-f48e38000003``, or
    ``host-`` and the MAC where IEEE lists no maker or the MAC was made up (decision 6)."""
    from modules.nsot import oui

    return f"{oui.short(oui.vendor(mac)) or 'host'}-" + str(mac or "").replace(":", "")


def _family(address: str):
    try:
        return ipaddress.ip_address(str(address).split("%")[0])
    except ValueError:
        return None


def addresses_of(endpoint: dict) -> tuple:
    """``(addresses, link_local)``: an endpoint's addresses a record may hold, IPv4 first, and
    its link-local ones, shown and never written."""
    keep, local = [], []
    for text in endpoint.get("addresses") or []:
        a = _family(text)
        if a is None or a.is_unspecified or a.is_multicast or a.is_loopback:
            continue
        (local if a.is_link_local else keep).append(a)
    order = lambda a: (a.version, int(a))                                # noqa: E731
    return ([str(a) for a in sorted(set(keep), key=order)],
            [str(a) for a in sorted(set(local), key=order)])


def with_length(address: str, prefixes: list) -> tuple:
    """``(address/length, why)``: *address* with the length of the longest of *prefixes* that
    holds it, else /32 or /128 with why."""
    a = ipaddress.ip_address(address)
    holding = [n for n in prefixes if n.version == a.version and a in n]
    if holding:
        return f"{a}/{max(n.prefixlen for n in holding)}", ""
    return (f"{a}/{a.max_prefixlen}", f"NetBox holds no prefix for {a}")


def _networks(body: dict) -> list:
    out = []
    for p in body.get("prefixes") or []:
        try:
            out.append(ipaddress.ip_network(str(p.get("prefix") or ""), strict=False))
        except ValueError:
            continue
    return out


class _NetBox:
    """One walk of an export's *body*, as the comparison asks it."""

    def __init__(self, body: dict):
        from modules.nsot import ifnames
        from modules.sdn import openflow_values as OV

        doc = {"body": body}
        self.switch_of = OV.datapath_names(doc)                # {dpid: device}
        self.port_of = {(d, n): i for (d, i), n in OV.port_numbers(doc).items()}
        self.devices = {d["name"] for d in body.get("devices") or []}
        self.by_canonical, self.device_macs = {}, {}
        for i in body.get("interfaces") or []:
            self.by_canonical[(i["device"], ifnames.canonical(i["name"]).lower())] = i["name"]
            if i.get("mac"):
                self.device_macs[i["mac"]] = (i["device"], i["name"])
        self.far = {}
        for c in body.get("cables") or []:
            for mine, theirs in ((c["a"], c["b"]), (c["b"], c["a"])):
                for end in mine:
                    self.far[tuple(end)] = tuple(theirs[0]) if theirs else ("", "")
        self.hosts, self.host_of_address, self.names = {}, {}, set(self.devices)
        self.no_mac = []
        for h in body.get("hosts") or []:
            self.names.add(h["name"])
            for i in h.get("interfaces") or []:
                at = tuple(i["attached"]) if i.get("attached") else None
                row = {"name": h["name"], "interface": i["name"], "mac": i.get("mac") or "",
                       "at": at}
                if row["mac"]:
                    self.hosts[row["mac"]] = row
                else:
                    self.no_mac.append(row)
                for a in i.get("ip_addresses") or []:
                    self.host_of_address[str(a).split("/")[0].lower()] = row

    def place(self, endpoint: dict) -> tuple:
        """``(switch, interface, why)``: the NetBox switch and interface an endpoint is seen
        on, or why NetBox names neither."""
        from modules.nsot import ifnames
        from modules.sdn.topology import SWITCH_PREFIX

        device, port = endpoint.get("device") or "", endpoint.get("interface") or ""
        if device.startswith(SWITCH_PREFIX):
            dpid = device[len(SWITCH_PREFIX):].lower()
            switch = self.switch_of.get(dpid)
            if not switch:
                return "", "", (f"it is on switch {dpid} {port}, and no NetBox device records "
                                "that datapath id")
            number = port.rsplit(" ", 1)[-1]
            interface = self.port_of.get((switch, int(number))) if number.isdigit() else None
            if not interface:
                return switch, "", (f"it is on {switch} {port}, and no NetBox interface of "
                                    f"{switch} has OpenFlow {port}")
            return switch, interface, ""
        if device not in self.devices:
            return "", "", f"it is on {device}, and NetBox holds no device of that name here"
        interface = self.by_canonical.get((device, ifnames.canonical(port).lower()))
        if not interface:
            return device, "", f"it is on {device} {port}, and NetBox holds no such interface"
        return device, interface, ""


def _words(place) -> str:
    return f"{place[0]} {place[1]}" if place and place[0] else "no port"


def compare(body: dict, endpoints: list, now: float = None, stale_hours: int = 24) -> dict:
    """The groups (the module's words) of *endpoints* (`endpoints.stored`'s) against *body* (an
    export's): ``{group: [row]}`` for each of `GROUPS`, each list sorted by name or place."""
    from modules import endpoints as E
    from modules.nsot import oui

    nb = _NetBox(body)
    out = {g: [] for g in GROUPS}
    ports, rows, seen = {}, [], set()
    for e in endpoints or []:
        mac = e.get("mac") or ""
        if not mac:
            continue
        seen.add(mac)
        keep, local = addresses_of(e)
        row = {"mac": mac, "addresses": keep, "link_local": local,
               "since": e.get("since") or "", "last_seen": e.get("last_seen") or "",
               "leased": e.get("hostname") or "", "port_name": e.get("port_name") or ""}
        if mac in nb.device_macs:
            out["left_out"].append(dict(row, kind="device", why=(
                f"{mac} is {_words(nb.device_macs[mac])}'s own in NetBox")))
            continue
        if mac.startswith(VIRTUAL):
            out["left_out"].append(dict(row, kind="virtual", why=(
                f"{mac} is a gateway address routers share, not a host's")))
            continue
        if not e.get("device"):
            if mac in nb.hosts:
                out["stale"].append(dict(row, name=nb.hosts[mac]["name"], held=True,
                                         at=_words(nb.hosts[mac]["at"]), last_seen=""))
            else:
                out["left_out"].append(dict(row, kind="nowhere", why=(
                    f"{mac} is in an ARP or neighbour table only: no access port has shown it")))
            continue
        row["switch"], row["interface"], why = nb.place(e)
        row["at"] = _words((row["switch"], row["interface"])) if not why else ""
        row["stale"] = E.seen(e, now=now, stale_hours=stale_hours)["stale"]
        row["why"] = why
        rows.append(row)
        if not why and not row["stale"]:
            ports.setdefault((row["switch"], row["interface"]), []).append(row)
    crowded, links = set(), set()
    for place, there in sorted(ports.items()):
        far = nb.far.get(place)
        if far and far[0] in nb.devices:
            links.add(place)
            out["left_out"].append({"kind": "link", "at": _words(place), "macs": len(there),
                                    "why": f"{_count(len(there))} on {_words(place)}: NetBox "
                                           f"cables that port to {_words(far)}"})
        elif len(there) > PORT_MACS:
            crowded.add(place)
            out["left_out"].append({"kind": "crowded", "at": _words(place), "macs": len(there),
                                    "why": f"{_count(len(there))} on {_words(place)}: likely a "
                                           "switch or an access point behind it, so no host is "
                                           "proposed for it"})
    taken = {n.lower() for n in nb.names}
    for row in rows:
        place = (row["switch"], row["interface"])
        held = nb.hosts.get(row["mac"])
        sharing = [r for r in ports.get(place) or [] if r["mac"] != row["mac"]]
        if held:
            row.update(name=held["name"], netbox_at=_words(held["at"]), held=True)
            if row["stale"]:
                out["stale"].append(row)
            elif row["why"]:
                out["unplaced"].append(row)
            elif held["at"] == place or (held["at"] is None and sharing):
                out["known"].append(row)
            else:
                out["moved"].append(row)
            continue
        if row["stale"]:
            out["stale"].append(dict(row, name=mac_name(row["mac"]), held=False))
        elif row["why"]:
            out["unplaced"].append(dict(row, name=mac_name(row["mac"])))
        elif place in links or place in crowded:
            continue
        else:
            clash = next((nb.host_of_address[a] for a in row["addresses"]
                          if a in nb.host_of_address), None)
            far = nb.far.get(place)
            there = {nb.hosts[r["mac"]]["name"] for r in sharing if r["mac"] in nb.hosts}
            if clash:
                address = next(a for a in row["addresses"] if nb.host_of_address.get(a) is clash)
                out["conflicts"].append(dict(row, name=mac_name(row["mac"]), why=(
                    f"NetBox has {address} on {clash['name']} {clash['interface']} with "
                    + (f"MAC {clash['mac']}" if clash["mac"] else "no MAC")
                    + f"; it is seen with {row['mac']} on {row['at']}")))
            elif far and far[0] not in there:
                out["conflicts"].append(dict(row, name=mac_name(row["mac"]), why=(
                    f"NetBox has {row['at']} cabled to {_words(far)}; {row['mac']} is seen "
                    "there")))
            else:
                leased = row["leased"].split(".")[0]
                name = (leased if NAME.match(leased) and leased.lower() not in taken
                        else mac_name(row["mac"]))
                taken.add(name.lower())
                out["new"].append(dict(row, name=name, vendor=oui.vendor(row["mac"]),
                                       cabled=not sharing and not far))
    for mac, held in nb.hosts.items():
        if mac not in seen:
            out["stale"].append({"mac": mac, "name": held["name"], "held": True,
                                 "addresses": [], "link_local": [], "at": _words(held["at"]),
                                 "since": "", "last_seen": ""})
    for held in nb.no_mac:
        out["unplaced"].append({"mac": "", "name": held["name"], "held": True, "addresses": [],
                                "link_local": [], "at": _words(held["at"]), "last_seen": "",
                                "since": "", "why": "NetBox records no MAC for it, so no read "
                                                    "can be matched to it"})
    for g in GROUPS:
        out[g].sort(key=lambda r: (str(r.get("name") or ""), str(r.get("at") or ""),
                                   str(r.get("mac") or "")))
    return out


def _count(macs: int) -> str:
    return f"{macs} MAC{'s' if macs != 1 else ''}"


def proposal(row: dict, body: dict) -> dict:
    """What a ``new`` row becomes in NetBox: ``{"mac", "name", "switch", "interface",
    "cabled", "site", "addresses": [{"address", "why"}]}``, *site* the switch's."""
    nets = _networks(body)
    site = next((d.get("site") or "" for d in body.get("devices") or []
                 if d["name"] == row["switch"]), "")
    return {"mac": row["mac"], "name": row["name"], "switch": row["switch"],
            "interface": row["interface"], "cabled": bool(row.get("cabled")), "site": site,
            "addresses": [dict(zip(("address", "why"), with_length(a, nets)))
                          for a in row["addresses"]]}
