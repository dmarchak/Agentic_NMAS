"""The endpoint reader (PHASE8_PLAN 15.15's endpoint layer, C1772): each device's MAC table, ARP
and IPv6 neighbours, read through its dialect's platform-pack entries
(`modules/nsot/platform_reads.json`), joined with the DHCP leases (`lease_sources`) into where
each endpoint is attached (`modules/endpoints.locate`).

Read-only, every device at once (`fanout.read_each`): a pack's command is sent only when the
read-only allowlist takes it whole (`readonly_commands.refusal`), so an entry can never be a
write; a dialect with no entry is said as not supported. A device that could not be read is
said with its reason, never as having no endpoints. The hosts a network's SDN controllers
learned join them from the SDN reader's stored topology (`controller_hosts`, PHASE8_PLAN 17.1
S14), located on their switch's port. Each network's value keeps every
endpoint's last location and when it was seen, carried from the previous read (`locate`'s
*previous*), since a switch forgets an idle host's MAC within minutes.

**A device whose VLAN database nothing answers** (C3590) is asked once in the same session
(`vlan_capability.ask`), so a switch of a type Mercury's platform table does not name is measured
with no one running the check; `vlan_check_at` on its entry says when it was last looked at.
"""

import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "endpoints"
#: How often the reader looks: five minutes, the shortest a network may choose. Each network
#: is read only when its own interval (`endpoint_read_interval_minutes`, 15 by default; the
#: operator's ruling of 2026-10-26) has passed since its last read; between reads its value is
#: kept as read, so a host's last location and its age carry.
INTERVAL_SECONDS = 300
INTERVAL_SETTING, INTERVAL_DEFAULT_MINUTES = "endpoint_read_interval_minutes", 15


def interval_minutes(network: str) -> int:
    """The network's `endpoint_read_interval_minutes`; the default when it cannot be read,
    logged (the reader keeps reading at the schedule it had)."""
    from modules import list_settings
    try:
        return int(list_settings.value(network, INTERVAL_SETTING, INTERVAL_DEFAULT_MINUTES))
    except Exception as exc:                            # noqa: BLE001 (the default, logged)
        log.warning("endpoints: %s's %s could not be read (%s); %s min is used", network,
                    INTERVAL_SETTING, exc, INTERVAL_DEFAULT_MINUTES)
        return INTERVAL_DEFAULT_MINUTES


def due(last_read_at: str, minutes: int, now: float) -> bool:
    """Whether a network last read at *last_read_at* is due at *now*: never read, or its
    interval passed, less half a look (so a 15-minute interval is not stretched to 20 by the
    looks' phase)."""
    from modules import endpoints as E
    if not last_read_at:
        return True
    return now - E._epoch(last_read_at) >= minutes * 60 - INTERVAL_SECONDS / 2


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def vlan_check(network: str, row: dict, dialect: str, before: dict, now: float):
    """What to ask *row*'s device about its VLAN database in this read's session (C3590):
    ``(ask, looked_at)``, *ask* a ``fn(conn)`` when nothing answers it (None otherwise) and
    *looked_at* when it was last looked at, from *before*, its entry in the last read. Looked at
    again only after `vlan_capability.ASK_AGAIN_SECONDS`, so a fleet's stored runs are not read
    at every pass. Never raises: a check that cannot be judged asks nothing, logged."""
    from modules import endpoints as E
    from modules.nsot import vlan_capability as V

    host, last = row.get("hostname", ""), (before or {}).get("vlan_check_at") or ""
    if last and now - E._epoch(last) < V.ASK_AGAIN_SECONDS:
        return None, last
    try:
        if V.unknown_device(network, host, dialect):
            return (lambda conn: V.ask(network, host, conn)), ""
    except Exception as exc:                            # noqa: BLE001 (no check this pass)
        log.warning("endpoints: whether %s's VLAN database is known could not be read (%s)",
                    host, type(exc).__name__)
        return None, last
    return None, _iso(now)


