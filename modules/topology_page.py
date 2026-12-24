"""modules/topology_page.py — the Topology page's view, from the topology reader's STORED value
(P.11 step 2; NSOT_TOPOLOGY_BRIEF sections 2 to 7; boards TopoDesktop and TopoPhone on the
mockups canvas, signed off 2026-10-04 in their fourth pass, NSOT_STAGE7_PLAN 15.8 and 15.9).

Nothing here reads a device or Prometheus: the reader (`readers/topology_graph.py`) did, and this
draws what it stored, with its time. A what-if is a search over that stored graph, computed when
a person asks. A path is the trace's record (modules/path_trace.py, Topology board D): the job
read each hop; this draws what it recorded.

**What the boards draw, and so what this computes** (docs/fidelity/topology.md compares them
region by region):

- one physical map, every link labelled with the PORT at each end and the routing protocols'
  neighbourships it carries, each a short state chip with its key fact (OSPF's and OSPFv3's
  area, BGP's peer AS: the operator, 2026-10-10), the protocols toggled over it;
- a link's line says how it compares with intent: as intended (green, solid), not as intended
  (orange, dashed), down or an intended neighbour missing (red, thick), not read (grey, dotted);
  never colour alone;
- each device as its class's icon (our own symbols, static/img/topology/), an L3 switch badged,
  where the network's layout puts it (no bands: C661), Mercury's own host where it attaches,
  measured;
- a hover card per link: each end, the link's state and since, each protocol's neighbours with
  their states against intent; a click selects it (the phone's bottom sheet);
- "Needs attention on the map": every link and weak point that needs review, grouped by line
  style, filterable; the counts lead.

**The map is drawn on the server, as SVG** (the brief's drawing spike: no new library, strict
CSP, so every position is an SVG attribute, never a style). Positions are the network's shared
layout where people moved devices, the rest by the cabling's springs from a fixed seed
(`topology_layout`, `topology_positions`); a refresh moves nothing. Panning and zooming are the
browser's (static/js/nmas_topology.js), over the whole map drawn once.
"""

import logging
import math
import os
from urllib.parse import urlencode

from modules.topology_layout import HALF, layout, node_class

log = logging.getLogger(__name__)

#: The protocols a link's states can show, in the toolbar's order. The board's one "RIP / RIPng"
#: toggle (``ripng``) shows both RIP layers, read from the devices by the RIP reader (C662).
PROTOS = ("ospf", "ospfv3", "bgp", "ripng")
#: The routing layers drawn, in chip order, and the toggle each is shown under.
DRAWN = ("ospf", "ospfv3", "bgp", "rip", "ripng")
TOGGLE_OF = {"rip": "ripng"}
PROTO_WORDS = {"ospf": "OSPF", "ospfv3": "OSPFv3", "bgp": "BGP", "rip": "RIP", "ripng": "RIPng"}
#: The toolbar's words for each toggle, as the board names them.
TOGGLE_WORDS = {"ospf": "OSPF", "ospfv3": "OSPFv3", "bgp": "BGP", "ripng": "RIP / RIPng"}
#: The board's other protocol toggles: drawn off, as the board draws them; nothing reads or
#: models them, so pressing one could change nothing, and each says so instead of pressing.
NOT_READ = ("EIGRP", "IS-IS")
#: The zoom steps; 100 fits the map to its box (the board's "100%").
ZOOMS = (50, 75, 100, 150, 200)
#: Snap to grid's step in map units (board E, C691): a device symbol is 34 across, so
#: neighbouring grid points never put two symbols in contact.
GRID = 40
#: Above this many fleet devices the map is not drawn; the attention list still names every
#: link that needs review (the brief, Q12; the board's large-fleet inset).
COLLAPSE_ABOVE = 150
#: The short state on a chip (the board: "OSPF FULL", "BGP Estab", "BGP Idle").
SHORT = {"full": "FULL", "2-way": "2WAY", "init": "INIT", "attempt": "ATTEMPT",
         "exchange start": "EXSTART", "exchange": "EXCHANGE", "loading": "LOADING",
         "down": "DOWN", "established": "Estab", "idle": "Idle", "connect": "Connect",
         "active": "Active", "open sent": "OpenSent", "open confirm": "OpenConfirm",
         "not reported": "missing", "not measured": "?",
         # RIP's and RIPng's (`topology_graph.RIP_WORDS`): heard by both ends, by one end while
         # the other hears nothing, by one end with the other not read.
         "both ways": "up", "one way": "one-way", "one end read": "up?"}
#: A device's class from its role and what it runs, and the words the legend gives it.
CLASSES = {"router": "router", "switch": "L2 switch", "l3switch": "L3 switch",
           "firewall": "firewall", "server": "server", "accesspoint": "access point",
           "controller": "controller", "external": "external",
           "unknown": "not classified in NetBox",
           # S14 (board F): a switch a controller programs, keyed by its DPID; a host the
           # controller learned.
           "sdn": "a switch a controller programs (OpenFlow)",
           "host": "a host a controller learned"}
LINE_WORDS = {"ok": "as intended", "warn": "not as intended",
              "bad": "down, or a neighbour missing", "unread": "not read"}
GROUP_WORDS = {"bad": "Down, or an intended neighbour missing",
               "warn": "Up, not as intended", "unread": "Not read",
               "weak": "Weak points", "apart": "Apart on purpose",
               # C3010: a managed device no LLDP target scrapes was never measured, so it is
               # listed apart and never counted with the islands.
               "unscraped": "Not scraped"}


def stored() -> dict:
    """The reader's last good value and its state: ``{"state", "value", "value_at", "failed"}``
    with state ``never`` (no read stored), ``unreadable`` or ``ok``."""
    from modules import reader_job

    got = reader_job.read_cached("topology-graph")
    if got.get("state") == "unreadable":
        return {"state": "unreadable", "value": {}, "value_at": "",
                "failed": got.get("why") or "the reader's store could not be read"}
    doc = got.get("doc") or {}
    last = doc.get("last_good") or {}
    attempt = doc.get("last_attempt") or {}
    failed = "" if attempt.get("ok", True) else (attempt.get("error") or "the last read failed")
    if not last:
        return {"state": "never", "value": {}, "value_at": "", "failed": failed}
    return {"state": "ok", "value": last.get("value") or {}, "value_at": last.get("value_at", ""),
            "failed": failed}


# ---------------------------------------------------------------------------- the question

#: Each question's key, its default (left out of a link), and what it is.
ASKS = {"p": None,          # the protocols toggled on, comma-separated; absent: all present
        "ports": "",        # "" (on at the desktop, off at phone width), "on", "off"
        "labels": "auto",   # auto (shown at Fit and closer), on, off
        "z": "100",         # zoom, one of ZOOMS
        "weak": "1",        # weak points tagged on the map
        "snap": "0",        # snap a moved device to the grid (board E, C691): the viewer's, never the layout's
        "sel": "",          # the selected link's id
        "a": "", "b": "",   # Path…'s From (a device) and To (an address)
        "trace": "",        # the path trace's record id (board D)
        # Path…'s Flow tables layer (docs/boards/sdn-trace.html; modules/sdn_trace_page.py):
        # the layer ("" routing, "of" flow tables), From, to, the next hop for an address no
        # controller lists (`hop`, C3031), Protocol and destination port. `via` and `ending`
        # filter its answer's branches.
        "layer": "", "src": "", "dst": "", "hop": "", "proto": "icmp", "dport": "",
        "via": "", "ending": "",
        "out": "",          # a device taken out (what-if)
        "q": "",            # find on the map
        "f": "",            # filter the attention list
        "show": "all",      # the attention list's group: all, bad, warn, unread, weak
        "tab": "att"}       # the phone's tab: att, dev, map


def ask(values) -> dict:
    """The question from a request's values, each normalised to what it may be."""
    s = {}
    for k, default in ASKS.items():
        raw = values.get(k)
        s[k] = default if raw is None else raw.strip()
        if default is not None and not s[k]:
            s[k] = default
    # Absent: every protocol present; present and empty: none (every toggle off).
    s["p"] = None if s["p"] is None else [p for p in s["p"].split(",") if p in PROTOS]
    s["ports"] = s["ports"] if s["ports"] in ("on", "off") else ""
    s["labels"] = s["labels"] if s["labels"] in ("auto", "on", "off") else "auto"
    s["z"] = s["z"] if s["z"].isdigit() and int(s["z"]) in ZOOMS else "100"
    s["weak"] = "0" if s["weak"] == "0" else "1"
    s["snap"] = "1" if s["snap"] == "1" else "0"
    s["show"] = s["show"] if s["show"] in ("all", "bad", "warn", "unread", "weak") else "all"
    s["tab"] = s["tab"] if s["tab"] in ("att", "dev", "map") else "att"
    s["layer"] = "of" if s["layer"] == "of" else ""
    s["proto"] = s["proto"].lower() if s["proto"].lower() in ("icmp", "tcp", "udp") else "icmp"
    for k in ("src", "dst", "hop", "dport", "via", "ending"):
        s[k] = s[k][:128]
    return s


def qs(list_name: str, s: dict, over: dict = None) -> str:
    """The query string for this question with *over* changed; defaults are left out."""
    merged = dict(s, **(over or {}))
    pairs = [("list", list_name)]
    for k, default in ASKS.items():
        v = merged.get(k)
        if k == "p":
            if v is not None:
                pairs.append(("p", ",".join(v)))
            continue
        if v not in (None, "") and str(v) != str(default):
            pairs.append((k, v))
    return "?" + urlencode(pairs)


# ---------------------------------------------------------------------------- names

