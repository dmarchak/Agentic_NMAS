"""nsot/blast_radius.py — what else Mercury loses reach to while one device restarts (P.14,
gate 6; cutover blocker 6, 2026-10-10).

From records, never a probe: committed intent gives every device's IPv4 and global IPv6
interfaces (each a subnet it is attached to; each family's paths judged apart, C2723), and this
host's own interface addresses say which
subnets Mercury is attached to. Devices and subnets form a graph; a device is reachable while a
path joins one of Mercury's subnets to a subnet holding the device's management address. The
blast radius of restarting X is every device reachable with X present and unreachable without
it.

Two rules make it conservative, never optimistic:
- **A switch's VLAN subnets go down with it.** A `Vlan<n>` interface is a switch routing a
  VLAN it most likely carries at layer 2 too, so its subnets are removed with it (other
  members of that VLAN may hang off it). A subnet carried at layer 2 by a switch with no
  address in it cannot be seen from intent at all: the result says so.
- An interface intent marks shut is no attachment.

What it cannot say, stated with the answer: routing may not follow every link (a path intent
connects that the routing does not use still counts as reach); a device with no committed
intent is no node; and this host's addresses are read where Mercury runs.
"""

import ipaddress
import logging
import re

log = logging.getLogger(__name__)

CAVEAT = ("from committed intent's IPv4 and global IPv6 subnets and this host's addresses, "
          "each family's paths walked apart: a device Mercury reaches over IPv4 is judged over "
          "IPv4, and one it reaches over IPv6 alone over IPv6 (the family a device is managed "
          "over is not read here); a path the routing does not use still counts as reach, and "
          "a switch carrying a subnet at layer 2 with no address in it is not seen")


def _attachments(intents: dict) -> dict:
    """``{device: [(network, interface_name), ...]}`` for every addressed, not-shut interface
    in committed intent: its IPv4 subnet and its global IPv6 ones (`neighbours.ipv6_links`,
    C2723; link-local joins nothing, since every interface holds fe80::/64)."""
    from modules.neighbours import ipv6_links

    out = {}
    for host, hv in (intents or {}).items():
        rows = []
        for iface in (hv or {}).get("interfaces") or []:
            if iface.get("shutdown"):
                continue
            rows += [(net, iface.get("name", "")) for net in sorted(ipv6_links(iface), key=str)]
            raw = (iface.get("ipv4") or "").strip()
            if not raw:
                continue
            try:
                ip = ipaddress.ip_interface(raw.replace(" ", "/"))
            except ValueError:
                continue
            rows.append((ip.network, iface.get("name", "")))
        out[host] = rows
    return out


def _why(attach: dict, mine: list) -> str:
    """CAVEAT, and each family intent holds that this host holds no subnet of, so a path over
    it alone is not judged and the answer says so (a device reached only over it is never
    counted cut, which must not read as safe)."""
    held = sorted({n.version for rows in attach.values() for n, _name in rows})
    unjudged = [v for v in held if not any(n.version == v for n in mine)]
    return CAVEAT + "".join(f"; a path over IPv{v} alone is not judged: this host holds no "
                            f"IPv{v} subnet" for v in unjudged)


def _cut(before: dict, after: dict, mine: list, gone: str = "") -> set:
    """The devices a path reaches from Mercury's subnets over *before*'s links and not over
    *after*'s (*gone* removed with its VLAN subnets), each address family walked on its own:
    a path does not change family inside a device, so an IPv4 subnet never leads to an IPv6
    one (C2723). A device Mercury reaches over IPv4 is judged over IPv4, as before C2723; one
    it reaches over IPv6 alone is judged over IPv6 (C4511: counting a device cut when only its
    IPv6 path goes named 10 of the host's 12 devices behind a switch Mercury reaches them
    around over IPv4)."""
    reach = {}
    for version in (4, 6):
        own = [n for n in mine if n.version == version]
        b, a = ({d: [(n, name) for n, name in rows if n.version == version]
                 for d, rows in links.items()} for links in (before, after))
        reach[version] = ((_reachable(b, own), _reachable(a, own, gone=gone)) if own
                          else (set(), set()))
    (b4, a4), (b6, a6) = reach[4], reach[6]
    return (b4 - a4) | ((b6 - b4) - a6)


