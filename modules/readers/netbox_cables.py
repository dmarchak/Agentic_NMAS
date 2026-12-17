"""NetBox's cables for each network on NetBox, as a reader job (C3166's slice 3: "NetBox's
cables: a cables reader").

The network model joins NetBox's cables to intent's links (C1863; `network_model.read_cables`:
GETs of ``dcim/cables``, at most `network_model.CABLE_PAGES` pages). A page that draws the
model (Diagnose…'s card, and Diagnose… for a device Mercury cannot reach) read them on the
request whenever the process's copy was older than the network's inventory refresh interval,
so the page waited on NetBox. This reader reads them for every network whose inventory is on
NetBox, on its interval and at once after Mercury writes to NetBox or its inventory or
settings change (modules/reader_wakes.py); a page builds the model from what it holds
(`network_model.held_cables`, `model_for(..., held=True)`). A network on a local CSV holds no
cables and is not asked.

**A failed network keeps its last good cables** (reader_job rule 3), its error said beside
them; every network failing is the read failing (the job-health row). `read_cables` never
raises: a NetBox that refused or is not configured answers "could not read" with why, which
counts as this network's failure.

**Display only** (CLAUDE.md, the rule that no page load waits on a source, its Display only
clause): the heal pipeline, a diagnosis's run and its press (whose plan is made again and
compared with the card's) read the cables live through `network_model.netbox_cables`.
"""

import json
import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "netbox-cables"
#: The interval `network_model.netbox_cables` kept a read for before this reader: an inventory
#: source's default ``refresh_interval``, 300 s. A cable Mercury writes wakes it at once
#: (reader_wakes: netbox, inventory, settings); a cable a person adds in NetBox's own UI waits
#: at most this long, as it did.
INTERVAL_SECONDS = 300
#: The keepalive for cables that do not move (rule 9): three intervals.
KEEPALIVE_SECONDS = 900


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _lists() -> list:
    from modules.device import get_device_lists
    return [e.get("name") or "" for e in get_device_lists() if e.get("name")]


def _on_netbox(name: str) -> bool:
    from modules.inventory import source_config
    return source_config.load(name).get("source") == source_config.SOURCE_NETBOX


def read(previous=None, clock=None, population=None, cables=None) -> dict:
    """``{"networks": {network id: {"doc": `read_cables`' answer, "at": iso, "error": str}}}``:
    each NetBox network's cables, when, and why the newest read failed (its last good cables
    kept). Raises when every network asked failed, so the failure is the reader's own row.
    *cables* stands in for `network_model.read_cables` (tests)."""
    from modules import network_model as NM
    from modules.nsot import listref

    if previous is None:
        got = reader_job.read_cached(NAME)
        previous = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    before = previous.get("networks") or {}
    networks, failed = {}, []
    for name in (population or _lists)():
        # Keyed by the network's one id (C1903), never its display name.
        if not listref.exists(name):
            log.warning("netbox-cables reader: no network answers to %s now: not read", name)
            continue
        try:
            if not _on_netbox(name):
                continue
            now = (clock or time.time)()
            doc = (cables or NM.read_cables)(name)
            if doc.get("state") != "read":
                raise RuntimeError(doc.get("why") or "NetBox's cables could not be read")
            entry = {"doc": doc, "at": _iso(now), "error": ""}
        except Exception as exc:                  # noqa: BLE001 (kept, said, never raised alone)
            log.warning("netbox-cables reader: %s's cables could not be read: %s", name, exc)
            kept = listref.keyed(before, name) or {}
            entry = {"doc": kept.get("doc"), "at": kept.get("at", ""),
                     "error": str(exc) or type(exc).__name__}
            failed.append(f"{name}: {entry['error']}")
        networks[listref.network_id(name)] = entry
    if networks and len(failed) == len(networks):
        raise RuntimeError("no network's cables could be read: " + "; ".join(failed))
    return {"networks": networks}


def _moved(previous, value) -> bool:
    """Announce when what a page draws moves: a network's cables (their digest), or its error
    (never only a read's time)."""
    def drawn(v):
        # As JSON with sorted keys: the stored previous value was written that way.
        return json.dumps({n: [(x.get("doc") or {}).get("digest"), x.get("error", "")]
                           for n, x in ((v or {}).get("networks") or {}).items()},
                          sort_keys=True, default=str)
    return drawn(previous) != drawn(value)


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="NetBox's cables for each network whose inventory is on NetBox, for the network "
         "model a page draws (Diagnose…'s card and its can't-reach dialog)",
    endpoints=("NetBox: GET /api/dcim/cables/ (paged, at most the model's page bound, the "
               "network's site filter passed), through each network's NetBox integration",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the interval the network model kept a cables read for before this "
                    "reader (an inventory source's default refresh interval, 300 s); Mercury's "
                    "own NetBox writes wake it at once"),
    read=read,
    # NetBox objects Mercury shows, as the netbox-lag and netbox-secrets readers announce.
    invalidates=("netbox",),
    remedy="Read the error above: it names what NetBox answered",
    window="NetBox's cables now",
    announce_if=_moved,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
