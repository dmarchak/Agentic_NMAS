"""modules/readers/controller_drift.py — whether each SDN controller runs Mercury's record
(C2766's drift; board controller-app-deploy, artboards I and J).

Per network, each controller a controller app deploy is recorded for
(`controller_deploy_receipts.record`, state ok) has its host's service configuration read
through the reads engine, the deploy plan's own host reads (`Sources.host_reads`: `systemctl
show --no-pager -p User -p ExecStart <unit>`, `systemctl cat --no-pager <unit>` and the apps
folder's listing), and
judged against the recorded request by `post_check.drift` (each app run at another version,
missing or extra, the unit's User, and a drop-in other than the record's render). The stored
value is what Needs attention's drift row (`attention.controller_deploy_source`) draws from; no
page asks the host.

**When the host is asked.** Each read is a session to the controller's host, kept in the
network's reads records like any other (one read path, one store), as this reader's own run
(`reads.within`), so it is not a run of a person's on History. The reader runs every
`INTERVAL_SECONDS` and asks a host only when something could have changed it
(`_due`): a deploy recorded another request since its last read, the SDN reader's read of the
controller changed (its connection stopped or came back answering, or an app's /health turned
healthy or not: a restart, or a unit edited and restarted, shows there first), its last read
could not tell, or its last read is `FLOOR_SECONDS` old (a unit edited and not restarted
changes nothing a controller answers, so it is found within that floor). Asking every
interval would keep 288 reads a day per controller, each a file History opens on its way to a
person's runs. Otherwise the last read is carried with its own time.

**A read that cannot tell** (the host not answering, its answer cut, the device held by a
deploy) is ``unreadable`` with why, never drawn as matching; since when a controller has
differed from the record is carried while it does (``since``).
"""

import calendar
import hashlib
import json
import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

READER_NAME = "controller-drift"

#: How often the reader looks (artboard I: "the next read, every 5 minutes"); a host is asked
#: only when `_due`.
INTERVAL_SECONDS = 300

#: The longest a controller goes unread: a unit edited and not restarted moves nothing the SDN
#: reader sees, so it is found within this. Four reads a day per controller.
FLOOR_SECONDS = 6 * 3600

#: Whom a host read is held and recorded for: this reader, never a person.
ACTOR = "Mercury (the controller drift read)"


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _epoch(text: str) -> float:
    try:
        return float(calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return 0.0


def _previous() -> dict:
    got = reader_job.read_cached(READER_NAME)
    return ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}


def request_mark(request: dict) -> str:
    """The recorded request a read was judged against, so a deploy since is told apart."""
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode("utf-8")).hexdigest()


def _sdn_mark(network: str, ctl: dict) -> str:
    """What the SDN reader last read of the connection *ctl* answers on, that a restart or a
    unit edited and restarted moves: the connection's state and each recorded app's /health
    state. Its read times are left out, so a steady controller keeps one mark."""
    from modules.readers import sdn_controllers as R
    from modules.sdn import connections

    name, why = connections.choose(network, ctl.get("connection") or "")
    if why:
        return f"no connection: {why}"
    got = reader_job.read_cached_for(R.READER_NAME, network)
    value = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    entry = next((c for c in value.get("controllers") or [] if c.get("name") == name), {})
    apps = (entry.get("apps") or {}).get(ctl["name"]) or {}
    return json.dumps([entry.get("state"), entry.get("failing_since"),
                       sorted((a, bool(h.get("ok")), h.get("state")) for a, h in apps.items())])


def _due(prior: dict, mark: str, sdn: str, now: float) -> str:
    """Why *prior* is read again now, or "" to carry it."""
    if not prior:
        return "not read yet"
    if prior.get("request") != mark:
        return "a deploy recorded another set since its last read"
    if prior.get("sdn") != sdn:
        return "the SDN reader's read of it changed"
    if prior.get("state") == "unreadable":
        return "its last read could not tell"
    if now - _epoch(prior.get("at") or "") >= FLOOR_SECONDS:
        return f"its last read is {FLOOR_SECONDS // 3600} h old"
    return ""


def _controller(network: str, ctl: dict, rec: dict, prior: dict, now: float, src) -> dict:
    from modules.apps import post_check
    from modules.nsot import reads

    request = rec.get("request") or {}
    mark, sdn = request_mark(request), _sdn_mark(network, ctl)
    why = _due(prior, mark, sdn, now)
    if not why:
        return dict(prior)
    unit = ctl.get("unit") or ""
    base = {"at": _iso(now), "request": mark, "sdn": sdn, "unit": unit, "asked": why,
            "deploy": (rec.get("receipt") or {}).get("id") or "",
            "deploy_at": (rec.get("receipt") or {}).get("at") or ""}
    with reads.within("controller drift read", f"{network}:{ctl['name']}:{int(now)}",
                      step="the host's reads", record=f"the {READER_NAME} reader's store"):
        got = src.for_actor(ACTOR).host_reads(network, ctl)
    if got.get("state") != "ok":
        return dict(base, state="unreadable", rows=[], run=got.get("run", ""),
                    error=got.get("error") or "the host's reads did not answer",
                    since=prior.get("since") if prior.get("state") == "drift" else None)
    judged = post_check.drift(request, show_text=got.get("show", ""),
                              cat_text=got.get("cat", ""), unit=unit)
    state = judged["state"]
    since = None
    if state == "drift":
        since = (prior.get("since") if prior.get("state") in ("drift", "unreadable")
                 and prior.get("since") and prior.get("request") == mark else None) or base["at"]
    return dict(base, state=state, rows=judged["rows"], read=judged["read"], error="",
                run=got.get("run", ""), since=since)


