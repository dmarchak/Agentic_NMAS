"""AI troubleshooting's read family (the fix-it plan's S6; docs/HEAL_TO_INTENT.md section 12,
"The AI call (S5)": "The model reads only through Mercury's read families
(`modules/ai/router_reads.py` for a device, each command whole on its allowlist;
`modules/ai/fixit_reads.py` for what Mercury and its host already hold), each read recorded in
the send log and on History, and composes no command").

`FAMILY` is one `read_loop.ReadFamily` holding two kinds of read, each held to its own
transport's read rule when it is declared and again on every rendered request:

- **Since C3661 (the operator, 2026-11-14), `FAMILY` is v5's:** the device's reads by Mercury's
  command families (`router_reads.COMMAND_OPS`: the model names a read's verb and its words; a
  show is one of `SHOW_FAMILIES`' forms, and Mercury's allowlist decides the whole command
  too), signed in by "AI device reads sign in
  as" (Mercury's account by default), and Mercury's own reads of a device in scope (`OWN_READS`:
  intent, golden, neighbours, history, logs, metrics) beside the stream's two. What follows
  describes the fixed shapes, kept as `SHAPES_FAMILY` (the probe's) and `FAMILY_V4` (v4's).
- **The device's reads** are the router read set's operations (`router_reads.AI_READS`, over
  ``cli``: the whole command on the read-only allowlist, its shape matched token by token, each
  argument compared with what Mercury holds) and the lost stream's three shapes of
  `router_reads.SHAPES` that only this family asks for (`router_reads.TELEMETRY`:
  ``telemetry_brief``, ``telemetry_receiver``, and ``telemetry_connection``, the device's
  connections, IOS-XE's form, C3640). They run through Mercury's reads engine as kind
  ``ai_analysis``, signed in as the device's read-only account, each recorded on History ›
  Reads as an AI-requested read (`router_reads.run`).
- **Mercury's own reads** (``local``: one line naming the read, never a command):
  - ``collector_sessions`` {device, subscription}: the collector's side of the subscription's
    stream on Mercury's host (`diagnose_stream.read_collector`: its listener and the device's
    sessions on the receiver's port, each with bytes received and time since its last receive,
    from the kernel's tables; no root, nothing written). The collector's address and port are
    the receiver the device's committed intent declares for that subscription
    (`diagnose_stream.receiver_of`), and the sessions are those from the device's own
    addresses: the model names neither, so it cannot read another device's or another port's.
    IPv4 and IPv6 alike.
  - ``stream_series`` {device, subscription}: whether the stream has data now, by the
    lost-stream alert's own query through Mercury's Prometheus client
    (`diagnose_stream.series_of`).

Each argument is held to the incident (`scope_for`): the device is the incident's own, and the
subscription one the incident names and the device's intent declares. Every read goes out under
the device state class (off by default per network: then no read is asked for at all), is
masked by the egress mask and logged in the send log before anything of it is sent
(`read_loop`), and History draws each request beside the calls (`history_sources.ai_reads`).
Nothing here sends to a device but through the reads engine, holds a device but as the reads
engine does, writes, or starts an operation (tests/test_ai_fix_rule.py).
"""

import dataclasses
import logging

from modules.ai import read_loop as RL
from modules.ai import router_reads as RR

log = logging.getLogger(__name__)

#: The family's name, and the operations its ``local`` transport serves.
NAME = "fixit"
LOCAL_OPS = ("collector_sessions", "stream_series")


def _incident_device(value, scope) -> str:
    own = ((scope or {}).get("fixit") or {}).get("device") or ""
    if value != own:
        return (f"{value} is not the incident's device (it is {own or 'none'}): Mercury's own "
                "reads are of the incident's device alone")
    return ""


def _incident_stream(args, scope) -> str:
    fx = (scope or {}).get("fixit") or {}
    sub = args["subscription"]
    streams = fx.get("streams") or {}
    if sub not in streams:
        return (f"subscription {sub} is not one the incident names (it names "
                f"{RR._listed(sorted(streams))})")
    return ""


