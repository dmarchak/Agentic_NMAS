"""The hosts each network shows against the hosts NetBox holds, read ahead of the page (C2973;
board "Hosts found", its card). A reader job, so the card draws the comparison at once and
never waits on NetBox or a controller.

**What it reads**, for each network whose devices are NetBox's: NetBox's
records as an NSOT export reads them (`export.collect`, read only, 100 devices a request), and the
endpoint reader's own stored answer (`endpoints.stored`): no device and no controller is asked
here. `hosts_found.compare` judges them, and this keeps its groups.

**It proposes and writes nothing**: Add hosts to NetBox… reads both sides again for its preview,
and once more at the confirm (`modules/nsot/hosts_op.py`).
"""

import logging

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "hosts-found"
#: An import, a hosts write, or a change of inventory wakes it at once (`reader_wakes`); the
#: schedule catches an edit in NetBox's own screens and a host the endpoint reader found since.
INTERVAL_SECONDS = 300
#: Rows kept a group: a network's every known host is counted, and these are drawn.
KEPT = 200
#: What a kept row holds: the card's columns.
FIELDS = ("mac", "name", "addresses", "link_local", "at", "netbox_at", "since", "last_seen", "why",
          "kind", "held", "vendor")


def home(network: str) -> str:
    """The page *network*'s card is on, the board's two: ``"sdn"`` (SDN › Apps) where a
    controller is connected, ``"netbox"`` (Source of truth › NetBox) where none is, and ``""``
    where nothing is compared, its devices not being NetBox's. One whose settings cannot be
    read has none, and is logged."""
    from modules.inventory import source_config
    from modules.sdn import connections

    try:
        if source_config.load(network).get("source") != source_config.SOURCE_NETBOX:
            return ""
        return "netbox" if connections.connections(network)["state"] == "none" else "sdn"
    except Exception as exc:                          # noqa: BLE001 (one network's, said)
        log.warning("hosts-found: %s's source could not be read: %s", network, exc)
        return ""


def population() -> list:
    """The networks compared: each whose devices are NetBox's."""
    from modules.readers.adjacencies import lists

    return [name for name, _ref, _hosts in lists() if home(name)]


def _of(network: str, read_fn) -> dict:
    """One network's value: ``{"error"}`` or ``{"counts", "groups", "endpoints_at"}``."""
    got = read_fn(network)
    if not got["ok"]:
        return {"error": got["error"]}
    return {"error": "", "endpoints_at": got["endpoints_at"],
            "counts": {g: len(rows) for g, rows in got["found"].items()},
            "groups": {g: [{k: r[k] for k in FIELDS if r.get(k) not in (None, "", [])}
                           for r in rows[:KEPT]] for g, rows in got["found"].items()}}


def read(networks=None, read_fn=None) -> dict:
    """``{"networks": {network id: `_of`}}``. Raises when every network's read failed, so the
    last good value stays (reader_job rule 3). Each argument stands in for its store in a
    test."""
    from modules.nsot import hosts_op, listref

    names = (networks or population)()
    out = {listref.network_id(n): _of(n, read_fn or hosts_op.read) for n in names}
    failed = [v["error"] for v in out.values() if v["error"]]
    if out and len(failed) == len(out):
        raise RuntimeError("; ".join(sorted(set(failed)))[:300])
    return {"networks": out}


def stored(network: str, cached=None) -> dict:
    """*network*'s newest stored comparison: ``{"state": "read" | "unread" | "unreadable",
    "why", "read_at", "counts", "groups", "endpoints_at"}``; *why* on a read value says why the
    newest try failed. Read from the store, never NetBox."""
    from modules.nsot import listref

    got = reader_job.read_cached(NAME) if cached is None else cached
    doc = got.get("doc") or {}
    good, attempt = doc.get("last_good") or {}, doc.get("last_attempt") or {}
    failed = (attempt.get("error") or "no reason given") if attempt.get("ok") is False else ""
    none = {"counts": {}, "groups": {}, "endpoints_at": "", "read_at": ""}
    try:
        value = listref.keyed((good.get("value") or {}).get("networks") or {}, network)
    except listref.UnknownList:
        value = None
    if value is None:
        why = got.get("why") if got.get("state") == "unreadable" else failed
        return dict(none, state="unreadable" if why else "unread",
                    why=why or f"the hosts of {network} have not been compared with NetBox yet")
    if value.get("error"):
        return dict(none, state="unreadable", why=value["error"],
                    read_at=good.get("value_at", ""))
    return {"state": "read", "why": failed, "read_at": good.get("value_at", ""),
            "counts": value["counts"], "groups": value["groups"],
            "endpoints_at": value["endpoints_at"]}


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what=("the end hosts each network shows, compared with the end hosts NetBox holds: new, "
          "moved, in conflict, not placed, not seen lately, known and left out"),
    endpoints=("NetBox: the reads of an NSOT export (GET /api/dcim/devices/, /api/dcim/interfaces/, "
               "/api/dcim/cables/, /api/ipam/ip-addresses/, /api/ipam/prefixes/, "
               "/api/ipam/vlans/, /api/ipam/services/), each network's, 100 devices a request",
               "this host: the endpoint reader's stored answer"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("a NetBox write made through Mercury wakes it at once; the schedule catches an "
                    "edit in NetBox's own screens, and a host found since, within five minutes"),
    read=read,
    invalidates=("sdn",),
    remedy="Read the error above: it names what NetBox or the endpoint layer answered",
    window="NetBox's records and the endpoint layer's answer at the read",
    dependency=reader_job.NETBOX,
))
