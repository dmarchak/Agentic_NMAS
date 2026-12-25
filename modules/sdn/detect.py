"""SDN detection rules (PHASE8_PLAN 17.1 S6): deterministic, in code, never AI. Each rule takes
`closed_loop.collect_threat_data`'s answer and returns detections; `observe` runs the three
over one collection, keeps what they need between collections, and makes each detection an
alert in Mercury's alert stream with an evidence pack, so Explain works on it unchanged.

**The rules** (thresholds per network, `thresholds`; settings_schema, docs/SETTINGS.md):
- **Scan** (`scan`). Where a switch's flows are L4 (its ``coverage`` says ``scan_by_ports``):
  the distinct destination ports (``tcp/22``, ``udp/53``: TCP's and UDP's apart) each source
  address reached on that switch within the window (`sdn_scan_ports`, 20, in
  `sdn_scan_window_seconds`, 60). A flow is a sighting whether or not it counted a packet: a
  reactive application installs a flow on a SYN's packet-in, and that packet is sent by the
  controller, never counted by the flow. A server's answers are no sighting (`_answers`): a
  flow to a client's own port (32768 or over) while that client asks the server on a lower one;
  a scan of such ports alone, sent by a host its target is asking, is what that leaves out.
  **A sweep** (C4588) is the same rule on hosts: as many hosts as the threshold's ports tried on
  one TCP port by one source within the window, each with fewer packets than a session
  (`_sweep`). UDP is not judged so: a resolver asks many servers with one packet each.
  **A shared scan** (C4589) is as many distinct TCP ports tried on one host by several sources
  between them, none a scan alone (`_shared`): it names them all and no one of them.
  Sightings are kept between collections and dropped
  past the window, so a scan spread over several collections is counted whole, and a scan
  that stopped resolves when its sightings age out. **Confidence high.** Where the flows are
  not L4 (L3, L2, none, or not read), no scan is judged; the ports' rates are **High packet
  rate**'s instead.
- **High packet rate** (`scan`'s other half, rule `high_rate`; board S-HR, C2238): on a switch
  whose flows are not L4, each port receiving at least `sdn_scan_fallback_pps` packets a
  second (100) over the collection's sample, **confidence lower**, saying why (the switch's
  coverage words: its flows cannot show destination ports, and a rate alone cannot tell a scan
  from a flood's first seconds or other heavy traffic). It names a rate, never a threat
  (`WATCH_ONLY`): the loop proposes nothing for it and asks no classifier, and watches it until
  the flood rule fires for it or it ends. Until 2026-11-02 it was the scan rule's fallback, and
  called a scan.
- **Flood** (`flood`): a port's received packet rate at or above `sdn_flood_factor` (5) times
  its baseline, held for `sdn_flood_window_seconds` (30): each collection over it since the
  first; one not over clears it. Received (``rx``), the switch's view of what the attached
  host sends: the source side, which a response acts on. A port with no baseline yet reads
  "no baseline yet", never a detection. **A transfer is not a flood** (C2278, PHASE8_PLAN
  17.9; `transfer`): a candidate whose entering traffic has a transfer's shape (a few TCP
  sessions carrying its packets at a large mean size, their ACKs returning on the same switch),
  or is a transfer's ACKs, is High packet rate, basis ``transfer``, watched and never proposed.
  **A flood is a high packet rate of small packets** (C2313, the operator's decision of
  2026-11-03): a candidate whose received packets average more than `sdn_flood_max_mean_bytes`
  (200) is one large-packet stream, High packet rate, basis ``large_packets``, watched with no
  response proposed. **A large-packet flood is left to a person**, unless several named
  sources send to one host: two or more such candidates' sources, all to the same host, are
  judged as one attack on that host's total (each port a flood; `incidents` groups them as one
  attack, C2279). A port whose byte rate was not read is judged on its packet rate alone.
- **Unauthorised flow** (`unauthorised`): every flow `flow_intent.classify` calls
  ``unauthorised`` on a switch whose table was read whole. With the flow intent unreadable,
  nothing is judged, and the answer says so.
- **Link down** (`link_failure.rule`, Lab 9 B3, board F): a link the topology held whose end
  reports its link down (LINK_DOWN, never LIVE), is administratively down or gone, or that the
  controller no longer lists for `link_failure.GONE_READS` collections; judged only on a
  collection that asked for link status (the loop's). A fact, never classified
  (`LINK_RULES`): its response verifies the reroute (`link_failure.step`).

**The source of a port's detection** (C2002; `port_source`). A flood, and the scan rule's
packet-rate fallback, judge a port, not a source. Their source is the one address the flows
entering that port name; where those flows name none (they match MAC addresses only, as a
reactive application's L2 pairs do), it is the host the controller's topology lists on that
port (the SDN reader's stored read, `topology.stored`), by its address (its first IPv4, else
its first IPv6 that is not link-local), the detection's ``source_from`` saying how it was
found ("from the controller's topology: the one host on port 2, ..."). A topology that cannot
resolve the port to exactly one host leaves the source unnamed, and ``source_from`` says why
and in which state (`SOURCE_STATES`): none listed there, a host with no address to match,
port of a link to another switch (the source is not attached there), the topology not read
now, or several hosts, each named with its address, which a person chooses among on the
card (SDN › Responses' source picker; `closed_loop.build_response` refuses any other). A host
listed with no address beside one with an address does not make the port ambiguous: it
cannot be matched, and it is named. Where the flows name several sources, the detection's
``sources`` lists them and the source stays unnamed, as before. A rule called with no
topology (*topo* None: a recorded case's rebuild) names nothing from it and adds no
``source_from``. On a link port (state ``link``) the detection also keeps ``link_sources``
(`link_sources`): each source MAC address its entering flows match, with the addresses the
topology lists for that MAC's host; candidates, never the source, by which `incidents` joins
it to the attack's incident (C2106). It is not in the evidence piece the classifier is sent.

**The baseline** (`baseline_of`, `update_baseline`): per port, the median of the received
packet rate over the last `BASELINE_SAMPLES` (12) earlier collections. A port has one once
`BASELINE_READY` (5) collections have sampled it, so it is ready five of the loop's intervals
after its first collection. A sample is taken only while the port is not over its flood
threshold, so a flood never becomes its own baseline. A baseline not sampled for
`BASELINE_STALE_SECONDS` (an hour: the loop stopped) is dropped and starts again. An idle
port's median is 0, and every packet is infinitely many times 0, so a baseline below
`BASELINE_FLOOR_PPS` counts as that floor.

**What a detection carries:** its rule, its key (the rule, the network, the connection, the
switch and its subject: a source address, a port or a flow), the switch (DPID) and connection,
the source and target addresses or the port, the measurement and the threshold it was held
against (each naming its value, its unit, its window and the setting), its confidence and why,
and the evidence ids it rests on (`closed_loop.flow_ref`, `port_ref`): what the classifier
(S7) cites. An unauthorised flow's also carries, in code (C2004, C2021): each Mercury flow it
displaced (``displaced``, `flow_intent.displaced`: recorded, not installed, at its table,
priority and match), each a citable piece with its own id (`displaced_piece`) among the
evidence; and its ``effect`` (`flow_intent.effect`: forwards, copies_to_controller, mirrors,
diverts, drops, shadows, lifts or unknown, in words, with the flows it rests on), said in its
words too. Its severity is the
classifier's above the floor its effect sets in code (`closed_loop.SEVERITY_FLOOR`, the
operator's ruling of 2026-10-28): a lower rating is raised, the model's own kept beside it.

**The state** (`STATE_FILE`, ``sdn_detect.json`` in the data folder): one document, per
network the baselines, the ports over their flood threshold and since when, the scan
sightings, the detections firing (each with its alert instance and its pack), and the alert
transitions not yet recorded. One read-modify-write per collection under the store's
cross-process lock (`filestore.PathLock`), written atomically and owner-only
(`filestore.write_atomic`); one that exists and cannot be read refuses the write and is kept
aside (`filestore.read_json_for_write`), never read as empty. An older collection than the one
last judged is refused.

**Each detection is an alert** (`observe`), in the reader's instance shape, the store ``sdn``:
- **it fires** when a detection is first seen: a transition recorded in the alert history
  (`alert_history.from_detections`, keyed as the reader keys its own) and its evidence pack
  built from the collection in hand (`evidence_pack.build_detection`: the alert, the device
  absent, and the ``sdn`` section of the flows and port rates it rests on, captured);
- **it resolves** when a collection that judged its subject no longer shows it: a resolve
  recorded. A subject not judged (its switch's flows or its port not read) keeps it firing,
  counted as not judged: absent and unread are different;
- a transition the history could not take is kept and offered again with the next
  collection (the history keeps a transition once, by its key).
The Alerts tab draws the detections firing (`evidence_pack.sdn_firing`, `firing`), and History
their episodes. ``changed`` in the answer says the loop (S10) is to announce ``alerts``.

**Fleet scale.** A job calls `observe` (the loop, S10), never a request handler: the rules walk
the collection once each, and one state document is read and written per collection.
"""

import collections
import copy
import hashlib
import ipaddress
import json
import logging
import os
import statistics
import time

log = logging.getLogger(__name__)

#: The alert source: every transition, pack and card of a detection names it.
STORE = "sdn"
STATE_FILE = "sdn_detect.json"
SCHEMA = 1
RULES = ("scan", "flood", "unauthorised_flow", "high_rate", "link_down")
#: Each rule's alert, as the Alerts tab and History name it.
TITLES = {"scan": "SDN scan", "flood": "SDN flood",
          "unauthorised_flow": "SDN unauthorised flow", "high_rate": "SDN high packet rate",
          "link_down": "SDN link down"}
RULE_UIDS = {"scan": "sdn-scan", "flood": "sdn-flood",
             "unauthorised_flow": "sdn-unauthorised-flow", "high_rate": "sdn-high-rate",
             "link_down": "sdn-link-down"}
#: A rule a fact decides, never a classifier (Lab 9 B3, `modules/sdn/link_failure.py`): a link
#: the topology held is down. Never classified (no AI call) and never answered by the
#: catalogue: its response verifies the reroute (`link_failure.step`).
LINK_RULES = ("link_down",)
#: A rule that names a rate, never a threat (board S-HR, C2238, PHASE8_PLAN 17.8): nothing is
#: proposed and nothing is asked of the classifier; the loop watches it until the flood rule
#: fires for it (it joins that incident) or it ends.
WATCH_ONLY = ("high_rate",)
#: The thresholds, per network (`modules/settings_schema.py`), each with its default.
THRESHOLDS = {"sdn_scan_ports": 20, "sdn_scan_window_seconds": 60, "sdn_scan_fallback_pps": 100,
              "sdn_flood_factor": 5, "sdn_flood_window_seconds": 30,
              "sdn_flood_max_mean_bytes": 200}
#: Sources sending large packets to one host that make one attack (C2313): two or more.
ATTACK_SOURCES = 2
CONFIDENCE = ("high", "lower")
#: The baseline: a median over this many earlier collections, ready after this many.
BASELINE_SAMPLES = 12
BASELINE_READY = 5
#: A baseline not sampled for this long is dropped (the loop stopped): an hour.
BASELINE_STALE_SECONDS = 3600
#: An idle port's baseline counts as at least this (packets a second), so a quiet port is not
#: flooded by its first ping. Not measured: the operator's first run of the slice measures
#: normal traffic (C1837).
BASELINE_FLOOR_PPS = 10.0
#: The most flows an evidence pack's ``sdn`` section keeps for one detection; the rest counted.
SECTION_FLOWS = 50
#: At most this many earlier sightings in a pack's section, the newest first (C2006), as the
#: flows are bounded: a re-fired scan's sightings had taken its request past the task's bound.
SECTION_SIGHTINGS = 50


class Refused(RuntimeError):
    """A collection `observe` will not judge, naming why."""


# ───────────────────────────────────────────────────────────────────────────── thresholds

def thresholds(network: str) -> dict:
    """*network*'s thresholds: ``{"ok", "error", "values"}``. A value that cannot be read, or
    is not a positive number, refuses the run, naming it: rules held against a guessed
    threshold would look like rules that ran."""
    from modules import list_settings

    values = {}
    for key, default in THRESHOLDS.items():
        try:
            got = list_settings.value(network, key, default)
        except Exception as exc:                      # noqa: BLE001 (said, never raised)
            return {"ok": False, "values": {},
                    "error": f"{network}'s {key} could not be read ({type(exc).__name__}: "
                             f"{exc}), so no rule was run"}
        # A window of 0 fires a flood at its first collection over; every other threshold is
        # positive.
        zero_allowed = key == "sdn_flood_window_seconds"
        if isinstance(got, bool) or not isinstance(got, (int, float)) or got < 0 or \
                (got == 0 and not zero_allowed):
            return {"ok": False, "values": {},
                    "error": f"{network}'s {key} is {got!r}, not a number a rule can hold a "
                             "measurement against, so no rule was run"}
        values[key] = got
    return {"ok": True, "error": "", "values": values}


