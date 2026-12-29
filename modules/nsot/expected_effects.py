"""nsot/expected_effects.py

What a change INTENDS, so verify can tell an intended effect from a failure (C506, board
approved 2026-10-06).

Verify compared COUNTS before and after. So a program's own `shutdown` counted as a loss and
was rolled back, and because interfaces were counted, not named, a cable move that downs Gi3
and brings up Gi4 netted to zero and would hide an untouched interface lost at the same moment.

This module answers two questions, both by NAME:

* :func:`derive`: the effects the program itself implies. An interface section it shuts is
  expected to go down; one it brings up (`no shutdown`) is expected to be up when verify ends.
* :func:`interface_states`: each interface's state from the read verify already makes
  (`show interfaces | include (line protocol|Internet address)`).

and :func:`judge` compares them: an interface up before and down after that the program did
not shut is UNEXPECTED (a hard failure, rolled back after a short settle), one it shut is
expected, and one it brings up that is not up is the intended end state not reached.
"""

import re

#: IOS abbreviations, longest first, to the name `show interfaces` prints.
_ABBREVIATIONS = (
    ("tengigabitethernet", "TenGigabitEthernet"), ("te", "TenGigabitEthernet"),
    ("gigabitethernet", "GigabitEthernet"), ("gi", "GigabitEthernet"),
    ("fastethernet", "FastEthernet"), ("fa", "FastEthernet"),
    ("ethernet", "Ethernet"), ("et", "Ethernet"),
    ("port-channel", "Port-channel"), ("po", "Port-channel"),
    ("loopback", "Loopback"), ("lo", "Loopback"),
    ("tunnel", "Tunnel"), ("tu", "Tunnel"),
    ("vlan", "Vlan"), ("vl", "Vlan"),
)

_STATE_LINE = re.compile(r"^(\S+) is (administratively down|up|down|deleted)[^,]*, "
                         r"line protocol is (up|down)", re.I)


def canonical(name: str) -> str:
    """*name* as `show interfaces` prints it (`Gi3` -> `GigabitEthernet3`); unknown prefixes are
    returned as given."""
    m = re.match(r"^([A-Za-z-]+)\s*([0-9/.:]+)$", (name or "").strip())
    if not m:
        return (name or "").strip()
    word, number = m.group(1).lower(), m.group(2)
    for short, full in _ABBREVIATIONS:
        if word == short:
            return full + number
    return m.group(1) + number


def interface_states(output: str) -> dict:
    """``{interface: "up" | "down" | "admin_down"}`` from the interfaces read; "up" only when
    the line protocol is up. Empty when nothing could be parsed (the caller then falls back to
    counting, and says so)."""
    states = {}
    for line in (output or "").splitlines():
        m = _STATE_LINE.match(line.strip())
        if not m:
            continue
        name, admin, proto = m.group(1), m.group(2).lower(), m.group(3).lower()
        if admin == "administratively down":
            states[name] = "admin_down"
        elif proto == "up":
            states[name] = "up"
        else:
            states[name] = "down"
    return states


def derive(commands) -> dict:
    """The interface effects the program implies: ``{"down": [...], "up": [...]}``, sorted
    canonical names. Within an `interface X` section, `shutdown` expects X down and
    `no shutdown` expects X up; the last of the two in a section wins, as on the device."""
    effect = {}
    current = None
    for raw in commands or []:
        line = (raw or "").rstrip()
        stripped = line.strip()
        if not stripped or stripped == "!":
            continue
        if not line.startswith(" ") and not line.startswith("\t"):
            m = re.match(r"^interface\s+(\S+)", stripped, re.I)
            current = canonical(m.group(1)) if m else None
            if stripped.lower() in ("exit", "end"):
                current = None
            continue
        if current is None:
            continue
        if stripped.lower() == "shutdown":
            effect[current] = "down"
        elif stripped.lower() == "no shutdown":
            effect[current] = "up"
    return {"down": sorted(n for n, e in effect.items() if e == "down"),
            "up": sorted(n for n, e in effect.items() if e == "up")}


_REMOVES_INTERFACE = re.compile(r"^(?:no|default)\s+interface\s+(\S+)$", re.I)


def touched(commands) -> list:
    """The interfaces the program changes, sorted canonical names (C2751): each `interface X`
    section holding at least one line (`derive`'s sections, read the same way), and each
    interface a top-level `no interface X` or `default interface X` removes or resets. Any
    line in a section counts, `shutdown` or not: an address, an OSPF setting or an
    encapsulation changed there drops the link's adjacency too, so the link's far end is in
    the deploy's planned window (`pipeline._declare_link_windows`, before the send)."""
    out = set()
    current = None
    for raw in commands or []:
        line = (raw or "").rstrip()
        stripped = line.strip()
        if not stripped or stripped == "!":
            continue
        if not line.startswith(" ") and not line.startswith("\t"):
            m = re.match(r"^interface\s+(\S+)", stripped, re.I)
            current = canonical(m.group(1)) if m else None
            gone = _REMOVES_INTERFACE.match(stripped)
            if gone:
                out.add(canonical(gone.group(1)))
            continue
        if current is not None:
            out.add(current)
    return sorted(out)


