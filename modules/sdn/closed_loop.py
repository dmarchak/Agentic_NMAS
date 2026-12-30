"""The SDN closed loop's named functions (PHASE8_PLAN 17.1 S13): what the loop reads, judges and
does, in one module, so a report can show their code. `collect_threat_data` (S4),
`classify_threat` (S7, the one AI step) and `respond_to_threat` (S8) are here.

**`respond_to_threat(network, detection, ...)`** answers a detection (`detect`) with an action
from the response catalogue (`CATALOGUE`), deterministic, through the flow-operation core
(`flow_ops`): the same preview, confirm by hash, apply, Verify, rollback and record as every
flow Mercury changes. Without a confirm it is the preview, writing nothing; with one it is the
apply. The actions:
- ``drop_source`` (risk low): one flow on the detection's switch matching the source address
  (IPv4 or IPv6) with no actions, in table 0 under the lowest flow serving a protected class
  the source's match meets and above every other flow below it, not Mercury's, that could take
  the same packets (`flow_ops.response_place`); it meets a class only where the class names
  ``response`` among its owners (the plan's guard, as for every writer), and its preview says
  what of each such class it takes (`protected.owned_class_words`, `taken_first`),
  with the network's hard timeout; its preview says the same host's other
  family is not matched, naming the other addresses the controller's topology lists for the
  host (`drop_gap`, C2148);
- ``rate_limit_source`` (risk low): one meter with a single drop band (kbps or pktps, with a
  burst), then, for every host the controller's topology lists other than the source (the
  evidence's targets first), a flow matching the pair whose actions are the meter and the port
  toward that host (`_topology_ports`: its attachment, else the first link toward its switch,
  never a host on a switch the controller no longer has connected), so the one meter caps the source's total; the switch's live IP flows give the ports only
  when the topology cannot be read or places no host; what is not metered is said
  (`rate_limit_gap`); the meter is removed by Mercury once its flows expire
  (`flow_ops.expire_meters`);
- ``remove_flow`` (risk medium): the unauthorised flow the detection names, by delete-strict
  (its table, priority, match and cookie), then Mercury's own recorded flow put back where the
  unauthorised one displaced it, if one should be there.
Each action's parameters are checked against the evidence (the source is the detection's, the
switch is the detection's, the timeout within the network's limit) before a request exists.
A port's detection whose flows name no source acts on the host the controller's topology lists
on that port, as the detection names it (`detect.port_source`, C2002); where several hosts are
listed, on the one a person chose among them (`_response_source`; the choice is in the match
the confirm's hash binds, and held to those hosts again at the confirm,
`confirm_source_refusal`); a port with no host to choose is refused saying why.

**`classify_threat(network, detection, ...)`** asks a model, through the AI gateway, what a
detection the rules already found is: the lab's schema (`ThreatAssessment`: threat_detected,
threat_type, severity, affected_devices, recommended_action, reasoning), plus `action_id` from
the catalogue (or ``none``), its parameters and the evidence ids it cites. Its evidence is the
detection's evidence pack, its ``sdn`` section device state read around the switches and hosts
(sent only while the device state and topology classes are both allowed for the network, C2493). **The model proposes; code checks; a person or AUTO decides**: the
answer is checked against what was sent (`check_classification`), and a passing answer only
changes which catalogue action is proposed, which then goes through HITL or AUTO exactly as the
catalogue's default does. Two triggers reach it: the loop's (`loop.py`), a background call the
gateway refuses unless the feature ``sdn_classify`` is on for the network and within its caps
(PHASE8_PLAN 18.3; off by default), after which the loop proposes the rule's default in the
network's response policy (`policy`), said as chosen in code; and a person's Classify on a
response awaiting them (SDN › Responses).

**The response policy** (`policy`, the setting ``sdn_response_policy``; the Lab 8 walk's
objective 3.1): for each rule, the catalogue actions a response to it may take on the network,
the first its default. The model is sent only the actions the policy allows for the
detection's rule (`catalogue_for_ai`); an answer naming another is refused by the check, and the
rule's default awaits a person; a person's preview or confirm of another is refused
(`policy_refusal`, the one check). A policy that cannot be read fails closed: nothing is sent,
no action is allowed, and it says why.

**`collect_threat_data(network)`** is deterministic and asks no AI. For every controller
connection of *network* (`connections.connections`) it reads:
- each switch's flow table (`flows`): every flow, the active flow count, and the drop flows (a
  flow with an empty action list);
- each switch's port counters twice, a stated interval apart (`port_stats`), so each port's
  packet and byte rates are counter deltas over the measured time between the two reads;
- the flow granularity found per switch (``coverage``): ``L4`` when a flow matches `tcp_dst` or
  `udp_dst`, ``L3`` when flows match IP fields and no transport port, ``L2`` when they match
  only Ethernet fields and `in_port`, ``none`` with no flow but the match-all. Only L4 flows
  can show a scan as distinct destination ports; L3 and L2 flows cannot, and the answer says
  so (a detection then rests on packet rates, at lower confidence).

**The answer is a plain dict, JSON-serialisable**, so a report can show it, an evidence pack can
carry it and the classifier can be sent it. **Every flow and port row carries its evidence id**
(``id``), what a detection (`detect`) and the classifier cite:
- a flow's, ``flow:<connection>:<dpid hex>:t<table>:p<priority>:<match digest>``: OpenFlow's
  own identity of a flow (no two flows in one table share a priority and a match), so a flow
  keeps its id from one collection to the next;
- a port's, ``port:<connection>:<dpid hex>:<port number>``. A controller that fails is said, per controller
(``unreadable``, with why) and per switch (``partial`` or ``unreadable``, naming each read that
failed), never dropped. No connection is ``none``; a store that cannot be read is
``unreadable``: absent and unreadable are different states. A read that answered nothing it
could have answered (no flow at all, not even the table-miss; no port, or every port in one
sample only) is not read (`unanswered`, C2277): Ryu answers an empty list when the switch's
reply misses its 1 s wait, as it does under a flood.

**Bounds.** Every read is bounded by its driver (the connection's timeout). The wait between the
two samples is *sleep*, and the times are *clock*'s, both injectable: a test passes a fake
clock and never sleeps. The interval is from `MIN_INTERVAL` to `MAX_INTERVAL` seconds.

**Fleet scale.** A job calls this, never a request handler (CLAUDE.md, "Enterprise scale").
For a connection with N switches it makes 1 + 3N controller calls: the switch list, then per
switch one flow read and two port reads, each asked once more where it answered none (C2312).
The reads across switches (and connections) run at
once (`fanout.read_each`), and the wait is one, for the whole network, between the two rounds.

**Link status** (*links* True; the analyst's collection, Lab 9 B1, `modules/sdn/analyst.py`;
C2903): also each switch's port descriptions (`port_desc`: each port's link up or down from
the state's LINK_DOWN bit, never LIVE, C2602) in the first round, kept as the switch's
``port_desc`` (``port_desc_error`` when it fails, which makes the switch partial), and each
connection's discovered links (`links`, the topology REST's), kept as the connection's
``links`` (``links_error`` when they fail, said and never read as no links). 1 + 1 + 4N calls
then. The loop asks for it (Lab 9 B3: the link-down rule, `modules/sdn/link_failure.py`); the
SDN reader leaves it off, so its reads are as before.
"""

import hashlib
import json
import logging
import threading
import time
from enum import Enum

from modules.ai.schemas import StrictModel, register

log = logging.getLogger(__name__)

DEFAULT_INTERVAL = 5.0
MIN_INTERVAL = 1.0
MAX_INTERVAL = 60.0
#: Match fields that make a flow L4 (a scan shows as distinct destination ports).
L4_FIELDS = frozenset({"tcp_dst", "udp_dst"})
#: Match fields of Ethernet and the switch port alone: a flow matching nothing else is L2.
L2_FIELDS = frozenset({"in_port", "in_phy_port", "eth_src", "eth_dst", "eth_type", "vlan_vid",
                       "vlan_pcp", "metadata", "tunnel_id", "pbb_isid"})
GRANULARITIES = ("L4", "L3", "L2", "none")
COVERAGE_WORDS = {
    "L4": ("flows match transport ports, so a scan shows as distinct destination ports per "
           "source"),
    "L3": ("flows match IP addresses and no transport port: they cannot show a per-port scan; "
           "a scan shows only as packet rates, at lower confidence"),
    "L2": ("flows match only Ethernet fields and the switch port: they cannot show a per-port "
           "scan; a scan shows only as packet rates, at lower confidence"),
    "none": ("no flow but the match-all, so nothing shows what traffic crosses this switch "
             "beyond its port counters"),
}
_COUNTERS = ("rx_packets", "tx_packets", "rx_bytes", "tx_bytes", "rx_dropped", "tx_dropped")


def granularity(match: dict) -> str:
    """One flow's granularity from its match (OpenFlow 1.3 OXM names): ``L4``, ``L3``, ``L2``,
    or ``none`` for an empty match (the match-all)."""
    keys = set(match or {})
    if not keys:
        return "none"
    if keys & L4_FIELDS:
        return "L4"
    if keys - L2_FIELDS:
        return "L3"
    return "L2"


def coverage(flows: list) -> dict:
    """What *flows* can show: ``{"granularity", "by_granularity", "scan_by_ports", "words"}``
    (and ``l4_unsourced`` where it explains the fallback), the finest granularity found. L4
    only where an L4 flow names one source address (as the scan rule reads it,
    `detect._address`: a prefix is none): a switch whose L4 flows name none (a DNS punt by its
    port, as the Lab 9 team's on every switch, 2026-11-20) cannot show one source's
    destination ports, so it is the finest of its other flows (L3, else L2, else none; L3 when
    it has none), saying how many such flows it has, and its ports' rates are judged as High
    packet rate (`detect.scan`'s fallback)."""
    from modules.sdn.detect import _address
    from modules.sdn.flow_intent import is_tripwire

    counts = {g: 0 for g in GRANULARITIES}
    sourced = unsourced = 0
    # Mercury's tripwires (the scan probe) are L4 flows naming a source, written to watch one;
    # they say nothing of what the network's own flows can show, so they are left out.
    for f in [f for f in flows if not is_tripwire(f.get("cookie"))]:
        g = granularity(f.get("match"))
        counts[g] += 1
        if g == "L4":
            if _address(f.get("match") or {}, "src") is not None:
                sourced += 1
            else:
                unsourced += 1
    found = next((g for g in GRANULARITIES if counts[g]), "none")
    out = {"granularity": found, "by_granularity": counts, "scan_by_ports": found == "L4",
           "words": COVERAGE_WORDS[found]}
    if found == "L4" and not sourced:
        fell = next((g for g in ("L3", "L2") if counts[g]), "L3")
        out.update(granularity=fell, scan_by_ports=False, l4_unsourced=unsourced,
                   words=(f"{COVERAGE_WORDS[fell]}; its {unsourced} L4 flow"
                          f"{'s name' if unsourced != 1 else ' names'} no source address (a "
                          "punt by its port, say), so none shows one source's destination ports"))
    return out


def flow_ref(connection: str, dpid: int, flow: dict) -> str:
    """A flow's evidence id: its connection, switch, table, priority and a digest of its match
    in one canonical form (`flow_intent.normal_match`), so a switch's spelling of a match does
    not move it."""
    from modules.sdn.drivers.base import dpid_hex
    from modules.sdn.flow_intent import normal_match

    digest = hashlib.sha256(json.dumps(normal_match(flow.get("match")), sort_keys=True,
                                       default=str).encode()).hexdigest()[:10]
    return (f"flow:{connection}:{dpid_hex(dpid)}:t{flow.get('table_id', 0)}:"
            f"p{flow.get('priority', 0)}:{digest}")


def port_ref(connection: str, dpid: int, port_no) -> str:
    """A port's evidence id: its connection, switch and port number (or reserved name)."""
    from modules.sdn.drivers.base import dpid_hex

    return f"port:{connection}:{dpid_hex(dpid)}:{port_no}"


def _rates(first: dict, second: dict, elapsed: float) -> list:
    """Each port's counter deltas and rates between two reads *elapsed* seconds apart. A port
    in one read only, or a counter that fell (a reset), is said, never given a rate."""
    one = {p.get("port_no"): p for p in first.get("ports") or []}
    two = {p.get("port_no"): p for p in second.get("ports") or []}
    out = []
    for port in sorted(set(one) | set(two), key=lambda p: (isinstance(p, str), str(p))):
        a, b = one.get(port), two.get(port)
        row = {"port_no": port}
        if a is None or b is None:
            row["note"] = ("in the second read only" if a is None else "in the first read only")
            out.append(row)
            continue
        fell = [k for k in _COUNTERS if (b.get(k) or 0) < (a.get(k) or 0)]
        if fell:
            row["note"] = f"counters fell between the reads ({', '.join(fell)}): a reset"
            out.append(row)
            continue
        for k in _COUNTERS:
            row[f"{k}_delta"] = (b.get(k) or 0) - (a.get(k) or 0)
        if elapsed > 0:
            for k in ("rx_packets", "tx_packets", "rx_bytes", "tx_bytes"):
                row[f"{k[:2]}_{'pps' if k.endswith('packets') else 'bytes_per_s'}"] = round(
                    row[f"{k}_delta"] / elapsed, 3)
        out.append(row)
    return out


def _connections(network: str) -> dict:
    from modules.sdn import connections

    return connections.connections(network)


def _driver(network: str, name: str) -> dict:
    from modules.sdn import connections

    return connections.driver_for(network, name)


def collect_threat_data(network: str, interval: float = DEFAULT_INTERVAL, *,
                        sleep=time.sleep, clock=time.monotonic, now=time.time,
                        driver=None, links: bool = False, timer=time.monotonic) -> dict:
    """Every controller connection of *network*: its switches' flows, port rates over two
    samples *interval* seconds apart, active flows, drop flows and coverage; each failure said
    where it happened. *sleep*, *clock* and *now* (the wall clock the answer is stamped with)
    are injectable; *driver* is ``driver(network, name) -> driver_for's answer`` (a test's
    fakes). *links* adds link status (each switch's port descriptions and each connection's
    discovered links). See the module's docstring for the shape and the call count.

    ``took`` is where its time went on *timer* (C2254): the whole read's seconds and its slowest
    answer, named. A switch that answered none is asked once more in the same read
    (``asked_again``, C2312): under load its reply misses Ryu's 1 s wait, and the next pass is
    seconds away."""
    from modules import fanout
    from modules.sdn.drivers.base import dpid_hex

    calls = {"n": 0}
    out = {"network": network, "collected_at": _iso(now()), "interval_s": interval,
           "state": "unreadable", "error": "", "controllers": [], "summary": {}, "calls": 0}
    if isinstance(interval, bool) or not isinstance(interval, (int, float)) \
            or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
        out["error"] = (f"the interval between the two samples is from {MIN_INTERVAL:g} to "
                        f"{MAX_INTERVAL:g} seconds, not {interval!r}")
        return out
    listed = _connections(network)
    if listed["state"] in ("unreadable",):
        out["error"] = f"{network}'s controller connections could not be read: {listed['error']}"
        return out
    if listed["state"] in ("none", "not_applicable"):
        out.update(state="none", error="", summary=_summary([]),
                   words=(f"{network} has no SDN controller connection" if
                          listed["state"] == "none" else
                          f"SDN controllers are declared not applicable on {network}"))
        return out
    make = driver or _driver
    counter = threading.Lock()

    def counted(fn, *args):
        with counter:
            calls["n"] += 1
        return fn(*args)

    started, answers, again = timer(), [], []

    def asked(what, holds, fn, dpid):
        """One switch's *what*, its rows under *holds*, asked once more when it answered none."""
        began = timer()
        got = counted(fn, dpid)
        if got.get("ok") and not got.get(holds):
            with counter:
                again.append({"what": what, "dpid_hex": dpid_hex(dpid)})
            got = counted(fn, dpid)
        with counter:
            answers.append((timer() - began, what, dpid_hex(dpid)))
        return got

    # 1. Each connection's driver and switch list, at once.
    def open_one(conn):
        got = make(network, conn["name"])
        entry = _entry(conn)
        if not got.get("ok"):
            entry["error"] = got.get("error") or "no driver"
            return entry, None, []
        drv = got["driver"]
        listed_switches = counted(drv.switches)
        if not listed_switches.get("ok"):
            entry["error"] = f"the switch list could not be read: {listed_switches.get('error')}"
            return entry, drv, []
        if links:
            found = counted(drv.links)
            entry.update(links=found.get("links") or [] if found.get("ok") else [],
                         links_error="" if found.get("ok") else
                         (found.get("error") or "no answer"))
        return entry, drv, [s["dpid"] for s in listed_switches.get("switches") or []]

    opened = _each(fanout, open_one, listed["connections"], "sdn-open",
                   lambda conn, words: (dict(_entry(conn), error=words), None, []))
    pairs = [(entry, drv, dpid) for entry, drv, dpids in opened for dpid in dpids]

    # 2. The first round: each switch's flows and its first port read, at once.
    def first(pair):
        _entry, drv, dpid = pair
        flows = asked("flow table", "flows", drv.flows, dpid)
        ports = asked("port counters", "ports", drv.port_stats, dpid)
        at = clock()
        if links:
            return flows, ports, at, counted(drv.port_desc, dpid)
        return flows, ports, at

    round_one = _each(fanout, first, pairs, "sdn-sample-1",
                      lambda _pair, words: ({"ok": False, "error": words},
                                            {"ok": False, "error": words}, None)
                      + (({"ok": False, "error": words},) if links else ()))
    # 3. One wait for the whole network, then the second port read.
    if pairs:
        sleep(interval)

    def second(pair):
        _entry, drv, dpid = pair
        ports = asked("port counters", "ports", drv.port_stats, dpid)
        return ports, clock()

    round_two = _each(fanout, second, pairs, "sdn-sample-2",
                      lambda _pair, words: ({"ok": False, "error": words}, None))
    for (entry, _drv, dpid), one, two in zip(pairs, round_one, round_two):
        entry["switches"].append(_switch(dpid, one, two, interval,
                                         connection=entry["connection"]))
    for entry, drv, dpids in opened:
        # C2256: a switch that left during the read is no longer the controller's: listed
        # apart (``left``, kept only when one did, so a collection with none is as before),
        # never a switch not read whole.
        left = [s["dpid_hex"] for s in entry["switches"] if s["state"] == LEFT]
        if left:
            entry["left"] = left
            entry["switches"] = [s for s in entry["switches"] if s["state"] != LEFT]
        if drv is not None and not entry["error"]:
            bad = [s for s in entry["switches"] if s["state"] != "ok"]
            unread = [s for s in bad if s["state"] == "unreadable"]
            entry["state"] = ("ok" if not bad else
                              "unreadable" if len(unread) == len(entry["switches"]) else
                              "partial")
            if bad:
                entry["error"] = (f"{len(bad)} of {len(entry['switches'])} switch(es) not read "
                                  "whole: " + "; ".join(f"{s['dpid_hex']}: {s['error']}"
                                                        for s in bad))
    controllers = [entry for entry, _drv, _dpids in opened]
    states = {c["state"] for c in controllers}
    out.update(controllers=controllers, summary=_summary(controllers), calls=calls["n"],
               state="ok" if states == {"ok"} else
               "unreadable" if states == {"unreadable"} else "partial")
    slow = max(answers, default=None)
    out.update(asked_again=again, took={
        "s": round(timer() - started, 2),
        "slowest": slow and {"s": round(slow[0], 2), "what": slow[1], "dpid_hex": slow[2]}})
    if out["state"] != "ok":
        out["error"] = "; ".join(f"{c['connection']}: {c['error']}" for c in controllers
                                 if c["state"] != "ok")
    return out


