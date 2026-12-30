"""How the fleet is connected, and where it is weak: P.11 Topology's ONE reader (NSOT_PLAN P.11;
NSOT_TOPOLOGY_BRIEF section 1, signed off with boards A to C on 2026-10-04).

It reads what Prometheus already scrapes (LLDP's neighbour tables, the three routing tables,
`ifOperStatus` and `ifHighSpeed`, and `up`) and each network's committed intent, builds one graph
per layer per network, computes the analyses with NetworkX, and stores the value with its time.
Routes and the page serve the stored value; nothing here runs per request (plan section 0a).

**A physical link is the union of both ends' LLDP reports** (the brief, Q4): a link one end
reports is kept and CLASSIFIED, never dropped and never flagged wholesale: its far end not polled
(normal), or both ends polled and one silent. Ports are LLDP's own (`lldpLocPortDesc` at the near
end, `lldpRemPortId` at the far end), both the devices' short interface names, so each end's state
is its `ifOperStatus` by `ifName`: down at either end is down, naming the end.

**The routing layers are the Neighbours tab's own comparison** (`neighbours.compare`, one
implementation): an adjacency up, down, or intended by committed intent and not reported (a ghost:
the brief's "disagreement is a finding").

**The analyses** run on a MultiGraph, so parallel links never read as a bridge: islands
(connected components; each one outside the largest named with why), single points of failure
(articulation points and bridges, each with what it would cut off), and criticality
(betweenness). What LLDP cannot see is said by the page, never guessed here.

**An SDN controller's layer** (PHASE8_PLAN 17.1 S14): OpenFlow switches run no LLDP, so the
links between them, and the hosts behind them, are what their controller reported, read from
the SDN reader's stored value (`sdn.topology.stored`; no controller is asked here). Switches are
nodes keyed by DPID, their links physical links naming their source; a managed device's LLDP
neighbour named by a DPID is one hybrid link with both sources; the controller and its hosts
are drawn beside them and never analysed (`_controller_layer`).
"""

import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

#: LLDP and the routing tables are scraped every 60 s (the generated targets, 2026-10-01).
#: The analyses at 900 devices and 1,355 links (betweenness is O(VE)) measured 1.1 s per layer on
#: the laptop, 2026-10-10: about 4.5 s for the four layers, inside the 60 s.
INTERVAL_SECONDS = 60
#: The series read, each one instant query for the whole fleet.
#: `lldpRemChassisId` and `lldpLocPortDesc` (S14's hybrid links: a neighbour with no system
#: name, an SDN controller's LLDP, is known by its chassis id alone) are read when Prometheus has
#: them; an installation whose LLDP module does not scrape the chassis id joins no hybrid link.
METRICS = ("lldpRemEntry", "lldpRemPortId", "ifOperStatus", "ifHighSpeed", "ospfNbrState",
           "ospfv3NbrState", "cbgpPeer2State", "lldpRemChassisId", "lldpLocPortDesc")
LAYERS = ("physical", "ospf", "ospfv3", "bgp", "rip", "ripng")
LAYER_WORDS = {"physical": "Physical (LLDP)", "ospf": "OSPF", "ospfv3": "OSPFv3", "bgp": "BGP",
               "rip": "RIP", "ripng": "RIPng"}
#: The routing layers: Prometheus's three, and RIP's two, read from the devices (C662).
ROUTING = LAYERS[1:]
#: How many devices a criticality ranking names.
CRITICAL_TOP = 5
#: The most map nodes laid out: the page draws a map of up to 150 managed devices
#: (`topology_page.COLLAPSE_ABOVE`), plus outside peers and Mercury's host. The spring layout's
#: grid variant (C670) took 0.17 s at 150 devices and 2.47 s at 900 on the laptop (2026-10-11),
#: so raising the page's cap is the operator's decision, not the layout's cost.
LAYOUT_UP_TO = 200
#: The announcement's keepalive: an unchanged graph is announced at least this often (rule 9),
#: ten reads, so a page that missed one hears the next within ten minutes.
KEEPALIVE_SECONDS = 600


def _timeless(node):
    """*node* without any read time (``read_at``): a controller layer's (S14) times move every
    read while its graph holds still."""
    if isinstance(node, dict):
        return {k: _timeless(v) for k, v in node.items() if k != "read_at"}
    if isinstance(node, list):
        return [_timeless(v) for v in node]
    return node


def changed(previous, value) -> bool:
    """Announce only when the graph moved (the brief: "announces `topology` only on a change"):
    the value without its read times."""
    return _timeless(previous or {}) != _timeless(value or {})


def short(name: str) -> str:
    """A device-announced name to the inventory's form: its first label ("s3.example.com" is
    s3). Escaping is the page's; this only shortens."""
    return (name or "").split(".")[0].strip()


def _value(row) -> float:
    try:
        return float(row["value"][1])
    except (KeyError, IndexError, TypeError, ValueError):
        return float("nan")


# ---------------------------------------------------------------------------- the fetch

def prometheus_series(list_name: str = "", at: float = None) -> tuple:
    """``(configured, {device: {metric: rows}}, {device: {job: 0|1}})`` for one Prometheus
    configuration. Raises when it is configured and cannot be read, so a failure is the
    reader's failure (job health), never an empty map. *at* evaluates every query at that
    past time (Prometheus's own `time`, a replay of a past alert's evidence pack); the reader
    asks for now."""
    from modules.integrations.prometheus import PrometheusIntegration

    prom = PrometheusIntegration(list_name=list_name) if list_name else PrometheusIntegration()
    if not prom.is_configured():
        return False, {}, {}
    results, up = {}, {}
    when = {"time": f"{float(at):.3f}"} if at is not None else {}
    for metric in METRICS + ("up",):
        r = prom._get("api/v1/query", query=metric, **when)
        if not r.get("ok"):
            # Rule 14 (C2587): nothing answered is waited out; an error is Prometheus answering.
            raise reader_job.ask_failed(
                f"Prometheus could not be asked for {metric}: {r.get('error')}", r)
        for row in (r["response"].json().get("data") or {}).get("result") or []:
            m = row.get("metric") or {}
            dev = m.get("device")
            if not dev:
                continue
            if metric == "up":
                v = _value(row)
                if v == v:                                   # not NaN
                    up.setdefault(dev, {})[m.get("job", "")] = int(v)
            else:
                results.setdefault(dev, {}).setdefault(metric, []).append(row)
    return True, results, up


# ---------------------------------------------------------------------------- the graph

def _if_index(results: dict) -> dict:
    """``{(device, ifName): {"oper": 1|2|…, "speed": Mb/s or None, "descr"}}``."""
    out = {}
    for dev, metrics in results.items():
        for row in metrics.get("ifOperStatus") or []:
            m = row.get("metric") or {}
            for key in {m.get("ifName"), m.get("ifDescr")} - {None, ""}:
                out.setdefault((dev, key), {})["oper"] = int(_value(row)) \
                    if _value(row) == _value(row) else None
        for row in metrics.get("ifHighSpeed") or []:
            m = row.get("metric") or {}
            v = _value(row)
            for key in {m.get("ifName"), m.get("ifDescr")} - {None, ""}:
                out.setdefault((dev, key), {})["speed"] = int(v) if v == v else None
    return out


def _end_state(ifs: dict, dev: str, port: str) -> str:
    """One end's state from `ifOperStatus`: up, down, or unknown (not read)."""
    oper = (ifs.get((dev, port)) or {}).get("oper")
    return {1: "up", 2: "down"}.get(oper, "unknown" if oper is None else f"oper {oper}")