#: A routing process's top-level line, removed or entered: ``(no, words, rest)``.
_ROUTER = re.compile(r"^(no\s+)?(router ospfv3|ipv6 router ospf|router ospf|router bgp)\b(.*)$",
                     re.I)


def _process_kind(words: str) -> str:
    words = " ".join(words.lower().split())
    return {"router bgp": "bgp", "router ospf": "ospf"}.get(words, "ospfv3")


def _bgp_ports(hv: dict, peer=None) -> set:
    """The interfaces *hv*'s committed BGP sessions run over, each peer's (or *peer*'s alone):
    its `update-source`, else the interface whose IPv4 or IPv6 subnet holds the peer."""
    import ipaddress

    from modules.neighbours import ipv6_links, _v4

    lines = [(x or "").strip() for x in
             (((hv.get("routing") or {}).get("bgp") or {}).get("neighbors") or [])]
    sources = {}
    peers = []
    for line in lines:
        m = re.match(r"^neighbor (\S+) (update-source|remote-as) (\S+)", line)
        if m and m.group(2) == "update-source":
            sources[m.group(1)] = m.group(3)
        elif m:
            peers.append(m.group(1))
    out = set()
    for addr in ([peer] if peer else peers):
        if addr in sources:
            out.add(sources[addr])
            continue
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            continue
        for iface in hv.get("interfaces") or []:
            v4 = _v4(iface.get("ipv4", ""))
            nets = ipv6_links(iface) | ({v4.network} if v4 is not None else set())
            if any(ip.version == n.version and ip in n for n in nets):
                out.add(iface.get("name", ""))
    return out


def _routing_lines(commands, intents: dict, host: str) -> list:
    """Each line of a program's routing processes that changes adjacencies with no interface
    section of its own (C2797), one parse for the window and for verify (C4513): ``{"kind"
    (ospf, ospfv3 or bgp), "section" (the process, as its header reads), "line", "interfaces"
    (from *host*'s committed intent), "peers" (BGP's addresses), "ends" (whether the line ends
    what runs there, rather than starting it or naming it)}``. In `router ospf`, a
    `passive-interface X` (or `no`) names X, `passive-interface default` and `shutdown` every
    interface the process could run on, a `network … area` (or `no`) each interface whose
    address it covers; the same in `router ospfv3` (or `ipv6 router ospf`) but its networks;
    in `router bgp`, a `neighbor X shutdown` or any `no neighbor X …` names X's interface
    (`_bgp_ports`); a removed process (`no router …`) names every interface it runs on. Of
    those, a `passive-interface`, a `shutdown`, a removed `network`, a removed process, a
    `neighbor X shutdown` and a removed neighbour (`no neighbor X` or `no neighbor X
    remote-as …`) end what runs there."""
    from modules import neighbours as N

    hv = N._lines((intents or {}).get(host) or {})
    ifaces = hv.get("interfaces") or []
    procs = (hv.get("routing") or {}).get("ospf") or []
    networks = [n for p in procs for n in p.get("networks") or []]
    bgp_peers = [m.group(1) for m in (
        re.match(r"^neighbor (\S+) remote-as ", (x or "").strip())
        for x in ((hv.get("routing") or {}).get("bgp") or {}).get("neighbors") or []) if m]

    def could_run(kind) -> set:
        if kind == "ospf":
            return {i.get("name", "") for i in ifaces
                    if not N._no_adjacency(i) and (N._v4(i.get("ipv4", "")) is not None)
                    and any(N._covered(N._v4(i["ipv4"]).ip, n) for n in networks)}
        if kind == "ospfv3":
            return {i.get("name", "") for i in ifaces
                    if i.get("ospfv3") and not N._no_adjacency(i)}
        return _bgp_ports(hv)

    out, current = [], None
    for raw in commands or []:
        line = (raw or "").rstrip()
        stripped = line.strip()
        if not stripped or stripped == "!":
            continue
        if not line[0].isspace():
            m = _ROUTER.match(stripped)
            current = None
            if m and m.group(1):
                kind = _process_kind(m.group(2))
                out.append({"kind": kind, "line": stripped, "ends": True,
                            "section": f"{' '.join(m.group(2).lower().split())}"
                                       f"{m.group(3).rstrip()}",
                            "interfaces": could_run(kind),
                            "peers": bgp_peers if kind == "bgp" else []})
            elif m:
                current = (_process_kind(m.group(2)), " ".join(stripped.split()))
            continue
        if current is None:
            continue
        kind, label = current
        hit, peers, ends = None, [], False
        removed = bool(re.match(r"^no\s", stripped, re.I))
        if kind in ("ospf", "ospfv3"):
            passive = re.match(r"^(?:no\s+)?passive-interface\s+(\S+)$", stripped, re.I)
            if passive:
                name = passive.group(1)
                hit = could_run(kind) if name.lower() == "default" else {name}
                ends = not removed
            elif kind == "ospf" and re.match(r"^(?:no\s+)?network\s", stripped, re.I):
                statement = re.sub(r"^no\s+", "", stripped, flags=re.I)
                hit = {i.get("name", "") for i in ifaces
                       if N._v4(i.get("ipv4", "")) is not None
                       and N._covered(N._v4(i["ipv4"]).ip, statement)}
                ends = removed
            elif stripped.lower() in ("shutdown", "no shutdown"):
                hit = could_run(kind)
                ends = not removed
        else:
            m = re.match(r"^(no\s+)?neighbor\s+(\S+)(.*)$", stripped, re.I)
            rest = m.group(3).strip().lower() if m else ""
            if m and (m.group(1) or rest == "shutdown"):
                hit, peers = _bgp_ports(hv, m.group(2)), [m.group(2)]
                ends = (rest == "shutdown" and not m.group(1)) or (
                    bool(m.group(1)) and (rest == "" or rest.startswith("remote-as")))
        if hit is not None:
            out.append({"kind": kind, "section": label, "line": stripped, "ends": ends,
                        "interfaces": hit, "peers": peers})
    return out


