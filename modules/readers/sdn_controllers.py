"""modules/readers/sdn_controllers.py — the SDN reader (PHASE8_PLAN 17.1 S11): one network's
controller connections, read for SDN › Controllers and SDN › Flows (boards SdnControllers and
SdnFlows, signed off 2026-10-27).

Everything those screens draw about a controller comes from here, never a controller call per
page view (CLAUDE.md, "Enterprise scale"). Per network, every `sdn_controllers` connection
(`modules/sdn/connections.py`, each network's own, C1841), each read through its driver:
- **the closed loop's read** (`closed_loop.collect_threat_data`, one home for what a switch's
  table and ports are): the switch list, each switch's whole flow table, its port counters
  twice `SAMPLE_INTERVAL` apart, and the flow granularity found (``coverage``);
- **per connection,** the driver's `test()` (the controller's version where it reports one),
  and that answer's own time: the controller host's clock against Mercury's (``clock``,
  `modules/sdn/host_clock.py`, C2982), with no request of its own;
- **per switch,** what it says it is (`switch_desc`: its own name, ``dp_desc``), and where the
  driver declares `read_meters`, its meters and its meter features, and where it declares
  `read_port_desc`, each port's link and admin state (`port_desc`, for SDN › Switches, C2686),
  each read on its own;
- **what its flows can show** (C1995): its ports' rates over the two samples (``rates``), its
  drop flows counted, and since when its flows have named no transport port (``blind_since``),
  so the scan rule sees packet rates alone there (`_blind_since`);
- **whose each flow is** (`flow_intent.classify` over the network's flow intent): Mercury's,
  Mercury's and not as recorded, the controller's own, or unauthorised; each of Mercury's flows
  not installed, missing or expired, and each of Mercury's recorded meters the switch does not
  hold (``meter_records``, `flow_intent.meter_records`; C2018);
- **per connection, its topology** where the driver declares `read_topology` (PHASE8_PLAN 17.1
  S14): the switches with their ports, the links the controller discovered and the hosts it
  learned (`topology`, one read), the one source of the Topology view's controller layer and
  the endpoint layer's controller-learned hosts (`modules/sdn/topology.py` reads it from this
  store); a topology that cannot be read keeps its last good read with that read's time.

**A switch the controller no longer lists** is kept as ``gone`` with since when (`_gone`), for
Needs attention's row on a switch that left (C2766).

**Each app Mercury's record runs** on a controller answering on the connection has its
``/health`` read (``apps``, `_app_health`; C2766), GET only, in the post-check's shape, with
since when one has not been healthy: SDN › Apps draws it and Needs attention's row on an app
failing its /health reads it. Where each /health is comes from the registered manifests of the
set recorded (`_deployed`), read once per deployed set.

**A connection that fails keeps what it last read** (reader_job rule 3, per connection): it is
``not_answering`` with the error, since when and how many reads in a row, and its switches as
last read, with that read's time. A network whose connection list cannot be read fails the whole
read, and the reader keeps its last good value. A network with no connection is ``none``;
another network's never reads Default's (C1841), and one with none set is not read at all
(`settings_scope.URL_KEYS`: its list is its "URL").

**Calls per read**, a connection with N switches: the closed loop's 1 + 3N, `test()`'s 1, the
topology's 1 (3 requests on Ryu: switches, links, hosts), and per switch its description, its
meters and meter features for a driver that reads meters, and its port descriptions for one
that reads them (4N driver calls on Ryu, which declares both; 5N requests, its meters being
two, configuration and statistics), else N: every switch's reads at once
(`fanout.read_each`); and one /health request per app Mercury's record runs there, each
bounded per request (`base.app_health_bound`).
"""

import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

