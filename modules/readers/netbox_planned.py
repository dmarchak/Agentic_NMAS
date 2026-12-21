"""NetBox's Planned devices, as a reader job (C2562; docs/NETBOX_PLANNING.md section 3.1: "a
reader job keeps the list", never a NetBox call per page view).

Add device offers the devices NetBox holds as Planned, so a person chooses one and nothing
NetBox records is typed again (docs/MERCURY_CHARTER.md, "What Mercury knows is chosen, never
typed"). This reader keeps them: each record's name, site, role and its kind, platform and tags,
and its management address with the interface and MAC it is on. Which address is the management
one is decided by the one rule the out-of-band onboarding decides it by
(`oob_onboard.address_among`).

One read of the Planned records, one of the role kinds (`role_kind.read`), then one of the
addresses per `CHUNK` records and one of the interfaces they are on, and one of the console
ports per `CHUNK` records and one of their cables, each record's console path (C3166: Add
device's review offers a console kick-start from it): never one per device. With
no Planned record the first read is the only one. It asks on its interval and at once after
Mercury writes to NetBox, or an onboarding is created or abandoned (modules/reader_wakes.py).

**Display only.** The review reads NetBox's record of the name live
(`device_environment.read`), so a value gone stale here is refused there, never onboarded.
"""

import json
import logging

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "netbox-planned"
#: As the other NetBox readers (modules/readers/netbox_cables.py). A record a person plans in
#: NetBox's own pages waits at most this long to be offered.
INTERVAL_SECONDS = 300
KEEPALIVE_SECONDS = 900
#: Records asked about in one request: each adds about 17 characters to its address, so a
#: chunk stays well under the 4,096 a web server accepts by default.
CHUNK = 100


def _chunks(items: list):
    for i in range(0, len(items), CHUNK):
        yield items[i:i + CHUNK]


def _value(obj, *keys) -> str:
    """The first of *keys* a nested NetBox object holds, as text."""
    if not isinstance(obj, dict):
        return ""
    return next((str(obj[k]) for k in keys if obj.get(k)), "")


def _lists() -> list:
    from modules.device import get_device_lists
    return [e.get("name") or "" for e in get_device_lists() if e.get("name")]


def held_by(population=None) -> dict:
    """``{NetBox id: network}``: the devices a Mercury network holds already, onboarded or
    being onboarded, by the record its manifest names. Onboarding never writes a record's
    status, so one that is in Mercury is still Planned in NetBox."""
    from modules.nsot import listref, manifest

    out = {}
    for name in (population or _lists)():
        if not listref.exists(name):
            continue
        try:
            entries = manifest.load(listref.resolve(name).repo_dir).get("devices") or {}
        except Exception as exc:                  # noqa: BLE001 (that network's alone, said)
            log.warning("netbox-planned reader: %s's devices could not be read: %s", name, exc)
            continue
        for entry in entries.values():
            if entry.get("netbox_id"):
                out[int(entry["netbox_id"])] = name
    return out


def _addresses(session, base: str, devices: list) -> dict:
    """``{device id: [its address rows]}``, read in chunks."""
    from modules.netbox_client import _nb_get

    out = {}
    for part in _chunks([d["id"] for d in devices]):
        for row in _nb_get(session, base, "ipam/ip-addresses/", device_id=part, limit=500):
            owner = ((row.get("assigned_object") or {}).get("device") or {}).get("id")
            out.setdefault(owner, []).append(row)
    return out


def _macs(session, base: str, interface_ids: list) -> dict:
    """``{interface id: its MAC}``, read in chunks; an interface with none is left out."""
    from modules.netbox_client import _nb_get

    out = {}
    for part in _chunks(sorted(interface_ids)):
        for row in _nb_get(session, base, "dcim/interfaces/", id=part, limit=500):
            if row.get("mac_address"):
                out[row.get("id")] = str(row["mac_address"]).lower()
    return out