def routing_touched(commands, intents: dict, host: str) -> tuple:
    """``(interfaces, sections)``: what a program's routing-process lines change the adjacencies
    on, with no interface section of their own (C2797; each line as `_routing_lines` reads
    it). Interfaces from *host*'s committed intent (*intents*, every device's), sorted
    canonical names; *sections* names each process whose lines did so, so a caller with no
    readable intent can still say what it cannot resolve."""
    lines = _routing_lines(commands, intents, host)
    return (sorted({canonical(n) for r in lines for n in r["interfaces"] if n}),
            sorted({r["section"] for r in lines}))


def _routing_drops(commands, intents: dict, host: str, drops: list) -> list:
    """C4513: the adjacencies a program's routing-process lines end (`_routing_lines`' "ends":
    a `passive-interface`, a process `shutdown`, a removed `network` or process, a BGP
    neighbour shut or removed), each with why, beside *drops* (those its shut interfaces
    end), none twice. OSPF and OSPFv3 by committed intent's adjacencies on the interfaces the
    line names, BGP by the peer's address."""
    import ipaddress

    from modules.neighbours import expected as expected_adjacencies

    ending = [r for r in _routing_lines(commands, intents, host) if r["ends"]]
    if not ending:
        return []
    have = {(d.get("proto"), _addr(d.get("address")) if d.get("proto") == "bgp"
             else d.get("rid"), canonical(d.get("via", ""))) for d in drops}
    out = []
    by_iface = {}
    for r in ending:
        for n in r["interfaces"]:
            by_iface.setdefault((r["kind"], canonical(n)), r)
    for adj in expected_adjacencies(intents, host):
        via = canonical(adj.get("via", ""))
        r = by_iface.get((adj["proto"], via)) if adj["proto"] in ("ospf", "ospfv3") else None
        if r is None or (adj["proto"], adj.get("rid", ""), via) in have:
            continue
        have.add((adj["proto"], adj.get("rid", ""), via))
        out.append({"proto": adj["proto"], "peer": adj.get("peer", ""),
                    "rid": adj.get("rid", ""), "address": adj.get("address", ""), "via": via,
                    "why": f"its adjacency is on {via}, and the program's {r['section']} line "
                           f"\"{r['line']}\" ends it there"})
    try:
        from modules.neighbours import addresses
        owners = addresses(intents)
    except Exception:                          # noqa: BLE001
        owners = {}
    for r in ending:
        if r["kind"] != "bgp":
            continue
        for peer in r["peers"]:
            if ("bgp", _addr(peer)) in {(k, a) for k, a, _v in have}:
                continue
            have.add(("bgp", _addr(peer), ""))
            try:
                owner = owners.get(ipaddress.ip_address(peer), "")
            except ValueError:
                owner = ""
            out.append({"proto": "bgp", "peer": owner, "rid": "", "address": peer,
                        "via": "", "why": f"the program's {r['section']} line "
                                          f"\"{r['line']}\" ends the session"})
    return out


def _ospf_on(commands, interface: str) -> bool:
    """Whether the program enables OSPF on *interface* (`ip ospf N area A` in its section)."""
    current = None
    for raw in commands or []:
        line = (raw or "").rstrip()
        if line and not line[0].isspace():
            m = re.match(r"^interface\s+(\S+)", line.strip(), re.I)
            current = canonical(m.group(1)) if m else None
        elif current == interface and re.match(r"^(ip ospf \d+ area|ipv6 ospf \d+ area|"
                                                r"ospfv3 \d+ ipv6 area)", line.strip()):
            return True
    return False


def _interface_networks(hv: dict) -> dict:
    """``{canonical interface: ip_network}`` of the IPv4 addresses intent gives *hv*'s
    interfaces."""
    import ipaddress

    out = {}
    for iface in (hv or {}).get("interfaces") or []:
        address = (iface.get("ipv4") or "").split()
        if len(address) == 2:
            try:
                out[canonical(iface.get("name", ""))] = ipaddress.ip_interface(
                    f"{address[0]}/{address[1]}").network
            except ValueError:
                continue
    return out