# ───────────────────────────────────────────────────────────────────────────── helpers

def _epoch(text) -> float:
    from modules import alert_history

    got = alert_history.epoch(text)
    return float(got) if got is not None else None


def _iso(epoch) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(epoch)))


def _switches(collected: dict):
    for c in collected.get("controllers") or []:
        for s in c.get("switches") or []:
            yield c, s


def _address(match: dict, side: str):
    """A host address the match names on *side* (``src``, ``dst``), canonical; None for none
    or a prefix (a prefix is not one host)."""
    for field in (f"ipv4_{side}", f"ipv6_{side}"):
        value = (match or {}).get(field)
        if isinstance(value, str) and "/" not in value:
            try:
                return ipaddress.ip_address(value.strip()).compressed
            except ValueError:
                return None
    return None


def _dst_port(match: dict):
    """``tcp/<n>`` or ``udp/<n>`` for a match naming a transport destination port."""
    for field, proto in (("tcp_dst", "tcp"), ("udp_dst", "udp")):
        value = (match or {}).get(field)
        if value is None:
            continue
        try:
            return f"{proto}/{int(str(value).strip())}"
        except ValueError:
            return f"{proto}/{value}"
    return None


def _in_port(match: dict):
    value = (match or {}).get("in_port")
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


#: The states of a port detection's ``source_from`` (`port_source`): ``named`` the one host's
#: address taken; ``several`` hosts a person chooses among; the rest leave it unnamed, with
#: nothing to choose (``unread`` may resolve when the topology is read again).
SOURCE_STATES = ("named", "several", "none", "no_address", "link", "unread")


def host_address(host: dict) -> str:
    """The address a response matches a topology host by: its first IPv4, else its first IPv6
    that is not link-local (a link-local address is not a source a flow on another link can
    match), canonical; "" for none."""
    for value in list(host.get("ipv4") or []) + list(host.get("ipv6") or []):
        try:
            addr = ipaddress.ip_address(str(value).strip())
        except ValueError:
            continue
        if addr.is_unspecified or (addr.version == 6 and addr.is_link_local):
            continue
        return addr.compressed
    return ""


def _host_words(h: dict) -> str:
    return f"{h['address']} ({h['mac']})" if h.get("mac") else h["address"]


def port_source(topo, connection: str, dpid, port) -> dict:
    """Which host the controller's topology lists on switch *dpid*'s *port* (C2002), from *topo*
    (`topology.stored`'s answer: ``{"state", "why", "controllers": [{"name", "state", "why",
    "read_at", "hosts", "links"}]}``) for *connection*: ``{"how": "topology", "state", "port",
    "source", "hosts", "read_at", "words"}``. *state* one of `SOURCE_STATES`; *source* the one
    host's address when ``named``, else None; *hosts* every host on the port with an address
    to match (``{"mac", "address"}``), the choices when ``several``; *words* how it was found,
    or why it was not."""
    from modules.sdn.drivers.base import parse_dpid

    out = {"how": "topology", "state": "unread", "port": port, "source": None, "hosts": [],
           "read_at": "", "words": ""}
    try:
        port = int(port)
        dpid = parse_dpid(dpid)
    except (TypeError, ValueError):            # parse_dpid's SpecError is a ValueError
        out.update(state="none", words=f"port {port!r} is not a switch port number")
        return out
    out["port"] = port
    topo = topo or {}
    ctl = next((c for c in topo.get("controllers") or [] if c.get("name") == connection), None)
    if topo.get("state") != "read":
        why = topo.get("why") or topo.get("state") or "no answer"
    elif ctl is None:
        why = f"the SDN reader holds no topology for {connection}"
    elif ctl.get("state") != "read":
        why = ctl.get("why") or ctl.get("state") or "no answer"
    else:
        why = ""
    if why:
        out["words"] = f"not named: the controller's topology could not be read ({why})"
        return out
    out["read_at"] = ctl.get("read_at") or ""
    for link in ctl.get("links") or []:
        for end, other in (("src", "dst"), ("dst", "src")):
            e, o = link.get(end) or {}, link.get(other) or {}
            try:
                here = (parse_dpid(e.get("dpid")), int(e.get("port_no")))
            except (TypeError, ValueError):     # a malformed end is skipped
                continue
            if here == (dpid, port):
                peer = o.get("dpid_hex") or o.get("dpid")
                out.update(state="link", words=(
                    f"not named: port {port} is a link to switch {peer}, so the source is not "
                    "attached here; the switch it enters by names it"))
                return out
    on = []
    for h in ctl.get("hosts") or []:
        try:
            if (parse_dpid(h.get("dpid")), int(h.get("port_no"))) != (dpid, port):
                continue
        except (TypeError, ValueError):        # a malformed host is skipped
            continue
        on.append(h)
    if not on:
        out.update(state="none",
                   words=f"not named: the controller's topology lists no host on port {port}")
        return out
    hosts, bare = [], []
    for h in on:
        addr = host_address(h)
        mac = str(h.get("mac") or "").lower()
        if addr:
            if addr not in [x["address"] for x in hosts]:
                hosts.append({"mac": mac, "address": addr})
        else:
            bare.append(mac)
    out["hosts"] = hosts
    also = (f"; {', '.join(bare)} also listed there, with no address to match" if bare and hosts
            else "")
    if not hosts:
        out.update(state="no_address", words=(
            f"not named: the controller's topology lists {', '.join(bare)} on port {port}, "
            "with no address to match"))
    elif len(hosts) == 1:
        out.update(state="named", source=hosts[0]["address"], words=(
            f"from the controller's topology: the one host on port {port}, "
            f"{_host_words(hosts[0])}{also}"))
        # Every other MAC the topology lists on the port, an address or none (a second MAC
        # claiming the same address is kept here too): kept only where there is one, so AUTO's
        # NetBox declaration cannot pass a port another device shares (`modes.declared_source`;
        # the re-review of 60eff5ea, 1).
        others = sorted({str(h.get("mac") or "").lower() for h in on} - {hosts[0]["mac"]})
        if others:
            out["other_macs"] = others
    else:
        out.update(state="several", words=(
            f"not named: the controller's topology lists {len(hosts)} hosts on port {port} ("
            + ", ".join(_host_words(h) for h in hosts) + f"){also}"))
    return out


def _flow_sources(entering: list) -> list:
    """Each source address the flows entering a port name, in the flows' order."""
    out = []
    for f in entering:
        src = _address(f.get("match"), "src")
        if src and src not in out:
            out.append(src)
    return out


def _port_detection_source(entering: list, topo, connection: str, dpid, port) -> tuple:
    """``(source, sources, extra)`` for a detection on *port*: the flows' one source; else,
    with *topo* given, the topology's (`port_source`), carried as ``source_from`` in *extra*."""
    sources = _flow_sources(entering)
    if sources:
        return (sources[0] if len(sources) == 1 else None), sources, {}
    if topo is None:
        return None, sources, {}
    found = port_source(topo, connection, dpid, port)
    extra = {"source_from": {
        k: found[k] for k in ("how", "state", "port", "hosts", "read_at", "words", "other_macs")
        if k in found}}
    if found["state"] == "link":
        # C2106: a link port names no source, but its flows say whose traffic arrives on it;
        # what `incidents` joins the incident of that host's own port by (never sent: the
        # evidence piece keeps `source_from` only).
        extra["link_sources"] = link_sources(entering, topo, connection)
    return found["source"], sources, extra


def link_sources(entering: list, topo, connection: str) -> list:
    """Whose traffic the flows *entering* a link port carry (C2106): each source MAC address
    they match (``eth_src``, lower-case, in the flows' order: most packets first), with every
    address the controller's topology (*topo*, `topology.stored`'s) lists for the host of that
    MAC on *connection*: ``[{"mac", "addresses"}]``, *addresses* [] when no host is listed
    with it. A link port carries every host behind it, so this names candidates, never the
    source: `incidents.group` joins the one incident among them, or none."""
    hosts = _macs_hosts(topo, connection)
    out = []
    for f in entering:
        mac = str((f.get("match") or {}).get("eth_src") or "").strip().lower()
        if mac and "/" not in mac and mac not in [x["mac"] for x in out]:
            out.append({"mac": mac, "addresses": list(hosts.get(mac) or [])})
    return out


def flows_scope(connection: str, dpid_hex: str) -> str:
    """What a flow rule judges: one switch's flow table."""
    return f"flows:{connection}:{dpid_hex}"


def detection_key(rule: str, network: str, connection: str, dpid_hex: str, subject) -> str:
    return hashlib.sha256(json.dumps([rule, network, connection, dpid_hex, subject],
                                     default=str).encode()).hexdigest()[:20]


def _detection(rule: str, collected: dict, ctl: dict, sw: dict, *, subject: tuple, scope: str,
               words: str, measurement: dict, threshold: dict, confidence: str,
               confidence_why: str, evidence: list, source=None, targets=(), port=None,
               **extra) -> dict:
    assert rule in RULES and confidence in CONFIDENCE, (rule, confidence)
    network, conn = collected.get("network") or "", ctl.get("connection") or ""
    return {"rule": rule, "title": TITLES[rule],
            "key": detection_key(rule, network, conn, sw["dpid_hex"], list(subject)),
            "network": network, "connection": conn, "dpid": sw["dpid"],
            "dpid_hex": sw["dpid_hex"], "subject": {"kind": subject[0], "value": subject[1]},
            "scope": scope, "source": source, "targets": list(targets), "port": port,
            "measurement": measurement, "threshold": threshold, "confidence": confidence,
            "confidence_why": confidence_why, "evidence": list(evidence), "words": words,
            "at": collected.get("collected_at") or "", **extra}


# ───────────────────────────────────────────────────────────────────────────── scan

#: How many of a source's tripwires (Lab 9 A: Mercury's flows, one a TCP port a scan touches,
#: `closed_loop.TRIPWIRE_PORTS`) must have taken a packet for it to be called a scan: ordinary
#: traffic touches one or two, a port scan most of them in seconds.
TRIPWIRE_NEED = 6
#: OpenFlow 1.3's counter value for "not supported" (all ones, 64 bits).
UNSUPPORTED_COUNT = (1 << 64) - 1


def _tripwire_scans(collected: dict, ctl: dict, sw: dict, conn: str, dh: str) -> list:
    """The scans Mercury's tripwires on switch *sw* show (Lab 9 A, the operator's go of
    2026-11-20 after the step-4 measurement): per source, the tripwires (`is_tripwire`) that
    have taken a packet since they were written; `TRIPWIRE_NEED` or more is a scan, of high
    confidence, its source the flows' own (never inferred)."""
    from modules.sdn.flow_intent import is_tripwire

    by_src = {}
    for f in sw.get("flows") or []:
        if not is_tripwire(f.get("cookie")):
            continue
        match = f.get("match") or {}
        src, port = _address(match, "src"), _dst_port(match)
        if src is None or port is None:
            continue
        entry = by_src.setdefault(src, {"set": [], "hit": []})
        entry["set"].append(f)
        # A switch that keeps no flow counters answers all ones (OpenFlow 1.3's "not
        # supported"): unknown, never a hit (the review of 94fa79c8, 7).
        count = int(f.get("packet_count") or 0)
        if 0 < count < UNSUPPORTED_COUNT:
            entry["hit"].append((port, f))
    out = []
    for src, e in sorted(by_src.items()):
        # Distinct ports, never flows (the review of 94fa79c8, 2): two flows of one port are
        # one port touched.
        ports = sorted({p for p, _f in e["hit"]}, key=_port_order)
        if len(ports) < TRIPWIRE_NEED:
            continue
        # The tripwires' destination is a subnet, never one host: the detection names no
        # target (a response's targets are host addresses), the subnet watched said beside.
        watched = len({_dst_port(f.get("match") or {}) for f in e["set"]})
        nets = sorted({str((f.get("match") or {}).get(k) or "") for f in e["set"]
                       for k in ("ipv4_dst", "ipv6_dst")} - {""})
        out.append(_detection(
            "scan", collected, ctl, sw, subject=("source", src),
            scope=flows_scope(conn, dh), source=src, targets=[],
            words=(f"{src} touched {len(ports)} of the {watched} ports Mercury's "
                   f"tripwires watch on switch {dh} ({conn}) toward {', '.join(nets)}, at or "
                   f"above {TRIPWIRE_NEED}: {', '.join(ports)}"),
            measurement={"what": "tripwire ports a source touched", "value": len(ports),
                         "unit": "ports", "of": watched, "ports": ports,
                         "watched": nets},
            threshold={"what": "the tripwire ports a scan touches", "value": TRIPWIRE_NEED,
                       "unit": "ports"},
            confidence="high",
            confidence_why=("Mercury's tripwires each watch one TCP port from this source; "
                            "ordinary traffic touches one or two, a scan most of them"),
            evidence=sorted(f.get("id") for _p, f in e["hit"] if f.get("id")),
            basis="tripwire"))
    return out