def read_device(row: dict, dialect: str, connect=None, vlans=None) -> dict:
    """``{read: rows, "error": "", "not_supported": [read]}`` for one device: one read-only
    session, its dialect's pack commands, each parsed by the pack's pattern. *vlans*, when
    given, is asked last in the same session (`vlan_check`), its answer under ``vlan_check``;
    one that raises is logged and loses nothing read before it. Never raises."""
    from modules import endpoints as E
    from modules import readonly_commands as rc
    from modules.connection import connection_params
    from modules.device import open_stored
    from modules.nsot import credential_rotation as cr

    out = {"error": "", "not_supported": []}
    plan = []
    for read in E.READS:
        e = E.entry(dialect, read)
        if not e:
            out["not_supported"].append(read)
            continue
        why = rc.refusal(e["command"])
        if why:
            out["not_supported"].append(read)
            out["error"] = f"the pack's {read} command is not a read Mercury may send: {why}"
            continue
        plan.append((read, e["command"]))
    if not plan:
        return out
    password, why = open_stored(row)
    if not password:
        out["error"] = why or "no stored credential"
        return out
    if not row.get("device_type"):
        out["error"] = "no device_type in the inventory; not guessed"
        return out
    try:
        if connect is None:
            from modules.connection import open_ssh

            def connect(**params):
                return open_ssh(params, owner="reader:endpoints")
        conn = connect(**connection_params(
            {"device_type": row["device_type"], "ip": row.get("ip", ""),
             "username": row.get("username", "admin")},
            password=password, secret=cr.enable_secret(row)))
        try:
            conn.enable()
            for read, command in plan:
                out[read] = E.parse(dialect, read, conn.send_command(command))
            if vlans is not None:
                try:
                    out["vlan_check"] = vlans(conn)
                except Exception as exc:              # noqa: BLE001 (asked at the next read)
                    log.warning("endpoints: %s's VLAN database check was not answered (%s)",
                                row.get("hostname", ""), type(exc).__name__)
        finally:
            conn.disconnect()
    except Exception as exc:                          # noqa: BLE001
        out["error"] = f"could not ask: {type(exc).__name__}: {exc}"
    return out


def ports(network: str, hosts: list, intents: dict) -> dict:
    """``{host: {"trunks", "uplinks"}}``: the ports that locate nothing, from committed intent
    (trunks) and the network's neighbours (a port with a managed neighbour is an uplink)."""
    from modules.ai import intent_names
    out = {}
    for host in hosts:
        ifaces = intent_names.interfaces_of(intents.get(host) or {})
        nb = intent_names.neighbours_of(network, host, held=False)
        out[host] = {"trunks": {i["name"] for i in ifaces if i["mode"] == "trunk"},
                     "uplinks": {p for p, peers in (nb.get("ports") or {}).items() if peers}}
    return out


def population() -> list:
    """``[(network, row, dialect)]``: every device whose dialect's pack has a read entry."""
    from modules import endpoints as E
    from modules.device import load_saved_devices
    from modules.nsot.platform import platform_for_device
    from modules.readers.adjacencies import lists

    packs = E.entries()
    out = []
    for name, ref, _hosts in lists():
        for row in load_saved_devices(ref.csv_path):
            dialect = platform_for_device(row)
            if dialect in packs:
                out.append((name, row, dialect))
    return out


def controller_hosts(network: str, now: float = None) -> dict:
    """``{"hosts": [...], "said": "..."}``: the hosts *network*'s SDN controllers learned, from
    the SDN reader's stored topology (`sdn.topology`, S14; no controller is asked here), and
    what could not be read, in words ("" when all was)."""
    from modules.sdn import topology as SDN
    got = SDN.stored(network, now=now)
    if got["state"] == "none":
        return {"hosts": [], "said": ""}
    if got["state"] != "read":
        return {"hosts": [], "said": f"the controllers' hosts could not be read: {got['why']}"}
    unread = [SDN.words(c, now) for c in SDN.said(got["controllers"]) if c["state"] != "read"]
    return {"hosts": SDN.endpoint_hosts(got["controllers"]), "said": "; ".join(unread)}


def _networks() -> list:
    from modules.readers.adjacencies import lists
    return [name for name, _ref, _hosts in lists()]