def _local(name: str, words: str) -> RL.Operation:
    return RL.Operation(
        name, args={"device": RL.Arg(RL.Text(RR.DEVICE, "a device name"),
                                     against=_incident_device),
                    "subscription": RL.Arg(RR.SUBSCRIPTION)},
        sends=(f"local {name} {{device}} {{subscription}}",), against=_incident_stream,
        words=words, transport="local")


LOCAL = (
    _local("collector_sessions", "the collector's side of the subscription's stream on "
                                 "Mercury's host: its listener and the device's sessions on "
                                 "the receiver's port, each with bytes received, sent and "
                                 "acked, the milliseconds since its last receive, send and "
                                 "ACK, its path MTU and its timer (keepalive and when it is "
                                 "due), as the device's Monitoring tab shows them (bytes_sent "
                                 "and bytes_acked null: not printed, the kernel's tool prints "
                                 "each only when not zero; lastack moving while lastrcv grows "
                                 "is keepalives answered with no data)"),
    _local("stream_series", "whether the subscription's stream has data in Prometheus now, by "
                            "the lost-stream alert's own query"),
)


def _collector(fx: dict, sub: str) -> dict:
    from modules.heal import diagnose_stream as DS

    stream = (fx.get("streams") or {}).get(sub) or {}
    if stream.get("why"):
        raise RuntimeError(f"subscription {sub}'s collector is not known: {stream['why']}")
    # The person's reader (C3720: the device's Monitoring tab draws `DS.device_collector`,
    # each stream through `DS.collector_of`), so a person and the AI read the same view.
    got = DS.collector_of(stream, fx.get("sources") or [], read=fx.get("collector"))
    if got["state"] != "read":
        raise RuntimeError(f"the collector at {stream['address']} port {stream['port']} was not "
                           f"read: {got.get('why') or 'no reason given'}")
    return {k: got[k] for k in ("collector", "listening", "sessions", "others_established",
                                "activity")}


def _series(fx: dict, device: str, sub: str) -> dict:
    from modules.heal import diagnose_stream as DS

    got = (fx.get("series") or DS.series_of)(device, sub)
    return {k: got.get(k) for k in ("state", "count", "why")}


# ── Mercury's own reads of what it holds about a device in scope (C3661) ─────────────────────
#
# The operator, 2026-11-14: "plus topology, neighbours, the evidence pack, logs, history,
# metrics, intent and golden". Each is the evidence pack's own builder for that section, read
# now for a device in the investigation's scope (`evidence_pack`: one home for each), never a
# device session; the golden is the configuration class's, so it is refused wherever that class
# is off (by default; an admin turns it on per network, C4431).

#: The operation, what it reads, and its class (None: the family's, the device state class).
OWN = (
    ("intent", "the device's committed intent (its host vars, secrets as references) and the "
               "Intent check of its committed golden against it", None),
    ("golden", "the device's committed golden configuration (the configuration class's)",
     "configuration"),
    ("neighbours", "the device's expected and reported neighbours (the Neighbours tab's view: "
                   "committed intent against Prometheus's routing tables)", None),
    ("history", "the device's recent History: deploys, restores, goldens, intent, restarts and "
                "reloads", None),
    ("logs", "the device's log lines from Loki around the incident's onset, masked", None),
    ("metrics", "the device's health figures from Prometheus and Loki over the incident's "
                "window (CPU, scrapes, interface discards, the syslog heartbeat)", None),
)
OWN_OPS = tuple(name for name, _w, _c in OWN)
#: A Mercury read of the log or the metrics without an onset reads this far back.
OWN_WINDOW_SECONDS = 15 * 60


def _scope_device(value, scope) -> str:
    devices = (scope or {}).get("devices") or {}
    if value not in devices:
        if "inventory" in (scope or {}):
            # A scope any device of the network may join (the toolbar assistant's, C4414).
            return (f"{value} is not a device of {(scope or {}).get('network') or 'the network'}"
                    f"'s inventory (it holds {RR._listed(sorted(scope['inventory']))})")
        return (f"{value} is not a device in this investigation's scope (it holds "
                f"{RR._listed(sorted(devices))})")
    return ""