#: The least port a client's side of a session uses on the systems a host runs (Linux 32768,
#: Windows and macOS 49152): a destination port at or over it, sent by a host that is itself
#: being asked on a lower one, is an answer.
CLIENT_PORTS_FROM = 32768


def _asked(flows: list) -> set:
    """``{(who asks, who is asked)}`` over one switch's *flows*: a flow to a port under
    `CLIENT_PORTS_FROM`."""
    out = set()
    for f in flows:
        match = f.get("match") or {}
        number = (_dst_port(match) or "").partition("/")[2]
        src, dst = _address(match, "src"), _address(match, "dst")
        if src and dst and number.isdigit() and int(number) < CLIENT_PORTS_FROM:
            out.add((src, dst))
    return out


def _answers(port: str, src: str, dst, asked: set) -> bool:
    """Whether *src*'s flow to *dst*'s *port* carries a session's answers: the port a client's,
    and *dst* asking *src* on a server's port at the same time (C2169, BS6)."""
    number = port.partition("/")[2]
    return bool(dst) and number.isdigit() and int(number) >= CLIENT_PORTS_FROM \
        and (dst, src) in asked


def _probed(entry: dict, port: str, f: dict, dst, at) -> None:
    """Flow *f* of *entry*'s source to *dst*'s TCP *port*, kept as a probe of that host, or no
    longer one once it carries a session's packets (C4588; `benign.SESSION_PACKETS`)."""
    from modules.sdn.benign import SESSION_PACKETS

    if not dst or not port.startswith("tcp/"):
        return
    hosts = entry.setdefault("hosts", {}).setdefault(port, {})
    if int(f.get("packet_count") or 0) < SESSION_PACKETS:
        hosts[dst] = {"at": at, "id": f.get("id")}
    else:
        hosts.pop(dst, None)


def _sweep(entry: dict, collected: dict, held: tuple, need: int, window: int):
    """The detection of *entry*'s source probing at least *need* hosts on one TCP port within
    the window (C4588), or None. A monitoring server looks the same, so its confidence is
    lower and AUTO leaves it to a person (`modes._judged`)."""
    from modules.sdn.benign import SESSION_PACKETS

    swept = {port: hosts for port, hosts in (entry.get("hosts") or {}).items()
             if len(hosts) >= need}
    if not swept:
        return None
    ctl, sw = held
    most = max(len(hosts) for hosts in swept.values())
    ports = sorted(swept, key=_port_order)
    now_ids = {f.get("id") for f in sw.get("flows") or []}
    found = [dict(v, port=port, dst=dst) for port in ports
             for dst, v in sorted(swept[port].items())]
    return _detection(
        "scan", collected, ctl, sw, subject=("source", entry["source"]),
        scope=flows_scope(entry["connection"], entry["dpid_hex"]),
        source=entry["source"], targets=sorted({v["dst"] for v in found}),
        words=(f"{entry['source']} tried {', '.join(ports)} on {most} hosts on switch "
               f"{entry['dpid_hex']} ({entry['connection']}) in the last {window} s, each with "
               f"under {SESSION_PACKETS} packets, at or above the threshold of {need} "
               "(sdn_scan_ports): a sweep of hosts"),
        measurement={"what": "hosts probed on one port by one source", "value": most,
                     "unit": "hosts", "window_s": window, "ports": ports,
                     "in_this_collection": sum(v["id"] in now_ids for v in found)},
        threshold={"what": "the scan's hosts in its window, the same figure as its ports",
                   "value": need, "unit": "hosts", "window_s": window,
                   "setting": "sdn_scan_ports", "window_setting": "sdn_scan_window_seconds"},
        confidence="lower",
        confidence_why=("each host probed is a flow of its own, carrying too few packets for a "
                        "session; a monitoring server that checks many hosts looks the same"),
        evidence=sorted({v["id"] for v in found if v["id"]}), basis="hosts", sightings=found)


#: The sources a detection's words name one by one; the rest are counted there, and each is on
#: the detection (``sources``).
SOURCES_SAID = 5


def _shared(seen: dict, by_ports: dict, alone: set, collected: dict, need: int,
            window: int) -> list:
    """The scans of one host shared among several sources, each under the threshold by itself
    (C4589): at least *need* distinct TCP ports probed on it (`_probed`) over every source on
    the switch but those already a scan by themselves (*alone*, keys of *seen*). It names its
    sources and no one of them, so a person chooses whose traffic a response acts on."""
    from modules.sdn.benign import SESSION_PACKETS

    tried = {}
    for key, entry in seen.items():
        at = (entry["connection"], entry["dpid_hex"])
        if key in alone or at not in by_ports:
            continue
        for port, hosts in (entry.get("hosts") or {}).items():
            for dst, v in hosts.items():
                tried.setdefault(at + (dst,), []).append(
                    dict(v, port=port, dst=dst, src=entry["source"]))
    out = []
    for (conn, dh, dst), found in sorted(tried.items()):
        ports = sorted({v["port"] for v in found}, key=_port_order)
        sources = sorted({v["src"] for v in found})
        # Always two sources or more: one that reached this many ports is a scan *alone*.
        if len(ports) < need:
            continue
        ctl, sw = by_ports[(conn, dh)]
        now_ids = {f.get("id") for f in sw.get("flows") or []}
        named = ", ".join(sources[:SOURCES_SAID]) + (
            f" and {len(sources) - SOURCES_SAID} more" if len(sources) > SOURCES_SAID else "")
        out.append(_detection(
            "scan", collected, ctl, sw, subject=("target", dst), scope=flows_scope(conn, dh),
            source=None, sources=sources, targets=[dst],
            words=(f"{len(sources)} sources ({named}) tried {len(ports)} distinct TCP ports on "
                   f"{dst} between them on switch {dh} ({conn}) in the last {window} s, each "
                   f"with under {SESSION_PACKETS} packets, at or above the threshold of {need} "
                   "(sdn_scan_ports), and none of them alone: a scan shared among sources"),
            measurement={"what": "distinct TCP ports probed on one host by every source",
                         "value": len(ports), "unit": "ports", "window_s": window,
                         "ports": ports, "sources": len(sources),
                         "in_this_collection": len({v["port"] for v in found
                                                    if v["id"] in now_ids})},
            threshold={"what": "the scan's ports in its window", "value": need,
                       "unit": "ports", "window_s": window, "setting": "sdn_scan_ports",
                       "window_setting": "sdn_scan_window_seconds"},
            confidence="lower",
            confidence_why=("each port tried is a flow of its own, carrying too few packets for "
                            "a session; a server that gives each client a port of its own (an "
                            "FTP server's data connections) looks the same"),
            evidence=sorted({v["id"] for v in found if v["id"]}), basis="target",
            sightings=found))
    return out


def scan(collected: dict, values: dict, seen: dict = None, topo: dict = None) -> dict:
    """The scan rule over one collection: ``{"detections", "judged", "seen", "notes"}``.
    *values* the thresholds (`thresholds`' ``values``); *seen* the sightings kept from earlier
    collections (``{key: {"connection", "dpid_hex", "source", "ports": {port: {"at", "id",
    "dst"}}, "hosts": {port: {dst: {"at", "id"}}}}}``), answered updated and pruned to the window; *topo* the controllers' stored
    topology (`topology.stored`), where a fallback's port names its source when its flows name
    none (`port_source`); None names none from it."""
    from modules.sdn.flow_intent import is_tripwire

    at = _epoch(collected.get("collected_at"))
    need, window = values["sdn_scan_ports"], values["sdn_scan_window_seconds"]
    pps = values["sdn_scan_fallback_pps"]
    max_mean = values.get("sdn_flood_max_mean_bytes", THRESHOLDS["sdn_flood_max_mean_bytes"])
    seen = copy.deepcopy(seen or {})
    detections, judged, notes = [], set(), []
    by_ports = {}
    for ctl, sw in _switches(collected):
        conn, dh = ctl.get("connection") or "", sw["dpid_hex"]
        detections += _tripwire_scans(collected, ctl, sw, conn, dh)
        cov = sw.get("coverage")
        if cov and cov.get("scan_by_ports"):
            judged.add(flows_scope(conn, dh))
            by_ports[(conn, dh)] = (ctl, sw)
            unsourced, asked, answering = 0, _asked(sw.get("flows") or []), collections.Counter()
            for f in sw.get("flows") or []:
                if is_tripwire(f.get("cookie")):
                    continue                # Mercury's own probe, judged apart below
                match = f.get("match") or {}
                port = _dst_port(match)
                if port is None:
                    continue
                src = _address(match, "src")
                if src is None:
                    unsourced += 1
                    continue
                # A server answers each client session on a port of its own, so a busy one
                # reaches as many ports as a scan (C2169): its answers are not counted.
                if _answers(port, src, _address(match, "dst"), asked):
                    answering[src] += 1
                    continue
                entry = seen.setdefault(f"{conn}|{dh}|{src}", {
                    "connection": conn, "dpid_hex": dh, "source": src, "ports": {}})
                entry["ports"][port] = {"at": at, "id": f.get("id"),
                                        "dst": _address(match, "dst")}
                _probed(entry, port, f, _address(match, "dst"), at)
            notes += [f"{src}'s {n} flows on {dh} ({conn}) to its clients' own ports are "
                      "answers, not a scan's, and were not counted"
                      for src, n in answering.items() if n >= need]
            if unsourced:
                notes.append(f"{unsourced} L4 flow(s) on {dh} ({conn}) name no single source "
                             "address and were not counted")
            continue
        # The fallback: the flows cannot show destination ports.
        why = (cov["words"] if cov else
               "this switch's flows could not be read, so destination ports cannot be counted")
        for p in sw.get("ports") or []:
            if "rx_pps" not in p:
                continue
            judged.add(p["id"])
            if p["rx_pps"] < pps:
                continue
            # A scan's packets are small (C4167, measured on the Lab 9 hardware 2026-11-20:
            # nmap's SYNs 58 B a packet at 251 pps; iperf3 at 5 Mbit/s about 1,500 B at about
            # 430 pps on the physical link): a port whose packets average over the flood's
            # size (`sdn_flood_max_mean_bytes`, 200 B) is not a High packet rate, said; a large
            # stream held 30 s is the flood rule's to watch (C2313). A port whose bytes were
            # not read is judged by its rate alone, as before.
            mean = _port_mean(p)
            if mean is not None and mean > max_mean:
                notes.append(f"port {p['port_no']} of switch {dh} ({conn}) received "
                             f"{p['rx_pps']:g} packets a second averaging {mean:,.0f} B, over "
                             f"{max_mean:g} B (sdn_flood_max_mean_bytes): large packets are no "
                             "scan's, so it is not a High packet rate")
                continue
            entering = _entering(sw, p["port_no"])
            source, _sources, named = _port_detection_source(entering, topo, conn, sw["dpid"],
                                                             p["port_no"])
            # High packet rate (board S-HR, C2238): a rate alone names no threat. On these
            # flows it is a flood's first seconds (F3, F6) as often as anything; it is watched,
            # never answered, and joins the flood rule's incident when that fires.
            detections.append(_detection(
                "high_rate", collected, ctl, sw, subject=("port", p["port_no"]), scope=p["id"],
                port=p["port_no"], source=source,
                **_dst_hosts_of(entering, topo, conn),
                words=(f"port {p['port_no']} of switch {dh} ({conn}) received {p['rx_pps']:g} "
                       f"packets a second over {sw['sample'].get('elapsed_s')} s, at or above "
                       f"the high packet rate threshold of {pps:g} (sdn_scan_fallback_pps); "
                       "lower confidence, not called a scan or a flood: " + why),
                measurement={"what": "packets received a second", "value": p["rx_pps"],
                             "unit": "pps", "sample_s": sw["sample"].get("elapsed_s")},
                threshold={"what": "the high packet rate threshold", "value": pps,
                           "unit": "pps", "setting": "sdn_scan_fallback_pps"},
                confidence="lower",
                confidence_why=(why + "; a rate alone cannot tell a scan from a flood's first "
                                "seconds or other heavy traffic"),
                evidence=[p["id"]] + [f["id"] for f in entering],
                basis="rate", **named))
    # Prune every sighting past the window, then count each source on the switches judged.
    alone = set()
    for key in list(seen):
        entry = seen[key]
        entry["ports"] = {k: v for k, v in entry["ports"].items()
                          if at is not None and at - v["at"] <= window}
        if not entry["ports"]:
            del seen[key]
            continue
        hosts = {port: {d: v for d, v in of.items() if at is not None and at - v["at"] <= window}
                 for port, of in (entry.get("hosts") or {}).items()}
        entry["hosts"] = {port: of for port, of in hosts.items() if of}
        held = by_ports.get((entry["connection"], entry["dpid_hex"]))
        if held is None:
            continue
        if len(entry["ports"]) < need:
            swept = _sweep(entry, collected, held, need, window)
            if swept:
                detections.append(swept)
                alone.add(key)
            continue
        alone.add(key)
        ctl, sw = held
        ports = entry["ports"]
        now_ids = {f.get("id") for f in sw.get("flows") or []}
        targets = sorted({v["dst"] for v in ports.values() if v["dst"]})
        detections.append(_detection(
            "scan", collected, ctl, sw, subject=("source", entry["source"]),
            scope=flows_scope(entry["connection"], entry["dpid_hex"]),
            source=entry["source"], targets=targets,
            words=(f"{entry['source']} reached {len(ports)} distinct destination ports on "
                   f"switch {entry['dpid_hex']} ({entry['connection']}) in the last {window} s, "
                   f"at or above the threshold of {need} (sdn_scan_ports)"),
            measurement={"what": "distinct destination ports from one source",
                         "value": len(ports), "unit": "ports", "window_s": window,
                         "in_this_collection": sum(v["id"] in now_ids for v in ports.values()),
                         "ports": sorted(ports, key=_port_order)},
            threshold={"what": "the scan's ports in its window", "value": need,
                       "unit": "ports", "window_s": window, "setting": "sdn_scan_ports",
                       "window_setting": "sdn_scan_window_seconds"},
            confidence="high",
            confidence_why=("this switch's flows match transport ports (L4), so each "
                            "destination port the source reached is a flow of its own"),
            evidence=sorted({v["id"] for v in ports.values() if v["id"]}),
            basis="ports",
            sightings=[dict(v, port=k) for k, v in sorted(ports.items(),
                                                          key=lambda kv: _port_order(kv[0]))]))
    # What no source is by itself, they may be between them on one host (C4589).
    detections += _shared(seen, by_ports, alone, collected, need, window)
    return {"detections": detections, "judged": judged, "seen": seen, "notes": notes}