READER_NAME = "sdn-controllers"
#: The lab's controller application idles its flows out after 30 s (PHASE8_PLAN 17.6:
#: `l4_switch_13.py`, one flow per probed port "for at least one read interval"), so a read
#: every 30 s sees each flow at least once.
INTERVAL_SECONDS = 30
#: The two port samples' spacing: the closed loop's least (`closed_loop.MIN_INTERVAL`), enough
#: for the rates SDN › Responses draws as a glance, said over how long (C1995); the loop's own
#: detection reads at its own interval (S10).
SAMPLE_INTERVAL = 1.0
STATES = ("connected", "partial", "not_answering", "not_built")
#: What a port description keeps for SDN › Switches (C2686): its number and name, and the two
#: values a health check reads (`drivers.base.PortDesc`: LINK_DOWN and PORT_DOWN, never LIVE).
PORT_FIELDS = ("port_no", "name", "link_up", "admin_up")


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _previous(network: str) -> dict:
    """*network*'s last good value, or {} (none yet, or the store unreadable: a reader's cache
    is re-derivable, rule 10)."""
    got = reader_job.read_cached_for(READER_NAME, network)
    return (((got.get("doc") or {}).get("last_good") or {}).get("value")) or {}


def _meter_owner(meter_id, flows, recorded: bool = False) -> dict:
    """Whose a meter is, by the flows that use it (`METER` among their actions): Mercury's when
    one of Mercury's flows does, the controller's own when one of its own does, else no flow
    read uses it: ``mercury_unused`` where Mercury's flow intent records it as Mercury's and not
    withdrawn (*recorded*: a policy's or a response's meter its flows' expiry left behind,
    C4150, which SDN › Flows offers to remove), ``unused`` otherwise."""
    users = [f for f in flows if any(a.get("type") == "METER" and a.get("meter_id") == meter_id
                                     for a in f.get("actions") or [])]
    owners = {f.get("owner") for f in users}
    for owner in ("mercury", "mercury_differs", "unauthorised", "external", "controller_own"):
        if owner in owners:
            return {"owner": owner, "flows": len(users)}
    return {"owner": "mercury_unused" if recorded else "unused", "flows": 0}


def _switch_extras(drv, dpid: int, reads_meters: bool, reads_ports: bool = False) -> dict:
    """What a switch says it is, its meters and meter features where the driver reads them, and
    its ports' link and admin state where the driver reads port descriptions (C2686): each read
    on its own, its failure said, never dropping the others."""
    out = {"name": "", "desc_error": "", "meters": None, "meters_error": "",
           "meter_features": None, "features_error": "", "port_desc": None,
           "port_desc_error": ""}
    if reads_ports:
        got = drv.port_desc(dpid)
        if got.get("ok"):
            out["port_desc"] = [{k: p.get(k) for k in PORT_FIELDS}
                                for p in got.get("ports") or []]
        else:
            out["port_desc_error"] = got.get("error") or "no answer"
    desc = drv.switch_desc(dpid)
    if desc.get("ok"):
        out["name"] = str(((desc.get("desc") or {}).get("dp_desc")) or "").strip()
    else:
        out["desc_error"] = desc.get("error") or "no answer"
    if reads_meters:
        got = drv.meters(dpid)
        if got.get("ok"):
            out["meters"] = got.get("meters") or []
        else:
            out["meters_error"] = got.get("error") or "no answer"
        feat = drv.meter_features(dpid)
        if feat.get("ok"):
            out["meter_features"] = feat.get("features")
        else:
            out["features_error"] = feat.get("error") or "no answer"
    return out


#: What a port's rate keeps of the closed loop's (`closed_loop._rates`) for SDN › Responses.
RATE_FIELDS = ("port_no", "rx_pps", "tx_pps", "rx_bytes_per_s", "tx_bytes_per_s", "note")


def _blind_since(sw: dict, before: dict, now_iso: str) -> str:
    """Since when switch *sw*'s flows, as read, have named no transport port, so a scan on it
    shows as a packet rate alone (C1995); "" when they name one. *before* is the switch as last
    read: a read that could not say (no coverage) keeps what was known."""
    was = (before or {}).get("blind_since") or ""
    cov = sw.get("coverage")
    if not cov:
        return was
    return "" if cov.get("scan_by_ports") else was or now_iso


#: The most switches a connection remembers as gone, the newest kept.
GONE_KEPT = 200