def _network(network: str, before: dict, now: float, src) -> dict:
    from modules import controller_deploy_receipts as DR

    got = DR.read(network, limit=10 ** 6)
    if got["state"] == "unreadable":
        return {"controllers": before, "error": f"its controller app deploy receipts cannot "
                                                f"be read ({got['error']})"}
    names = sorted({str(r["controller"]) for r in got["rows"] if r.get("controller")})
    if not names:
        return {"controllers": {}, "error": ""}
    listed = src.controllers(network)
    if listed.get("state") != "ok":
        return {"controllers": before,
                "error": f"its controllers: {listed.get('error') or listed.get('state')}"}
    by_name = {c["name"]: c for c in listed.get("controllers") or []}
    out, why = {}, []
    # SERIAL, AND WHY: a network runs one controller, or a few (a controller is a host per
    # fabric, not per device); a host is asked only when due, at most a few times a day, and
    # each read is one short session, so the reader's run stays well inside its 5 minutes.
    for name in names:
        ctl, rec = by_name.get(name), DR.record(network, name)
        if ctl is None or rec.get("state") != "ok":
            continue                # left NetBox, or no set recorded: nothing to compare
        if ctl.get("problems"):
            why.append(f"{name}: {'; '.join(ctl['problems'])}")
            continue
        try:
            out[name] = _controller(network, ctl, rec, before.get(name) or {}, now, src)
        except Exception as exc:                      # noqa: BLE001 (said, the rest read)
            log.warning("controller drift: %s on %s: %s", name, network, exc)
            why.append(f"{name}: {type(exc).__name__}: {exc}"[:300])
            if before.get(name):
                out[name] = before[name]
    return {"controllers": out, "error": "; ".join(why)}


def read(previous=None, clock=time.time, networks=None) -> dict:
    """``{"read_at", "networks": {network: {"controllers": {name: entry}, "error"}}}``, each
    entry ``{"state": "ok"|"drift"|"unreadable", "rows", "read", "error", "at", "since",
    "request", "sdn", "unit", "asked", "run", "deploy"}``."""
    from modules.apps import deploy_op
    from modules.nsot import listref

    previous = _previous() if previous is None else previous
    now = clock()
    src = deploy_op.sources()
    out = {"read_at": _iso(now), "networks": {}}
    for network in (networks or listref.names)():
        # Keyed by the network's one id (C1903), read back through `listref.keyed`.
        kept = listref.keyed(previous.get("networks") or {}, network) or {}
        out["networks"][listref.network_id(network)] = _network(
            network, kept.get("controllers") or {}, now, src)
    return out


def stored(network: str) -> dict:
    """*network*'s controllers as last read, ``{name: entry}``, and the store's own state:
    ``{"state": "ok"|"absent"|"unreadable", "controllers", "why", "read_at"}``."""
    got = reader_job.read_cached(READER_NAME)
    if got.get("state") != "ok":
        return {"state": got.get("state") or "absent", "controllers": {},
                "why": got.get("why") or "", "read_at": None}
    from modules.nsot import listref

    value = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    try:
        net = listref.keyed(value.get("networks") or {}, network) or {}
    except listref.UnknownList:
        net = {}                    # a network gone since the read: nothing of it is held
    return {"state": "ok", "controllers": net.get("controllers") or {},
            "why": net.get("error") or "", "read_at": value.get("read_at")}


READER = reader_job.register(reader_job.Reader(
    name=READER_NAME,
    what=("whether each SDN controller a controller app deploy is recorded for runs Mercury's "
          "record: its host's service configuration against the recorded set, for Needs "
          "attention's drift row"),
    endpoints=("each recorded controller's host, through the reads engine, when due: "
               "`systemctl show --no-pager -p User -p ExecStart <unit>`, `systemctl cat "
               "--no-pager <unit>` and the "
               "apps folder's listing",
               "each network's controller app deploy receipts and the SDN reader's store"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the board's five minutes (controller-app-deploy, artboard I); a host is "
                    "asked only when a deploy, the SDN reader's read or the 6 h floor makes "
                    "it due"),
    read=read,
    invalidates=("controller_deploy",),
    remedy=("Open the controller on SDN › Apps: its card says what differs from Mercury's "
            "record, or why it could not be read"),
    window="each recorded controller's unit as systemd held it at its last read",
))