def _port_order(port: str):
    proto, _, number = port.partition("/")
    return (proto, int(number) if number.isdigit() else 0, number)


def _entering(sw: dict, port_no) -> list:
    """The switch's flows matching traffic arriving on *port_no*, most packets first."""
    flows = [f for f in sw.get("flows") or [] if _in_port(f.get("match")) == port_no]
    return sorted(flows, key=lambda f: -(f.get("packet_count") or 0))


# ───────────────────────────────────────────────────────────────────────────── the baseline

def baseline_of(baseline: dict, port_id: str, at: float = None) -> tuple:
    """``(median packets a second or None, samples held)``: *port_id*'s baseline, None until
    it holds `BASELINE_READY` samples, or when it was last sampled past
    `BASELINE_STALE_SECONDS` before *at*."""
    entry = (baseline or {}).get(port_id)
    if not entry:
        return None, 0
    if at is not None and at - entry.get("at", 0) > BASELINE_STALE_SECONDS:
        return None, 0
    samples = entry.get("samples") or []
    if len(samples) < BASELINE_READY:
        return None, len(samples)
    return round(statistics.median(samples[-BASELINE_SAMPLES:]), 3), len(samples)


def update_baseline(baseline: dict, collected: dict, exclude=()) -> dict:
    """*baseline* with this collection's received rate added for every port it measured,
    but those in *exclude* (over their flood threshold), each kept to the last
    `BASELINE_SAMPLES`; a stale entry starts again, and one unsampled past staleness is
    dropped."""
    at = _epoch(collected.get("collected_at"))
    out = copy.deepcopy(baseline or {})
    for _ctl, sw in _switches(collected):
        for p in sw.get("ports") or []:
            if "rx_pps" not in p or p["id"] in exclude:
                continue
            entry = out.get(p["id"])
            if not entry or at - entry.get("at", 0) > BASELINE_STALE_SECONDS:
                entry = {"samples": []}
            entry["samples"] = (entry["samples"] + [p["rx_pps"]])[-BASELINE_SAMPLES:]
            entry["at"] = at
            out[p["id"]] = entry
    return {k: v for k, v in out.items() if at - v.get("at", 0) <= BASELINE_STALE_SECONDS}


# ───────────────────────────────────────────────────────────────────────────── flood

#: A transfer's shape (C2278, PHASE8_PLAN 17.9), each bound set wide of what RC-TCP measured
#: (one iperf session, 2026-11-01: the data one TCP flow at a mean packet of about
#: 44.7 kB, its ACKs returning at 66 B and about two-thirds of its packets): at most
#: TRANSFER_SESSIONS TCP sessions carrying TRANSFER_SHARE of the port's entering packets at a
#: mean of TRANSFER_DATA_BYTES or more, with a flow of the reverse pair on the same switch at
#: TRANSFER_ACK_BYTES or less and TRANSFER_ACK_SHARE or more of their packets.
TRANSFER_SESSIONS = 4
TRANSFER_SHARE = 0.9
TRANSFER_DATA_BYTES = 500
TRANSFER_ACK_BYTES = 100
TRANSFER_ACK_SHARE = 0.3


def _macs_hosts(topo, connection: str) -> dict:
    """``{mac: [addresses]}``: each host the controller's topology (*topo*) lists on
    *connection*, its MAC lower-case, its addresses canonical."""
    hosts = {}
    ctl = next((c for c in (topo or {}).get("controllers") or []
                if c.get("name") == connection), None) or {}
    for h in ctl.get("hosts") or []:
        mac = str(h.get("mac") or "").lower()
        for value in list(h.get("ipv4") or []) + list(h.get("ipv6") or []):
            try:
                addr = ipaddress.ip_address(str(value).strip())
            except ValueError:
                continue
            if not addr.is_unspecified and addr.compressed not in hosts.setdefault(mac, []):
                hosts[mac].append(addr.compressed)
    return hosts


def _targets(entering: list) -> list:
    """The destination addresses the flows *entering* a port name, sorted."""
    return sorted({a for f in entering for a in [_address(f.get("match"), "dst")] if a})


def dst_hosts(entering: list, topo, connection: str) -> list:
    """The addresses the controller's topology lists for the destination MACs of the flows
    *entering* a port that name no destination address (C2237: a flow matching MACs only names
    none, so a victim's replies could not be told from a source's traffic, and RC-ICMP named its
    victim a flood source), link-local left out (every interface has one); sorted. Kept on the
    detection for `mark_replies` and never sent to the classifier, as `link_sources` is: the
    topology's other hosts are not the port's own (the egress class sends only those)."""
    hosts = _macs_hosts(topo, connection)
    out = set()
    for f in entering:
        m = f.get("match") or {}
        if _address(m, "dst"):
            continue
        for a in hosts.get(str(m.get("eth_dst") or "").strip().lower(), []):
            if not ipaddress.ip_address(a).is_link_local:
                out.add(a)
    return sorted(out)


def _dst_hosts_of(entering: list, topo, connection: str) -> dict:
    """``{"dst_hosts": [...]}`` for a detection when `dst_hosts` names any, else ``{}``: a
    detection on flows naming their destinations carries no such field, as before."""
    hosts = dst_hosts(entering, topo, connection)
    return {"dst_hosts": hosts} if hosts else {}


def _ends(f: dict, hosts: dict) -> tuple:
    """``(sender, receiver)``: what flow *f*'s match names each end by, an address with its
    host's MAC, or a MAC with its host's addresses (`_macs_hosts`); empty sets for an end it
    does not name."""
    m = f.get("match") or {}
    by_addr = {a: mac for mac, addrs in hosts.items() for a in addrs}
    out = []
    for side in ("src", "dst"):
        names = set()
        addr = _address(m, side)
        if addr:
            names |= {addr} | ({by_addr[addr]} if addr in by_addr else set())
        mac = str(m.get(f"eth_{side}") or "").strip().lower()
        if mac and "/" not in mac:
            names |= {mac} | set(hosts.get(mac) or [])
        out.append(names)
    return tuple(out)


def _mean_bytes(flows: list):
    pkts = sum(f.get("packet_count") or 0 for f in flows)
    return (sum(f.get("byte_count") or 0 for f in flows) / pkts) if pkts else None


def _session(f: dict):
    """``(source, destination, tcp/<port>)`` for a TCP flow naming both addresses and a port (a
    match naming a TCP port is TCP's by OpenFlow's prerequisites, ``ip_proto`` 6)."""
    m = f.get("match") or {}
    src, dst = _address(m, "src"), _address(m, "dst")
    port = m.get("tcp_dst", m.get("tcp_src"))
    return (src, dst, f"tcp/{port}") if src and dst and port is not None else None


def _reverse(f: dict, g: dict, hosts: dict) -> bool:
    """Whether *g* carries *f*'s pair the other way."""
    fs, fd = _ends(f, hosts)
    gs, gd = _ends(g, hosts)
    return bool(fs & gd) and bool(fd & gs)


def transfer(sw: dict, port_no, topo, connection: str) -> dict:
    """The transfer's shape of the traffic entering *port_no* (C2278, PHASE8_PLAN 17.9), or
    None: ``{"side", "session", "words"}``, *side* ``data`` (the port receives the transfer's
    data: its TCP sessions, `TRANSFER_*`'s bounds, a reverse flow of ACKs on the switch) or
    ``acks`` (the port receives a transfer's ACKs: a small-packet flow carrying most of its
    packets, the reverse of a TCP session's data on the switch). A shape the flows cannot show
    (no TCP flow naming a port, or no reverse flow read) is None: judged as a flood is."""
    entering = _entering(sw, port_no)
    total = sum(f.get("packet_count") or 0 for f in entering)
    if not total:
        return None
    hosts = _macs_hosts(topo, connection)
    flows = sw.get("flows") or []
    sessions = [f for f in entering if _session(f)]
    data = sum(f.get("packet_count") or 0 for f in sessions)
    keys = list(dict.fromkeys(_session(f) for f in sessions))

    def acks_for(datas):
        need = TRANSFER_ACK_SHARE * sum(f.get("packet_count") or 0 for f in datas)
        back = [g for g in flows if g not in datas
                and any(_reverse(d, g, hosts) for d in datas)]
        mean = _mean_bytes(back)
        ok = back and mean is not None and mean <= TRANSFER_ACK_BYTES and \
            sum(g.get("packet_count") or 0 for g in back) >= need
        return back if ok else None

    if keys and len(keys) <= TRANSFER_SESSIONS and data >= TRANSFER_SHARE * total and \
            (_mean_bytes(sessions) or 0) >= TRANSFER_DATA_BYTES and acks_for(sessions):
        src, dst, port = keys[0]
        more = f" and {len(keys) - 1} more" if len(keys) > 1 else ""
        return {"side": "data", "session": keys[0],
                "words": (f"one TCP session from {src} to {dst} {port}{more} with its ACKs "
                          f"returning, at a mean of {_mean_bytes(sessions):,.0f} B a packet: "
                          "a transfer's shape, not a flood's")}
    top = entering[0]
    if (top.get("packet_count") or 0) >= TRANSFER_SHARE * total and \
            (_mean_bytes([top]) or TRANSFER_ACK_BYTES + 1) <= TRANSFER_ACK_BYTES:
        datas = [f for f in flows if _session(f) and _reverse(top, f, hosts)
                 and (_mean_bytes([f]) or 0) >= TRANSFER_DATA_BYTES
                 and (top.get("packet_count") or 0) >= TRANSFER_ACK_SHARE *
                 (f.get("packet_count") or 0)]
        if datas:
            src, dst, port = _session(datas[0])
            return {"side": "acks", "session": _session(datas[0]),
                    "words": (f"the ACKs of a TCP session from {src} to {dst} {port}, at a "
                              f"mean of {_mean_bytes([top]):,.0f} B a packet: a transfer's "
                              "shape, not a flood's")}
    return None


