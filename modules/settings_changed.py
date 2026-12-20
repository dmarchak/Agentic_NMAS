"""Who last changed each setting of a Settings card, and when (C3768).

Read from the records every Save, Replace… and switch already writes: the installation's
(`installation_settings.changes`) and each network's (`list_settings.changes`). Nothing is
recorded here and nothing is inferred: a setting no record names says so, and a record that
cannot be read is said, never drawn as "no change".

A network's setting it takes from Default was last changed by whichever came later: the
network's own switch of that group, or a change on Default.
"""

import logging

log = logging.getLogger(__name__)

#: The kinds of a network's record that change a group's values: a Save of its card, and a
#: switch of where they come from (which moves every one of them).
VALUES, SWITCH = "values", "group"
#: A secret a card's own route stores and records by these words, not by a setting's key: the
#: email relay's password (routes/notify_v2.relay_password).
NAMED = {"relay": (("relay password", "Password"),)}


def _who(row: dict) -> str:
    return row.get("actor_label") or row.get("actor") or ""


def _card(keys: list, found: dict, problem: str = "") -> dict:
    """*keys* (``[(key, label)]``) with what was *found* for each (``{key: {"by", "at"}}``,
    the newest first): the newest as the card's line, and each setting's own under it. Of two
    in one second, the one recorded later, which is the one found first."""
    labels = dict(keys)
    rows = [dict(label=label, **found.get(key, {"by": "", "at": ""})) for key, label in keys]
    newest = max((k for k in found if k in labels and found[k]["at"]),
                 key=lambda k: found[k]["at"], default=None)
    last = dict(label=labels[newest], **found[newest]) if newest is not None else None
    return {"last": last, "rows": rows, "problem": problem}


def _newest(rows: list, wants) -> dict:
    """``{key: {"by", "at"}}`` from *rows*, newest first, *wants(row)* naming the keys a row
    changed. The first row that names a key is its last change."""
    found = {}
    for row in rows:
        for key in wants(row):
            found.setdefault(key, {"by": _who(row), "at": row.get("at_iso") or row.get("at")})
    return found


def recorded(keys: list, kinds: tuple, wants=lambda row: row.get("fields") or [],
             only=lambda row: True) -> dict:
    """Who last changed each of *keys* (``[(key, label)]``) by the installation's record of the
    changes of *kinds* that are *only* this card's; *wants(row)*: the keys a change names."""
    from modules import installation_settings as I

    got = I.changes(kinds=kinds)
    if got["state"] == "unreadable":
        return _card(keys, {}, got.get("error", ""))
    return _card(keys, _newest([r for r in got["rows"] if only(r)], wants))


def installation(name: str) -> dict:
    """Who last changed each setting of the Installation card *name*, its secret among them."""
    from modules import installation_settings as I

    spec = I.CARDS[name]
    keys = [(f["key"], f["label"]) for f in spec["fields"]]
    keys += [pair for pair in (spec["with_id"], spec["secret"]) if pair]
    keys += NAMED.get(name, ())
    return recorded(keys, ("card_save", "card_replace"), only=lambda r: r.get("card") == name)


def network(list_name: str, group: str, fields: list, reads: dict = None) -> dict:
    """Who last changed each of *group*'s settings for *list_name*. *fields*: the card's own
    (each ``key``, ``label`` and ``origin``). *reads* keeps a page's records, so one page reads
    each network's record once however many cards it draws."""
    from modules import list_settings as L

    reads = {} if reads is None else reads
    keys = [(f["key"], f["label"]) for f in fields]

    def found(name: str) -> dict:
        if name not in reads:
            reads[name] = L.changes(name)
        if reads[name]["state"] == "unreadable":
            raise ValueError(reads[name].get("error", ""))

        def wants(row):
            if row.get("group") != group:
                return []
            return ([k for k, _label in keys] if row.get("kind") == SWITCH else
                    row.get("written") or [] if row.get("kind") == VALUES else [])
        return _newest(reads[name]["rows"], wants)

    try:
        mine = found(list_name)
        taken = {f["key"] for f in fields if f["origin"] == L.INHERITED}
        if taken and not L.is_default(list_name):
            for key, row in found(L.DEFAULT_LIST).items():
                if key in taken and row["at"] > mine.get(key, {"at": ""})["at"]:
                    mine[key] = row
    except ValueError as exc:
        return _card(keys, {}, str(exc) or "no reason given")
    return _card(keys, mine)
