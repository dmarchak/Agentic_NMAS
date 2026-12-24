"""The top bar's one search (C4462; board top-search; the UX proposal: "one search (devices,
pages and commands, opened with /)"): what a person typed, answered from what is already held,
in four groups.

- **Devices**: the network's devices as its inventory holds them (`reads_page.inventory`, no
  I/O), a name starting with the text first, then one containing it.
- **Endpoints** (C1783, the operator's ruling of 2026-10-26): the hosts the endpoint reader last
  held for the network (`endpoints.stored`), by hostname, by IPv4 or IPv6 address, or by MAC in
  any common format, whole or in part; each says its device, interface, VLAN and when it was
  last seen there (`endpoints.seen`), and opens that interface.
- **Where it was before** (C1793): an endpoint named by its whole address or MAC, held now or
  not, or by the hostname of one held now, also answers with the places it held earlier and when,
  from the endpoint history, opening their device's moves there.
- **Commands**: Mercury's actions by their words and the words they are known by, each opening
  where it is done, never doing it (Save all configs… opens Save's plan, which still asks for
  its confirmation); and any text starting "show " offered to Run commands, filled in.
- **Pages**: the sidebar's destinations and the pages they hold (`modules/nav.py`), by label.
- **Settings** (C3589): the settings whose label, description, group or key holds every word
  typed (`settings_index.find`, which reads declarations only), each opening the card it is set
  on; a setting no screen sets is not offered (it has nowhere to open).
- **Incidents** (C3589): the network's incidents as the Incidents list last held them
  (`incidents_list.held_shared`, as Home's tile reads them), by title, device or id, the open
  ones first, each opening its own page.

Nothing here asks a device or a service. A group has at most its `LIMITS`; none matching is
said, and Enter then opens a device of the name typed, as the device box always did.
"""

import ipaddress
import re

from modules import nav

#: The most a group draws.
LIMITS = {"devices": 6, "endpoints": 5, "earlier": 3, "commands": 5, "pages": 5,
          "settings": 5, "incidents": 5}

#: Part of an IPv4 address as a person types it: one to four groups of up to three digits, a dot
#: among them. A MAC's dotted groups have four digits, so the two never read as each other.
_V4_PART = re.compile(r"^\d{1,3}(?:\.\d{1,3}){0,3}\.?$")
#: Part of a MAC: hexadecimal digits in any common grouping.
_MAC_PART = re.compile(r"^[0-9a-f]{1,4}(?:[:.-][0-9a-f]{1,4})*[:.-]?$|^[0-9a-f]{12}$")

#: Mercury's commands: (words, the words it is also known by, endpoint, its arguments, where it
#: is done). Each opens a page; none acts.
COMMANDS = (
    ("Save all configs…", ("save", "write memory", "backup", "snapshot"), "v2.save",
     {"all": 1}, "Devices"),
    ("Save the devices with no saved config…", ("save", "no saved config", "missing"),
     "v2.save", {"scope": "no_golden"}, "Devices"),
    ("Run commands…", ("run", "show", "read", "commands", "ask"), "reads_v2.show_commands", {},
     "Devices"),
    ("Add a device…", ("add", "onboard", "new device", "device"), "onboard_v2.new", {},
     "Devices"),
    ("Test the logging path…", ("logging", "syslog", "loki", "log test"), "v2.system_health",
     {"_anchor": "lp-card"}, "Settings › System health"),
    ("Export activity…", ("export", "csv", "download", "report"), "v2.history_page",
     {"tab": "export"}, "Activity"),
)


def _rank(words: str, q: str) -> int:
    """0 when *words* starts with *q*, 1 when a word of it does, 2 when it contains it, else
    -1 (no match)."""
    w = words.lower()
    if w.startswith(q):
        return 0
    if any(part.startswith(q) for part in w.replace("›", " ").split()):
        return 1
    return 2 if q in w else -1


def _pages():
    """The sidebar's pages, once each: (label, endpoint, args, where)."""
    titles = {key: label for key, label, *_rest in nav.NAV_TABS + nav.FOOT_TABS}
    seen, out = set(), []
    for key, label, _icon, endpoint, args in nav.NAV_TABS + nav.FOOT_TABS:
        if (endpoint, tuple(sorted(args.items()))) not in seen:
            seen.add((endpoint, tuple(sorted(args.items()))))
            out.append((label, endpoint, args, ""))
    for _key, label, _icon, endpoint, args, dest, _answers in nav.SUB_TABS:
        if (endpoint, tuple(sorted(args.items()))) not in seen:
            seen.add((endpoint, tuple(sorted(args.items()))))
            out.append((label, endpoint, args, titles.get(dest, "")))
    return out


