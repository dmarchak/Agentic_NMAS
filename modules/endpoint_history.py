"""The endpoint history (C1793; the operator, 2026-10-26: "where was this MAC last week?" still
answers, after a retirement too): one row per change of who is where, appended and never
rewritten.

**What is a change.** The endpoint layer (`modules/endpoints.py`) holds where each endpoint is
now; its places are a device and an interface, as its version digest counts them. A row is kept
when an endpoint is placed for the first time or again (``placed``), when it is placed somewhere
else (``moved``), and when its device left the network (``left``). Each row names the MAC, the
new place and since when, and, under ``was``, the place before it with when the endpoint was
first and last seen there. A VLAN is kept as read when the endpoint was placed and is no change
by itself: a phone's MAC is in its port's two VLANs, and the one read last would move every read.

**Its writer** is the endpoint reader's after-store step (`after_endpoints_read`): it compares
each network's stored value with the last row kept for each MAC, so a run that stored its value
and ended before recording is caught up by the next, and a second worker records nothing twice.
The value carries what the comparison cannot know: each endpoint's ``since`` and ``before``,
and the places ``dropped`` with their device (`endpoints.locate`).

**Where it is kept:** the records store `endpoint_history`, one file per network
(``endpoint_history.jsonl`` in its folder), or the records database once moved.

**Retention** is per network (`endpoint_history_retention_days`, 90 by default). A change older
than it is MOVED to the data lake (the network's S3/MinIO archive) at
``endpoint-history/<network>/<first>_<last>_<count>.jsonl`` and an ``archived`` row naming each
key is appended; readers leave those out. An endpoint's newest row stays however old while it is
placed, since it says where the endpoint is now. With no archive nothing moves, and `expire`
says so. As the alert history's, the moved rows stay in the append-only file, hidden.
"""

import hashlib
import json
import logging
import os
import threading
import time

log = logging.getLogger(__name__)

#: The row's own shape.
SCHEMA = 1
#: The records store (`records_db.STORES`) and its file.
STORE = "endpoint_history"
FILE_NAME = "endpoint_history.jsonl"
#: A change's events, as the row keeps them.
PLACED, MOVED, LEFT = "placed", "moved", "left"
#: The setting, and its schema default: as the alert history and Loki's logs.
RETENTION_SETTING, RETENTION_DAYS = "endpoint_history_retention_days", 90
#: The data lake's prefix for moved rows.
ARCHIVE_PREFIX = "endpoint-history"
#: How often the after-store step asks whether rows are due to move: once a day per process is
#: enough for a retention counted in days.
EXPIRE_EVERY_SECONDS = 86400


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _path(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), FILE_NAME)


def _folder(network: str) -> str:
    """The network as the records database names it: its list folder."""
    return os.path.basename(os.path.dirname(_path(network)))


def read(network: str) -> dict:
    """*network*'s rows, oldest first: ``{"state": "ok"|"absent"|"unreadable", "rows",
    "error"}``; the file's rows are kept in the process (`records_migrate.store_rows_kept`)."""
    from modules import records_migrate

    got = records_migrate.store_rows_kept(STORE, _path(network), skip_unparsable=True,
                                          network=_folder(network))
    if got["state"] == "unreadable":
        log.error("endpoint_history: %s's store is unreadable (%s)", network, got["error"])
    return got


def changes(rows: list) -> list:
    """The change rows still served here: every one not moved to the data lake."""
    gone = {k for r in rows if r.get("kind") == "archived" for k in r.get("keys") or []}
    return [r for r in rows if r.get("kind") == "change" and r.get("key") not in gone]


def _place(e: dict) -> tuple:
    return (e.get("device") or "", e.get("interface") or "")


def _latest(rows: list) -> dict:
    """``{mac: its newest change}``, every row counted, the moved ones too: what was kept last
    decides what is a change now."""
    return {r["mac"]: r for r in rows if r.get("kind") == "change" and r.get("mac")}


def _row(mac: str, event: str, at: str, place: dict, was: dict, now: float) -> dict:
    key = hashlib.sha256(json.dumps(
        [mac, event, at, *_place(place), *_place(was)]).encode()).hexdigest()[:24]
    row = {"schema": SCHEMA, "kind": "change", "key": key, "mac": mac, "event": event, "at": at,
           "recorded_at": _iso(now), "addresses": list(place.get("addresses") or []),
           "hostname": place.get("hostname") or "", "was": was}
    for k in ("device", "interface", "vlan", "port_name"):
        row[k] = "" if event == LEFT else place.get(k) or ""
    return row