def _own(name: str, words: str, cls) -> RL.Operation:
    return RL.Operation(
        name, args={"device": RL.Arg(RL.Text(RR.DEVICE, "a device name"),
                                     against=_scope_device)},
        sends=(f"local {name} {{device}}",), egress_class=cls, words=words,
        transport="local")


OWN_READS = tuple(_own(*o) for o in OWN)

#: The ``intent`` read with an optional interface (the operator's cost diet, 2026-11-29,
#: docs/design/ai-cost-diet.md 2 item 3: "a read returns the part asked"): given one, only that
#: interface's stanza of the device's committed intent and its hostname, never the whole
#: document (a router's whole intent was 10,047 characters for one description). The toolbar
#: assistant's family takes it (`assistant.FAMILY`); AI troubleshooting's keeps `OWN_READS`'
#: as its committed schema declares it. One read path either way (`_own_read`).
INTENT_WORDS = ("the device's committed intent (its host vars, secrets as references) and the "
                "Intent check of its committed golden against it; with an interface (one the "
                "device's intent holds), that interface's stanza of its intent and the "
                "device's hostname alone")
INTENT_SCOPED = RL.Operation(
    "intent", args={"device": RL.Arg(RL.Text(RR.DEVICE, "a device name"),
                                     against=_scope_device),
                    "interface": RL.Arg(RL.Text(RR.IFNAME, "optional: an interface name, for "
                                                "its stanza alone", most=48),
                                        required=False)},
    sends=("local intent {device}",), words=INTENT_WORDS, transport="local")
#: `OWN_READS` with the interface-scoped ``intent`` in its place.
OWN_READS_SCOPED = tuple(INTENT_SCOPED if op.name == "intent" else op for op in OWN_READS)

#: Mercury's network-wide reads (the operator, 2026-12-01, C4420: the assistant never resolved
#: an address to the device holding it, and claimed what a whole network does from one
#: device's reads, C4410). The toolbar assistant's family takes them (`assistant.FAMILY`); AI
#: troubleshooting's keeps the family its committed schema declares. Each is Mercury's own
#: record, sends nothing to a device, and names no device it must be scoped to.
ADDRESS = r"[0-9A-Fa-f:.]{2,45}"


def _topology_off(network: str) -> str:
    """Why the network model may not go out for *network* (the topology class off, or
    unreadable: `egress_classes.topology_allowed`, closed), or ``""``."""
    from modules.ai import egress_classes

    got = egress_classes.topology_allowed(network)
    return "" if got.get("allowed") else f"the topology class is off for {network}: {got['why']}"


NETWORK_READS = (
    RL.Operation(
        "holder", args={"address": RL.Arg(RL.Text(ADDRESS, "an IPv4 or IPv6 address",
                                                  most=45))},
        sends=("local holder {address}",),
        words="which device and interface of the network holds an address, IPv4 or IPv6, "
              "from every device's committed intent, and each device interface whose subnet "
              "holds it (no device argument: the whole network's intent)",
        transport="local"),
    RL.Operation(
        "topology", args={"device": RL.Arg(RL.Text(RR.DEVICE, "optional: a device name, its "
                                                   "links listed first"), required=False)},
        sends=("local topology",),
        words="the network's map as Topology holds it: every device (managed, outside, not "
              "scraped), every link of every layer (physical by LLDP or the SDN controller, "
              "OSPF, OSPFv3, BGP, RIP) with its ports, state and sources, and each layer's "
              "analysis (islands and why, single points of failure, critical devices); read "
              "it before saying what the network as a whole does or how a device reaches it",
        # The network model goes out under device state (the family's class, off by default)
        # AND only while the topology class is on: an admin who turns topology off stops this
        # read (the independent review of 2026-12-02, C4445). Never the topology class alone,
        # which is on by default and would send the map with device state off.
        against=lambda args, scope: _topology_off((scope or {}).get("network") or ""),
        transport="local"),
)
NETWORK_OPS = tuple(op.name for op in NETWORK_READS)


