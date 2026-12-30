"""Topology's Path… (board D, signed off 2026-10-12; C693, C694): the path packets take from one
device to an address, read hop by hop from each device's own forwarding table.

Each routed hop is asked `show ip cef <destination>` (`show ipv6 cef` for an IPv6 one, C2415)
through the reads engine (allowlisted, the device held while read, masked, recorded on History ›
Reads); its answer names the next hops, and the device holding each next hop's address
(committed intent, as the topology reader stores it) is read next. An IPv6 link-local next hop
is named by the diagnosis's own resolver (`diagnose_reach.resolver`: the one other device on
the egress prefix, or on a shared one the OSPFv3 neighbour holding it, C2742). Equal-cost next
hops branch. A trace stops, and says why, at the
destination, a device with no route, a hop it cannot read (never guessed past), a loop, a next
hop no device of the network holds (where the network's knowledge ends), or its bounds.

Layer 2 is not read: between two routed hops the map draws the cabling's path through switches,
dashed. The trace is a job; its record is written as each level lands, so any worker draws it
and it reads again later, and it announces `path_trace`.
"""

import ipaddress
import json
import logging
import os
import re
import time
import uuid
from modules import filestore

log = logging.getLogger(__name__)

#: At most this many branches (equal-cost next hops multiply) and hops in one branch; past
#: either the trace stops and says which bound it reached, never silence.
MAX_BRANCHES = 8
MAX_HOPS = 16

#: The command a trace sends each hop, by the destination's family, the destination its only
#: field (one address). An IPv6 trace may also ask a device its OSPFv3 neighbours, once, to
#: name a link-local next hop (`diagnose.TEMPLATES["ospfv3_neighbor_detail"]`).
COMMAND = "show ip cef {dest}"
COMMAND6 = "show ipv6 cef {dest}"

#: Traces kept per network, newest first; older records are removed as a new one is written.
KEEP = 50

ANNOUNCE_KEYS = ("path_trace",)
ANNOUNCER = "path-trace"

#: How a branch ends, as the map draws it: `on` delivered; `out` handed to a device outside
#: the network (C696: the right outcome for an address beyond it, and where Mercury's
#: knowledge ends, so neither delivered nor a failure); `drop` stopped short.
ENDS = {"delivered": "on", "dropped": "drop", "unread": "drop", "loop": "drop",
        "edge": "out", "bounded": "drop"}
RANK = {"on": 2, "out": 1, "drop": 0}
END_WORDS = {"delivered": "delivered", "dropped": "dropped", "unread": "not read",
             "loop": "a loop", "edge": "leaves the network", "bounded": "stopped at a bound"}

#: The trace's steps, in order, as the manual names them (how-it-works/path-trace.md).
STEPS = ("refuse", "read", "follow", "stop", "record")

_NEXTHOP = re.compile(r"^\s*nexthop\s+(\S+)\s+(\S+)")
_NEXT_HOP = re.compile(r"^\s*next hop\s+([^,\s]+),\s*(\S+)")
_VIA = re.compile(r"^\s*via\s+([0-9.]+),\s*([A-Za-z][^,\s]*)")
_ATTACHED = re.compile(r"^\s*(?:attached|connected) to\s+(\S+)")
_PREFIX = re.compile(r"^(\d+\.\d+\.\d+\.\d+/\d+)")
#: `show ipv6 cef <destination>`'s first line (captured on an IOS-XE router and an IOS switch,
#: tests/fixtures/diagnose/: `2001:DB8:1::14/128`, `2001:DB8::/32`, `::/0`).
_PREFIX6 = re.compile(r"^([0-9A-Fa-f:]*:[0-9A-Fa-f:]*/\d+)$")


# ---------------------------------------------------------------------------- one answer