#: An answer slower than this is named on the loop's read line: Ryu's own wait for a switch's
#: reply (`EMPTY_ANSWER`), so a quick controller adds no words to every pass.
SLOW_ANSWER_S = 1.0


def took_words(collected: dict) -> str:
    """Where a slow read's time went, for the loop's log (C2254): its seconds and its slowest
    answer; "" when every answer came within `SLOW_ANSWER_S`. And each read asked again because
    it answered none (C2312)."""
    took, out = collected.get("took") or {}, ""
    slow = took.get("slowest") or {}
    if slow.get("s", 0) > SLOW_ANSWER_S:
        out = (f"; took {took['s']:.1f} s, the controller's slowest answer {slow['s']:.1f} s (the "
               f"{slow['what']} of switch {slow['dpid_hex']})")
    again = collected.get("asked_again") or []
    if again:
        out += "; asked again, having answered none: " + ", ".join(
            f"the {a['what']} of switch {a['dpid_hex']}" for a in again)
    return out


def _each(fanout, fn, items, name, fallback):
    """`fanout.read_each`; a read that raised is that item's ``fallback(item, words)``, its
    failure in words, never dropped."""
    got = fanout.read_each(fn, items, name=name)
    return [fallback(item, f"the read raised {g}") if isinstance(g, fanout.Failed) else g
            for item, g in zip(items, got)]


def _entry(conn: dict) -> dict:
    return {"connection": conn.get("name"), "kind": conn.get("kind"), "url": conn.get("url"),
            "own_cookies": conn.get("own_cookies"), "state": "unreadable", "error": "", "switches": []}


#: A switch every read of which the controller answered "no such switch" (C2256: Ryu's 404 with
#: no body, `drivers/ryu.py`'s ``no_switch``): it left between the list and the reads.
LEFT = "left"
LEFT_WORDS = ("the controller no longer has this switch: it left between the list and its "
              "reads (a topology torn down)")


def _switch(dpid: int, one: tuple, two: tuple, interval: float, connection: str = "") -> dict:
    from modules.sdn.drivers.base import dpid_hex

    flows_got, first_ports, t1 = one[:3]
    second_ports, t2 = two
    row = {"dpid": dpid, "dpid_hex": dpid_hex(dpid), "state": "ok", "error": "",
           "flows": [], "active_flows": None, "drop_flows": [], "coverage": None,
           "ports": [], "sample": {"interval_s": interval, "elapsed_s": None}}
    errors = []
    if len(one) > 3:                              # link status asked (`links`)
        desc = one[3]
        row["port_desc"] = list(desc.get("ports") or []) if desc.get("ok") else []
        row["port_desc_error"] = "" if desc.get("ok") else (desc.get("error") or "no answer")
        if row["port_desc_error"]:
            errors.append(f"port descriptions: {row['port_desc_error']}")
    flows_ok = bool(flows_got.get("ok"))
    if flows_ok:
        flows = [dict(f, id=flow_ref(connection, dpid, f)) for f in flows_got.get("flows") or []]
        row.update(flows=flows, active_flows=len(flows),
                   drop_flows=[f for f in flows if not f.get("actions")],
                   coverage=coverage(flows))
    else:
        errors.append(f"flows: {flows_got.get('error')}")
    ports_ok = bool(first_ports.get("ok") and second_ports.get("ok")
                    and t1 is not None and t2 is not None)
    if ports_ok:
        elapsed = round(t2 - t1, 3)
        row["sample"]["elapsed_s"] = elapsed
        row["ports"] = [dict(p, id=port_ref(connection, dpid, p["port_no"]))
                        for p in _rates(first_ports, second_ports, elapsed)]
    else:
        for which, got in (("first port read", first_ports), ("second port read", second_ports)):
            if not got.get("ok"):
                errors.append(f"{which}: {got.get('error')}")
    for which, words in unanswered(row):
        errors.append(f"{which}: {words}")
        if which == "flows":
            flows_ok = False
            row.update(flows=[], active_flows=None, drop_flows=[], coverage=None)
        else:
            ports_ok = False
            row["ports"] = []
    if errors:
        row["error"] = "; ".join(errors)
        row["state"] = "partial" if flows_ok or ports_ok else "unreadable"
        reads = (flows_got, first_ports, second_ports) + tuple(one[3:4])
        if all(not a.get("ok") and a.get("no_switch") for a in reads):
            # C2256: every read of the switch is the controller saying it has no such switch:
            # it left between the list and its reads (a topology torn down), an expected
            # absence, never a read that failed (one read answered: it was there, partial).
            row.update(state=LEFT, error=LEFT_WORDS)
    return row


#: Why an empty answer is not read as "none" (C2277): Ryu 4.34's `ofctl_utils.send_stats_request`
#: waits `DEFAULT_TIMEOUT` (1 s) for the switch's reply and answers `{"<dpid>": []}` when it has
#: not come, the same answer as an empty table; under a flood the switch's replies come late
#: (the operator's recorded captures, 2026-11-01: RC-ICMP passes 10 and 11, RC-UDP pass 10).
EMPTY_ANSWER = ("the controller answered none for a switch it lists, which Ryu also answers "
                "when the switch's reply misses its 1 s wait, so it is not read as none")


def unanswered(sw: dict) -> list:
    """``[(which, words)]`` for each read of switch row *sw* that answered nothing it could have
    answered (C2277): its flows, read, and none at all (every switch a controller manages holds
    at least its table-miss flow); its ports, read, and none, or every port in one sample only.
    Refusing by resemblance is safe: such a read is treated as not read, never as an empty
    switch. `collect_threat_data` applies it to each switch it builds; a recorded series is
    judged again by it (`rejudge`)."""
    out = []
    if sw.get("active_flows") == 0 and not sw.get("flows"):
        out.append(("flows", EMPTY_ANSWER))
    ports = [p for p in sw.get("ports") or [] if p.get("port_no") != "LOCAL"]
    one_read = ("in the first read only", "in the second read only")
    if sw.get("sample", {}).get("elapsed_s") is not None and (
            not ports or all(p.get("note") in one_read for p in ports)):
        out.append(("ports", "a port read answered no port, or every port was in one of the two "
                             "reads only: " + EMPTY_ANSWER))
    return out


def rejudge(collected: dict) -> dict:
    """*collected* (a collection, recorded or fresh) with each switch judged again by
    `unanswered`, its controller's and its own state and the summary recomputed: what a recorded
    series replays, so a capture taken before C2277 is read as the collector reads now."""
    import copy

    if not any(sw.get("state") == "ok" and unanswered(sw)
               for c in collected.get("controllers") or [] for sw in c.get("switches") or []):
        return collected                                  # nothing judged differently
    out = copy.deepcopy(collected)
    for c in out.get("controllers") or []:
        for sw in c.get("switches") or []:
            if sw.get("state") != "ok":
                continue
            got = unanswered(sw)
            if not got:
                continue
            for which, _words in got:
                if which == "flows":
                    sw.update(flows=[], active_flows=None, drop_flows=[], coverage=None)
                else:
                    sw["ports"] = []
            sw["error"] = "; ".join(f"{w}: {x}" for w, x in got)
            sw["state"] = "partial" if len(got) < 2 else "unreadable"
        bad = [s for s in c.get("switches") or [] if s.get("state") != "ok"]
        if c.get("state") == "ok" and bad:
            c["state"] = ("unreadable" if all(s["state"] == "unreadable" for s in bad)
                          and len(bad) == len(c["switches"]) else "partial")
            c["error"] = (f"{len(bad)} of {len(c['switches'])} switch(es) not read whole: "
                          + "; ".join(f"{s['dpid_hex']}: {s['error']}" for s in bad))
    states = {c.get("state") for c in out.get("controllers") or []}
    if out.get("state") == "ok" and states != {"ok"}:
        out["state"] = "unreadable" if states == {"unreadable"} else "partial"
        out["error"] = "; ".join(f"{c['connection']}: {c['error']}"
                                 for c in out["controllers"] if c.get("state") != "ok")
    out["summary"] = _summary(out.get("controllers") or [])
    return out


def _summary(controllers: list) -> dict:
    switches = [s for c in controllers for s in c["switches"]]
    return {"controllers": len(controllers),
            "unreadable": sum(c["state"] == "unreadable" for c in controllers),
            "partial": sum(c["state"] == "partial" for c in controllers),
            "switches": len(switches),
            "flows": sum(s["active_flows"] or 0 for s in switches),
            "drop_flows": sum(len(s["drop_flows"]) for s in switches),
            "scan_by_ports": sum(bool(s["coverage"] and s["coverage"]["scan_by_ports"])
                                 for s in switches)}


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


# ───────────────────────────────────────────────────────────────────────────── classify (S7)

#: The task's pin (`profiles.TASKS`) and the background feature's name (`background.FEATURES`).
CLASSIFY_FEATURE = "sdn_classify"
#: The adopted prompt: v3 (C1988, adopted 2026-10-27 under PHASE8_PLAN 15.12's relative bar,
#: measured against v1 over the walk's two frozen packs and the recorded and held-out cases,
#: 3 runs each: no case v1 held reliably lost; reliable cases 8 to 11 of 12 recorded, 8 to 10
#: of 12 held-out; the packs 3 to 6 of 6). The done bar (95% reliable) is not met: C1994.
CLASSIFY_PROMPT = ("sdn_classify", 3)
#: The classifier's steps, each named on its How it works page (modules/manual.py).
CLASSIFY_STEPS = (
    ("pack", "the detection's evidence pack, as kept when it fired, its hash checked: a pack "
             "changed since, or none kept, is refused and nothing is sent"),
    ("egress", "the flows and port rates are device state, read around the switches and hosts "
               "(the topology class): sent only while both classes are allowed for the network, "
               "else nothing is sent; the catalogue sent is only the actions the network's "
               "response policy allows for the detection's rule"),
    ("ask", "one recorded, capped call through the AI gateway: a person's Classify, or the "
            "loop's background call, which the gateway refuses unless the feature is on for "
            "the network and within its caps"),
    ("check", "in code: the action is the catalogue's, answers the detection's rule and is one "
              "the network's response policy allows for it; the "
              "source is one the detection saw, the flow the one it names, the timeout within "
              "the network's ceiling; at least one evidence id is cited and every one cited was "
              "sent; every affected device named was in the evidence. One that fails is refused "
              "and nothing of it is used"),
    ("propose", "the classification kept with the response awaiting a person and its action "
                "proposed; nothing is sent: the response still goes through HITL (a person's "
                "confirm by hash) or AUTO (within its allowed risk, and only on a source the "
                "flows themselves name, never one inferred from the topology: C2147)"),
)
#: What a response proposed with no AI classification says (the feature off, or no answer).
DEFAULT_WORDS = "the catalogue's default for the rule, chosen in code (no AI classification)"
#: The action the classifier names when no catalogue action should run.
NO_ACTION = "none"


def _canon(name) -> str:
    """A name as compared: an address in its compressed form, anything else lower-case."""
    import ipaddress

    text = str(name or "").strip()
    try:
        return ipaddress.ip_address(text).compressed
    except ValueError:
        return text.lower()


def _sdn_section(pack: dict) -> dict:
    from modules import evidence_pack as EP

    return next((s for s in (pack or {}).get("sections") or []
                 if s.get("name") == EP.SDN_SECTION), {})


def piece_id(piece: dict) -> str:
    """A piece's evidence id, the one scheme the classifier is sent and may cite (C1969): its
    own (a flow's, a port's, an earlier sighting's: `flow_ref`, `port_ref`; a Mercury flow an
    unauthorised one displaced, its flow intent record's, `detect.displaced_piece`), else one
    made from what it is, the detection ``detection:<rule>:<dpid>`` and the switch's coverage
    ``coverage:<dpid>`` (a section holds one of each). Never the pack's ``sdn:<n>``
    references: those are the pack's own (Explain's), and are not sent here."""
    if piece.get("id"):
        return str(piece["id"])
    kind = piece.get("kind") or "piece"
    if kind == "detection":
        return f"detection:{piece.get('rule') or ''}:{piece.get('dpid') or ''}"
    if kind == "sighting":
        return f"sighting:{piece.get('port') or ''}"
    return f"{kind}:{piece.get('dpid') or ''}"


def as_sent(piece: dict, ids: set) -> dict:
    """*piece* as the classifier reads it: its evidence id (`piece_id`) and nothing of the
    pack's reference scheme; the detection's own list of the evidence it rests on cut to the
    ids sent, the rest counted (C1969: a scan rests on some 260 flows and the section keeps the
    50 busiest, so the other ids named flows whose figures were never sent; they were most of
    the request's size)."""
    out = {k: v for k, v in piece.items() if k != "ref"}
    out["id"] = piece_id(piece)
    if piece.get("kind") == "detection":
        rests = list(piece.get("evidence") or [])
        out["evidence"] = [i for i in rests if i in ids]
        out["evidence_not_sent"] = len(rests) - len(out["evidence"])
        if isinstance(piece.get("effect"), dict):
            # The effect's flows (C2021) cut to those sent too: an id never sent is never named.
            named = list(piece["effect"].get("evidence") or [])
            out["effect"] = dict(piece["effect"], evidence=[i for i in named if i in ids])
    return out


def sent_evidence(section: dict) -> dict:
    """What the classifier is given of a pack's sdn section, and what its answer may name:
    ``{"detection", "pieces", "ids", "names", "sources"}``, each piece as sent (`as_sent`).
    *ids* every evidence id sent, exactly: each piece's (`piece_id`), the one scheme of what is
    sent and what is accepted (C1969); *names* what an affected device may be (the switch's
    DPID, every host address the evidence holds); *sources* the addresses the detection saw
    sending."""
    from modules.sdn import benign

    stored = list(section.get("pieces") or [])
    # C2305: the figures that tell a transfer from a flood (its rate against its link, the two
    # directions' symmetry, the protocols, the sessions), computed in code from the pack's own
    # counters (`benign.decide`), sent as one more piece for a flood's port; code decides the
    # benign case itself, so this reaches the model only for the rest (a transfer at its
    # link's capacity, a shape that does not hold). A scan's is not sent: its flows are.
    got = benign.decide(section)
    shape = got.get("shape") if got.get("kind") == "transfer" else None
    if shape:
        det_piece = next((p for p in stored if p.get("kind") == "detection"), {})
        stored.append({"kind": "shape", "id": f"shape:{det_piece.get('dpid') or ''}",
                       **{k: v for k, v in shape.items()}})
    ids = {piece_id(p) for p in stored}
    pieces = [as_sent(p, ids) for p in stored]
    det = next((p for p in pieces if p.get("kind") == "detection"), {})
    names = {_canon(det.get("dpid"))} if det.get("dpid") else set()
    # The hosts the topology lists on a port's detection are in the evidence (C2002), so an
    # answer may name them as affected; only the one it names as the source may be acted on.
    on_port = [h.get("address") for h in (det.get("source_from") or {}).get("hosts") or []]
    for addr in [det.get("source")] + list(det.get("targets") or []) + on_port:
        if addr:
            names.add(_canon(addr))
    for p in pieces:
        if p.get("kind") == "flow":
            for k, v in (p.get("match") or {}).items():
                if k.startswith(("ipv4_", "ipv6_")) and isinstance(v, str) and "/" not in v:
                    names.add(_canon(v))
        if p.get("kind") == "sighting" and p.get("dst"):
            names.add(_canon(p["dst"]))
    names.discard("")
    return {"detection": det, "pieces": [p for p in pieces if p is not det], "ids": ids,
            "names": sorted(names), "sources": [s for s in [det.get("source")] if s]}


def check_classification(answer, detection: dict, sent: dict, limits: dict, *, pol: dict,
                         network: str) -> tuple:
    """``(why, params)``: why the answer is refused ("" when it passes), and the action's
    parameters as `build_response` takes them. Compared in code with what was sent: the
    action is the catalogue's and answers the detection's rule, and *network*'s response
    policy *pol* (`policy`) allows it for that rule (`policy_refusal`); no threat proposes no
    action; the source is one the detection saw (its address compared in canonical form), the
    flow the one it names, the hard timeout within the network's ceiling; at least one
    evidence id is cited and every one cited was sent; every affected device was in the
    evidence."""
    action = answer.action_id.value
    p = answer.parameters
    refs = list(answer.evidence_refs or [])
    if not refs:
        return "it cites no evidence id: an answer must rest on what it was given", {}
    stray = [r for r in refs if r not in sent["ids"]]
    if stray:
        return (f"it cites {', '.join(stray[:3])}{' and more' if len(stray) > 3 else ''}, "
                "which the evidence sent does not hold"), {}
    names = set(sent["names"])
    unknown = [d for d in answer.affected_devices if _canon(d) not in names]
    if unknown:
        return (f"it names {', '.join(unknown[:3])} as affected, which the evidence does not "
                f"name (it names {', '.join(sent['names']) or 'nothing'})"), {}
    if not answer.threat_detected and action != NO_ACTION:
        return f"it finds no threat and proposes {action}", {}
    if action == NO_ACTION:
        return "", {}
    rule = (detection or {}).get("rule") or sent["detection"].get("rule")
    if rule not in CATALOGUE[action]["rules"]:
        return (f"{action} answers {', '.join(CATALOGUE[action]['rules'])}, not the "
                f"detection's rule {rule}"), {}
    outside = policy_refusal(network, rule, action, pol)
    if outside:
        return outside, {}
    params = {}
    if action in ("drop_source", "rate_limit_source"):
        seen = [_canon(s) for s in _sources(detection or {}) if _canon(s) in names] or \
            [_canon(s) for s in sent["sources"]]
        if _canon(p.source) not in seen:
            return (f"its source {p.source!r} is not one the detection saw "
                    f"({', '.join(seen) or 'none'})"), {}
        params["source"] = _canon(p.source)
    if action == "remove_flow":
        subject = ((detection or {}).get("subject") or {}).get("value")
        if p.flow != subject:
            return f"its flow {p.flow!r} is not the one the detection names ({subject})", {}
    ceiling = limits["sdn_response_max_seconds"]
    # Only an action that adds a flow carries a hard timeout (C4146: a removal's preview said
    # "for 600 s", the timeout its answer carried, which the removal never has).
    if p.hard_timeout and action in ("drop_source", "rate_limit_source"):
        if not 1 <= p.hard_timeout <= ceiling:
            return (f"its hard timeout {p.hard_timeout} s is outside 1 to {ceiling} s (the "
                    "network's sdn_response_max_seconds)"), {}
        params["hard_timeout"] = p.hard_timeout
    if action == "rate_limit_source" and p.rate:
        if p.rate < 0 or p.burst < 0:
            return f"its rate {p.rate} and burst {p.burst} are not 0 or more", {}
        params.update(rate=p.rate, unit=p.unit.value, burst=p.burst)
    return "", params