def holder_of(network: str, address: str) -> dict:
    """Which device and interface of *network*'s committed intent holds *address* (IPv4 or
    IPv6), the devices that share it, and every interface whose subnet holds it
    (`diagnose_reach.holders`, the heal's own resolver). Reads committed intent only."""
    import ipaddress

    from modules.heal import diagnose_reach as DR
    from modules.neighbours import committed_intents_of

    try:
        ip = ipaddress.ip_address(str(address).strip())
    except ValueError:
        return {"ok": False, "error": f"{address!r} is not an IPv4 or IPv6 address"}
    intents, error = committed_intents_of(network)
    if error:
        return {"ok": False, "error": f"the network's committed intent could not be read: "
                                      f"{error}"}
    one, shared = DR.holders(intents, ip.version)
    key = str(ip)
    on_subnet = [{"device": host, "interface": iface.get("name") or "",
                  "address": str(x)}
                 for host, hv in sorted(intents.items())
                 for iface in (hv or {}).get("interfaces") or []
                 for x in DR._addresses(iface, ip.version)
                 if ip in x.network and x.network.prefixlen < x.max_prefixlen]
    held = one.get(key)
    return {"ok": True, "address": key, "family": f"IPv{ip.version}",
            "held_by": {"device": held[0], "interface": held[1]} if held else None,
            "shared_by": shared.get(key) or [],
            "on_subnet": on_subnet, "devices_read": len(intents),
            "note": "" if held or shared.get(key) else
                    "no device's committed intent holds this address; on_subnet names the "
                    "interfaces whose subnet holds it, if any"}


#: A node's fields the topology read carries (its layout and the controller's raw records are
#: the page's, never the model's).
NODE_FIELDS = ("managed", "role", "polled", "answering", "outside", "not_scraped", "seen_by",
               "addresses", "down")
LINK_FIELDS = ("a", "port_a", "b", "port_b", "kind", "state", "sources", "reported_by",
               "down_at", "external", "cable")


def topology_of(network: str, device: str = "") -> dict:
    """*network*'s map as Topology's reader last stored it (`topology_page.stored`,
    `topology_graph.network_of`): its nodes, every layer's links (*device*'s first) and each
    layer's analysis, with the read's time. Reads the stored value only."""
    from modules import topology_page as P
    from modules.readers import topology_graph as T

    got = P.stored()
    if got.get("state") != "ok":
        return {"ok": False, "error": "Topology holds no read of the network ("
                                      f"{got.get('state')}): {got.get('failed') or 'never read'}"}
    graph = T.network_of(got.get("value"), network)
    if not graph:
        return {"ok": False, "error": f"Topology's last read holds nothing for {network!r}"}
    nodes = {}
    for name, meta in (graph.get("nodes") or {}).items():
        meta = meta or {}
        kept = {k: meta[k] for k in NODE_FIELDS if meta.get(k) not in (None, "", [], False)}
        sdn = meta.get("sdn") or {}
        if sdn.get("netbox"):
            kept["netbox_name"] = sdn["netbox"]
        nodes[name] = kept
    links = []
    for layer, items in (graph.get("layers") or {}).items():
        for l in items or ():
            kept = {k: l[k] for k in LINK_FIELDS if l.get(k) not in (None, "", [])}
            links.append({"layer": layer, **kept})
    if device:
        links.sort(key=lambda l: device not in (l.get("a"), l.get("b")))
    analysis = {}
    for layer, a in (graph.get("analysis") or {}).items():
        a = a or {}
        analysis[layer] = {k: a[k] for k in ("islands", "island_why", "spof", "critical",
                                             "not_scraped", "cabled_only", "attached")
                           if a.get(k)}
    return {"ok": True, "network": network, "read_at": got.get("value_at") or "",
            "last_read_failed": got.get("failed") or "", "nodes": nodes, "links": links,
            "analysis": analysis, "errors": list(graph.get("errors") or [])}