def _gone(before: dict, listed, now_iso: str) -> list:
    """The switches this connection listed before and does not list now (C2766): ``[{"dpid",
    "dpid_hex", "name", "since", "last_listed"}]``, *since* the first read that missed it and
    *last_listed* the last one that held it. One leaves when the controller lists it again.
    *before* is the connection as last read, *listed* the datapath ids of this read."""
    here = set(listed)
    out = {g["dpid"]: g for g in before.get("gone") or [] if g.get("dpid") not in here}
    for s in before.get("switches") or []:
        if s.get("dpid") not in here:
            out[s.get("dpid")] = {"dpid": s.get("dpid"), "dpid_hex": s.get("dpid_hex") or "",
                                  "name": s.get("name") or "", "since": now_iso,
                                  "last_listed": before.get("last_good_at") or ""}
    return sorted(out.values(), key=lambda g: g.get("since") or "")[-GONE_KEPT:]


def _carried(conn: dict, before: dict, error: str, now_iso: str) -> dict:
    """A connection that failed this read: its error, since when and how many reads in a row,
    and what it last read whole (its switches, version, that read's time, its topology)."""
    was_failing = before.get("state") == "not_answering"
    return dict(conn, state="not_answering", error=error,
                failing_since=(before.get("failing_since") if was_failing else None) or now_iso,
                failures=(before.get("failures") or 0) + 1 if was_failing else 1,
                version=before.get("version"), version_note=before.get("version_note", ""),
                switches=before.get("switches") or [], gone=before.get("gone") or [],
                last_good_at=before.get("last_good_at"),
                topology=_topology_kept((before.get("topology") or {}), error))


#: A connection's topology as stored (PHASE8_PLAN 17.1 S14): ``state`` read, could not read
#: (with ``error``, and the last good read's ``switches``, ``links`` and ``hosts`` kept with
#: ``read_at``, that read's time), or not_declared (the driver has no `read_topology`).
TOPOLOGY_STATES = ("read", "could not read", "not_declared")


def _topology_kept(before: dict, error: str) -> dict:
    """The last good topology, kept whole with its own time, marked as not read now."""
    return {"state": "could not read" if before.get("state") != "not_declared"
            else "not_declared", "error": error,
            "read_at": before.get("read_at") or "",
            "switches": before.get("switches") or [], "links": before.get("links") or [],
            "hosts": before.get("hosts") or [], "hosts_note": before.get("hosts_note", ""),
            "links_note": before.get("links_note", "")}


def _topology(drv, decl: dict, before: dict, now_iso: str) -> dict:
    """The controller's topology this read: its switches with their ports, its links and the
    hosts it learned (`ControllerDriver.topology`), or, when it cannot be read, the last good
    one kept with its time and why; a driver that does not declare `read_topology` says so."""
    if "read_topology" not in decl.get("capabilities", []):
        why = (decl.get("absent") or {}).get("read_topology", "")
        return {"state": "not_declared", "read_at": "", "switches": [], "links": [],
                "hosts": [], "hosts_note": "",
                "error": "the driver does not declare read_topology" + (f": {why}" if why
                                                                         else "")}
    got = drv.topology()
    if not got.get("ok"):
        return _topology_kept(before, got.get("error") or "no answer")
    return {"state": "read", "error": "", "read_at": now_iso,
            "switches": got.get("switches") or [], "links": got.get("links") or [],
            "hosts": got.get("hosts") or [], "hosts_note": got.get("hosts_note", ""),
            "links_note": got.get("links_note", "")}


#: Each deployed request's ``{app: REST prefix}`` (`deploy_op.sent_prefixes`), by network and the
#: request's own text. A request names each app's version and its bytes' sha256, so its
#: manifests, and the prefixes they declare, never change: the registry (every version's blobs
#: read again) is read once per deployed set in a process, never on each 30 s read. Bounded by
#: `_PREFIXES_KEPT` sets, the oldest dropped first.
_PREFIXES: dict = {}
_PREFIXES_KEPT = 64


