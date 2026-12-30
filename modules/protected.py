"""B, the protected set: what no write may break, derived from NetBox, and the one guard every
write that could break it asks (the SDN platform design revision 6, section 4; C2379, C2588,
C2589). Deterministic; no AI; reads only (nothing here writes to NetBox or a device).

**Protected objects, per device** (`device_objects`), each with why, so a refusal names it:
- **derived**, with nothing to set: the interface holding the device's primary IPv4, primary
  IPv6 or OOB address, or marked ``mgmt_only``; then, from each, its parent, its LAG and its
  bridge (and a protected LAG's members); the VLAN when that interface is a VLAN interface (a
  virtual interface named ``vlan<N>``/``Vlan<N>`` or carrying one untagged VLAN, as ``eno1.100``
  does); and every physical port carrying a protected VLAN, tagged or untagged (``tagged-all``
  carries every VLAN). For Lab 9 that is Management1, eno1 and eno1.100, VLAN 100 and the
  ProCurve's port 1 (C2588, C2589), with no NetBox tag;
- **declared:** the tag ``mercury-protected`` (`TAG`) on an interface, a VLAN, an IP address or
  a prefix (an interface holding an address inside such a prefix is protected). An IP address's
  own tag is read from the live interface read (`nsot.context._fetch_interfaces`) and from the
  NSOT export's ``address_tags`` (C2786); an export committed before that key carries none, so
  its network's next export is what declares it.

**Protected flow classes** (`flow_classes`), each a match (alternatives of OpenFlow match fields,
`CLASS_FIELDS`), an invariant, its owners and its NetBox source:
- the **control channel**: TCP to and from each ``openflow`` Service's address and port
  (`untouchable`), beside `control_plane`'s own rules for the controller connection (LLDP, the
  connection's addresses, OpenFlow's ports), which stay where they are (C2022);
- **management**: traffic between two addresses of a prefix holding a device's management
  address (IPv4, IPv6, and ARP inside an IPv4 one), `untouchable`; an address in no recorded
  prefix is its own host prefix;
- a **Service tagged** ``mercury-protected``: its protocol and ports to and from its addresses
  (its own, else its device's primary ones), ``must_reach <service>``;
- the config context's ``mercury.protected_flows`` (`CONTEXT_KEY`): a list of ``{name, match,
  invariant, reason, owners}``, the match in `CLASS_FIELDS`' names, assigned by site or role.
  An entry not of its shape makes the whole set unreadable, and an unreadable set refuses
  every write it guards (an unreadable store refuses writes).

**Declared external flow owners** (`external_owners`, C3930; the operator's decision of
2026-11-19): flows another program on the controller installs and keeps, such as a team's own
Ryu applications Mercury does not manage. The config context's ``mercury.external_flow_owners``
(`EXTERNAL_KEY`) is a list of ``{name, owner, cookie, mask, reason, switches?}``: the cookies
the owner's flows carry (``cookie`` under ``mask``, written as hexadecimal), optionally only on
the named switches (NetBox device names, or 16-hex datapath ids). Such a flow is drawn
``external: <owner>`` (`flow_intent.classify`), never reported as unauthorised, and no Mercury
writer removes, changes or replaces it (`flow_ops.plan`); Mercury overrides one only with its
own flow at a higher priority, as a response does. **Unlike the classes above, an entry not of
its shape refuses only itself**: it is reported with why (`refused`) and every other entry, and
every Mercury write, works as before. Refused besides the malformed: a mask of 0, a cookie with
bits outside its mask, a range claiming cookie 0 (the controller's own) or meeting Mercury's
own range, two entries of one name that differ, and two whose ranges meet (each refused).

**A rule overlaps a class** (`overlap`) when, on every field both name, their values meet: equal
numbers, intersecting prefixes (IPv4 and IPv6 alike); a field the rule leaves unset meets every
value. A rule from anyone not among the class's owners that overlaps it is refused, naming the
rule, the class, each overlapping field with both values, and the class's NetBox source. A
removal is refused only when the removed flow NAMES the class (one of its addresses or ports
inside the class's): taking off a flow that covers it by breadth restores what was there
(C2022's rule). ``must_reach``'s path check after a change is H's and J's (`trace.py`), not here.

**Where the set comes from** (`for_network`): the network's committed NSOT export
(`modules/nsot/export.py`) when there is one, else NetBox read now (`export.build`, reads only);
a network whose devices are not NetBox's has none, and says so (only the controller
connection's control channel is guarded there); a committed export that does not verify, or a
NetBox that cannot be read, is ``unreadable``. Its SHA-256 is the export's, so a plan can bind it.

**Who asks** (tests/test_every_write_asks_protected.py holds every sender to it): the flow
operation core (`flow_ops.plan`, so SDN › Flows, the closed loop's responses and their re-apply
share one guard; `flow_refusal`), the OpenFlow render (`openflow_templates.render`, so every
switch's OpenFlow configuration; `ports_refusal`), Restore intent's judge (`restore_intent.
_protected_gate`), the Cisco deploy pipeline's stage 5 (`pipeline._protected_refusals`, so
every deploy, restore, batch apply and heal; `program_refusal`, C2782) and an app deploy, at its
preview and again at its send (`apps.transport.owned_classes_refusal`: each class an app's
manifest says it owns must name the app among its owners; `app_classes_refusal`, C2784).
"""

import contextlib
import copy
import hashlib
import ipaddress
import json
import logging
import re
import threading

log = logging.getLogger(__name__)

TAG = "mercury-protected"
CONTEXT_KEY = ("mercury", "protected_flows")
#: The config context's declared external flow owners (C3930).
EXTERNAL_KEY = ("mercury", "external_flow_owners")
EXTERNAL_FIELDS = ("name", "owner", "cookie", "mask", "reason", "switches")
COOKIE_ALL = (1 << 64) - 1
SERVICE = "openflow"
INVARIANTS = ("untouchable", "must_reach")
#: The match fields a class is stated in and a rule is compared on (the SDN design revision 6,
#: section 4: the
#: EtherType, the IP protocol, the transport ports and the address prefixes).
ADDRESS_FIELDS = ("ipv4_src", "ipv4_dst", "ipv6_src", "ipv6_dst", "arp_spa", "arp_tpa")
PORT_FIELDS = ("tcp_src", "tcp_dst", "udp_src", "udp_dst", "sctp_src", "sctp_dst")
CLASS_FIELDS = ("eth_type", "ip_proto") + PORT_FIELDS + ADDRESS_FIELDS
ETH_IPV4, ETH_IPV6, ETH_ARP = 0x0800, 0x86DD, 0x0806
PROTOCOLS = {"tcp": 6, "udp": 17, "sctp": 132}
SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,99}$")
_VLAN_NAME = re.compile(r"(?i)^vlan[ ._-]?([0-9]{1,4})$")
OFPVID_PRESENT = 0x1000


class Unreadable(ValueError):
    """The protected set could not be read or is not of its shape, in words."""


# --------------------------------------------------------------------------- shapes

def _name(obj) -> str:
    if isinstance(obj, dict):
        return str(obj.get("name") or obj.get("display") or "")
    return str(obj or "")


def _slug(obj) -> str:
    if isinstance(obj, dict):
        return str(obj.get("value") or obj.get("slug") or "")
    return str(obj or "")


def _vid(vlan):
    value = vlan.get("vid") if isinstance(vlan, dict) else vlan
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _tags(obj) -> set:
    out = set()
    for t in (obj or {}).get("tags") or []:
        out.add(str(t.get("slug") or t.get("name") or "").lower() if isinstance(t, dict)
                else str(t).lower())
    return out


def _host(text) -> str:
    """The address of ``192.0.2.5/24`` (or of a NetBox address record), or ``""``."""
    if isinstance(text, dict):
        text = text.get("address")
    try:
        return str(ipaddress.ip_interface(str(text or "").strip()).ip) if text else ""
    except ValueError:
        return ""


def _addresses(iface: dict) -> list:
    """``[(address, tags)]`` an interface holds, from NetBox's records (each its own tags) or the
    export's strings (their tags in the interface's ``address_tags``, C2786; an export made
    before the key, or with no tagged address, has none)."""
    held = iface.get("address_tags") or {}
    out = []
    for a in iface.get("ip_addresses") or []:
        host = _host(a)
        if host:
            out.append((host, _tags(a) if isinstance(a, dict)
                        else {str(t).lower() for t in held.get(str(a)) or []}))
    return out