def _mac_part(low: str) -> str:
    """The hexadecimal digits of *low* when it reads as a MAC or a part of one (four digits or
    more, with a separator, or all twelve), else ""."""
    if not _MAC_PART.match(low) or _V4_PART.match(low):
        return ""
    digits = re.sub(r"[:.-]", "", low)
    return digits if 4 <= len(digits) <= 12 and (digits != low or len(low) == 12) else ""


def address_like(typed: str) -> bool:
    """Whether what was typed can only mean an endpoint: an address or a MAC, or part of one."""
    low = (typed or "").strip().lower()
    if ("." in low and _V4_PART.match(low)) or _mac_part(low):
        return True
    return low.count(":") >= 2 and not re.search(r"[^0-9a-f:.]", low)


def whole_address(typed: str) -> bool:
    """Whether what was typed is one whole address or MAC, which can name a host held no longer;
    a part of one names none (C1793)."""
    from modules import endpoints as E
    try:
        ipaddress.ip_address((typed or "").strip())
        return True
    except ValueError:
        return len(_mac_part((typed or "").strip().lower())) == 12 and bool(E.mac_of(typed))


def _endpoint_rank(e: dict, low: str) -> int:
    """How well endpoint *e* answers *low*: 0 whole (its hostname, an address, its MAC), 1 its
    hostname or an address starts with it, 2 its hostname or its MAC contains it, else -1."""
    from modules import endpoints as E
    host = (e.get("hostname") or "").lower()
    addresses = [a.lower() for a in e.get("addresses") or []]
    digits = _mac_part(low)
    mac = re.sub(r"[^0-9a-f]", "", (e.get("mac") or "").lower())
    whole = E.address_of(low)
    if low == host or whole in addresses or (digits and digits == mac):
        return 0
    if (host and host.startswith(low)) or (("." in low or ":" in low)
                                           and any(a.startswith(low) for a in addresses)):
        return 1
    return 2 if (host and low in host) or (digits and digits in mac) else -1


def _endpoint_answer(e: dict, held: set, stale_hours: int, now: float = None) -> dict:
    """Endpoint *e* as an answer: its hostname (its address, else its MAC, when it has none),
    where and when it was last seen, opening that interface on its device's Configuration; one
    on a switch only its controller knows, or never located, opens the map."""
    from modules import endpoints as E
    from modules import interface_actions
    from modules.sdn import topology as SDN

    addresses = e.get("addresses") or []
    named = [w for w in (e.get("hostname"), *addresses, e.get("mac")) if w]
    device, iface = e.get("device") or "", e.get("interface") or ""
    if device in held:
        opens = ("device_v2.device", {"name": device, "tab": "intent",
                                      "_anchor": f"ifa-at-{interface_actions.key_of(iface)}"})
    else:
        opens = ("topology_v2.page", {})
    seen = E.seen(e, now=now, stale_hours=stale_hours)
    if seen["located"]:
        place = SDN.short(device) if device.startswith(SDN.SWITCH_PREFIX) else device
        where = " · ".join(w for w in (f"{place} {e.get('port_name') or iface}".strip(),
                                       f"VLAN {e['vlan']}" if e.get("vlan") else "",
                                       f"last seen {seen['age']}"
                                       + (", stale" if seen["stale"] else "")) if w)
    else:
        where = "not located on a port"
    return {"words": " · ".join(named[:2]), "endpoint": opens[0], "args": opens[1],
            "where": where}


def _earlier_answer(stay: dict, held: set) -> dict:
    """A place an endpoint held before (`endpoint_history.earlier`) as an answer: the place, its
    VLAN and from when to when, opening the moves History keeps (its device's, while it is still
    one of the network's). Its times are instants the screen draws in the viewer's zone."""
    from modules import history_sources as HS

    device = stay.get("device") or ""
    until = stay.get("last_seen") or ""
    where = " · ".join(w for w in (
        HS.endpoint_place(stay), f"VLAN {stay['vlan']}" if stay.get("vlan") else "",
        f"{stay.get('since') or '?'} to {until}" if until else
        f"from {stay.get('since') or '?'}, its last sighting there not recorded") if w)
    return {"words": " · ".join(stay["names"][:2]), "endpoint": "v2.history_page",
            "args": {"kind": "endpoints", "since": "", **({"device": device}
                                                          if device in held else {})},
            "where": where}


def _incident_rank(r: dict, low: str) -> int:
    """How well incident row *r* answers *low*: its id whole 0, else its title's or its
    device's `_rank`, else -1."""
    if low == str(r.get("id") or "").lower():
        return 0
    got = [x for x in (_rank(r.get("title") or "", low), _rank(r.get("device") or "", low))
           if x >= 0]
    return min(got) if got else -1