def physical_links(results: dict, managed: set, polled: set) -> list:
    """Every LLDP link, the union of both ends' reports: ``[{a, port_a, b, port_b, reported_by,
    kind, state, down_at, speed}]`` with ``a < b``. ``kind``: ``both`` (both ends report it),
    ``far_not_polled`` (the far end is not polled, normal), ``one_silent`` (both polled, one
    end does not report it)."""
    remport = {}
    for dev, metrics in results.items():
        for row in metrics.get("lldpRemPortId") or []:
            m = row.get("metric") or {}
            remport[(dev, m.get("lldpLocPortNum"), m.get("lldpRemIndex"))] = \
                m.get("lldpRemPortId", "")
    links = {}
    for dev, metrics in results.items():
        for row in metrics.get("lldpRemEntry") or []:
            m = row.get("metric") or {}
            far = short(m.get("lldpRemEntry", ""))
            if not far or far == dev:
                continue
            near_port = m.get("lldpLocPortDesc", "") or ""
            far_port = remport.get((dev, m.get("lldpLocPortNum"), m.get("lldpRemIndex")), "")
            ends = sorted([(dev, near_port), (far, far_port)])
            key = (ends[0][0], ends[0][1], ends[1][0], ends[1][1])
            link = links.setdefault(key, {"a": key[0], "port_a": key[1], "b": key[2],
                                          "port_b": key[3], "reported_by": []})
            if dev not in link["reported_by"]:
                link["reported_by"].append(dev)
    ifs = _if_index(results)
    out = []
    for link in links.values():
        a, b = link["a"], link["b"]
        if len(link["reported_by"]) == 2:
            kind = "both"
        else:
            other = b if link["reported_by"] == [a] else a
            kind = "one_silent" if (other in polled and other in managed) else "far_not_polled"
        states = {a: _end_state(ifs, a, link["port_a"]), b: _end_state(ifs, b, link["port_b"])}
        down = sorted(d for d, s in states.items() if s == "down")
        speeds = [s for s in ((ifs.get((a, link["port_a"])) or {}).get("speed"),
                              (ifs.get((b, link["port_b"])) or {}).get("speed")) if s]
        link.update(kind=kind, reported_by=sorted(link["reported_by"]),
                    state="down" if down else ("up" if "up" in states.values() else "unknown"),
                    down_at=down, speed=min(speeds) if speeds else None, ends=states)
        out.append(link)
    return sorted(out, key=lambda l: (l["a"], l["b"], l["port_a"], l["port_b"]))


def _iface_networks(iface: dict) -> list:
    """The networks an intent interface's addresses sit in, IPv4 and IPv6."""
    import ipaddress

    nets = []
    v4 = (iface.get("ipv4") or "").split()
    if len(v4) == 2:
        try:
            nets.append(ipaddress.ip_interface(f"{v4[0]}/{v4[1]}"))
        except ValueError:
            pass
    for v6 in iface.get("ipv6") or []:
        try:
            nets.append(ipaddress.ip_interface(v6))
        except ValueError:
            pass
    return nets


def _iface_holding(hv: dict, address: str) -> dict:
    """The intent interface of *hv* whose subnet holds *address*, or ``{}``."""
    import ipaddress

    try:
        addr = ipaddress.ip_address(address)
    except ValueError:
        return {}
    for iface in (hv or {}).get("interfaces") or []:
        if any(addr.version == n.version and addr in n.network and n.network.prefixlen <
               n.max_prefixlen for n in _iface_networks(iface)):
            return iface
    return {}


def _iface(hv: dict, name: str) -> dict:
    from modules.nsot.ifnames import same_interface
    return next((i for i in (hv or {}).get("interfaces") or []
                 if same_interface(i.get("name", ""), name)), {})


def _area(hv: dict, proto: str, port: str) -> str:
    """The OSPF area *port* is in by committed intent: OSPF's from the network statement that
    covers its address, OSPFv3's from the interface's own ``ipv6 ospf <p> area <a>``."""
    import re

    from modules.neighbours import _covered, _v4
    from modules.nsot.features import raw_view

    hv = raw_view(hv)          # a pack's fields read as their lines (K7)
    iface = _iface(hv, port)
    if proto == "ospfv3":
        for line in iface.get("ospfv3") or []:
            m = re.search(r"\barea (\S+)", line)
            if m:
                return m.group(1)
        return ""
    ip = _v4(iface.get("ipv4", ""))
    if ip is None:
        return ""
    for proc in ((hv or {}).get("routing") or {}).get("ospf") or []:
        for line in proc.get("networks") or []:
            m = re.search(r"\barea (\S+)", line)
            if m and _covered(ip.ip, line):
                return m.group(1)
    return ""


def _local_port(hv: dict, proto: str, row: dict) -> str:
    """The interface *row*'s adjacency leaves this device on: an OSPF row's own (`via`), else
    the interface whose subnet holds the neighbour's address (a BGP peer, an unexpected OSPF
    neighbour); ``""`` when none does (a peering between loopbacks)."""
    if proto in ("ospf", "ospfv3") and row.get("via"):
        return row["via"]
    return _iface_holding(hv, row.get("address") or "").get("name", "")


def _own_as(hv: dict) -> str:
    return str((((hv or {}).get("routing") or {}).get("bgp") or {}).get("asn") or "")


def routing_links(intents: dict, hosts: list, results: dict, up: dict) -> dict:
    """``{layer: [{a, b, state, words, intended, ports, area, asn, network}]}`` for OSPF,
    OSPFv3 and BGP, through the Neighbours tab's comparison: one row per adjacency, ``state`` up,
    down or not_seen (intent implies it, nothing reports it: drawn as a ghost).

    The facts the map labels each neighbourship with (the operator, 2026-10-10): ``ports``, each
    end's interface it leaves on; ``area``, OSPF's and OSPFv3's by committed intent; ``asn``,
    each end's AS (its own from intent, the peer's from the neighbour statement)."""
    from modules.neighbours import _all_lines, compare

    intents = _all_lines(intents)       # a pack's fields read as their lines, once (K7)
    out = {"ospf": {}, "ospfv3": {}, "bgp": {}}
    rank = {"down": 3, "not_seen": 2, "up": 1}
    for host in hosts:
        hv = intents.get(host) or {}
        view = compare(intents, host, results.get(host, {}), up.get(host, {}))
        for p in view["protocols"]:
            proto = p["proto"]
            for r in p["rows"]:
                peer = r.get("peer") or ""
                external = ""
                if not peer:
                    # A peer outside management (an eBGP neighbour, C648): a node named by its
                    # address, never dropped.
                    external = r.get("address") or ""
                    peer = external
                if not peer:
                    continue
                a, b = sorted((host, peer))
                port = _local_port(hv, proto, r)
                network = r.get("network", "")
                if not network:
                    # An unexpected neighbour: keyed by its subnet (or address family), so both
                    # ends' reports of it are one adjacency.
                    held = _iface_holding(hv, r.get("address") or "")
                    nets = _iface_networks(held)
                    network = str(nets[0].network) if nets and proto == "ospf" else \
                        (f"ipv{6 if ':' in (r.get('address') or '') else 4}"
                         if proto == "bgp" else r.get("address", ""))
                key = (a, b, network)
                state = r["state"]
                if state == "unexpected":
                    state = "up" if r.get("up") else "down"
                cur = out[proto].setdefault(key, {
                    "a": a, "b": b, "state": "", "words": "", "intended": False,
                    "external": external, "network": network, "ports": {}, "area": "",
                    "asn": {}, "words_by": {}})
                if rank.get(state, 0) > rank.get(cur["state"], 0):
                    cur.update(state=state, words=r.get("words", ""))
                cur["intended"] = cur["intended"] or r["state"] != "unexpected"
                cur["words_by"][host] = r.get("words", "")
                if port:
                    cur["ports"][host] = port
                    if proto in ("ospf", "ospfv3") and not cur["area"]:
                        cur["area"] = _area(hv, proto, port)
                if proto == "bgp":
                    if _own_as(hv):
                        cur["asn"][host] = _own_as(hv)
                    via = r.get("via") or ""
                    if via.startswith("AS "):
                        cur["asn"].setdefault(peer, via[3:])
    return {layer: sorted(v.values(), key=lambda l: (l["a"], l["b"], l["network"]))
            for layer, v in out.items()}


#: A RIP or RIPng adjacency's words, as each end's read leaves it (C662): heard by both ends,
#: by one end while the other was read and hears nothing, or by one end with the other unread.
RIP_WORDS = ("both ways", "one way", "one end read")


def rip_subnets(layer: str, hv: dict) -> list:
    """``[(interface, network)]``: one device's RIP subnets (*layer* ``rip``: IPv4, on the
    interfaces RIP runs on, `rip.rip_interfaces`) or RIPng's (``ripng``: IPv6 global, the
    interface enables RIPng), from its intent's lines (`neighbours._lines`). The one rule
    `rip_links` and the network model (C1711) both expect a RIP adjacency by."""
    from modules.readers.rip import rip_interfaces, runs

    hv = hv or {}
    on = rip_interfaces(hv) if layer == "rip" else runs(hv)["ripng"]
    return [(i.get("name", ""), n.network) for i in hv.get("interfaces") or []
            if i.get("name", "") in on
            for n in _iface_networks(i)
            if n.version == (4 if layer == "rip" else 6)
            and n.network.prefixlen < n.max_prefixlen and not n.ip.is_link_local]