def _addresses(intents: dict) -> dict:
    """``{device: {ip, ...}}``: every address a device holds (its management address is one)."""
    out = {}
    for host, hv in (intents or {}).items():
        found = set()
        for iface in (hv or {}).get("interfaces") or []:
            raw = (iface.get("ipv4") or "").strip()
            try:
                found.add(ipaddress.ip_interface(raw.replace(" ", "/")).ip)
            except ValueError:
                pass
        out[host] = found
    return out


def _reachable(attach: dict, mine: list, gone: str = "") -> set:
    """The devices a path reaches from Mercury's subnets, *gone* removed with its VLAN
    subnets."""
    removed_nets = {net for net, name in attach.get(gone, [])
                    if name.lower().startswith("vlan")} if gone else set()
    nets_of = {d: {n for n, _name in rows} - removed_nets
               for d, rows in attach.items() if d != gone}
    frontier = {n for n in mine if n not in removed_nets}
    seen_nets, seen_devs = set(frontier), set()
    while frontier:
        nxt = set()
        for dev, nets in nets_of.items():
            if dev in seen_devs or not (nets & frontier):
                continue
            seen_devs.add(dev)
            nxt |= nets - seen_nets
        seen_nets |= nxt
        frontier = nxt
    return seen_devs


def radius(intents: dict, host_networks: list, device: str) -> dict:
    """PURE. ``{"state", "cut", "attached", "why"}`` for restarting *device*.

    *state* is ``known`` (``cut`` lists the devices Mercury loses reach to, sorted, possibly
    none) or ``unknown`` with *why* (no intent for the device, or no subnet of this host's
    holds any device)."""
    attach = _attachments(intents)
    if device not in attach:
        return {"state": "unknown", "cut": [], "attached": [],
                "why": f"{device} has no committed intent, so its links are not known"}
    mine = []
    for net in host_networks or []:
        try:
            mine.append(ipaddress.ip_network(net, strict=False))
        except ValueError:
            continue
    devices_on_mine = sorted(d for d, rows in attach.items()
                             if any(n in mine for n, _ in rows))
    if not devices_on_mine:
        return {"state": "unknown", "cut": [], "attached": [],
                "why": ("no subnet this host is on holds any device's interface, so where "
                        "Mercury attaches to the network is not known")}
    cut = sorted(_cut(attach, attach, mine, gone=device) - {device})
    return {"state": "known", "cut": cut, "attached": devices_on_mine,
            "why": _why(attach, mine)}


def radius_of_shutdowns(intents: dict, host_networks: list, device: str, down) -> dict:
    """PURE. ``{"state", "cut", "why"}`` for a program that shuts *down* (interface names, as
    `expected_effects.canonical` gives them) on *device* (C2240's sibling, R5 of 2026-10-30:
    a router's link shut cut Mercury's only path to a switch, and Deploy said nothing while Reload says it
    for a whole device). *cut* is every device, *device* included, a path reaches from
    Mercury's subnets now and not once those interfaces are down; ``unknown`` with *why* when
    the graph cannot be built. The same graph as `radius`, so the same caveat."""
    from modules.nsot.expected_effects import canonical

    gone = {canonical(n) for n in (down or [])}
    attach = _attachments(intents)
    if device not in attach:
        return {"state": "unknown", "cut": [],
                "why": f"{device} has no committed intent, so its links are not known"}
    mine = []
    for net in host_networks or []:
        try:
            mine.append(ipaddress.ip_network(net, strict=False))
        except ValueError:
            continue
    if not any(n in mine for rows in attach.values() for n, _name in rows):
        return {"state": "unknown", "cut": [],
                "why": ("no subnet this host is on holds any device's interface, so where "
                        "Mercury attaches to the network is not known")}
    after = dict(attach)
    after[device] = [(n, name) for n, name in attach[device] if canonical(name) not in gone]
    cut = sorted(_cut(attach, after, mine))
    return {"state": "known", "cut": cut, "why": _why(attach, mine)}


#: Why the deploy's guard refuses (C4356), the CLAUDE.md rule it holds.
REPAIR_ROUTE = "a change to that path needs a repair route independent of it"


def _address_of(mgmt_ip):
    """The management address as an address, a ``/len`` and a zone left off; None when it
    does not read as one (empty, a hostname)."""
    text = str(mgmt_ip or "").strip().split("%", 1)[0].split("/", 1)[0]
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