def label(name: str, nodes: dict = None) -> str:
    """How a node is named on the page: Mercury's own host by the product's name; an OpenFlow
    switch (S14) by the name it reports, else its DPID's short form (``of:…0001``); a
    controller by its connection's name; a host a controller learned by its global IPv4
    address, else its global IPv6, else "host on <switch> port <n>" (C1991,
    `sdn.topology.host_label`), never a link-local address."""
    from modules import brand
    from modules.readers.topology_graph import MANAGER
    from modules.sdn import topology as SDN
    if name == MANAGER:
        return brand.PRODUCT_SHORT
    n = (nodes or {}).get(name) or {}
    if SDN.is_switch(name):
        return (n.get("sdn") or {}).get("label") or SDN.short(name)
    if name.startswith(SDN.CONTROLLER_PREFIX):
        return name[len(SDN.CONTROLLER_PREFIX):]
    if name.startswith(SDN.HOST_PREFIX):
        return (n.get("host") or {}).get("label") or name[len(SDN.HOST_PREFIX):]
    return name


#: How a link's source is named, on hover, in the lists and (Labels on, a network with a
#: controller layer) on the map (S14).
def source_words(l: dict) -> str:
    srcs = l.get("sources") or []
    if l.get("manager"):
        return "measured"
    if not srcs:
        return "LLDP"
    kinds = ["LLDP" if s.startswith("LLDP") else "NetBox" if s.startswith("NetBox")
             else "controller" for s in srcs]
    return " + ".join(dict.fromkeys(kinds))


# ---------------------------------------------------------------------------- links

def link_id(l: dict) -> str:
    return f"{l['a']}:{l.get('port_a') or ''}~{l['b']}:{l.get('port_b') or ''}"


def _state_short(adj: dict) -> str:
    if adj.get("state") == "not_seen":
        return "missing"
    if adj.get("state") == "unknown":
        return "?"
    return SHORT.get(adj.get("words") or "", (adj.get("words") or "?").upper())


def _adj_cls(adj: dict) -> str:
    if adj.get("state") in ("down", "not_seen"):
        return "bad"
    if not adj.get("intended") or adj.get("words") == "one way":
        return "warn"
    if adj.get("state") == "unknown" or adj.get("words") == "one end read":
        return "unread"
    if _short_of_full(adj):
        return "warn"
    return "ok"


def _short_of_full(adj: dict) -> bool:
    """The board's "OSPF 2WAY, intended FULL": an OSPF or OSPFv3 neighbour up and short of FULL,
    except 2WAY between two devices neither of which is the segment's DR or BDR, which is what
    OSPF intends on a multi-access segment (`_twoway_intended`)."""
    if adj.get("_layer") not in ("ospf", "ospfv3") or adj.get("state") != "up":
        return False
    words = adj.get("words") or ""
    return words != "full" and not (words == "2-way" and adj.get("_twoway_ok"))


def _twoway_intended(layers: dict) -> dict:
    """``{layer: {adjacency index}}``: the OSPF and OSPFv3 adjacencies where 2WAY is intended,
    between two DROthers of a multi-access segment (a network with more than two devices).
    The DR and BDR are inferred from the adjacencies themselves: FULL with at least
    min(max(n - 2, 3), n - 1) of the segment's n devices (a DROther is FULL with only the DR and
    BDR), so a DR whose own adjacency breaks is still found by the others."""
    out = {}
    for layer in ("ospf", "ospfv3"):
        adjs = layers.get(layer) or []
        nets = {}
        for i, adj in enumerate(adjs):
            if adj.get("network"):
                nets.setdefault(adj["network"], []).append(i)
        keep = set()
        for idx in nets.values():
            devices = {d for i in idx for d in (adjs[i]["a"], adjs[i]["b"])}
            n = len(devices)
            if n <= 2:
                continue
            full = {d: 0 for d in devices}
            for i in idx:
                if adjs[i].get("words") == "full":
                    full[adjs[i]["a"]] += 1
                    full[adjs[i]["b"]] += 1
            need = min(max(n - 2, 3), n - 1)
            dr_bdr = {d for d, k in full.items() if k >= need}
            keep |= {i for i in idx if not {adjs[i]["a"], adjs[i]["b"]} & dr_bdr}
        out[layer] = keep
    return out


RANK = {"bad": 3, "warn": 2, "unread": 1, "ok": 0}


def _worst(classes) -> str:
    return max(classes, key=lambda c: RANK[c], default="ok")


def _fact(layer: str, adjs: list) -> str:
    """The key fact a protocol's chip carries: OSPF's and OSPFv3's area, BGP's peer AS, RIP's
    and RIPng's subnet."""
    if layer in ("rip", "ripng"):
        return f"on {', '.join(sorted({a.get('network') for a in adjs if a.get('network')}))}"
    if layer in ("ospf", "ospfv3"):
        areas = sorted({a.get("area") for a in adjs if a.get("area")})
        return f"area {', '.join(areas)}" if areas else "area not in intent"
    peers = sorted({asn for a in adjs for dev, asn in (a.get("asn") or {}).items()
                    if dev not in (a.get("_mine") or ())})
    return f"AS {', '.join(peers)}" if peers else "AS not in intent"


def _bgp_kind(adj: dict) -> str:
    asn = set((adj.get("asn") or {}).values())
    return "eBGP" if len(asn) > 1 else "iBGP" if len(asn) == 1 else "BGP"


def _neighbour_words(adj: dict, from_dev: str) -> str:
    other = adj["b"] if adj["a"] == from_dev else adj["a"]
    words = f"{label(other)} {_state_short(adj)}"
    if adj.get("state") == "not_seen":
        words += " (intended, not reported)"
    elif adj.get("state") == "unknown":
        words += " (not measured)"
    elif not adj.get("intended"):
        words += " (not in committed intent)"
    if adj.get("address"):
        words += f" at {adj['address']}"
    return words


def _intended_words(adj: dict, layer: str) -> str:
    """What the board writes beside a state: "intended FULL", "intended Established"."""
    c = _adj_cls(adj)
    if c == "bad":
        return f"intended {'Established' if layer == 'bgp' else 'up'}"
    if c == "warn":
        if adj.get("words") == "one way" and adj.get("intended"):
            return "heard one way only, intended both"
        return "intended FULL" if _short_of_full(adj) else "not in committed intent"
    if c == "unread":
        return "heard by one end, the other not read" if adj.get("words") == "one end read" \
            else "not measured"
    return "as intended"


def _since_text(iso: str, seen: bool = True) -> str:
    """The board's "since 21:02": the instant itself, which the screen draws in its viewer's
    zone, with the date when it is not today's there (routes/v2.py `times`, C3290); "at least
    since" when the state was already so at the reader's first read."""
    if not iso or len(iso) < 16:
        return ""
    return f"{'since' if seen else 'at least since'} {iso}"


def _states(adjs: list) -> str:
    """A chip's state: the one state its adjacencies share ("Estab" for BGP's IPv4 and IPv6
    sessions to one peer), or each different one, the worst first."""
    seen = []
    for x in sorted(adjs, key=lambda x: -RANK[_adj_cls(x)]):
        s = _state_short(x)
        if s not in seen:
            seen.append(s)
    return " / ".join(seen)