def detection_pack(network: str, key: str) -> tuple:
    """``(pack or None, why)``: the evidence pack kept when detection *key* fired on
    *network*: the one its firing entry names, else (it resolved since) the newest SDN pack of
    the network whose alert is that detection."""
    from modules import evidence_pack as EP
    from modules.nsot import listref
    from modules.sdn import detect

    got = detect.read_state()
    pid = ""
    if got["state"] == "ok":
        try:    # keyed by the network's id since C1944, by its display name before
            net = listref.keyed(got["doc"].get("networks"), network) or {}
        except listref.UnknownList:
            net = {}
        pid = ((net.get("firing") or {}).get(key) or {}).get("pack") or ""
    if pid:
        pack, _state, _err = EP.find(pid)
        if pack is not None:
            return pack, ""
    packs = EP.read()
    if packs["state"] == "unreadable":
        return None, f"the evidence packs cannot be read ({packs['error']})"
    for pack in reversed(packs["rows"]):
        if pack.get("store") != detect.STORE or pack.get("network") != network:
            continue
        alert = next((s for s in pack.get("sections") or [] if s.get("name") == "alert"), {})
        if any(p.get("fingerprint") == key for p in alert.get("pieces") or []):
            return pack, ""
    return None, f"no evidence pack was kept for the detection {key} on {network}"


def classify_threat(network: str, detection: dict, *, actor: str, trigger: dict, send=None,
                    today: str = None, clock=time.monotonic) -> dict:
    """S7: classify *detection* (`detect`'s) on *network* with AI, through the gateway, as
    *actor* with *trigger* (`triggers.person` for a person's Classify, `triggers.background`
    for the loop's call; the gateway refuses the latter unless the feature is on for the
    network). Its evidence is the pack kept when it fired (`detection_pack`); see
    `classify_pack` for the answer."""
    pack, why = detection_pack(network, (detection or {}).get("key") or "")
    if pack is None:
        return {"ok": False, "error": "no_pack", "detail": f"{why}; nothing was sent",
                "call_id": "", "cost_usd": 0.0}
    return classify_pack(network, detection, pack, actor=actor, trigger=trigger, send=send,
                         today=today, clock=clock)


def classify_pack(network: str, detection: dict, pack: dict, *, actor: str, trigger: dict,
                  send=None, today: str = None, prompt: tuple = CLASSIFY_PROMPT,
                  intact: bool = True, clock=time.monotonic) -> dict:
    """`classify_threat` with its pack in hand (a stored one, or a recorded case's,
    scripts/nmas-sdn-cases). In order (`CLASSIFY_STEPS`): the pack's hash (*intact* False is a
    case's section, never hashed); the classification marking and the topology class; the
    network's response limits; one call through the gateway; the answer checked in code
    (`check_classification`). The model proposes and never confirms.

    ``{"ok", "error", "detail", "call_id", "cost_usd", "classification", "action", "params",
    "pack_id"}``: *classification* what is shown and kept (the answer's fields, the call's id,
    model and cost); *action* the catalogue action proposed, or ``none``; *params* its checked
    parameters. Refused: *error* names the kind (the gateway's own, ``changed``,
    ``classified``, ``withheld``, ``limits``, ``policy`` or ``couldnt_classify``).

    *took* is where the step's time went, in seconds by *clock* (C1970, the loop's timing
    line): ``prepare`` (`prepare_classify`: the hash, the marking, the limits, the policy and
    the request's blocks), ``gateway`` (`gateway.ask` whole: its gates, the provider's token
    count, the caps' reservation, the send and the record) and ``check`` (the answer checked in
    code and its use recorded); a stage the step did not reach is absent."""
    from modules.ai import gateway

    began = clock()
    took = {}
    # C2305: benign traffic code can decide (a symmetric, bounded TCP transfer under its link's
    # capacity; sessions carrying data) is answered no threat here, with no AI call
    # (`modules/sdn/benign.py`); a pack whose hash does not match is never decided.
    coded = decided_in_code(detection, pack, intact=intact)
    if coded is not None:
        took["decide"] = round(clock() - began, 3)
        return dict(coded, took=took)
    prep = prepare_classify(network, detection, pack, intact=intact)
    if "refused" in prep:
        return dict(prep["refused"], took=took)
    out = dict(prep["out"], took=took)
    subject = prep["subject"]
    asking = clock()
    took["prepare"] = round(asking - began, 3)
    got = gateway.ask(CLASSIFY_FEATURE, tuple(prompt), prep["schema"], prep["parts"],
                      actor=actor, trigger=trigger, context=prep["context"], send=send,
                      today=today, subject=subject, network=network)
    checking = clock()
    took["gateway"] = round(checking - asking, 3)
    done = checked_answer(network, detection, prep, got, out, actor=actor, trigger=trigger)
    if got["ok"]:
        took["check"] = round(clock() - checking, 3)
    return done


#: What a classification decided in code names as its model (C2305): no AI call was made.
CODE_MODEL = "code"


def decided_in_code(detection: dict, pack: dict, *, intact: bool = True):
    """`classify_pack`'s answer for a detection code decides is benign (C2305,
    `benign.decide`), or None: ``{"ok": True, "classification": {... "by_code": True, "model":
    "code", "call_id": "", "cost_usd": 0}, "action": "none", "params": {}, "decided_in_code":
    <the decision>}``. Its action is none, so a person decides and AUTO never acts
    (`loop.verdict_of`). *intact* False is a recorded case's section, never hashed."""
    from modules import evidence_pack as EP
    from modules.sdn import benign

    if intact and not EP.intact(pack):
        return None
    section = _sdn_section(pack)
    got = benign.decide(section)
    if not got["decided"]:
        return None
    det = next((p for p in section.get("pieces") or [] if p.get("kind") == "detection"), {})
    refs = [piece_id(p) for p in section.get("pieces") or []
            if p.get("kind") in ("port", "flow")][:5]
    c = {"reasoning": got["words"], "threat_detected": False, "threat_type": "none",
         "severity": "none", "affected_devices": [], "recommended_action": (
             "no action: " + ("a transfer's traffic" if got["kind"] == "transfer" else
                              "sessions' traffic") + ", watched by the rule"),
         "action_id": NO_ACTION, "parameters": {}, "evidence_refs": refs, "by_code": True,
         "shape": got["shape"], "model": CODE_MODEL, "call_id": "", "cost_usd": 0.0,
         "trigger": "code", "params": {}}
    return {"ok": True, "error": "", "detail": "", "call_id": "", "cost_usd": 0.0,
            "classification": c, "action": NO_ACTION, "params": {},
            "pack_id": (pack or {}).get("id") or "", "decided_in_code": got,
            "source": det.get("source")}


def checked_answer(network: str, detection: dict, prep: dict, got: dict, out: dict, *,
                   actor: str, trigger: dict) -> dict:
    """`classify_pack`'s steps after its call, the one code path a call and an evaluation's
    batched answer share (`classify_packs_batch`): *got* is `gateway.ask`'s result (or a
    batch's for one request, the same shape), *prep* `prepare_classify`'s, *out* the result
    being built. The answer is checked in code (`check_classification`) and its use recorded
    on the call; the result is `classify_pack`'s."""
    from modules.ai import calls, profiles

    sent, v, pol, subject = prep["sent"], prep["limits"], prep["pol"], prep["subject"]
    out.update(call_id=got.get("call_id", ""), cost_usd=got.get("cost_usd", 0.0))
    if not got["ok"]:
        return dict(out, error=got["error"], detail=got.get("detail", ""))
    answer = got["output"]
    why, params = check_classification(answer, detection, sent, v, pol=pol, network=network)
    links = {"page": "/v2/sdn/responses", "anchor": f"sdn-c-{subject['id']}"}
    if why:
        calls.record_use(got["call_id"], "refused by validation", actor=actor, detail=why,
                         links=links)
        # *proposed*: what the refused answer named, for an evaluation to grade (C2023).
        return dict(out, error="couldnt_classify", why=why, proposed=answer.action_id.value,
                    detail=f"couldn't classify: {why}; nothing of the answer is used")
    action = answer.action_id.value
    calls.record_use(got["call_id"], f"proposed: {action}" if action != NO_ACTION
                     else "shown: no catalogue action", actor=actor, links=links)
    shown = apply_floor(answer.model_dump(mode="json"), sent["detection"])
    shown.update(call_id=got["call_id"], cost_usd=got.get("cost_usd", 0.0),
                 model=profiles.TASKS[CLASSIFY_FEATURE]["model"],
                 trigger=(trigger or {}).get("kind", ""), params=params)
    return dict(out, ok=True, classification=shown, action=action, params=params)


def batch_custom_id(case_n, prompt: tuple, run: int) -> str:
    """A batched classify request's custom_id: the case, the prompt's version and the run
    (``c3-sdn_classify-v3-r0``), in the provider's shape (letters, digits, _ and -, at most
    64)."""
    return f"c{case_n}-{prompt[0]}-v{int(prompt[1])}-r{int(run)}"


def classify_packs_batch(network: str, items: list, runs: int, *, actor: str, trigger: dict,
                         prompt: tuple = CLASSIFY_PROMPT, intact: bool = True,
                         pol: dict = None, stop_usd: float = None, today: str = None,
                         provider=None, sleep=None, clock=None) -> dict:
    """An evaluation round of the classifier as one batch (PHASE8_PLAN 15.12, the batch path;
    `gateway.ask_batch`, which refuses any trigger but an evaluation's): each of *items*
    (``{"n", "detection", "pack"}``) asked *runs* times with *prompt*. Each request is what
    `classify_pack` would send (`prepare_classify`, the one request path), and each answer is
    checked as `classify_pack` checks it (`checked_answer`). *pol* (`policy_of` of a policy
    value) asks under that policy in place of the network's, C2023's replay; never a call's.

    ``{"ok", "error", "detail", "batch_id", "cost_usd", "worst_usd", "results": {custom_id:
    classify_pack's result with "n" and "run"}}``. An item refused before any call (its pack
    changed, the network marked, no limits) is its result in every run, with nothing sent."""
    from modules.ai import gateway

    batch_requests, preps, results = [], {}, {}
    for item in items:
        prep = prepare_classify(network, item["detection"], item["pack"], intact=intact,
                                pol=pol)
        # C2305: what `classify_pack` decides in code is decided here too, with no request,
        # so an evaluation scores the path a call takes.
        coded = decided_in_code(item["detection"], item["pack"], intact=intact)
        for run in range(int(runs)):
            cid = batch_custom_id(item["n"], prompt, run)
            meta = {"n": item["n"], "run": run}
            if coded is not None:
                results[cid] = dict(coded, **meta)
                continue
            if "refused" in prep:
                results[cid] = dict(prep["refused"], **meta)
                continue
            preps[cid] = (item, prep, meta)
            batch_requests.append({"custom_id": cid, "feature": CLASSIFY_FEATURE,
                                   "prompt": tuple(prompt), "schema": prep["schema"],
                                   "parts": prep["parts"], "context": prep["context"],
                                   "subject": prep["subject"]})
    if not batch_requests:
        return {"ok": False, "error": "nothing_sent", "detail": "every case was refused "
                "before a batch was built (each result names why); nothing was sent",
                "batch_id": "", "cost_usd": 0.0, "worst_usd": 0.0, "results": results}
    got = gateway.ask_batch(batch_requests, actor=actor, trigger=trigger, today=today,
                            stop_usd=stop_usd, provider=provider, sleep=sleep, clock=clock)
    for cid, (item, prep, meta) in preps.items():
        one = got["results"].get(cid)
        if one is None:
            results[cid] = dict(prep["out"], error=got["error"] or "no_result",
                                detail=got["detail"] or "the batch returned no result for it",
                                **meta)
            continue
        results[cid] = dict(checked_answer(network, item["detection"], prep, one,
                                           dict(prep["out"]), actor=actor, trigger=trigger),
                            **meta)
    return {"ok": got["ok"], "error": got["error"], "detail": got["detail"],
            "batch_id": got["batch_id"], "worst_usd": got["worst_usd"],
            "cost_usd": round(sum(float(r.get("cost_usd") or 0) for r in results.values()), 6),
            "results": results}


def prepare_classify(network: str, detection: dict, pack: dict, *, intact: bool = True,
                     pol: dict = None) -> dict:
    """`classify_pack`'s steps before its call, the one code path a call and an evaluation's
    batched request share (C2023: a prompt replayed under several response policies): the
    pack's hash (*intact*), the classification marking, the topology class, the network's
    response limits and its response policy, then the request's parts. ``{"refused":
    <classify_pack's refusal, nothing sent>}``, or ``{"out", "schema", "parts", "context",
    "subject", "sent", "limits", "pol", "rule", "allowed"}``: *parts* the data blocks
    (`request_blocks`), *context* the catalogue the policy allows for the detection's rule
    (`catalogue_for_ai`: **the policy is part of what the classifier is sent**), *limits* the
    network's values. *pol* (`policy_of` of a policy value) replaces the network's policy for
    an evaluation's replay; `classify_pack` never passes it, so a call is always asked under
    the network's own, and every preview and confirm checks the network's own
    (`policy_refusal`)."""
    from modules import evidence_pack as EP
    from modules.ai import egress_classes
    from modules.sdn import flow_ops

    pack_id = (pack or {}).get("id") or ""
    out = {"ok": False, "error": "", "detail": "", "call_id": "", "cost_usd": 0.0,
           "classification": None, "action": "", "params": {}, "pack_id": pack_id}

    def refused(error, detail):
        return {"refused": dict(out, error=error, detail=detail)}

    if intact and not EP.intact(pack):
        return refused("changed", "the evidence pack's hash does not match: it changed since "
                       "it was kept, so it is not classified; nothing was sent")
    marked = egress_classes.classification_marking(network)
    if marked:
        return refused("classified", f"{network} carries the classification marking "
                       f"{marked!r}, which forces AI off; nothing was sent")
    gate = egress_classes.sdn_state_allowed(network)        # C2493: both classes
    if not gate["allowed"]:
        return refused("withheld", "the detection's flows and port rates are device state, "
                       "read around its switches and hosts (the topology class), and "
                       f"{gate['why']}; nothing was sent")
    limits = flow_ops.settings_of(network)
    if not limits["ok"]:
        return refused("limits", f"{limits['error']}; nothing was sent")
    pol = policy(network) if pol is None else pol
    if not pol["ok"]:
        return refused("policy", f"{pol['error']}; nothing was sent")
    section = _sdn_section(pack)
    sent = sent_evidence(section)
    if not sent["detection"]:
        return refused("no_pack", "the pack holds no SDN detection to classify; nothing was "
                       "sent")
    rule = (detection or {}).get("rule") or sent["detection"].get("rule")
    allowed = (pol["rules"].get(rule) or {}).get("allowed") or []
    v = limits["values"]
    return {"out": out, "schema": ThreatAssessment, "sent": sent, "limits": v, "pol": pol,
            "rule": rule, "allowed": list(allowed),
            "parts": request_blocks(sent, section, v),
            "context": {"catalogue": json.dumps(catalogue_for_ai(allowed), sort_keys=True,
                                                separators=(",", ":"))},
            "subject": {"kind": "sdn_detection", "id": (detection or {}).get("key") or "",
                        "rule": (detection or {}).get("rule") or "", "devices": []}}


#: The least severity an unauthorised flow's effect allows (C2021; the operator's ruling of
#: 2026-10-28: a floor in code, the model may raise it, never lower it). A flow that undoes a
#: Mercury mitigation (lifts), overrides Mercury's flow (shadows), sends traffic elsewhere
#: (diverts) or silently drops it (drops) is at least high; forwards and unknown have none.
#: C2367 (the operator's decision, 2026-11-03): a flow that still delivers the traffic and
#: copies it out a port the controller would not use (mirrors) is at least high, for
#: confidentiality; one that still delivers it and copies it only to the controller
#: (copies_to_controller) is low to medium, control-plane load and visibility, so its floor is
#: that range's least, low (a floor is a minimum: medium would raise the decided low).
SEVERITY_FLOOR = {"lifts": "high", "shadows": "high", "diverts": "high", "drops": "high",
                  "mirrors": "high", "copies_to_controller": "low"}
#: How a floor's words name an effect whose class is not itself a verb.
EFFECT_WORDS = {"copies_to_controller": "copies its traffic to the controller"}
SEVERITIES = ("none", "low", "medium", "high", "critical")


#: C2306 (the operator's C1994 ruling, a floor in code that the model may raise and never lower,
#: applied to a flood; the agent's recommended option under the Phase 7 mode, 2026-12-30): a
#: detection measured in packets a second (the flood rule's held rate, or the high packet rate
#: rule's) whose rate is at least `RATE_FLOOR_FACTOR` times its own threshold is at least
#: `RATE_FLOOR` once the classifier finds a threat. The factor is the flood rule's own default
#: (`sdn_flood_factor`, 5); a port-count scan has no rate floor. Measured on every recorded,
#: held-out and blind flood case (C2306's 46 of 90 misses were "medium, expected high"): the
#: least such threat is 680 packets a second against a threshold of 100 (F6 1 of 8).
RATE_FLOOR, RATE_FLOOR_FACTOR = "high", 5


def _rate_floor(detection: dict) -> dict:
    """The floor *detection*'s measured packet rate sets (`RATE_FLOOR`), or ``{}``."""
    m = (detection or {}).get("measurement") or {}
    limit = ((detection or {}).get("threshold") or {}).get("value")
    try:
        rate, limit = float(m.get("value")), float(limit)
    except (TypeError, ValueError):
        return {}
    if m.get("unit") != "pps" or limit <= 0 or rate < RATE_FLOOR_FACTOR * limit:
        return {}
    return {"severity": RATE_FLOOR,
            "words": f"at least {RATE_FLOOR}: the port received {rate:,.0f} packets a second, "
                     f"at least {RATE_FLOOR_FACTOR} times its threshold of {limit:g} (measured "
                     "in code from the switch's counters)"}


def severity_floor(detection: dict) -> dict:
    """The floor *detection*'s effect sets: ``{"severity", "words"}``, or ``{}`` for none; a
    detection with no effect, the floor its measured packet rate sets (`_rate_floor`, C2306)."""
    eff = (detection or {}).get("effect") or {}
    floor = SEVERITY_FLOOR.get(eff.get("class") or "")
    if not floor:
        return _rate_floor(detection)
    return {"severity": floor,
            "words": f"at least {floor}: the flow "
                     f"{EFFECT_WORDS.get(eff.get('class'), eff.get('class'))} (its "
                     "effect, decided in "
                     "code from the switch's table)"}


def apply_floor(shown: dict, detection: dict) -> dict:
    """*shown* (a classification that passed the check) with its severity raised to the
    effect's floor when the model rated it lower, the model's own rating kept beside it; a
    classification finding no threat is left as it is."""
    floor = severity_floor(detection)
    sev = str(shown.get("severity") or "none")
    if not floor or not shown.get("threat_detected") or sev not in SEVERITIES or \
            SEVERITIES.index(sev) >= SEVERITIES.index(floor["severity"]):
        return shown
    return dict(shown, severity=floor["severity"], severity_from_model=sev,
                severity_floor=floor["words"])