def parse_cef(text: str, family: int = 4) -> dict:
    """One device's `show ip cef <destination>` answer (*family* 6: `show ipv6 cef`'s):
    ``{state, prefix, hops, iface, why}``.

    *state* is ``next`` (``hops`` each ``{address, iface}``), ``attached`` (the destination is
    on ``iface``'s segment), ``receive`` (the device holds the address), ``no_route``, ``drop``
    (a discard or null route: `attached to Null0`, captured from IPv6 CEF on an IOS-XE router)
    or ``unknown`` (``why`` says what was not understood). An IPv6 next hop is most often a
    link-local address (captured), which no intent holds: the caller names its device."""
    if family == 6:
        return _parse_cef6(text or "")
    text = text or ""
    out = {"state": "unknown", "prefix": "", "hops": [], "iface": "", "why": ""}
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    if not lines:
        out["why"] = "the device answered nothing"
        return out
    if lines[0].lstrip().startswith("%"):
        out["why"] = lines[0].strip()
        return out
    m = _PREFIX.match(lines[0].strip())
    out["prefix"] = m.group(1) if m else ""
    for line in lines[1:]:
        low = line.strip().lower()
        for rx in (_NEXTHOP, _NEXT_HOP, _VIA):
            hm = rx.match(line)
            if hm:
                try:
                    addr = str(ipaddress.IPv4Address(hm.group(1)))
                except ValueError:
                    break
                hop = {"address": addr, "iface": hm.group(2)}
                if hop not in out["hops"]:
                    out["hops"].append(hop)
                break
        else:
            am = _ATTACHED.match(line)
            if am and out["state"] == "unknown" and am.group(1).lower().startswith("null"):
                # A discard route, never "delivered onto Null0's segment" (C2415's capture).
                out["state"] = "drop"
            elif am and out["state"] == "unknown":
                out.update(state="attached", iface=am.group(1))
            elif low.startswith("receive"):
                out["state"] = "receive"
                out["iface"] = low.split(" for ", 1)[1] if " for " in low else ""
            elif low == "no route":
                out["state"] = "no_route"
            elif low in ("drop", "discard", "null") or low.startswith("attached to null"):
                out["state"] = "drop"
    if out["hops"] and out["state"] == "unknown":
        out["state"] = "next"
    if out["state"] == "unknown":
        out["why"] = f"not an answer the trace reads: {lines[0].strip()[:80]!r}"
    return out


def _parse_cef6(text: str) -> dict:
    """`show ipv6 cef <destination>`: the same answer as `parse_cef`'s, each next hop's address
    in Python's form (lower case), a link-local one kept as printed by the device's form."""
    out = {"state": "unknown", "prefix": "", "hops": [], "iface": "", "why": ""}
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    if not lines:
        out["why"] = "the device answered nothing"
        return out
    if lines[0].lstrip().startswith("%"):
        out["why"] = lines[0].strip()
        return out
    m = _PREFIX6.match(lines[0].strip())
    if not m:
        out["why"] = f"not an answer the trace reads: {lines[0].strip()[:80]!r}"
        return out
    try:
        out["prefix"] = str(ipaddress.IPv6Network(m.group(1), strict=False))
    except ValueError:
        out["why"] = f"not an IPv6 prefix: {m.group(1)!r}"
        return out
    for line in lines[1:]:
        low = line.strip().lower()
        hm = _NEXTHOP.match(line)
        if hm:
            try:
                addr = str(ipaddress.IPv6Address(hm.group(1)))
            except ValueError:
                continue
            hop = {"address": addr, "iface": hm.group(2)}
            if hop not in out["hops"]:
                out["hops"].append(hop)
            continue
        am = _ATTACHED.match(line)
        if am and out["state"] == "unknown":
            if am.group(1).lower().startswith("null"):
                out["state"] = "drop"
            else:
                out.update(state="attached", iface=am.group(1))
        elif low.startswith("receive"):
            out["state"] = "receive"
            out["iface"] = line.strip().split(" for ", 1)[1] if " for " in low else ""
        elif low == "no route":
            out["state"] = "no_route"
    if out["hops"] and out["state"] == "unknown":
        out["state"] = "next"
    if out["state"] == "unknown":
        out["why"] = f"not an answer the trace reads: {lines[0].strip()[:80]!r}"
    return out


def answer_words(cef: dict) -> str:
    """The hop's answer as the card says it."""
    p = cef.get("prefix") or "?"
    if cef["state"] == "next":
        return f"{p}, next hop " + ", ".join(
            f"{h['address']} out {_short(h['iface'])}" for h in cef["hops"])
    if cef["state"] == "attached":
        return f"{p} attached to {_short(cef['iface'])}"
    if cef["state"] == "receive":
        return f"{p}: its own address" + (f" ({cef['iface']})" if cef["iface"] else "")
    if cef["state"] == "no_route":
        return f"no route ({p})"
    if cef["state"] == "drop":
        return f"{p}: discarded"
    return cef.get("why") or "not understood"