def _link(l: dict, layers: dict, on: list, nodes: dict, twoway: dict = None) -> dict:
    """One physical link as drawn: its class, chips, hover rows and attention words.

    A chip names the neighbourship between the link's TWO ENDS, in the board's two words
    ("OSPF FULL", "BGP Estab"), one per protocol. An adjacency that only passes over the link
    (two other devices on a switched segment) gets no chip unless it is not as intended, and
    then its own, naming both devices; the hover card lists them all."""
    a, b = l["a"], l["b"]
    pa, pb = l.get("port_a") or "?", l.get("port_b") or "?"
    twoway = twoway or {}
    by_layer = {}
    for ref in l.get("adj") or []:
        if TOGGLE_OF.get(ref["layer"], ref["layer"]) not in on:
            continue
        adj = dict((layers.get(ref["layer"]) or [])[ref["i"]])
        adj["_at"] = ref["at"]
        adj["_mine"] = ref["at"]
        adj["_layer"] = ref["layer"]
        adj["_twoway_ok"] = ref["i"] in (twoway.get(ref["layer"]) or ())
        by_layer.setdefault(ref["layer"], []).append(adj)
    chips, rows, whats, classes = [], [], [], []
    if l.get("state") == "down":
        chips.append({"text": "down", "cls": "bad"})
        classes.append("bad")
        whats.append(("bad", f"link down at {', '.join(label(d) for d in l.get('down_at') or [])}",
                      l.get("since"), l.get("since_seen")))
    elif l.get("kind") == "cabled":
        # NetBox's cable, which nothing measures (2026-12-01, Lab 9: a device no scrape or
        # controller reads is drawn where it is cabled): never drawn as up.
        classes.append("unread")
        whats.append(("unread", "cabled in NetBox"
                      + (f" (cable {l['cable']})" if l.get("cable") else "")
                      + "; not measured: no LLDP scrape or controller reports it", "", False))
    elif l.get("state") == "unknown" and l.get("kind") == "controller":
        # S14: a link only its controller reports, the controller not read now: kept as last
        # read, never drawn as up.
        classes.append("unread")
        whats.append(("unread", f"{', '.join(l.get('sources') or [])} could not be read now; "
                                f"as last read {l.get('read_at') or 'never'}", "", False))
    elif l.get("state") == "unknown":
        classes.append("unread")
        whats.append(("unread", "the link's state is not read (no ifOperStatus for its ports)",
                      "", False))
    if l.get("kind") == "one_silent":
        # The operator's rule (2026-10-11, C671): drawn healthy only when a second witness
        # confirms the link; the silent LLDP end is said with what was measured, never
        # explained by platform.
        silent = b if l.get("reported_by") == [a] else a
        heard, hears = (pb, pa) if silent == b else (pa, pb)
        measured = (f"LLDP: {label(l['reported_by'][0])} {hears} reports {label(silent)}; "
                    f"{label(silent)} {heard} reports no neighbour, polled")
        seen = [PROTO_WORDS[w] for w in DRAWN if w in (l.get("witness") or ())]
        none_seen = "no second witness (no routing adjacency on it heard from both ends)"
        rows.append({"dt": "LLDP", "cls": "ok" if seen else "warn", "chip": "one end",
                     "lines": [measured, f"confirmed by {', '.join(seen)} heard both ways"
                               if seen else none_seen]})
        if not seen:
            classes.append("warn")
            whats.append(("warn", f"{measured}; {none_seen}", l.get("since"),
                          l.get("since_seen")))
    for layer in [p for p in DRAWN if p in by_layer]:
        adjs = by_layer[layer]
        word = PROTO_WORDS[layer]
        kind = _bgp_kind(adjs[0]) if layer == "bgp" else word
        ends = [x for x in adjs if {x["a"], x["b"]} == {a, b}]
        over = [x for x in adjs if {x["a"], x["b"]} != {a, b}]
        cls = _worst(_adj_cls(x) for x in adjs)
        classes.append(cls)
        if ends:
            chips.append({"text": f"{word} {_states(ends)}",
                          "cls": _worst(_adj_cls(x) for x in ends)})
        for x in over:
            if _adj_cls(x) != "ok":
                chips.append({"text": f"{word} {label(x['a'])}–{label(x['b'])} "
                                      f"{_state_short(x)}", "cls": _adj_cls(x)})
        lines = []
        if layer in ("rip", "ripng"):
            # The subnet on its own line: an IPv6 subnet does not fit the card's first column.
            lines.append(_fact(layer, adjs))
        if ends:
            worst = max(ends, key=lambda x: RANK[_adj_cls(x)])
            line = _intended_words(worst, layer)
            if worst.get("since") and _adj_cls(worst) != "ok":
                line += f"; {_since_text(worst['since'], worst.get('since_seen'))}"
            lines.append(line)
        if over:
            lines.append("passing over this link: " + ", ".join(
                f"{label(x['a'])}–{label(x['b'])} {_state_short(x)}"
                + ("" if _adj_cls(x) == "ok" else f" ({_intended_words(x, layer)})")
                for x in sorted(over, key=lambda x: (-RANK[_adj_cls(x)], x["a"], x["b"]))))
        rows.append({"dt": kind if layer in ("rip", "ripng") else f"{kind} {_fact(layer, adjs)}",
                     "cls": cls,
                     "chip": _states(ends) if ends else "passing over",
                     "lines": lines})
        for x in adjs:
            c = _adj_cls(x)
            if c == "ok":
                continue
            whats.append((c, f"{kind} {_fact(layer, [x])} {label(x['a'])} to {label(x['b'])}: "
                             f"{_state_short(x)}, {_intended_words(x, layer)}", x.get("since"),
                          x.get("since_seen")))
    none = [TOGGLE_WORDS[p] for p in on if not any(TOGGLE_OF.get(w, w) == p for w in by_layer)]
    cls = _worst(classes)
    if l.get("manager"):
        how = f"measured: {label(b)} {l.get('via')}'s subnet holds this host's address"
        if l.get("vlan") and l.get("port_b"):
            how += f"; {label(b)} {pb} is the one port carrying VLAN {l['vlan']} with no " \
                   "device beyond it"
    elif l.get("kind") == "both":
        how = "both ends report it"
    elif l.get("kind") == "far_not_polled":
        near = l["reported_by"][0]
        far = b if near == a else a
        how = (f"as {label(near)} sees it; {label(far)} is "
               f"{'outside management' if (nodes.get(far) or {}).get('outside') else 'not polled'}")
    elif l.get("kind") == "one_silent":
        how = f"only {label(l['reported_by'][0])}'s LLDP reports it"
    elif l.get("kind") == "controller":
        how = (f"reported by {', '.join(l.get('sources') or [])}"
               + (", both directions" if l.get("directions", 0) > 1 else ", one direction"))
    elif l.get("kind") == "hybrid":
        how = f"one link, two sources: {' and '.join(l.get('sources') or [])}"
    elif l.get("kind") == "cabled":
        how = "cabled in NetBox, not measured"
    else:
        how = ""
    if l.get("sources"):
        # S14: each source named, with what it saw.
        lines = []
        for src in l["sources"]:
            if src.startswith("LLDP"):
                lines.append(f"{src}: its neighbour's chassis id {l.get('chassis', '')}"
                             + ("" if l.get("lldp_port_id_read", True) else
                                "; its port id could not be read as a port number"))
            else:
                ends = l.get("ends_detail") or {}
                named = [f"{label(k, nodes)} {d.get('name')}" for k, d in sorted(ends.items())
                         if d.get("name")]
                lines.append(f"{src}" + (f": {', '.join(named)}" if named else "")
                             + (f"; read {l['read_at']}" if l.get("read_at") else ""))
        rows.insert(0, {"dt": "Source", "cls": "", "chip": source_words(l), "lines": lines})
    speed = f", {l['speed']} Mb/s" if l.get("speed") else ""
    readers = [d for d in (a, b) if (nodes.get(d) or {}).get("managed")]
    la, lb = label(a, nodes), label(b, nodes)
    return {"id": link_id(l), "a": a, "b": b, "port_a": pa, "port_b": pb,
            "la": la, "lb": lb, "title": f"{la} {pa} ↔ {lb} {pb}",
            "source": source_words(l), "sources": list(l.get("sources") or []),
            "cls": cls, "chips": chips, "state": l.get("state", "unknown"),
            "how": how + speed, "since": l.get("since", ""), "since_seen": l.get("since_seen"),
            "rows": rows, "none": none, "readers": readers,
            "whats": sorted(whats, key=lambda w: -RANK[w[0]]),
            "manager": bool(l.get("manager")), "kind": l.get("kind", "")}


def host_lines(h: dict) -> list:
    """A controller's host in words (C1991): its MAC, then every address it holds, IPv4 beside
    IPv6, a link-local one marked; where else the same MAC is listed, said, never merged."""
    from modules.sdn import topology as SDN
    lines = [f"MAC {h.get('mac', '')}"]
    if h.get("netbox"):
        # C3010: named as NetBox names it, saying how the match was made.
        lines.append(f"NetBox: {h['netbox']}")
    for family, word in (("ipv4", "IPv4"), ("ipv6", "IPv6")):
        for a in h.get(family) or []:
            lines.append(f"{word} {a}" + ("" if SDN.is_global(a) else " (link-local)"))
    for w in h.get("elsewhere") or []:
        lines.append(f"the same MAC is also listed on {w}")
    return lines


def controller_words(c: dict) -> str:
    """A controller connection's state and switch count, the map's line under its node
    (C2026): "connected, 2 switches"; "couldn't read: <why>; 2 switches as last read"."""
    n = c.get("switches", 0)
    count = f"{n} switch{'es' if n != 1 else ''}"
    if c.get("state") == "read":
        return f"connected, {count}"
    return f"couldn't read: {c.get('why', '')}; {count} as last read"


def _overlay_link(l: dict, nodes: dict) -> dict:
    """A controller's control link to a switch, or a host it learned on a switch port (S14):
    drawn dotted beside the fabric, its source on hover; never a link to review (no attention,
    no weak point: it forwards nothing)."""
    a, b = l["a"], l["b"]
    la, lb = label(a, nodes), label(b, nodes)
    pa, pb = l.get("port_a") or "", l.get("port_b") or ""
    src = ", ".join(l.get("sources") or [])
    if l.get("kind") == "host":
        h = (nodes.get(b) or {}).get("host") or {}
        lines = host_lines(h)
        how = f"a host {src} learned on {la} {pa}" + (f" ({h['port_name']})"
                                                      if h.get("port_name") else "")
        dt = "Host"
    elif l.get("kind") == "northbound":
        c = (nodes.get(b) or {}).get("controller") or {}
        where = f" at {l['northbound']}" if l.get("northbound") else ""
        lines = [f"{la} reads {lb} over its northbound API{where}",
                 controller_words(c)]
        how = f"{la} reads {lb} (northbound)"
        dt = "Northbound"
    else:
        lines = [f"{lb} is programmed by {la}; Mercury changes its flows only through it"]
        how = f"{la} manages {lb} (OpenFlow)"
        dt = "Control"
    title = f"{la} {pa} ↔ {lb} {pb}".replace("  ", " ").strip()
    return {"id": link_id(l), "a": a, "b": b, "port_a": pa, "port_b": pb, "la": la, "lb": lb,
            "title": title, "source": "controller", "sources": list(l.get("sources") or []),
            "cls": "ok", "chips": ([{"text": "northbound REST", "cls": "src"}]
                                   if l.get("kind") == "northbound" else []),
            "state": l.get("state", "unknown"), "how": how,
            "since": "", "since_seen": False,
            "rows": [{"dt": dt, "cls": "", "chip": "controller", "lines": lines}],
            "none": [], "readers": [], "whats": [], "manager": False,
            "kind": l.get("kind", ""), "overlay": True}


def _routing_only(layers: dict, on: list, nodes: dict, twoway: dict = None) -> list:
    """Neighbourships no physical link carries (a peering between loopbacks, an adjacency over
    a link LLDP does not see): drawn straight between the two devices, labelled the same."""
    out = []
    twoway = twoway or {}
    for layer in DRAWN:
        if TOGGLE_OF.get(layer, layer) not in on:
            continue
        for i, adj in enumerate(layers.get(layer) or []):
            if adj.get("on_link", True) or adj["a"] not in nodes or adj["b"] not in nodes:
                continue
            word = _bgp_kind(adj) if layer == "bgp" else PROTO_WORDS[layer]
            x = dict(adj, _mine=tuple((adj.get("ports") or {}).keys()), _layer=layer,
                     _twoway_ok=i in (twoway.get(layer) or ()))
            cls = _adj_cls(x)
            out.append({"id": f"{layer}:{adj['a']}~{adj['b']}:{adj.get('network', '')}",
                        "a": adj["a"], "b": adj["b"], "port_a": "", "port_b": "",
                        "la": label(adj["a"]), "lb": label(adj["b"]),
                        "title": f"{label(adj['a'])} ↔ {label(adj['b'])}, {word}",
                        "cls": cls, "routing_only": True,
                        "chips": [{"text": f"{PROTO_WORDS[layer]} {_state_short(x)}",
                                   "cls": cls}],
                        "state": "", "how": "no physical link carries it (between loopbacks, "
                                            "or over a link LLDP does not see)",
                        "since": adj.get("since", ""), "since_seen": adj.get("since_seen"),
                        "rows": [{"dt": f"{word} {_fact(layer, [x])}", "cls": cls,
                                  "chip": _state_short(x),
                                  "lines": [f"{label(adj['a'])} to "
                                            f"{_neighbour_words(x, adj['a'])}"]}],
                        "none": [], "readers": [d for d in (adj["a"], adj["b"])
                                                if (nodes.get(d) or {}).get("managed")],
                        "whats": [] if cls == "ok" else [(cls, f"{word} {label(adj['a'])} to "
                                                               f"{label(adj['b'])}: "
                                                               f"{_state_short(x)}",
                                                          adj.get("since"),
                                                          adj.get("since_seen"))],
                        "manager": False, "kind": "routing"})
    return out