def interface_of(i: dict) -> dict:
    """An interface record, from NetBox's REST shape or the export's, in one shape."""
    return {"name": _name(i), "type": _slug(i.get("type")), "mode": _slug(i.get("mode")),
            "mgmt_only": bool(i.get("mgmt_only")), "untagged": _vid(i.get("untagged_vlan")),
            "tagged": sorted(v for v in (_vid(t) for t in i.get("tagged_vlans") or [])
                             if v is not None),
            "parent": _name(i.get("parent")), "lag": _name(i.get("lag")),
            "bridge": _name(i.get("bridge")), "tags": _tags(i), "addresses": _addresses(i),
            "openflow_port": (i.get("custom_fields") or {}).get("openflow_port")}


def _management(device: dict) -> list:
    """``[(words, address)]``: the device's primary IPv4, primary IPv6 and OOB addresses."""
    return [(words, _host(device.get(key))) for key, words in
            (("primary_ip4", "primary IPv4"), ("primary_ip6", "primary IPv6"),
             ("oob_ip", "OOB"))
            if _host(device.get(key))]


def _networks(prefixes) -> list:
    out = []
    for p in prefixes or []:
        try:
            out.append((ipaddress.ip_network(str(p.get("prefix") or ""), strict=False), p))
        except ValueError:
            continue
    return out


# --------------------------------------------------------------------------- objects

def vlan_of(iface: dict):
    """The VLAN a VLAN interface is (``vlan100``, ``Vlan100``, or a virtual interface carrying
    one untagged VLAN, such as ``eno1.100``), or None for any other interface."""
    i = iface if "untagged" in iface else interface_of(iface)
    m = _VLAN_NAME.match(i["name"])
    if m:
        return int(m.group(1))
    if i["type"] == "virtual" and i["untagged"] is not None and not i["tagged"]:
        return i["untagged"]
    return None


def device_objects(device: dict, interfaces: list, vlans=(), prefixes=()) -> dict:
    """*device*'s protected objects: ``{"interfaces": {name: why}, "vlans": {vid: why}}``, from
    its record, its *interfaces* and the network's *vlans* and *prefixes* records (NetBox's
    REST shapes or the export's). Each why names what it was derived from."""
    name = _name(device)
    ifs = [interface_of(i) for i in interfaces or []]
    by_name = {i["name"]: i for i in ifs}
    held = {a: words for words, a in _management(device)}
    tagged_prefixes = [(net, p) for net, p in _networks(prefixes) if TAG in _tags(p)]
    out_if, out_vlan = {}, {}

    def add(iface_name, why):
        if iface_name and iface_name not in out_if:
            out_if[iface_name] = why
            return True
        return False

    for i in ifs:
        for address, tags in i["addresses"]:
            if address in held:
                add(i["name"], f"it holds {name}'s {held[address]} address {address}")
            elif TAG in tags:
                add(i["name"], f"its address {address} is tagged {TAG}")
            else:
                for net, p in tagged_prefixes:
                    if ipaddress.ip_address(address) in net:
                        add(i["name"], f"its address {address} is in the prefix {net}, "
                                       f"tagged {TAG}")
        if i["mgmt_only"]:
            add(i["name"], "NetBox marks it mgmt_only")
        if TAG in i["tags"]:
            add(i["name"], f"it is tagged {TAG}")
    for v in vlans or []:
        vid = _vid(v)
        if vid is not None and TAG in _tags(v):
            out_vlan.setdefault(vid, f"VLAN {vid} is tagged {TAG}")

    # Upward: a protected interface's parent, LAG and bridge carry what it carries; a protected
    # LAG's members carry it too. Then the VLAN of each protected VLAN interface, and every
    # physical port carrying a protected VLAN. Repeated until nothing is added.
    changed = True
    while changed:
        changed = False
        for child, why in list(out_if.items()):
            i = by_name.get(child)
            if i is None:
                continue
            for rel in ("parent", "lag", "bridge"):
                if i[rel] and add(i[rel], f"it is the {rel} of {child} ({why})"):
                    changed = True
            vid = vlan_of(i)
            if vid is not None and vid not in out_vlan:
                out_vlan[vid] = f"the VLAN of {child} ({why})"
                changed = True
        for i in ifs:
            if i["lag"] in out_if and add(i["name"], f"it is a member of the LAG {i['lag']} "
                                                     f"({out_if[i['lag']]})"):
                changed = True
            if i["type"] == "virtual" or i["name"] in out_if:
                continue
            carried = []
            if i["untagged"] in out_vlan:
                carried.append((i["untagged"], "untagged"))
            carried += [(t, "tagged") for t in i["tagged"] if t in out_vlan]
            if i["mode"] == "tagged-all" and out_vlan:
                carried.append((min(out_vlan), "tagged, as tagged-all carries every VLAN"))
            if carried:
                vid, how = carried[0]
                add(i["name"], f"it carries the protected VLAN {vid} ({how}; {out_vlan[vid]})")
                changed = True
    return {"interfaces": dict(sorted(out_if.items())),
            "vlans": {str(k): v for k, v in sorted(out_vlan.items())}}


def ports_refusal(device: str, takes: list, objects: dict) -> str:
    """Why a configuration whose OpenFlow instance takes the ports *takes* (``[{"port",
    "why"}]``) may not be rendered for *device*, or ``""``: each taken port that is a
    protected object (*objects*, `device_objects`' answer), with both reasons."""
    if not isinstance(objects, dict) or "interfaces" not in objects:
        return (f"{device}'s protected objects were not read (the values carry no "
                "protected.objects), so no OpenFlow port can be checked against them: nothing "
                "is rendered")
    hits = [f"{t['port']} ({t['why']}) is protected: {objects['interfaces'][t['port']]}"
            for t in takes or [] if t.get("port") in objects["interfaces"]]
    if hits:
        return (f"{device}'s OpenFlow instance would take a protected port, and no write may "
                f"take one: {'; '.join(hits)}. Nothing is rendered")
    return ""


def held_on(pset: dict, host: str) -> dict:
    """*host*'s protected objects in *pset* (`for_network`'s answer), by the one rule every
    write that asks B per device follows (Restore intent's gate, the deploy pipeline's stage
    5): ``{"state": "none"|"ok"|"refused", "objects", "words"}``. ``none``: the network's
    devices are not NetBox's, so it has no protected objects (*words* its source);
    ``refused``: the set cannot be read, or *host* is not among its devices, so what is
    protected on it cannot be judged (*words* why; an unreadable set refuses every write it
    guards); ``ok``: *objects*, `device_objects`' answer for *host*."""
    if pset.get("state") == "none":
        return {"state": "none", "objects": {}, "words": pset.get("source")
                or "no protected objects are derived"}
    if pset.get("state") != "ok":
        return {"state": "refused", "objects": {}, "words": (
            f"the protected set could not be read ({pset.get('error') or 'no reason given'}), "
            "and an unreadable set refuses every write it guards")}
    objects = (pset.get("objects") or {}).get(host)
    if objects is None:
        return {"state": "refused", "objects": {}, "words": (
            f"{host} is not among the protected set's devices ({pset.get('source')}), so what "
            "is protected on it cannot be judged")}
    return {"state": "ok", "objects": objects, "words": ""}


def _vlans_named(header: str):
    """The VLAN numbers a top-level ``vlan`` header names (``vlan 100``, ``vlan 2-4,100``,
    ``vlan configuration 100``), or None for any other line."""
    from modules.nsot.deploy import vlan_ids, vlan_list

    words = header.split()
    if words[:2] == ["vlan", "configuration"] and len(words) == 3:
        return vlan_list(words[2])
    return vlan_ids(header)


def sections(objects: dict) -> list:
    """``[(header words, why, header test)]``: each protected interface and VLAN of
    *objects* (`device_objects`' answer for one device) as the top-level configuration
    sections that hold it: an interface's own, a VLAN's ``vlan`` stanzas (a list or range
    naming it, and ``vlan configuration``) and its ``interface Vlan<N>``. The one statement
    of where a protected object lives in a configuration, for every write that asks B of one
    (Restore intent's gate, the deploy pipeline's stage 5)."""
    from modules.nsot import ifnames

    def _iface(h, name):
        return h.startswith("interface ") and ifnames.same_interface(h.split(None, 1)[1], name)

    out = [(f"interface {i}", why, lambda h, i=i: _iface(h, i))
           for i, why in (objects.get("interfaces") or {}).items()]
    for vid, why in (objects.get("vlans") or {}).items():
        out.append((f"vlan {vid}", why, lambda h, v=int(vid): v in (_vlans_named(h) or ())))
        out.append((f"interface Vlan{vid}", why, lambda h, v=vid: _iface(h, f"Vlan{v}")))
    return out