def _short(iface: str) -> str:
    from modules.nsot.ifnames import abbreviate
    return abbreviate(iface) or iface


# ---------------------------------------------------------------------------- the network

def _family(addr: str) -> int:
    try:
        return ipaddress.ip_address(str(addr)).version
    except ValueError:
        return 0


def owners(nodes: dict, bgp: list = (), family: int = 4) -> dict:
    """``{address: device}`` of *family* from the stored topology: each device's intent
    addresses, and an outside peer's peering address from the BGP layer, each in its canonical
    form. An address two devices hold (a lab tool's shared management address) names neither:
    a next hop there is not attributed."""
    seen = {}
    for name, n in (nodes or {}).items():
        for _iface, addr in n.get("addresses") or []:
            if _family(addr) == family:
                seen.setdefault(str(ipaddress.ip_address(addr)), set()).add(name)
    for l in bgp or []:
        ext, addr = l.get("external"), str(l.get("address") or "")
        if ext and addr and _family(addr) == family:
            seen.setdefault(str(ipaddress.ip_address(addr)), set()).add(ext)
    return {a: next(iter(s)) for a, s in seen.items() if len(s) == 1}


def destinations(nodes: dict, bgp: list = ()) -> list:
    """What To offers: each outside peer's IPv4 peering addresses (``r5 (outside, AS 65002):
    198.51.100.1, r3's peering``), then each routing device's loopback, its IPv4 one and then
    its IPv6 one (C2415: an IPv6 To is traced with `show ipv6 cef`). ``[{value, words,
    device}]``."""
    out, taken = [], set()
    for l in sorted(bgp or [], key=lambda l: (l.get("external") or "", str(l.get("address")))):
        ext, addr = l.get("external"), str(l.get("address") or "")
        if not ext or not addr or ":" in addr or addr in taken:
            continue
        asn = (l.get("asn") or {}).get(ext)
        mine = l["a"] if l.get("b") == ext else l.get("b")
        taken.add(addr)
        out.append({"value": addr, "device": ext,
                    "words": f"{ext} (outside{f', AS {asn}' if asn else ''}): {addr}, "
                             f"{mine}'s peering"})
    for name in sorted(nodes or {}):
        n = nodes[name]
        if not n.get("managed") or not n.get("l3"):
            continue
        for fam, said in ((4, "its loopback"), (6, "its IPv6 loopback")):
            lo = next((str(ipaddress.ip_address(a)) for i, a in n.get("addresses") or []
                       if str(i).lower().startswith("lo") and _family(a) == fam
                       and not ipaddress.ip_address(a).is_link_local), "")
            if lo and lo not in taken:
                taken.add(lo)
                out.append({"value": lo, "device": name, "words": f"{name} ({said} {lo})"})
    return out


def sources(nodes: dict) -> list:
    """What From offers: the managed devices that take part in routing."""
    return sorted(n for n, v in (nodes or {}).items() if v.get("managed") and v.get("l3"))


def switches(nodes: dict) -> set:
    """The devices a frame may cross between two routed hops: those the map draws as switches.
    A router never carries the segment between two others."""
    from modules.topology_layout import node_class
    return {n for n, v in (nodes or {}).items()
            if node_class(n, v) in ("switch", "l3switch")}


def l2_path(phys: list, a: str, a_iface: str, b: str, through: set) -> list:
    """The cabling's path from *a* (leaving on *a_iface*) to *b* across *through* (switches):
    ``[(x, y), ...]`` edges, every shortest one, or ``[]`` when none is drawn. Layer 2 is not
    read, so this is the cabling's claim, drawn dashed."""
    import networkx as nx

    g = nx.Graph()
    for l in phys or []:
        if l.get("state") in ("up", "unknown"):
            g.add_edge(l["a"], l["b"])
    if a not in g or b not in g:
        return []
    port = _short(a_iface)
    # The cable the hop leaves on, when its egress is a cabled port; an SVI's is any of them.
    first = {l["b"] if l["a"] == a else l["a"] for l in phys or []
             if a in (l["a"], l["b"]) and
             (l.get("port_a") if l["a"] == a else l.get("port_b")) == port}
    sub = g.subgraph({n for n in g if n in through - {a, b}} | {a, b}).copy()
    if first:
        for n in list(sub.neighbors(a)):
            if n not in first:
                sub.remove_edge(a, n)
    try:
        paths = list(nx.all_shortest_paths(sub, a, b))
    except nx.NetworkXNoPath:
        return []
    return sorted({tuple(sorted(p[i:i + 2])) for p in paths for i in range(len(p) - 1)})