# ---------------------------------------------------------------------------- weak points

def _accept(entry: dict, accepted: dict) -> dict:
    """C1487: a SPOF or only link a person accepted by design, with why, is drawn "Accepted"
    and untagged, while what it cuts off is what it cut off when accepted; changed, it warns
    again, saying it was accepted for another cut."""
    decl = (accepted or {}).get(entry["key"])
    if not decl:
        return entry
    if sorted(decl.get("holds") or []) == entry["holds"]:
        return dict(entry, kind="accepted", was=entry["kind"], expected=decl)
    return dict(entry, changed=decl)


def _weak(an: dict, phys: list, accepted: dict = None) -> list:
    """Single points of failure, bridges and islands to look at, each in words a person acts on
    (the board's hover: "the only path between the NMAS and the network"). A device that is
    Mercury's only way into part of the network and one whose loss splits the devices are one
    entry, saying both. *accepted*: the network's declarations (`topology_expected`), a weak
    point accepted by design drawn as such (C1487)."""
    from modules import topology_expected as TE
    from modules.readers.topology_graph import MANAGER

    out = []
    m = label(MANAGER)
    ways = {o["device"]: o for o in an.get("only_way_in") or []}
    splits = {s["device"]: s["cuts_off"] for s in an.get("spof") or []}
    for d in sorted(set(ways) | set(splits)):
        parts = []
        if d in ways:
            o = ways[d]
            port = f" {o['port']}" if o.get("port") else ""
            vlan = f", VLAN {o['vlan']}" if o.get("vlan") else ""
            parts.append(f"the only path between {m} and {', '.join(o['reaches'])} ({m} reaches "
                         f"them only through {d}{port}{vlan}). If {d} or that port fails, {m} "
                         f"loses {len(o['reaches'])} device{'s' if len(o['reaches']) != 1 else ''}")
        if d in splits:
            rest = [label(x) for x in splits[d]]
            parts.append(f"if {d} fails, {', '.join(rest)} lose{'s' if len(rest) == 1 else ''} "
                         "the rest")
        holds = sorted(set(splits.get(d) or []) | set((ways.get(d) or {}).get("reaches") or []))
        out.append(_accept({"kind": "spof", "device": d, "title": d,
                            "key": TE.key_for("spof", d), "holds": holds,
                            "words": "Single point of failure: " + "; and ".join(parts) + "."},
                           accepted))
    for b in an.get("bridges") or []:
        cut = [label(x) for x in b["cuts_off"]]
        out.append(_accept({"kind": "bridge", "device": "", "a": b["a"], "b": b["b"],
                            "title": f"{label(b['a'])} ↔ {label(b['b'])}",
                            "key": TE.key_for("bridge", a=b["a"], b=b["b"]),
                            "holds": sorted(b["cuts_off"]),
                            "words": f"The only link between them: if it fails, "
                                     f"{', '.join(cut)} lose{'s' if len(cut) == 1 else ''} the "
                                     "rest."}, accepted))
    for i in an.get("islands") or []:
        for d in i:
            st = (an.get("island_state") or {}).get(d) or {}
            out.append({"kind": "apart" if st.get("expected") else "island", "device": d,
                        "title": d, "why": (an.get("island_why") or {}).get(d, ""),
                        "expected": st.get("expected"), "since": st.get("since", ""),
                        "became": st.get("became", False)})
    # C3010: never measured is not cut off. Listed apart, tagged "not scraped", never counted
    # with the islands or the weak points.
    for d in an.get("not_scraped") or []:
        out.append({"kind": "unscraped", "device": d, "title": d, "why": NOT_SCRAPED_WHY})
    return out


#: Why a device is "not scraped", in the words its tag and its list entry carry.
NOT_SCRAPED_WHY = ("no LLDP target of Prometheus scrapes it and no neighbour or controller "
                   "names it, so whether it is connected was not measured: it is not an island")


#: What a switch does with no controller, said wherever one would lose its own (C2027): the
#: mode is the switch's setting, and no controller's read reports it.
FAIL_MODE_WORDS = ("each then follows its own fail mode, which is not read here: secure keeps the "
                   "flows it holds and asks about nothing new, standalone forwards as an ordinary "
                   "switch")


def _on_this_host(northbound: str) -> bool:
    """Whether a controller's northbound address is this host's own (loopback, either family),
    so losing Mercury's host loses the controller with it."""
    import ipaddress

    addr = str(northbound or "").rsplit(":", 1)[0] if not str(northbound).endswith("]") \
        else str(northbound)
    addr = addr.strip("[]")
    if addr.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(addr).is_loopback
    except ValueError:
        return False


def control(nodes: dict, phys: list, gone=()) -> list:
    """Each controller of the network and the switches it alone controls (C2027):
    ``[{"key", "name", "here", "switches", "only"}]``, *here* when it runs on Mercury's own
    host, *only* the switches no other controller left after *gone* (keys) lists. It forwards
    nothing, so it is never in the fabric's own analysis (`topology_graph.analyse`)."""
    from modules.sdn import topology as SDN

    by = {k: set() for k in nodes if k.startswith(SDN.CONTROLLER_PREFIX)}
    for l in phys:
        if l.get("kind") == "control" and l["a"] in by:
            by[l["a"]].add(l["b"])
    out = []
    for key in sorted(by):
        others = set().union(*[v for k, v in by.items() if k != key and k not in gone])
        out.append({"key": key, "name": label(key),
                    "here": _on_this_host((nodes[key].get("controller") or {}).get("northbound")),
                    "switches": sorted(by[key]), "only": sorted(by[key] - others)})
    return out


def _control_points(nodes: dict, phys: list) -> list:
    """The weak points of control: each controller that is the only one of some switches. An
    entry as `_weak`'s, so it is tagged, filtered and accepted by design as any other."""
    from modules import topology_expected as TE
    from modules.readers.topology_graph import MANAGER

    out, m = [], label(MANAGER)
    for c in control(nodes, phys):
        if not c["only"]:
            continue
        holds = sorted(label(k, nodes) for k in c["only"])
        n = len(holds)
        out.append({"kind": "spof", "device": c["key"], "title": c["name"],
                    "key": TE.key_for("spof", c["key"]), "holds": holds,
                    "words": (f"Single point of failure: the only controller of "
                              f"{', '.join(holds)}. If it fails, {m} can neither read nor change "
                              f"{'their' if n != 1 else 'its'} flows; {FAIL_MODE_WORDS}."
                              + (f" It runs on {m}'s own host, so losing that host loses both."
                                 if c["here"] else ""))})
    return out


def _without_control(nodes: dict, phys: list, out: str) -> dict:
    """`what_if` for a controller, or for Mercury's own host and the controllers on it: the
    fabric keeps every path, and some switches lose their controller."""
    from modules.readers.topology_graph import MANAGER

    every = control(nodes, phys)
    gone = [c for c in every if c["here"]] if out == MANAGER else \
        [c for c in every if c["key"] == out]
    keys = {c["key"] for c in gone}
    left = set().union(*[c["switches"] for c in every if c["key"] not in keys])
    had = set().union(*[c["switches"] for c in gone])
    return {"ok": True, "device": out, "lost": sorted(had - left), "control": {
        "manager": out == MANAGER, "with_it": [c["name"] for c in gone] if out == MANAGER else [],
        "lose": sorted(label(k, nodes) for k in had - left),
        "keep": sorted(label(k, nodes) for k in had & left)}}


def what_if(phys: list, nodes: dict, out: str) -> dict:
    """Take *out* away from the physical graph (its up links): who loses the rest. With
    Mercury's host drawn, "the rest" is what Mercury reaches: every part joined to a device it
    attaches to (the host forwards nothing between them); without it, the largest part. A
    device already apart is not counted as lost. A controller, or Mercury's own host, is not
    in the fabric: what it takes with it is control (`_without_control`)."""
    import networkx as nx

    from modules.readers.topology_graph import MANAGER

    if out not in nodes:
        return {"ok": False, "why": f"{label(out)} is not on this map"}
    if out == MANAGER or nodes[out].get("controller"):
        return _without_control(nodes, phys, out)
    attached = {l["b"] for l in phys if l.get("manager") and l.get("state") in ("up", "unknown")}

    def reached(skip):
        g = nx.MultiGraph()
        g.add_nodes_from(n for n, v in nodes.items()
                         if not v.get("external") and n not in (skip, MANAGER))
        for l in phys:
            if not l.get("manager") and l.get("state") in ("up", "unknown") and \
                    skip not in (l["a"], l["b"]):
                g.add_edge(l["a"], l["b"])
        comps = sorted((set(c) for c in nx.connected_components(g)),
                       key=lambda c: (-len(c), sorted(c)))
        if attached:
            return set().union(*[c for c in comps if c & (attached - {skip})])
        return comps[0] if comps else set()

    def managed(n):
        return n != out and (nodes.get(n) or {}).get("managed")
    before, after = reached(None), reached(out)
    lost = sorted(n for n in before - after if managed(n))
    # Mercury reaches no managed device at all without it.
    cut_mgr = bool(attached) and not any(managed(n) for n in after)
    return {"ok": True, "device": out, "lost": lost, "manager_lost": cut_mgr,
            "with_manager": bool(attached)}


# ---------------------------------------------------------------------------- the view