def _holding_line(running: list, header: str, address) -> tuple:
    """``(line, static)``: the captured line under *header* that gives it the management
    *address*, in the address's own family: the static line naming the address first, else a
    dynamic one (``ip address dhcp``; ``ipv6 address dhcp`` or ``autoconfig``), whose lease's
    address the configuration cannot show; ``("", False)`` when neither."""
    from modules.nsot.removal import _same_address, virtual_holds

    fam = "ip" if address.version == 4 else "ipv6"
    dynamic = ""
    for line, chain in running:
        words = line.split()
        if chain == (header,) and virtual_holds(words, str(address)):
            return line.strip(), True                   # C4361: HSRP's or VRRP's address
        if chain != (header,) or len(words) < 3 or words[:2] != [fam, "address"]:
            continue
        if _same_address(words[2], str(address)):
            return line.strip(), True
        if not dynamic and (words[2] == "dhcp" or (fam == "ipv6" and words[2] == "autoconfig")):
            dynamic = line.strip()
    return dynamic, False


#: Lines that move an interface out of the routing table its address is reached in, or make
#: it a layer-2 port, each removing its addresses (refusing by resemblance is safe).
_VRF = re.compile(r"^(?:no\s+)?(?:ip\s+)?vrf\s+forwarding\b", re.I)


def _takes_down(line: str, held: str, address) -> str:
    """What program *line*, inside the section of the interface whose captured *held* line
    gives it the management *address*, does to that address, or ``""`` when it keeps it."""
    from modules.nsot.removal import _same_address

    words = line.split()
    low = [w.lower() for w in words]
    if low in (["shutdown"], ["shut"]):
        return "takes it down"
    fam, how = held.split()[0], held.split()[2]       # ip or ipv6: the held line's family
    if low[:3] == ["no", fam, "address"]:
        arg = words[3] if len(words) > 3 else ""
        if not arg or arg == how or _same_address(arg, str(address)):
            return "removes that address"
        return ""
    if fam == "ip" and low[:2] == ["ip", "address"] and len(words) >= 3 \
            and "secondary" not in low and "secondary" not in held.split():
        # IPv4's primary address is replaced by the next one set (IPv6 adds, never replaces).
        if words[2] != how and not _same_address(words[2], str(address)):
            return "replaces that address"
        return ""
    if low[:2] == [fam, "unnumbered"]:
        return "replaces that address with another interface's"
    if _VRF.match(line.strip()):
        return "moves it to another VRF, which removes its addresses"
    if low == ["switchport"]:
        return "makes it a switch port, which removes its addresses"
    if low[:1] == ["encapsulation"]:
        return "changes its encapsulation, the VLAN its address is reached on"
    return ""


#: A line that changes an interface's state or addressing, judged when the management address
#: cannot be read (an unreadable read neither passes nor fails).
_CHANGES_INTERFACE = re.compile(
    r"^(?:shut|shutdown)$|^(?:no\s+)?(?:ip|ipv6)\s+(?:address|unnumbered)\b|"
    r"^(?:no\s+)?(?:ip\s+)?vrf\s+forwarding\b|^switchport$|^encapsulation\b", re.I)


def _range_members(spec: str):
    """The interfaces an ``interface range`` names (``Gi1/0/1 - 4, Loopback0``), or None when
    it cannot be expanded (a macro, a shape not read)."""
    out = []
    for part in (spec or "").split(","):
        part = part.strip()
        span = re.fullmatch(r"([A-Za-z-]+\s*(?:\d+/)*)(\d+)\s*-\s*(\d+)", part)
        if span:
            first, last = int(span.group(2)), int(span.group(3))
            if last < first or last - first > 4096:
                return None
            prefix = span.group(1).replace(" ", "")
            out += [f"{prefix}{n}" for n in range(first, last + 1)]
        elif re.fullmatch(r"[A-Za-z-]+\s*[\d/.:]+", part):
            out.append(part.replace(" ", ""))
        else:
            return None
    return out or None


def _targets(line: str, chain: tuple) -> tuple:
    """``(names, gone, header)`` for one program line: the interfaces its section (or, for a
    top-level ``no interface``/``default interface``, the line itself) acts on; *names* None
    for a range that cannot be expanded, ``[]`` outside any interface."""
    text = line.strip()
    if not chain:
        gone = re.match(r"^(?:no|default)\s+interface\s+(\S+)$", text, re.I)
        return ([gone.group(1)] if gone else []), bool(gone), text
    header = chain[0]
    if len(chain) != 1 or not header.lower().startswith("interface "):
        return [], False, header
    spec = header.split(None, 1)[1]
    if spec.lower().startswith("range "):
        return _range_members(spec.split(None, 1)[1] if " " in spec else ""), False, header
    return [spec], False, header