def _deployed(network: str) -> dict:
    """``{"apps": {connection: {controller: {app: prefix or None}}}, "hosts": {connection:
    [controller]}, "error"}``: each app Mercury's record runs on each of *network*'s
    controllers (`controller_deploy_receipts.record`, C2766), by the controller connection that
    controller answers on (`connections.choose`), with where its ``/health`` is; None for an
    app whose version is not registered, so where its /health is is not known. *hosts* names
    each controller host a deploy is recorded for by the connection it answers on, so a
    connection not answering inside its host's planned restart window (a deploy declares it on
    the host) is told apart from one that stopped. With no deploy recorded, only the receipts
    file is read."""
    import json

    from modules import controller_deploy_receipts as DR
    from modules.apps import deploy_op
    from modules.sdn import connections

    got = DR.read(network, limit=10 ** 6)
    if got["state"] == "unreadable":
        return {"apps": {}, "hosts": {}, "error": f"its controller app deploy receipts cannot "
                                                  f"be read ({got['error']})"}
    names = sorted({str(r["controller"]) for r in got["rows"] if r.get("controller")})
    if not names:
        return {"apps": {}, "hosts": {}, "error": ""}
    src = deploy_op.sources()
    listed = src.controllers(network)
    if listed.get("state") != "ok":
        return {"apps": {}, "hosts": {},
                "error": f"its controllers: {listed.get('error') or listed.get('state')}"}
    by_name = {c["name"]: c for c in listed.get("controllers") or []}
    out, hosts, why = {}, {}, []
    for name in names:
        ctl = by_name.get(name)
        if ctl is None:
            continue                # left NetBox: nothing to read
        conn, words = connections.choose(network, ctl.get("connection") or "",
                                         purpose=f"the one {name} answers on")
        if words:
            why.append(f"{name}'s apps: {words}")
            continue
        hosts.setdefault(conn, []).append(name)
        rec = DR.record(network, name)
        if rec.get("state") != "ok":
            continue                # no set recorded: no app runs to read
        request = rec.get("request") or {}
        key = (network, json.dumps(request, sort_keys=True))
        if key not in _PREFIXES:
            registered = src.registered(network)
            if registered.get("state") != "ok":
                why.append(f"{name}'s apps: the app registry "
                           f"({registered.get('error') or registered.get('state')})")
                continue
            while len(_PREFIXES) >= _PREFIXES_KEPT:
                _PREFIXES.pop(next(iter(_PREFIXES)))
            _PREFIXES[key] = deploy_op.sent_prefixes(request, registered)
        out.setdefault(conn, {})[name] = {
            a.get("name"): _PREFIXES[key].get(a.get("name")) for a in request.get("apps") or []}
    return {"apps": out, "hosts": hosts, "error": "; ".join(why)}


def _app_health(drv, deployed: dict, before: dict, now_iso: str) -> dict:
    """``{controller: {app: entry}}``: each app Mercury's record runs on a controller answering
    on this connection (*deployed*, `_deployed`'s ``{controller: {app: prefix}}``), its
    ``/health`` read now through the connection's driver (`post_check.read_health`, GETs only),
    in the post-check's shape with the read's time ``at`` and, for one not healthy, ``since``,
    the first read in a row that found it so (*before*, the last read's, carries it). An app
    whose version is not registered is unreadable, naming why, and nothing is sent for it."""
    from modules.apps import post_check

    out = {}
    for ctl, apps in sorted(deployed.items()):
        known = {a: p for a, p in apps.items() if p}
        got = post_check.read_health(drv, known)
        for app in sorted(set(apps) - set(known)):
            got[app] = post_check.health_entry({
                "state": post_check.UNREADABLE,
                "error": (f"{app}'s version is not registered, so where its /health is is not "
                          "known")})
        was = before.get(ctl) or {}
        for app, entry in got.items():
            entry["at"] = now_iso
            if not entry["ok"]:
                prior = was.get(app) or {}
                entry["since"] = (prior.get("since") if prior and not prior.get("ok")
                                  else None) or now_iso
        out[ctl] = got
    return out