def _consoles(session, base: str, devices: list) -> dict:
    """``{device id: its console path}`` (`console_path.read_console_paths`, in chunks), so Add
    device's review offers a console kick-start from what this holds (C3166). A read that
    failed is each device's answer, unreadable with why: the Planned list itself still
    stands, since a token may read devices and not console ports."""
    from modules.nsot import console_path

    ids = [d["id"] for d in devices]
    got, err = console_path.read_console_paths(ids, session=session, base=base, chunk=CHUNK)
    if err:
        log.warning("netbox-planned reader: the console paths could not be read: %s", err)
        return {i: {"ok": False, "state": "unreadable", "device_id": i, "paths": [],
                    "gaps": [], "why": "", "error": err} for i in ids}
    return got


def read(ready=None, population=None) -> dict:
    """``{"configured": bool, "devices": [record]}``, by name. *ready* stands in for
    `netbox_client._nb_ready`, *population* for the networks' names (tests). Raises when NetBox
    cannot be read, so the failure is the reader's own row and the last good list stays."""
    from modules.inventory import role_kind
    from modules.netbox_client import _nb_get, _nb_ready
    from modules.nsot.oob_onboard import address_among

    ok, _why, session, base = (ready or _nb_ready)()
    if not ok:
        return {"configured": False, "devices": []}
    raw = [d for d in _nb_get(session, base, "dcim/devices/", status="planned", limit=500)
           if d.get("name") and d.get("id")]
    if not raw:
        return {"configured": True, "devices": []}
    kinds = role_kind.read(session, base)["kinds"]
    rows = _addresses(session, base, raw)
    chosen = {d["id"]: address_among(d, rows.get(d["id"]) or []) for d in raw}
    macs = _macs(session, base, [a["on_id"] for a in chosen.values() if a["on_id"]])
    consoles = _consoles(session, base, raw)
    held = held_by(population)
    out = []
    for d in raw:
        role = d.get("role") or d.get("device_role") or {}
        a = chosen[d["id"]]
        out.append({
            "id": d["id"], "name": d["name"],
            "site": _value(d.get("site"), "name", "display"),
            "site_slug": _value(d.get("site"), "slug"),
            "role": _value(role, "name", "display"), "role_slug": _value(role, "slug"),
            "kind": kinds.get(_value(role, "slug"), ""),
            "platform": _value(d.get("platform"), "slug"),
            "platform_name": _value(d.get("platform"), "name", "display"),
            "tags": sorted(_value(t, "slug") for t in d.get("tags") or []),
            "address": a["address"], "mask": a["mask"], "family": a["family"],
            "addresses": a["count"], "interface": a["on"], "mac": macs.get(a["on_id"], ""),
            "held_by": held.get(d["id"], ""), "console": consoles[d["id"]]})
    return {"configured": True, "devices": sorted(out, key=lambda r: (r["name"], r["id"]))}


def _moved(previous, value) -> bool:
    """Announce when a record a page draws moves, never for a read's time alone."""
    def drawn(v):
        return json.dumps(v or {}, sort_keys=True, default=str)
    return drawn(previous) != drawn(value)


def held() -> dict:
    """The list as last read: ``{"state": "ok" | "never" | "unreadable" | "not_configured",
    "devices", "at", "why"}``, *why* the newest read's failure, the last good list beside it."""
    got = reader_job.read_cached(NAME)
    out = {"state": "never", "devices": [], "at": "", "why": ""}
    if got.get("state") == "unreadable":
        return dict(out, state="unreadable", why=got.get("why") or "its store cannot be read")
    doc = got.get("doc") or {}
    last, attempt = doc.get("last_good") or {}, doc.get("last_attempt") or {}
    if not attempt.get("ok", True):
        out["why"] = attempt.get("error") or "the last read failed"
    if not last:
        return out
    value = last.get("value") or {}
    if not value.get("configured"):
        return dict(out, state="not_configured")
    return dict(out, state="ok", devices=value.get("devices") or [],
                at=last.get("value_at", ""))


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="the devices NetBox holds as Planned, for Add device to offer",
    endpoints=("NetBox: GET /api/dcim/devices/?status=planned, the role kinds, and the "
               "addresses, interfaces, console ports and their cables of those devices, "
               "through the NetBox integration",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("as NetBox's cables: an inventory source's default refresh interval, "
                    "300 s; Mercury's own NetBox writes and onboardings wake it at once"),
    read=read,
    invalidates=("netbox",),
    remedy="Read the error above: it names what NetBox answered",
    window="NetBox's Planned devices now",
    announce_if=_moved,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