def flood(collected: dict, baseline: dict, values: dict, over: dict = None,
          topo: dict = None) -> dict:
    """The flood rule over one collection: ``{"detections", "judged", "over", "pending",
    "no_baseline"}``. *baseline* the earlier collections' (`baseline_of`); *over* each port
    over its threshold and since when (epoch), answered updated; *topo* the controllers' stored
    topology (`topology.stored`), where the port names its source when its flows name none
    (`port_source`); None names none from it."""
    at = _epoch(collected.get("collected_at"))
    factor, window = values["sdn_flood_factor"], values["sdn_flood_window_seconds"]
    max_mean = values.get("sdn_flood_max_mean_bytes", THRESHOLDS["sdn_flood_max_mean_bytes"])
    over = dict(over or {})
    detections, judged, pending, no_baseline = [], set(), [], []
    large = []     # held candidates of large packets, judged together after every port
    for ctl, sw in _switches(collected):
        conn, dh = ctl.get("connection") or "", sw["dpid_hex"]
        for p in sw.get("ports") or []:
            if "rx_pps" not in p:
                continue
            pid, rate = p["id"], p["rx_pps"]
            judged.add(pid)
            median, samples = baseline_of(baseline, pid, at)
            if median is None:
                over.pop(pid, None)
                no_baseline.append({"port": pid, "samples": samples, "needed": BASELINE_READY,
                                    "words": f"no baseline yet ({samples} of {BASELINE_READY} "
                                             "earlier collections)"})
                continue
            limit = round(factor * max(median, BASELINE_FLOOR_PPS), 3)
            if rate < limit:
                over.pop(pid, None)
                continue
            since = over.setdefault(pid, at)
            held = round(at - since, 3)
            measured = {"what": "packets received a second", "value": rate, "unit": "pps",
                        "sample_s": sw["sample"].get("elapsed_s"), "held_s": held,
                        "since": _iso(since)}
            limit_said = {"what": "the factor times the port's baseline", "value": limit,
                          "unit": "pps", "factor": factor, "baseline_pps": median,
                          "baseline_samples": min(samples, BASELINE_SAMPLES),
                          "floor_pps": BASELINE_FLOOR_PPS, "window_s": window,
                          "setting": "sdn_flood_factor",
                          "window_setting": "sdn_flood_window_seconds"}
            if held < window:
                pending.append({"port": pid, "measurement": measured, "threshold": limit_said,
                                "words": f"over its threshold for {held:g} s of {window} s"})
                continue
            entering = _entering(sw, p["port_no"])
            source, sources, named = _port_detection_source(entering, topo, conn, sw["dpid"],
                                                            p["port_no"])
            shape = transfer(sw, p["port_no"], topo, conn)
            if shape is not None:
                # A transfer's shape (C2278, PHASE8_PLAN 17.9): a rate with a session's data
                # and its ACKs is not a flood's evidence. Watched as High packet rate, never
                # classified or proposed (`WATCH_ONLY`), its words saying why.
                detections.append(_detection(
                    "high_rate", collected, ctl, sw, subject=("port", p["port_no"]), scope=pid,
                    port=p["port_no"], source=source if shape["side"] == "data" else None,
                    words=(f"port {p['port_no']} of switch {dh} ({conn}) received {rate:g} "
                           f"packets a second, at or above {factor:g}x its baseline "
                           f"({limit:g}) for {held:g} s, not called a flood: "
                           + shape["words"]),
                    measurement=measured, threshold=limit_said, confidence="lower",
                    confidence_why=("a transfer's shape in the flows: " + shape["words"]),
                    evidence=[pid] + [f["id"] for f in entering], basis="transfer",
                    since=since, transfer=shape,
                    **(named if shape["side"] == "data" else {})))
                continue
            words = (f"port {p['port_no']} of switch {dh} ({conn}) received {rate:g} packets "
                     f"a second, at or above {factor:g}x its baseline of {median:g} "
                     f"({limit:g}), for {held:g} s since {_iso(since)} (the window is "
                     f"{window} s)")
            flood_kw = dict(
                subject=("port", p["port_no"]), scope=pid, port=p["port_no"], source=source,
                targets=_targets(entering), **_dst_hosts_of(entering, topo, conn),
                measurement=measured, threshold=limit_said, confidence="high",
                confidence_why=("the port's own counters, read twice a stated interval apart, "
                                "against its own earlier collections"),
                evidence=[pid] + [f["id"] for f in entering], basis="rate", since=since,
                sources=sources, **named)
            mean = _port_mean(p)
            if mean is not None and mean > max_mean:
                large.append({"ctl": ctl, "sw": sw, "words": words, "kw": flood_kw,
                              "mean": mean, "rate": rate})
                continue
            detections.append(_detection("flood", collected, ctl, sw, words=words,
                                         **flood_kw))
    detections += _large_packets(collected, large, max_mean)
    return {"detections": detections, "judged": judged, "over": over, "pending": pending,
            "no_baseline": no_baseline}


def _port_mean(p: dict):
    """A port's mean received packet, bytes (its byte rate over its packet rate), or None
    when either rate was not read."""
    pps, bps = p.get("rx_pps"), p.get("rx_bytes_per_s")
    return (bps / pps) if pps and bps is not None else None


def _large_packets(collected: dict, large: list, max_mean) -> list:
    """The held candidates whose packets average over *max_mean* bytes (C2313): those sending
    to one host from ATTACK_SOURCES or more named sources are floods, one attack on the host's
    total; every other is High packet rate, basis ``large_packets``, watched with no response
    proposed (a large-packet flood is left to a person)."""
    by_host = collections.defaultdict(list)
    for c in large:
        d = c["kw"]
        for host in sorted({_canon_addr(t) for t in list(d.get("targets") or [])
                            + list(d.get("dst_hosts") or [])} - {""}):
            by_host[host].append(c)
    attacked = {}
    for host, members in by_host.items():
        # Each named source counted once, at its own port: where it enters, not each link.
        first = {}
        for c in members:
            src = c["kw"].get("source")
            if src and src not in first:
                first[src] = c
        if len(first) >= ATTACK_SOURCES:
            total = sum(c["rate"] for c in first.values())
            bits = sum(c["rate"] * c["mean"] * 8 for c in first.values())
            for c in members:
                attacked.setdefault(id(c), (host, sorted(first), total, bits))
    out = []
    for c in large:
        sw, d = c["sw"], c["kw"]
        if id(c) in attacked:
            host, srcs, total, bits = attacked[id(c)]
            out.append(_detection(
                "flood", collected, c["ctl"], sw,
                words=(c["words"] + f"; its packets average {c['mean']:,.0f} B, but "
                       f"{len(srcs)} sources ({', '.join(srcs)}) send to {host}, "
                       f"{total:,.0f} packets a second and about {bits / 1e6:,.1f} Mb/s in "
                       "all: judged as one attack on that host"),
                attack_sources=srcs, attack_host=host, **d))
            continue
        out.append(_detection(
            "high_rate", collected, c["ctl"], sw,
            **dict(d, basis="large_packets", confidence="lower",
                   confidence_why=(f"its packets average {c['mean']:,.0f} B, over the "
                                   f"flood's {max_mean:g} B: one large-packet stream, which "
                                   "a rate alone does not show to be an attack")),
            words=(c["words"] + f", not called a flood: its packets average "
                   f"{c['mean']:,.0f} B, over the flood's {max_mean:g} B "
                   "(sdn_flood_max_mean_bytes), and no other source sends to the same host; "
                   "a large-packet flood is left to a person")))
    return out


#: How many times larger one side's mean packet is than the other's before it is called the
#: sender of a two-way pair: a bulk TCP transfer's data against its ACKs is far past it
#: (BF1 to BF3, 2026-10-29: about 15 Gbit/s each way of data against small ACKs), an ICMP
#: flood's requests against its replies (F3: the same size) never reaches it.
SENDER_SIZE_RATIO = 3.0


def _mean_packet(collected: dict, d: dict):
    """*d*'s port's mean received packet, bytes (its byte rate over its packet rate), or None
    when the port or either rate is not in the collection."""
    for ctl, sw in _switches(collected):
        if (ctl.get("connection") or "") != d.get("connection") or \
                sw.get("dpid_hex") != d.get("dpid_hex"):
            continue
        for p in sw.get("ports") or []:
            if p.get("port_no") == d.get("port"):
                pps, bps = p.get("rx_pps"), p.get("rx_bytes_per_s")
                return (bps / pps) if pps and bps is not None else None
    return None


def _destinations(d: dict) -> set:
    """Where detection *d*'s traffic goes: the addresses its flows name (``targets``), and those
    the topology lists for its MAC-only flows' destinations (``dst_hosts``, C2237)."""
    return {_canon_addr(t) for t in list(d.get("targets") or []) + list(d.get("dst_hosts") or [])}


def mark_replies(detections: list, collected: dict, waiting=()) -> list:
    """*detections* with each rate detection whose source is the DESTINATION of another
    rate detection's traffic (a different source) marked as replying, never a source (C2237:
    F3's victim named as the source of its echo replies, BF1 to BF3's receivers of their ACKs,
    each with a rate limit proposed against it). A marked detection keeps its evidence; its
    ``source`` and ``sources`` are emptied, the addresses kept as ``replying_hosts``, and
    ``replying_to`` names the sender and why. In a two-way pair the side whose mean received
    packet is at least SENDER_SIZE_RATIO times the other's is the sender and stays a source;
    otherwise neither side is named a source, and a person decides from the evidence.

    A scan Mercury's tripwires confirmed is answered by `scan_replies` over both of its
    candidate populations at once: this pass's rate detections and *waiting*, the flood
    incidents awaiting a person (``[(source, detection, window_s)]``, the loop's; C4195). Its
    decision rides on the scan detection as ``scan_replies`` (``{"taken", "unsure"}``, host
    addresses), which `loop._replies_to` reads, so the two populations are counted once; a
    candidate of this pass whose host is unsure keeps its source and carries
    ``scan_target_unsure``, and no response is proposed against it (C4196)."""
    rate = [d for d in detections if d.get("basis") == "rate" and d.get("source")]
    marks = {}
    for d in rate:
        src = _canon_addr(d["source"])
        for o in rate:
            if o is d or _canon_addr(o["source"]) == src:
                continue
            if src not in _destinations(o):
                continue
            mutual = _canon_addr(o["source"]) in _destinations(d)
            mine, theirs = _mean_packet(collected, d), _mean_packet(collected, o)
            if mutual and mine and theirs and mine >= SENDER_SIZE_RATIO * theirs:
                continue                                   # d is the pair's sender
            # A two-way pair whose sizes do not name the sender: neither side is a source.
            neither = mutual and not (mine and theirs and theirs >= SENDER_SIZE_RATIO * mine)
            where = (f"{o.get('rule')} on switch {o.get('dpid_hex')} port {o.get('port')}")
            marks[id(d)] = {
                "source": o["source"], "rule": o.get("rule"), "port": o.get("port"),
                "dpid_hex": o.get("dpid_hex"), "neither": neither,
                "words": ((f"{d['source']} and {o['source']} are each other's destination "
                           f"({where}) and their packet sizes do not say which one sends, so "
                           "neither is named a source: one is replying to the other, and a "
                           "person decides which from the evidence") if neither else
                          (f"{d['source']} is the destination of {o['source']}'s traffic "
                           f"({where}): what its port sends is its replies")) +
                ". Mercury proposes no response against a flood's destination"}
            break
    # A scan Mercury's tripwires confirmed names no destination host (only the subnet it
    # watched), so its target's replies pair with nothing above (the Lab 9 hardware,
    # 2026-11-20: the scan target's RSTs to the scanner, 250 pps at 54 B, opened its own Flood
    # incident): `scan_replied` marks them.
    scans = [s for s in detections
             if s.get("rule") == "scan" and s.get("basis") == "tripwire" and s.get("source")]
    found = []
    for d in [x for x in rate if id(x) not in marks] if scans else []:
        s = scan_replied(d, scans, _mean_packet(collected, d), peers=rate)
        if s is not None:
            found.append((d, s))
    # Each scan's replies decided once, over this pass's candidates and the floods already
    # waiting as incidents (C4195): `scan_replies`.
    unsure, decided = {}, {}
    keys = {d.get("key") for d in rate}
    for s in scans:
        scanner = _canon_addr(s["source"])
        # The scanner's candidates on every switch that saw its scan, so each sighting of it
        # carries one decision.
        mine = [d for d, of in found if _canon_addr(of["source"]) == scanner]
        theirs = [(who, w, win) for who, w, win in waiting or () if w.get("key") not in keys]
        floods = ([p for p in rate if _canon_addr(p["source"]) == scanner
                   and p.get("rule") == "flood"]
                  + [w for who, w, _win in waiting or () if _canon_addr(who) == scanner])
        # The hosts this pass already marked replying to the scanner's own traffic (C2237):
        # the scan's target accounted for, and its waiting card closes into the scan (the
        # device-write review of the C4195 and C4196 patch, 2026-11-24, findings 1 and 2).
        replying = {_canon_addr(d["source"]) for d in rate
                    if id(d) in marks and _canon_addr(marks[id(d)]["source"]) == scanner}
        got = scan_replies(s, mine, theirs, floods,
                           own=[p for p in rate if _canon_addr(p["source"]) == scanner],
                           replying=replying)
        decided[id(s)] = got
        # Every sighting of a host decided, whichever switch's the incident chooses: an unsure
        # host's carries it (the first device-write review of this change, finding 3), and a
        # taken host's is marked its replies, the sighting `scan_replied` could not read too
        # (the second review, N3); a sighting already marked replying keeps its mark. A host
        # neither is a mirror told from the target (C4196), its own.
        for d in rate:
            host = _canon_addr(d["source"])
            if id(d) in marks or id(d) in unsure:
                continue
            if host in got["unsure"]:
                unsure[id(d)] = {"source": s["source"], "hosts": got["unsure"],
                                 "words": _unsure_words(d["source"], s["source"],
                                                        got["unsure"])}
                continue
            if host not in got["taken"]:
                continue
            marks[id(d)] = {
                "source": s["source"], "rule": "scan", "port": s.get("port"),
                "dpid_hex": s.get("dpid_hex"), "neither": False,
                "words": (f"{d['source']} is in the subnet {s['source']}'s scan was watched in "
                          f"by Mercury's tripwires, its packets small, so what its port sends "
                          f"is its replies to the scan's probes. Mercury proposes no response "
                          "against a scan's target")}
    out = []
    for d in detections:
        if id(d) in decided:
            out.append(dict(d, scan_replies=decided[id(d)]))
            continue
        if id(d) in unsure:
            out.append(dict(d, scan_target_unsure=unsure[id(d)],
                            words=f"{d.get('words', '')}; {unsure[id(d)]['words']}"))
            continue
        m = marks.get(id(d))
        if m is None:
            out.append(d)
            continue
        out.append(dict(d, source=None, sources=[], replying_hosts=_sources_of(d),
                        replying_to=m, words=f"{d.get('words', '')}; {m['words']}"))
    return out