def _held_lines(config: str, pick):
    """``{(the chain below the header, line)}``: every line of *config*'s top-level section
    *pick* chooses, canonical (`ifnames.canonicalise_line`) and nothing left out, so a line
    is matched under its own parents; None when *config* has no such section."""
    from modules.nsot.removal import _chains

    out, found = set(), False
    for line, chain in _chains(config):
        if not chain:
            found = found or pick(line.strip())
            continue
        if pick(chain[0].strip()):
            out.add((tuple(c.strip() for c in chain[1:]), line.strip()))
    return out if found else None


def program_refusal(device: str, commands: list, running: str, objects: dict) -> str:
    """Why a merge program, *commands* (the Cisco deploy pipeline's, `pipeline`'s stage 5,
    C2782), may not be sent to *device*, or ``""``: each protected interface and VLAN
    (*objects*, `held_on`'s for the device) whose section the program changes. A merge sends
    only lines running lacks, so a line the program sends in a protected section changes
    nothing only when running's section holds it already, under the same parents, as read
    (no default is set aside: `merge_diff` sends a default only where running lacks it).
    Every other line there, entering a protected section running lacks, a top-level ``no`` or
    ``default`` naming one, and an ``interface range`` on a device with a protected interface
    (which interfaces a range takes is not judged here) change it. With *running* unread,
    nothing in a protected section can be judged, and it refuses."""
    from modules.nsot import ifnames
    from modules.nsot.deploy import program_leaves

    picks = sections(objects or {})
    if not picks:
        return ""
    protected_ifaces = sorted((objects or {}).get("interfaces") or {})
    problems, held = [], {}
    for leaf in program_leaves(commands or []):
        top = (leaf.chain[0] if leaf.chain else leaf.line).strip()
        words = top.split(None, 1)
        negated = not leaf.chain and words[0] in ("no", "default") and len(words) == 2
        header = ifnames.canonicalise_line(words[1] if negated else top).strip()
        if header.startswith("interface range ") and protected_ifaces:
            problems.append(f"{top!r} is an interface range, and {device} has protected "
                            f"interfaces ({', '.join(protected_ifaces)}) a range is not judged "
                            "against")
            continue
        for name, why, pick in picks:
            if not pick(header):
                continue
            if name not in held:
                held[name] = _held_lines(running or "", pick)
            have = held[name]
            if negated:
                problems.append(f"{name} ({why}): the program sends {top!r}")
            elif not (running or "").strip():
                problems.append(f"{name} ({why}): running was not read, so the program's lines "
                                "in it cannot be judged")
            elif have is None:
                problems.append(f"{name} ({why}) is not in what was read of running, and the "
                                "program enters it")
            elif leaf.chain:
                below = tuple(ifnames.canonicalise_line(c).strip() for c in leaf.chain[1:])
                if (below, ifnames.canonicalise_line(leaf.line).strip()) not in have:
                    problems.append(f"{name} ({why}): the program sends "
                                    f"{leaf.line.strip()!r}")
    if problems:
        shown = list(dict.fromkeys(problems))
        return (f"{device}'s program changes a protected object, and no write may change one "
                f"(B): {'; '.join(shown[:5])}" + (f"; and {len(shown) - 5} more" if len(shown) > 5
                                                  else "") + ". Nothing is sent")
    return ""


# --------------------------------------------------------------------------- flow classes

def _alt(**fields) -> dict:
    return {k: v for k, v in fields.items() if v is not None}


def _eth(address: str) -> int:
    return ETH_IPV6 if ipaddress.ip_address(address).version == 6 else ETH_IPV4


def _family(address: str) -> str:
    return "ipv6" if ipaddress.ip_address(address).version == 6 else "ipv4"


def _service_alts(proto: int, l4: str, addresses: list, ports: list) -> list:
    out = []
    for a in addresses:
        fam, host = _family(a), f"{a}/{ipaddress.ip_address(a).max_prefixlen}"
        for port in ports:
            out.append(_alt(eth_type=_eth(a), ip_proto=proto, **{f"{fam}_dst": host,
                                                                  f"{l4}_dst": port}))
            out.append(_alt(eth_type=_eth(a), ip_proto=proto, **{f"{fam}_src": host,
                                                                  f"{l4}_src": port}))
    return out


def _service_addresses(svc: dict, devices: dict) -> list:
    own = [_host(a) for a in svc.get("ipaddresses") or [] if _host(a)]
    if own:
        return own
    parent = devices.get(_parent(svc)) or {}
    return [a for w, a in _management(parent) if w != "OOB"]


def _parent(svc: dict) -> str:
    """A Service's device (NetBox before 4.3: ``device``; after: ``parent``; the export: a
    name)."""
    return _name(svc.get("device") or svc.get("virtual_machine") or svc.get("parent"))


def _context_entry(entry, where: str) -> dict:
    """One ``mercury.protected_flows`` entry as a class, or raises Unreadable naming what."""
    if not isinstance(entry, dict):
        raise Unreadable(f"{where}: an entry is a mapping of name, match, invariant, reason "
                         f"and owners, not {type(entry).__name__}")
    name = str(entry.get("name") or "")
    if not SLUG.match(name):
        raise Unreadable(f"{where}: a class's name is a slug, not {name!r}")
    match = entry.get("match")
    if not isinstance(match, dict) or not match:
        raise Unreadable(f"{where}: {name}'s match is a mapping of {', '.join(CLASS_FIELDS)}")
    unknown = sorted(set(match) - set(CLASS_FIELDS))
    if unknown:
        raise Unreadable(f"{where}: {name}'s match names {', '.join(unknown)}, and a class is "
                         f"stated in {', '.join(CLASS_FIELDS)}")
    clean = {}
    for field, value in match.items():
        if field in ADDRESS_FIELDS:
            try:
                clean[field] = str(ipaddress.ip_network(str(value), strict=False))
            except ValueError:
                raise Unreadable(f"{where}: {name}'s {field} {value!r} is not an address or "
                                 "prefix") from None
        else:
            from modules.sdn.match_rules import number
            n = number(value)
            if n is None or n < 0:
                raise Unreadable(f"{where}: {name}'s {field} {value!r} is not a number")
            clean[field] = n
    invariant = str(entry.get("invariant") or "")
    kind = invariant.split()[0] if invariant.split() else ""
    if kind not in INVARIANTS or (kind == "must_reach" and len(invariant.split()) != 2) or (
            kind == "untouchable" and invariant != "untouchable"):
        raise Unreadable(f"{where}: {name}'s invariant is 'untouchable' or 'must_reach "
                         f"<service>', not {invariant!r}")
    owners = entry.get("owners") or []
    if not isinstance(owners, list) or not all(isinstance(o, str) and o for o in owners):
        raise Unreadable(f"{where}: {name}'s owners are a list of names")
    reason = str(entry.get("reason") or "")
    if not reason:
        raise Unreadable(f"{where}: {name} says no reason")
    return {"name": name, "invariant": invariant, "owners": sorted(owners), "match": [clean],
            "source": f"NetBox: {where}", "reason": reason}