def _rip_drops(hv: dict, down: set) -> list:
    """C2244: what RIP and RIPng lose on the interfaces the program shuts, from committed
    intent. RIP has no adjacency table: verify counts the sources `show ip protocols` lists
    (`pipeline._parse_rip_sources`), so every source on a shut interface's IPv4 subnet is
    expected to go quiet, when intent runs RIP (``routing.rip``). RIPng's are the next hops
    `show ipv6 rip next-hops` lists by interface, so every next hop on a shut interface that
    intent enables RIPng on (``ripng_interface``) is expected to go."""
    drops = []
    routing = hv.get("routing") or {}
    if routing.get("rip"):
        nets = _interface_networks(hv)
        for name in sorted(down):
            if name in nets:
                drops.append({"proto": "rip", "peer": f"every source on {name}'s subnet "
                                                      f"{nets[name]}",
                              "rid": "", "address": "", "via": name,
                              "subnet": str(nets[name]),
                              "why": f"RIP hears its sources on {name}, which the program "
                                     "shuts"})
    for iface in hv.get("interfaces") or []:
        name = canonical(iface.get("name", ""))
        enabled = [r for r in iface.get("ripng_interface") or [] if r.get("enable")]
        if name in down and enabled:
            drops.append({"proto": "ripng", "peer": f"every next hop on {name}", "rid": "",
                          "address": "", "via": name,
                          "why": f"RIPng ({', '.join(r.get('name', '') for r in enabled)}) "
                                 f"runs on {name}, which the program shuts"})
    return drops


def for_device(intents: dict, host: str, commands, host_networks=None) -> dict:
    """Every effect the program implies on *host*, derived, never declared (C506 phase 2):

    * ``down``, ``up``: interfaces the program shuts and brings up (:func:`derive`);
    * ``adjacencies_drop``: each adjacency committed intent puts on an interface the program
      shuts (OSPF and OSPFv3, by interface), and each BGP session sourced from one
      (`neighbor X update-source IFACE`) or to a peer on one's subnet, with why; and each its
      routing-process lines end (`_routing_drops`, C4513: a `passive-interface`, a removed
      `network`, a neighbour shut), so verify does not call those losses unexpected;
    * ``may_form``: an interface the program brings up with OSPF enabled on it: an adjacency
      may form there, required only if a person declares who it is with;
    * ``reach_lost``: when the program shuts an interface, the devices Mercury loses its path
      to (`blast_radius.radius_of_shutdowns`, this device included), or ``unknown`` and why.
      *host_networks* this host's subnets; None reads them now.

    Read from committed intent, never the device: what the plan shows is what verify uses."""
    import ipaddress

    from modules.neighbours import expected as expected_adjacencies

    fx = derive(commands)
    down = set(fx["down"])
    hv = intents.get(host) or {}
    drops = []
    for adj in expected_adjacencies(intents, host):
        if adj["proto"] in ("ospf", "ospfv3") and canonical(adj.get("via", "")) in down:
            drops.append({"proto": adj["proto"], "peer": adj.get("peer", ""),
                          "rid": adj.get("rid", ""), "address": adj.get("address", ""),
                          "via": canonical(adj["via"]),
                          "why": f"its adjacency is on {canonical(adj['via'])}, which the "
                                 "program shuts"})
    drops += _rip_drops(hv, down)
    bgp_lines = (((hv.get("routing") or {}).get("bgp") or {}).get("neighbors") or [])
    sources = {}
    for line in bgp_lines:
        m = re.match(r"^neighbor (\S+) update-source (\S+)", (line or "").strip())
        if m:
            sources[m.group(1)] = canonical(m.group(2))
    nets = _interface_networks(hv)
    owners = {}
    try:
        from modules.neighbours import addresses
        owners = addresses(intents)
    except Exception:                          # noqa: BLE001
        owners = {}
    for line in bgp_lines:
        m = re.match(r"^neighbor (\S+) remote-as (\S+)", (line or "").strip())
        if not m:
            continue
        peer = m.group(1)
        why = ""
        if sources.get(peer) in down:
            why = f"it is sourced from {sources[peer]}, which the program shuts"
        else:
            try:
                addr = ipaddress.ip_address(peer)
            except ValueError:
                continue
            for name in sorted(down):
                net = nets.get(name)
                if net is not None and addr.version == net.version and addr in net:
                    why = f"its peer is on {name}'s subnet, and the program shuts {name}"
                    break
        if why:
            try:
                owner = owners.get(ipaddress.ip_address(peer), "")
            except ValueError:
                owner = ""
            drops.append({"proto": "bgp", "peer": owner, "rid": "", "address": peer,
                          "via": sources.get(peer, ""), "why": why})
    drops += _routing_drops(commands, intents, host, drops)
    reach_lost = None
    if fx["down"]:
        from modules.nsot import blast_radius
        try:
            nets = blast_radius.host_networks() if host_networks is None else host_networks
            reach_lost = blast_radius.radius_of_shutdowns(intents, nets, host, fx["down"])
        except Exception as exc:                # noqa: BLE001 (said, never raised)
            reach_lost = {"state": "unknown", "cut": [],
                          "why": f"this host's addresses could not be read ({exc})"}
    return {"down": fx["down"], "up": fx["up"], "adjacencies_drop": drops,
            "may_form": [{"proto": "ospf", "via": n} for n in fx["up"] if _ospf_on(commands, n)],
            "reach_lost": reach_lost}