def rip_links(intents: dict, hosts: list, rip: dict) -> dict:
    """``{"rip": [...], "ripng": [...]}`` in `routing_links`' shape, from the RIP reader's read
    of the devices (C662), never from LLDP, so a RIP adjacency can witness a link LLDP sees from
    one end only.

    Intended: two devices whose intent runs RIP (or enables RIPng) on interfaces sharing an IPv4
    (IPv6) subnet. Heard: a RIP source gateway is the device whose intent holds that address; a
    RIPng next hop (a link-local address, which intent does not hold) is the one other device
    enabling RIPng on the hearing interface's IPv6 subnet, and is left unplaced when there are
    several. ``state`` is up when either end hears the other, with ``words`` from `RIP_WORDS`;
    an intended adjacency neither end hears is ``not_seen`` when an end's read answered,
    ``unknown`` when neither did."""
    import ipaddress

    from modules.neighbours import _all_lines, addresses
    from modules.nsot.ifnames import same_interface

    intents = _all_lines(intents)       # a pack's fields read as their lines, once (K7)
    owners = {str(k): v for k, v in addresses(intents).items()}
    out = {"rip": {}, "ripng": {}}

    def answered(layer, h):
        return (rip.get(h) or {}).get(layer) is not None

    def entry(layer, a, b, network):
        a, b = sorted((a, b))
        return out[layer].setdefault((a, b, network), {
            "a": a, "b": b, "state": "", "words": "", "intended": False, "external": "",
            "network": network, "ports": {}, "area": "", "asn": {}, "words_by": {}})

    nets = {layer: {h: rip_subnets(layer, intents.get(h) or {}) for h in hosts}
            for layer in out}
    for layer in out:
        for i, a in enumerate(sorted(hosts)):
            for b in sorted(hosts)[i + 1:]:
                for pa, na in nets[layer][a]:
                    for pb, nb in nets[layer][b]:
                        if na == nb:
                            e = entry(layer, a, b, str(na))
                            e["intended"] = True
                            e["ports"].update({a: pa, b: pb})
    for h in hosts:
        got = rip.get(h) or {}
        for src in got.get("rip") or []:
            peer = owners.get(src.get("gateway", ""), "")
            try:
                gateway = ipaddress.ip_address(src.get("gateway", ""))
            except ValueError:
                continue
            mine = next(((p, n) for p, n in nets["rip"][h] if gateway in n), None)
            if not peer or peer == h or mine is None:
                continue
            e = entry("rip", h, peer, str(mine[1]))
            e["ports"].setdefault(h, mine[0])
            e["state"] = "up"
            e["words_by"][h] = (f"hears {peer} at {src['gateway']}, its last update "
                                f"{src.get('last_update', '?')} before the read")
        for hop in got.get("ripng") or []:
            mine = [(p, n) for p, n in nets["ripng"][h]
                    if same_interface(p, hop.get("interface", ""))]
            far = sorted({(o, p, n) for o in hosts if o != h for p, n in nets["ripng"][o]
                          for _q, m in mine if n == m}, key=str)
            if len(far) != 1:
                continue
            peer, port, net = far[0]
            e = entry("ripng", h, peer, str(net))
            e["ports"].setdefault(h, mine[0][0])
            e["ports"].setdefault(peer, port)
            e["state"] = "up"
            e["words_by"][h] = f"hears {peer} at {hop['address']} on {hop['interface']}"
    for layer in out:
        for e in out[layer].values():
            ends = (e["a"], e["b"])
            heard = [d for d in ends if d in e["words_by"]]
            if not heard:
                e["state"] = "not_seen" if any(answered(layer, d) for d in ends) else "unknown"
                continue
            other = next((d for d in ends if d not in heard), None)
            e["words"] = RIP_WORDS[0] if other is None else \
                RIP_WORDS[1] if answered(layer, other) else RIP_WORDS[2]
    return {layer: sorted(v.values(), key=lambda l: (l["a"], l["b"], l["network"]))
            for layer, v in out.items()}


def witnesses(phys: list, layers: dict) -> None:
    """Each physical link's second witnesses, in place (the operator's rule, 2026-10-11: a link
    is drawn healthy only when a second witness confirms it): ``witness``, the layers of the
    adjacencies up on the link that BOTH ends report from the link's own ports (`attach`'s
    ``at``), a RIP one only when heard both ways. A link both ends' LLDP reports needs none."""
    for l in phys:
        l["witness"] = sorted({
            ref["layer"] for ref in l.get("adj") or ()
            for adj in [(layers.get(ref["layer"]) or [])[ref["i"]]]
            if adj.get("state") == "up" and {l["a"], l["b"]} <= set(ref["at"])
            and {l["a"], l["b"]} <= set(adj.get("words_by") or {})
            and (ref["layer"] not in ("rip", "ripng") or adj.get("words") == RIP_WORDS[0])})


#: The node Mercury's own host is drawn as: never a device name (a hostname cannot start "@").
MANAGER = "@mercury"


def here() -> list:
    """This host's own interface addresses, ``[(ifname, "address/prefix")]``, loopback and
    link-local left out: IPv4 by `SIOCGIFADDR` and `SIOCGIFNETMASK` (each interface's primary
    address), IPv6 from `/proc/net/if_inet6`. Linux; elsewhere, or unreadable, ``[]``. A local
    read: no packet leaves the host."""
    import fcntl
    import ipaddress
    import socket
    import struct

    out = []
    try:
        names = [n for _i, n in socket.if_nameindex()]
    except OSError:
        names = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for name in names:
            req = struct.pack("256s", name.encode()[:15])
            try:
                addr = socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, req)[20:24])
                mask = socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x891B, req)[20:24])
            except OSError:
                continue
            out.append((name, str(ipaddress.ip_interface(f"{addr}/{mask}"))))
    finally:
        s.close()
    try:
        with open("/proc/net/if_inet6", encoding="ascii") as fh:
            for line in fh:
                f = line.split()
                if len(f) < 6:
                    continue
                addr = ":".join(f[0][i:i + 4] for i in range(0, 32, 4))
                out.append((f[5], str(ipaddress.ip_interface(f"{addr}/{int(f[2], 16)}"))))
    except OSError:
        pass
    keep = []
    for name, iface in out:
        ip = ipaddress.ip_interface(iface)
        if not (ip.ip.is_loopback or ip.ip.is_link_local):
            keep.append((name, iface))
    return keep


def _vlan_of_svi(name: str) -> str:
    import re
    m = re.match(r"(?i)^vlan\s*(\d+)$", name or "")
    return m.group(1) if m else ""


def _carries(iface: dict, vlan: str) -> bool:
    """Whether a switchport carries *vlan*: its access VLAN, or on a trunk's allowed list."""
    if not vlan or not iface:
        return False
    if iface.get("switchport_mode") == "access" or iface.get("switchport_access_vlan"):
        return str(iface.get("switchport_access_vlan") or "1") == vlan
    if iface.get("switchport_mode") == "trunk":
        allowed = iface.get("switchport_trunk_vlans") or []
        return not allowed or any(_in_range(vlan, v) for v in allowed)
    return False


def _in_range(vlan: str, spec: str) -> bool:
    for part in str(spec).split(","):
        lo, _, hi = part.strip().partition("-")
        try:
            if int(lo) <= int(vlan) <= int(hi or lo):
                return True
        except ValueError:
            continue
    return False


def attach(phys: list, layers: dict, intents: dict) -> None:
    """Each routing adjacency onto the physical links it runs over, in place: a link carries an
    adjacency at an end whose port the adjacency leaves on, or, for a switch's VLAN interface
    (`VlanN`), at a port carrying that VLAN whose LLDP neighbour is the adjacency's peer. Each
    link gains ``adj`` (``[{layer, i, at}]``, *i* the adjacency's index in its layer, *at* the
    ends it was seen leaving from); each adjacency ``on_link`` (whether any link carries it)."""
    from modules.nsot.ifnames import same_interface

    for l in phys:
        l["adj"] = []
    for layer in ROUTING:
        for i, adj in enumerate(layers.get(layer) or []):
            adj["on_link"] = False
            for l in phys:
                at = []
                for end, port, far in (("a", l["port_a"], l["b"]), ("b", l["port_b"], l["a"])):
                    dev = l[end]
                    mine = (adj.get("ports") or {}).get(dev)
                    if dev not in (adj["a"], adj["b"]) or not mine:
                        continue
                    other = adj["b"] if dev == adj["a"] else adj["a"]
                    vlan = _vlan_of_svi(mine)
                    if same_interface(port, mine) or (
                            vlan and far == other and
                            _carries(_iface(intents.get(dev), port), vlan)):
                        at.append(dev)
                if at:
                    l["adj"].append({"layer": layer, "i": i, "at": at})
                    adj["on_link"] = True