def read(population_fn=None, read_fn=None, clock=time.time, previous_fn=None,
         leases_fn=None, ports_fn=None, stored_fn=None, interval_fn=None,
         controller_fn=None, networks_fn=None, busy_fn=None) -> dict:
    """``{"lists": {network: {"endpoints", "read_at", "version", "ignored", "devices",
    "leases_said", "controller_said"}}, "devices": n, "not_due": {network: minutes}}``: the
    networks due (their interval passed since their last read) read now; every other
    network's last value kept as it was read, its devices not asked. A network whose devices
    have no pack entry is still read when its SDN controllers learned hosts (S14:
    *controller_fn*, `controller_hosts`; *networks_fn* every network's name)."""
    from modules import endpoints as E
    from modules import lease_sources
    from modules.fanout import Failed, read_each
    from modules.neighbours import committed_intents
    from modules.nsot import listref
    from modules.readers.adjacencies import lists

    everyone = (population_fn or population)()
    start = clock()
    ctl = {}
    devices_of = {it[0] for it in everyone}
    for n in (networks_fn or _networks)():
        got = (controller_fn or controller_hosts)(n, start)
        # A network is read for its controllers' hosts when it has some; what could not be
        # read is said on a network read anyway (one with devices), never a network of its own.
        if got["hosts"] or (got["said"] and n in devices_of):
            ctl[n] = got
    last = {n: (stored_fn or E.stored)(n)
            for n in sorted({it[0] for it in everyone} | set(ctl))}
    minutes = {n: (interval_fn or interval_minutes)(n) for n in last}
    kept = {n: {k: v for k, v in got.items() if k not in ("state", "why")}
            for n, got in last.items()
            if got.get("state") == "read" and not due(got.get("read_at", ""), minutes[n], start)}
    items = [it for it in everyone if it[0] not in kept]
    checks = {} if read_fn else {
        (it[0], it[1].get("hostname")): vlan_check(
            it[0], it[1], it[2], (last[it[0]].get("devices") or {}).get(it[1].get("hostname")),
            start) for it in items}

    # C4715 (C891's shape): a device an operation holds is not asked, so no session opens
    # beside the operation's; its endpoints' last locations are carried (`locate`), and
    # ``held`` names what holds it.
    if busy_fn is None:
        from modules.nsot.device_ops import busy_text as busy_fn
    held = {(it[0], it[1].get("hostname", "")): w for it in items
            for w in [busy_fn(it[0], it[1].get("hostname", ""))] if w}

    def one(it):
        words = held.get((it[0], it[1].get("hostname", "")))
        if words:
            return {"error": "", "not_supported": [], "held": words}
        if read_fn:
            return read_fn(it[1], it[2])
        return read_device(it[1], it[2], vlans=checks[(it[0], it[1].get("hostname"))][0])
    got = read_each(one, items, name=NAME)
    now = clock()
    per = {}
    for (network, row, _dialect), res in zip(items, got):
        if isinstance(res, Failed):
            res = {"error": f"the read raised {res}", "not_supported": []}
        per.setdefault(network, {})[row.get("hostname", "?")] = res
    for network in ctl:
        if network not in kept:
            per.setdefault(network, {})
    repos = {name: ref.repo_dir for name, ref, _h in lists()} if not ports_fn else {}
    out = {}
    for network, reads in per.items():
        if ports_fn:
            skip = ports_fn(network, list(reads))
        else:
            intents, _err = committed_intents(repos.get(network, ""))
            skip = ports(network, list(reads), intents or {})
        prev = (previous_fn or (lambda n: last[n].get("endpoints") or []))(network)
        lease = (leases_fn or lease_sources.leases)(network)
        mine = ctl.get(network) or {"hosts": [], "said": ""}
        located = E.locate(reads, lease["leases"], skip, previous=prev, now=now,
                           controller=mine["hosts"], controller_unread=bool(mine["said"]))
        # Keyed by the network's id (C1944, C1903's rule); `endpoints.stored` reads either key.
        out[listref.network_id(network)] = dict(located, leases_said=lease["said"],
                            controller_said=mine["said"], devices={
            h: {"error": r.get("error", ""), "not_supported": r.get("not_supported", []),
                "read": {k: len(r.get(k) or []) for k in E.READS if k in r},
                # A held device was not asked (C4715): no read time, the hold said.
                "read_at": "" if r.get("held") else _iso(now),
                **({"held": r["held"]} if r.get("held") else {}),
                # When its VLAN database was last looked at or asked about (C3590).
                "vlan_check_at": (_iso(now) if "vlan_check" in r
                                  else checks.get((network, h), (None, ""))[1])}
            for h, r in sorted(reads.items())})
    for network, value in kept.items():
        out[listref.network_id(network)] = value
    return {"lists": out, "devices": len(items),
            "not_due": {listref.network_id(n): minutes[n] for n in kept}}


def _keep_changes() -> bool:
    from modules import endpoint_history
    return endpoint_history.after_endpoints_read()


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what=("where each endpoint is attached: every device's MAC table, ARP and IPv6 neighbours "
          "(its platform pack's read-only commands), joined with the DHCP leases, a trunk's or "
          "uplink's MAC locating nothing; each endpoint's last location kept with when"),
    endpoints=("each device, over SSH: its dialect's pack commands "
               "(modules/nsot/platform_reads.json), read-only",
               "the SDN reader's stored topology: the hosts each controller learned (no "
               "controller is asked here)"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("a look every 5 minutes, the shortest interval a network may choose; each "
                    "network read at its own endpoint_read_interval_minutes (15 by default), "
                    "a host's last location kept between reads"),
    read=read,
    # Each change of who is where kept in the network's endpoint history (C1793).
    after_store=lambda: _keep_changes(),
    # Endpoints are the topology class; no screen draws them yet, so Topology hears the read.
    invalidates=("topology",),
    remedy="a device that cannot be read is named with its reason; fix its access",
    window="the moment each device was read",
))
