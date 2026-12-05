"""The top bar's one search (C4462; board top-search; the UX proposal: "one search (devices,
pages and commands, opened with /)"): what a person typed, answered from what is already held,
in three groups.

- **Devices**: the network's devices as its inventory holds them (`reads_page.inventory`, no
  I/O), a name starting with the text first, then one containing it.
- **Commands**: Mercury's actions by their words and the words they are known by, each opening
  where it is done, never doing it (Save all configs… opens Save's plan, which still asks for
  its confirmation); and any text starting "show " offered to Run commands, filled in.
- **Pages**: the sidebar's destinations and the pages they hold (`modules/nav.py`), by label.

Nothing here asks a device or a service. A group has at most its `LIMITS`; none matching is
said, and Enter then opens a device of the name typed, as the device box always did.
"""

from modules import nav

#: The most a group draws: (devices, commands, pages).
LIMITS = {"devices": 6, "commands": 5, "pages": 5}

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


def find(list_name: str, typed: str, devices: list, unreadable: str = "") -> dict:
    """The answers for *typed* in *list_name*, *devices* its inventory rows (``name``,
    ``platform``), *unreadable* why they could not be read (drawn: no device found is not the
    same as none read): ``{"q", "list", "devices", "commands", "pages", "any",
    "unreadable"}``, each answer ``{"words", "endpoint", "args", "where"}`` (a device's
    ``where`` its platform)."""
    q = " ".join((typed or "").split())
    low = q.lower()
    out = {"q": q, "list": list_name, "devices": [], "commands": [], "pages": [], "any": False,
           "unreadable": unreadable}
    if not low:
        return out
    ranked = sorted(((r, d["name"].lower(), d) for d in devices
                     for r in [_rank(d["name"], low)] if r >= 0), key=lambda t: t[:2])
    out["devices"] = [{"words": d["name"], "endpoint": "device_v2.device",
                       "args": {"name": d["name"]}, "where": d.get("platform", "")}
                      for _r, _n, d in ranked[:LIMITS["devices"]]]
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
    out["any"] = bool(out["devices"] or out["commands"] or out["pages"])
    return out