# ---------------------------------------------------------------------------- the trace

def trace(source: str, dest: str, owner_of: dict, read, managed: set, *, family: int = 4,
          resolve=None) -> dict:
    """Follow *dest* from *source*. *read(devices)* answers ``{device: {"ok", "answer",
    "why"}}`` for one level's devices at once; each device is read once per trace. *family* 6
    reads each answer as `show ipv6 cef`'s. *resolve(device, next_hop)* (optional) names a next
    hop's device where *owner_of* cannot (an IPv6 link-local next hop): ``(owner, why)``, and an
    owner it cannot name with a *why* stops the branch there, not read past, never "leaves the
    network".

    Returns ``{branches, ends, read_order}``: each branch ``{hops, end, words}``, each hop
    ``{device, answer, words, to, to_address, iface}``."""
    dest_owner = owner_of.get(dest, "")
    answers, order = {}, []
    active = [{"hops": [], "at": source, "seen": [source]}]
    done = []
    while active:
        need = sorted({b["at"] for b in active if b["at"] not in answers})
        if need:
            got = read(need) or {}
            order.append(need)
            for d in need:
                r = got.get(d) or {"ok": False, "why": "no answer came back"}
                answers[d] = (parse_cef(r.get("answer", ""), family) if r.get("ok")
                              else {"state": "unread", "why": r.get("why") or "not read"})
        nxt = []
        for b in active:
            dev, cef = b["at"], answers[b["at"]]
            hop = {"device": dev, "answer": cef, "words": answer_words(cef)
                   if cef["state"] != "unread" else f"not read: {cef['why']}"}
            hops = b["hops"] + [hop]
            if cef["state"] == "unread":
                done.append(_end(hops, "unread", f"the trace stops at {dev}: not read "
                                                 f"({cef['why']}); what follows is not known"))
            elif cef["state"] == "receive" or (dest_owner and dest_owner == dev):
                done.append(_end(hops, "delivered", f"delivered: {dev} holds {dest}"))
            elif cef["state"] == "attached":
                hop.update(to=dest_owner, to_address=dest, iface=cef["iface"])
                if dest_owner:
                    hop["words"] += f": {dest_owner}'s address"
                done.append(_end(hops, "delivered",
                                 f"delivered to {dest_owner}" if dest_owner else
                                 f"delivered onto {_short(cef['iface'])}'s segment at {dev}"))
            elif cef["state"] == "no_route":
                done.append(_end(hops, "dropped", f"dropped at {dev}: no route to {dest}"))
            elif cef["state"] == "drop":
                done.append(_end(hops, "dropped", f"dropped at {dev}: its route discards it"))
            elif cef["state"] != "next":
                done.append(_end(hops, "unread", f"the trace stops at {dev}: {cef['why']}"))
            else:
                for nh in cef["hops"]:
                    owner, unnamed = owner_of.get(nh["address"], ""), ""
                    if not owner and resolve is not None:
                        owner, unnamed = resolve(dev, nh)
                    h = dict(hop, to=owner, to_address=nh["address"], iface=nh["iface"])
                    # This branch's own next hop, never its siblings'.
                    h["words"] = (f"{cef['prefix'] or '?'}, next hop {nh['address']}"
                                  + (f" ({h['to']})" if h["to"] else "")
                                  + f" out {_short(nh['iface'])}")
                    branch = b["hops"] + [h]
                    if not owner and unnamed:
                        done.append(_end(branch, "unread", f"the trace stops at {dev}: its next "
                                                           f"hop {nh['address']} is not named "
                                                           f"({unnamed})"))
                    elif not owner:
                        done.append(_end(branch, "edge", f"leaves the network at {dev} toward "
                                                         f"{nh['address']}, which no device of "
                                                         "the network holds"))
                    elif owner == dest_owner:
                        done.append(_end(branch, "delivered", f"delivered to {owner}"))
                    elif owner in b["seen"]:
                        done.append(_end(branch, "loop", f"{dev} sends it back to {owner}: a "
                                                         "forwarding loop"))
                    elif owner not in managed:
                        done.append(_end(branch, "edge", f"leaves the network at {dev} toward "
                                                         f"{owner}"))
                    elif len(branch) >= MAX_HOPS:
                        done.append(_end(branch, "bounded", f"stopped: more than {MAX_HOPS} "
                                                            "hops"))
                    else:
                        nxt.append({"hops": branch, "at": owner, "seen": b["seen"] + [owner]})
        room = MAX_BRANCHES - len(done)
        if len(nxt) > max(room, 0):
            for b in nxt[max(room, 0):]:
                done.append(_end(b["hops"], "bounded", f"stopped: more than {MAX_BRANCHES} "
                                                       "equal-cost branches"))
            nxt = nxt[:max(room, 0)]
        active = nxt
    done.sort(key=lambda b: (-RANK[b["cls"]], [h["device"] for h in b["hops"]]))
    return {"branches": done, "read_order": order,
            "delivered": sum(1 for b in done if b["end"] == "delivered")}


