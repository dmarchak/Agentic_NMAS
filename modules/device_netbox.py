"""A device's NetBox record, for the device page's NetBox tab (NSOT_GUI_BRIEF
3.3; step 4): what NetBox holds about it, and NMAS's own PROVENANCE for that
record. Read-only: writes stay on today's NetBox tab, behind its preview and
one-time token.

**Who owns the record is the question a person needs answered before
touching it**, and NetBox cannot answer it: the `nmas-managed` tag says NMAS
created an object (`_nb_post` alone adds it) and the created-object record
says the same from NMAS's side; removal needs BOTH. An adopted device's
objects existed before NMAS managed it and are never deletable by NMAS. A
record that is neither is a person's. A tag without the record (or the
reverse) is a disagreement, drawn as one, never resolved by picking a side.

**What NetBox says that NMAS knows differently is said**: the platform NetBox
holds against the inventory's, named rather than shown as if either were simply true; the
import corrects only its own old `ios` guess (C1506, `netbox_client._platform_mercury_wrote_wrong`;
C4705: the note said every device's was `ios` long after that was fixed).
"""

import logging

log = logging.getLogger(__name__)

ENDPOINT = "dcim/devices"
MANAGED_TAG = "nmas-managed"


def _name(obj):
    if isinstance(obj, dict):
        return obj.get("name") or obj.get("display") or obj.get("label") or ""
    return obj or ""


def provenance(list_name: str, obj_id: int, tags) -> dict:
    """``{state, words, kind, error}`` from the tag and NMAS's two records."""
    from modules import netbox_guard as g
    tagged = MANAGED_TAG in {(_t.get("slug") if isinstance(_t, dict) else _t) for _t in tags or []}
    held, err = g.recorded_objects(list_name)
    recorded = any(ep == ENDPOINT and oid == obj_id for ep, oid, _n in held)
    adopted, aerr = g.get_adopted(list_name)
    is_adopted = any(ep == ENDPOINT and oid == obj_id for ep, oid, _n, _d in adopted)
    error = "; ".join(e for e in (err, aerr) if e)
    if error:
        return {"state": "unknown", "kind": "muted", "error": error,
                "words": f"Who owns this record cannot be said: {error}."}
    if tagged and recorded:
        return {"state": "created", "kind": "info", "error": "",
                "words": "Mercury created this record (tagged nmas-managed and in its record), "
                         "so the NetBox page's Remove from NetBox… can delete it."}
    if is_adopted:
        return {"state": "adopted", "kind": "muted", "error": "",
                "words": "Adopted: the record existed before Mercury managed the device. "
                         "Mercury updates the fields it imports and never deletes it."}
    if tagged != recorded:
        which = "tagged nmas-managed but missing from Mercury's record" if tagged else \
            "in Mercury's record but not tagged nmas-managed"
        return {"state": "disagrees", "kind": "warn", "error": "",
                "words": f"The record is {which}, so Remove cannot act on it "
                         "(it needs both); nmas-netbox-untagged names every such object."}
    return {"state": "person", "kind": "muted", "error": "",
            "words": "A person's record: Mercury did not create it. Mercury updates the fields "
                     "it imports and never deletes it."}


def modifications(list_name: str, obj_id: int) -> dict:
    """``{count, last, error}``: NMAS's recorded writes to this record."""
    from modules import netbox_guard as g
    from modules.config import list_slug
    data, reason = g.read_modified()
    if reason:
        return {"count": 0, "last": None, "error": reason}
    rows = [m for m in (data.get(list_slug(list_name)) or {}).get(ENDPOINT) or []
            if m.get("id") == obj_id]
    return {"count": len(rows), "last": rows[-1] if rows else None, "error": ""}


def record_by_name(session, base: str, host: str, context: bool = False) -> tuple:
    """NetBox's device record named exactly *host*: ``("ok", record)``, ``("absent", None)``,
    ``("several", words)`` naming each id, or ``("unreadable", words)``. The one lookup of a
    device's record by its name: the NetBox tab's, Set status's (`netbox_ops.status_facts`) and
    Set management's, which asks for the rendered config context too (*context*)."""
    params = {"name": host, **({"include": "config_context"} if context else {})}
    try:
        r = session.get(f"{base}/api/{ENDPOINT}/", params=params, timeout=15)
        r.raise_for_status()
        hits = [d for d in r.json().get("results") or [] if d.get("name") == host]
    except Exception as exc:                          # noqa: BLE001 (said by the caller)
        return "unreadable", f"NetBox could not be asked for {host}: {exc}"
    if not hits:
        return "absent", None
    if len(hits) > 1:
        return "several", several_words(host, hits)
    return "ok", hits[0]