def manager_links(intents: dict, phys: list, ifs: dict, at_here: list) -> list:
    """Where Mercury's own host attaches, MEASURED (the board's manager node, 2026-10-04): a
    managed device's interface whose subnet holds one of this host's own addresses. A routed
    port is the link's far end; a VLAN interface's is the port carrying that VLAN with no LLDP
    neighbour among the devices (the one facing the host), named when exactly one does."""
    import ipaddress

    from modules.nsot.ifnames import abbreviate, same_interface

    mine = []
    for name, iface in at_here or []:
        try:
            mine.append((name, ipaddress.ip_interface(iface)))
        except ValueError:
            continue
    # An address two devices hold is not where a host attaches: one subnet cannot reach both
    # (a lab tool can give every node the same management-VRF address, in a subnet that can
    # overlap the host's own LAN; measured on the host 2026-10-10, five false attachments).
    held = {}
    for dev in intents:
        for iface in (intents.get(dev) or {}).get("interfaces") or []:
            for d in _iface_networks(iface):
                held.setdefault(d.ip, set()).add(dev)
    out = []
    for dev in sorted(intents):
        for iface in (intents.get(dev) or {}).get("interfaces") or []:
            nets = [d for d in _iface_networks(iface) if len(held.get(d.ip, ())) == 1]
            hit = next(((n, m) for n, m in mine for d in nets
                        if m.version == d.version and m.ip in d.network and m.ip != d.ip
                        and d.network.prefixlen < d.max_prefixlen), None)
            if not hit:
                continue
            port, vlan = abbreviate(iface.get("name", "")), _vlan_of_svi(iface.get("name", ""))
            if vlan:
                used = {l["port_a"] for l in phys if l["a"] == dev} | \
                       {l["port_b"] for l in phys if l["b"] == dev}
                facing = [abbreviate(i.get("name", ""))
                          for i in (intents.get(dev) or {}).get("interfaces") or []
                          if _carries(i, vlan) and not any(same_interface(u, i.get("name", ""))
                                                           for u in used)]
                port = facing[0] if len(facing) == 1 else ""
            state = _end_state(ifs, dev, port) if port else "unknown"
            out.append({"a": MANAGER, "port_a": hit[0], "b": dev, "port_b": port,
                        "via": abbreviate(iface.get("name", "")), "vlan": vlan,
                        "reported_by": [], "kind": "address", "manager": True,
                        "state": "down" if state == "down" else
                        ("up" if state == "up" else "unknown"),
                        "down_at": [dev] if state == "down" else [], "speed": None,
                        "ends": {dev: state}, "adj": [], "witness": []})
    return out


def _link_key(layer: str, l: dict) -> str:
    if layer == "physical":
        return f"{l['a']}|{l['port_a']}|{l['b']}|{l['port_b']}"
    return f"{l['a']}|{l['b']}|{l.get('network', '')}"


def carry_since(layers: dict, before: dict, now: str) -> None:
    """Each link's and adjacency's ``since``, in place: carried from the last good read while
    its state holds; *now* when it changed (``since_seen``: the change happened under watch),
    or on the first read, when it is only "at least since"."""
    for layer, links in layers.items():
        was_layer = (before or {}).get(layer) or {}
        for l in links:
            was = was_layer.get(_link_key(layer, l))
            if was and was.get("state") == l.get("state"):
                l["since"], l["since_seen"] = was.get("since") or now, bool(was.get("since_seen"))
            else:
                l["since"], l["since_seen"] = now, was is not None


def mercury_reach(phys: list, nodes: dict) -> dict:
    """Where Mercury's host gets in: ``{"attached": [devices], "only_way_in": [{device, port,
    vlan, reaches}]}``. Each part of the network the host reaches through exactly one device
    has that device as its only way in (the board's s3); a device attached alone is reached
    directly, and is no one's way in."""
    import networkx as nx

    mgr = [l for l in phys if l.get("manager") and l.get("state") in ("up", "unknown")]
    attached = sorted({l["b"] for l in mgr})
    g = nx.MultiGraph()
    g.add_nodes_from(n for n, v in nodes.items() if not v.get("external") and n != MANAGER
                     and not v.get("overlay"))
    for l in phys:
        if not l.get("manager") and not l.get("overlay") and l.get("state") in ("up", "unknown"):
            g.add_edge(l["a"], l["b"])
    only = []
    for comp in nx.connected_components(g):
        ways = [d for d in attached if d in comp]
        reaches = sorted(d for d in comp - set(ways) if (nodes.get(d) or {}).get("managed"))
        if len(ways) == 1 and reaches:
            link = next(l for l in mgr if l["b"] == ways[0])
            only.append({"device": ways[0], "port": link.get("port_b", ""),
                         "vlan": link.get("vlan", ""), "reaches": reaches})
    return {"attached": attached, "only_way_in": sorted(only, key=lambda o: o["device"])}


def analyse(nodes: list, links: list) -> dict:
    """Islands, single points of failure and criticality over a MultiGraph of *links* that
    carry traffic (state up or unknown; a down or ghost link carries nothing)."""
    import networkx as nx

    g = nx.MultiGraph()
    g.add_nodes_from(nodes)
    for l in links:
        if l.get("state") in ("up", "unknown"):
            g.add_edge(l["a"], l["b"])
    comps = sorted((sorted(c) for c in nx.connected_components(g)), key=lambda c: (-len(c), c))
    main = set(comps[0]) if comps else set()
    simple = nx.Graph(g)
    parallel = {tuple(sorted((u, v))) for u, v in g.edges() if g.number_of_edges(u, v) > 1}
    bridges = []
    for u, v in nx.bridges(simple):
        pair = tuple(sorted((u, v)))
        if pair in parallel:
            continue
        cut = simple.copy()
        cut.remove_edge(u, v)
        lost = sorted(min(nx.connected_components(cut), key=len))
        bridges.append({"a": pair[0], "b": pair[1], "cuts_off": lost})
    spof = []
    for node in sorted(nx.articulation_points(simple)):
        # Within its own component (C651): an island it never joined is not cut off by it.
        cut = simple.subgraph(nx.node_connected_component(simple, node)).copy()
        cut.remove_node(node)
        parts = sorted((sorted(c) for c in nx.connected_components(cut)), key=len)
        spof.append({"device": node, "cuts_off": sorted(d for c in parts[:-1] for d in c)})
    between = nx.betweenness_centrality(simple) if simple.number_of_nodes() > 2 else {}
    ranked = sorted(((round(v, 3), n) for n, v in between.items() if v > 0), reverse=True)
    return {"components": len(comps), "main": sorted(main),
            "islands": [c for c in comps[1:]], "spof": spof,
            "bridges": sorted(bridges, key=lambda b: (b["a"], b["b"])),
            "critical": [{"device": n, "betweenness": v} for v, n in ranked[:CRITICAL_TOP]]}