def flow_classes(devices: list, prefixes: list, services: list) -> list:
    """The network's protected flow classes, from its NetBox records (REST shapes or the
    export's), sorted by name: ``[{"name", "invariant", "owners", "match": [alternative],
    "source", "reason"}]``. Raises Unreadable naming a config-context entry not of its
    shape."""
    by_name = {_name(d): d for d in devices or []}
    out = []
    control = []
    for svc in services or []:
        if str(svc.get("name") or "") != SERVICE:
            continue
        ports = sorted(int(p) for p in svc.get("ports") or [])
        addrs = _service_addresses(svc, by_name)
        parent = _parent(svc)
        control.append((parent, addrs, ports))
    if control:
        out.append({"name": "control-channel", "invariant": "untouchable", "owners": [],
                    "match": [a for _p, addrs, ports in control
                              for a in _service_alts(6, "tcp", addrs, ports)],
                    "source": "NetBox: the openflow Service on " + ", ".join(
                        f"{p} ({', '.join(a)} TCP {', '.join(map(str, ports))})"
                        for p, a, ports in control),
                    "reason": "every switch's channel to its controller"})
    nets = _networks(prefixes)
    mgmt, said = [], []
    for d in devices or []:
        for words, address in _management(d):
            ip = ipaddress.ip_address(address)
            holding = sorted((n for n, _p in nets if n.version == ip.version and ip in n),
                             key=lambda n: -n.prefixlen)
            net = holding[0] if holding else ipaddress.ip_network(address)
            if net not in mgmt:
                mgmt.append(net)
                said.append(f"{net} (holding {_name(d)}'s {words} address {address})" if holding
                            else f"{net} ({_name(d)}'s {words} address, in no recorded prefix)")
    if mgmt:
        alts = []
        for net in mgmt:
            fam = "ipv6" if net.version == 6 else "ipv4"
            alts.append(_alt(eth_type=ETH_IPV6 if net.version == 6 else ETH_IPV4,
                             **{f"{fam}_src": str(net), f"{fam}_dst": str(net)}))
            if net.version == 4:
                alts.append(_alt(eth_type=ETH_ARP, arp_spa=str(net), arp_tpa=str(net)))
        out.append({"name": "management", "invariant": "untouchable", "owners": [],
                    "match": alts, "source": "NetBox: the management prefixes " + "; ".join(said),
                    "reason": "the path Mercury reaches every device on"})
    tagged = []
    for svc in services or []:
        if TAG not in _tags(svc):
            continue
        proto_word = _slug(svc.get("protocol")).lower()
        name = str(svc.get("name") or "").lower().replace(" ", "-")
        parent = _parent(svc)
        if proto_word not in PROTOCOLS or not SLUG.match(name):
            raise Unreadable(f"the Service {svc.get('name')!r} on {parent} is tagged {TAG}, and "
                             f"its protocol {proto_word or 'none'} or its name is not one a "
                             "class can be stated in (tcp, udp or sctp; a slug)")
        ports = sorted(int(p) for p in svc.get("ports") or [])
        addrs = _service_addresses(svc, by_name)
        tagged.append({"name": name, "invariant": f"must_reach {name}", "owners": [],
                    "match": _service_alts(PROTOCOLS[proto_word], proto_word, addrs, ports),
                    "source": f"NetBox: the Service {svc.get('name')} on {parent}, tagged {TAG}",
                    "reason": f"{svc.get('name')} ({proto_word} "
                              f"{', '.join(map(str, ports))} to {', '.join(addrs) or 'none'})"})
    seen, carriers = {}, {}
    for d in devices or []:
        ctx = (d.get("config_context") or {})
        entries = (ctx.get(CONTEXT_KEY[0]) or {}).get(CONTEXT_KEY[1]) if isinstance(
            ctx.get(CONTEXT_KEY[0]), dict) else None
        if entries is None:
            continue
        where = f"{_name(d)}'s config context {'.'.join(CONTEXT_KEY)}"
        if not isinstance(entries, list):
            raise Unreadable(f"{where} is a list of classes, not {type(entries).__name__}")
        for n, entry in enumerate(entries):
            c = _context_entry(entry, f"{where}[{n}]")
            key = (c["name"], json.dumps(c["match"], sort_keys=True))
            if key not in seen:
                seen[key] = c
                out.append(c)
            if _name(d) not in carriers.setdefault(key, []):
                carriers[key].append(_name(d))
    # C2928: a tagged Service's class takes the owners a config-context class of its name
    # gives (one class declared two ways, one of them unowned, refused its owner's own flows:
    # DHCP steering's reply drop under a `dhcp` Service tagged protected).
    owned = {}
    for c in seen.values():
        owned.setdefault(c["name"], [])
        owned[c["name"]] += [o for o in c.get("owners") or [] if o not in owned[c["name"]]]
    for c in tagged:
        c["owners"] = list(owned.get(c["name"]) or [])
    out += tagged
    # A class more than one device's context carries (a context NetBox applies to many, or to
    # all) is cited by every device carrying it, never by the first one read (C4148).
    for key, c in seen.items():
        names = carriers[key]
        if len(names) > 1:
            ctx = ".".join(CONTEXT_KEY)
            c["source"] = (f"NetBox: the config context {ctx} every device carries "
                           f"({len(names)}: {', '.join(names)})"
                           if len(names) == len(devices) else
                           f"NetBox: the config context {ctx} of {', '.join(names)} "
                           f"({len(names)} of {len(devices)} devices)")
    return sorted(out, key=lambda c: (c["name"], c["source"]))


# --------------------------------------------------------------------------- external owners

def cookie_number(value):
    """A cookie or mask as NetBox states it: an integer, or a string of hexadecimal (``0x…``)
    or decimal digits; None when it is neither or not a 64-bit unsigned number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        n = value
    elif isinstance(value, str):
        text = value.strip().lower().replace("_", "")
        try:
            n = int(text, 16) if text.startswith("0x") else int(text, 10)
        except ValueError:
            return None
    else:
        return None
    return n if 0 <= n <= COOKIE_ALL else None


def _ranges_meet(v1: int, m1: int, v2: int, m2: int) -> bool:
    """Whether two cookie ranges (each its value under its mask) hold a cookie in common."""
    return (v1 ^ v2) & m1 & m2 == 0


def _datapaths(devices) -> dict:
    """``{NetBox device name: its datapath id}`` from each device's ``openflow_datapath_id``."""
    out = {}
    for d in devices or []:
        if not isinstance(d, dict):
            continue
        dpid = str((d.get("custom_fields") or {}).get("openflow_datapath_id") or "")
        if re.fullmatch(r"[0-9a-fA-F]{16}", dpid) and int(dpid, 16):
            out[_name(d)] = int(dpid, 16)
    return out


def _external_entry(entry, where: str, datapaths: dict) -> dict:
    """One ``mercury.external_flow_owners`` entry as an owner, or raises Unreadable naming what
    is wrong with it (that entry alone; `external_owners` keeps the rest)."""
    from modules.sdn import flow_intent

    if not isinstance(entry, dict):
        raise Unreadable(f"{where}: an entry is a mapping of {', '.join(EXTERNAL_FIELDS)}, not "
                         f"{type(entry).__name__}")
    name = str(entry.get("name") or "")
    if not SLUG.match(name):
        raise Unreadable(f"{where}: an owner's name is a slug, not {name!r}")
    unknown = sorted(str(k) for k in set(entry) - set(EXTERNAL_FIELDS))
    if unknown:
        raise Unreadable(f"{where}: {name} names {', '.join(unknown)}, and an entry holds "
                         f"{', '.join(EXTERNAL_FIELDS)}")
    words = {}
    for field, top in (("owner", 100), ("reason", 300)):
        value = entry.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > top:
            raise Unreadable(f"{where}: {name}'s {field} is words, 1 to {top} characters")
        words[field] = value.strip()
    cookie, mask = cookie_number(entry.get("cookie")), cookie_number(entry.get("mask"))
    if cookie is None:
        raise Unreadable(f"{where}: {name}'s cookie {entry.get('cookie')!r} is not a 64-bit "
                         "number (write it as hexadecimal, 0x…)")
    if mask is None or mask == 0:
        raise Unreadable(f"{where}: {name}'s mask {entry.get('mask')!r} is not a non-zero 64-bit "
                         "number (a mask of 0 would claim every flow)")
    if cookie & ~mask & COOKIE_ALL:
        raise Unreadable(f"{where}: {name}'s cookie {cookie:#018x} has bits outside its mask "
                         f"{mask:#018x}, so which cookies it claims has two readings")
    if cookie == 0:
        raise Unreadable(f"{where}: {name}'s range ({cookie:#018x} under {mask:#018x}) claims "
                         "cookie 0, the controller's own flows' cookie")
    mercury_mask = ((1 << 16) - 1) << flow_intent.SHIFT
    if _ranges_meet(cookie, mask, flow_intent.PREFIX << flow_intent.SHIFT, mercury_mask):
        raise Unreadable(f"{where}: {name}'s range ({cookie:#018x} under {mask:#018x}) meets "
                         f"Mercury's own ({flow_intent.PREFIX:#06x} in the high 16 bits): "
                         "Mercury's flows are never another owner's")
    switches = entry.get("switches")
    scope = None
    if switches is not None:
        if not isinstance(switches, list) or not switches:
            raise Unreadable(f"{where}: {name}'s switches are a list of NetBox device names or "
                             "16-hex datapath ids (leave the key out for every switch)")
        scope = set()
        for s in switches:
            text = s.strip() if isinstance(s, str) else ""
            if re.fullmatch(r"(0x)?[0-9a-fA-F]{16}", text):
                scope.add(int(text[-16:], 16))
            elif text in datapaths:
                scope.add(datapaths[text])
            else:
                raise Unreadable(f"{where}: {name}'s switch {s!r} is neither a NetBox device "
                                 "with an openflow_datapath_id nor a 16-hex datapath id")
    return {"name": name, "owner": words["owner"], "reason": words["reason"], "cookie": cookie,
            "mask": mask, "cookie_hex": f"{cookie:#018x}", "mask_hex": f"{mask:#018x}",
            "switches": sorted(scope) if scope is not None else None,
            "source": f"NetBox: {where.split('[')[0]}"}