def find(list_name: str, typed: str, devices: list, unreadable: str = "",
         endpoints: dict = None, stale_hours: int = 24, now: float = None,
         history=None, settings=None, incidents=None) -> dict:
    """The answers for *typed* in *list_name*, *devices* its inventory rows (``name``,
    ``platform``), *unreadable* why they could not be read (drawn: no device found is not the
    same as none read), *endpoints* the endpoint store's value (`endpoints.stored`): ``{"q",
    "list", "devices", "endpoints", "earlier", "commands", "pages", "any", "unreadable",
    "no_endpoints", "no_earlier"}``, each answer ``{"words", "endpoint", "args", "where"}`` (a
    device's ``where`` its platform). ``no_endpoints`` is why no endpoint is held, said when what was
    typed can only be one's address. *history* reads the endpoint history
    (`endpoint_history.read`), asked only when what was typed is an address or a MAC,
    or is the hostname of an endpoint held; ``no_earlier`` is why it could not be read.
    *settings* answers what was typed with `settings_index.find`'s shape; *incidents* is
    `incidents_list.held_shared`'s value (``no_incidents`` is why none could be read). A
    setting's and an incident's answer carries its ``href`` already."""
    from modules import endpoint_history as EH

    q = " ".join((typed or "").split())
    low = q.lower()
    out = {"q": q, "list": list_name, "devices": [], "endpoints": [], "commands": [],
           "earlier": [], "pages": [], "any": False, "unreadable": unreadable,
           "settings": [], "incidents": [], "no_endpoints": "", "no_earlier": "",
           "no_incidents": ""}
    if not low:
        return out
    ranked = sorted(((r, d["name"].lower(), d) for d in devices
                     for r in [_rank(d["name"], low)] if r >= 0), key=lambda t: t[:2])
    out["devices"] = [{"words": d["name"], "endpoint": "device_v2.device",
                       "args": {"name": d["name"]}, "where": d.get("platform", "")}
                      for _r, _n, d in ranked[:LIMITS["devices"]]]
    ends, held, best = endpoints or {}, {d["name"] for d in devices}, []
    if ends.get("state") == "read":
        best = sorted(((r, (e.get("hostname") or "~").lower(), e.get("mac", ""), e)
                       for e in ends.get("endpoints") or []
                       for r in [_endpoint_rank(e, low)] if r >= 0), key=lambda t: t[:3])
        out["endpoints"] = [_endpoint_answer(e, held, stale_hours, now)
                            for *_r, e in best[:LIMITS["endpoints"]]]
    elif address_like(low):
        out["no_endpoints"] = ends.get("why") or "the endpoint store was not asked"
    if history and (whole_address(q) or (best and best[0][0] == 0)):
        got = history()
        if got["state"] == "unreadable":
            out["no_earlier"] = got["error"]
        out["earlier"] = [_earlier_answer(s, held)
                          for s in EH.earlier(got["rows"], q)[:LIMITS["earlier"]]]
    if low.startswith("show "):
        out["commands"].append({"words": f"Run {q} on devices…",
                                "endpoint": "reads_v2.show_commands", "args": {"command": q},
                                "where": "Run commands"})
    hits = []
    for words, aka, endpoint, args, where in COMMANDS:
        best = min([r for r in [_rank(words, low)] + [_rank(a, low) for a in aka] if r >= 0],
                   default=-1)
        if best >= 0:
            hits.append((best, words, endpoint, args, where))
    out["commands"] += [{"words": w, "endpoint": e, "args": a, "where": wh}
                        for _r, w, e, a, wh in sorted(hits, key=lambda t: t[0])]
    out["commands"] = out["commands"][:LIMITS["commands"]]
    pages = sorted(((r, label, e, a, wh) for label, e, a, wh in _pages()
                    for r in [_rank(label, low)] if r >= 0), key=lambda t: t[0])
    out["pages"] = [{"words": label, "endpoint": e, "args": a, "where": wh}
                    for _r, label, e, a, wh in pages[:LIMITS["pages"]]]
    if settings is not None:
        out["settings"] = [{"words": m["label"], "href": m["href"], "where": m["where"]}
                           for m in settings(q).get("matches") or []
                           if m.get("href")][:LIMITS["settings"]]
    if incidents is not None:
        if incidents.get("unreadable"):
            out["no_incidents"] = "; ".join(str(u) for u in incidents["unreadable"])
        rows = sorted(((bool(r.get("resolved")), rank, i, r)
                       for i, r in enumerate(incidents.get("rows") or [])
                       for rank in [_incident_rank(r, low)] if rank >= 0 and r.get("href")),
                      key=lambda t: t[:3])
        out["incidents"] = [
            {"words": r.get("title") or str(r.get("id")), "href": r["href"],
             "where": " · ".join(w for w in (r.get("device") or "", r.get("state_words") or "")
                                 if w)} for *_k, r in rows[:LIMITS["incidents"]]]
    out["any"] = bool(out["devices"] or out["endpoints"] or out["earlier"] or out["commands"]
                      or out["pages"] or out["settings"] or out["incidents"])
    return out