def network_graph(hosts: list, roles: dict, intents: dict, results: dict, up: dict,
                  expected: dict = None, previous: dict = None, now: str = "",
                  at_here: list = None, before_links: dict = None, rip: dict = None,
                  sdn: dict = None, netbox: dict = None, scraped: bool = True,
                  cables: list = None) -> dict:
    """One network's graph, every layer and its analysis. *hosts* is the inventory (the
    population: a managed device the graph lacks is still a node, drawn apart with why).
    *expected* is the network's declared islands (``{device: {reason, by, at}}``); *previous*
    is each layer's islands at the last good read (``{layer: {device: {since}}}``, None on the
    first read), so a device that becomes an island is told apart from one that was.
    *at_here* is this host's own addresses (`here()`), for where Mercury attaches;
    *before_links* each layer's link states at the last good read, for each one's since;
    *rip* the RIP reader's answer for this network's devices (`readers/rip`), ``{}`` when unread.
    *sdn* the network's controller topology (`sdn.topology.stored`, PHASE8_PLAN 17.1 S14): its
    switches become nodes keyed by DPID, its links physical links naming their source, a
    managed device's LLDP neighbour named by a DPID one hybrid link to that switch's port, and
    its hosts and the controller itself drawn beside them (`overlay` links, outside every
    analysis); what each controller gave is ``sdn``, for the coverage header. *netbox* is
    NetBox's view of that fabric (`sdn.known.read`'s), for its names (`_controller_layer`).

    **Not scraped is not an island** (C3010): an island is a device MEASURED as cut off. A
    managed device no LLDP target scrapes at all (and no neighbour's LLDP and no controller
    names) has no measurement, so it is left out of the physical layer's islands, weak points
    and criticality and listed apart (the analysis' ``not_scraped``), its node marked
    ``not_scraped``. *scraped* False says Prometheus is not configured at all (C1928): every
    managed device is then not scraped, and the graph says so (``routed`` False)."""
    managed = set(hosts)
    polled = {h for h in hosts if (up.get(h) or {}).get("lldp") == 1}
    answering = {h for h in hosts if any(v == 1 for v in (up.get(h) or {}).values())}
    phys = physical_links({h: results.get(h, {}) for h in hosts}, managed, polled)
    others = sorted({e for l in phys for e in (l["a"], l["b"])} - managed)
    nodes = {}
    for h in sorted(hosts):
        nodes[h] = {"managed": True, "role": roles.get(h, ""), "polled": h in polled,
                    "answering": h in answering, "lldp_read": "lldp" in (up.get(h) or {})}
    for o in others:
        nodes[o] = {"managed": False, "role": "", "polled": False, "answering": False,
                    "lldp_read": False}
    sdn_said = _controller_layer(sdn, hosts, managed, results, nodes, phys, netbox)
    cable_summary = _cabled(cables or [], nodes, phys)
    layers = {"physical": phys}
    layers.update(routing_links(intents, hosts, results, up))
    layers.update(rip_links(intents, hosts, rip or {}))
    # An OUTSIDE PEER (the operator, 2026-10-10: r5, decommissioned, still r4's eBGP neighbour)
    # is a device the fleet peers with and does not manage: never a fleet node, never an island.
    # LLDP names it; a routing peer known only by its address is named through the LLDP
    # neighbour on the interface whose subnet holds that address.
    for o in others:
        nodes[o]["outside"] = True
        nodes[o]["seen_by"] = sorted({l["a"] if l["b"] == o else l["b"] for l in phys
                                      if o in (l["a"], l["b"])})
    for layer in ("ospf", "ospfv3", "bgp"):
        for l in layers[layer]:
            if not l.get("external"):
                continue
            mine = l["a"] if l["b"] == l["external"] else l["b"]
            named = _peer_by_lldp(intents.get(mine) or {}, mine, l["external"], phys)
            address = l["external"]
            if named:
                l["a"], l["b"] = sorted((mine, named))
                l["external"], l["address"] = named, address
                if address in (l.get("asn") or {}):
                    l["asn"][named] = l["asn"].pop(address)
            if l["external"] not in nodes:
                nodes[l["external"]] = {"managed": False, "role": "", "polled": False,
                                        "answering": False, "lldp_read": False,
                                        "outside": True, "external": not named,
                                        "seen_by": []}
            if mine not in nodes[l["external"]]["seen_by"]:
                nodes[l["external"]]["seen_by"] = sorted(nodes[l["external"]]["seen_by"] +
                                                         [mine])
    # Mercury's own host, where it attaches by measurement: a node of the physical layer, so a
    # device that is its only way in is a single point of failure (the board's s3).
    mgr = manager_links({h: intents.get(h) for h in hosts if intents.get(h)}, phys,
                        _if_index({h: results.get(h, {}) for h in hosts}), at_here)
    if mgr:
        nodes[MANAGER] = {"managed": False, "role": "", "polled": False, "answering": True,
                          "lldp_read": False, "manager": True}
        phys.extend(mgr)
    attach(phys, layers, intents)
    witnesses(phys, layers)
    from modules.nsot.ifnames import abbreviate
    taking_part = {e for layer in ROUTING for l in layers[layer]
                   for e in (l["a"], l["b"])}
    for h in hosts:
        nodes[h]["l3"] = h in taking_part
        nodes[h]["addresses"] = [[abbreviate(i.get("name", "")), str(n.ip)]
                                 for i in (intents.get(h) or {}).get("interfaces") or []
                                 for n in _iface_networks(i)]
    carry_since(layers, before_links, now)
    expected = expected or {}
    analysis = {}
    for layer, links in layers.items():
        # A routing layer's population is the devices taking part in it (C648): a switch that
        # runs no OSPF is not an island of the OSPF layer.
        # The physical layer's: the inventory and LLDP's own neighbours, never a routing peer
        # known only by its address.
        names = sorted(n for n, v in nodes.items() if not v.get("external")
                       and not v.get("overlay")) \
            if layer == "physical" else sorted({e for l in links for e in (l["a"], l["b"])})
        if layer == "physical":
            # Mercury's host forwards nothing between devices: the analyses are the devices'
            # own, and its reach is said apart (measured 2026-10-10: attached to s3 and r6, the
            # host had joined them, hiding r6's island and naming itself a weak point). A
            # controller's hosts and the controller itself (S14's overlay) forward nothing
            # either.
            # NetBox's cables (C4418) place a device on the map but are not measured paths: a
            # management network's cables would join every switch through its management
            # switch and hide a data path's single point of failure, so they carry nothing in
            # the analyses.
            carrying = [l for l in links if not l.get("manager") and not l.get("overlay")
                        and l.get("kind") != "cabled"]
            # C3010: a managed device with no LLDP series at all, that no link names and no
            # controller reads, was never measured: "not scraped", never an island.
            linked = {e for l in carrying for e in (l["a"], l["b"])}
            cabled = {e for l in links if l.get("kind") == "cabled" for e in (l["a"], l["b"])}
            unscraped = sorted(n for n in names if nodes[n].get("managed")
                               and not nodes[n].get("lldp_read") and not nodes[n].get("sdn")
                               and n not in linked)
            for n in unscraped:
                # Drawn on its cables, said as placed by NetBox; else "not scraped" as before.
                nodes[n]["cabled_only" if n in cabled else "not_scraped"] = True
            a = analyse([n for n in names if n != MANAGER and n not in unscraped], carrying)
            a.update(mercury_reach(links, nodes))
            a["not_scraped"] = [n for n in unscraped if n not in cabled]
            a["cabled_only"] = [n for n in unscraped if n in cabled]
        else:
            a = analyse(names, links)
        # An island is of the FLEET: an outside peer cut off is not one of ours.
        a["islands"] = [m for m in ([d for d in i if (nodes.get(d) or {}).get("managed")]
                                    for i in a["islands"]) if m]
        before = (previous or {}).get(layer) or {}
        a["island_why"], a["island_state"] = {}, {}
        for island in a["islands"]:
            for d in island:
                a["island_why"][d] = _why_apart(d, nodes.get(d) or {}, layer, len(island) == 1)
                if d in (a.get("attached") or ()):
                    a["island_why"][d] += (f"; {_product()} reaches it directly, on its own "
                                           f"port to {_product()}'s segment")
                declared = expected.get(d) if layer == "physical" else None
                was = before.get(d) or {}
                a["island_state"][d] = {
                    # Declared apart by a person, with why: drawn as expected, never a warning.
                    "expected": declared or None,
                    # Since when it has been an island, carried from the last good read; a
                    # device that BECOMES one is new this read and warned.
                    "since": was.get("since") or now,
                    "became": not was and previous is not None,
                    "warn": not declared}
        analysis[layer] = a
    # Where each device sits on the map, laid out once here so a page view never does
    # (modules/topology_layout.py). A map the page does not draw (above LAYOUT_UP_TO devices) is
    # not laid out: the spring layout grows with the square of the devices.
    from modules import topology_layout
    laid = None
    if len(nodes) <= LAYOUT_UP_TO:
        try:
            laid = topology_layout.layout(nodes, phys)
        except Exception as exc:                     # noqa: BLE001 (the page lays out instead)
            log.warning("topology: the map could not be laid out (%s); the page lays it out", exc)
    out = {"nodes": nodes, "layers": layers, "analysis": analysis, "layout": laid}
    if cable_summary["read"]:
        out["cables"] = cable_summary
    if sdn_said is not None:
        out["sdn"] = sdn_said
    if not scraped:
        out["routed"] = False
    return out