def management_path_refusals(device: str, mgmt_ip: str, captured: str, commands) -> list:
    """THE deploy's management-path guard (C4356), its sentences (`management_path_findings`'
    ``words``), one each naming what was compared and both operands, or ``[]``."""
    return [f["words"] for f in management_path_findings(device, mgmt_ip, captured, commands)]


def _plain_effect(text: str, gone: bool, what: str = "it") -> str:
    """What sending *text* does to the interface (*what*: "it", or "its parent <name>"), in a
    person's words (C4386)."""
    if gone:
        return f"removing {what}"
    if text.lower() in ("shutdown", "shut"):
        return f"shutting {what}"
    return f"sending `{text}` to {what}"


def management_path_findings(device: str, mgmt_ip: str, captured: str, commands) -> list:
    """THE deploy's management-path guard (C4356): why *commands* would take down the
    interface Mercury manages *device* on, one sentence each naming what was compared and both
    operands, or ``[]``. Every deploy's plan and apply asks it (`routes.deploy.plan_devices`,
    `apply_batch`; the restore's `routes.golden.restore_plan` and `routes.deploy.run_targets`).

    The interface holding *mgmt_ip* (the inventory's address, the one Mercury connects to, IPv4
    or IPv6; a ``/len`` left off) in *captured*, the configuration the confirm is bound to: the
    candidates are THE reading Mode B, the heal and command plans share
    (`removal.management_path`), each judged by its own line in the address's family
    (`_holding_line`): an interface whose static line names the address, else, only when none
    does, one addressed by DHCP or autoconfiguration in that family, whose lease's address the
    configuration cannot show. Refused when the program, in that interface's section (an
    ``interface range`` including it counts; one that cannot be expanded is refused), shuts
    it (``shutdown``, ``shut``), removes or replaces that address, makes it unnumbered, moves
    it to another VRF, makes it a switch port, or changes a sub-interface's encapsulation; or
    removes or resets the interface (`no interface`, `default interface`); or shuts, removes or
    resets the parent of the sub-interface holding it. A management address that does not
    read (empty, a hostname) refuses any change to an interface's state or address, saying
    so: an unreadable read neither passes nor fails.

    A stated choice: an access port in the VLAN of the SVI holding the address (Mode B's and
    the command plans' resemblance rule, `removal.management_refusal`) is not refused here: on
    a switch managed through its VLAN 1 it would refuse every ordinary access-port shutdown,
    and a cut of the links behind the SVI is the blast radius's to judge.

    A shutdown that cuts Mercury's path to ANOTHER device (`radius_of_shutdowns`, the plan's
    `reach_lost`) is not judged here: a person's Deploy goes ahead with it said in Expected
    effects and the repair route named in the stated reason (C2243), and the plan engine and
    the heal refuse it themselves. The interface carrying the device's own management address
    the blast radius cannot see: the device stays joined to Mercury's subnet through its other
    interfaces, so a shut loopback cuts no link; it cuts the address."""
    from modules.nsot import ifnames
    from modules.nsot.removal import _chains, management_path

    out, done = [], set()
    program = _chains("\n".join(str(c) for c in commands or []))
    address = _address_of(mgmt_ip)
    if address is None:
        # Nothing to compare an interface with: a change to any interface's state or address
        # is refused, saying so; a program that changes none passes.
        for line, chain in program:
            text = line.strip()
            names, gone, header = _targets(line, chain)
            if names == [] or header in done or not (gone or _CHANGES_INTERFACE.match(text)):
                continue
            done.add(header)
            what = names[0] if names and len(names) == 1 else f"`{header}`"
            where = "" if gone else f" under {header}"
            out.append({"words": (
                f"{device}'s management address could not be read ({mgmt_ip!r} is not "
                f"an IPv4 or IPv6 address), so whether {what} carries it cannot be "
                f"compared: the program sends `{text}`{where}, and a change to an "
                "interface's state or address is refused until the address reads (an "
                "unreadable read neither passes nor fails)"), "plain": (
                f"Mercury won't do this: it cannot read the address it reaches {device} on, so "
                f"it cannot tell whether changing {what} would cut Mercury off from {device}. "
                f"Correct {device}'s management address in its inventory first")})
        return out
    running = _chains(captured or "")
    found = {}
    for header in management_path(running, str(address)):
        line, static = _holding_line(running, header, address)
        if line:
            found[header] = (line, static)
    # A static line naming the address is where it is; a DHCP or autoconfigured interface is
    # a candidate only when no interface holds it statically.
    static = {h: v for h, v in found.items() if v[1]}
    held = static or found
    for line, chain in program:
        text = line.strip()
        names, gone, header = _targets(line, chain)
        if names is None:
            if header not in done and held and _CHANGES_INTERFACE.match(text):
                done.add(header)
                mine = ", ".join(h.split(None, 1)[1] for h in sorted(held))
                out.append({"words": (
                    f"`{header}` cannot be expanded into the interfaces it names, so "
                    f"whether it includes {mine}, which carries {device}'s management "
                    f"address {address}, cannot be compared: the program sends `{text}` "
                    f"under it, and Mercury refuses what it cannot compare; "
                    f"{REPAIR_ROUTE}"), "plain": (
                    f"Mercury won't do this: {mine} carries {address}, the address Mercury "
                    f"reaches {device} on, and Mercury cannot tell whether `{header}` includes "
                    f"it. Name the interfaces one by one, leaving {mine} out")})
            continue
        for held_header, (holding, is_static) in sorted(held.items()):
            mine = held_header.split(None, 1)[1]
            if held_header in done:
                continue
            parent = mine.split(".", 1)[0] if "." in mine else ""
            if any(ifnames.same_interface(n, mine) for n in names):
                effect = ("removes or resets the interface" if gone
                          else _takes_down(text, holding, address))
                where = "" if gone else f" under interface {mine}"
            elif parent and any(ifnames.same_interface(n, parent) for n in names):
                effect = ("removes or resets its parent" if gone else
                          "takes it down" if text.lower() in ("shutdown", "shut") else "")
                where = "" if gone else f" under its parent {parent}"
            else:
                continue
            if not effect:
                continue
            done.add(held_header)
            holds = (f"holds {address}" if is_static else
                     f"is addressed by `{holding}`, so it may hold {address}")
            target = mine if any(ifnames.same_interface(n, mine) for n in names) else parent
            out.append({"words": (
                f"{mine} carries {device}'s management address {address}, the address "
                f"Mercury reaches it on (the captured configuration: interface {mine} "
                f"{holds}; the program sends `{text}`{where}, which {effect}), so this "
                f"deploy would cut Mercury's own path to {device}; {REPAIR_ROUTE}"), "plain": (
                f"Mercury won't do this: {mine} carries {address}, the address Mercury reaches "
                f"{device} on, so "
                + _plain_effect(text, gone, "it" if target == mine else f"its parent {parent}")
                + f" would cut Mercury off from {device}. Change the management path from "
                "another route first")})
    return out