def interface_stanza(network: str, host: str, interface: str) -> dict:
    """``{"device", "hostname", "interface"}``: *interface*'s stanza of *host*'s committed
    intent (matched in any of its forms, `ifnames.same_interface`) and the document's hostname;
    raises naming the interfaces it holds when it holds no such interface. Reads committed
    intent once a commit (`router_reads._committed`); writes nothing."""
    from modules.nsot.ifnames import same_interface

    intents, _goldens = RR._committed(network, [host])
    doc = intents.get(host) or {}
    items = [i for i in doc.get("interfaces") or [] if isinstance(i, dict)]
    found = next((i for i in items if same_interface(str(i.get("name") or ""), interface)), None)
    if found is None:
        held = [str(i.get("name") or "") for i in items]
        raise LookupError(f"{interface} is not an interface {host}'s committed intent holds (it "
                          f"holds {RR._listed(held) if held else 'none'})")
    return {"device": host, "hostname": str(doc.get("hostname") or host),
            "interface": dict(found)}


def _own_read(op: str, host: str, scope: dict, interface: str = ""):
    """Mercury's own read *op* of *host*, through the evidence pack's builder for it; the
    intent of one *interface* alone (`interface_stanza`) when the read names one."""
    import time

    from modules import evidence_pack as EP
    from modules.device import load_saved_devices
    from modules.nsot import listref

    network = (scope or {}).get("network") or ""
    if op == "intent" and interface:
        return interface_stanza(network, host, interface)
    # The pack's own sections of this device, read seconds before (the operator, 2026-11-16:
    # "the pack's intent and history from values already held, or read once"): its Intent check
    # and its History answer the same read again, never read twice in one investigation.
    held = ((scope or {}).get("held") or {}).get(host) or {}
    if op == "history" and held.get("history"):
        return held["history"]
    ref = listref.resolve(network)
    if op in ("intent", "golden"):
        intents, goldens = RR._committed(network, [host])
        if op == "golden":
            return {"device": host, "golden": goldens.get(host) or "",
                    "why": "" if goldens.get(host) else f"{host} has no committed golden"}
        if held.get("intent"):
            return {"device": host, "intent": intents.get(host) or {}, "check": held["intent"]}
        dev = next((d for d in load_saved_devices(ref.csv_path)
                    if d.get("hostname") == host), {"hostname": host})
        return {"device": host, "intent": intents.get(host) or {},
                "check": EP.intent_section(ref, dev)}
    now = time.time()
    onset = ((scope or {}).get("fixit") or {}).get("onset") or (now - OWN_WINDOW_SECONDS)
    if op == "neighbours":
        dev = next((d for d in load_saved_devices(ref.csv_path)
                    if d.get("hostname") == host), {"hostname": host})
        return EP.neighbours_section(ref, dev)
    if op == "history":
        return EP.history_section(ref, host)
    if op == "logs":
        return EP.logs_section(ref, host, onset, now)
    return EP.health_section(ref, host, {"ok": False}, onset, now, now)


#: Mercury's own reads as a person reads their step (board R5's screen 3: "Reading edge1's
#: err-disable status…"): what each reads, in plain words.
OWN_STEP = {"intent": "committed intent", "golden": "golden configuration",
            "neighbours": "neighbours", "history": "History", "logs": "logs",
            "metrics": "health figures"}
#: A `show` family's form with plain words of its own; any other form is said by its family's
#: name (`router_reads.SHOW_FAMILIES`), never by the command's words.
SHOW_STEP = {("interfaces", "status err-disabled"): "Reading {device}'s err-disable status…",
             ("errdisable recovery", ""): "Checking errdisable recovery on {device}…"}