def external_owners(devices) -> dict:
    """The declared external flow owners (C3930), from each device's RENDERED config context
    ``mercury.external_flow_owners`` (NetBox's export, or its REST shape):
    ``{"owners": [owner], "refused": [{"where", "name", "error"}]}``, owners sorted by name.

    Never raises: an entry not of its shape is refused alone, with why, and the rest stand (the
    operator, 2026-11-19: a malformed entry never blocks Mercury's flow writes). A context
    rendered on several devices is read once per distinct entry. Two entries of one name that
    differ are both refused, and so are two whose ranges meet (a flow in both would have two
    owners)."""
    datapaths = _datapaths(devices)
    found, refused, seen = {}, [], set()

    def refuse(where, name, error):
        refused.append({"where": where, "name": name, "error": error})

    for d in devices or []:
        ctx = (d.get("config_context") or {}) if isinstance(d, dict) else {}
        top = ctx.get(EXTERNAL_KEY[0]) if isinstance(ctx, dict) else None
        if not isinstance(top, dict) or EXTERNAL_KEY[1] not in top:
            continue
        where = f"{_name(d)}'s config context {'.'.join(EXTERNAL_KEY)}"
        entries = top[EXTERNAL_KEY[1]]
        if not isinstance(entries, list):
            key = ("list", json.dumps(entries, sort_keys=True, default=str))
            if key not in seen:
                seen.add(key)
                refuse(where, "", f"{where} is a list of owners, not {type(entries).__name__}")
            continue
        for n, entry in enumerate(entries):
            key = ("entry", json.dumps(entry, sort_keys=True, default=str))
            if key in seen:
                continue
            seen.add(key)
            name = str(entry.get("name") or "") if isinstance(entry, dict) else ""
            try:
                owner = _external_entry(entry, f"{where}[{n}]", datapaths)
            except Unreadable as exc:
                refuse(f"{where}[{n}]", name, str(exc))
                continue
            held = found.setdefault(owner["name"], [])
            same = [o for o in held if {k: v for k, v in o.items() if k != "source"}
                    == {k: v for k, v in owner.items() if k != "source"}]
            if not same:
                held.append(owner)
    owners = []
    for name, got in sorted(found.items()):
        if len(got) > 1:
            ways = "; ".join(sorted(f"{x['cookie_hex']} under {x['mask_hex']}"
                                    + (f" on {len(x['switches'])} switches" if x["switches"]
                                       else "") for x in got))
            for o in got:
                refuse(o["source"].removeprefix("NetBox: "), name,
                       f"{name} is declared {len(got)} ways ({ways}), so which is meant is not "
                       "known: each is refused")
            continue
        owners.append(got[0])
    clash = set()
    for i, a in enumerate(owners):
        for b in owners[i + 1:]:
            same_switch = a["switches"] is None or b["switches"] is None or (
                set(a["switches"]) & set(b["switches"]))
            if same_switch and _ranges_meet(a["cookie"], a["mask"], b["cookie"], b["mask"]):
                clash |= {a["name"], b["name"]}
                for x, y in ((a, b), (b, a)):
                    refuse(x["source"].removeprefix("NetBox: "), x["name"],
                           f"{x['name']}'s range ({x['cookie_hex']} under {x['mask_hex']}) meets "
                           f"{y['name']}'s ({y['cookie_hex']} under {y['mask_hex']}), so a flow "
                           "in both would have two owners: each is refused")
    return {"owners": [o for o in owners if o["name"] not in clash], "refused": refused}


def app_owners(network: str, src=None) -> dict:
    """The flow owners of the app versions Mercury's record runs on *network*'s controllers
    (C3930: a deployed app's flows were drawn unauthorised, and the loop's unauthorised rule
    proposed removing them): each running version's manifest ``owns_flows``, held to a declared
    owner's rules (`_external_entry`: a non-zero mask, no bit outside it, never cookie 0 or
    Mercury's prefix), ``{"owners", "refused", "error"}``, each owner's ``kind`` "app". One app
    run at several versions with one range is one owner naming each. Reads Mercury's deploy
    records, and the registry only when a record runs an app; never raises."""
    from modules import controller_deploy_receipts as receipts
    from modules.apps import deploy_op

    out = {"owners": [], "refused": [], "error": ""}
    try:
        if src is None:
            from modules.apps import sources
            src = sources.Wired()
        listed = src.controllers(network)
        running: dict = {}
        for ctl in listed.get("controllers") or []:
            for name, version in deploy_op.record_set(receipts.record(network, ctl["name"])).items():
                running.setdefault((name, version), []).append(ctl["name"])
        registered = src.registered(network) if running else {}
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        out["error"] = (f"the apps Mercury deployed on {network} could not be read "
                        f"({type(exc).__name__}: {exc})")[:300]
        return out
    ranges: dict = {}
    for (name, version), ctls in sorted(running.items()):
        entry, why = deploy_op._version_entry(registered, name, version)
        where = f"{name} {version}'s manifest"
        if why:
            out["refused"].append({"where": where, "name": name, "error": why, "kind": "app"})
            continue
        owns = getattr(entry["manifest"], "owns_flows", None)
        if owns is None:
            continue
        ranges.setdefault((name, owns.cookie_prefix, owns.cookie_mask), []).append(
            (version, ctls))
    by_name: dict = {}
    for (name, cookie, mask), runs in sorted(ranges.items()):
        versions = ", ".join(v for v, _c in runs)
        ctls = ", ".join(sorted({c for _v, cs in runs for c in cs}))
        where = f"{name} {versions}'s manifest owns_flows"
        try:
            owner = _external_entry({"name": name, "owner": (f"the app {name} {versions}, "
                                                             "deployed by Mercury")[:100],
                                     "reason": f"its manifest's owns_flows, run on {ctls}"[:300],
                                     "cookie": cookie, "mask": mask}, where, {})
        except Unreadable as exc:
            out["refused"].append({"where": where, "name": name, "error": str(exc),
                                   "kind": "app"})
            continue
        by_name.setdefault(name, []).append(dict(owner, kind="app", source=where))
    for name, got in sorted(by_name.items()):
        if len(got) > 1:
            for o in got:
                out["refused"].append({"where": o["source"], "name": name, "kind": "app",
                                       "error": (f"{name}'s running versions declare "
                                                 f"{len(got)} ranges, so which flows are its "
                                                 "is not known: each is refused")})
            continue
        out["owners"].append(got[0])
    return out


def with_app_owners(external: dict, apps: dict) -> dict:
    """*external* (`external_owners`' answer) with *apps*' (`app_owners`') owners added; an app's
    range that meets a declared owner's (on a switch they share) is refused, naming both, and
    the declared owner stands (C3930)."""
    owners = list((external or {}).get("owners") or [])
    refused = list((external or {}).get("refused") or []) + list(apps.get("refused") or [])
    for a in apps.get("owners") or []:
        met = next((d for d in owners if (d["switches"] is None or a["switches"] is None
                                          or set(d["switches"]) & set(a["switches"]))
                    and _ranges_meet(a["cookie"], a["mask"], d["cookie"], d["mask"])), None)
        if met is not None:
            refused.append({"where": a["source"], "name": a["name"], "kind": "app", "error": (
                f"{a['name']}'s range ({a['cookie_hex']} under {a['mask_hex']}) meets "
                f"{met['name']}'s ({met['cookie_hex']} under {met['mask_hex']}), declared in "
                f"{met['source']}: the declared owner stands")})
            continue
        owners.append(a)
    if apps.get("error"):
        refused.append({"where": "Mercury's deploy records", "name": "", "kind": "app",
                        "error": apps["error"]})
    return dict(external or {}, owners=owners, refused=refused)