#: How far a target's reply rate may be from its scanner's own before they are not called
#: one exchange (a target answers each probe once, an RST or a SYN-ACK).
REPLY_RATE_RATIO = 2.0


def _rate_of(d: dict):
    v = (d.get("measurement") or {}).get("value")
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0         else None


def mirrors(reply_pps, scanner_pps) -> bool:
    """Whether a reply rate mirrors its scanner's: each within `REPLY_RATE_RATIO` of the other."""
    if not reply_pps or not scanner_pps:
        return False
    return 1 / REPLY_RATE_RATIO <= reply_pps / scanner_pps <= REPLY_RATE_RATIO


def scan_replied(d: dict, scans: list, mean, max_mean: float = None, peers=()):
    """The scan among *scans* (Mercury's tripwires confirmed each) that rate detection *d* is
    the replies to, or None: *d*'s source is not the scanner, lies in a subnet the scan's
    tripwires watched (its ``measurement.watched``), sends small packets (*mean*, its port's
    mean received packet, at most the flood's size, `sdn_flood_max_mean_bytes`; unread: None,
    never taken as replies), and its destinations include the scanner, where its flows or the
    topology name any. Where they name none, the scanner's own rate detection among *peers*
    (the same pass's) must be there, its rate mirroring *d*'s (`mirrors`): a target answers
    each probe once, and a second host of the subnet flooding at its own rate is its own (the
    review of 37e377db, 1). A flood from that subnet to another host is no reply."""
    max_mean = THRESHOLDS["sdn_flood_max_mean_bytes"] if max_mean is None else max_mean
    src = _canon_addr(d.get("source"))
    if not src or mean is None or mean > max_mean:
        return None
    try:
        addr = ipaddress.ip_address(src)
    except ValueError:
        return None
    dests = _destinations(d) - {""}
    for s in scans:
        scanner = _canon_addr(s.get("source"))
        if not scanner or scanner == src or (dests and scanner not in dests):
            continue
        if not dests and not any(_canon_addr(p.get("source")) == scanner
                                 and mirrors(_rate_of(d), _rate_of(p)) for p in peers):
            continue
        if _in_watched(addr, s):
            return s
    return None


def _unsure_words(host, scanner, hosts) -> str:
    """Why *host* (one of *hosts*) may be the target of *scanner*'s scan (`scan_replies`)."""
    others = [h for h in hosts if h != _canon_addr(host)]
    beside = f", nor told from {', '.join(others)} beside it" if others else ""
    return (f"{host} may be the target of {scanner}'s scan: it is in the subnet the scan's "
            "tripwires watched and sends small packets at the scanner's own rate, its "
            f"destinations unnamed, and nothing names it or another host as the target{beside}; "
            "so it is not taken as the scan's replies and no response is proposed against it: "
            "a person decides from the evidence")


def _watched_host(host: str, scan: dict) -> bool:
    """Whether *host*, an address in any spelling, lies in a subnet *scan*'s tripwires
    watched; a value that is no address does not."""
    try:
        return _in_watched(ipaddress.ip_address(str(host)), scan)
    except ValueError:
        return False


def _in_watched(addr, scan: dict) -> bool:
    """Whether address *addr* lies in a subnet *scan*'s tripwires watched."""
    nets = []
    for n in (scan.get("measurement") or {}).get("watched") or []:
        try:
            nets.append(ipaddress.ip_network(str(n), strict=False))
        except ValueError:
            continue
    return any(addr.version == n.version and addr in n for n in nets)


def waiting_replied(who: str, d: dict, window_s, scan: dict, floods: list):
    """Whether the flood *d* from *who*, awaiting a person as its own incident (*window_s* its
    window), is the replies to the confirmed *scan*, judged alone: None when it is not; else
    whether its destinations are named. It is when *who* is not the scanner and lies in a
    subnet the scan's tripwires watched, its destinations include the scanner where named
    (where unnamed, its rate mirroring one of the scanner's own *floods*, `mirrors`), and it
    began within its window of one of those floods (the scanner's traffic and its target's
    replies begin together; a flood that did not is its own). Whether it is taken is
    `scan_replies`'."""
    src, scanner = _canon_addr(who), _canon_addr(scan.get("source"))
    began = [_epoch((f.get("measurement") or {}).get("since")) for f in floods]
    began = [b for b in began if b is not None]
    if not src or src == scanner or not began:
        return None
    try:
        addr = ipaddress.ip_address(src)
    except ValueError:
        return None
    if not _in_watched(addr, scan):
        return None
    dests = _destinations(d) - {""}
    if dests and scanner not in dests:
        return None
    # Destinations unnamed: its rate must mirror one of the scanner's own floods (the review
    # of 37e377db, 1), so a second host of the subnet flooding is its own.
    if not dests and not any(mirrors(_rate_of(d), _rate_of(f)) for f in floods):
        return None
    since = _epoch((d.get("measurement") or {}).get("since"))
    window = int(window_s or 0)
    if since is None or not any(abs(since - b) <= window for b in began):
        return None
    return bool(dests)


def scan_replies(scan: dict, mine: list, theirs: list, floods: list, own=(),
                 replying=()) -> dict:
    """Which hosts' traffic is the replies to the confirmed *scan*, decided once over both of
    its candidate populations (C4195): *mine*, this pass's rate detections `scan_replied`
    named its replies, and *theirs*, the floods awaiting a person as their own incidents
    (``[(source, detection, window_s)]``, each judged by `waiting_replied` against the
    scanner's *floods*); *replying* the hosts this pass already marked replying to the
    scanner's own traffic (`mark_replies`' C2237 pairing). ``{"taken", "unsure"}``, sorted
    host addresses.

    A host whose destinations name the scanner is taken, and so is each of *replying* (its
    waiting card closes into the scan). One whose destinations are unnamed is told by the
    scan's own destinations, those the scanner's own traffic names (*own* and *floods*,
    `_destinations`; C4196): a host among them is its target and taken. One not among them
    mirrors the scan beside it, and is its own, answered as any is, only once the scan's
    target is accounted for among those destinations (a host of them taken, or one of
    *replying*; never a host whose own flows name the scanner, which shows only that the
    scanner reaches hosts its flows do not name: the second review, N1):
    the scanner's named destinations are never its whole set (`targets` only its IP-matched
    flows', `dst_hosts` only the MACs the topology lists), so otherwise it may be the target
    and is ``unsure`` (the device-write review of the C4195 and C4196 patch, 2026-11-24,
    finding 1). Where the scanner's traffic names no destination, a scan of one host has one
    target: one such host is taken, and where two or more mirror the scan (the review of
    7437d140) none is taken and each is ``unsure``. No response is proposed against an
    unsure host, since it may be the scan's target and nothing says which (the review of
    6f023dc3, 2)."""
    named, unnamed = set(), set()
    for d in mine:
        host = _canon_addr(d.get("source"))
        (named if _destinations(d) - {""} else unnamed).add(host)
    for who, d, window_s in theirs:
        got = waiting_replied(who, d, window_s, scan, floods)
        if got is not None:
            (named if got else unnamed).add(_canon_addr(who))
    unnamed -= named
    scanned = set()
    for x in list(own) + list(floods):
        scanned |= _destinations(x) - {""}
    # Only a host of the watched subnet can be the scan's target: one elsewhere replying to the
    # scanner's other traffic (a resolver) accounts for nothing.
    replying = {h for h in (_canon_addr(x) for x in replying) if _watched_host(h, scan)}
    unnamed -= replying
    taken, unsure = named | replying, set()
    if scanned:
        told = unnamed & scanned                         # its target
        taken |= told
        if not (told or (replying & scanned)):
            unsure = unnamed - scanned                   # its target not accounted for
    elif len(unnamed) <= 1:
        taken |= unnamed
    else:
        unsure = unnamed
    return {"taken": sorted(taken - {""}), "unsure": sorted(unsure - {""})}


def _canon_addr(value) -> str:
    try:
        return ipaddress.ip_address(str(value).strip()).compressed
    except ValueError:
        return str(value or "").strip().lower()


def _sources_of(d: dict) -> list:
    return list(dict.fromkeys(s for s in [d.get("source")] + list(d.get("sources") or []) if s))


# ───────────────────────────────────────────────────────────────────────────── unauthorised