def step_words(op: str, args: dict) -> str:
    """The step a read is, as a person reads it on its incident's status line: Mercury's own
    read-family name and the device, never the raw command or a prompt version."""
    device = str((args or {}).get("device") or "the device")
    if op in OWN_STEP:
        return f"Reading {device}'s {OWN_STEP[op]}…"
    if op == "holder":
        return f"Finding which device holds {(args or {}).get('address') or 'the address'}…"
    if op == "topology":
        return "Reading the network's map…"
    if op == "collector_sessions":
        return "Reading the collector's side of the stream…"
    if op == "stream_series":
        return "Checking the stream's data in Prometheus…"
    if op == "show_config":
        return f"Reading {device}'s configuration…"
    if op == "ping":
        return f"Pinging from {device}…"
    if op == "traceroute":
        return f"Tracing a route from {device}…"
    words = " ".join(str((args or {}).get("words") or "").lower().split())
    best = ("", "")
    for family, tails in RR.SHOW_FAMILIES:
        if words == family or words.startswith(family + " "):
            rest = words[len(family):].strip()
            if len(family) > len(best[0]):
                best = (family, rest if rest in tails else "")
    if best[0]:
        said = SHOW_STEP.get(best)
        return said.format(device=device) if said else f"Reading {device}'s {best[0]}…"
    return f"Reading {device}…"


def say_round(verdicts: list) -> None:
    """A round of reads about to be sent (`read_loop.run_reads`, in the job's own thread): its
    step said as a person reads it (`troubleshoot_job.say`; nothing outside an investigation's
    job), the first read's words and how many more run with it."""
    from modules import troubleshoot_job

    if not verdicts:
        return
    # The AI's call before this round asked for it: its step says how many (the operator,
    # 2026-11-16: "The AI's first look: it asked to check N things").
    n = len(verdicts)
    things = f"{n} thing{'' if n == 1 else 's'}"
    before = troubleshoot_job.last_done()
    if before.startswith("The AI's first look"):
        troubleshoot_job.amend(f"The AI's first look: it asked to check {things}")
    elif before.startswith("The AI "):
        troubleshoot_job.amend(f"The AI asked to check {things} more")
    # The round in plain words, what was checked and on which device, never an internal name
    # or a command (the operator, 2026-11-16: "Checked edge1's telemetry connection and the
    # collector's sessions").
    words = checked_words(verdicts)
    troubleshoot_job.say(f"Checking {words}…", done=f"Checked {words}")


#: What a read checks, in a person's words (the operator, 2026-11-16: never an internal name
#: such as collector_sessions). A read of the device is said as the device's; one of
#: Mercury's own sources as itself.
READ_NOUN = {"telemetry_brief": "telemetry subscriptions",
             "telemetry_receiver": "telemetry receivers",
             "telemetry_connection": "telemetry connection",
             "collector_sessions": "the collector's sessions",
             "stream_series": "the stream's data in Prometheus",
             "show_config": "configuration", "ping": "reachability (a ping)",
             "traceroute": "path (a traceroute)",
             "holder": "the address's holder in committed intent",
             "topology": "the network's map (Topology)"}
#: The show families' plain nouns, where the family's own words are not one.
SHOW_NOUN = {"telemetry ietf subscription": "telemetry subscriptions",
             "telemetry internal connection": "telemetry connection",
             "interfaces": "interfaces", "errdisable recovery": "errdisable recovery setting",
             "port-security": "port security", "ip route": "IPv4 routes",
             "ipv6 route": "IPv6 routes", "ip ospf": "OSPF", "ipv6 ospf": "OSPFv3",
             "ospfv3": "OSPFv3", "ip bgp": "BGP", "bgp ipv6 unicast": "BGP for IPv6"}
#: Mercury's own sources, said without a device.
OWN_SOURCES = ("collector_sessions", "stream_series", "holder", "topology")


def _noun(op: str, args: dict) -> str:
    if op in READ_NOUN:
        return READ_NOUN[op]
    if op in OWN_STEP:
        return OWN_STEP[op]
    words = " ".join(str((args or {}).get("words") or "").lower().split())
    best = ""
    for family, _tails in RR.SHOW_FAMILIES:
        if (words == family or words.startswith(family + " ")) and len(family) > len(best):
            best = family
    return SHOW_NOUN.get(best, best) if best else "state"