def _was(last: dict, said: dict) -> dict:
    """The place before a change: as the value carried it (*said*) when that is the place last
    kept, else as the last row kept it, with no last sighting known."""
    if said and _place(said) == _place(last):
        return {k: said.get(k) or "" for k in
                ("device", "interface", "vlan", "port_name", "since", "last_seen")}
    return {"device": last["device"], "interface": last["interface"],
            "vlan": last.get("vlan", ""), "port_name": last.get("port_name", ""),
            "since": last.get("at", ""), "last_seen": ""}


def diff(value: dict, last: dict, now: float) -> list:
    """The changes between *value* (a network's stored endpoints) and *last* (`_latest`)."""
    out, placed = [], set()
    for e in value.get("endpoints") or []:
        mac = e.get("mac") or ""
        if not mac or not e.get("device"):
            continue
        placed.add(mac)
        prior = last.get(mac) or {}
        there = bool(prior.get("device"))
        if there and _place(prior) == _place(e):
            continue
        at = e.get("since") or e.get("last_seen") or value.get("read_at") or _iso(now)
        out.append(_row(mac, MOVED if there else PLACED, at, e,
                        _was(prior, e.get("before") or {}) if there else {}, now))
    dropped = {d.get("mac"): d for d in value.get("dropped") or []}
    for mac, prior in last.items():
        if mac in placed or not prior.get("device"):
            continue
        out.append(_row(mac, LEFT, value.get("read_at") or _iso(now),
                        dropped.get(mac) or prior, _was(prior, dropped.get(mac) or {}), now))
    return out


def record(network: str, value: dict, now: float = None) -> dict:
    """Keep every change *value* shows: ``{"ok", "added", "error"}``. The read and the appends
    are under the store's cross-process lock, so two workers never both add one change. An
    unreadable store adds nothing."""
    from modules import records_migrate
    from modules.filestore import PathLock

    now = time.time() if now is None else now
    path, added = _path(network), 0
    try:
        with PathLock(lambda: path):
            got = read(network)
            if got["state"] == "unreadable":
                return {"ok": False, "added": 0,
                        "error": f"the endpoint history cannot be read ({got['error']})"}
            for row in diff(value, _latest(got["rows"]), now):
                records_migrate.store_append(STORE, path, row, network=_folder(network))
                added += 1
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        log.error("endpoint_history: COULD NOT KEEP %s's changes (%s)", network, exc)
        return {"ok": False, "added": added, "error": f"{type(exc).__name__}: {exc}"}
    return {"ok": True, "added": added, "error": ""}


def stays(rows: list, mac: str) -> list:
    """Where *mac* has been, newest first: ``[{"device", "interface", "vlan", "port_name",
    "since", "last_seen", "now"}]``. *last_seen* is "" for the place it holds now (the endpoint
    layer says that one) and where no sighting was kept; *now* marks the place it holds."""
    out = []
    for r in changes(rows):
        if r.get("mac") != mac:
            continue
        was = r.get("was") or {}
        if was.get("device"):
            if not (out and _place(out[-1]) == _place(was)):
                out.append(dict(was))                # its own row moved to the data lake
            out[-1].update(last_seen=was.get("last_seen") or "", now=False)
        if r.get("device"):
            out.append({k: r.get(k) or "" for k in ("device", "interface", "vlan", "port_name")}
                       | {"since": r.get("at") or "", "last_seen": "", "now": True})
    return out[::-1]


def earlier(rows: list, typed: str) -> list:
    """Where the endpoints *typed* wholly names (a hostname, an address or a MAC, as held at any
    change still kept) were before, newest first: each stay no longer held, with its ``mac`` and
    the ``names`` it was last known by."""
    from modules import endpoints as E

    names = {}
    for r in E.find(changes(rows), E.address_of(typed)):
        names[r["mac"]] = [n for n in (r.get("hostname"), *(r.get("addresses") or []), r["mac"])
                           if n]
    out = [dict(s, mac=mac, names=said) for mac, said in names.items()
           for s in stays(rows, mac) if not s["now"]]
    return sorted(out, key=lambda s: (s["last_seen"] or s["since"], s["mac"]), reverse=True)