def read(list_name: str = "", clock=time.time, previous=None, driver=None,
         sleep=time.sleep) -> dict:
    """One network's controllers (see the module). *driver* is ``driver(network, name) ->
    connections.driver_for``'s answer (a test's fakes); *previous* the last good value (read
    from the store when None); *clock* the wall clock the value is stamped with."""
    from modules import fanout
    from modules import list_settings as L
    from modules.sdn import closed_loop, connections, flow_intent, host_clock
    from modules.sdn.drivers import DRIVERS

    network = list_name or L.DEFAULT_LIST
    now_iso = _iso(clock())
    out = {"network": network, "read_at": now_iso, "state": "none", "error": "",
           "controllers": [], "intent": {"state": "ok", "error": ""}}
    listed = connections.connections(network)
    if listed["state"] == "unreadable":
        raise RuntimeError(f"{network}'s controller connections could not be read: "
                           f"{listed['error']}")
    if listed["state"] != "ok":
        out["state"] = listed["state"]
        return out
    if previous is None:
        previous = _previous(network)
    before = {c.get("name"): c for c in (previous or {}).get("controllers") or []}
    make = driver or connections.driver_for
    opened = {}

    def open_once(net, name):
        if name not in opened:
            opened[name] = make(net, name)
        return opened[name]

    data = closed_loop.collect_threat_data(network, SAMPLE_INTERVAL, sleep=sleep,
                                           now=clock, driver=open_once)
    collected = {c["connection"]: c for c in data.get("controllers") or []}
    intent = flow_intent.intent(network)
    out["intent"] = {"state": intent["state"], "error": intent.get("error", "")}
    # The declared external flow owners (C3930), from the committed NSOT export: their flows
    # are drawn as theirs, and an entry refused is said on SDN › Flows with why.
    from modules import protected
    external = protected.external_for_network(network)
    out["external"] = {k: external[k] for k in ("state", "owners", "refused", "source",
                                                "error")}
    meter_rows = (flow_intent.meters(network).get("meters") or []) \
        if intent["state"] == "ok" else []
    # The apps Mercury's record runs on each controller (C2766), whose /health each answering
    # connection reads below; what kept them from being known is said, never the read's end.
    try:
        deployed = _deployed(network)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        deployed = {"apps": {}, "hosts": {}, "error": f"the deployed apps could not be read "
                                                      f"({type(exc).__name__}: {exc})"[:300]}
    out["apps_error"] = deployed["error"]
    for conn in listed["connections"]:
        cls = DRIVERS.get(conn["kind"])
        decl = cls.declaration() if cls else {"capabilities": [], "absent": {}}
        entry = {"name": conn["name"], "kind": conn["kind"], "label": conn["label"],
                 "status": conn["status"], "url": conn["url"],
                 "verify_tls": conn["verify_tls"], "timeout": conn["timeout"],
                 "southbound": conn["southbound"], "own_cookies": conn["own_cookies"],
                 "capabilities": decl["capabilities"], "absent": decl["absent"],
                 "read_at": now_iso,
                 "hosts": (deployed.get("hosts") or {}).get(conn["name"]) or []}
        prior = before.get(conn["name"]) or {}
        got = collected.get(conn["name"]) or {"state": "unreadable", "error": "not read",
                                         "switches": []}
        if conn["status"] != "built":
            out["controllers"].append(dict(entry, state="not_built", error=(
                f"the {conn['label']} driver is not built (status: {conn['status']}), so "
                "nothing is read"), switches=[]))
            continue
        drv = (opened.get(conn["name"]) or {}).get("driver")
        if drv is None or (got["state"] == "unreadable" and not got.get("switches")):
            out["controllers"].append(_carried(entry, prior, got.get("error") or
                                               (opened.get(conn["name"]) or {}).get("error")
                                               or "no answer", now_iso))
            continue
        test = drv.test()
        entry.update(version=test.get("version"), version_note=test.get("version_note", ""),
                     clock=host_clock.kept(getattr(drv, "host_clock", None),
                                           prior.get("clock"), now_iso))
        entry["topology"] = _topology(drv, decl, prior.get("topology") or {}, now_iso)
        entry["apps"] = _app_health(drv, deployed["apps"].get(conn["name"]) or {},
                                    prior.get("apps") or {}, now_iso)
        reads_meters = "read_meters" in decl["capabilities"]
        reads_ports = "read_port_desc" in decl["capabilities"]
        switches = got.get("switches") or []
        extras = fanout.read_each(lambda s: _switch_extras(drv, s["dpid"], reads_meters,
                                                           reads_ports),
                                  switches, name="sdn-switch")
        flows = [f for s in switches for f in s.get("flows") or []]
        judged = [s["dpid"] for s in switches if s.get("active_flows") is not None]
        classed = flow_intent.classify(flows, conn, intent, read_switches=judged,
                                       now=clock(), external=external["owners"])
        by_dpid = {}
        for f in classed.get("flows") or []:
            by_dpid.setdefault(f.get("dpid"), []).append(f)
        records = {}
        for r in classed.get("records") or []:
            records.setdefault(r.get("dpid"), []).append(r)
        rows = []
        was = {s.get("dpid"): s for s in prior.get("switches") or []}
        for s, x in zip(switches, extras):
            if isinstance(x, fanout.Failed):
                x = {"name": "", "desc_error": f"the read raised {x}", "meters": None,
                     "meters_error": f"the read raised {x}", "meter_features": None,
                     "features_error": "", "port_desc": None,
                     "port_desc_error": f"the read raised {x}" if reads_ports else ""}
            sflows = by_dpid.get(s["dpid"], []) if classed.get("state") == "ok" else \
                s.get("flows") or []
            ours = {r.get("meter_id") for r in meter_rows
                    if r.get("connection") == conn["name"] and r.get("dpid") == s["dpid"]}
            meters = [dict(m, **_meter_owner(m.get("meter_id"), sflows,
                                             m.get("meter_id") in ours))
                      for m in x["meters"] or []]
            rows.append({"dpid": s["dpid"], "dpid_hex": s["dpid_hex"], "name": x["name"],
                         "state": s["state"], "error": s["error"],
                         "flows": sflows, "records": records.get(s["dpid"], []),
                         "meter_records": flow_intent.meter_records(
                             conn["name"], s["dpid"],
                             [m.get("meter_id") for m in x["meters"]]
                             if x["meters"] is not None else None, meter_rows, now=clock()),
                         "active_flows": s.get("active_flows"),
                         "coverage": s.get("coverage"), "meters": meters,
                         "drop_flows": len(s.get("drop_flows") or []),
                         "rates": [{k: p[k] for k in RATE_FIELDS if k in p}
                                   for p in s.get("ports") or []],
                         "rates_s": (s.get("sample") or {}).get("elapsed_s"),
                         "blind_since": _blind_since(s, was.get(s["dpid"]), now_iso),
                         "meters_read": x["meters"] is not None,
                         "meters_error": x["meters_error"],
                         "meter_features": x["meter_features"],
                         "features_error": x["features_error"],
                         "desc_error": x["desc_error"], "port_desc": x["port_desc"],
                         "port_desc_error": x["port_desc_error"]})
        entry.update(state="connected" if got["state"] == "ok" else "partial",
                     error=got.get("error", ""), switches=rows, last_good_at=now_iso,
                     gone=_gone(prior, [s["dpid"] for s in switches], now_iso),
                     classified=classed.get("state"),
                     classify_error=classed.get("error", ""))
        out["controllers"].append(entry)
    states = {c["state"] for c in out["controllers"]}
    out["state"] = "ok"
    if states & {"not_answering", "partial"}:
        out["error"] = "; ".join(f"{c['name']}: {c['error']}" for c in out["controllers"]
                                 if c["state"] in ("not_answering", "partial"))
    return out