def _and(items: list) -> str:
    items = list(dict.fromkeys(i for i in items if i))
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def checked_words(verdicts: list) -> str:
    """A round of reads in a person's words: each device's reads as that device's ("edge1's
    telemetry connection and telemetry receivers"), then Mercury's own sources ("the
    collector's sessions")."""
    by_device, own = {}, []
    for v in verdicts:
        op, args = v.get("op") or "", v.get("args") or {}
        if op in OWN_SOURCES:
            own.append(_noun(op, args))
        else:
            dev = str(args.get("device") or "the device")
            by_device.setdefault(dev, []).append(_noun(op, args))
    parts = [f"{d}'s {_and(nouns)}" for d, nouns in by_device.items()] + own
    if not parts:
        return "what the AI asked for"
    if len(parts) > 1 and any(" and " in p for p in parts):
        return ", ".join(parts[:-1]) + ", and " + parts[-1]
    return _and(parts)


def run(op: str, args: dict, requests: list, scope: dict):
    """The family's executor: a device's read through the router read set's own executor (the
    reads engine, `router_reads.run`), a local one through Mercury's own read of it, handed
    exactly the request the check allowed."""
    if op in OWN_OPS:
        got = _own_read(op, args["device"], scope, args.get("interface") or "")
        if op == "golden" or not isinstance(got, dict):
            # The golden is the device's configuration as committed, sent as the
            # configuration class's (masked for secrets as it leaves), never rewritten.
            return got
        # Mercury's own records as the pack sends them, every person a stable label (C3424;
        # the correctness review's G5 MEDIUM-3: the held History named host logins as
        # recorded).
        from modules import evidence_pack as EP
        return EP.people_labelled([got])[0]
    if op in NETWORK_OPS:
        network = (scope or {}).get("network") or ""
        if op == "holder":
            return holder_of(network, args["address"])
        return topology_of(network, args.get("device") or "")
    if op not in LOCAL_OPS:
        return RR.run(op, args, requests, scope)
    fx = (scope or {}).get("fixit") or {}
    if op == "collector_sessions":
        return _collector(fx, args["subscription"])
    return _series(fx, args["device"], args["subscription"])


#: The fixed shapes' family (S6, as AI troubleshooting's v4 asked): the router read set
#: (``cli``), the lost stream's shapes and Mercury's two stream reads, each under the device
#: state class. Kept for the read-only account probe, which measures the account against these
#: shapes (`read_account_probe._cli_operations`; post-lab hardening, C3665), and for the
#: diagnosis's own forms.
SHAPES_FAMILY = RL.ReadFamily(
    name=NAME, transport="local", egress_class="device_state",
    operations=tuple(dataclasses.replace(op, transport="cli")
                     for op in RR.AI_READS.operations + RR.TELEMETRY_OPS) + LOCAL,
    run=run, words="AI troubleshooting's reads by fixed shapes: the device's, and Mercury's own")

#: v4's family exactly as its committed schema declares it (schemas/ai/fixit_troubleshoot.v4.json:
#: the two telemetry shapes it shipped with), kept so a call recorded under v4 stays readable.
FAMILY_V4 = RL.ReadFamily(
    name=NAME, transport="local", egress_class="device_state",
    operations=tuple(op for op in SHAPES_FAMILY.operations
                     if op.name != "telemetry_connection"),
    run=run, words=SHAPES_FAMILY.words)

#: AI troubleshooting's read family (v5; the operator, 2026-11-14, C3661): the device's reads by
#: Mercury's own allowlist (`router_reads.COMMAND_OPS`: any read Show commands holds whole, as
#: Show commands runs it), Mercury's own reads of what it holds about a device in scope
#: (`OWN_READS`), and the two stream reads (`LOCAL`).
FAMILY = RL.ReadFamily(
    name=NAME, transport="local", egress_class="device_state",
    operations=tuple(dataclasses.replace(op, transport="cli") for op in RR.COMMAND_OPS)
    + OWN_READS + LOCAL,
    run=run, step=say_round,
    # One device's reads in a round share one session and one hold (only device reads, `cli`,
    # are grouped by device: `read_loop._turns`).
    run_many=RR.run_many,
    words="AI troubleshooting's reads: the device's by Mercury's allowlist, and "
          "Mercury's own")