def _end(hops: list, end: str, words: str) -> dict:
    return {"hops": hops, "end": end, "cls": ENDS[end], "words": words}


def drawn(result: dict, phys: list, nodes: dict) -> dict:
    """What the map lights: ``{"edges": {"a|b": {cls, l2}}, "nodes": {device: cls}}``. Where
    branches share a link or a device, a delivered branch's colour wins, then one leaving the
    network (C696: handed to a device outside it), then one that stops."""
    edges, lit = {}, {}
    through = switches(nodes)

    def put(key, cls, l2):
        cur = edges.get(key)
        if cur is None or RANK[cls] > RANK[cur["cls"]]:
            edges[key] = {"cls": cls, "l2": l2}
        elif cur["cls"] == cls:
            cur["l2"] = cur["l2"] and l2

    def mark(device, cls):
        if device not in lit or RANK[cls] > RANK[lit[device]]:
            lit[device] = cls

    for b in result.get("branches") or []:
        for h in b["hops"]:
            mark(h["device"], b["cls"])
            if not h.get("to"):
                continue
            path = l2_path(phys, h["device"], h.get("iface") or "", h["to"], through)
            for a, z in path:
                put(f"{a}|{z}", b["cls"], len(path) > 1)
            if b["end"] in ("delivered", "edge") and h is b["hops"][-1]:
                mark(h["to"], b["cls"])
    return {"edges": edges, "nodes": lit}


# ---------------------------------------------------------------------------- the record

def _dir(list_name: str) -> str:
    from modules import config
    return os.path.join(config.get_list_data_dir(list_name), "paths")


def _path(list_name: str, trace_id: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{32}", trace_id or ""):
        raise ValueError(f"not a trace id: {trace_id!r}")
    return os.path.join(_dir(list_name), f"{trace_id}.json")


def _made_dir(list_name: str) -> str:
    """The records' folder, made for a writer; a DELETED network's is refused
    (`network_store.NetworkDeleted`, C1092), its folder never made again."""
    from modules import network_store
    folder = network_store.own(list_name, "paths", create=True)
    filestore.make_dirs(folder)
    return folder


def _write(list_name: str, record: dict) -> None:
    _made_dir(list_name)
    path = _path(list_name, record["id"])
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=1)
    os.replace(tmp, path)


def _prune(list_name: str) -> None:
    folder = _dir(list_name)
    try:
        names = [n for n in os.listdir(folder) if n.endswith(".json")]
    except FileNotFoundError:
        return
    names.sort(key=lambda n: os.path.getmtime(os.path.join(folder, n)), reverse=True)
    for n in names[KEEP:]:
        try:
            os.remove(os.path.join(folder, n))
        except OSError:
            log.warning("path trace: could not remove the old record %s", n)


def _running_path(list_name: str, source: str) -> str:
    return os.path.join(_dir(list_name), "running-" + re.sub(r"[^A-Za-z0-9_.-]", "_", source)
                        + ".lock")


def _claim(list_name: str, source: str, record: dict):
    """C1033: one trace from *source* at a time, across processes. ``(fd, "")`` holding the
    source's lock for the trace's length (the kernel lets it go if the process stops), or
    ``(None, why)`` naming the trace already running from it: which, who started it, when."""
    import fcntl

    _made_dir(list_name)
    path = _running_path(list_name, source)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        try:
            with open(path, encoding="utf-8") as fh:
                other = json.load(fh)
        except (OSError, ValueError):
            other = {}
        finally:
            os.close(fd)
        return None, running_words(source, other)
    os.ftruncate(fd, 0)
    os.write(fd, json.dumps({k: record[k] for k in ("id", "actor", "dest", "started_at")})
             .encode())
    return fd, ""