def _controller_layer(sdn, hosts, managed, results, nodes, phys, netbox=None):
    """S14's controller layer into *nodes* and *phys*, in place (`network_graph`'s *sdn*):
    ``{"state", "why", "controllers": [said], "hosts", "hosts_drawn"}``, or None when the
    network has no controller connection. Each controller's switches are nodes keyed by DPID,
    its links physical links naming their source; a managed device's LLDP neighbour whose
    chassis id is a DPID is one hybrid link (its device end's state its `ifOperStatus`); the
    controller and the hosts it learned are drawn with dotted `overlay` links (hosts only up
    to `sdn.topology.HOSTS_DRAWN_UP_TO`).

    *netbox* is NetBox's view of the fabric (`sdn.known.read`'s, the network's committed NSOT
    export; C3010): a switch is named by its NetBox name, matched by datapath id, never by the
    description it gives of itself where NetBox names it; a switch whose NetBox device is one
    of this network's managed devices is that device's ONE node (`_merge_by_dpid`), never a
    second node beside it; and a learnt host is named by the NetBox device whose interface
    holds its MAC, else by the one device NetBox cables to its port."""
    from modules.sdn import known
    from modules.sdn import topology as SDN

    if not sdn or sdn.get("state") == "none":
        return None
    controllers = sdn.get("controllers") or []
    got = SDN.layer(controllers)
    nb_names = (netbox or {}).get("names") or {}
    for key, node in got["nodes"].items():
        # The name a switch is drawn by: NetBox's by datapath id, else its own description
        # where it gives one (never a placeholder), else its DPID's short form (the page's).
        s = node["sdn"]
        s["reported"] = s.get("label", "")
        s["netbox"] = known.switch_name(s["dpid"], nb_names)
        s["label"] = s["netbox"] or known.described(s["reported"])
        nodes.setdefault(key, node)
    switch_label = {key: node["sdn"]["label"] or SDN.short(key)
                    for key, node in got["nodes"].items()}
    _name_hosts(got["hosts"], netbox, switch_label)
    hybrid, seen_only = SDN.hybrid_links(
        SDN.lldp_chassis({h: results.get(h, {}) for h in hosts}), managed, got["nodes"])
    for key, node in seen_only.items():
        nodes.setdefault(key, node)
    ifs = _if_index({h: results.get(h, {}) for h in hosts})
    for l in hybrid:
        dev, port = (l["a"], l["port_a"]) if l["a"] in managed else (l["b"], l["port_b"])
        state = _end_state(ifs, dev, port)
        l.update(state=state, down_at=[dev] if state == "down" else [],
                 ends={dev: state})
    for l in got["links"]:
        l.setdefault("down_at", [])
    phys.extend(got["links"])
    phys.extend(hybrid)
    for c in controllers:
        if c["state"] == "not_declared":
            continue
        # Every controller connection is a node with its state and switch count, so one with
        # no switches draws itself ("connected, 0 switches"), never a blank canvas (C2026);
        # Mercury is drawn reading it over its northbound API (C2027's item 3).
        ctl = f"{SDN.CONTROLLER_PREFIX}{c['name']}"
        nodes[ctl] = {"managed": False, "role": "controller", "polled": False,
                      "answering": c["state"] == "read", "lldp_read": False, "overlay": True,
                      "controller": {"name": c["name"], "label": c.get("label", ""),
                                     "state": c["state"], "why": c.get("why", ""),
                                     "read_at": c.get("read_at", ""),
                                     "switches": len(c.get("switches") or []),
                                     "orphans": got["orphans"].get(c["name"], 0),
                                     "northbound": c.get("northbound", "")}}
        nodes.setdefault(MANAGER, {"managed": False, "role": "", "polled": False,
                                   "answering": True, "lldp_read": False, "manager": True})
        phys.append({"a": MANAGER, "port_a": "", "b": ctl, "port_b": "", "kind": "northbound",
                     "overlay": True, "state": "up" if c["state"] == "read" else "unknown",
                     "northbound": c.get("northbound", ""),
                     "sources": [f"controller ({c['name']})"], "reported_by": [],
                     "down_at": []})
        for sw in c.get("switches") or []:
            phys.append({"a": ctl, "port_a": "", "b": SDN.switch_key(sw["dpid"]),
                         "port_b": "", "kind": "control", "overlay": True,
                         "state": "up" if c["state"] == "read" else "unknown",
                         "sources": [f"controller ({c['name']})"], "reported_by": [],
                         "down_at": []})
    drawn = len(got["hosts"]) <= SDN.HOSTS_DRAWN_UP_TO
    if drawn:
        for h in got["hosts"]:
            key = h["key"]
            nodes[key] = {"managed": False, "role": "host", "polled": False,
                          "answering": h["state"] == "read", "lldp_read": False,
                          "overlay": True,
                          "host": {"mac": h["mac"], "ipv4": h.get("ipv4") or [],
                                   "ipv6": h.get("ipv6") or [], "controller": h["controller"],
                                   "port_name": h.get("port_name", ""), "label": h["label"],
                                   "switch": h["switch"], "switch_label": h["switch_label"],
                                   "port": SDN.port_words(h["port_no"]),
                                   "netbox": h.get("netbox", ""),
                                   "elsewhere": h["elsewhere"]}}
            phys.append({"a": h["switch"], "port_a": SDN.port_words(h["port_no"]),
                         "b": key, "port_b": "", "kind": "host", "overlay": True,
                         "state": "up" if h["state"] == "read" else "unknown",
                         "sources": [f"controller ({h['controller']})"], "reported_by": [],
                         "down_at": []})
    merged = _merge_by_dpid(nodes, phys, managed, nb_names)
    said = {"state": sdn.get("state", ""), "why": sdn.get("why", ""),
            "controllers": SDN.said(controllers), "hosts": len(got["hosts"]),
            "hosts_drawn": drawn, "orphans": dict(got["orphans"])}
    if netbox is not None:
        # What NetBox's names are from, for the page: read (the export's hash), absent or
        # unreadable (with why), each its own state; and how many switches are one node with
        # their managed device.
        said["netbox"] = {"state": netbox.get("state", ""), "why": netbox.get("why", ""),
                          "sha": netbox.get("sha", ""), "merged": merged}
    return said


def _name_hosts(hosts: list, netbox, switch_label: dict) -> None:
    """Each of a controller's *hosts* (`sdn.topology.layer`'s) named as NetBox names it, in
    place (C3010): by the device whose interface holds its MAC, else by the one device NetBox
    cables to its switch port when the port holds that one host; ``netbox`` says which
    ("<device> <interface>, by its MAC" or "... by its cable"), "" when NetBox names none.
    A host NetBox does not name keeps its address, or "host on <switch> port <n>", the switch
    by the name it is drawn by (*switch_label*). One pass over the hosts and the rows."""
    from modules.sdn import known
    from modules.sdn import topology as SDN

    rows = (netbox or {}).get("rows") or []
    by_mac = known.host_names(rows)
    by_port, on_port = {}, {}
    for r in rows:
        if not r["mac"] and r["dpid"] is not None and r["port_no"] is not None:
            by_port.setdefault((r["dpid"], r["port_no"]), []).append(r)
    for h in hosts:
        on_port[(int(h["dpid"]), h["port_no"])] = on_port.get((int(h["dpid"]), h["port_no"]),
                                                              0) + 1
    where = {}
    for h in hosts:
        at = (int(h["dpid"]), h["port_no"])
        h["switch_label"] = switch_label.get(h["switch"]) or h["switch_label"]
        h["netbox"] = ""
        if h["mac"] in by_mac:
            name, iface = by_mac[h["mac"]]
            h.update(label=name, netbox=f"{name} {iface}, by its MAC")
        elif len(by_port.get(at) or []) == 1 and on_port[at] == 1:
            r = by_port[at][0]
            h.update(label=r["name"], netbox=f"{r['name']} {r['interface']}, by its cable to "
                                             f"{r['switch']} {r['switch_interface']}")
        else:
            h["label"] = SDN.host_label(h, h["switch_label"])
        where.setdefault(h["mac"], []).append(f"{h['switch_label']} {SDN.port_words(h['port_no'])}")
    for h in hosts:
        here_ = f"{h['switch_label']} {SDN.port_words(h['port_no'])}"
        h["elsewhere"] = [w for w in where[h["mac"]] if w != here_]


#: A cable's link, said by its source (`_cabled`): NetBox records it, nothing measures it.
CABLED = "NetBox (cabled)"