def neighbours_of(network: str, device: str) -> list:
    """The managed devices one hop from *device* in *network*'s model (`network_model`: its
    links and adjacencies, the topology an investigation's pack sends), by name, sorted; ``[]``
    when the model or the device cannot be read (said in the log), so the scope is the
    device alone, as before. Outside peers and Mercury's host are never devices of it."""
    from modules import network_model as NM

    try:
        model, err = NM.model_for(network)
        if model is None:
            log.info("fixit reads: %s's neighbours are not read: %s", device, err)
            return []
        _sid, seeds, err = NM._seeds(network, model, device)
        if err:
            log.info("fixit reads: %s's neighbours are not read: %s", device, err)
            return []
        reached = NM._walk(model, {}, seeds, 1)
    except Exception as exc:                          # noqa: BLE001 (the device alone, said)
        log.warning("fixit reads: %s's neighbours could not be read: %s", device, exc)
        return []
    names = {str((model["nodes"].get(n) or {}).get("name") or "")
             for n, (hop, _via) in reached.items() if hop == 1 and n in model["nodes"]}
    return sorted(n for n in names if n and n != device)


def scope_for(network: str, incident, *, actor: str, collector=None, series=None) -> dict:
    """What `FAMILY`'s comparisons read for *incident* (a `fixit.incident.Incident`): the router
    read set's scope for the incident's device (`router_reads.scope_for`), the incident's
    subscriptions as the device scope's, and ``fixit``: the device, each subscription's
    receiver from committed intent (``streams``) and the device's addresses (``sources``).
    *collector* and *series* replace the two local reads (tests). Reads committed intent; one
    that cannot be read names no stream, so every local read is refused."""
    try:
        # The incident's device and each device one hop from it in the network's model, the
        # topology the pack sends (C3685, the operator, 2026-11-14: "any command on the Show
        # commands allowlist, on devices in the incident's scope"): a suspected neighbour is
        # read as a senior engineer would, each still held by the device check.
        hosts = [incident.device] + neighbours_of(network, incident.device)
        # The committed stores read once (the operator, 2026-11-16: the scope read every
        # device's intent twice), and given to the router read set's scope.
        intents, goldens = RR._committed(network, hosts)
        scope = RR.scope_for(network, hosts, incident=incident.id,
                             turned_on_by=actor, intents=intents, goldens=goldens)
    except Exception as exc:                          # noqa: BLE001 (closed: no device named)
        log.error("fixit reads: the scope of %s could not be built: %s", incident.id, exc)
        scope, intents = {"network": network, "devices": {}, "addresses": [],
                          "prefixes": []}, {}
    scope["subscriptions"] = list(incident.subscriptions)
    scope["fixit"] = dict(stream_scope(network, incident, intents), collector=collector,
                          series=series)
    scope["actor"] = (f"AI troubleshooting of incident {incident.id}, pressed by "
                      f"{actor or 'nobody named'}")
    return scope


def stream_scope(network: str, incident, intents: dict = None) -> dict:
    """``{"device", "streams", "sources"}``: *incident*'s device, each subscription it names
    with its receiver from committed intent (`diagnose_stream.receiver_of`, or ``{"why"}``),
    and the device's addresses: what `_collector` and `_series` read against (`scope_for`'s
    ``fixit``; the after-run state's, `fixit_troubleshoot.after_run_section`). *intents* are
    the committed intents already read (`router_reads._committed`), else read here; one that
    cannot be read names no stream."""
    from modules.heal import diagnose_stream as DS

    if intents is None:
        try:
            intents, _goldens = RR._committed(network, [incident.device])
        except Exception as exc:                      # noqa: BLE001 (closed: no stream named)
            log.error("fixit reads: %s's intent could not be read: %s", incident.id, exc)
            intents = {}
    hv = intents.get(incident.device) or {}
    declared = {str(s.get("subscription")): s.get("settings") or []
                for s in hv.get("telemetry") or [] if isinstance(s, dict)}
    streams = {}
    for sub in incident.subscriptions:
        streams[sub] = (DS.receiver_of(declared[sub]) if sub in declared else
                        {"why": f"{incident.device}'s intent declares no subscription {sub}"})
    return {"device": incident.device, "streams": streams, "sources": DS._addresses(hv)}