def running_words(source: str, other: dict, now: float = None) -> str:
    """The refusal of a second trace from *source* while *other* runs."""
    from modules.display_names import people

    now = time.time() if now is None else now
    started = other.get("started_at")
    when = (f"at {time.strftime('%H:%M:%S UTC', time.gmtime(started))}, "
            f"{max(0, int(now - started))} s ago"
            if isinstance(started, (int, float)) else "at a time it did not record")
    by = people(other.get("actor") or "") or "someone it did not record"
    to = f" to {other['dest']}" if other.get("dest") else ""
    return (f"a path trace from {source}{to} is already running, started by {by} {when}; "
            f"its answer is drawn here when it ends, and a trace from {source} can start then")


def _let_go(fd) -> None:
    if fd is None:
        return
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def get(list_name: str, trace_id: str):
    """The trace's record, or None when there is none; ``{"unreadable": why}`` when its file
    cannot be read (absent and unreadable are different states). Raises ValueError for what is
    not a trace id."""
    path = _path(list_name, trace_id)
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return None
    except ValueError as exc:
        return {"unreadable": str(exc)}
    except OSError as exc:
        return {"unreadable": f"{type(exc).__name__}: {exc}"}


def _announce() -> None:
    try:
        from modules import invalidation
        invalidation.announce(ANNOUNCE_KEYS, by=ANNOUNCER, ok=True)
    except Exception:                                 # noqa: BLE001 (a page's progress only)
        log.debug("path trace: an announcement failed", exc_info=True)


def refusal(source: str, dest: str, sources_: list) -> str:
    """Why this trace cannot start, or ``""``: the comparison and both operands."""
    if source not in sources_:
        return (f"From is {source!r}, which is not one of this network's routing devices "
                f"({', '.join(sources_) or 'none'})")
    try:
        addr = ipaddress.ip_address(dest)
    except ValueError:
        return f"To is {dest!r}, which is not an address"
    if addr.is_link_local:
        return (f"To is {dest}, a link-local address: it names a neighbour on one segment, "
                "not a destination a path is followed to")
    return ""


def _resolver(list_name: str, ask, intents: dict = None):
    """An IPv6 trace's name for a link-local next hop: the diagnosis's own resolver
    (`diagnose_reach.resolver`, one code path for both) over the network's committed intent,
    asking a device its OSPFv3 neighbours through *ask* (the trace's own reads, recorded with
    it) when its segment is shared. Intent that cannot be read names no link-local next hop,
    and the branch says so."""
    from modules.heal import diagnose as D
    from modules.heal import diagnose_parse as P
    from modules.heal.diagnose_reach import resolver
    from modules.neighbours import _all_lines

    if intents is None:
        from modules.neighbours import committed_intents
        from modules.nsot import listref
        try:
            intents, why = committed_intents(listref.resolve(list_name).repo_dir)
        except Exception as exc:                      # noqa: BLE001 (said on the branch)
            intents, why = {}, f"{type(exc).__name__}: {exc}"
        if why:
            log.warning("path trace: %s's committed intent: %s", list_name, why)
    lines = _all_lines(intents or {})

    def neighbours(dev: str) -> tuple:
        try:
            cmd = D.render("ospfv3_neighbor_detail",
                           D.dialect_of((lines.get(dev) or {}).get("platform"), dev))
        except D.Refused as exc:
            return None, str(exc)
        r = (ask([dev], cmd) or {}).get(dev) or {}
        if not r.get("ok"):
            return None, f"`{cmd}` on {dev}: {r.get('why') or 'not read'}"
        got = P.parse("ospfv3_neighbor_detail", r.get("answer", ""))
        if got["state"] != P.PARSED:
            return None, f"`{cmd}` on {dev}: {got['why']}"
        return got["facts"]["neighbours"], ""
    return resolver(lines, neighbours)