def _cabled(cables: list, nodes: dict, phys: list) -> dict:
    """NetBox's cables between two devices of the map that no measured link joins, added as
    links of their own (``kind`` "cabled", source `CABLED`, ``state`` unknown: recorded, never
    measured), so a device no LLDP scrape or controller reads is drawn where it is cabled, not
    as a device apart (the operator, 2026-12-01, Lab 9: "topology should reference more than
    just SDN controller information for non-SDN devices in the network"; C1863). A measured
    link (LLDP, a controller) between the same two devices wins; a cable whose end is no device
    of the map, or a planned one, is left out. *cables* is the committed NSOT export's
    (`export._cable`'s ``{"a": [[device, interface], ...], "b": [...], "status", "label"}``).
    Returns what became of them, for the page's coverage chip (a view showing a subset says
    so): ``{"read", "drawn", "left": {why: [the cable's ends, in words]}}``."""
    joined = {frozenset((l["a"], l["b"])) for l in phys if not l.get("overlay")}
    # A cable names its devices as NetBox does: a managed device's node is keyed by that name,
    # an SDN switch's by its DPID with NetBox's name beside it (`_controller_layer`'s
    # ``sdn.netbox``; the Lab 9 kit, 2026-12-01: the router's cable to an SDN switch was
    # skipped, the switch's node keyed "of:…5257").
    key_of = {k: k for k in nodes}
    key_of.update({(v.get("sdn") or {}).get("netbox"): k for k, v in nodes.items()
                   if (v.get("sdn") or {}).get("netbox") and (v.get("sdn") or {})["netbox"]
                   not in nodes})
    out = {"read": len(cables), "drawn": 0, "left": {}}

    def left(why, c):
        ends = " to ".join("/".join(map(str, t)) for side in (c.get("a"), c.get("b"))
                           for t in (side or [])[:1])
        out["left"].setdefault(why, []).append(ends)

    for c in cables:
        # Each end is the cable's terminations on that side (`export._cable`: a list of
        # ``[device, interface]``); a cable drawn as a link has one on each side.
        try:
            ((da, pa),), ((db, pb),) = c["a"], c["b"]
        except (KeyError, TypeError, ValueError):
            left("not one interface at each end", c)
            continue
        da, db = key_of.get(da, da), key_of.get(db, db)
        if c.get("status") == "planned":
            left("planned", c)
            continue
        if da == db:
            left("both ends on one device", c)
            continue
        missing = [d for d in (da, db) if d not in nodes]
        if missing:
            left("an end on no device of the map", c)
            continue
        if frozenset((da, db)) in joined:
            left("the two already joined by a measured link", c)
            continue
        if nodes[da].get("overlay") or nodes[db].get("overlay"):
            left("an end drawn as a controller's host or the controller", c)
            continue
        joined.add(frozenset((da, db)))
        a, b = sorted(((da, pa), (db, pb)))
        phys.append({"a": a[0], "port_a": a[1], "b": b[0], "port_b": b[1], "kind": "cabled",
                     "state": "unknown", "sources": [CABLED], "reported_by": [],
                     "down_at": [], "cable": c.get("label") or "",
                     "cable_status": c.get("status") or ""})
        out["drawn"] += 1
    return out


def cables_of(list_name: str, errors: list) -> list:
    """*list_name*'s cables from its committed NSOT export, ``[]`` when it has none committed;
    read in the network's own repository and only where one is there, as `sdn.known.read`
    reads it (a read creates no list); an export that cannot be read is said in the read's
    errors."""
    import os

    from modules import config
    from modules.nsot import export as X
    from modules.nsot import listref
    from modules.nsot.repo import has_repository

    try:
        if not listref.exists(list_name):
            return []
        repo = os.path.join(config.list_data_path(list_name), "config_repo")
        if not has_repository(repo):
            return []
        got = X.read_in(repo, network=list_name)
    except Exception as exc:                         # noqa: BLE001 (said as the read's error)
        errors.append(f"{list_name}: NetBox's cables could not be read ({type(exc).__name__}: "
                      f"{exc})")
        return []
    if not got.get("ok"):
        # Said where a person sees it (the kit, 2026-12-01: a cable never drawn, and nothing
        # on the page said why): absent is no export committed, never a failure.
        if "absent" not in str(got.get("state") or "") and got.get("error"):
            errors.append(f"{list_name}: NetBox's cables were not read: {got.get('error')}")
        return []
    # The records are the export's ``body`` (`export.build`: ``{"schema_version", "network",
    # "netbox_version", "body"}``; the kit, 2026-12-01: read from the top, every network had
    # no cables and nothing said so).
    return list(((got.get("export") or {}).get("body") or {}).get("cables") or [])


def _merge_by_dpid(nodes: dict, phys: list, managed: set, nb_names: dict) -> int:
    """One node per device (C3010): a controller's switch whose NetBox device (matched by its
    datapath id, *nb_names*) is one of this network's managed devices is folded into that
    device's node, in place: the managed node takes the switch's ``sdn`` (with ``key``, the
    DPID key it was, for a reader that has only the DPID), every link, control link and host
    of the switch is the device's, and the DPID's own node is gone. Returns how many were
    merged. A switch NetBox does not name, or whose device this network does not manage,
    stays its own node, keyed by DPID."""
    from modules.sdn import topology as SDN

    alias = {}
    for key, node in list(nodes.items()):
        s = node.get("sdn") or {}
        name = nb_names.get(s.get("dpid")) if SDN.is_switch(key) else None
        if name and name in managed and name in nodes and name != key:
            alias[key] = name
    for key, name in alias.items():
        gone = nodes.pop(key)
        mine = nodes[name]
        mine["sdn"] = dict(gone["sdn"], key=key)
        mine["role"] = mine.get("role") or gone.get("role", "")
        # The controller reads it: it answers by that measurement where no scrape says so.
        mine["answering"] = bool(mine.get("answering") or gone.get("answering"))
    if not alias:
        return 0
    for l in phys:
        for end in ("a", "b"):
            if l[end] in alias:
                l[end] = alias[l[end]]
        if l.get("ends_detail"):
            l["ends_detail"] = {alias.get(k, k): v for k, v in l["ends_detail"].items()}
    for node in nodes.values():
        h = node.get("host")
        if h and h.get("switch") in alias:
            h["switch"] = alias[h["switch"]]
    return len(alias)


def _peer_by_lldp(hv: dict, host: str, address: str, phys: list) -> str:
    """The LLDP neighbour on *host*'s interface whose subnet holds *address*, or ``""``."""
    import ipaddress

    from modules.nsot.ifnames import same_interface

    try:
        addr = ipaddress.ip_address(address)
    except ValueError:
        return ""
    for iface in hv.get("interfaces") or []:
        nets = []
        v4 = (iface.get("ipv4") or "").split()
        if len(v4) == 2:
            try:
                nets.append(ipaddress.ip_interface(f"{v4[0]}/{v4[1]}").network)
            except ValueError:
                pass
        for v6 in iface.get("ipv6") or []:
            try:
                nets.append(ipaddress.ip_interface(v6).network)
            except ValueError:
                pass
        if not any(addr.version == n.version and addr in n for n in nets):
            continue
        for l in phys:
            if l["a"] == host and same_interface(l["port_a"], iface.get("name", "")):
                return l["b"]
            if l["b"] == host and same_interface(l["port_b"], iface.get("name", "")):
                return l["a"]
    return ""


def _product() -> str:
    from modules import brand
    return brand.PRODUCT_SHORT


def _why_apart(device: str, node: dict, layer: str, alone: bool) -> str:
    if not node.get("managed"):
        return "not managed: seen only in a neighbour's report"
    if layer == "physical":
        if not node.get("lldp_read"):
            return "not polled: no LLDP target scrapes it (its saved config configures no SNMP)"
        if not node.get("polled"):
            return "not polled now: its last LLDP scrape failed"
        return ("no LLDP neighbour among the managed devices" if alone else
                "connected only among themselves: no LLDP link reaches the rest")
    return (f"no {LAYER_WORDS[layer]} adjacency up to the rest" if alone else
            f"its {LAYER_WORDS[layer]} adjacencies reach only each other")


# ---------------------------------------------------------------------------- the reader

def rip_answer(clock=time.time) -> tuple:
    """``({list: {device: answer}}, error)``: the RIP reader's last good value while it is
    current (read within its promise, `reader_job.page_promise`); past it, nothing, and the
    error says when it was read, so stale RIP is drawn as not read, never as up."""
    import calendar

    from modules.readers import rip

    got = reader_job.read_cached(rip.NAME)
    good = (got.get("doc") or {}).get("last_good") or {}
    if not good:
        return {}, "" if got["state"] == "absent" else f"RIP: {got['why'] or 'never read'}"
    try:
        at = calendar.timegm(time.strptime(good.get("value_at", ""), "%Y-%m-%dT%H:%M:%SZ"))
    except ValueError:
        return {}, f"RIP: the stored read's time {good.get('value_at')!r} is not a time"
    promise = reader_job.page_promise(rip.READER)
    if clock() - at > promise:
        return {}, (f"RIP: last read at {good['value_at']}, more than {promise} s ago; drawn "
                    "as not read")
    return (good.get("value") or {}).get("lists") or {}, ""