def _errors_of(value, list_name) -> list:
    """The read's errors this network's page draws (C4419): its own, and those of the read as
    a whole (RIP, Prometheus), never another network's. A value stored before the reader kept
    each network's apart (no ``network_errors``) is drawn whole, as it always was."""
    from modules.nsot import listref

    errors = list(value.get("errors") or [])
    by = value.get("network_errors")
    if not isinstance(by, dict):
        return errors
    anyone = {e for es in by.values() for e in es or ()}
    return list(listref.keyed(by, list_name) or []) + [e for e in errors if e not in anyone]


def view(list_name: str, values) -> dict:
    """Everything the page draws for one network and question. The network is named as a
    person sees it, whichever spelling asked; a name no network answers to raises
    `listref.UnknownList` in `display_name` (C1903); the view draws that as its own state,
    ``no_network``, in Settings' words for the same case, and for a deleted network when and
    where its data is (`network_admin.deletion`; C4457: the page answered 500)."""
    from modules.nsot import listref
    from modules.readers.topology_graph import MANAGER, network_of

    gone = None
    try:
        list_name = listref.display_name(list_name)
    except listref.UnknownList:
        from modules import network_admin

        list_name = str(list_name or "").strip()
        gone = network_admin.deletion(list_name)
    s = ask(values)
    st = stored()
    out = {"list": list_name, "s": s, "qs": lambda over=None: qs(list_name, s, over),
           "state": st["state"], "value_at": st["value_at"], "failed": st["failed"],
           "proto_words": PROTO_WORDS, "toggle_words": TOGGLE_WORDS, "not_read": NOT_READ,
           "zooms": ZOOMS, "grid": GRID, "since_text": _since_text,
           "line_words": LINE_WORDS, "group_words": GROUP_WORDS, "classes": CLASSES,
           "manager": MANAGER, "label": label, "fail_mode": FAIL_MODE_WORDS, "symbols": symbols(), "icon_of": {}}
    if gone is not None:
        out.update(state="no_network", gone=gone)
        return out
    if st["state"] != "ok":
        return out
    value = st["value"]
    net = network_of(value, list_name)
    if not value.get("configured"):
        # C1928: with no Prometheus a network that has a controller connection still draws
        # its controller's layer (and its Path… on the flow tables), saying in place that the
        # routed map is not drawn; a network with none says what it always said.
        if net is None or not net.get("sdn"):
            out["state"] = "not_configured"
            return out
        out["no_prometheus"] = True
        # Configured and not answering: said as that, never as not configured.
        out["prometheus_unread"] = value.get("prometheus_unread") or ""
    if net is None:
        out["state"] = "not_read"
        return out
    nodes, layers = net["nodes"], net["layers"]
    an = (net.get("analysis") or {}).get("physical") or {}
    phys = layers.get("physical") or []
    present = [p for p in PROTOS if any(layers.get(w) for w in DRAWN if TOGGLE_OF.get(w, w) == p)]
    on = present if s["p"] is None else [p for p in s["p"] if p in present]
    twoway = _twoway_intended(layers)
    links = [_overlay_link(l, nodes) if l.get("overlay") else _link(l, layers, on, nodes, twoway)
             for l in phys] + _routing_only(layers, on, nodes, twoway)
    # S14: a network with a controller layer says each source in a strip above the map, and
    # labels every link by its source (Labels on).
    out["sdn"] = net.get("sdn")
    out["coverage"] = (_coverage(list_name, net, st["value_at"],
                                 scraped=not out.get("no_prometheus"),
                                 value_unread=out.get("prometheus_unread") or "")
                       if net.get("sdn") else [])
    if net.get("sdn"):
        for l in links:
            if not l.get("overlay") and not l.get("routing_only"):
                l["chips"] = list(l["chips"]) + [{"text": l["source"], "cls": "src"}]
    from modules import topology_expected
    declared = topology_expected.read(list_name)
    accepted = declared.get("islands") or {}
    weak = _weak(an, phys, accepted) + [_accept(e, accepted) for e in _control_points(nodes, phys)]
    from modules import topology_positions
    arranged = topology_positions.read(list_name)
    # SAID ONCE (C3033's comparison): Prometheus's failure is the reader's error too, and
    # the routed-map notice already names it, so it is not drawn again beneath it.
    errors = [e for e in _errors_of(value, list_name) if e != out.get("prometheus_unread")]
    out.update(state="ok", errors=errors, present=present, on=on,
               layout=net.get("layout"), arranged=arranged,
               nodes=nodes,
               icon_of={name: _ICON[node_class(name, n)] for name, n in nodes.items()})
    fleet = sorted(n for n, v in nodes.items() if v.get("managed"))
    out["collapsed"] = len(fleet) > COLLAPSE_ABOVE
    out["summary"] = {"devices": len(fleet),
                      "links": sum(1 for l in phys if not l.get("overlay")),
                      "outside": sum(1 for v in nodes.values() if v.get("outside")),
                      "ok": sum(1 for l in links if l["cls"] == "ok" and not l.get("overlay"))}
    if net.get("sdn"):
        out["summary"]["switches"] = sum(1 for k, v in nodes.items()
                                         if v.get("sdn") and not v.get("outside"))
        # C1991: hosts, one per MAC on its switch port, never addresses (drawn or not).
        out["summary"]["hosts"] = (net.get("sdn") or {}).get("hosts", 0)
    out["attention"] = _attention(links, weak, s)
    out["weak"] = weak
    out["critical"] = an.get("critical") or []
    out["list_groups"] = _list_groups(nodes, phys)
    out["fleet"] = fleet
    # C2027: what else can be taken out: each controller, and Mercury's own host with those on it.
    ctls = control(nodes, phys)
    out["fleet_control"] = [{"value": c["key"], "label": c["name"]} for c in ctls] + (
        [{"value": MANAGER, "label": f"{label(MANAGER)}'s own host"}] if ctls else [])
    from modules import path_trace
    out["path_from"] = path_trace.sources(nodes)
    out["path_to"] = path_trace.destinations(nodes, layers.get("bgp") or [])
    # Path…'s Flow tables layer (docs/boards/sdn-trace.html, D1): on a network with a
    # controller layer; the Layer switch only where routing devices are traced too. The SDN
    # reader's stored value is read once, only when that layer is the one asked.
    of_layer = bool(net.get("sdn"))
    out["layer_switch"] = of_layer and bool(out["path_from"])
    out["layer"] = "of" if of_layer and (s["layer"] == "of" or not out["path_from"]) else ""
    if out["layer"] == "of":
        from modules import sdn_trace_page
        out["flow"] = sdn_trace_page.view(list_name, s)
        # C3010: a switch drawn as its managed device's one node is lit by that node: the
        # trace names it by its DPID's key (`sdn.topology.switch_key`).
        alias = {v["sdn"]["key"]: k for k, v in nodes.items() if (v.get("sdn") or {}).get("key")}
        lit = out["flow"].get("lit")
        if alias and lit:
            out["flow"]["lit"] = {
                "nodes": {alias.get(k, k): v for k, v in (lit.get("nodes") or {}).items()},
                "edges": {"|".join(sorted(alias.get(e, e) for e in k.split("|"))): v
                          for k, v in (lit.get("edges") or {}).items()}}
    if s["trace"]:
        out["trace"] = trace_view(list_name, s["trace"], phys, nodes)
    if s["out"]:
        out["what_if"] = what_if(phys, nodes, s["out"])
    out["matches"] = _search(nodes, phys, s["q"]) if s["q"] else []
    out["selected"] = next((l for l in links if l["id"] == s["sel"]), None)
    out["no_login"] = _no_login(list_name, errors)
    if not out["collapsed"]:
        out["svg"] = _svg(nodes, phys, links, weak, s, out, layers.get("bgp") or [])
    return out


def _no_login(list_name: str, errors: list) -> dict:
    """C2624: each device the network's inventory holds in its "no login" state (listed by
    NetBox, no credential covers it; C2607), with the inventory's own words, ``{name:
    words}``: the map tags it as the Devices page does, never as a device Mercury reads. The
    inventory is the same held read the Devices page makes (`device_list.listing`); one that
    cannot be read is said among the page's errors, never drawn as every device having a
    login."""
    from modules.device import load_saved_devices
    from modules.nsot import listref

    try:
        rows = load_saved_devices(listref.resolve(list_name).csv_path)
    except Exception as exc:                      # noqa: BLE001
        errors.append(f"which devices have no login is unknown: the inventory could not be "
                      f"read: {exc}")
        return {}
    return {d["hostname"]: d["_login"] for d in rows
            if d.get("hostname") and d.get("_login")}


#: What `view` computes for its own drawing (the map's SVG, the path's lit links) and the
#: template never reads: handed to `_svg` and `trace_view`, never to the template (CLAUDE.md,
#: "Every carried field is drawn"; tests/test_v2_context_is_drawn.py). Found when the context
#: walk first reached a drawn Topology (the SDN trace's provider, 2026-11-09).
_PYTHON_ONLY_TOP = ("nodes", "layout", "critical", "no_login")
_PYTHON_ONLY_LINK = ("chips", "sources", "whats")


def drawn(v: dict) -> dict:
    """*v* (`view`'s) as the template takes it: a copy without what only Python drew from."""
    out = {k: val for k, val in v.items() if k not in _PYTHON_ONLY_TOP}

    def link(l):
        return {k: val for k, val in l.items() if k not in _PYTHON_ONLY_LINK}

    if isinstance(out.get("arranged"), dict):
        out["arranged"] = {k: val for k, val in out["arranged"].items() if k != "positions"}
    if isinstance(out.get("sdn"), dict):
        out["sdn"] = {k: val for k, val in out["sdn"].items()
                      if k not in ("controllers", "orphans", "netbox")}
    if isinstance(out.get("svg"), dict):
        out["svg"] = dict(out["svg"], links=[link(l) for l in out["svg"].get("links") or []])
    att = out.get("attention")
    if isinstance(att, dict) and isinstance(att.get("groups"), dict):
        out["attention"] = dict(att, groups={
            g: [{k: val for k, val in e.items() if k != "link"} if isinstance(e, dict) else e
                for e in entries] if isinstance(entries, list) else entries
            for g, entries in att["groups"].items()})
    if isinstance(out.get("flow"), dict):
        out["flow"] = {k: val for k, val in out["flow"].items() if k != "lit"}
    return out