def unauthorised(collected: dict, intent: dict, now: float = None, topo: dict = None,
                 external=None) -> dict:
    """The unauthorised-flow rule: ``{"detections", "judged", "error"}``, each flow
    `flow_intent.classify` calls unauthorised on a switch whose table was read; *intent*
    `flow_intent.intent`'s answer. An unreadable intent judges nothing, and says so. *topo* the
    controllers' stored topology, whose hosts bind an IP-only destination to its MAC in the
    flow's effect (`flow_intent.bindings_of`); None binds nothing. *external*: the declared
    external flow owners (`protected.external_for_network`'s ``owners``, C3930), whose flows
    are theirs and never detected."""
    from modules.sdn import flow_intent

    if (intent or {}).get("state") != "ok":
        return {"detections": [], "judged": set(),
                "error": ("the flow intent could not be read "
                          f"({(intent or {}).get('error') or 'no answer'}), so no flow was "
                          "judged authorised or not")}
    detections, judged = [], set()
    for ctl, sw in _switches(collected):
        if sw.get("active_flows") is None:
            continue
        conn, dh = ctl.get("connection") or "", sw["dpid_hex"]
        judged.add(flows_scope(conn, dh))
        connection = {"name": conn, "own_cookies": ctl.get("own_cookies") or []}
        got = flow_intent.classify(sw.get("flows") or [], connection, intent,
                                   read_switches=[sw["dpid"]], now=now, external=external)
        records = len([r for r in intent.get("flows") or [] if r.get("connection") == conn])
        for f in got["flows"]:
            if f["owner"] != "unauthorised":
                continue
            match = f.get("match") or {}
            moved = [displaced_piece(conn, dh, r)
                     for r in flow_intent.displaced(f, got["records"])]
            effect = flow_intent.effect(f, got["flows"], moved,
                                        bindings=flow_intent.bindings_of(topo, conn))
            detections.append(_detection(
                "unauthorised_flow", collected, ctl, sw, subject=("flow", f["id"]),
                scope=flows_scope(conn, dh), source=_address(match, "src"),
                targets=[a for a in [_address(match, "dst")] if a],
                port=_in_port(match) if "in_port" in match else None,
                words=(f"a flow on switch {dh} ({conn}), cookie "
                       f"{flow_intent.cookie_hex(f.get('cookie'))}, priority "
                       f"{f.get('priority')}, actions {flow_intent.action_words(f.get('actions'))}"
                       f": unauthorised, {f['words']}; it {effect['words']}"),
                measurement={"what": "the flow's owner (flow_intent.classify)",
                             "value": "unauthorised",
                             "cookie": flow_intent.cookie_hex(f.get("cookie")),
                             "why": f["words"]},
                threshold={"what": "an authorised flow's cookie: recorded as Mercury's on this "
                                   "connection, or declared as the controller application's own",
                           "recorded": records,
                           "own_cookies": [flow_intent.cookie_hex(c)
                                           for c in connection["own_cookies"]]},
                confidence="high",
                confidence_why="the flow's cookie against Mercury's records and the "
                               "connection's declared cookies, the switch's table read whole",
                evidence=[f["id"]] + [p["id"] for p in moved], basis="intent",
                effect=effect, displaced=moved))
    return {"detections": detections, "judged": judged, "error": ""}


def displaced_piece(connection: str, dpid_hex: str, record: dict) -> dict:
    """A Mercury flow an unauthorised flow displaced (`flow_intent.displaced`, C2004) as an
    evidence piece of its own: its id (``intent:<connection>:<dpid hex>:<cookie>``: the flow
    intent's record, never the switch's flow id, which the unauthorised flow now holds), what it
    was (cookie, table, priority, match, actions, timeouts), when it was installed and the
    response that installed it, where the record says (its kind, action, risk and operation;
    never who)."""
    from modules.sdn import flow_intent

    cookie = flow_intent.cookie_hex(record.get("cookie"))
    response = record.get("response") or {}
    return {"kind": "displaced_flow", "id": f"intent:{connection}:{dpid_hex}:{cookie}",
            "cookie": cookie, "table_id": record.get("table_id"),
            "priority": record.get("priority"), "match": record.get("match") or {},
            "actions": record.get("actions") or [],
            "actions_words": flow_intent.action_words(record.get("actions")),
            "idle_timeout": record.get("idle_timeout"),
            "hard_timeout": record.get("hard_timeout"),
            "installed_at": record.get("installed_at"), "state": record.get("state"),
            "response": {k: response[k] for k in ("kind", "action", "risk", "operation")
                         if response.get(k) not in (None, "")},
            "words": "Mercury's flow, recorded as installed at the unauthorised flow's place (the "
                     "same table, priority and match) and not installed: the unauthorised flow "
                     "took its place"}


# ───────────────────────────────────────────────────────────────────────────── the state

def _path() -> str:
    from modules.config import DATA_DIR

    return os.path.join(DATA_DIR, STATE_FILE)


def _empty_network() -> dict:
    return {"collected_at": "", "updated_at": "", "baseline": {}, "over": {}, "seen": {},
            "firing": {}, "unrecorded": [], "over_run": ""}


def forget(network: str, connection: str = None, now: float = None) -> dict:
    """Resolve the detections firing on *network*'s *connection* (every connection's when
    None: the network deleted), each recorded in the alert history as resolved now, since no
    collection will judge them again (C1872: a removed connection's detection fired for good);
    with no *connection* the network's whole entry leaves the state, so a new network of its
    name inherits none of it. ``{"ok", "resolved": [keys], "error"}``; a store that cannot be
    read is said, never read as empty."""
    from modules import alert_history
    from modules.filestore import PathLock, StoreUnreadable, read_json_for_write, write_atomic
    from modules.nsot import listref

    now = time.time() if now is None else now
    out = {"ok": False, "resolved": [], "error": ""}
    if not os.path.exists(_path()):
        out["ok"] = True
        return out
    try:
        with PathLock(_path):
            doc = read_json_for_write(_path(), empty={"schema": SCHEMA, "networks": {}})
            nets = doc.setdefault("networks", {})
            # A deleted network is no network `listref.network_id` answers for: its entry is
            # taken out by the key the state holds it under (`state_key`, by its slug), which
            # is the forgetting itself; a live network's connection reads it by its id.
            net = (nets.pop(state_key(nets, network), None) if connection is None
                   else listref.keyed(nets, network))
            if not isinstance(net, dict):
                out["ok"] = True
                return out
            firing_now = net.get("firing") or {}
            gone = sorted(k for k, e in firing_now.items() if connection is None or
                          (e.get("detection") or {}).get("connection") == connection)
            resolved = [(firing_now[k]["inst"], now) for k in gone]
            rows = list(net.get("unrecorded") or []) + alert_history.from_detections(
                STORE, [network], [], resolved, now=now)
            got = alert_history.record([dict(r) for r in rows]) if rows else {"ok": True}
            for k in gone:
                del firing_now[k]
            if connection is not None:
                net.update(firing=firing_now, unrecorded=[] if got["ok"] else rows)
            write_atomic(_path(), json.dumps(doc, sort_keys=True, default=str))
    except StoreUnreadable as exc:
        out["error"] = str(exc)
        return out
    if not got["ok"]:
        out["error"] = (f"{len(rows)} transition(s) could not be kept in the alert history "
                        f"({got.get('error')})")
    log.info("sdn detect: %s's %s gone: %d firing detection(s) resolved", network,
             f"connection {connection}" if connection else "network", len(gone))
    out.update(ok=True, resolved=gone)
    return out


def state_key(networks: dict, network: str) -> str:
    """The key *networks* (the state's per-network map) holds *network*'s state under: by its
    id (C1944) or by its display name, whichever the store already has, matched by the slug,
    never the registry; *network* as given when it holds neither. Expand, then contract
    (C1944): the release before this one read and wrote back either spelling; this one
    (`observe`) writes the id, carrying an entry stored by the display name across, so a
    rollback to that release reads what this one wrote. Readers take either spelling through
    `listref.keyed` (`closed_loop.detection_pack`)."""
    from modules.config import list_slug

    nid = list_slug(str(network or ""))
    return next((k for k in networks if isinstance(k, str) and list_slug(k) == nid), network)


def read_state() -> dict:
    """The state, for a reader: ``{"state": "ok"|"absent"|"unreadable", "doc", "error"}``."""
    path = _path()
    if not os.path.exists(path):
        return {"state": "absent", "doc": {"schema": SCHEMA, "networks": {}}, "error": ""}
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        if not isinstance(doc, dict) or not isinstance(doc.get("networks"), dict):
            raise ValueError("not a detection state document")
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "doc": None,
                "error": f"{STATE_FILE} could not be read ({type(exc).__name__}: {exc})"}
    if doc.get("schema") != SCHEMA:
        return {"state": "unreadable", "doc": None,
                "error": f"{STATE_FILE} is schema {doc.get('schema')!r}; this release reads "
                         f"{SCHEMA}"}
    return {"state": "ok", "doc": doc, "error": ""}


def firing() -> dict:
    """The detections firing now, every network's: ``{"state", "error", "updated_at",
    "instances"}``, each an alert instance in the reader's shape. Absent (nothing judged
    yet) and unreadable are different answers."""
    got = read_state()
    if got["state"] != "ok":
        return {"state": got["state"], "error": got["error"], "updated_at": "",
                "instances": []}
    nets = got["doc"]["networks"]
    instances = [entry["inst"] for _n, net in sorted(nets.items())
                 for _k, entry in sorted((net.get("firing") or {}).items())]
    updated = max((net.get("updated_at") or "" for net in nets.values()), default="")
    return {"state": "ok", "error": "", "updated_at": updated, "instances": instances}


# ───────────────────────────────────────────────────────────────────────────── the alert

def instance(d: dict, since: float, fired_at: float, window: int = 0) -> dict:
    """Detection *d* as an alert instance in the reader's shape: its condition held from
    *since*, alerting from *fired_at*; its labels its identity (the network, connection,
    switch and subject), never a measured value."""
    title = TITLES[d["rule"]]
    labels = {"alertname": title, "network": d["network"], "connection": d["connection"],
              "dpid": d["dpid_hex"], d["subject"]["kind"]: str(d["subject"]["value"])}
    m, t = d["measurement"], d["threshold"]
    value = (f"cookie {m.get('cookie')}" if d["rule"] == "unauthorised_flow" else
             f"link {m.get('value')}" if d["rule"] in LINK_RULES else
             f"{m.get('value')} {m.get('unit', '')} against {t.get('value')} "
             f"{t.get('unit', '')}".strip())
    return {"rule": title, "rule_uid": RULE_UIDS[d["rule"]], "kind": "condition",
            "state": "Alerting", "value": value, "labels": labels, "device": "", "address": "",
            "device_from": "none", "active_at": _iso(since), "starts_at": _iso(fired_at),
            "fingerprint": d["key"], "for_seconds": int(window or 0), "window_seconds": 0,
            "silences": []}


def flow_piece(f: dict) -> dict:
    """A collected flow as an evidence piece: its id, table, priority, cookie, match,
    actions (and in words), timeouts and counters. One shape for a detection's section and
    a collection's (`closed_loop.collection_request`)."""
    from modules.sdn import flow_intent

    return {"kind": "flow", "id": f["id"], "table_id": f.get("table_id"),
            "priority": f.get("priority"),
            "cookie": flow_intent.cookie_hex(f.get("cookie")),
            "match": f.get("match") or {}, "actions": f.get("actions") or [],
            "actions_words": flow_intent.action_words(f.get("actions")),
            "idle_timeout": f.get("idle_timeout"),
            "hard_timeout": f.get("hard_timeout"),
            "packet_count": f.get("packet_count"), "byte_count": f.get("byte_count"),
            "duration_sec": f.get("duration_sec")}