def request_blocks(sent: dict, section: dict, limits: dict) -> dict:
    """The classifier's data blocks, one shape for a detection's pack (`classify_pack`) and a
    collection (`prepare_collection`): the detection, the evidence pieces as sent with their
    counts, the names a device may be given, and the network's response *limits* (its
    timeouts) with the rate-limit's default for the rule a response answers (`rate_limit_default`,
    C4177: a scan's in packets a second, which a kbit/s copy is refused against)."""
    return {
        "detection": json.dumps(sent["detection"], sort_keys=True, separators=(",", ":")),
        "evidence": json.dumps({"pieces": sent["pieces"], "counts": section.get("counts"),
                                "total_flows": section.get("total"),
                                "subset": bool(section.get("subset"))},
                               sort_keys=True, separators=(",", ":")),
        "names": json.dumps(sent["names"]),
        "limits": json.dumps({"hard_timeout_default_s":
                              limits["sdn_response_hard_timeout_seconds"],
                              "hard_timeout_max_s": limits["sdn_response_max_seconds"],
                              "rate_limit_default": rate_limit_default(
                                  answered_rule(sent["detection"]))}, sort_keys=True),
    }


# ─────────────────────────────── a collection no rule fired on (objective 2.3, false positives)

#: The prompt for a collection no rule fired on (scripts/nmas-sdn-classify-normal): the loop's
#: own, `CLASSIFY_PROMPT` (the operator, 2026-10-27: Lab 8's objective 2.3 asks whether the
#: classifier false-positives on normal traffic, so it is the same prompt the loop uses; the
#: detection piece says no rule fired). v2, written for this path alone, is kept as the record.
COLLECTION_PROMPT = CLASSIFY_PROMPT
#: What a collection's request names as its detection: none fired.
NO_DETECTION_WORDS = ("no detection rule fired on this collection: assess whether the "
                      "evidence shows a threat the rules did not find")


#: The most port rows a collection's request sends, the busiest by packet rate (C1992), as
#: `detect.SECTION_FLOWS` bounds its flows; the rest are counted (``ports_read``).
COLLECTION_PORTS = 50


def collection_request(network: str, collected: dict, allowed, limits: dict) -> dict:
    """What scripts/nmas-sdn-classify-normal sends for *collected* (`collect_threat_data`'s
    answer on *network*), built with NO detection: ``{"section", "sent", "data", "context"}`` in
    `classify_pack`'s blocks (`request_blocks`). Its detection piece says no rule fired
    (``rule`` none, `NO_DETECTION_WORDS`), naming the switches and the collection's time. The
    evidence: the busiest port rows read (their rates; at most `COLLECTION_PORTS`, the rest
    counted), the network's busiest flows (at most
    `detect.SECTION_FLOWS` by packets, the rest counted) and each switch's coverage, each with
    its id; *sent*'s ids are exactly the pieces' (`sent_evidence`), so every id sent may be
    cited, and its names add each switch's DPID. The catalogue is the *allowed* actions'
    (`catalogue_for_ai`). Reads nothing: a dry run shows exactly this."""
    from modules.sdn import detect

    switches = [(c, s) for c in (collected or {}).get("controllers") or []
                for s in c.get("switches") or []]
    flows = [f for _c, s in switches for f in s.get("flows") or [] if f.get("id")]
    busiest = sorted(flows, key=lambda f: -(f.get("packet_count") or 0))[:detect.SECTION_FLOWS]
    dpids = [s.get("dpid_hex") for _c, s in switches if s.get("dpid_hex")]
    det = {"kind": "detection", "id": f"collection:{collected.get('collected_at') or ''}",
           "rule": "none", "title": "No detection", "words": NO_DETECTION_WORDS,
           "network": network, "collected_at": collected.get("collected_at") or "",
           "collection_state": collected.get("state") or "", "switches": dpids,
           "connections": sorted({str(c.get("connection")) for c, _s in switches}),
           "evidence": []}
    pieces = [det]
    ports = [dict(p, kind="port", sample=s.get("sample")) for _c, s in switches
             for p in s.get("ports") or [] if p.get("id")]
    # The busiest ports by packet rate, as the flows are bounded (C1992: every port of a few
    # hundred switches passed the model's window); the rest counted (``ports_read``).
    kept = {id(p) for p in sorted(ports, key=lambda p: -((p.get("rx_pps") or 0)
                                                         + (p.get("tx_pps") or 0)))
            [:COLLECTION_PORTS]}
    pieces += [p for p in ports if id(p) in kept]
    pieces += [detect.flow_piece(f) for f in busiest]
    for _c, s in switches:
        pieces.append({"kind": "coverage", "dpid": s.get("dpid_hex"), **(s.get("coverage") or {
            "granularity": "not read", "words": "this switch's flows could not be read"})})
    section = {"pieces": pieces, "total": len(flows),
               "subset": len(flows) > len(busiest) or len(ports) > len(kept),
               "counts": {"switches": len(switches), "flows": len(busiest),
                          "ports": len(kept), "ports_read": len(ports)}}
    sent = sent_evidence(section)
    sent["names"] = sorted(set(sent["names"]) | {_canon(d) for d in dpids})
    return {"section": section, "sent": sent, "data": request_blocks(sent, section, limits),
            "context": {"catalogue": json.dumps(catalogue_for_ai(allowed), sort_keys=True,
                                                separators=(",", ":"))}}


def network_actions(pol: dict) -> list:
    """Every catalogue action *pol* allows for some rule, in the catalogue's order: what a
    collection's request offers, where no rule names one."""
    allowed = {a for r in (pol.get("rules") or {}).values() for a in r.get("allowed") or []}
    return [a for a in CATALOGUE if a in allowed]


def prepare_collection(network: str, collected: dict) -> dict:
    """Everything before the call that classifies a collection NO rule fired on
    (`collect_threat_data`'s answer *collected* on *network*; the Lab 8 walk's objective 2.3,
    scripts/nmas-sdn-classify-normal, which makes the call as an evaluation): the same gates as
    `classify_pack` in its order (the classification marking, the topology class, the
    network's limits, its response policy), and before them a collection of another network or
    one that read no switch; then the request (`collection_request`). ``{"ok", "error",
    "detail", "req", "pol", "limits", "subject", "sent"}``: refused, *error* names the kind and
    *detail* says why, "nothing was sent"; *sent* the ids and pieces the request holds.

    **No module calls the gateway for it**: an AI call from Mercury's code starts only from a
    gated POST (tests/test_ai_entry_points.py), and this is an operator's evaluation, run by
    the script, which asks through the gateway with an evaluation's trigger."""
    from modules.ai import egress_classes
    from modules.sdn import flow_ops

    out = {"ok": False, "error": "", "detail": "", "req": None, "pol": None, "limits": None,
           "subject": None, "sent": {}}
    collected = collected or {}
    if collected.get("network") != network:
        return dict(out, error="collection", detail=(
            f"the collection is {collected.get('network')!r}'s, not {network!r}'s; nothing "
            "was sent"))
    switches = (collected.get("summary") or {}).get("switches") or 0
    if not switches:
        return dict(out, error="no_collection", detail=(
            f"the collection read no switch ({collected.get('state')}"
            + (f": {collected.get('error') or collected.get('words')}"
               if collected.get("error") or collected.get("words") else "")
            + "); nothing was sent"))
    marked = egress_classes.classification_marking(network)
    if marked:
        return dict(out, error="classified", detail=f"{network} carries the classification "
                    f"marking {marked!r}, which forces AI off; nothing was sent")
    gate = egress_classes.sdn_state_allowed(network)        # C2493: both classes
    if not gate["allowed"]:
        return dict(out, error="withheld", detail="the collection's flows and port rates are "
                    "device state, read around its switches and hosts (the topology class), "
                    f"and {gate['why']}; nothing was sent")
    limits = flow_ops.settings_of(network)
    if not limits["ok"]:
        return dict(out, error="limits", detail=f"{limits['error']}; nothing was sent")
    pol = policy(network)
    if not pol["ok"]:
        return dict(out, error="policy", detail=f"{pol['error']}; nothing was sent")
    req = collection_request(network, collected, network_actions(pol), limits["values"])
    sent = req["sent"]
    return dict(out, ok=True, req=req, pol=pol, limits=limits["values"],
                subject={"kind": "sdn_collection", "id": collected.get("collected_at") or "",
                         "rule": "", "devices": []},
                sent={"ids": len(sent["ids"]), "pieces": len(sent["pieces"]) + 1,
                      "flows_total": req["section"]["total"],
                      "flows_sent": req["section"]["counts"]["flows"]})


def judge_collection(network: str, answer, prepared: dict) -> dict:
    """The classifier's *answer* about a collection (`prepare_collection`'s *prepared*), as
    the evaluation reports it: ``{"assessment", "threat_detected", "check"}``, *assessment*
    the answer's fields as the model gave them, *check* ``{"passed", "why", "params"}`` the
    same check as a detection's (`check_classification`, against the request's detection, rule
    none: an action proposed with no rule fired is refused by it). **A threat found on a
    collection no rule fired on is a false positive to report, never refused away.**"""
    sent = prepared["req"]["sent"]
    why, params = check_classification(answer, sent["detection"], sent, prepared["limits"],
                                       pol=prepared["pol"], network=network)
    return {"assessment": answer.model_dump(mode="json"),
            "threat_detected": bool(answer.threat_detected),
            "check": {"passed": not why, "why": why, "params": params}}


def catalogue_for_ai(allowed) -> list:
    """The response catalogue as the classifier is given it: of the actions *allowed* (the
    network's response policy for the detection's rule, `policy`), each one's id, what it
    does, its risk, the rules it answers and the parameters it takes, in the policy's order,
    the first marked ``default`` (the network's default for the rule, which prompt v3 tells
    the model to take; C1988); and ``none``. An action the policy does not allow is never
    listed (the check refuses it anyway, `check_classification`)."""
    takes = {"drop_source": ["source", "hard_timeout"],
             "rate_limit_source": ["source", "hard_timeout", "rate", "unit", "burst"],
             "remove_flow": ["flow"]}
    ordered = [k for k in dict.fromkeys(allowed or ()) if k in CATALOGUE]
    out = [{"action_id": k, "label": CATALOGUE[k]["label"], "does": CATALOGUE[k]["words"],
            "risk": CATALOGUE[k]["risk"], "answers": list(CATALOGUE[k]["rules"]),
            "parameters": takes[k], "default": i == 0} for i, k in enumerate(ordered)]
    out.append({"action_id": NO_ACTION, "label": "No catalogue action",
                "does": "nothing is proposed; a person decides", "risk": "none",
                "answers": list(RULES), "parameters": []})
    return out