def _coverage(list_name: str, net: dict, value_at: str, now: float = None,
              scraped: bool = True, value_unread: str = "") -> list:
    """The strip above the map in a network with a controller layer (board F): one chip per
    source, ``[{"text", "cls"}]``: LLDP (the Topology reader's read; "not read" when
    Prometheus is not configured, *scraped* False), each controller (read, or couldn't read
    with why, its switches as last read with their age), NetBox's names for the controller's
    switches and hosts (the committed NSOT export's, absent or unreadable said apart; C3010),
    and the endpoint layer's hosts from a controller."""
    from modules import endpoints as E
    from modules.sdn import topology as SDN

    sdn = net.get("sdn") or {}
    unread = (value_unread or "") if not scraped else ""
    chips = [{"text": f"LLDP · the Topology reader, read {value_at}", "cls": ""} if scraped
             else {"text": ("LLDP: not read (Prometheus could not be read)" if unread
                            else "LLDP: not read (Prometheus is not configured)"),
                   "cls": "warn", "title": unread}]
    nb = sdn.get("netbox")
    if nb:
        if nb.get("state") == "read":
            n = nb.get("merged", 0)
            chips.append({"text": f"NetBox's names · the NSOT export {nb.get('sha', '')}"
                                  + (f" · {n} switch{'es' if n != 1 else ''} drawn as "
                                     f"{'their' if n != 1 else 'its'} managed device"
                                     if n else ""), "cls": ""})
        elif nb.get("state") == "unreadable":
            chips.append({"text": f"NetBox's names: couldn't read: {nb.get('why', '')}",
                          "cls": "warn"})
        else:
            chips.append({"text": "NetBox's names: none (no NSOT export is committed), so a "
                                  "switch is named by itself or by its DPID", "cls": ""})
    if sdn.get("state") == "could not read":
        chips.append({"text": f"controllers: couldn't read: {sdn.get('why', '')}",
                      "cls": "warn"})
    for c in sdn.get("controllers") or []:
        chips.append({"text": SDN.words(c, now), "cls": "ctl" if c["state"] == "read"
                      else "warn"})
        # C2026: the hosts a controller still lists on switches it no longer has, counted in
        # words, never drawn.
        if c.get("orphans"):
            chips.append({"text": SDN.orphan_words(c["name"], c["orphans"]), "cls": "warn"})
        # A host on a port the loop read down is said, never drawn (2026-12-01, Lab 9).
        if c.get("down_words"):
            chips.append({"text": c["down_words"], "cls": "warn"})
    # NetBox's cables (C4418): how many were read and drawn, and why the rest were left out,
    # each reason with the cables it took.
    cab = net.get("cables") or {}
    if cab.get("read"):
        said = "; ".join(f"{len(v)} {why} ({', '.join(v[:3])}{'…' if len(v) > 3 else ''})"
                         for why, v in sorted((cab.get("left") or {}).items()))
        placed = ((net.get("analysis") or {}).get("physical") or {}).get("cabled_only") or []
        chips.append({"text": f"NetBox's cables · {cab['read']} read, {cab['drawn']} drawn"
                              + (f"; {len(placed)} device{'s' if len(placed) != 1 else ''} "
                                 f"placed by them, not measured, so not counted in weak "
                                 f"points: {', '.join(placed)}" if placed else "")
                              + (f"; left out: {said}" if said else ""), "cls": ""})
    try:
        got = E.stored(list_name)
    except Exception as exc:                          # noqa: BLE001 (said on the chip)
        got = {"state": "unreadable", "why": f"{type(exc).__name__}: {exc}", "endpoints": []}
    if got.get("state") == "read":
        from_ctl = sum(1 for e in got.get("endpoints") or []
                       if any(s.startswith("controller (") for s in e.get("sources") or []))
        chips.append({"text": f"endpoints · {from_ctl} host{'s' if from_ctl != 1 else ''} "
                              f"from a controller, read {got.get('read_at', '')}", "cls": ""})
    else:
        chips.append({"text": f"endpoints: not read ({got.get('why', '')})", "cls": ""})
    return chips


def _attention(links: list, weak: list, s: dict) -> dict:
    """The board's "Needs attention on the map": each link that is not as intended, grouped by
    its line style, with what is wrong and since when; then the weak points. Filtered by the
    group asked and the text typed; the counts are always the whole."""
    groups = {"bad": [], "warn": [], "unread": [], "weak": [], "apart": [], "unscraped": []}
    for l in links:
        if l["cls"] == "ok" or l.get("overlay"):
            continue
        top = [w for w in l["whats"] if w[0] == l["cls"]] or l["whats"][:1]
        groups[l["cls"]].append({"link": l, "id": l["id"], "title": l["title"],
                                 "source": l.get("source", ""),
                                 "what": "; ".join(w[1] for w in top),
                                 "since": next((w[2] for w in top if w[2]), ""),
                                 "since_seen": next((w[3] for w in top if w[2]), False),
                                 "a": l["a"], "b": l["b"]})
    for w in weak:
        # C1487: an accepted weak point stays in the weak points' group, drawn "Accepted", and
        # is counted apart: it is not something to look at.
        # C3010: a device not scraped is listed apart too: never a weak point, never counted.
        groups[w["kind"] if w["kind"] in ("apart", "unscraped") else "weak"].append(w)
    counts = {k: len(v) for k, v in groups.items()}
    counts["accepted"] = sum(1 for w in groups["weak"] if w["kind"] == "accepted")
    counts["weak"] -= counts["accepted"]
    counts["all"] = counts["bad"] + counts["warn"] + counts["unread"] + counts["weak"]
    needle = s["f"].lower()

    def keep(e):
        text = " ".join(str(e.get(k) or "") for k in ("title", "what", "words", "why", "device"))
        return not needle or needle in text.lower()

    shown = {k: [e for e in v if keep(e)] if s["show"] in ("all", k)
             or k in ("apart", "unscraped") else []
             for k, v in groups.items()}
    return {"groups": shown, "counts": counts,
            "filtered": bool(needle) or s["show"] != "all"}


def trace_view(list_name: str, trace_id: str, phys: list, nodes: dict) -> dict:
    """Path…'s card and the map's lit links from the trace's record (board D): ``{state, ...}``
    with *state* ``running``, ``done``, ``failed``, ``unknown`` (no record by that id) or
    ``unreadable`` (a record that cannot be read: a different state from absent)."""
    from modules import path_trace

    try:
        rec = path_trace.get(list_name, trace_id)
    except ValueError:
        rec = None
    if rec is None:
        return {"state": "unknown", "id": trace_id, "keep": path_trace.KEEP}
    if "unreadable" in rec:
        return {"state": "unreadable", "id": trace_id, "why": rec["unreadable"]}
    view_ = dict(rec)
    view_["lit"] = path_trace.drawn(rec, phys, nodes)
    ends = [b["end"] for b in rec.get("branches") or []]
    view_["n"] = len(ends)
    # C696: a branch handed to a device outside the network ("leaves") is neither delivered
    # nor stopped short; counted apart.
    view_["left"] = sum(1 for e in ends if path_trace.ENDS.get(e) == "out")
    view_["not_delivered"] = sum(1 for e in ends if path_trace.ENDS.get(e) == "drop")
    view_["all_ok"] = bool(ends) and not view_["not_delivered"]
    view_["left_to"] = sorted({b["hops"][-1].get("to") or b["hops"][-1].get("to_address", "")
                               for b in rec.get("branches") or []
                               if b.get("end") == "edge" and b.get("hops")} - {""})
    import datetime
    at = rec.get("finished_at") or rec.get("started_at")
    view_["read_iso"] = (datetime.datetime.fromtimestamp(at, datetime.timezone.utc)
                         .strftime("%Y-%m-%dT%H:%M:%SZ") if at else "")
    for b in view_.get("branches") or []:
        b["end_words"] = path_trace.END_WORDS.get(b.get("end"), b.get("end"))
        for h in b["hops"]:
            if h.get("to"):
                edges = path_trace.l2_path(phys, h["device"], h.get("iface") or "", h["to"],
                                           path_trace.switches(nodes))
                inner = sorted({n for e in edges for n in e} - {h["device"], h["to"]})
                h["across"], h["cabled"] = inner, bool(edges)
    return view_


def _list_groups(nodes: dict, phys: list) -> list:
    """The phone's Devices tab: devices grouped by their class (the legend's words, in its
    order; no bands since C661), each with its links, ports and states. A controller's hosts
    are one group per switch (C1991, the large-fleet rule: a line per switch, closed, its hosts
    on opening), the first naming them all (*head*)."""
    groups, hosts = {}, {}
    for name in sorted(nodes):
        n = nodes.get(name) or {}
        if n.get("host"):
            h = n["host"]
            hosts.setdefault(h.get("switch_label") or "?", []).append({
                "name": name, "label": label(name, nodes), "port": h.get("port", ""),
                "mac": h.get("mac", ""),
                "addresses": len(h.get("ipv4") or []) + len(h.get("ipv6") or [])})
            continue
        mine = [l for l in phys if name in (l["a"], l["b"])]
        groups.setdefault(node_class(name, n), []).append({
            "name": name, "label": label(name, nodes), "managed": n.get("managed", False),
            "outside": n.get("outside", False), "cls": node_class(name, n),
            "links": [{"to": label(l["b"] if l["a"] == name else l["a"], nodes),
                       "state": l.get("state"), "kind": l.get("kind", ""),
                       "source": source_words(l),
                       "port": (l.get("port_a") if l["a"] == name else l.get("port_b")) or ""}
                      for l in mine]})
    out = [{"words": CLASSES[c], "devices": groups[c]} for c in CLASSES if c in groups]
    total = sum(len(v) for v in hosts.values())
    for i, sw in enumerate(sorted(hosts)):
        head = ""
        if i == 0:
            head = (f"Hosts a controller learned ({total}) on "
                    f"{len(hosts)} switch{'es' if len(hosts) != 1 else ''}")
        out.append({"words": CLASSES["host"], "switch": sw, "head": head,
                    "devices": sorted(hosts[sw], key=lambda d: (len(d["port"]), d["port"],
                                                                d["mac"]))})
    return out