def _addr(value: str) -> str:
    import ipaddress
    try:
        return str(ipaddress.ip_address((value or "").strip()))
    except ValueError:
        return (value or "").strip().lower()


def expected_ids(drops, proto: str) -> set:
    """The identities of *proto*'s adjacencies expected to drop: OSPF and OSPFv3 by the peer's
    router-id (what `show ip ospf neighbor` prints as Neighbor ID), BGP by the peer's address.
    An adjacency whose identity intent does not give (no explicit router-id) is not counted as
    expected, so its loss still fails verify: the safe reading."""
    key = "address" if proto == "bgp" else "rid"
    return {(_addr(d.get(key)) if proto == "bgp" else d.get(key))
            for d in drops or [] if d.get("proto") == proto and d.get(key)}


def neighbour_ids(snapshot: dict, proto: str) -> set:
    """The identities a neighbour read holds for *proto*: OSPF's neighbour router-ids, BGP's
    ESTABLISHED peers' addresses (what verify counts)."""
    info = ((snapshot or {}).get("protocols") or {}).get(proto) or {}
    if proto == "bgp":
        return {_addr(p.get("neighbor")) for p in info.get("peers") or []
                if p.get("established")}
    if proto == "rip":
        # C2244: RIP's sources by gateway (`pipeline._parse_rip_sources`).
        return {_addr(s.get("gateway")) for s in info.get("sources") or [] if s.get("gateway")}
    if proto == "ripng":
        # RIPng's next hops, each with the interface it is heard on (`_parse_ripng_next_hops`).
        return {f"{_addr(h.get('address'))}@{canonical(h.get('interface', ''))}"
                for h in info.get("next_hops") or [] if h.get("address")}
    return set(info.get("neighbors") or [])


def expected_gone(drops, proto: str, snapshot: dict) -> set:
    """The identities in *snapshot*'s read of *proto* that *drops* expect to go: OSPF's and
    BGP's by identity (`expected_ids`); RIP's sources by a shut interface's subnet, and RIPng's
    next hops by the shut interface they are heard on (C2244: neither has an identity intent
    gives)."""
    import ipaddress

    have = neighbour_ids(snapshot, proto)
    mine = [d for d in drops or [] if d.get("proto") == proto]
    if proto == "rip":
        nets = []
        for d in mine:
            try:
                nets.append(ipaddress.ip_network(d.get("subnet", ""), strict=False))
            except ValueError:
                continue
        out = set()
        for gateway in have:
            try:
                addr = ipaddress.ip_address(gateway)
            except ValueError:
                continue
            if any(addr.version == n.version and addr in n for n in nets):
                out.add(gateway)
        return out
    if proto == "ripng":
        vias = {canonical(d.get("via", "")) for d in mine}
        return {h for h in have if h.rsplit("@", 1)[-1] in vias}
    return expected_ids(drops, proto) & have


# ---------------------------------------------------------------------------
# Declared effects (C506 phase 3): what the program cannot show, declared by a person with a
# reason, in the confirmed plan's hash and the record. Three kinds (the board, approved
# 2026-10-06); anything else that happens is still unexpected.
# ---------------------------------------------------------------------------

#: The kinds a person may declare, and how the card names each.
DECLARE_WORDS = {"moves": "An adjacency moves",
                 "ends": "A session ends (decommission)",
                 "routes": "Routes are expected to change"}

_PROTO_WORDS = {"ospf": "OSPF", "ospfv3": "OSPFv3", "bgp": "BGP"}

#: OSPF states that count as an adjacency having formed: FULL, and 2WAY, the steady state
#: between two DROTHERs on a broadcast segment (r1 and s3 show three).
_FORMED_STATES = ("FULL", "2WAY")


def _adj_id(proto: str, ident: str, via: str = "") -> str:
    return f"{proto}:{ident}" + (f"@{via}" if via else "")