def several_words(host: str, hits) -> str:
    """Why no record of *host* is drawn when NetBox holds more than one by its name."""
    return (f"NetBox holds {len(hits)} devices named {host} "
            f"(ids {', '.join(str(d.get('id')) for d in hits)})")


def summary(d: dict) -> dict:
    """What the NetBox tab draws of NetBox's device record *d*, and the platform's slug it
    judges against the inventory's: the netbox-lag reader stores this per device (C3166), so
    the tab reads NetBox on no request."""
    dt, ip4 = d.get("device_type"), d.get("primary_ip4")
    return {
        "id": d.get("id"), "status": _name(d.get("status")),
        "role": _name(d.get("role") or d.get("device_role")),
        "platform": _name(d.get("platform")), "site": _name(d.get("site")),
        "model": _name(dt.get("model") if isinstance(dt, dict) else ""),
        "primary_ip4": ip4.get("address", "") if isinstance(ip4, dict) else "",
        "last_updated": (d.get("last_updated") or "")[:19] + "Z" if d.get("last_updated") else "",
        "created": (d.get("created") or "")[:19] + "Z" if d.get("created") else "",
        "tags": [_name(t) for t in d.get("tags") or []],
        "tag_slugs": [(t.get("slug") if isinstance(t, dict) else t) for t in d.get("tags") or []],
        "platform_slug": ((d.get("platform") or {}).get("slug") or "")
        if isinstance(d.get("platform"), dict) else "",
    }


def held_view(ref, dev: dict) -> dict:
    """The NetBox tab's view, from the netbox-lag reader's stored read of NetBox (C3166: the
    tab asked NetBox three times on each load) plus NMAS's own records, read now. Never raises;
    NetBox unreadable is said, never drawn as "not in NetBox"; before the reader's first read
    ``reading`` says why, never "not in NetBox" either. ``held``: the read's time and why the
    newest read failed (its last good value kept)."""
    from modules.netbox_client import _nb_ready
    from modules.readers import netbox_lag

    host = dev.get("hostname", "")
    view = {"configured": True, "errors": [], "record": None, "absent": False,
            "counts": {}, "provenance": None, "mods": None, "platform_note": "", "ui_url": "",
            "reading": "", "held": None}
    ok, _err, _session, base = _nb_ready()          # the settings alone: no request
    if not ok:
        view["configured"] = False
        return view
    got = netbox_lag.stored_record(ref.name, host)
    if got["state"] == "unread":
        view["reading"] = got["why"]
        return view
    view["held"] = {"at": got["value_at"], "error": got["error"]}
    if got["state"] == "absent":
        view["absent"] = True
        return view
    if got["state"] == "several":
        view["errors"].append(f"{got['why']}, so none is drawn")
        return view
    rec = dict(got["record"])
    slug, tags = rec.pop("platform_slug", ""), rec.pop("tag_slugs", [])
    view["record"] = rec
    view["counts"] = dict(got["counts"])
    view["ui_url"] = f"{base}/{ENDPOINT}/{rec.get('id')}/"
    view["provenance"] = provenance(ref.name, rec.get("id"), tags)
    view["mods"] = modifications(ref.name, rec.get("id"))
    from modules.nsot.platform import dialect_for_netbox_slug, platform_for_device
    mine = platform_for_device(dev)
    theirs = dialect_for_netbox_slug(slug)
    if slug and theirs != mine:
        view["platform_note"] = (
            f"NetBox holds the platform {rec['platform']} ({slug}), "
            + (f"which is {theirs}" if theirs else "which names no platform this tool knows")
            + f"; the inventory says {mine}, and the inventory's is the one the tool uses. "
              "Import into NetBox sets the platform only on a record Mercury created that still "
              "holds its old guess, ios; on any other record the platform is its owner's.")
    return view