def external_owner_of(owners, cookie, dpid=None):
    """The declared external owner (`external_owners`' entry) of a flow carrying *cookie* on
    switch *dpid*, or None. A cookie that is not a number has none."""
    if not isinstance(cookie, int) or isinstance(cookie, bool):
        return None
    try:
        dp = int(dpid) if dpid is not None and not isinstance(dpid, bool) else None
    except (TypeError, ValueError):
        dp = None
    for o in owners or []:
        if cookie & o["mask"] == o["cookie"] and (o.get("switches") is None
                                                  or dp in o["switches"]):
            return o
    return None


def external_words(owner: dict) -> str:
    """How a flow of a declared external owner is said: its owner, then its declaration; a
    deployed app's (`app_owners`, C3930) as that app's, from its manifest."""
    if owner.get("kind") == "app":
        return (f"{owner['owner']} ({owner['reason']}; cookies {owner['cookie_hex']} under "
                f"{owner['mask_hex']}, from {owner['source']})")
    return (f"external: {owner['owner']} ({owner['name']}: {owner['reason']}; cookies "
            f"{owner['cookie_hex']} under {owner['mask_hex']}, declared in {owner['source']})")


# --------------------------------------------------------------------------- overlap

def _meet(field: str, a, b) -> bool:
    if field in ADDRESS_FIELDS:
        try:
            x = ipaddress.ip_network(str(a).strip(), strict=False)
            y = ipaddress.ip_network(str(b).strip(), strict=False)
        except ValueError:
            return True                       # an unreadable value is not shown apart
        return x.version == y.version and x.overlaps(y)
    from modules.sdn.match_rules import number
    return number(a) is None or number(b) is None or number(a) == number(b)


def _inside(field: str, rule_value, class_value) -> bool:
    """Whether the rule's value is inside the class's (it names the class's own traffic)."""
    if field in ADDRESS_FIELDS:
        try:
            x = ipaddress.ip_network(str(rule_value).strip(), strict=False)
            y = ipaddress.ip_network(str(class_value).strip(), strict=False)
        except ValueError:
            return False
        return x.version == y.version and x.subnet_of(y)
    from modules.sdn.match_rules import number
    return number(rule_value) is not None and number(rule_value) == number(class_value)


def _implied(match: dict) -> dict:
    """*match* with the EtherType and IP protocol its fields imply (OpenFlow's prerequisites:
    an IPv4 field means 0x0800, a TCP port means protocol 6), so an unset prerequisite is not
    read as any."""
    from modules.sdn.match_rules import normalise
    m = normalise(dict(match or {}))
    if "eth_type" not in m:
        if any(k.startswith("ipv4_") for k in m):
            m["eth_type"] = ETH_IPV4
        elif any(k.startswith("ipv6_") for k in m):
            m["eth_type"] = ETH_IPV6
        elif any(k.startswith("arp_") for k in m):
            m["eth_type"] = ETH_ARP
    if "ip_proto" not in m:
        for word, number_ in PROTOCOLS.items():
            if any(k.startswith(word + "_") for k in m):
                m["ip_proto"] = number_
    return m


def overlap(match: dict, cls: dict) -> list:
    """How *match* (a rule's) meets class *cls*: the alternative it meets and each of its fields
    with both values, ``[words]``; ``[]`` when it meets none."""
    m = _implied(match)
    for alt in cls.get("match") or []:
        if all(_meet(f, m[f], v) for f, v in alt.items() if f in m):
            return [f"{f} {m[f]} meets the class's {v}" if f in m
                    else f"{f} unset in the rule (so every {f}) meets the class's {v}"
                    for f, v in sorted(alt.items())]
    return []


def names_class(match: dict, cls: dict) -> bool:
    """Whether *match* names *cls*'s own traffic: it meets an alternative and one of its address
    or port fields is inside that alternative's (never by breadth alone)."""
    m = _implied(match)
    for alt in cls.get("match") or []:
        if all(_meet(f, m[f], v) for f, v in alt.items() if f in m) and any(
                f in m and _inside(f, m[f], v) for f, v in alt.items()
                if f in ADDRESS_FIELDS + PORT_FIELDS):
            return True
    return False


# --------------------------------------------------------------------------- the set

def derive(body: dict) -> dict:
    """The protected set of an export's *body* (or NetBox's records in its kinds): ``{"objects":
    {device: device_objects}, "classes", "switches": {dpid: device}, "ports": {device: {number:
    interface}}}``. Raises Unreadable."""
    devices = list(body.get("devices") or [])
    interfaces = list(body.get("interfaces") or [])
    vlans, prefixes = list(body.get("vlans") or []), list(body.get("prefixes") or [])
    by_device: dict = {}
    for i in interfaces:
        by_device.setdefault(_name(i.get("device")) or str(i.get("device") or ""), []).append(i)
    objects, switches, ports = {}, {}, {}
    for d in devices:
        name = _name(d)
        site = _slug(d.get("site"))
        local_vlans = [v for v in vlans if not _slug(v.get("site")) or _slug(v.get("site")) == site]
        objects[name] = device_objects(d, by_device.get(name, []), local_vlans, prefixes)
        dpid = str((d.get("custom_fields") or {}).get("openflow_datapath_id") or "")
        if re.fullmatch(r"[0-9a-fA-F]{16}", dpid) and int(dpid, 16):
            switches[str(int(dpid, 16))] = name
        numbered = {}
        for i in by_device.get(name, []):
            n = (i.get("custom_fields") or {}).get("openflow_port")
            if isinstance(n, int) and not isinstance(n, bool) or (isinstance(n, str)
                                                                    and n.isdigit()):
                numbered[str(int(n))] = _name(i)
        ports[name] = numbered
    return {"objects": objects, "switches": switches, "ports": ports,
            "external": external_owners(devices),
            "classes": flow_classes(devices, prefixes, body.get("services") or [])}


def _digest(pset: dict) -> str:
    return hashlib.sha256(json.dumps({k: pset.get(k) for k in ("objects", "classes", "switches",
                                                                "ports")},
                                     sort_keys=True).encode()).hexdigest()


#: The sets `read_once` blocks hold, by network: ``[blocks open, the set or None]``.
_once: dict = {}
_once_mu = threading.Lock()


@contextlib.contextmanager
def read_once(network: str):
    """``with read_once(network):`` every `for_network(network)` inside the block, on any
    thread, answers the block's one reading of the set (C2782's review: a deploy batch runs
    one pipeline per device, and each asked for the set, a whole NetBox read when no export
    is committed, so 900 devices were 900 reads). One batch is judged against one reading,
    as a plan binds one; the reading ends with the last open block."""
    with _once_mu:
        slot = _once.setdefault(network, [0, None])
        slot[0] += 1
    try:
        yield
    finally:
        with _once_mu:
            slot[0] -= 1
            if slot[0] <= 0:
                _once.pop(network, None)


def for_network(network: str) -> dict:
    """*network*'s protected set: ``{"state": "ok"|"none"|"unreadable", "source", "sha256",
    "objects", "classes", "switches", "ports", "error"}``. From the committed NSOT export,
    else NetBox read now; ``none`` for a network whose devices are not NetBox's (said in
    ``source``); ``unreadable`` with ``error`` naming why. Inside `read_once` for *network*,
    the block's one reading."""
    with _once_mu:
        slot = _once.get(network)
        kept = slot[1] if slot else None
    if kept is not None:
        return copy.deepcopy(kept)
    got = _for_network(network)
    with _once_mu:
        slot = _once.get(network)
        if slot is not None and slot[1] is None:
            slot[1] = copy.deepcopy(got)
    return got


def _for_network(network: str) -> dict:
    from modules.inventory import source_config
    from modules.nsot import export as X

    out = {"state": "unreadable", "source": "", "sha256": "", "objects": {}, "classes": [],
           "switches": {}, "ports": {}, "external": {"owners": [], "refused": []}, "error": ""}
    try:
        source = (source_config.load(network) or {}).get("source") or "local"
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        out["error"] = f"{network}'s inventory source could not be read: {exc}"[:300]
        return out
    if source != source_config.SOURCE_NETBOX:
        out.update(state="none", source=(
            f"{network}'s devices come from {source!r}, not NetBox, so no protected objects "
            "or NetBox classes are derived: only the controller connection's control channel "
            "is guarded (with its devices from NetBox, the management path and the protected "
            "services are too)"))
        return out
    got = X.read(network)
    if got["ok"]:
        doc, out["source"] = got["export"], f"the committed NSOT export {got['sha256'][:12]}"
    elif got.get("absent"):
        built = X.build(network)
        if not built["ok"]:
            out["error"] = (f"{network} has no committed NSOT export and NetBox could not be "
                            f"read now ({built['error']}), so the protected set is unknown")
            return out
        doc = X.parse(built["bytes"])
        out["source"] = f"NetBox read now ({doc['sha256'][:12]}; no export is committed)"
    else:
        out["error"] = f"{network}'s committed NSOT export cannot be used: {got['error']}"
        return out
    try:
        out.update(derive(doc.get("body") or {}))
    except Unreadable as exc:
        out["error"] = f"{network}'s protected set is not of its shape: {exc}"
        return out
    out["external"] = with_app_owners(out["external"], app_owners(network))
    out["state"], out["sha256"] = "ok", str(doc.get("sha256") or "")
    return out