def read(source=None, population=None, clock=time.time, previous=None, expected=None,
         at_here=None, rip=None, sdn=None, netbox=None) -> dict:
    """Every network's graph (`network_graph`). *sdn* is ``sdn(network, now) ->`` the
    network's controller topology (`sdn.topology.stored`, the SDN reader's stored value), a
    test's in place of the store's; *netbox* is ``netbox(network) ->`` NetBox's view of a
    network that has a controller layer (`sdn.known.read`), a test's in place of the read."""
    from modules import integration_groups as IG
    from modules.neighbours import committed_intents
    from modules.nsot import listref
    from modules.readers.adjacencies import lists
    from modules.sdn import topology as SDN

    try:
        configured, results, up = (source or (lambda: IG.merged("prometheus",
                                                                prometheus_series, width=3)))()
    except RuntimeError as exc:
        # Prometheus configured and not answering (the Lab 9 kit behind a VPN client,
        # 2026-11-20): the controller's layer needs no Prometheus, so it is still read and
        # drawn, saying why the routed map is not; with no controller layer to draw, the
        # failure is the reader's, as before.
        out = _controllers_only(population or lists, sdn or SDN.stored, clock, netbox)
        if not out.get("networks"):
            raise
        why = str(exc)[:300]
        return dict(out, prometheus_unread=why, errors=list(out.get("errors") or []) + [why])
    if not configured:
        # C1928: with no Prometheus there is no routed map, and a network's controller layer
        # (the SDN reader's stored value, which needs no Prometheus) is still read and drawn.
        return _controllers_only(population or lists, sdn or SDN.stored, clock, netbox)
    rip_lists, rip_error = (rip or rip_answer)(clock)
    if previous is None:
        got = reader_job.read_cached(READER_NAME)
        last = (got.get("doc") or {}).get("last_good")
        previous = (last or {}).get("value") if last else None
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(clock()))
    networks, errors, own = {}, [], {}
    for list_name, ref, hosts in (population or lists)():
        first = len(errors)
        intents, err = committed_intents(ref.repo_dir)
        if err:
            errors.append(f"{list_name}: {err}")
        roles = {}
        for h in hosts:
            for metric in ("lldpRemEntry", "ifOperStatus"):
                for row in (results.get(h) or {}).get(metric) or []:
                    roles.setdefault(h, (row.get("metric") or {}).get("role", ""))
        declared = (expected or _expected)(list_name)
        if declared.get("state") == "unreadable":
            errors.append(f"{list_name}: {declared['error']}")
        before, before_links = None, None
        if previous is not None:
            was = network_of(previous, ref) or {}
            before = {layer: a.get("island_state") or {}
                      for layer, a in (was.get("analysis") or {}).items()}
            before_links = {layer: {_link_key(layer, l): {k: l.get(k) for k in
                                                          ("state", "since", "since_seen")}
                                    for l in links}
                            for layer, links in (was.get("layers") or {}).items()}
        # Keyed by the network's one id (C1903), never its display name: a reader of this
        # value finds it through `network_of`, by either spelling.
        topo = _sdn_of(sdn or SDN.stored, list_name, clock(), errors)
        networks[listref.network_id(ref)] = network_graph(
            hosts, roles, intents, results, up, expected=declared.get("islands") or {},
            previous=before, now=now, at_here=here() if at_here is None else at_here,
            before_links=before_links, rip=listref.keyed(rip_lists, ref) or {},
            sdn=topo, netbox=_netbox_of(netbox, list_name, topo, errors),
            cables=cables_of(list_name, errors))
        own[listref.network_id(ref)] = errors[first:]
    if rip_error:
        errors.append(rip_error)
    # C4419: each network's own errors beside the whole list (kept for its readers), so a
    # network's page draws its own and the read's, never another network's.
    return {"configured": True, "networks": networks, "errors": errors,
            "network_errors": own, "read_at": now}


def _controllers_only(population, sdn, clock, netbox=None) -> dict:
    """`read`'s value with no Prometheus configured (C1928): ``configured`` False, and the
    graph of each network that has a controller connection, drawn from the SDN reader's stored
    value alone: its switches, links and hosts, its managed devices not scraped, no routing
    layer and no intended neighbour (nothing was measured to hold intent against), ``routed``
    False. A network with no controller connection has no graph, as before; with none at all
    the value is the one a reader of it has always had."""
    from modules.nsot import listref

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(clock()))
    networks, errors, own = {}, [], {}
    for list_name, ref, hosts in population():
        first = len(errors)
        topo = _sdn_of(sdn, list_name, clock(), errors)
        if not topo or topo.get("state") == "none":
            continue
        networks[listref.network_id(ref)] = network_graph(
            hosts, {}, {}, {}, {}, expected={}, previous=None, now=now, at_here=[],
            sdn=topo, netbox=_netbox_of(netbox, list_name, topo, errors), scraped=False,
            cables=cables_of(list_name, errors))
        own[listref.network_id(ref)] = errors[first:]
    if not networks:
        return {"configured": False, "networks": {}, "errors": []}
    return {"configured": False, "networks": networks, "errors": errors,
            "network_errors": own, "read_at": now}


def _netbox_of(fn, list_name: str, topo, errors: list):
    """NetBox's view of *list_name*'s fabric (`sdn.known.read`: its committed NSOT export), or
    None for a network with no controller layer (nothing is read for it). *fn* is a test's in
    place of the read. A view that cannot be read is said in the read's errors, and the layer
    is drawn without NetBox's names (absent and unreadable stay apart in the value)."""
    if not topo or topo.get("state") == "none":
        return None
    from modules.sdn import known

    try:
        got = (fn or known.read)(list_name)
    except Exception as exc:                         # noqa: BLE001 (said as the read's error)
        got = dict(known.NOT_ASKED, state="unreadable", why=f"{type(exc).__name__}: {exc}")
    if got.get("state") == "unreadable":
        errors.append(f"{list_name}: NetBox's names for the controller layer could not be read "
                      f"({got.get('why')})")
    return got


READER_NAME = "topology-graph"


def network_of(value, network):
    """*network*'s graph in the reader's value (`read`'s ``{"networks": {id: graph}}``), or
    None when the read holds none for it. *network* is its display name, its id or a
    `ListRef`; one no network answers to raises `listref.UnknownList` (C1903: the value was
    keyed by the display name, so a caller with the id read nothing and said only "holds
    nothing"). Every reader of this value asks here, never the mapping itself."""
    from modules.nsot import listref

    return listref.keyed((value or {}).get("networks"), network)


def _sdn_of(fn, list_name: str, now: float, errors: list):
    """*list_name*'s controller topology, or None; a failure to read it is said in the read's
    errors and the rest of the graph is drawn (the controller layer is one source of many)."""
    try:
        return fn(list_name, now)
    except Exception as exc:                         # noqa: BLE001 (said as the read's error)
        errors.append(f"{list_name}: the controller topology could not be read "
                      f"({type(exc).__name__}: {exc})")
        return {"state": "could not read", "why": f"{type(exc).__name__}: {exc}",
                "controllers": []}


def _expected(list_name: str) -> dict:
    from modules import topology_expected
    try:
        return topology_expected.read(list_name)
    except Exception as exc:                         # noqa: BLE001 (said as the read's error)
        return {"state": "unreadable", "islands": {}, "error": str(exc)}


READER = reader_job.register(reader_job.Reader(
    name=READER_NAME,
    what="how each network is connected, layer by layer, and where it is weak",
    endpoints=("Prometheus: GET /api/v1/query for lldpRemEntry, lldpRemPortId, ifOperStatus, "
               "ifHighSpeed, ospfNbrState, ospfv3NbrState, cbgpPeer2State, "
               "lldpRemChassisId, lldpLocPortDesc and up (the whole fleet, per configuration)",
               "this host: each list's committed host_vars at HEAD",
               "the SDN reader's stored value: each controller's topology (switches, links, "
               "hosts), never a controller call",
               "this host: a network's committed NSOT export, where it has a controller layer, "
               "for NetBox's names of the controller's switches and hosts"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the LLDP and routing jobs' scrape interval (60 s since 2026-10-01): a "
                    "faster read only re-reads the same sample"),
    dependency=reader_job.PROMETHEUS,
    read=read,
    invalidates=("topology",),
    remedy="Read the error above: it names what Prometheus or the repository answered",
    window="Prometheus's last sample of each device's LLDP and routing tables",
    announce_if=changed,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