def detection_frequency(network: str, now: float = None, days: int = 30) -> dict:
    """How often a detection rule fired on *network* (a list's folder name), for the
    background feature's estimate (`background.FEATURES`): ``{"per_day", "basis"}``, from the
    network's own detection history, the SDN transitions in the alert history over the last
    *days* days. Measured over the days the history covers (from its first SDN row in the
    window, at least one); with no SDN row for the network, unknown (None), never guessed.

    **Measured in whole UTC days, so the answer moves only when the measurement does
    (C1954):** the window starts at the UTC midnight *days* days before today's, and the span
    is the count of UTC midnights from the first SDN row's day to today's (at least one), so
    within a day the figures and the basis change only when a detection is recorded. The
    estimate's digest is taken over them (`background.estimate`), and an admin's Turn on is
    refused only when they moved; a span in fractions of a day grew with the clock and moved
    the digest within about three minutes. They can still move at a UTC midnight, once a
    day."""
    from modules import alert_history
    from modules.config import list_slug
    from modules.sdn import detect

    now = time.time() if now is None else now
    got = alert_history.read()
    if got["state"] == "unreadable":
        return {"per_day": None, "basis": ("unknown: the alert history cannot be read "
                                           f"({got['error']})")}
    today = int(now // 86400)
    since = (today - days) * 86400
    rows = [r for r in alert_history.transitions(got["rows"])
            if r.get("store") == detect.STORE
            and network in {list_slug(n) for n in r.get("networks") or []}]
    stamped = [(alert_history.epoch(r.get("at")), r) for r in rows]
    stamped = [(t, r) for t, r in stamped if t is not None and t >= since]
    if not stamped:
        return {"per_day": None, "basis": (f"unknown: no SDN detection is in {network}'s alert "
                                           f"history in the last {days} days (the loop has not "
                                           "run there, or nothing fired)")}
    fired = sum(1 for _t, r in stamped if r.get("to") == "condition")
    first = min(t for t, _r in stamped)
    span = max(today - int(first // 86400), 1)
    return {"per_day": round(fired / span, 3),
            "basis": (f"measured: {fired} detection(s) fired on {network} over the "
                      f"{span} whole UTC day(s) its alert history covers since "
                      f"{_iso(first)}")}


# ───────────────────────────────────────────────────────────────────────────── respond (S8)

#: The response catalogue: each action, its risk class, the rules it answers and its words.
CATALOGUE = {
    "drop_source": {"risk": "low", "rules": ("scan", "flood"),
                    "label": "Drop traffic from the source",
                    "words": "one flow dropping every packet from the source on the switch, "
                             "until its hard timeout"},
    "rate_limit_source": {"risk": "low", "rules": ("flood", "scan"),
                          "label": "Rate-limit the source",
                          "words": "one meter with a single drop band, and the source's flows to "
                                   "each destination through it, until their hard timeout"},
    "remove_flow": {"risk": "medium", "rules": ("unauthorised_flow",),
                    "label": "Remove the unauthorised flow",
                    "words": "the flow removed by delete-strict, and Mercury's own flow put back "
                             "where it displaced one"},
}
RISKS = ("low", "medium")
#: The rules a response answers, in the order SDN › Responses draws them.
RULES = ("scan", "flood", "unauthorised_flow")
#: Each rule's default action where the network sets no response policy (`DEFAULT_POLICY`'s
#: first entries): the action proposed when no classifier advises (C1843). What decides an
#: action is the network's policy (`policy`), never this table.
DEFAULT_ACTION = {"scan": "drop_source", "flood": "rate_limit_source",
                  "unauthorised_flow": "remove_flow"}
#: The response policy's setting (`modules/settings_schema.py`): for each rule, the catalogue
#: actions a response to it may take on the network, the first its default.
POLICY_KEY = "sdn_response_policy"
#: The policy where none is set, reproducing every release before it: each rule may take
#: every catalogue action that answers it, its default first.
DEFAULT_POLICY = {"scan": ["drop_source", "rate_limit_source"],
                  "flood": ["rate_limit_source", "drop_source"],
                  "unauthorised_flow": ["remove_flow"]}


class PolicyRefused(ValueError):
    """A response policy not saved, in words."""


def answering(rule: str) -> list:
    """The catalogue actions that answer *rule*, in the catalogue's order."""
    return [a for a, e in CATALOGUE.items() if rule in e["rules"]]


#: The watched detections a person may turn into a response (C2313's condition, the operator's
#: decision of 2026-11-03, option (i)), each with the rule it is answered and checked as: a
#: large-packet stream (High packet rate, basis ``large_packets``) is the flood rule's held
#: candidate (`detect.flood` held it over the flood's threshold and window, then judged its
#: packets too large to call a flood), so a person's response to it is the flood rule's, under
#: the flood rule's response policy. A policy that forbids rate-limiting floods forbids it here.
#: A High packet rate itself (basis ``rate``: a port's rate on a switch whose flows name no
#: transport ports, so no destination ports can be counted) is the scan rule's, under the scan
#: rule's policy (C4124, the operator's decision of 2026-11-20: proposed by a person in HITL
#: only; AUTO never acts on it, since only a person makes a watched row a response).
PERSON_ANSWERED = {("high_rate", "large_packets"): "flood", ("high_rate", "rate"): "scan"}
#: The one action a person proposes from a watched row: a rate limit, its parameters the
#: catalogue's defaults (`RATE_LIMIT_DEFAULT`), changed in the preview.
PERSON_ACTION = "rate_limit_source"
#: What each watched basis is, in a refusal's and a proposal's words.
PERSON_WORDS = {"large_packets": "a large-packet stream", "rate": "a High packet rate"}


def answered_rule(detection: dict) -> str:
    """The rule a response to *detection* answers, and is checked against the network's response
    policy as: a watched large-packet stream's is the flood rule, a watched High packet rate's
    the scan rule (`PERSON_ANSWERED`); every other detection's is its own rule."""
    d = detection or {}
    return PERSON_ANSWERED.get((d.get("rule"), d.get("basis")), d.get("rule") or "")


def person_proposal_refusal(network: str, detection: dict, action: str = PERSON_ACTION,
                            pol: dict = None) -> str:
    """Why a person may not propose *action* from the watched *detection* on *network*, or "":
    it must be a large-packet stream or a High packet rate (`PERSON_ANSWERED`), naming a source
    to act on (or hosts to choose among, or a port whose host the preview looks up), and the
    network's response policy (*pol*, read when not given) must allow *action* for the rule it
    is answered as, the flood rule's or the scan rule's (`policy_refusal`, the one check, naming
    the action, the rule and the actions the policy allows). Reads nothing but the policy:
    drawn on the watching row, and checked again by its route."""
    d = detection or {}
    rule = PERSON_ANSWERED.get((d.get("rule"), d.get("basis")))
    if rule is None:
        return (f"only a watched large-packet stream or High packet rate (High packet rate, "
                f"basis large_packets or rate) is proposed by a person; this one is "
                f"{d.get('rule') or 'no rule'}, basis {d.get('basis') or 'none'}")
    choice = source_choice(d)
    if choice["state"] in NOTHING_TO_CHOOSE:
        return (f"the watched stream names no source to rate-limit: "
                f"{choice['words'] or 'its port has no host to act on'}")
    refusal = policy_refusal(network, rule, action, pol)
    if refusal:
        what = PERSON_WORDS.get(d.get("basis"), "a watched row")
        held = " held candidate" if rule == "flood" else ""
        return f"{what} is checked as the {rule} rule's{held}: {refusal}"
    return ""


def policy_problems(value) -> list:
    """Why *value* is not a response policy, each in words naming the rule, the action and
    the actions allowed for it (none when it is one): a mapping naming every rule (`RULES`) and
    nothing else, each a non-empty list of distinct catalogue actions, each answering that
    rule."""
    if not isinstance(value, dict):
        return [f"is {type(value).__name__}, not a mapping of each rule to its actions"]
    out = []
    stray = sorted(str(k) for k in value if k not in RULES)
    if stray:
        out.append(f"names {', '.join(stray)}, which no detection rule is (the rules are "
                   f"{', '.join(RULES)})")
    for rule in RULES:
        can = answering(rule)
        got = value.get(rule)
        if not isinstance(got, list) or not got:
            out.append(f"gives {rule} no action (one or more of {', '.join(can)} answer it)")
            continue
        for a in got:
            if not isinstance(a, str) or a not in CATALOGUE:
                out.append(f"gives {rule} {a!r}, which is not in the response catalogue "
                           f"({', '.join(CATALOGUE)})")
            elif a not in can:
                out.append(f"gives {rule} {a}, which answers "
                           f"{', '.join(CATALOGUE[a]['rules'])}, not {rule} (the actions that "
                           f"answer {rule}: {', '.join(can)})")
        twice = sorted({str(a) for a in got if got.count(a) > 1})
        if twice:
            out.append(f"names {', '.join(twice)} twice for {rule}")
    return out


def policy(network: str) -> dict:
    """*network*'s response policy, the one read of it: ``{"ok", "error", "rules"}``, *rules*
    each rule's ``{"allowed": [...], "default": <the first>}``. Where nothing answers (unset
    everywhere, as every other SDN setting reads) it is `DEFAULT_POLICY`, the schema's own. A
    setting that cannot be read, or is not a policy (`policy_problems`), **fails closed**: *ok*
    False, *rules* empty (no action allowed for any rule) and *error* naming why; it is never
    read as every action."""
    from modules import list_settings

    try:
        got = list_settings.value(network, POLICY_KEY, DEFAULT_POLICY)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        return {"ok": False, "rules": {},
                "error": (f"{network}'s {POLICY_KEY} could not be read ({type(exc).__name__}: "
                          f"{exc}), so no response action is allowed")}
    return policy_of(got, network)


def policy_of(value, network: str = "") -> dict:
    """*value* (a policy as the setting holds it: each rule's actions, the default first) as
    `policy` answers it, the one shaping of it (`policy` for a network's own; an evaluation's
    replay under a permutation, C2023): ``{"ok", "error", "rules"}``. Not a policy
    (`policy_problems`) fails closed: *ok* False, no action allowed for any rule."""
    problems = policy_problems(value)
    if problems:
        whose = f"{network}'s {POLICY_KEY}" if network else f"the {POLICY_KEY}"
        return {"ok": False, "rules": {},
                "error": (f"{whose} {'; '.join(problems)}, so no response "
                          "action is allowed until it is set again (SDN › Responses, the rules)")}
    return {"ok": True, "error": "",
            "rules": {r: {"allowed": list(value[r]), "default": value[r][0]} for r in RULES}}


def policy_refusal(network: str, rule: str, action: str, pol: dict = None) -> str:
    """Why *action* may not answer a detection of *rule* on *network* under its response
    policy (*pol*, read when not given), or "": the one check a classification, a preview and
    a confirm make (`check_classification`, `build_response`, `respond_to_threat`), naming the
    action, the rule, the network and the actions it allows."""
    pol = policy(network) if pol is None else pol
    if not pol.get("ok"):
        return pol.get("error") or f"{network}'s response policy could not be read"
    allowed = (pol["rules"].get(rule) or {}).get("allowed") or []
    if action not in allowed:
        return (f"{action} is outside {network}'s response policy for {rule}, which allows "
                f"{', '.join(allowed) or 'no action'}")
    return ""


def _policy_lock():
    import os

    from modules import config
    from modules.filestore import PathLock

    return PathLock(lambda: os.path.join(config.DATA_DIR, "sdn_response_policy"))


def policy_words(allowed: dict) -> str:
    """A policy's lists in words: ``scan: rate_limit_source (default); flood: …``."""
    return "; ".join(f"{r}: " + ", ".join(
        f"{a} (default)" if i == 0 else a for i, a in enumerate(allowed.get(r) or []))
        for r in RULES)


def save_policy(network: str, value: dict, *, actor: str, actor_verified: str = "",
                loaded=None) -> dict:
    """Set *network*'s response policy to *value* (each rule's actions, the default first) as
    *actor*, a verified person, recorded in the network's settings record with the policy
    before and after. *loaded* is the policy as the form that sent it drew it (each rule's
    list), or ``"unreadable"`` when it drew one that could not be read; with it, a save is
    refused when the stored policy moved since (CONCURRENCY_AUDIT R17's rule), naming both.
    Raises `PolicyRefused` naming why; ``{"ok", "network", "before", "after", "unchanged",
    "recorded"}``."""
    from modules import list_settings as L

    if not actor or actor_verified in ("", "none"):
        raise PolicyRefused("the response policy is set by a verified person")
    problems = policy_problems(value)
    if problems:
        raise PolicyRefused(f"the policy {'; '.join(problems)}")
    after = {r: list(value[r]) for r in RULES}
    with _policy_lock():
        now = policy(network)
        before = {r: now["rules"][r]["allowed"] for r in RULES} if now["ok"] else None
        if loaded is not None:
            drawn = loaded if loaded == "unreadable" else {r: list((loaded or {}).get(r) or [])
                                                           for r in RULES}
            held = before if before is not None else "unreadable"
            if drawn != held:
                raise PolicyRefused(
                    f"{network}'s response policy moved since the page drew it (drawn: "
                    f"{drawn if drawn == 'unreadable' else policy_words(drawn)}; now: "
                    f"{policy_words(before) if before else 'unreadable, ' + now['error']}): "
                    "nothing was saved; look at it again")
        if before == after:
            return {"ok": True, "network": network, "before": before, "after": after,
                    "unchanged": True, "recorded": False}
        got = L.write(network, {POLICY_KEY: after}, actor=actor)
        if not got.get("ok"):
            raise PolicyRefused(got.get("error") or "the setting could not be written")
    entry = L._record(network, {"kind": "sdn_response_policy", "group": POLICY_KEY,
                                "written": [POLICY_KEY], "before": before, "after": after,
                                "actor": actor, "actor_verified": actor_verified})
    log.info("sdn: %s set %s's response policy (%s)", actor, network, policy_words(after))
    return {"ok": True, "network": network, "before": before, "after": after,
            "unchanged": False, "recorded": entry.get("recorded", False)}
#: The rate-limit's defaults: NOT measured, a starting point the person changes in the preview.
RATE_LIMIT_DEFAULT = {"unit": "kbps", "rate": 1000, "burst": 100}
#: A scan's rate limit is in packets a second (the operator, 2026-11-20: a 1 Mbit/s cap does not
#: slow a 250 pps SYN scan, whose packets are about 60 bytes): the default for the scan rule and
#: for a High packet rate answered as the scan rule's (C4124, `answered_rule`), a kbit/s one
#: refused for it. A large-packet stream is answered as the flood rule's, in kbit/s. NOT
#: measured either: a starting point the person changes in the preview.
SCAN_RATE_LIMIT_DEFAULT = {"unit": "pktps", "rate": 20, "burst": 10}


def rate_limit_default(rule: str) -> dict:
    """The rate limit's default parameters for a response answering *rule* (`answered_rule`)."""
    return dict(SCAN_RATE_LIMIT_DEFAULT if rule == "scan" else RATE_LIMIT_DEFAULT)


RATE_UNITS = {"kbps": "KBPS", "pktps": "PKTPS"}


def source_drop_refusal(network: str, detection: dict) -> str:
    """Why the protected set would refuse a drop of *detection*'s source on its switch, or
    "": `protected.flow_refusal` over the drop's own add (the source's match, the response's
    writer), the controller's control channel included. A response matches one source's
    address with every destination, so on a network whose untouchable classes (management,
    the control channel) it meets and does not own, a drop is refused (the Lab 9 hardware,
    2026-11-20). Read when a response is proposed, kept with it, never on a page load."""
    from modules import protected
    from modules.sdn import connections

    source = detection.get("source")
    if not source:
        return ""
    try:
        match = _source_match(source)
    except ResponseRefused as exc:
        return str(exc)
    conn = next((c for c in connections.connections(network).get("connections") or []
                 if c.get("name") == detection.get("connection")), {})
    change = {"do": "add_flow", "flow": {"table_id": 0, "priority": 0xFFFF, "match": match,
                                         "actions": [], "idle_timeout": 0, "hard_timeout": 1}}
    return protected.flow_refusal(protected.for_network(network), [change],
                                  detection.get("dpid"), conn,
                                  writer=protected.RESPONSE_WRITER)


def response_choices(network: str, detection: dict, proposed: str) -> dict:
    """The other catalogue actions a person may preview for *detection*'s response beside
    *proposed*: the network's response policy's for the rule it is answered as
    (`answered_rule`), each ``{"action", "label"}``, a source drop only where the protected
    set allows it (`source_drop_refusal`); the ones not offered under ``withheld``, each with
    its ``why``. ``{"choices", "withheld"}``. Read when the response is proposed."""
    pol = policy(network)
    rule = answered_rule(detection)
    allowed = ((pol.get("rules") or {}).get(rule) or {}).get("allowed") or [] \
        if pol.get("ok") else []
    out = {"choices": [], "withheld": []}
    for action in [a for a in allowed if a != proposed and a in CATALOGUE]:
        entry = {"action": action, "label": CATALOGUE[action]["label"]}
        why = source_drop_refusal(network, detection) if action == "drop_source" else ""
        if why:
            out["withheld"].append(dict(entry, why=why))
        else:
            out["choices"].append(entry)
    return out


class ResponseRefused(ValueError):
    """A response's action or parameters refused, in words."""


def _source_match(source: str) -> dict:
    import ipaddress

    from modules.sdn.match_rules import ETH_IPV4, ETH_IPV6

    try:
        addr = ipaddress.ip_address(str(source).strip())
    except ValueError:
        raise ResponseRefused(f"the source {source!r} is not one host's address") from None
    if addr.version == 4:
        return {"eth_type": ETH_IPV4, "ipv4_src": addr.compressed}
    return {"eth_type": ETH_IPV6, "ipv6_src": addr.compressed}


def _pair_match(source: str, target: str) -> dict:
    import ipaddress

    match = _source_match(source)
    try:
        dst = ipaddress.ip_address(str(target).strip())
    except ValueError:
        raise ResponseRefused(f"the destination {target!r} is not one host's address") from None
    if ("ipv4_src" in match) != (dst.version == 4):
        raise ResponseRefused(f"the source {source} and destination {target} are not one family")
    match["ipv4_dst" if dst.version == 4 else "ipv6_dst"] = dst.compressed
    return match


def _sources(detection: dict) -> list:
    out = [s for s in [detection.get("source")] + list(detection.get("sources") or []) if s]
    return list(dict.fromkeys(out))


# ───────────────────────────────────────────────────────────────────────── the tripwire (A)

#: The TCP ports a port scan always touches (Lab 9 A, the follow-ups of 2026-11-20, section 3):
#: one tripwire flow each. 53 is left out (the network's own DNS-over-TCP flows, and the dns-tcp
#: protected class).
TRIPWIRE_PORTS = (21, 22, 23, 25, 80, 110, 135, 139, 143, 443, 445, 993, 995, 3306, 3389, 8080)
#: How long a tripwire stays (its hard timeout): long enough for a scan at 250 pps to touch
#: most of its ports many times over, short enough that it never stays as configuration.
TRIPWIRE_SECONDS = 120


def recorded_subnet(network: str, source: str):
    """The subnet NetBox records *source* in (its interface address's prefix, as the committed
    NSOT export holds it: an interface at ``a.b.c.d/24`` gives ``a.b.c.0/24``), or None
    where NetBox holds no host with that address and a prefix, or the export cannot be read."""
    import ipaddress

    from modules.nsot import export as X

    got = X.read(network)
    if not got.get("ok"):
        return None
    try:
        want = ipaddress.ip_address(str(source).strip())
    except ValueError:
        return None
    for h in X.hosts_of(got["export"]) or []:
        for i in h.get("interfaces") or []:
            for a in i.get("ip_addresses") or []:
                try:
                    iface = ipaddress.ip_interface(str(a).strip())
                except ValueError:
                    continue
                if iface.ip == want and iface.network.prefixlen < iface.max_prefixlen:
                    return iface.network
    return None


def _may_meet(a: dict, b: dict) -> bool:
    """Whether a packet may match both *a* and *b*, by flow_intent's field reading (a masked
    prefix included, which `flow_ops.disjoint` never separates); True where it cannot tell."""
    from modules.sdn import flow_intent

    try:
        return flow_intent._match_meet(flow_intent._fields(a),  # noqa: SLF001 (its reading)
                                       flow_intent._fields(b)) is not None
    except flow_intent._CannotTell:                   # noqa: SLF001
        return True


def _same_address(value, addr) -> bool:
    """Whether a match's address *value* is *addr*, in any spelling (the review of d1cb5b71,
    5: Ryu may spell an IPv6 address uncompressed)."""
    import ipaddress

    try:
        return ipaddress.ip_address(str(value or "").strip()) == addr
    except ValueError:
        return False


def _edge_switch(network: str, detection: dict, conn: str, stored: dict = None) -> tuple:
    """Where a tripwire for *detection*'s source goes: the one switch port the controller's
    topology lists its host on, off a link (`incidents._attachments`, the ingress a flood's
    response is proposed at), else the detection's own switch, said: ``(dpid, dpid_hex,
    words)``. A watching row's detection is the switch that saw it first, which may be a
    transit switch (the review of d1cb5b71, 3)."""
    from modules.sdn import incidents
    from modules.sdn.drivers.base import parse_dpid

    own = parse_dpid(detection.get("dpid") if detection.get("dpid") is not None
                     else detection.get("dpid_hex"))
    if stored is None:
        try:
            from modules.sdn import topology
            stored = topology.stored(network)
        except Exception as exc:                      # noqa: BLE001 (said)
            stored = {"state": "could not read", "why": type(exc).__name__}
    got = incidents._attachments(stored, incidents._canon(detection.get("source")),  # noqa
                                 {conn})
    if len(got["ports"]) == 1:
        _c, dpid, dpid_hex, port = got["ports"][0]
        return int(dpid), dpid_hex or f"{int(dpid):016x}", (
            f"the source's own switch: the controller's topology lists its host on port {port}")
    why = got["why"] or (f"the controller's topology lists it on {len(got['ports'])} ports"
                         if got["ports"] else "the controller's topology does not list its host")
    return own, detection.get("dpid_hex") or f"{own:016x}", (
        f"the switch that saw it ({why})")


def tripwire_ask(network: str, detection: dict, *, driver=None, stored: dict = None) -> dict:
    """The tripwire for a watched High packet rate (Lab 9 A, the operator's go of 2026-11-20 on
    the step-4 measurement): on the switch the source enters by, one Mercury flow per
    `TRIPWIRE_PORTS` port, each ``{eth_type, <family>_src: the source, <family>_dst: the subnet
    NetBox records the source in, ip_proto 6, tcp_dst: the port}``, going on by the switch's own
    goto to a later table (`flow_ops.onward`, so forwarding is unchanged), for
    `TRIPWIRE_SECONDS`, its cookie a tripwire's (`flow_intent.tripwire_cookie`), which coverage
    and the scan rule's sightings leave out and `detect._tripwire_scans` counts. The destination
    is the source's own subnet so the flows meet no management class (an untouchable class that
    matches every destination in the management network): a scan beyond that subnet is not
    watched, said. A person's flow operation (the flow editor's preview, confirm by hash and
    Verify), never a response. ``{"ok", "error", "ask", "words"}``."""
    import ipaddress

    from modules.sdn import flow_intent, flow_ops

    out = {"ok": False, "error": "", "ask": None, "words": ""}
    source = str(detection.get("source") or "")
    conn = detection.get("connection") or ""
    try:
        addr = ipaddress.ip_address(source)
        dpid, where, placed = _edge_switch(network, detection, conn, stored)
    except Exception:                                 # noqa: BLE001 (said)
        return dict(out, error="the watched row names no one source address and switch, so "
                               "there is nothing to watch")
    subnet = recorded_subnet(network, source)
    if subnet is None or subnet.version != addr.version:
        return dict(out, error=(f"NetBox records no subnet for {source} (no host's interface "
                                "holds it with a prefix in the committed NSOT export): the "
                                "tripwire's destinations are that subnet, so nothing is "
                                "written; export from NetBox on SDN › Apps"))
    made = flow_ops._driver(network, conn, driver)    # noqa: SLF001 (the core's own reader)
    if not made.get("ok"):
        return dict(out, error=made.get("error") or f"no driver for {conn!r}")
    read = flow_ops._read_switch(made["driver"], dpid, False)  # noqa: SLF001
    if not read["ok"]:
        return dict(out, error=read["error"])
    fam = "ipv4" if addr.version == 4 else "ipv6"
    table0 = [f for f in read["flows"] if int(f.get("table_id") or 0) == 0]
    # One set at a time (the review of 94fa79c8, 2): a second set beside a live one would
    # count one host's ordinary ports twice toward a scan.
    if any(flow_intent.is_tripwire(f.get("cookie"))
           and _same_address((f.get("match") or {}).get(f"{fam}_src"), addr)
           for f in table0):
        return dict(out, error=(f"Mercury's tripwires for {source} are already on switch "
                                f"{where}; they end by their {TRIPWIRE_SECONDS} s hard timeout, "
                                "and a scan that touches them is called one meanwhile"))
    changes, onward = [], ""
    for port in TRIPWIRE_PORTS:
        match = {"eth_type": 0x0800 if addr.version == 4 else 0x86DD,
                 f"{fam}_src": addr.compressed, f"{fam}_dst": subnet.compressed,
                 "ip_proto": 6, "tcp_dst": port}
        # The lowest priority that still sees the source's traffic: one above the highest of
        # table 0's flows that are not Mercury's and meet it (the review of 94fa79c8, 1), so
        # every Mercury response (at least `RESPONSE_PRIORITY_STEP` above those flows, or
        # placed under a serving flow and still above them) sits above it and is never
        # shadowed by it; a tripwire takes only what the team's own flows would.
        meeting = [int(f.get("priority") or 0) for f in table0
                   if not flow_intent.is_mercury(f.get("cookie"))
                   and _may_meet(f.get("match") or {}, match)]
        priority = min(0xFFFF, (max(meeting) if meeting else 0) + 1)
        held = next((f for f in table0
                     if flow_intent.is_mercury(f.get("cookie"))
                     and not flow_intent.is_tripwire(f.get("cookie"))
                     and int(f.get("priority") or 0) > priority
                     and _may_meet(f.get("match") or {}, match)
                     and (not f.get("actions")
                          or any(a.get("type") == "METER" for a in f.get("actions") or []))),
                    None)
        if held is not None:
            return dict(out, error=(
                f"Mercury's own flow at priority {held.get('priority')} on switch {where} "
                f"(cookie {flow_intent.cookie_hex(held.get('cookie'))}) already drops or meters "
                f"TCP {port} from {source}, above where a tripwire would sit, so a tripwire "
                "there would see nothing; it is not written"))
        on = flow_ops.onward(read["flows"], 0, priority, match, {})
        goto = (on["ok"] and len(on["actions"]) == 1
                and on["actions"][0].get("type") == "GOTO_TABLE")
        if not goto:
            return dict(out, error=(
                f"a tripwire goes on only by the switch's own goto to a later table, so "
                f"forwarding is unchanged, and on switch {where} "
                f"TCP {port} from {source} does not: {on['error'] or on['words']}"))
        onward = on["words"]
        changes.append({"do": "add_flow", "flow": {
            "table_id": 0, "priority": priority, "cookie": flow_intent.tripwire_cookie(),
            "idle_timeout": 0, "hard_timeout": TRIPWIRE_SECONDS, "match": match,
            "actions": [dict(a) for a in on["actions"]]}})
    from modules.sdn.detect import TRIPWIRE_NEED
    return dict(out, ok=True, ask={"connection": conn, "dpid": dpid, "changes": changes},
                words=(f"{len(changes)} tripwires on switch {where} ({placed}) "
                       f"for {source}: TCP {', '.join(map(str, TRIPWIRE_PORTS))} to "
                       f"{subnet.compressed}, the subnet NetBox records it in, each {onward}, "
                       f"for {TRIPWIRE_SECONDS} s. A source that touches {TRIPWIRE_NEED} or "
                       "more of them is called a scan, of high confidence; ordinary traffic "
                       f"touches one or two. A scan beyond {subnet.compressed} is not "
                       "watched."))


def _forwarding(flows: list, source: str, target: str) -> list:
    """The controller's own forwarding of *source*'s traffic to *target* on the switch: the
    OUTPUT actions of the flows matching that pair, read from the table (one port, or none
    when the flows disagree or none is there)."""
    from modules.sdn.flow_intent import is_mercury

    ports = set()
    for f in flows or []:
        if is_mercury(f.get("cookie")):
            continue
        m = f.get("match") or {}
        src = m.get("ipv4_src", m.get("ipv6_src"))
        dst = m.get("ipv4_dst", m.get("ipv6_dst"))
        if src != source or dst != target:
            continue
        outs = [a.get("port") for a in f.get("actions") or [] if a.get("type") == "OUTPUT"]
        if len(outs) == 1:
            ports.add(outs[0])
    return sorted(ports, key=str)


def _port_hosts(drv, connection: str, dpid: int, port, hosts: dict = None) -> dict:
    """The host the controller's topology lists on switch *dpid*'s *port*, read from the
    controller now (C2002): `detect.port_source`'s answer over the driver's hosts and links,
    the one resolver a detection uses on the stored read. For a detection kept before the
    detection named its source, or one whose topology could not be read when it fired. *hosts*
    is the controller's hosts already read by this build (`build_response`), else read here."""
    from modules.sdn import detect

    hosts, links = (drv.hosts() if hosts is None else hosts), drv.links()
    bad = next((g for g in (hosts, links) if not g.get("ok")), None)
    if bad is not None:
        topo = {"state": "could not read", "controllers": [],
                "why": bad.get("error") or "no answer"}
    else:
        topo = {"state": "read", "why": "", "controllers": [{
            "name": connection, "state": "read", "why": "", "read_at": _iso(time.time()),
            "hosts": hosts.get("hosts") or [], "links": links.get("links") or []}]}
    return detect.port_source(topo, connection, dpid, port)


#: The states of a port's source in which there is no host to choose (`detect.SOURCE_STATES`).
NOTHING_TO_CHOOSE = ("none", "no_address", "link")


def source_choice(detection: dict) -> dict:
    """The hosts a person may choose *detection*'s source among, as kept with it (C2002):
    ``{"how", "state", "port", "hosts", "words"}``. *how* ``topology`` or ``flows`` (where the
    hosts came from; "" for none); *state* ``named`` (it names one; nothing to choose),
    ``several`` (the picker: *hosts* each ``{"address", "mac"}``, from the topology's hosts on
    the port, or the addresses its flows name), one of `NOTHING_TO_CHOOSE` (no host: *words*
    why), ``unread`` (the topology was not read when it fired; the preview reads it again) or
    ``""`` (its rule does not act on a source, or it is from before C2002 and names none: the
    preview reads the topology)."""
    d = detection or {}
    found = d.get("source_from") or {}
    if d.get("source"):
        return {"how": found.get("how") or "flows", "state": "named", "port": d.get("port"),
                "hosts": [], "words": found.get("words") or ""}
    flows = [s for s in d.get("sources") or [] if s]
    if len(flows) > 1:
        return {"how": "flows", "state": "several", "port": d.get("port"),
                "hosts": [{"address": s, "mac": ""} for s in flows],
                "words": ("not named: the flows "
                          + (f"entering port {d.get('port')}" if d.get("port") is not None
                             else "it rests on") + f" name {len(flows)} sources ({', '.join(flows)})")}
    if found:
        return {"how": found.get("how") or "topology", "state": found.get("state") or "",
                "port": found.get("port"), "hosts": list(found.get("hosts") or []),
                "words": found.get("words") or ""}
    return {"how": "", "state": "", "port": d.get("port"), "hosts": [], "words": ""}


def _topology_ports(drv, dpid: int, source: str, hosts: dict = None) -> dict:
    """Where switch *dpid* sends each host's traffic, from the controller's topology (the
    operator's order for Lab 8's objective 3.1: a scan's L4 flows expire in seconds and leave
    only the controller's L2 pair, so a person's preview cannot read the forwarding from the
    flows). ``{"ok", "error", "ports": {address: port}, "unplaced": [words]}``: every host the
    controller lists but *source*, by each IPv4 address it lists, out of its own port when it
    hangs on *dpid*, else out of the first link of the shortest path of links toward its
    switch; a host with no IPv4 address, one listed on an inter-switch link port, or one no
    link reaches is named in *unplaced*, and so is one on a switch the controller no longer
    has connected (C2026: Ryu keeps a host until it restarts, so after a switch leaves it still
    lists its hosts; Topology draws none of them, `topology.placed`, and a meter never sends
    traffic toward one). ``ok`` False, with the read's error, when the topology cannot be
    read. *hosts* is this build's own read of them, else read here."""
    hosts, links = (drv.hosts() if hosts is None else hosts), drv.links()
    switches = drv.switches()
    for got in (hosts, links, switches):
        if not got.get("ok"):
            return {"ok": False, "ports": {}, "unplaced": [],
                    "error": got.get("error") or "the controller's topology could not be read"}
    connected = {int(s["dpid"]) for s in switches.get("switches") or []}
    adj, link_ports = {}, set()
    for link in links["links"]:
        s, d = link["src"], link["dst"]
        adj.setdefault(s["dpid"], []).append((d["dpid"], s["port_no"]))
        link_ports |= {(s["dpid"], s["port_no"]), (d["dpid"], d["port_no"])}
    first, queue = {dpid: None}, [dpid]
    while queue:
        here = queue.pop(0)
        for there, out in sorted(adj.get(here, [])):
            if there not in first:
                first[there] = out if first[here] is None else first[here]
                queue.append(there)
    ports, unplaced = {}, []
    for host in hosts["hosts"]:
        at, v4 = host, list(host.get("ipv4") or [])          # base.topo_host: flat
        if source in v4:
            continue
        if not v4:
            unplaced.append(f"{host.get('mac')} (no IPv4 address listed)")
        elif int(at["dpid"]) not in connected:
            unplaced.append(f"{', '.join(v4)} (on {at['dpid_hex']}, which the controller no "
                            "longer has connected)")
        elif (at["dpid"], at["port_no"]) in link_ports:
            unplaced.append(f"{', '.join(v4)} (listed on an inter-switch link port)")
        elif at["dpid"] == dpid or first.get(at["dpid"]) is not None:
            port = at["port_no"] if at["dpid"] == dpid else first[at["dpid"]]
            ports.update({a: port for a in v4})
        else:
            unplaced.append(f"{', '.join(v4)} (on {at['dpid_hex']}, which no link reaches "
                            "from this switch)")
    return {"ok": True, "error": "", "ports": ports, "unplaced": unplaced}


def _destinations(flows: list, source: str) -> list:
    """Every destination the controller's own flows on the switch forward *source*'s traffic
    to (its flows not Mercury's whose match names the source and a destination), in address
    order."""
    from modules.sdn.flow_intent import is_mercury

    out = set()
    for f in flows or []:
        if is_mercury(f.get("cookie")):
            continue
        m = f.get("match") or {}
        if m.get("ipv4_src", m.get("ipv6_src")) != source:
            continue
        dst = m.get("ipv4_dst", m.get("ipv6_dst"))
        if dst:
            out.add(dst)
    return sorted(out, key=str)


def rate_limit_gap(source: str, params: dict, same_host: dict = None) -> str:
    """What a rate limit leaves unmetered, in words, for its preview's will-not list: the hosts
    it meters and where they were found, how its traffic goes on (the switch's own flows below
    it, `flow_ops.onward`: never a fixed port or NORMAL, C4153), what it does not meter and
    why, and that the source's other family is not metered (C1997), the host's other addresses
    the controller's topology lists named (`family_gap`, C2148)."""
    metered = ", ".join(params.get("targets") or [])
    ports_from = params.get("ports_from") or "the switch's flows"
    later = ("a host the controller's topology does not list yet" if
             ports_from == "the controller's topology" else
             "a destination the controller sets up after this response")
    onward = "; ".join(params.get("onward") or []) or "on as the switch's own flows send it"
    pinned = any("GOTO_TABLE" not in w for w in params.get("onward") or [])
    words = (f"Traffic from {source} to {later} is not metered: the meter caps {source}'s "
             f"traffic to {metered} (the hosts {ports_from} gives), each {onward}"
             + (": where a port is named it is fixed until the response ends, so a reroute "
                "around a failed link does not move that traffic; and a flow below that sends "
                "traffic to the controller is taken as forwarding, so what the controller "
                "then does with it is not followed" if pinned else
                ": the network's own forwarding table chooses the port, so a reroute around a "
                "failed link moves it")
             + "; never NORMAL.")
    if params.get("not_metered"):
        words += f" Not metered now: {'; '.join(params['not_metered'])}."
    return words + family_gap(source, FAMILY_GAP_VERB["rate_limit_source"], same_host)


#: What a response matching one source address does to that address's traffic, as its
#: preview's family sentence says it (`family_gap`): a drop's and a rate limit's, and so a
#: re-apply of either (C2205).
FAMILY_GAP_VERB = {"drop_source": "dropped", "rate_limit_source": "metered"}


def drop_gap(source: str, same_host: dict = None) -> str:
    """What a drop leaves passing, in words, for its preview's will-not list (C2148): its flow
    matches the one address, so the same host's other family (and its other addresses) is not
    dropped; the addresses the controller's topology lists for the host named (`_same_host`)."""
    return response_family_gap("drop_source", source, same_host)


def response_family_gap(action: str, source: str, same_host: dict = None) -> str:
    """The family sentence for a response of *action* on *source* (`family_gap`, its verb from
    `FAMILY_GAP_VERB`), stripped: what a drop's preview says (C2148), and what a re-apply of a
    drop or a rate limit says again (`reapply.preview`, C2205). "" for an action that matches
    no source address, or a *source* that is not an address."""
    verb = FAMILY_GAP_VERB.get(action or "")
    return family_gap(source, verb, same_host).strip() if verb else ""


def family_gap(source: str, verb: str, same_host: dict = None) -> str:
    """The sentence a drop's or rate limit's preview says about the family it does not match
    (C1997, C2148): the flow matches *source*'s one address, so the same host's traffic from
    its other family, and from any other address, is not *verb*; then what the controller's
    topology lists for the host (*same_host*, `_same_host`'s answer): its other addresses by
    name, none listed, the host not listed, or the topology unread, each said as such. ""
    when *source* is not an address."""
    import ipaddress

    try:
        version = ipaddress.ip_address(str(source).strip()).version
    except ValueError:
        return ""
    other = "IPv6" if version == 4 else "IPv4"
    words = (f" Only {source}'s IPv{version} traffic is {verb}: the same host's {other} "
             "traffic is not" + ("." if version == 4 else
                                 ", nor what it sends from any other IPv6 address."))
    same = same_host or {}
    state, mac = same.get("state"), same.get("mac") or ""
    if state == "listed":
        named = [a + (" (link-local)" if ipaddress.ip_address(a).is_link_local else "")
                 for a in same.get("addresses") or []]
        many = len(named) != 1
        words += (f" The controller's topology lists this host ({mac}) with "
                  f"{'the addresses' if many else 'the address'} {', '.join(named)}: traffic "
                  f"from {'them' if many else 'it'} is not {verb} by this response.")
    elif state == "none":
        words += (f" The controller's topology lists this host ({mac}) with no other address; "
                  "it lists only the addresses it has seen the host send from, so it may "
                  f"still have an {other} address.")
    elif state == "unlisted":
        words += (f" The controller's topology does not list {source}, so the host's other "
                  "addresses are not known here.")
    elif state == "unread":
        words += (" The controller's topology could not be read "
                  f"({same.get('why') or 'no answer'}), so the host's other addresses are not "
                  "known here.")
    return words


def _host_macs(got: dict) -> dict:
    """``{address: mac}`` of every host in *got*, the controller's hosts as one build read
    them (`_same_host`'s same read): the destination MAC `flow_ops.onward` follows a pair's
    packet with where the switch's own forwarding is by destination MAC. ``{}`` when the
    topology could not be read (onward then follows by the match alone)."""
    if not got.get("ok"):
        return {}
    return {_canon(a): str(h.get("mac") or "").lower() for h in got.get("hosts") or []
            for a in list(h.get("ipv4") or []) + list(h.get("ipv6") or []) if h.get("mac")}


def _same_host(drv, source: str, got: dict = None) -> dict:
    """The host the controller's topology lists with *source* among its addresses, read from
    the controller now (C2148): ``{"state", "mac", "addresses", "why"}``. *state* ``listed``
    (*addresses* its other addresses, IPv4 then IPv6, as the controller learned them, less the
    unspecified ones `base.topo_host` leaves out), ``none`` (listed with no other address),
    ``unlisted`` (no host carries *source*) or ``unread`` (*why* the read's error). Never a
    refusal: a drop is built whether or not the host's other addresses are known. *got* is
    the controller's hosts already read by this build, else they are read here."""
    got = drv.hosts() if got is None else got
    if not got.get("ok"):
        return {"state": "unread", "mac": "", "addresses": [],
                "why": got.get("error") or "no answer"}
    want = _canon(source)
    for host in got.get("hosts") or []:
        mine = list(host.get("ipv4") or []) + list(host.get("ipv6") or [])
        if want in {_canon(a) for a in mine}:
            others = [a for a in mine if _canon(a) != want]
            return {"state": "listed" if others else "none", "mac": host.get("mac") or "",
                    "addresses": others, "why": ""}
    return {"state": "unlisted", "mac": "", "addresses": [], "why": ""}


def _hard_timeout(network: str, params: dict) -> int:
    from modules.sdn import flow_ops

    limits = flow_ops.settings_of(network)
    if not limits["ok"]:
        raise ResponseRefused(limits["error"])
    v = limits["values"]
    wanted = (params or {}).get("hard_timeout", v["sdn_response_hard_timeout_seconds"])
    if isinstance(wanted, str) and wanted.strip().isdigit():
        wanted = int(wanted.strip())
    if isinstance(wanted, bool) or not isinstance(wanted, int) or \
            not 1 <= wanted <= v["sdn_response_max_seconds"]:
        raise ResponseRefused(f"a response lasts from 1 to {v['sdn_response_max_seconds']} s "
                              f"(the network's sdn_response_max_seconds), not {wanted!r}")
    return wanted


def _flow_by_ref(flows: list, connection: str, dpid: int, ref: str):
    for f in flows or []:
        if flow_ref(connection, dpid, f) == ref:
            return f
    return None


def _response_source(drv, connection: str, dpid: int, detection: dict, params: dict,
                     hosts: dict = None) -> tuple:
    """``(source, sources)``: the address a drop or rate limit of *detection* acts on, and
    every one it could (C2002). The detection's own (its source, or the sources its flows
    name); else, for a port's detection, the hosts on its port (`source_choice`: as kept with
    the detection, or read from the controller now when it was not read then). *params*'s
    ``source`` (a person's choice) must be one of them, refused naming both; with none, one
    address is taken, several are refused as a choice to make, and a port with no host to
    choose is refused saying why, never offering a choice. *params*'s ``source_from`` is set
    to how the source was found, or chosen."""
    chosen = str(params.get("source") or "").strip()
    replying = detection.get("replying_to")
    if replying:
        # C2237: never a response against a flood's destination, a person's choice included.
        raise ResponseRefused(
            f"{', '.join(detection.get('replying_hosts') or []) or 'its host'} sends replies "
            f"to {replying.get('source')}'s traffic, not traffic of its own: "
            f"{replying.get('words', '')}")
    sources, found, live = _sources(detection), {}, False
    named = detection.get("source_from") or {}
    if sources and detection.get("source") and named:
        # The detection named its source from the topology (C2002): how it was found rides in
        # the ask, so an unattended confirm of it is refused (C2147, `auto_source_refusal`).
        params["source_from"] = named.get("words") or "from the controller's topology"
    if not sources and detection.get("port") is not None:
        found = source_choice(detection)
        if found["state"] not in NOTHING_TO_CHOOSE + ("several",):
            # Not read when it fired, or kept before the detection named its source.
            found, live = _port_hosts(drv, connection, dpid, detection.get("port"),
                                      hosts=hosts), True
        sources = [h["address"] for h in found.get("hosts") or []]
        if found.get("words"):
            params["source_from"] = found["words"]
        if found.get("state") not in ("named", "several"):
            raise ResponseRefused("the detection names no source to act on, and there is no "
                                  f"host to choose: {found.get('words') or 'none was found'}")
    elif not sources:
        raise ResponseRefused("the detection names no source to act on, and no port to find "
                              "one on")
    if chosen:
        by_canon = {_canon(s): s for s in sources}
        if _canon(chosen) not in by_canon:
            where = (f"a host the controller's topology lists on port {found.get('port')}"
                     if found.get("how") == "topology" else "one the evidence saw")
            raise ResponseRefused(f"the source {chosen} is not {where} "
                                  f"({', '.join(sources) or 'none'})")
        source = by_canon[_canon(chosen)]
        if found and len(sources) > 1:
            params["source_from"] = (
                f"chosen from the {len(sources)} hosts the controller's topology lists on port "
                f"{found.get('port')}: " + ", ".join(
                    f"{h['address']} ({h['mac']})" if h.get("mac") else h["address"]
                    for h in found.get("hosts") or []))
        return source, sources
    if len(sources) == 1:
        return sources[0], sources
    if live:
        # Its card drew no picker (nothing was known when it fired): never "choose one" there.
        raise ResponseRefused("the detection names no single source to act on: "
                              + found["words"].replace("not named: the controller's topology",
                                                       "the controller's topology now")
                              + ", and its card had no hosts to offer when it fired: dismiss "
                              "it with a reason")
    raise ResponseRefused("the detection names no single source to act on: "
                          + (params.get("source_from") or f"it names {', '.join(sources)}")
                          + f"; choose one of {', '.join(sources)}")


def confirm_source_refusal(ask: dict, detection: dict) -> str:
    """Why a confirm's ask acts on a source that is not one of the hosts its detection's port
    offered (`source_choice`'s ``several``; C2002), naming both; "" otherwise. The preview
    refuses another source (`_response_source`); this holds the carried ask to the same."""
    choice = source_choice(detection)
    if choice["state"] != "several":
        return ""
    allowed = [h["address"] for h in choice["hosts"]]
    for change in (ask or {}).get("changes") or []:
        match = (change.get("flow") or {}).get("match") or {}
        src = match.get("ipv4_src") or match.get("ipv6_src")
        if src and _canon(src) not in {_canon(a) for a in allowed}:
            where = (f"the hosts on port {choice['port']}" if choice["port"] is not None
                     else "the sources its detection names")
            return (f"the confirm's source {src} is not one of {where} "
                    f"({', '.join(allowed)}): nothing was sent; preview again")
    return ""


def auto_source_refusal(ask: dict, detection, action_id: str, network: str = "") -> str:
    """Why an unattended (AUTO) confirm of *ask* may not act on its source (C2147), naming the
    comparison and both operands; "" otherwise. Refused when the ask's source was found in the
    controller's topology or chosen (`_response_source` keeps how in the ask's detection's
    ``source_from``), or when *detection* (when handed in) names no source the flows name
    (`modes.source_refusal`): unless *network*'s NetBox declares that source on its port
    (`modes.declared_source`, read again here on *detection*, the loop's own, and the ask's
    source the same)."""
    from modules.sdn import modes

    if action_id not in modes.SOURCE_ACTIONS:
        return ""
    asked = (ask or {}).get("detection") or {}
    how = asked.get("source_from")
    declared = ""
    if isinstance(detection, dict) and network and detection.get("source_from") \
            and asked.get("source") == detection.get("source"):
        declared = modes.declared_source(network, detection)
    if how and not declared:
        return (f"AUTO refused: {modes.INFERRED_WORDS} ({modes.FLOWS_RULE}, and this one's "
                f"source was not: {how})")
    if isinstance(detection, dict):
        why = modes.source_refusal(detection, action_id, declared)
        if why:
            return f"AUTO refused: {why}"
    return ""


def build_response(network: str, detection: dict, action_id: str = None, params: dict = None,
                   *, driver=None) -> dict:
    """The ask for *detection*'s response (`flow_ops`' shape), its catalogue action and its
    parameters checked against the evidence, reading the switch's table (and meters) once:
    ``{"ok", "error", "action", "risk", "ask", "params"}``. Draws the cookies and meter id
    here, so the preview and the apply send the same bodies."""
    from modules.sdn import flow_intent, flow_ops
    from modules.sdn.drivers.base import parse_dpid

    out = {"ok": False, "error": "", "action": action_id, "risk": "", "ask": None,
           "params": dict(params or {})}
    try:
        # The rule the response answers: a watched large-packet stream a person proposed a
        # response from is the flood rule's (C2313, `answered_rule`); every other its own.
        rule = answered_rule(detection) if isinstance(detection, dict) else ""
        if rule not in RULES:
            raise ResponseRefused("a response answers one detection of the scan, flood or "
                                  "unauthorised-flow rule, or a watched large-packet stream a "
                                  "person proposed it from")
        if detection.get("network") not in (None, "", network):
            raise ResponseRefused(f"the detection is {detection.get('network')!r}'s, not "
                                  f"{network!r}'s")
        pol = policy(network)
        if not action_id:
            if not pol["ok"]:
                raise ResponseRefused(pol["error"])
            action_id = pol["rules"][rule]["default"]
        entry = CATALOGUE.get(action_id)
        if entry is None:
            raise ResponseRefused(f"{action_id!r} is not in the response catalogue "
                                  f"({', '.join(CATALOGUE)})")
        if rule not in entry["rules"]:
            raise ResponseRefused(f"{action_id} answers {', '.join(entry['rules'])}, not "
                                  f"{rule}")
        refusal = policy_refusal(network, rule, action_id, pol)
        if refusal:
            raise ResponseRefused(refusal)
        out.update(action=action_id, risk=entry["risk"])
        conn, dpid = detection.get("connection") or "", parse_dpid(detection.get("dpid"))
        made = flow_ops._driver(network, conn, driver)
        if not made.get("ok"):
            raise ResponseRefused(made.get("error") or f"no driver for {conn!r}")
        drv = made["driver"]
        read = flow_ops._read_switch(drv, dpid, action_id == "rate_limit_source")
        if not read["ok"]:
            raise ResponseRefused(read["error"])
        intent = flow_intent.intent(network, conn)
        if intent["state"] != "ok":
            raise ResponseRefused(f"{network}'s flow intent could not be read "
                                  f"({intent['error']})")
        own = (made.get("connection") or {}).get("own_cookies") or [0]
        recorded = [r.get("cookie") for r in intent["flows"]]
        changes = []
        if action_id in ("drop_source", "rate_limit_source"):
            hosts = drv.hosts()               # the controller's hosts, read once for this build
            source, _seen = _response_source(drv, conn, dpid, detection, out["params"],
                                             hosts=hosts)
            hard = _hard_timeout(network, out["params"])
            # Below the flows serving each protected class the source's match meets, in table
            # 0, and above the rest it meets under them (Lab 9 Part B, 2026-11-20), so the
            # network's own DNS and DHCP flows keep what they match, the dropped host's
            # included. Whether it may meet a class at all is the class's owners' (the plan's
            # guard), and its preview says what of each class it takes.
            from modules import protected
            pset = protected.for_network(network)
            met = [c for c in (pset.get("classes") or [])
                   if protected.overlap(_source_match(source), c)]
            priority = flow_ops.response_place(read["flows"], own, recorded,
                                               match=_source_match(source), table_id=0,
                                               classes=met)
            # Mercury's tripwires for the source sit one above the team's flows they meet
            # (`tripwire_ask`), so a response is above them; where placing it under a serving
            # flow left it level with or under one, the two would tie or the tripwire would
            # carry its ports past the response (the review of 94fa79c8, 1): refused, naming it.
            wire = next((f for f in read["flows"]
                         if flow_intent.is_tripwire(f.get("cookie"))
                         and int(f.get("table_id") or 0) == 0
                         and int(f.get("priority") or 0) >= priority
                         and not flow_ops.disjoint(f.get("match") or {}, _source_match(source))),
                        None)
            if wire is not None:
                raise ResponseRefused(
                    f"Mercury's tripwire for {source} on switch {dpid} sits at priority "
                    f"{wire.get('priority')}, at or above where this response would go "
                    f"({priority}), so it would carry TCP {(wire.get('match') or {}).get('tcp_dst')} "
                    "past the response; it ends by its hard timeout, after which preview again")
            out["params"].update(source=source, hard_timeout=hard, priority=priority)
            # The host's other addresses, as the controller's topology lists them (C2148):
            # the flow matches the one address, and the preview names what it leaves.
            out["same_host"] = _same_host(drv, source, hosts)
            if action_id == "drop_source":
                changes.append({"do": "add_flow", "flow": {
                    "table_id": 0, "priority": priority, "cookie": flow_intent.new_cookie(),
                    "idle_timeout": 0, "hard_timeout": hard, "match": _source_match(source),
                    "actions": []}})
            else:
                answers = answered_rule(detection)
                base = rate_limit_default(answers)
                unit = str(out["params"].get("unit") or base["unit"]).lower()
                if unit not in RATE_UNITS:
                    raise ResponseRefused(f"a rate is in {' or '.join(RATE_UNITS)}, not {unit!r}")
                if answers == "scan" and unit != "pktps":
                    raise ResponseRefused(
                        f"a scan's rate limit is in packets a second (pktps), not {unit}: a "
                        "scan's packets are small, so a bit-rate cap does not slow it")
                try:
                    rate = int(out["params"].get("rate", base["rate"]))
                    burst = int(out["params"].get("burst", base["burst"]))
                except (TypeError, ValueError):
                    raise ResponseRefused("a rate and a burst are whole numbers") from None
                if rate < 1 or burst < 0:
                    raise ResponseRefused(f"a rate is 1 or more and a burst 0 or more, not "
                                          f"{rate} and {burst}")
                meter_id = flow_ops.free_meter_id(read["meters"], read["features"],
                                                  flows=read["flows"])
                flags = [RATE_UNITS[unit], "STATS"] + (["BURST"] if burst else [])
                out["params"].update(unit=unit, rate=rate, burst=burst, meter_id=meter_id)
                changes.append({"do": "add_meter", "meter": {
                    "meter_id": meter_id, "flags": flags,
                    "bands": [{"type": "DROP", "rate": rate, "burst_size": burst}]}})
                import ipaddress
                targets = [t for t in detection.get("targets") or [] if t]
                # Every host the source can reach, through one meter, so it caps the source's
                # total (the operator's orders for Lab 8's objective 3.1): each host's port from
                # the controller's topology (its attachment, else the first link toward its
                # switch), the evidence's targets first; the switch's live IP flows only when
                # the topology cannot be read or places no host (a scan's L4 flows expire in
                # seconds, and a person's preview comes later). An IPv6 source takes the
                # flows: the topology's ports are used for an IPv4 source (C1997).
                v4 = ipaddress.ip_address(source).version == 4
                topo = (_topology_ports(drv, dpid, source, hosts=hosts) if v4 else
                        {"ok": False, "ports": {}, "unplaced": [],
                         "error": "the source is IPv6, and the topology's ports are used for "
                                  "an IPv4 source only"})
                found, not_metered, ports_from = {}, [], ""
                if topo["ok"] and topo["ports"]:
                    others = sorted((a for a in topo["ports"] if a not in targets),
                                    key=ipaddress.ip_address)
                    found = {t: topo["ports"][t] for t in targets + others
                             if t in topo["ports"]}
                    not_metered = [f"{t} (the controller's topology does not list it)"
                                   for t in targets if t not in topo["ports"]] + topo["unplaced"]
                    ports_from = "the controller's topology"
                else:
                    why = topo["error"] or "it places no host"
                    for target in dict.fromkeys(targets + _destinations(read["flows"], source)):
                        ports = _forwarding(read["flows"], source, target)
                        if len(ports) == 1:
                            found[target] = ports[0]
                        else:
                            not_metered.append(f"{target} (no single forwarding port for it "
                                               "in the table)")
                    ports_from = f"the switch's flows (the controller's topology: {why})"
                if not found:
                    raise ResponseRefused(
                        f"no forwarding port for {source}'s traffic is known on switch "
                        f"{dpid}: {ports_from} give none, so there is nothing to meter: drop "
                        "it instead")
                # Each pair through the meter, then on as the switch's own flows below it send
                # it (C4153, the Lab 9 hardware, 2026-11-20: a pair flow's OUTPUT to the port
                # the topology gave at the preview held a host's traffic on a dead link while
                # forwarding.py rerouted everyone else's). On a pipeline that is a goto to the
                # forwarding table, which decides the port each time; the port above only says
                # the host is reached from here.
                # A single table (a reactive fabric's learning flows by port and MAC, Lab 8)
                # has no instruction that defers the port: there the port above, the
                # forwarding as read now, is sent, and the preview says it is fixed.
                macs = _host_macs(hosts)
                ingress = detection.get("port")
                onward_words, pairs, live_only = [], [], []
                for target, port in found.items():
                    m = _pair_match(source, target)
                    mac = macs.get(_canon(target))
                    # What is known of the pair's packets: the destination's MAC, and the port
                    # the source's traffic enters by (the detection's), for a table that
                    # forwards by MAC or by in_port. Built here, apart from B2's
                    # `policy_intent._hint`, since a response has the controller's live hosts
                    # and the port the threat entered by, and a policy has NetBox's hosts and
                    # where NetBox cables its source (the review of 5d7799f0, D).
                    hint = dict({"eth_dst": mac} if mac else {},
                                **({"in_port": ingress, "in_phy_port": ingress}
                                   if isinstance(ingress, int) else {}))
                    on = flow_ops.onward(read["flows"], 0, priority, m, hint)
                    if on.get("reason") in ("drops", "meters", "may_drop", "may_meter",
                                            "cannot_follow", "split_tables"):
                        # The network's own flows below drop or meter it, all of it or some
                        # (a person's flow, a permanent policy, the table's default), or do
                        # what Mercury cannot follow: a rate limit above would undo that, so
                        # this pair is not metered, said for what the flows hold, no more (the
                        # reviews of 5d7799f0, 3bb37445 and 69e36e6c).
                        held = {"drops": "all of it is dropped below it by",
                                "meters": "all of it is metered below it by",
                                "may_drop": "some of it may be dropped below it by",
                                "may_meter": "some of it may be metered below it by",
                                "cannot_follow": "some of it is sent below it where Mercury "
                                                 "cannot follow, by",
                                "split_tables": "its packets go on to different tables below "
                                                "it, one by"}[on["reason"]]
                        if on.get("mercury_live"):
                            held = held.replace("below it by", "below it, until it ends, by "
                                                "Mercury's own response,")
                            # Only a pair Mercury's response holds whole needs nothing more
                            # (the review of 94fa79c8, 5): one it may drop or meter in part
                            # is said as such, never "nothing more is needed".
                            if on["reason"] in ("drops", "meters"):
                                live_only.append(target)
                        not_metered.append(f"{target} ({held} {on['taker']}; none of "
                                           f"{source}'s traffic to it is limited by this "
                                           "response)")
                        continue
                    goto = (on["ok"] and len(on["actions"]) == 1
                            and on["actions"][0].get("type") == "GOTO_TABLE")
                    if on["ok"] and not goto and any(a.get("type") == "GOTO_TABLE"
                                                       for a in on["actions"]):
                        # The flow below goes on to a later table with more than the goto (it
                        # writes metadata, sets a field): a fixed port would skip that table and
                        # what it does, and the meter's flow may carry only the goto (the shape
                        # check), so the pair is not metered (the review of bcea1999, 3).
                        not_metered.append(f"{target} (the flow its traffic takes below it, "
                                           f"{on['taker']}, does more than go on to a later "
                                           "table, which a rate limit cannot carry; none of "
                                           f"{source}'s traffic to it is limited by this "
                                           "response)")
                        continue
                    # A single table's own forwarding flow is used only when it is one OUTPUT to a
                    # numbered port, and with that port (C4159: its rewrite, IN_PORT or another
                    # port than the topology's were replaced by the topology's); anything else
                    # it does is not carried, so the pair is not metered.
                    own = [a for a in on["actions"]] if on["ok"] and not goto else []
                    if own == [{"type": "OUTPUT", "port": "CONTROLLER"}]:
                        # A reactive table's miss to its controller (Lab 8): the controller
                        # decides each packet, its learned flows expiring in seconds, so the
                        # topology's port stands, its preview saying what is not followed.
                        own = []
                    if own and not (len(own) == 1 and own[0].get("type") == "OUTPUT"
                                    and isinstance(own[0].get("port"), int)
                                    and not isinstance(own[0].get("port"), bool)
                                    and 1 <= own[0]["port"] <= 0xFFFFFF00):
                        not_metered.append(f"{target} (the flow its traffic takes below it, "
                                           f"{on['taker']}, does more than send it out one "
                                           "port, which a rate limit cannot carry; none of "
                                           f"{source}'s traffic to it is limited by this "
                                           "response)")
                        continue
                    if own:
                        port = own[0]["port"]
                    then = on["actions"] if goto else [{"type": "OUTPUT", "port": port}]
                    # Why the port is fixed, and which: onward's own refusal (a split table it
                    # cannot follow), or a single table's flow, named with what it does (it may
                    # send it to the controller, or out another port than the topology's).
                    why = (on["error"] if not on["ok"] else
                           f"the flow its traffic takes below it, {on['taker']}, sends it out "
                           "that port itself")
                    said = on["words"] if goto else (
                        f"out port {port}, " + ("the switch's own" if own else
                                                f"the port {ports_from} gives")
                        + f", fixed: {why}")
                    if said not in onward_words:
                        onward_words.append(said)
                    pairs.append(target)
                    changes.append({"do": "add_flow", "flow": {
                        "table_id": 0, "priority": priority, "cookie": flow_intent.new_cookie(),
                        "idle_timeout": 0, "hard_timeout": hard, "match": m,
                        "actions": [{"type": "METER", "meter_id": meter_id}] + then}})
                if not pairs and live_only and len(live_only) == len(found):
                    # Every pair is held by Mercury's own response still in force (C4159).
                    raise ResponseRefused(
                        f"nothing of {source}'s traffic is left to meter on switch {dpid}: "
                        f"{'; '.join(not_metered)}. Mercury's own response already holds it "
                        "until its hard timeout: nothing more is needed now")
                if not pairs:
                    raise ResponseRefused(
                        f"nothing of {source}'s traffic is left to meter on switch {dpid}: "
                        f"{'; '.join(not_metered)}. The network's own flows already take it: "
                        "drop the source instead to hold the rest of its traffic, or change "
                        "those flows on SDN › Flows")
                out["params"].update(targets=pairs, not_metered=not_metered,
                                     ports_from=ports_from, onward=onward_words)
        else:
            ref = (detection.get("subject") or {}).get("value")
            found = _flow_by_ref(read["flows"], conn, dpid, ref)
            if found is None:
                raise ResponseRefused(f"the flow {ref} is no longer in switch {dpid}'s table: "
                                      "nothing to remove")
            target = {k: found.get(k) for k in ("table_id", "priority", "match", "cookie")}
            changes.append({"do": "remove_flow", "target": target})
            from modules.sdn import reapply
            expired = []
            for r in intent["flows"]:
                if r.get("dpid") == dpid and flow_ops._same_place(r, found) and not any(
                        f.get("cookie") == r.get("cookie") for f in read["flows"]):
                    flow = {k: r.get(k) for k in ("table_id", "priority", "cookie", "match",
                                                  "actions", "idle_timeout", "hard_timeout")}
                    hard, at = r.get("hard_timeout") or 0, r.get("installed_at")
                    if hard and isinstance(at, (int, float)):
                        # Put back for the time it has left, never its whole timeout again
                        # (C2041; the re-apply's rule, C2018): one past its expiry stays gone.
                        left = int(at + hard - time.time()) - reapply.CONFIRM_WINDOW_S
                        if left < 1:
                            expired.append(flow_intent.cookie_hex(r.get("cookie")))
                            continue
                        flow["hard_timeout"] = left
                    changes.append({"do": "add_flow", "reinstall": True, "flow": flow})
            if expired:
                out["params"]["not_put_back"] = [
                    f"{c} (its hard timeout ended, or ends within the "
                    f"{reapply.CONFIRM_WINDOW_S} s a confirm may take)" for c in expired]
            out["params"].update(flow=ref, cookie=flow_intent.cookie_hex(found.get("cookie")))
        # No response covers the control channel, in any mode (C2022), nor a protected class or
        # object (B): asked by `flow_ops.plan`, the write path every flow writer shares (C2379),
        # which the preview and the confirm (`flow_ops.apply` plans again) both run.
        out["ask"] = {"connection": conn, "dpid": dpid, "changes": changes,
                      "response": action_id != "remove_flow", "action": action_id,
                      "detection": {k: detection.get(k) for k in
                                    ("key", "rule", "title", "dpid_hex", "source", "words",
                                     "at")}}
        if rule != detection.get("rule"):
            # C2313: a watched large-packet stream's basis, so the confirm checks the policy
            # for the same rule the preview did (`answered_rule`); kept only where the rule
            # answered is not the detection's own, so every other ask is as it was.
            out["ask"]["detection"]["basis"] = detection.get("basis")
        if detection.get("basis") == "target" and out["params"].get("source"):
            # C4589: a scan shared among sources, answered for the one a person chose: kept as
            # the response's source, so it holds off that source and never the rest
            # (`loop.covering`), and as chosen, so AUTO never confirms it
            # (`auto_source_refusal`).
            out["ask"]["detection"].update(basis="target", source=out["params"]["source"])
            out["params"].setdefault("source_from", "chosen among the sources that tried its "
                                                    "ports")
        if out["params"].get("source_from"):
            # C2002: how the source acted on was found or chosen, kept with the response.
            out["ask"]["detection"]["source_from"] = out["params"]["source_from"]
        if isinstance(detection.get("incident"), dict):
            # C1999: its incident's key, whether this switch is its known ingress, and how
            # many switches saw it, kept with the response in the flow intent: a response at
            # a known ingress holds the source off on every switch (`loop.covering`).
            out["ask"]["detection"]["incident"] = {
                k: detection["incident"].get(k) for k in ("key", "ingress", "switches")}
        out["ok"] = True
    except (ResponseRefused, flow_ops.Refused) as exc:
        out["error"] = str(exc)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        log.error("sdn respond: the response could not be built (%s)", type(exc).__name__)
        out["error"] = f"the response could not be built: {type(exc).__name__}: {exc}"
    return out


def _whole(value) -> bool:
    """An int, never a bool (a carried ask's JSON true is not table 1)."""
    return isinstance(value, int) and not isinstance(value, bool)


def response_shape_refusal(ask: dict, action_id: str) -> str:
    """Why a confirm's carried *ask* is not in the shape `build_response` makes for
    *action_id*, or ``""``. The confirm plans it as the closed loop's writer
    (`protected.RESPONSE_WRITER`), whom a network may name among a protected class's owners, and
    a person's confirm carries its ask back from the page: so only a response's own shape may
    take that writer (Lab 9 Part B, 2026-11-20; the independent review of b3bb6079, A).

    - ``drop_source``: one add in table 0 matching the EtherType and one source address alone,
      with no actions, a hard timeout and Mercury's cookie;
    - ``rate_limit_source``: one meter, then adds in table 0, each matching the EtherType, that
      source and one destination, through that meter, then a goto to a later table or one
      numbered port (`flow_ops.onward`, C4153), each with a hard timeout and
      Mercury's cookie;
    - ``remove_flow``: one delete-strict, and Mercury's own flows put back (``reinstall``)."""
    from modules import protected
    from modules.sdn import flow_intent
    from modules.sdn.match_rules import ETH_IPV4, ETH_IPV6

    changes = ask.get("changes") if isinstance(ask.get("changes"), list) else None
    if not changes or not all(isinstance(c, dict) for c in changes):
        return "the confirm's ask carries no changes"
    words = f"the confirm's ask is not in the shape {action_id} makes"

    def objects(c):
        # A carried ask is a page's, so any part may be the wrong type: refused, never raised
        # (the review of 5d7799f0, E).
        f, meter = c.get("flow", {}), c.get("meter", {})
        return (isinstance(f, dict) and isinstance(meter, dict)
                and isinstance(f.get("match", {}), dict)
                and isinstance(f.get("actions", []), list)
                and all(isinstance(a, dict) for a in f.get("actions") or []))

    if not all(objects(c) for c in changes):
        return f"{words}: a flow, its match, its actions or a meter is not an object"

    def mercury(flow):
        return flow_intent.is_mercury(protected.cookie_number(flow.get("cookie")))

    def timed(flow):
        hard = flow.get("hard_timeout")
        return isinstance(hard, int) and not isinstance(hard, bool) and hard > 0

    def source_of(match, extra=()):
        # Each address one string (a carried list was unhashable and raised, the review of
        # 3bb37445): anything else is not the shape.
        fam = {"ipv4_src": ETH_IPV4, "ipv6_src": ETH_IPV6}
        keys = set(match)
        for src, eth in fam.items():
            want = {"eth_type", src} | {k.replace("_src", "_dst") for k in extra if k == src}
            if (keys == want and match.get("eth_type") == eth
                    and all(isinstance(match[k], str) for k in want - {"eth_type"})):
                return match[src]
        return None

    if action_id == "drop_source":
        if len(changes) != 1 or changes[0].get("do") != "add_flow" or changes[0].get("reinstall"):
            return f"{words}: one flow added, not {len(changes)} change(s)"
        f = changes[0].get("flow") or {}
        if (f.get("table_id") != 0 or f.get("actions") or not timed(f) or not mercury(f)
                or source_of(f.get("match") or {}) is None or not ask.get("response")):
            return f"{words}: a drop of one source address in table 0, with a hard timeout"
        return ""
    if action_id == "rate_limit_source":
        meter, flows = changes[0], changes[1:]
        if meter.get("do") != "add_meter" or not flows:
            return f"{words}: one meter, then its flows"
        meter_id = (meter.get("meter") or {}).get("meter_id")
        sources = set()
        for c in flows:
            f = c.get("flow") or {}
            m = f.get("match") or {}
            src_key = "ipv4_src" if "ipv4_src" in m else "ipv6_src"
            acts = f.get("actions") or []
            # Through the meter, then on as the switch's own flows send it (C4153,
            # `flow_ops.onward`): a goto to a later table (a pipeline's forwarding table), or,
            # on a single table, its forwarding flow's one numbered port. Never NORMAL, a
            # reserved port or anything else a carried ask could add.
            then = acts[1] if len(acts) == 2 else {}
            # A real port only: OpenFlow's reserved ports are numbers too (NORMAL 0xfffffffa,
            # CONTROLLER 0xfffffffd, …), above OFPP_MAX (0xffffff00), and 0 is no port; a
            # table is 1 to 254 (OFPTT_MAX), never back to table 0 (the review of ce2318df).
            onward_ok = (
                (then.get("type") == "GOTO_TABLE" and _whole(then.get("table_id"))
                 and 0 < then["table_id"] <= 0xFE)
                or (then.get("type") == "OUTPUT" and _whole(then.get("port"))
                    and 1 <= then["port"] <= 0xFFFFFF00))
            ok = (c.get("do") == "add_flow" and not c.get("reinstall") and f.get("table_id") == 0
                  and timed(f) and mercury(f) and source_of(m, extra=(src_key,)) is not None
                  and len(acts) == 2 and acts[0].get("type") == "METER"
                  and acts[0].get("meter_id") == meter_id and onward_ok)
            if not ok:
                return (f"{words}: each flow in table 0 from the source to one destination, "
                        "through the meter, then a goto to a later table or one numbered "
                        "port, with a hard timeout")
            sources.add(m.get(src_key))
        if len(sources) != 1 or not ask.get("response"):
            return f"{words}: one source"
        return ""
    if action_id == "remove_flow":
        removes = [c for c in changes if c.get("do") == "remove_flow"]
        rest = [c for c in changes if c.get("do") != "remove_flow"]
        if len(removes) != 1 or changes[0] is not removes[0] or not all(
                c.get("do") == "add_flow" and c.get("reinstall") and mercury(c.get("flow") or {})
                for c in rest):
            return f"{words}: one flow removed, and only Mercury's own put back"
        return ""
    return f"{action_id!r} is not in the response catalogue ({', '.join(CATALOGUE)})"


def respond_to_threat(network: str, detection: dict, action_id: str = None,
                      params: dict = None, *, confirm: dict = None, actor: str = "",
                      actor_verified: str = "", mode: str = "hitl", autonomous: dict = None,
                      classified_by: str = DEFAULT_WORDS, driver=None, override: str = "",
                      **apply_kwargs) -> dict:
    """S8: answer *detection* with a catalogue action, through the flow-operation core.

    Without *confirm*: the PREVIEW, writing nothing: ``{"ok", "error", "action", "risk",
    "params", "ask", "plan"}``, the plan carrying the exact requests and their hash.
    With *confirm* ``{"ask", "hash"}`` (the preview's ask, carried back unchanged, and the hash
    the person confirmed; *detection*, when given, the one it answers, whose port's hosts a
    chosen source is held to, `confirm_source_refusal`): the APPLY (`flow_ops.apply`), as
    *actor*, in *mode* (``hitl``: a
    person's confirm; ``auto``: *autonomous* names the setting and its reason), recorded with
    the detection it answers and *classified_by*, who chose the action: the catalogue's
    default in code, or the AI call that proposed it (`classified_words`).

    **A source never targeted on the network** (C2010, `declared.never_in`): the preview says so
    (``never_target``, and a warning), and the confirm is refused unless a person gives their
    reason (*override*), kept with the response; AUTO's is refused whatever it carries."""
    from modules.sdn import declared, flow_ops, modes

    if confirm is None:
        built = build_response(network, detection, action_id, params, driver=driver)
        if not built["ok"]:
            return dict(built, plan=None)
        from modules import protected
        p = flow_ops.plan(network, built["ask"], driver=driver,
                          writer=protected.RESPONSE_WRITER)
        source = built["params"].get("source") or (detection or {}).get("source") or ""
        if p["ok"] and built["action"] == "rate_limit_source":
            p["will_not"].append(rate_limit_gap(source, built["params"], built.get("same_host")))
        elif p["ok"] and built["action"] == "drop_source":
            # The drop's own family gap, said on its screen (C2148), not only in the manual.
            gap = drop_gap(source, built.get("same_host"))
            if gap:
                p["will_not"].append(gap)
        never = (declared.never_in(network, built["ask"])
                 if p["ok"] and built["action"] in modes.SOURCE_ACTIONS else "")
        return dict(built, plan=p, ok=p["ok"], error=p["error"], never_target=never)
    ask = (confirm or {}).get("ask")
    if not isinstance(ask, dict):
        return {"ok": False, "error": "a confirm carries the previewed ask", "outcome": "refused"}
    # The action is the one the preview built (`build_response` binds it into the ask), held
    # against the network's policy again at the confirm: a policy changed since the preview,
    # or an action named apart from its preview, sends nothing.
    previewed = ask.get("action") or ""
    if not previewed:
        return {"ok": False, "outcome": "refused", "error": (
            "the confirm's preview names no action (one made before this release): nothing "
            "was sent; preview again")}
    if action_id and action_id != previewed:
        return {"ok": False, "outcome": "refused", "error": (
            f"the confirm names {action_id} and its preview {previewed}: nothing was sent; "
            "preview again")}
    action_id = previewed
    # Only a response's own shape is planned as the closed loop's writer (C4130).
    refusal = response_shape_refusal(ask, action_id)
    if refusal:
        return {"ok": False, "outcome": "refused", "error": f"{refusal}: nothing was sent"}
    refusal = policy_refusal(network, answered_rule(ask.get("detection") or {}), action_id)
    if refusal:
        return {"ok": False, "outcome": "refused", "error": f"{refusal}: nothing was sent"}
    # A source chosen among a port's hosts (C2002), held to those hosts again at the confirm,
    # when the caller hands the detection it answers (the route does, from the response kept).
    refusal = confirm_source_refusal(ask, detection) if isinstance(detection, dict) else ""
    if refusal:
        return {"ok": False, "outcome": "refused", "error": refusal}
    # AUTO never acts on an inferred source (C2147): an unattended confirm whose ask's source
    # was found in the topology or chosen (its ``source_from``), or whose detection's source
    # the flows do not name, sends nothing; the loop's `modes.decide` hands it to a person first.
    never = declared.never_in(network, ask) if action_id in modes.SOURCE_ACTIONS else ""
    override = " ".join((override or "").split())[:300]
    if never and (mode == "auto" or not override):
        return {"ok": False, "outcome": "refused", "error": never + (
            ", and AUTO never acts on such a host" if mode == "auto" else
            ", and a response against it carries your reason, and none was given")
            + ": nothing was sent"}
    if mode == "auto":
        # The one stop switch, asked again at the send (C2016): pressed since the preview.
        refusal = modes.stopped_words() or auto_source_refusal(ask, detection, action_id, network)
        if refusal:
            return {"ok": False, "outcome": "refused", "error": f"{refusal}: nothing was sent"}
    # The control-plane guard and B again at the confirm, on the ask carried back (C2022,
    # C2379): `flow_ops.apply` plans again, and the plan asks them before anything is sent.
    response = {"kind": "response", "action": action_id, "risk": CATALOGUE.get(
        action_id or "", {}).get("risk", ""), "detection": ask.get("detection") or {},
        "classified_by": classified_by or DEFAULT_WORDS}
    if never:
        response["never_target"] = {"words": never, "reason": override}
    from modules import protected
    done = flow_ops.apply(network, ask, (confirm or {}).get("hash", ""), actor=actor,
                          actor_verified=actor_verified, mode=mode, autonomous=autonomous,
                          response=response, driver=driver, writer=protected.RESPONSE_WRITER,
                          **apply_kwargs)
    return dict(done, overrode=override) if never else done


#: The meter's unit as a response's log line says it, from its flags.
METER_UNITS = {"KBPS": "kbps", "PKTPS": "pktps"}


def _switch_name(network: str, connection: str, dpid) -> str:
    """The name switch *dpid* reports (its OpenFlow description, as the SDN reader last kept
    it), or "" when Mercury knows none: never guessed."""
    from modules.sdn import topology
    from modules.sdn.drivers.base import parse_dpid

    try:
        want = parse_dpid(dpid)
        for c in topology.stored(network).get("controllers") or []:
            if not connection or c.get("name") == connection:
                name = (c.get("names") or {}).get(want)
                if name:
                    return str(name)
    except Exception:                                 # noqa: BLE001 (no name: said as none)
        return ""
    return ""


def entry_words(flow: dict) -> str:
    """A flow entry as read back, every field a response's log line names: its match,
    actions, priority, idle and hard timeouts and cookie (and its table when not 0)."""
    from modules.sdn import flow_ops
    from modules.sdn.flow_intent import action_words, cookie_hex

    return (f"match {flow_ops.match_words(flow.get('match'))}; actions "
            f"{action_words(flow.get('actions'))}; priority {flow.get('priority', 0)}; "
            f"idle timeout {flow.get('idle_timeout') or 0} s; hard timeout "
            f"{flow.get('hard_timeout') or 0} s; cookie {cookie_hex(flow.get('cookie') or 0)}"
            + (f"; table {flow['table_id']}" if flow.get("table_id") else ""))


def meter_words(meter: dict) -> str:
    """A meter as read back: its id, and each band's type, rate, unit and burst."""
    flags = [str(f).upper() for f in meter.get("flags") or []]
    unit = next((METER_UNITS[f] for f in flags if f in METER_UNITS), "unit not reported")
    bands = "; ".join(f"band {str(b.get('type') or '?').lower()}, rate {b.get('rate')} {unit}, "
                      f"burst {b.get('burst_size') or 0}" for b in meter.get("bands") or [])
    return f"meter {meter.get('meter_id')}: {bands or 'no band reported'}"


def response_words(done: dict, *, action: str, who: str, switch: str) -> str:
    """A response's line in the loop's log, from its operation *done* (`respond_to_threat`'s
    apply): who applied *action* on *switch*, the operation's id and outcome, and the
    resulting entries as READ BACK by its Verify (`flow_ops.read_back`): each flow's match,
    actions, priority, timeouts and cookie, a meter's band, a removed flow gone. An entry
    Verify did not read back is said so, never drawn from the request sent."""
    from modules.sdn import flow_ops
    from modules.sdn.flow_intent import cookie_hex

    outcome = done.get("outcome") or "refused"
    why = done.get("error") or "no reason given"
    if outcome == "refused":
        return f"{who}'s {action} on switch {switch} was refused: nothing was sent ({why})"
    head = f"{who} applied {action} on switch {switch}, operation {done.get('id') or 'none'}"
    if outcome == "rolled_back":
        return f"{head}: rolled back ({why}); nothing of it is in force"
    if outcome != "verified":
        return f"{head}: {outcome.replace('_', ' ')} ({why}); look at the switch now"
    said = []
    for r in (done.get("verify") or {}).get("read_back") or []:
        if r["role"] in ("add_flow", "edit_flow"):
            what = "reinstalled flow" if r.get("reinstall") else "flow"
            if r.get("flow"):
                said.append(f"{what} {entry_words(r['flow'])}")
            else:
                said.append(f"{what} cookie {cookie_hex(r.get('cookie') or 0)}: Verify did not "
                            "read it back" + ("" if r.get("read") else
                                              " (the table could not be read)"))
        elif r["role"] == "remove_flow":
            gone = ("gone from the table as read back" if r.get("gone") else
                    "Verify did not read the table" if not r.get("read") else
                    "still in the table as read back")
            named = r.get("removed") or {}
            said.append(f"removed flow match {flow_ops.match_words(named.get('match'))}; "
                        f"priority {named.get('priority', 0)}; cookie "
                        f"{cookie_hex(named.get('cookie') or 0)}"
                        + (f"; table {named['table_id']}" if named.get("table_id") else "")
                        + f": {gone}")
        elif r["role"] == "add_meter":
            said.append(meter_words(r["meter"]) if r.get("meter") else
                        f"meter {r.get('meter_id')}: Verify did not read it back")
    if not said:
        said = ["Verify read nothing back for it"]
    return f"{head}: verified; as read back: " + " | ".join(said)


def log_response(network: str, done: dict, *, action: str, who: str, ask: dict = None,
                 now: float = None, response_id: str = "", basis: str = "",
                 overrode: str = "") -> dict:
    """Write a response's line to the loop's log (`loop.say`, step ``respond``): the one
    writer, for AUTO's apply in a pass and a person's confirm on SDN › Responses
    (`response_words` says what it holds). Never raises: a line that could not be written is
    said in the answer (``logged`` False, ``error``), so a response that was applied is never
    reported as failed by its log."""
    from modules.sdn import loop
    from modules.sdn.drivers.base import dpid_hex, parse_dpid

    ask = ask or {}
    plan = done.get("plan") or {}
    conn = plan.get("connection") or ask.get("connection") or ""
    dpid = plan.get("dpid") if plan.get("dpid") is not None else ask.get("dpid")
    try:
        switch = dpid_hex(parse_dpid(dpid))
    except Exception:                                 # noqa: BLE001 (said as given)
        switch = str(dpid or "unknown")
    from modules.sdn import known

    # NetBox's name, else the switch's own description, never Open vSwitch's "None" (queue 16).
    name = known.name_of(network, conn, dpid)
    shown = f"{switch} ({name})" if name else switch
    words = response_words(done, action=action, who=who, switch=shown)
    if basis:
        # AUTO's basis for the source it acted on (C4154): NetBox's declaration, or the flows.
        words += f"; its source: {basis}"
    if overrode:
        words += f"; sent against a host never targeted, because: {overrode}"
    extra = {"operation": done.get("id") or "", "action": action, "actor": who,
             "dpid": switch, "outcome": done.get("outcome") or "refused",
             "read_back": (done.get("verify") or {}).get("read_back") or []}
    if response_id:
        extra["response"] = response_id
    try:
        return dict(loop.say(network, "respond", words, now, **extra), logged=True)
    except Exception as exc:                          # noqa: BLE001 (said in the answer)
        log.error("sdn respond: the response's log line on %s could not be written (%s)",
                  network, type(exc).__name__)
        return {"step": "respond", "words": words, "logged": False,
                "error": f"{type(exc).__name__}: {exc}"}


def classified_words(classification: dict, action: str) -> str:
    """Who chose *action* for a response: the AI call that proposed it (its id and model), when
    *classification* is kept and proposes that action; else the catalogue's default."""
    c = classification or {}
    if c.get("call_id") and c.get("action_id") == action:
        return f"proposed by AI call {c['call_id']} ({c.get('model', '')}), checked in code"
    return DEFAULT_WORDS


# ───────────────────────────────────────────────────────────────────────────── classify's schema

class ThreatType(str, Enum):
    port_scan = "port_scan"
    flood = "flood"
    unauthorised_flow = "unauthorised_flow"
    other = "other"
    none = "none"


class Severity(str, Enum):
    none = "none"
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


#: The catalogue's actions and ``none``, as the classifier may name them.
ActionId = Enum("ActionId", {a: a for a in (*CATALOGUE, NO_ACTION)}, type=str)


class RateUnit(str, Enum):
    kbps = "kbps"
    pktps = "pktps"


class Parameters(StrictModel):
    """The action's parameters: the source address (drop and rate-limit), the flow's evidence
    id (remove), the hard timeout in seconds (0: the network's default), the rate (0: the
    catalogue's default rate and burst), its unit and its burst."""
    source: str
    flow: str
    hard_timeout: int
    rate: int
    unit: RateUnit
    burst: int


@register("sdn_classify", 1)
class ThreatAssessment(StrictModel):
    """The lab's schema (threat_detected, threat_type, severity, affected_devices,
    recommended_action, reasoning), the reasoning first, then the catalogue action, its
    parameters and the evidence ids it rests on."""
    reasoning: str
    threat_detected: bool
    threat_type: ThreatType
    severity: Severity
    affected_devices: list[str]
    recommended_action: str
    action_id: ActionId
    parameters: Parameters
    evidence_refs: list[str]