def start(list_name: str, source: str, dest: str, dest_words: str, actor: str, *,
          nodes: dict, bgp: list, run_reads=None, intents: dict = None) -> dict:
    """Refuse now (``{"refused": why}``, nothing asked), or start the trace as a job:
    ``{"trace": id, "job": id}``. *run_reads* (tests) replaces the reads engine; *intents*
    (tests) the network's committed intent, read in the job for an IPv6 trace."""
    from modules.nsot import capture_job

    why = refusal(source, dest, sources(nodes))
    if why:
        return {"refused": why}
    family = ipaddress.ip_address(dest).version
    dest = str(ipaddress.ip_address(dest))
    owner_of = owners(nodes, bgp, family)
    managed = {n for n, v in nodes.items() if v.get("managed")}
    trace_id = uuid.uuid4().hex
    record = {"id": trace_id, "list": list_name, "actor": actor, "source": source,
              "dest": dest, "dest_words": dest_words or dest, "state": "running",
              "started_at": time.time(), "finished_at": None, "reading": [source],
              "read": [], "runs": [], "branches": [], "delivered": 0, "error": ""}
    from modules import network_store
    try:
        claim, busy = _claim(list_name, source, record)
    except network_store.NetworkDeleted as exc:       # C1092: nothing made, nothing asked
        return {"refused": str(exc)}
    if busy:
        return {"refused": busy}
    _write(list_name, record)
    _prune(list_name)
    command = (COMMAND6 if family == 6 else COMMAND).format(dest=dest)

    def ask(devices, cmd):
        if run_reads is not None:
            return run_reads(devices, cmd)
        from modules.nsot import reads
        try:
            rec = reads.run(list_name, devices, [cmd], actor,
                            purpose=f"Path: {source} to {dest}")
        except reads.Refused as exc:
            return {d: {"ok": False, "why": str(exc)} for d in devices}
        record["runs"].append(rec["id"])
        got = {}
        for d in devices:
            r = rec["results"].get(d) or {}
            a = reads.answer_of(rec, d, cmd) or {}
            got[d] = ({"ok": True, "answer": a.get("answer", "")}
                      if a.get("state") == reads.ANSWERED else
                      {"ok": False, "why": a.get("why") or r.get("why") or r.get("state")
                       or "not read"})
        return got

    def read(devices):
        record["reading"] = list(devices)
        _write(list_name, record)
        _announce()
        got = ask(devices, command)
        record["read"] = record["read"] + list(devices)
        return got

    def work(_job_id):
        try:
            resolve = _resolver(list_name, ask, intents) if family == 6 else None
            got = trace(source, dest, owner_of, read, managed, family=family,
                        resolve=resolve)
            record.update(branches=got["branches"], delivered=got["delivered"],
                          state="done")
        except Exception as exc:                      # noqa: BLE001 (the trace's own failure)
            log.exception("path trace %s failed", trace_id)
            record.update(state="failed", error=f"{type(exc).__name__}: {exc}")
        record.update(finished_at=time.time(), reading=[])
        try:
            _write(list_name, record)
        finally:
            _let_go(claim)                            # the next trace from it may start
        return dict(outcome(record), trace=trace_id)

    from modules import topology_page

    # In progress lists the trace with Topology, opened on it, as its link (C3601), so a
    # trace started and left is never reachable only by its id.
    page = "/v2/topology" + topology_page.qs(
        list_name, topology_page.ask({"a": source, "b": dest, "trace": trace_id}))
    try:
        job = capture_job.start(list_name, f"Path {source} to {dest}", actor, work,
                                kind="path trace", announce_keys=ANNOUNCE_KEYS,
                                announcer=ANNOUNCER, page=page)
    except BaseException:
        _let_go(claim)
        raise
    return {"trace": trace_id, "job": job}


def outcome(record: dict) -> dict:
    """How a finished trace ended, as In progress draws it (`in_flight.page_finished_row`:
    ``state`` and ``words``): the card's badge in words, never green over a branch that does
    not arrive; a branch that leaves the network is no failure (C696)."""
    if record.get("state") != "done":
        return {"state": "failed", "words": "failed: " + (record.get("error")
                                                          or "no reason was recorded")}
    ends = [ENDS.get(b.get("end")) for b in record.get("branches") or []]
    drop = ends.count("drop")
    if drop:
        return {"state": "stopped",
                "words": f"{drop} of {len(ends)} branch{'es' if len(ends) != 1 else ''} "
                         "not delivered"}
    return {"state": "done",
            "words": "leaves the network" if "out" in ends else "delivered"}