def offers(intents: dict, host: str, effects: dict) -> dict:
    """What a person may declare on this plan, each by an id the form sends back:

    * ``moves``: each OSPF or OSPFv3 adjacency the program drops (derived) whose identity intent
      gives (a router-id), to be re-formed elsewhere;
    * ``to``: the interfaces it may move to: those the program brings up with OSPF on them;
    * ``ends``: each other adjacency committed intent puts on *host*, with an identity, that the
      program does not already drop (a session decommissioned at the far end, a peer retired).

    Routes need no choice: a reason alone declares them."""
    from modules.neighbours import expected as expected_adjacencies

    drops = (effects or {}).get("adjacencies_drop") or []
    moves = [{"id": _adj_id(d["proto"], d["rid"], d.get("via", "")), "proto": d["proto"],
              "peer": d.get("peer", ""), "rid": d["rid"], "from": d.get("via", "")}
             for d in drops if d.get("proto") in ("ospf", "ospfv3") and d.get("rid")]
    to = sorted({m.get("via", "") for m in (effects or {}).get("may_form") or []
                 if m.get("via")})
    dropped = {(d.get("proto"), _addr(d.get("address")) if d.get("proto") == "bgp"
                else d.get("rid")) for d in drops}
    ends, seen = [], set()
    for adj in expected_adjacencies(intents or {}, host):
        proto = adj.get("proto")
        if proto not in _PROTO_WORDS:
            continue
        ident = _addr(adj.get("address")) if proto == "bgp" else adj.get("rid")
        if not ident or (proto, ident) in dropped:
            continue
        item_id = _adj_id(proto, ident)
        if item_id in seen:
            # C1427: a second adjacency to the same neighbour, over another interface (two
            # routers over a shared segment and a /31). One end, one declaration (ending it ends
            # both); its other interfaces are kept, so "What verify checks" names each
            # adjacency Verify judges (its neighbour count is by row), never one for two.
            first = next(e for e in ends if e["id"] == item_id)
            via = "" if proto == "bgp" else canonical(adj.get("via", ""))
            if via and via != first["via"] and via not in first.get("also", []):
                first.setdefault("also", []).append(via)
            continue
        seen.add(item_id)
        ends.append({"id": item_id, "proto": proto, "peer": adj.get("peer", ""),
                     "rid": "" if proto == "bgp" else ident,
                     "address": ident if proto == "bgp" else "",
                     "via": "" if proto == "bgp" else canonical(adj.get("via", ""))})
    return {"moves": moves, "to": to, "ends": ends}


def _who(d: dict) -> str:
    proto = _PROTO_WORDS.get(d.get("proto"), d.get("proto", ""))
    ident = d.get("address") if d.get("proto") == "bgp" else d.get("rid")
    if d.get("peer"):
        return f"{proto} to {d['peer']}" + (f" ({ident})" if ident else "")
    return f"{proto} to {ident}"


def words(d: dict) -> str:
    """One declaration as a person reads it."""
    if d.get("kind") == "moves":
        return f"{_who(d)} moves from {d.get('from')} to {d.get('to')}"
    if d.get("kind") == "ends":
        return f"{_who(d)} ends"
    return "the route table is expected to change"


def offer_words(o: dict) -> str:
    """An offered adjacency as the card's choice names it: each interface it is formed over
    (C1427: two adjacencies to one neighbour are one end, "over Gi3 and Gi4")."""
    from modules.words import series

    said = series(w for w in [o.get("from") or o.get("via")] + list(o.get("also") or []) if w)
    return _who(o) + (f" over {said}" if said else "")


def raw_of(d: dict) -> dict:
    """A canonical declaration back in the form it was declared in (``{kind, id, to?,
    reason}``): what the card carries between plans, so each re-plan checks it again."""
    if d.get("kind") == "moves":
        return {"kind": "moves", "id": _adj_id(d["proto"], d["rid"], d.get("from", "")),
                "to": d.get("to", ""), "reason": d.get("reason", "")}
    if d.get("kind") == "ends":
        ident = _addr(d.get("address")) if d.get("proto") == "bgp" else d.get("rid")
        return {"kind": "ends", "id": _adj_id(d["proto"], ident), "reason": d.get("reason", "")}
    return {"kind": d.get("kind", ""), "reason": d.get("reason", "")}


def declared_from(raw, offer: dict) -> tuple:
    """``(declared, problems)``: each declaration in *raw* checked against what *offer* holds,
    in the canonical shape the hash folds in and verify reads. A declaration that names
    something the plan does not offer, or whose reason is not the shape of one, is a problem
    naming it, never silently dropped: the caller refuses the plan with it."""
    from modules.nsot.authorisation import reason_problem

    moves = {m["id"]: m for m in (offer or {}).get("moves") or []}
    ends = {e["id"]: e for e in (offer or {}).get("ends") or []}
    to = set((offer or {}).get("to") or [])
    out, problems, seen = [], [], set()
    for item in raw or []:
        if not isinstance(item, dict):
            problems.append(f"{item!r} is not a declaration")
            continue
        kind, reason = item.get("kind"), str(item.get("reason") or "").strip()
        if kind == "moves":
            m = moves.get(item.get("id"))
            target = canonical(item.get("to") or "")
            if m is None:
                problems.append(f"the adjacency {item.get('id')!r} is not one this program "
                                "drops, so it cannot be declared to move")
                continue
            if target not in to:
                problems.append(f"{_who(m)} cannot be declared to move to {target or 'nothing'}"
                                ": the program brings up no interface of that name with OSPF "
                                "on it" + (f" (it may move to {', '.join(sorted(to))})"
                                           if to else ""))
                continue
            entry = {"kind": "moves", "proto": m["proto"], "peer": m["peer"], "rid": m["rid"],
                     "from": m["from"], "to": target, "reason": reason}
            ident = ("moves", m["id"])
        elif kind == "ends":
            e = ends.get(item.get("id"))
            if e is None:
                problems.append(f"the adjacency {item.get('id')!r} is not one committed intent "
                                "gives this device outside what the program drops, so it "
                                "cannot be declared to end")
                continue
            entry = {"kind": "ends", "proto": e["proto"], "peer": e["peer"], "rid": e["rid"],
                     "address": e["address"], "reason": reason}
            ident = ("ends", e["id"])
        elif kind == "routes":
            entry, ident = {"kind": "routes", "reason": reason}, ("routes",)
        else:
            problems.append(f"{kind!r} is not a kind of declaration (one of "
                            f"{', '.join(DECLARE_WORDS)})")
            continue
        why = reason_problem({"line": words(entry), "reason": reason})
        if why:
            problems.append(why)
            continue
        if ident in seen:
            problems.append(f"{words(entry)} is declared twice")
            continue
        seen.add(ident)
        out.append(entry)
    return out, problems