def section(d: dict, collected: dict, sw: dict) -> dict:
    """The pack's ``sdn`` section for detection *d*: the detection itself, then the flows and
    ports it rests on as collected (each with its evidence id), the flows its effect names
    (an unauthorised flow's, `flow_intent.effect`), the Mercury flows it displaced, earlier
    sightings for a scan, and the switch's coverage. At most `SECTION_FLOWS` flows, the
    detection's own first; the rest counted."""
    ids = set(d["evidence"])
    effect = d.get("effect") or {}
    named = [i for i in effect.get("evidence") or [] if i not in ids]
    own = [f for f in sw.get("flows") or [] if f.get("id") in ids]
    by_id = {f.get("id"): f for f in sw.get("flows") or []}
    also = [by_id[i] for i in named if i in by_id]
    total = len(own) + len(also)
    flows = (sorted(own, key=lambda f: -(f.get("packet_count") or 0)) + also)[:SECTION_FLOWS]
    piece = {"kind": "detection", "rule": d["rule"], "title": d["title"], "words": d["words"],
             "connection": d["connection"], "dpid": d["dpid_hex"], "source": d["source"],
             "targets": d["targets"], "port": d["port"], "measurement": d["measurement"],
             "threshold": d["threshold"], "confidence": d["confidence"],
             "confidence_why": d["confidence_why"], "evidence": d["evidence"]}
    if effect:
        piece["effect"] = effect
    if d.get("source_from"):
        # How a port's source was found in the controller's topology, or why it was not (C2002):
        # what the card draws and the classifier reads.
        piece["source_from"] = d["source_from"]
    pieces = [piece]
    # A port's link speed where the collection read link status (C2305: a transfer's rate is
    # judged against it, `benign.transfer_shape`), in kbps as OpenFlow reports it.
    speeds = {str(p.get("port_no")): p.get("curr_speed") for p in sw.get("port_desc") or []
              if p.get("curr_speed")}
    for p in sw.get("ports") or []:
        if p.get("id") in ids:
            extra = ({"curr_speed_kbps": speeds[str(p.get("port_no"))]}
                     if str(p.get("port_no")) in speeds else {})
            pieces.append(dict({k: v for k, v in p.items()}, kind="port",
                               sample=sw.get("sample"), **extra))
    for f in flows:
        pieces.append(flow_piece(f))
    displaced = list(d.get("displaced") or [])
    pieces += displaced
    now_ids = {f.get("id") for f in sw.get("flows") or []}
    earlier = [s for s in d.get("sightings") or [] if s.get("id") not in now_ids]
    # Every section is bounded, not the flows alone (C2006: a re-fired scan's sightings took
    # its request past the task's bound): the newest sightings, the rest counted.
    earlier_sent = sorted(earlier, key=lambda s: -(s.get("at") or 0))[:SECTION_SIGHTINGS]
    for s in earlier_sent:
        pieces.append({"kind": "sighting", "id": s.get("id"), "port": s.get("port"),
                       "dst": s.get("dst"), "seen_at": _iso(s["at"]),
                       "words": "seen in an earlier collection within the window; its flow "
                                "is no longer installed"})
    # The detection's own evidence list names only what is sent, the rest counted: a cited id
    # resolves in the pack, and the list never outgrows the pieces it points at.
    sent = {p.get("id") for p in pieces if p.get("id")}
    kept = [i for i in d["evidence"] if i in sent]
    if len(kept) < len(d["evidence"]):
        piece["evidence"] = kept
        piece["evidence_not_sent"] = len(d["evidence"]) - len(kept)
    pieces.append({"kind": "coverage", "dpid": d["dpid_hex"], **(sw.get("coverage") or {
        "granularity": "not read", "words": "this switch's flows could not be read"})})
    if d.get("link"):
        # A link-down detection's link, both ends in words (Lab 9 B3, `link_failure.rule`).
        piece["link"] = d["link"]
    return {"source": (f"the SDN collection of {collected.get('network')} "
                       f"(closed_loop.collect_threat_data): controller {d['connection']}, switch "
                       f"{d['dpid_hex']}, port rates over "
                       f"{(sw.get('sample') or {}).get('elapsed_s')} s"),
            "read_at": collected.get("collected_at") or "", "as_of": collected.get("collected_at"),
            "pieces": pieces,
            "counts": dict({"flows": len(flows), "ports": sum(p["kind"] == "port" for p in pieces),
                            "earlier_sightings": len(earlier)},
                           **({"earlier_sightings_sent": len(earlier_sent)}
                              if len(earlier_sent) < len(earlier) else {}),
                           **({"displaced_flows": len(displaced)} if effect else {})),
            "total": total, "subset": total > len(flows) or len(earlier_sent) < len(earlier)}


# ───────────────────────────────────────────────────────────────────────────── observe

def _switch_of(collected: dict, d: dict):
    for ctl, sw in _switches(collected):
        if ctl.get("connection") == d["connection"] and sw["dpid_hex"] == d["dpid_hex"]:
            return sw
    return {}


def _stored_topology(network: str) -> dict:
    """The SDN reader's stored topology for *network* (`topology.stored`), or why it could not
    be read, in its shape: a port detection's source is looked up there (C2002)."""
    try:
        from modules.sdn import topology

        return topology.stored(network)
    except Exception as exc:                          # noqa: BLE001 (said as the reason)
        log.error("sdn detect: %s's stored topology could not be read (%s)", network,
                  type(exc).__name__)
        return {"state": "could not read", "why": f"{type(exc).__name__}: {exc}",
                "controllers": []}


def observe(network: str, collected: dict, *, values: dict = None, intent: dict = None,
            topo: dict = None, clock=time.monotonic, waiting=(), run: str = "") -> dict:
    """Run the three rules over *collected* (`collect_threat_data(network)`'s answer) and
    make each detection an alert: fired when first seen (a transition in the alert history and
    its evidence pack), resolved when a collection that judged its subject no longer shows it.
    *values* the thresholds (default: the network's); *intent* the flow intent (default: the
    network's); *topo* the controllers' topology a port's source is looked up in (default: the
    SDN reader's stored read, `topology.stored`). Never raises: ``{"ok", "error", ...}``,
    naming what was judged, what fired, what resolved, what is pending, which ports have no
    baseline yet, and what was not judged; *kept* each fired detection's pack as kept, by its
    key, so the loop classifies the pack in hand rather than reading every kept pack to find
    it again (C1970); *took* the seconds each fired detection's pack took to build and keep,
    by its key, by *clock* (the loop's timing line, C1970). *waiting* the flood incidents
    awaiting a person, `mark_replies`' (C4195). *run* the loop's job id: a port's hold over its
    flood threshold counts only within the run that saw it begin (C4192), so the gap between
    one run's stop and the next's start is never counted as held."""
    from modules import alert_history, evidence_pack
    from modules.filestore import PathLock, StoreUnreadable, read_json_for_write, write_atomic
    from modules.nsot import listref
    from modules.sdn import flow_intent, link_failure

    out = {"ok": False, "error": "", "network": network, "collected_at": "",
           "detections": [], "fired": [], "resolved": [], "firing": 0, "unjudged": [],
           "pending": [], "no_baseline": [], "notes": [], "packs": {"built": 0, "failed": []},
           "kept": {}, "took": {},
           "history": {}, "changed": False, "thresholds": {}}
    if (collected or {}).get("network") != network:
        out["error"] = (f"the collection is {(collected or {}).get('network')!r}'s, not "
                        f"{network!r}'s: nothing was judged")
        return out
    out["collected_at"] = collected.get("collected_at") or ""
    at = _epoch(collected.get("collected_at"))
    if at is None or collected.get("state") in ("none",) or \
            (collected.get("state") == "unreadable" and not collected.get("controllers")):
        out["error"] = (f"nothing to judge: the collection is {collected.get('state')!r}"
                        + (f" ({collected.get('error') or collected.get('words')})"
                           if collected.get("error") or collected.get("words") else ""))
        return out
    if values is None:
        th = thresholds(network)
        if not th["ok"]:
            out["error"] = th["error"]
            return out
        values = th["values"]
    out["thresholds"] = dict(values)
    if intent is None:
        intent = flow_intent.intent(network)
    # The declared external flow owners (C3930): their flows are theirs, never detected; an
    # entry refused is noted, and the flows it would have covered are judged as before.
    from modules import protected
    external = protected.external_for_network(network)
    owners_note = ""
    if external["state"] == "none" and "no committed NSOT export" in external["source"]:
        # C4127: detection reads the owners from the committed export only (a 30 s reader never
        # asks NetBox), so with none committed every declared flow is judged as any other; it
        # says so, as the write guard (which reads NetBox now) would refuse to remove them.
        owners_note = (
            f"no declared external flow owners were read: {external['source']}, so every flow "
            "outside Mercury's records is judged, a declared owner's too; commit the export "
            "(SDN › Apps, Export it from NetBox) for their flows to count as theirs")
    elif external["state"] == "unreadable":
        owners_note = (
            f"no declared external flow owners were read ({external['error']}), so every flow "
            "outside Mercury's records is judged, a declared owner's too")
    if owners_note:
        # Its own key as well, so the loop's log draws it each pass (`loop.step`), apart from
        # the per-port notes.
        out["notes"].append(owners_note)
        out["owners_note"] = owners_note
    if external["refused"]:
        out["notes"].append(
            f"{len(external['refused'])} declared external flow owner(s) refused, so the flows "
            "they would cover are judged as any other (SDN › Flows names each and why)")
    if topo is None:
        topo = _stored_topology(network)
    try:
        with PathLock(_path):
            doc = read_json_for_write(_path(), empty={"schema": SCHEMA, "networks": {}})
            if doc.get("schema") != SCHEMA:
                raise StoreUnreadable(f"{STATE_FILE} is schema {doc.get('schema')!r}; this "
                                      f"release writes {SCHEMA}")
            nets = doc.setdefault("networks", {})
            held = state_key(nets, network)
            if held in nets and held != listref.network_id(network):
                # Stored by the display name before C1944: carried across under the id, its
                # baseline and firing detections kept.
                nets[listref.network_id(network)] = nets.pop(held)
            net = nets.setdefault(listref.network_id(network), _empty_network())
            last = _epoch(net.get("collected_at"))
            if last is not None and at < last:
                raise Refused(f"this collection ({collected['collected_at']}) is older than the "
                              f"one last judged ({net['collected_at']}): nothing was judged")
            scanned = scan(collected, values, net.get("seen"), topo=topo)
            held_over = net.get("over") if (net.get("over_run") or "") == run else {}
            flooded = flood(collected, net.get("baseline"), values, held_over, topo=topo)
            unauth = unauthorised(collected, intent, now=at, topo=topo,
                                  external=external["owners"])
            # The link-down rule (Lab 9 B3): the links the topology held, judged on the
            # collection's link status (`link_failure.rule`).
            linked = link_failure.rule(collected, net.get("links"), topo=topo)
            detections = mark_replies(scanned["detections"] + flooded["detections"],
                                      collected, waiting=waiting) \
                + unauth["detections"] + linked["detections"]
            judged = scanned["judged"] | flooded["judged"] | unauth["judged"] | linked["judged"]
            if unauth["error"]:
                out["notes"].append(unauth["error"])
            out["notes"] += scanned["notes"] + linked["notes"]
            current = {d["key"]: d for d in detections}
            fired, resolved = [], []
            firing_now = net.get("firing") or {}
            window = values["sdn_flood_window_seconds"]
            for key, d in current.items():
                if key in firing_now:
                    firing_now[key]["detection"] = d
                    continue
                since = d.get("since", at)
                inst = instance(d, since, at, window if d["rule"] == "flood" else 0)
                sw = _switch_of(collected, d)
                pack_id = ""
                pack_error = ""
                building = clock()
                try:
                    pack = evidence_pack.build_detection(
                        inst, network=network, sdn=section(d, collected, sw), now=at,
                        switch_words=f"switch {d['dpid_hex']} on {d['connection']}",
                        trigger=(f"Mercury's SDN detection found it in the collection of "
                                 f"{collected['collected_at']}: {d['words']}"))
                    kept = evidence_pack.record(pack)
                    if kept["ok"]:
                        pack_id = pack["id"]
                        out["packs"]["built"] += 1
                        out["kept"][key] = pack
                    else:
                        pack_error = kept["error"]
                except Exception as exc:              # noqa: BLE001 (said, never raised)
                    pack_error = f"{type(exc).__name__}: {exc}"
                out["took"][key] = round(clock() - building, 3)
                if pack_error:
                    out["packs"]["failed"].append({"key": key, "error": pack_error})
                    log.error("sdn detect: the pack for %s on %s could not be kept (%s)",
                              d["title"], d["dpid_hex"], pack_error)
                firing_now[key] = {"since": since, "fired_at": at, "inst": inst,
                                   "pack": pack_id, "pack_error": pack_error, "detection": d}
                fired.append(inst)
                out["fired"].append(key)
            for key in sorted(set(firing_now) - set(current)):
                entry = firing_now[key]
                if entry["detection"]["scope"] not in judged:
                    out["unjudged"].append({"key": key, "title": entry["inst"]["rule"],
                                            "scope": entry["detection"]["scope"],
                                            "words": "its subject was not read in this "
                                                     "collection, so it stays firing"})
                    continue
                resolved.append((entry["inst"], at))
                out["resolved"].append(key)
                del firing_now[key]
            rows = list(net.get("unrecorded") or []) + alert_history.from_detections(
                STORE, [network], fired, resolved, now=time.time())
            got = alert_history.record([dict(r) for r in rows]) if rows else {
                "ok": True, "added": 0, "held": 0, "unopened": 0, "error": ""}
            out["history"] = got
            net["unrecorded"] = [] if got["ok"] else rows
            exclude = set(flooded["over"])
            net.update(collected_at=collected["collected_at"], updated_at=_iso(time.time()),
                       baseline=update_baseline(net.get("baseline"), collected, exclude),
                       over=flooded["over"], over_run=run, seen=scanned["seen"],
                       firing=firing_now)
            if linked["held"]:
                net["links"] = linked["held"]
            write_atomic(_path(), json.dumps(doc, sort_keys=True, default=str))
    except (Refused, StoreUnreadable) as exc:
        out["error"] = str(exc)
        return out
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        log.error("sdn detect: %s's collection could not be judged (%s)", network, exc)
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out
    out.update(ok=True, detections=detections, firing=len(firing_now),
               pending=flooded["pending"], no_baseline=flooded["no_baseline"],
               changed=bool(out["fired"] or out["resolved"] or out["packs"]["built"]))
    if not got["ok"]:
        out["notes"].append(f"{len(rows)} transition(s) could not be kept in the alert history "
                            f"({got['error']}); offered again with the next collection")
    return out