# ----------------------------------------------------------------------------- the reader

_SEEN: dict = {}
_LAST_EXPIRE = {"at": None}
_MEMO_LOCK = threading.Lock()


def _networks() -> list:
    from modules.readers.adjacencies import lists
    return [name for name, _ref, _hosts in lists()]


def after_endpoints_read(clock=time.time) -> bool:
    """The endpoint reader's after-store step: each network's changes kept, then, once a day,
    the rows past retention moved. A network whose read is the one this process last recorded
    is not compared again. True when a row was added. Never raises."""
    from modules import endpoints as E

    added, names = 0, _networks()
    for network in names:
        value = E.stored(network)
        if value["state"] != "read":
            continue
        mark = (value.get("version"), value.get("read_at"))
        with _MEMO_LOCK:
            if _SEEN.get(network) == mark:
                continue
        got = record(network, value, now=clock())
        added += got["added"]
        if got["ok"]:
            with _MEMO_LOCK:
                _SEEN[network] = mark
    now = clock()
    if _LAST_EXPIRE["at"] is None or now - _LAST_EXPIRE["at"] >= EXPIRE_EVERY_SECONDS:
        _LAST_EXPIRE["at"] = now
        for network in names:
            try:
                got = expire(network, now=now)
                if got["moved"] or got["why"]:
                    log.info("endpoint_history: %s: %d moved to the data lake, %d kept%s",
                             network, got["moved"], got["kept"],
                             f" ({got['why']})" if got["why"] else "")
            except Exception as exc:                  # noqa: BLE001 (said, the next one tried)
                log.error("endpoint_history: %s's retention move failed (%s)", network, exc)
    return added > 0


# ----------------------------------------------------------------------------- retention

def retention_days(network: str) -> int:
    """*network*'s `endpoint_history_retention_days`."""
    from modules import list_settings
    return max(1, int(list_settings.value(network, RETENTION_SETTING, RETENTION_DAYS)
                      or RETENTION_DAYS))


def expire(network: str, now: float = None, archive=None) -> dict:
    """Move *network*'s changes older than its retention to the data lake: ``{"moved", "kept",
    "why", "object"}``, *kept* the rows due that stay. *archive* is ``put(key, bytes)`` (tests),
    by default the network's S3/MinIO archive (`s3_archive.mover`)."""
    from modules import records_migrate
    from modules.filestore import PathLock
    from modules.history_sources import epoch
    from modules.integrations.s3_archive import mover

    now = time.time() if now is None else now
    days = retention_days(network)
    out = {"moved": 0, "kept": 0, "why": "", "object": ""}
    got = read(network)
    if got["state"] == "unreadable":
        return dict(out, why=f"the endpoint history cannot be read ({got['error']})")
    newest = _latest(got["rows"])
    due = [r for r in changes(got["rows"]) if now - epoch(r.get("at")) > days * 86400
           and not (r.get("device") and newest[r["mac"]]["key"] == r["key"])]
    if not due:
        return out
    put, why = (archive, "") if archive is not None else mover(
        network, "endpoint changes past retention", {"rows": "endpoint-history"})
    if put is None:
        return dict(out, kept=len(due), why=why)
    first, last = due[0]["at"], due[-1]["at"]
    key = (f"{ARCHIVE_PREFIX}/{network}/{first.replace(':', '')}_{last.replace(':', '')}"
           f"_{len(due)}.jsonl")
    try:
        put(key, "".join(json.dumps(r, sort_keys=True) + "\n" for r in due).encode("utf-8"))
    except Exception as exc:                          # noqa: BLE001 (kept, named)
        return dict(out, kept=len(due),
                    why=f"the archive refused {key}: {type(exc).__name__}: {exc}")
    path = _path(network)
    with PathLock(lambda: path):
        records_migrate.store_append(STORE, path, {
            "schema": SCHEMA, "kind": "archived", "keys": [r["key"] for r in due],
            "archive_key": key, "at": _iso(now), "days": days, "count": len(due),
            "first": first, "last": last}, network=_folder(network))
    return dict(out, moved=len(due), object=key)