def as_drops(declared) -> list:
    """The adjacencies a declaration expects to go away, in the shape of a derived drop: an
    ended session, and a moved adjacency's old place (verify then requires the new one)."""
    out = []
    for d in declared or []:
        if d.get("kind") in ("moves", "ends"):
            out.append({"proto": d["proto"], "peer": d.get("peer", ""), "rid": d.get("rid", ""),
                        "address": d.get("address", ""), "via": d.get("from", ""),
                        "why": f"declared: {d.get('reason', '')}"})
    return out


def neighbour_rows(snapshot: dict, proto: str) -> list:
    """``[{"id", "interface", "state"}]`` from a neighbour read of OSPF or OSPFv3."""
    info = ((snapshot or {}).get("protocols") or {}).get(proto) or snapshot or {}
    return [{"id": r.get("neighbor_id", ""), "interface": canonical(r.get("interface", "")),
             "state": r.get("state", "")} for r in info.get("rows") or []]


def judge_move(move: dict, rows: list, before: list = ()) -> dict:
    """Where a declared move's adjacency is in *rows*: ``formed`` on the declared interface;
    ``elsewhere`` (formed on another interface than the declared one and its old one, named);
    ``replaced`` (someone NEW formed on the declared interface, and the declared peer did not:
    both named); ``absent``. A neighbour already on the declared interface *before* the change
    replaces nothing: a broadcast segment holds several."""
    up = [r for r in rows or [] if (r.get("state") or "").upper().startswith(_FORMED_STATES)]
    on_to = [r for r in up if r["interface"] == move.get("to")]
    mine = [r for r in up if r["id"] == move.get("rid")]
    if any(r["id"] == move.get("rid") for r in on_to):
        return {"state": "formed", "on": move.get("to")}
    elsewhere = sorted({r["interface"] for r in mine} - {move.get("from")})
    if elsewhere:
        return {"state": "elsewhere", "on": elsewhere}
    already = {r["id"] for r in before or [] if r.get("interface") == move.get("to")}
    others = sorted({r["id"] for r in on_to} - already)
    if others:
        return {"state": "replaced", "others": others}
    return {"state": "absent"}


def move_words(move: dict, judged: dict, seconds) -> str:
    """The issue a move that did not happen raises, naming what was found instead."""
    who = _who(move)
    if judged["state"] == "elsewhere":
        return (f"{who} was declared to move to {move['to']}, and re-formed on "
                f"{', '.join(judged['on'])} instead")
    if judged["state"] == "replaced":
        return (f"{who} was declared to move to {move['to']}; within {seconds} s an adjacency "
                f"formed there with {', '.join(judged['others'])} (not declared), and "
                f"{move.get('rid')} did not")
    return f"{who} was declared to move to {move['to']}, and did not form there within {seconds} s"