def _search(nodes: dict, phys: list, q: str) -> list:
    """Names whose device name, role, an address or one of its ports matches *q* (the board's
    "Find a device, address or interface"; the brief, Q19: it rings, never filters away)."""
    q = q.strip().lower()
    hits = set()
    for name, n in nodes.items():
        if q in name.lower() or q in (n.get("role") or "").lower() or \
                any(q == addr.lower() or q in port.lower()
                    for port, addr in n.get("addresses") or []):
            hits.add(name)
    for l in phys:
        if q in (l.get("port_a") or "").lower():
            hits.add(l["a"])
        if q in (l.get("port_b") or "").lower():
            hits.add(l["b"])
    return sorted(hits)


# ---------------------------------------------------------------------------- the drawing

def _bez(shape: tuple, t: float) -> tuple:
    """The point at *t* along a link's quadratic curve (straight when its control point is the
    middle)."""
    x1, y1, cx, cy, x2, y2, _length = shape
    return ((1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2,
            (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2)


def _overlap(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _tags(weak: list) -> dict:
    """Each device's weak-point tags, as the map draws them above its icon."""
    tags = {}
    for w in weak:
        if w["kind"] == "spof":
            tags.setdefault(w["device"], []).append({"text": "SPOF", "cls": "spof",
                                                     "words": w["words"]})
        elif w["kind"] == "island":
            tags.setdefault(w["device"], []).append({
                "text": "island", "cls": "isl",
                "words": f"Island: {w['why']}. {w['device']} cannot be reached through the "
                         "rest until a link joins it."})
        elif w["kind"] == "apart":
            tags.setdefault(w["device"], []).append({
                "text": "apart", "cls": "apart",
                "words": f"Apart on purpose: {(w.get('expected') or {}).get('reason', '')}"})
        elif w["kind"] == "unscraped":
            tags.setdefault(w["device"], []).append({
                "text": "not scraped", "cls": "unscraped",
                "words": f"Not scraped: {w['why']}"})
    return tags


def _node_labels(nodes: dict, pos: dict, bgp) -> dict:
    """Each device's name as drawn under it; an outside peer's with its AS ("r5 · AS 65002")."""
    peer_as = {}
    for adj in bgp:
        for dev, asn in (adj.get("asn") or {}).items():
            if (nodes.get(dev) or {}).get("outside"):
                peer_as.setdefault(dev, asn)
    return {name: label(name, nodes) + (f" · AS {peer_as[name]}" if name in peer_as else "")
            for name in pos}


#: The template's own numbers (`_topology_map.html`): the icon a 34 square on the device, its
#: name at 12.5px mono (7.5 a character) with its baseline 32 below, each tag 15 high from 30
#: above, 50 apart from 52 left. Each box has 3 to spare, a line's own half width.
def node_boxes(x: float, y: float, name: str, tags=(), below: str = "") -> list:
    """The boxes a device occupies on the map: its icon, its name, its tags, and the line
    *below* its name (a planned operation's state, board PS)."""
    out = [(x - HALF - 3, y - HALF - 3, x + HALF + 3, y + HALF + 3)]
    w = len(name) * 7.5
    out.append((x - w / 2 - 3, y + 19, x + w / 2 + 3, y + 37))
    for i, text in enumerate(tags):
        x0 = x - 52 - i * 50
        out.append((x0 - 3, y - 33, x0 + len(text) * 7 + 15, y - 12))
    if below:
        w = len(below) * 6.2
        out.append((x - w / 2 - 3, y + 36, x + w / 2 + 3, y + 51))
    return out


def _crossed(shape: tuple, boxes: list, bounds: tuple = None) -> int:
    """How many of *boxes* a link's curve passes through, sampled every 2% of its length; a
    stretch outside the map counts too."""
    hit = set()
    out = 0
    for i in range(1, 50):
        px, py = _bez(shape, i / 50)
        if bounds and not (0 <= px <= bounds[0] and 0 <= py <= bounds[1]):
            out += 1
        for j, b in enumerate(boxes):
            if b[0] <= px <= b[2] and b[1] <= py <= b[3]:
                hit.add(j)
    return len(hit) + (1 if out else 0)


#: The bows a link may take, either side, before the least crossed is drawn.
BOWS = (0, 30, 45, 60, 80, 105, 135, 170, 210)


def _route(p1: tuple, p2: tuple, others: list, bounds: tuple) -> tuple:
    """The control point of a link's curve: straight when it crosses no other device's icon,
    name or tag; else the smallest bow, either side, that crosses none and stays on the map;
    else the one that crosses fewest (C659)."""
    (x1, y1), (x2, y2) = p1, p2
    length = math.hypot(x2 - x1, y2 - y1) or 1
    nx_, ny_ = -(y2 - y1) / length, (x2 - x1) / length
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    best = None
    for bow in BOWS:
        for sign in ((1,) if not bow else (1, -1)):
            c = (mx + nx_ * bow * 2 * sign, my + ny_ * bow * 2 * sign)
            hits = _crossed((x1, y1, c[0], c[1], x2, y2, length), others, bounds)
            if best is None or hits < best[0]:
                best = (hits, c)
            if not hits:
                return c
    return best[1]


def _chip_w(text: str) -> int:
    return int(len(text) * 6.1 + 14)


#: A link's hover card, in map units (C668: the operator, 2026-10-11, "the pop up text boxes are
#: too large"): 250 wide at 11 px, a 70 px term column, so about 28 characters a line of text.
CARD_W, CARD_CHARS, CARD_LINE = 250, 28, 15


def _card_h(l: dict) -> int:
    # The Link row's words (how it is known, the speed, since when) wrap like any other row's.
    lines = 1 + math.ceil((len(l.get("how") or "") + 40) / CARD_CHARS) + sum(
        1 + sum(math.ceil(len(x) / CARD_CHARS) for x in r["lines"]) for r in l["rows"])
    return 40 + lines * CARD_LINE + (CARD_LINE if l["none"] else 0)


def _svg(nodes, phys, links, weak, s, view_, bgp=()) -> dict:
    """The map's elements, positioned in its own coordinates: ``{"width", "height",
    "links", "nodes", "labels"}``; the template draws them and escapes every name."""
    from modules.readers.topology_graph import MANAGER

    # The network's shared layout where people placed devices (C661), a device it lacks placed
    # near its neighbours; else the reader's generated layout; a value stored by a reader that
    # did not yet lay out is laid out here, until its next read (within a minute).
    placed = ((view_.get("arranged") or {}).get("positions")) or {}
    geo = None
    if placed:
        try:
            geo = layout(nodes, phys, placed)
        except Exception as exc:                          # noqa: BLE001 (one part's data)
            # The map never fails whole for its saved layout: the generated one is drawn and
            # the layout is said to be unreadable, with why (the operator, 2026-10-11).
            log.warning("topology: the saved layout of %s could not be drawn: %s",
                        view_.get("list"), exc)
            view_["arranged"] = dict(view_.get("arranged") or {}, state="unreadable",
                                     error=f"its places could not be drawn ({exc})")
    if geo is None:
        geo = view_.get("layout")
        if not geo:
            geo = layout(nodes, phys)
        elif "width" not in geo:
            # Stored before C661 (the banded layout, 880 wide): its places kept, its frame
            # measured from them, until the reader's next read lays it out again.
            xs = [p[0] for p in geo["positions"].values()] or [0]
            geo = dict(geo, width=max(880, round(max(xs) + 100)))
    geo = dict(geo, positions={k: tuple(v) for k, v in geo["positions"].items()})
    pos, height, width = geo["positions"], geo["height"], geo["width"]
    trace = view_.get("trace") or {}
    lit = trace.get("lit") or ((view_.get("flow") or {}).get("lit") or {})
    on_path = lit.get("edges") or {}
    wi = view_.get("what_if") or {}
    gone, lost = wi.get("device"), set(wi.get("lost") or [])
    # Labels are drawn unless Off: Auto's are hidden by the browser while the map is zoomed out
    # (`topo-far`, set by the zoom asked for and by static/js/nmas_topology.js as it zooms).
    labels = s["labels"] != "off"
    pairs = {}
    for l in links:
        pairs.setdefault(tuple(sorted((l["a"], l["b"]))), []).append(l["id"])
    tags = _tags(weak) if s["weak"] == "1" else {}
    # C2624: a device with no login is tagged whether weak points are shown or not: it is the
    # device's state (the Devices page's "No login"), never a weak point of the topology.
    for name, words in (view_.get("no_login") or {}).items():
        if name in nodes:
            tags[name] = [{"text": "no login", "cls": "nologin",
                           "words": f"No login: {words}"}] + list(tags.get(name, []))
    names = _node_labels(nodes, pos, bgp)
    # A device under a planned operation (board PS): amber, dashed, its state under its name,
    # never the red cross inside the window. ONE read of the network's holds and windows. Past
    # it, the node is not answering and draws its cross; its page's header names the overdue.
    from modules import planned_state as PS
    planned_ctx = PS.read(view_.get("list") or "")
    plans = {}
    for name in pos:
        n = nodes.get(name) or {}
        got = (PS.state(planned_ctx, name, view_.get("list") or "",
                        {"answering": bool(n.get("answering"))})
               if n.get("managed") else None)
        if got and got["level"] == "plan":
            # C3290: the line is SVG text, measured here, so its "back by" instant is said in
            # the viewer's zone before it is measured (`times_text`, the screens' own filter).
            from routes.v2 import times_text
            plans[name] = dict(got, tag=times_text(got["tag"]))
    # Each device's icon, name, tags and planned line: what a link it does not join must not
    # cross (C659: a link drawn through a device, or under its name, reads as joining it), and
    # what a chip must not cover.
    boxes = {name: node_boxes(x, y, names[name], [t["text"] for t in tags.get(name, [])],
                              (plans.get(name) or {}).get("tag", ""))
             for name, (x, y) in pos.items()}
    taken = [b for bs in boxes.values() for b in bs]
    shapes = {}
    for l in links:
        if l["a"] not in pos or l["b"] not in pos:
            continue
        (x1, y1), (x2, y2) = pos[l["a"]], pos[l["b"]]
        twins = pairs[tuple(sorted((l["a"], l["b"])))]
        length = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        shift = (twins.index(l["id"]) - (len(twins) - 1) / 2) * 16
        if l.get("routing_only"):
            shift += 22
        x1, y1, x2, y2 = (x1 - uy * shift, y1 + ux * shift, x2 - uy * shift, y2 + ux * shift)
        others = [b for name, bs in boxes.items() if name not in (l["a"], l["b"]) for b in bs]
        cx_, cy_ = _route((x1, y1), (x2, y2), others, (width, height))
        shapes[l["id"]] = (x1, y1, cx_, cy_, x2, y2, length)
    # Ports first (they sit by their device), then each link's chips at the first place along it,
    # from the middle outward, that covers nothing placed: the worst links choose first.
    port_at = {}
    for l in links:
        if l["id"] not in shapes or not labels or l.get("routing_only"):
            continue
        length = shapes[l["id"]][6]
        for end, port in (("a", l["port_a"]), ("b", l["port_b"])):
            w = len(port) * 6.4 + 4
            box = None
            # By its device, stepping out along the link until it covers no other label.
            for reach in (52, 66, 80, 94):
                t = min(reach, length * 0.4) / length
                px, py = _bez(shapes[l["id"]], t if end == "a" else 1 - t)
                box = (px - w / 2, py - 8, px + w / 2, py + 6)
                if not any(_overlap(box, b) for b in taken):
                    break
            taken.append(box)
            port_at[(l["id"], end)] = ((box[0] + box[2]) / 2, box[3] - 2)
    chip_at = {}
    for l in sorted(links, key=lambda l: (-RANK[l["cls"]], (shapes.get(l["id"]) or [0] * 7)[6])):
        if l["id"] not in shapes or not l["chips"]:
            continue
        w = max(_chip_w(c["text"]) for c in l["chips"])
        h = 18 * len(l["chips"])
        best = None
        # Along the link from its middle outward, then a little to either side of it, then
        # further out (drawn with a leader back to the link).
        offsets = [(0, 0), (0, 20), (0, -20), (0, 40), (0, -40), (0, 60), (0, -60)] + \
            [(dx, dy) for dy in (0, 40, -40, 80, -80) for dx in (90, -90, 150, -150)]
        for dx, dy in offsets:
            for t in (0.5, 0.44, 0.56, 0.38, 0.62, 0.32, 0.68, 0.26, 0.74, 0.2, 0.8):
                ax, ay = _bez(shapes[l["id"]], t)
                mx, my = ax + dx, ay + dy
                box = (mx - w / 2, my - h / 2 - 1, mx + w / 2, my + h / 2 + 1)
                if box[0] < 0 or box[2] > width or box[1] < 0 or box[3] > height:
                    continue
                hits = sum(1 for b in taken if _overlap(box, b))
                if best is None or hits < best[0]:
                    best = (hits, mx, my, box, ax, ay)
                if not hits:
                    break
            if best and not best[0]:
                break
        if best is None:
            ax, ay = _bez(shapes[l["id"]], 0.5)
            best = (0, ax, ay, (ax, ay, ax, ay), ax, ay)
        taken.append(best[3])
        chip_at[l["id"]] = (best[1], best[2], best[4], best[5])
    drawn = []
    for l in links:
        if l["id"] not in shapes:
            continue
        x1, y1, cx_, cy_, x2, y2, length = shapes[l["id"]]
        mx, my, lx, ly = chip_at.get(l["id"]) or (_bez(shapes[l["id"]], 0.5) * 2)
        leader = math.hypot(mx - lx, my - ly) > 24
        chips, top = [], my - (len(l["chips"]) - 1) * 9
        for i, c in enumerate(l["chips"]):
            w = _chip_w(c["text"])
            chips.append(dict(c, x=round(mx - w / 2), y=round(top + i * 18 - 8), w=w,
                              tx=round(mx), ty=round(top + i * 18 + 4)))
        t = min(52, length * 0.4) / length
        pax, pay = port_at.get((l["id"], "a")) or _bez(shapes[l["id"]], t)
        pbx, pby = port_at.get((l["id"], "b")) or _bez(shapes[l["id"]], 1 - t)
        (hx1, hy1), (hx2, hy2) = _bez(shapes[l["id"]], 0.2), _bez(shapes[l["id"]], 0.8)
        hcx, hcy = _bez(shapes[l["id"]], 0.5)
        card_h = _card_h(l)
        cx = min(max(mx + 14, 8), width - CARD_W - 8)
        cy = min(max(my + 14, 8), max(height - card_h - 4, 8))
        drawn.append(dict(l, d=f"M{x1:.0f} {y1:.0f}Q{cx_:.0f} {cy_:.0f} {x2:.0f} {y2:.0f}",
                          hit=f"M{hx1:.0f} {hy1:.0f}Q{hcx:.0f} {hcy:.0f} {hx2:.0f} {hy2:.0f}",
                          mx=round(mx), my=round(my), leader=leader, lx=round(lx), ly=round(ly),
                          pa_x=round(pax), pa_y=round(pay),
                          pb_x=round(pbx), pb_y=round(pby),
                          chip_list=chips, card_x=round(cx), card_y=round(cy), card_h=card_h,
                          path=on_path.get("|".join(sorted((l["a"], l["b"])))),
                          sel=l["id"] == s["sel"], labels=labels,
                          gone=gone in (l["a"], l["b"])))
    matches = set(view_.get("matches") or [])
    on_trace = lit.get("nodes") or {}
    out_nodes = []
    for name in sorted(pos):
        n = nodes.get(name) or {}
        x, y = pos[name]
        cls = node_class(name, n)
        out_nodes.append({"name": name, "label": names[name],
                          "x": x, "y": y, "cls": cls, "icon": _ICON[cls],
                          "managed": n.get("managed", False), "outside": n.get("outside", False),
                          "answering": n.get("answering", True) or not n.get("managed"),
                          "l3": cls == "l3switch", "tags": tags.get(name, []),
                          "match": name in matches, "path": on_trace.get(name, ""),
                          "gone": name == gone, "lost": name in lost,
                          "island": any(t["cls"] == "isl" for t in tags.get(name, [])),
                          "spof": any(t["cls"] == "spof" for t in tags.get(name, [])),
                          "role": n.get("role") or "", "manager": name == MANAGER,
                          "sdn": _sdn_words(name, n), "overlay": bool(n.get("overlay")),
                          "plan": plans.get(name)})
    return {"width": width, "height": height, "card_w": CARD_W, "links": drawn,
            "nodes": out_nodes, "labels": labels, "z": s["z"]}


def _sdn_words(name: str, n: dict) -> dict:
    """An OpenFlow switch's second line and hover words on the map (board F): ``{"line":
    "of:…0001 · via controller", "title": "DPID 0000000000000001 · discovered via controller
    c1, read <t> · 3 ports"}``; {} for any other node."""
    from modules.sdn import topology as SDN
    sdn = n.get("sdn")
    if n.get("controller"):
        # C2026: a controller connection draws its state and switch count under its name.
        c = n["controller"]
        title = f"controller connection {c.get('name', '')}"
        if c.get("read_at"):
            title += f", read {c['read_at']}"
        if c.get("orphans"):
            title += ". " + SDN.orphan_words(c.get("name", ""), c["orphans"])
        return {"line": controller_words(c), "title": title}
    if n.get("host"):
        h = n["host"]
        return {"line": "", "title": f"on {h.get('switch_label', '')} {h.get('port', '')}. "
                                     + "; ".join(host_lines(h))}
    if not sdn:
        return {}
    via = f"controller {sdn['controller']}" if sdn.get("controller") else "LLDP only"
    title = f"DPID {sdn.get('dpid_hex', '')} · discovered via {via}"
    if sdn.get("read_at"):
        title += f", read {sdn['read_at']}"
    if sdn.get("state") not in ("read", None):
        title += f" (not read now: {sdn.get('why', '')})"
    if sdn.get("ports"):
        title += f" · {sdn['ports']} ports"
    # A switch drawn as its managed device's node (C3010) keeps its DPID on its second line.
    key = sdn.get("key") or name
    if sdn.get("reported") and sdn.get("netbox"):
        title += f" · it describes itself as {sdn['reported']}"
    return {"line": f"{SDN.short(key)} · via {'controller' if sdn.get('controller') else 'LLDP'}",
            "title": title}


_ICON = {"router": "router", "switch": "switch", "l3switch": "switch", "firewall": "firewall",
         "server": "server", "accesspoint": "access-point", "controller": "controller",
         "external": "cloud", "unknown": "unknown", "sdn": "sdn-switch", "host": "host"}


_SYMBOLS = {}


def symbols() -> str:
    """The device icons as SVG ``<symbol>``s, from static/img/topology/ (one source: the files
    the third-party inventory claims as the project's own), each without its own title: a
    device's title names it. Our own files, so the template marks the string safe."""
    import re

    if "all" not in _SYMBOLS:
        here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "static", "img", "topology")
        out = []
        for name in sorted(_ICON.values()):
            with open(os.path.join(here, f"{name}.svg"), encoding="utf-8") as fh:
                body = fh.read()
            m = re.search(r"<svg\b([^>]*)>(.*)</svg>", body, re.S)
            attrs = " ".join(f'{k}="{v}"' for k, v in re.findall(
                r'\b(viewBox|fill|stroke|stroke-width|stroke-linecap|stroke-linejoin)="([^"]*)"',
                m.group(1)))
            inner = re.sub(r"<title>.*?</title>|<!--.*?-->", "", m.group(2), flags=re.S)
            out.append(f'<symbol id="ti-{name}" {attrs}>{inner}</symbol>')
        _SYMBOLS["all"] = "".join(out)
    return _SYMBOLS["all"]