def host_networks(addrs=None) -> list:
    """This host's IPv4 and global IPv6 networks, from its interfaces (loopback and
    link-local left out, C2723), read every time; *addrs* is `psutil.net_if_addrs()`'s answer
    when given."""
    import socket

    if addrs is None:
        import psutil
        addrs = psutil.net_if_addrs()
    out = []
    for _name, entries in addrs.items():
        for a in entries:
            if a.family not in (socket.AF_INET, socket.AF_INET6) or not a.netmask:
                continue
            try:
                if a.family == socket.AF_INET:
                    net = ipaddress.ip_network(f"{a.address}/{a.netmask}", strict=False)
                else:
                    # psutil says an IPv6 mask as an address ("ffff:ffff:ffff:ffff::"), which
                    # `ip_network` takes only as a prefix length.
                    bits = bin(int(ipaddress.IPv6Address(a.netmask))).count("1")
                    net = ipaddress.ip_network(f"{a.address.split('%')[0]}/{bits}",
                                               strict=False)
            except ValueError:
                continue
            if not (net.is_loopback or net.is_link_local):
                out.append(str(net))
    return out


def for_device(repo: str, device: str) -> dict:
    """The radius of restarting *device* in the network whose repository is *repo*: committed
    intent read in two git calls (`neighbours.committed_intents`), this host's networks read
    now. A failure to read either is ``unknown`` with its reason, never "none"."""
    from modules.neighbours import committed_intents

    intents, error = committed_intents(repo)
    if not intents and error:
        return {"state": "unknown", "cut": [], "attached": [], "why": error}
    try:
        nets = host_networks()
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        return {"state": "unknown", "cut": [], "attached": [],
                "why": f"this host's addresses could not be read ({exc})"}
    return radius(intents, nets, device)