def external_for_network(network: str) -> dict:
    """*network*'s declared external flow owners for DRAWING and DETECTING (C3930): ``{"state":
    "ok"|"none"|"unreadable", "owners", "refused", "source", "error"}``, from the COMMITTED NSOT
    export only (readers take what is committed, and a reader every 30 s never asks NetBox), so
    a declaration counts once it is exported and committed. Never raises. ``none`` where the
    network has no committed export or its devices are not NetBox's; ``unreadable`` where the
    export does not verify. A write's guard reads the owners through `for_network` instead,
    NetBox read now where nothing is committed."""
    from modules.inventory import source_config
    from modules.nsot import export as X

    out = {"state": "unreadable", "owners": [], "refused": [], "source": "", "error": ""}
    try:
        if ((source_config.load(network) or {}).get("source") or "local") \
                != source_config.SOURCE_NETBOX:
            out.update(state="none", source=f"{network}'s devices are not NetBox's")
            return out
        got = X.read(network)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        out["error"] = f"{network}'s NSOT export could not be read: {exc}"[:300]
        return out
    if got.get("absent"):
        out.update(state="none", source=f"{network} has no committed NSOT export")
        return out
    if not got["ok"]:
        out["error"] = f"{network}'s committed NSOT export cannot be used: {got['error']}"
        return out
    found = with_app_owners(
        external_owners(list((got["export"].get("body") or {}).get("devices") or [])),
        app_owners(network))
    out.update(state="ok", owners=found["owners"], refused=found["refused"],
               source=f"the committed NSOT export {got['sha256'][:12]}")
    return out


# --------------------------------------------------------------------------- flows

def _vlan_number(value):
    from modules.sdn.match_rules import number
    n = number(value)
    if n is None:
        return None
    return n & 0x0FFF if n & OFPVID_PRESENT else n


def _object_hits(pset: dict, dpid, flow: dict) -> list:
    """The protected objects *flow* (on switch *dpid*) names: its in_port and OUTPUT ports by
    NetBox's ``openflow_port``, and a VLAN it matches or sets."""
    device = pset.get("switches", {}).get(str(dpid))
    hits = []
    if device:
        objs = pset["objects"].get(device) or {"interfaces": {}, "vlans": {}}
        numbers = pset.get("ports", {}).get(device) or {}
        named = [("in_port", (flow.get("match") or {}).get("in_port"))]
        named += [("an OUTPUT action", a.get("port")) for a in flow.get("actions") or []
                  if isinstance(a, dict) and a.get("type") == "OUTPUT"]
        for what, port in named:
            iface = numbers.get(str(port)) if port is not None else None
            if iface and iface in objs["interfaces"]:
                hits.append(f"{what} {port} is {device}'s {iface}, protected: "
                            f"{objs['interfaces'][iface]}")
        vlan_sets = {str(k): v for k, v in objs["vlans"].items()}
    else:
        vlan_sets = {}
        for dev, objs in sorted(pset.get("objects", {}).items()):
            for vid, why in objs["vlans"].items():
                vlan_sets.setdefault(str(vid), f"{why}, on {dev}")
    vids = [("vlan_vid", (flow.get("match") or {}).get("vlan_vid"))]
    vids += [("a SET_FIELD vlan_vid", a.get("value")) for a in flow.get("actions") or []
             if isinstance(a, dict) and a.get("type") == "SET_FIELD"
             and a.get("field") == "vlan_vid"]
    for what, value in vids:
        vid = _vlan_number(value) if value is not None else None
        if vid is not None and str(vid) in vlan_sets:
            hits.append(f"{what} {vid} is the protected VLAN {vid}: {vlan_sets[str(vid)]}")
    return hits


def flow_refusal(pset: dict, changes: list, dpid, connection: dict, *, writer: str) -> str:
    """Why *changes* (`flow_ops`' ask's) on switch *dpid* may not run for *writer* (``person``,
    ``response``, ``reapply``, or an owner's name such as ``app:dns-blacklist``), or ``""``:
    the controller connection's control channel (`control_plane`, C2022), then the NetBox
    classes *writer* does not own, then the protected objects a flow names. An unreadable
    *pset* refuses every change, naming why."""
    return flow_refusal_detail(pset, changes, dpid, connection, writer=writer)["words"]


def app_owner(name: str) -> str:
    """The owner name an app's flows are written as, the one a class's ``owners`` names to let
    the app write its traffic (docs/LAB9_NETBOX_STEPS.md: ``"owners": ["app:dns_blacklist"]``)."""
    return f"app:{name}"


def app_classes_refusal(pset: dict, manifests) -> str:
    """Why an app deploy of *manifests* (``{name: Manifest}``) may not run, or ``""`` (C2784):
    each protected class an app's manifest says it owns (``owns_flows.classes``) must be one of
    the network's classes (`for_network`'s *pset*) whose owners name the app (`app_owner`). A
    class the set does not hold, or one whose owners do not name the app, is refused, naming the
    app, the class, its owners and its NetBox source; an app that claims no class is not asked
    about, and an unreadable set refuses only a deploy whose apps claim one."""
    claims = []
    for name, m in sorted((manifests or {}).items()):
        owns = getattr(m, "owns_flows", None)
        for cls in (getattr(owns, "classes", None) or ()):
            claims.append((name, cls))
    if not claims:
        return ""
    if (pset or {}).get("state") == "unreadable":
        return (f"the protected set could not be read ({pset.get('error')}), so "
                f"{claims[0][0]}'s claim on the protected class {claims[0][1]} cannot be "
                f"checked against its owners: nothing is sent ({CITATION})")
    by_name = {c.get("name"): c for c in (pset or {}).get("classes") or []}
    for name, cls in claims:
        held = by_name.get(cls)
        if held is None:
            return (f"{name}'s manifest says it owns the protected class {cls}, and the "
                    f"network's protected set holds no class of that name (its classes: "
                    f"{', '.join(sorted(by_name)) or 'none'}; {pset.get('source') or 'no source'}"
                    f"): declare it with {app_owner(name)} among its owners, or take it out of "
                    f"the manifest. Nothing is sent ({CITATION})")
        if app_owner(name) not in (held.get("owners") or []):
            owners = ", ".join(held.get("owners") or []) or "none"
            return (f"{name}'s manifest says it owns the protected class {cls} "
                    f"({held.get('invariant')}; {held.get('source')}), and the class's owners "
                    f"are {owners}, not {app_owner(name)}: nothing is sent ({CITATION})")
    return ""


#: The closed loop's writer (`flow_ops.plan`'s ``writer``, passed by the response's own code,
#: never read from an ask): a response matches one source's address, so it meets every class
#: with a field it leaves unset, and is written only where the class names it among its owners;
#: its preview then says what of the class it takes (`owned_class_words`; Lab 9 Part B,
#: 2026-11-20).
RESPONSE_WRITER = "response"


def serving_flows(cls: dict, flows, match: dict) -> list:
    """The switch's live *flows* that serve class *cls* (their match names the class's own
    traffic, `names_class`) and could take a packet *match* takes (not disjoint from it)."""
    from modules.sdn.flow_ops import disjoint
    return [f for f in flows or [] if names_class(f.get("match") or {}, cls)
            and not disjoint(f.get("match") or {}, match)]


