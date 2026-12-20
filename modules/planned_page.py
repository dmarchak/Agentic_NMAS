"""What Add device draws of NetBox's Planned devices (C2562; docs/NETBOX_PLANNING.md sections 3.1
to 3.3): the ones not yet in Mercury, each with what is still to be given, and the form's fields
as NetBox holds them for the one chosen. Read from what the netbox-planned reader holds
(`readers/netbox_planned.held`), never from NetBox on the request.

A network on NetBox offers the records its own filters select (site, role, tag); a local one
those at the site of its name, which is where Mercury plans and records its devices. The others
are offered folded, under their own line, so a record planned elsewhere is found and never
taken for this network's.
"""

import logging

from modules.readers import netbox_planned

log = logging.getLogger(__name__)

#: Rows drawn of one group; a search finds the rest.
SHOWN = 25
#: What a row draws of its record.
DRAWN = ("id", "name", "site", "role", "platform_name", "address", "interface")


def _filters(list_name: str) -> dict:
    """The network's NetBox filters, or None for one whose inventory is local."""
    from modules.inventory import source_config

    cfg = source_config.load(list_name)
    if cfg.get("source") != source_config.SOURCE_NETBOX:
        return None
    return cfg.get("filters") or {}


def _in_scope(row: dict, filters, list_name: str) -> bool:
    if filters is None:
        return list_name.lower() in (row["site"].lower(), row["site_slug"].lower())
    return all(not filters.get(k) or filters[k] == v or (k == "tag" and filters[k] in v)
               for k, v in (("site", row["site_slug"]), ("role", row["role_slug"]),
                            ("tag", row["tags"])))


def _mine(list_name: str) -> tuple:
    """``(ids, names)`` this network's manifest holds now: one just onboarded is not offered
    again while the reader's list is older than it."""
    from modules.nsot import listref, manifest

    entries = (manifest.load(listref.resolve(list_name).repo_dir).get("devices") or {}).values()
    return ({e.get("netbox_id") for e in entries if e.get("netbox_id")},
            {(e.get("name") or "").lower() for e in entries})


def _platforms() -> dict:
    """``{slug: why Add device cannot take it}``, "" where it can, for each platform mapped."""
    from routes.onboard import platform_choices

    return {p["platform"]: p["reason"] for p in platform_choices()}


def fields_of(row: dict) -> dict:
    """The form's fields as NetBox holds them for *row*, each only where the form can take it:
    a platform with a driver, a role of a kind Add device offers, an IPv4 address with its
    mask."""
    out = {"hostname": row["name"]}
    if _platforms().get(row["platform"], "no driver") == "":
        out["platform"] = row["platform"]
    if row["kind"] in ("router", "switch", "firewall"):
        out["role"] = row["kind"]
    if row["address"] and row["family"] == 4:
        out.update(mgmt_ip=row["address"], mgmt_mask=row["mask"])
    if row["interface"]:
        out["manager_interface"] = row["interface"]
    if row["mac"]:
        out["mgmt_mac"] = row["mac"]
    return out


def to_give(row: dict, fields: dict) -> list:
    """What NetBox's record leaves to the person, each with why: ``[{"what", "why"}]``."""
    out = []
    if "platform" not in fields:
        out.append({"what": "platform", "why": _platforms().get(row["platform"]) or (
            f"Mercury has no driver for {row['platform_name'] or row['platform']}: Settings › "
            "Installation › Platforms and roles maps it" if row["platform"] else
            "its record names none")})
    if "role" not in fields:
        out.append({"what": "role", "why": (
            f"NetBox's role {row['role']} does not say whether it is a router, a switch or a "
            "firewall" if row["role"] else "its record names none")})
    if "mgmt_ip" not in fields:
        out.append({"what": "management address", "why": (
            f"its address {row['address']} is IPv6, which Add device can't take yet"
            if row["address"] else
            f"it has {row['addresses']} addresses, and none is marked primary"
            if row["addresses"] else "its record has none")})
    return out + [{"what": "domain", "why": "NetBox keeps no domain for a device"}]


def view(list_name: str, q: str = "") -> dict:
    """``{"state", "why", "at", "list", "q", "total", "here", "elsewhere", "held"}``: *here*
    and *elsewhere* each ``{"rows", "total", "more"}``, *held* how many Planned records a
    network of Mercury has already."""
    from modules.nsot import listref

    got = netbox_planned.held()
    out = {"state": got["state"], "why": got["why"], "at": got["at"], "list": list_name,
           "q": (q or "").strip()[:64], "total": 0, "held": 0,
           "here": {"rows": [], "total": 0, "more": 0},
           "elsewhere": {"rows": [], "total": 0, "more": 0}}
    if got["state"] != "ok":
        return out
    if not listref.exists(list_name):
        return dict(out, state="no_network")
    filters, (ids, names) = _filters(list_name), _mine(list_name)
    needle = out["q"].lower()
    groups = {"here": [], "elsewhere": []}
    for row in got["devices"]:
        if row["held_by"] or row["id"] in ids or row["name"].lower() in names:
            out["held"] += 1
            continue
        out["total"] += 1
        if needle and needle not in " ".join(
                (row["name"], row["site"], row["role"], row["platform_name"], row["address"],
                 row["mac"])).lower():
            continue
        groups["here" if _in_scope(row, filters, list_name) else "elsewhere"].append(row)
    for key, rows in groups.items():
        out[key] = {"total": len(rows), "more": max(0, len(rows) - SHOWN),
                    "rows": [dict({k: r[k] for k in DRAWN}, to_give=to_give(r, fields_of(r)))
                             for r in rows[:SHOWN]]}
    return out


def chosen(netbox_id=None, mac: str = "") -> dict:
    """The held record *netbox_id* names, or the one whose management interface has *mac*
    (Discovered's Pick…), with the form's fields for it: ``{"row", "fields", "to_give",
    "at"}``; ``{}`` when the list holds neither, or more than one record with that MAC."""
    got = netbox_planned.held()
    hits = [r for r in got["devices"] if not r["held_by"] and (
        r["id"] == netbox_id if netbox_id is not None else bool(mac) and r["mac"] == mac)]
    if len(hits) != 1:
        return {}
    fields = fields_of(hits[0])
    return {"row": {k: hits[0][k] for k in ("name", "site")}, "fields": fields,
            "to_give": to_give(hits[0], fields), "at": got["at"]}