def verify_checks(effects: dict, *, commands, list_name: str, captured: str = "") -> list:
    """What verify will check on this device, each check naming the object it reads, never a
    count (C506 phase 4, the board's "What verify checks"): ``[{"check", "expects", "read"}]``,
    from the plan's derived and declared effects, the network's settle windows, the program's
    verify scope and BGP's hold time in the device's captured config. The same rules the
    pipeline runs (`pipeline._stage_verify`), stated before the confirm."""
    from modules.nsot import verify_scope
    from modules.nsot.convergence import bgp_hold_times, ospf_dead_time, window_for

    def secs(check):
        try:
            return window_for(check, list_name)["timeout"]
        except Exception:                          # noqa: BLE001
            return None

    def within(check, words):
        s = secs(check)
        return f"within {words}, {s} s" if s else f"within {words}"

    fx = effects or {}
    declared = fx.get("declared") or []
    scope = verify_scope.classify(list(commands or []))
    rows = [{"check": f"{n} down", "expects": "derived: the program shuts it",
             "read": "at the first read"} for n in fx.get("down") or []]
    rows += [{"check": f"{n} up", "expects": "derived: the program brings it up",
              "read": within("interfaces", "the interfaces' settle window")}
             for n in fx.get("up") or []]
    for d in declared:
        if d.get("kind") == "moves":
            rows.append({"check": f"{_who(d)} formed on {d['to']}",
                         "expects": f"declared move, from {d.get('from')}",
                         "read": within(d["proto"], f"{_PROTO_WORDS.get(d['proto'])}'s settle "
                                                    "window")})
        elif d.get("kind") == "ends":
            rows.append({"check": f"{_who(d)} gone", "expects": "declared end",
                         "read": "expected: its loss is not a failure"})
    settle = secs("unexpected")
    rows.append({"check": "Every other interface up before the change",
                 "expects": "still up; a loss is UNEXPECTED",
                 "read": ("at the first read; a loss is read again after the "
                          + (f"{settle} s " if settle else "") + "settle, then rolled back at "
                          "once")})
    if scope["scope"] == verify_scope.QUICK:
        rows.append({"check": "Each new line", "expects": "reads back from the running config",
                     "read": f"after the push ({scope['why']})"})
        return rows
    ended = {(d.get("proto"), d.get("rid") or d.get("address")) for d in declared
             if d.get("kind") == "ends"}
    # C1200: verify reads the hold time from the configuration AFTER the push
    # (`pipeline._hold_config`), so the preview reads it from the captured one with the program
    # after it, a timer the program sets (later in the text) taking the place of the captured
    # one: it said 180 s (IOS's default, before) where the result said 60 s (the program's).
    hold = (bgp_hold_times((captured or "") + "\n" + "\n".join(commands or []))
            if captured else {"max": None, "peers": {}})
    # OSPF read once more past its dead interval, for a program that can stop its hellos (C1958).
    dead = (ospf_dead_time((captured or "") + "\n" + "\n".join(commands or []))
            if verify_scope.ospf_reach(list(commands or []), captured or "")["reaches"] else {})
    for e in (fx.get("offers") or {}).get("ends") or []:
        if (e["proto"], e.get("rid") or e.get("address")) in ended:
            continue
        if e["proto"] == "bgp":
            h = (hold.get("peers") or {}).get(e.get("address"), {}).get("hold") or hold.get("max")
            read = (f"to its hold time, {h} s after the push" if h else "to its hold time")
        else:
            read = within(e["proto"], f"{_PROTO_WORDS.get(e['proto'])}'s settle window")
            if dead and e["proto"] in ("ospf", "ospfv3"):
                read += (f", and again past the dead interval, {dead['dead']} s after the push "
                         "(this change can stop its hellos)")
        # C1427: one check per adjacency, each over its own interface, as Verify counts them.
        for via in [e.get("via", "")] + list(e.get("also") or []):
            rows.append({"check": offer_words(dict(e, via=via, also=[])), "expects": "held",
                         "read": read})
    # C1200: each neighbour the program adds, judged by name in that same read
    # (`pipeline._added_neighbours_up`); none when the captured config is unknown.
    from modules.pipeline import _bgp_address
    had = {_bgp_address(n) for n in bgp_hold_times(captured or "")["peers"]}
    for nbr, p in sorted((hold.get("peers") or {}).items()):
        if _bgp_address(nbr) not in had:
            rows.append({"check": f"BGP neighbour {nbr}, which this change adds",
                         "expects": "Established; if not, verify does not pass and nothing "
                                    "is rolled back for it",
                         "read": f"to its hold time, {p['hold']} s after the push"})
    from modules.pipeline import _ROUTE_RETENTION_MIN     # the floor verify applies
    routes_declared = next((d for d in declared if d.get("kind") == "routes"), None)
    rows.append({"check": "The route table",
                 "expects": ("declared to change: recorded, not a failure" if routes_declared
                             else f"back to {_ROUTE_RETENTION_MIN:.0%} of its routes before the "
                                  "change"),
                 "read": ("after the push" if routes_declared
                          else within("routes", "the route window"))})
    return rows


def judge(expected: dict, before: dict, after: dict) -> dict:
    """Compare the interface states by name against the expected effects.

    ``{"lost_expected": [...], "lost_unexpected": [...], "not_up": [...], "came_up": [...]}``:
    up before and not up after, split by whether the program shut it; an interface the program
    brings up that is not up; and anything that came up. Interfaces missing from either read
    are not judged (a read that lists fewer interfaces is the caller's to treat as unreadable)."""
    down = set(expected.get("down") or [])
    up = set(expected.get("up") or [])
    lost = sorted(n for n, s in before.items() if s == "up" and n in after and after[n] != "up")
    return {
        "lost_expected": [n for n in lost if n in down],
        "lost_unexpected": [n for n in lost if n not in down],
        "not_up": sorted(n for n in up if after.get(n) != "up"),
        # The program shuts it and it is still up: the program did not take (C506 phase 2).
        "not_down": sorted(n for n in down if before.get(n) == "up" and after.get(n) == "up"),
        "came_up": sorted(n for n, s in after.items() if s == "up" and before.get(n) != "up"),
    }