def owned_class_words(flow: dict, cls: dict, flows, writer: str) -> str:
    """What a write *writer* owns of class *cls* does to the class's packets, for its preview:
    the class names *writer* among its owners, so the flow is written, and the switch's live
    *flows* serving the class in the flow's table above it take what they match first (each
    named by its priority). Never a claim that the flow takes none of the class: what those
    flows do not match (another port, another MAC, another source port) is the flow's."""
    match = flow.get("match") or {}
    table, prio = int(flow.get("table_id") or 0), int(flow.get("priority") or 0)
    serving = serving_flows(cls, flows, match)
    above = sorted({int(f.get("priority") or 0) for f in serving
                    if int(f.get("table_id") or 0) == table and int(f.get("priority") or 0) > prio})
    lead = (f"its match meets the protected class {cls['name']} ({cls['invariant']}; "
            f"{cls['source']}), which names {writer} among its owners, so it is written")
    if not above:
        return (f"{lead}; no flow on this switch serving that class sits above it in table "
                f"{table}, so it takes the class's packets it matches")
    at = (f"priority {above[0]}" if len(above) == 1
          else f"priorities {above[0]} to {above[-1]}")
    return (f"{lead}; the class's flows above it in table {table} ({at}, this flow {prio}) take "
            "the packets they match first, and it takes the class's packets they do not match")


def taken_first(flow: dict, flows, classes) -> list:
    """The switch's live *flows* in *flow*'s table, above it, that could take a packet it takes
    and serve none of *classes* (the network's every class, so "serving no protected class" is
    true of each): each takes what it matches first, so *flow* never acts on those packets
    (said in a response's preview, never refused: it leaves them as they were)."""
    from modules.sdn.flow_ops import disjoint
    match = flow.get("match") or {}
    table, prio = int(flow.get("table_id") or 0), int(flow.get("priority") or 0)
    serving = {id(f) for c in classes or () for f in serving_flows(c, flows, match)}
    return [f for f in flows or [] if int(f.get("table_id") or 0) == table
            and int(f.get("priority") or 0) > prio and id(f) not in serving
            and not disjoint(f.get("match") or {}, match)]


#: What of the protected set refused a flow write, as its record names it (`refused_by`).
GUARDS = {"control_channel": "the control channel", "class": "a protected flow class",
          "object": "a protected object", "unreadable": "the protected set, unreadable"}
#: The citation every class and object refusal ends with (`flow_refusal_detail`).
CITATION = "B, C2379"


def refused_by(guard: str, name: str, *, invariant: str = "", source: str = "", met=(),
               citation: str = "") -> dict:
    """One thing of the protected set that refused a write, as the refusal's record keeps it
    (`flow_intent.record_refusal`, C2944): its *guard* (a `GUARDS` key), its *name*, the
    class's *invariant* and NetBox *source*, what of the write *met* it, in words, and the
    refusal's *citation*."""
    return {"guard": guard, "name": name, "invariant": invariant, "source": source,
            "met": [str(m) for m in met], "citation": citation}


def _classes_met_words(n: int, verb: str, meets: list, writer: str) -> str:
    """The refusal of change *n* (0-based) meeting each ``(class, met)`` of *meets* (C3043):
    one class in the words it always had, more each named with its own owners."""
    def owners(cls):
        return ", ".join(cls.get("owners") or []) or "none"

    if len(meets) == 1:
        (cls, met), = meets
        return (f"change {n + 1} {verb} a flow whose match meets the protected class "
                f"{cls['name']} ({cls['invariant']}; {cls['source']}): "
                f"{'; '.join(met)}. Its owners are {owners(cls)}, and this write is "
                f"{writer}'s: nothing is sent ({CITATION})")
    each = "; and ".join(f"the protected class {cls['name']} ({cls['invariant']}; "
                         f"{cls['source']}): {'; '.join(met)}, its owners {owners(cls)}"
                         for cls, met in meets)
    return (f"change {n + 1} {verb} a flow whose match meets {each}; this write is "
            f"{writer}'s: nothing is sent ({CITATION})")


def flow_refusal_detail(pset: dict, changes: list, dpid, connection: dict, *,
                        writer: str, switch_flows=None) -> dict:
    """`flow_refusal` with what refused, for the record of a refused write (C2944):
    ``{"words", "by": [`refused_by`], "notes"}``; *words* ``""`` and *by* empty when nothing
    refuses. *by* names what the refusal's words name: the control channel, every class the
    first refused change met (C3043) or the objects it named, or the set that could not be
    read.

    Which classes a write may meet is ownership alone, as before. For a response's added flow
    (*writer* `RESPONSE_WRITER`), *notes* says, for its preview, what of each class it owns and
    meets it takes (`owned_class_words`) and which other flows above it keep what they match
    (`taken_first`), read from *switch_flows* (the switch's live flows as the plan read them)."""
    from modules.sdn import control_plane

    channel = control_plane.refusal_detail(changes, connection, who=writer)
    if channel["words"]:
        return {"words": channel["words"], "by": [refused_by(
            "control_channel", "control channel", invariant="untouchable",
            source=f"the controller connection {(connection or {}).get('name') or ''}".strip(),
            met=channel["met"], citation=channel["citation"])]}
    if pset.get("state") == "unreadable":
        return {"words": (f"the protected set could not be read ({pset.get('error')}), so no "
                          "flow can be checked against it: nothing is sent"),
                "by": [refused_by("unreadable", "the protected set",
                                  met=[str(pset.get("error") or "")])]}
    notes, will_not = [], []
    for n, change in enumerate(changes or []):
        do = change.get("do")
        flows = []
        if do == "add_flow":
            flows = [("adds", change.get("flow") or {}, False)]
        elif do == "edit_flow":
            # The edited flow is Mercury's own, asked when it was added; what it becomes is new.
            flows = [("edits to", change.get("flow") or {}, False)]
        elif do == "remove_flow":
            flows = [("removes", change.get("target") or {}, True)]
        for verb, flow, removal in flows:
            match = flow.get("match") or {}
            said = writer == RESPONSE_WRITER and do == "add_flow" and bool(switch_flows)
            meets = []                       # C3043: every class the flow meets, each named
            for cls in pset.get("classes") or []:
                if writer in (cls.get("owners") or []):
                    if said and overlap(match, cls):
                        notes.append(f"Change {n + 1}: "
                                     f"{owned_class_words(flow, cls, switch_flows, writer)}.")
                    continue
                if removal:
                    if not names_class(match, cls):
                        continue
                    met = overlap(match, cls)
                else:
                    met = overlap(match, cls)
                    if not met:
                        continue
                meets.append((cls, met))
            if meets:
                return {"words": _classes_met_words(n, verb, meets, writer),
                        "by": [refused_by("class", cls["name"], invariant=cls["invariant"],
                                          source=cls["source"], met=met, citation=CITATION)
                               for cls, met in meets]}
            if said:
                first = taken_first(flow, switch_flows, pset.get("classes") or [])
                if first:
                    from modules.sdn.flow_ops import flow_words
                    notes.append(
                        f"Change {n + 1}: {len(first)} flow{'s' if len(first) != 1 else ''} "
                        "serving no protected class sit above it in its table and take what "
                        "they match first, so this flow does not act on those packets: "
                        + "; ".join(flow_words(f) for f in first[:5])
                        + (f"; and {len(first) - 5} more" if len(first) > 5 else "") + ".")
                    # C4131: those of them with actions forward what they take, so the
                    # response's drop or rate limit never reaches it; said where the preview
                    # says what will not happen, never a warning alone.
                    onward = [f for f in first if f.get("actions")]
                    if onward:
                        will_not.append(
                            f"Change {n + 1} does not drop or limit what {len(onward)} "
                            f"flow{'s' if len(onward) != 1 else ''} above it forward first "
                            f"(the highest at priority "
                            f"{max(int(f.get('priority') or 0) for f in onward)}): those "
                            "packets are forwarded as before.")
            if not removal:
                hits = _object_hits(pset, dpid, flow)
                if hits:
                    return {"words": (
                        f"change {n + 1} {verb} a flow naming a protected object: "
                        f"{'; '.join(hits)}. No write may: nothing is sent ({CITATION})"),
                        "by": [refused_by("object", h, citation=CITATION) for h in hits]}
    return {"words": "", "by": [], "notes": notes, "will_not": will_not}


def switch_note(pset: dict, dpid) -> str:
    """What the guard could not compare on switch *dpid*, said in the preview, or ``""``."""
    if pset.get("state") == "none":
        return pset.get("source", "")
    if pset.get("state") == "ok" and str(dpid) not in (pset.get("switches") or {}):
        return (f"switch {dpid} is no device NetBox names by its openflow_datapath_id, so its "
                "ports are not compared with the protected objects (its VLANs are, with every "
                "device's)")
    return ""