def _tell_unanswered() -> None:
    from modules.sdn import escalation

    escalation.tell_soon()


READER = reader_job.register(reader_job.Reader(
    name=READER_NAME,
    what=("each network's SDN controller connections: whether each answers, its switches, "
          "their flow tables with whose each flow is, their meters and their ports' state, "
          "for SDN › Controllers, Flows and Switches"),
    endpoints=("each connection's driver: test, the switch list, its topology (switches, "
               "links, hosts) where it declares read_topology, and per switch its flows, "
               "port counters (twice), description, meters and meter features and port "
               "descriptions, and each app Mercury's record runs there, its /health",
               "the network's flow intent (flow_intent.jsonl or the records database)"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the lab's controller application idles its flows out after 30 s, so a "
                    "read every 30 s sees each at least once"),
    read=read,
    invalidates=("sdn",),
    remedy=("Read the connection's error on SDN › Controllers: it names the call the "
            "controller did not answer; its connection is edited on the network's Settings "
            "page, its Integrations tab, the SDN controllers card"),
    window="each controller's switches and flow tables as they are at the read",
    per_group=("sdn_controllers",),
    read_for=lambda list_name: read(list_name=list_name),
    # An incident nobody answered in time is told to its network's team (C2128), in a thread.
    after_store=lambda: _tell_unanswered(),
))
