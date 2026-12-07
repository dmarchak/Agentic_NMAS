"""A device's committed intent as sections (the UX fork's step 8, slice 8a; board
device-config; docs/UX_FORK.md row 8).

The Configuration tab drew intent as one YAML document, about 60 lines before anything else.
The interface proposal approved 2026-12-03: "Configuration is a tree people edit by section,
so the layout is a section list on the left and that section as a form or table on the right.
The YAML stays one click away." This module is that list and those tables, read only: each of
the document's top-level keys is a section, in the document's own order; the top-level
scalars (hostname, platform and the rest) are one section, "Device", first.

It reads the text the tab already draws, `device_page.intent_view`'s, which is masked on the
way out (`redact_text`), so a section can never show more than the document did. Nothing is
read from the repository here and nothing is written.

A section's value is drawn as one of three shapes:

- ``table``: a list of mappings (interfaces, users, static routes), a row each, its columns
  the keys in the order first seen, ``name`` first where entries have one (a stored document's
  keys are sorted, so ``name`` would otherwise sit among them), and a column empty in every
  row left out;
- ``rows``: a mapping (routing, snmp, logging), a row per path, nested mappings flattened to
  ``a.b.c``;
- ``items``: a list of scalars (ntp servers), a row each.

A cell holding a nested list or mapping says what it holds ("2 items", "3 keys"), never a
Python repr; an empty one holds nothing, so it is drawn as nothing. Sections with nothing in
them are listed after the rest, in the document's order. A document that does not parse, or
is not a mapping, has no sections: said by *error*, and the tab draws its YAML alone.

Slice 8c (board device-config E): each plain value (text, a whole number, true or false) is
drawn as a field, its ``edit`` naming its path as bulk intent addresses it (a list's item by
its identifying key, `bulk_intent.ITEM_KEYS`), its value as drawn and its kind. Not a field: a
value the mask changed (it holds a secret), a nested or empty value, an item's identifying key,
an item no key names alone, a path intent's schema does not know, the device's name and
platform (its identity), and a list of plain values
(its items have no path). An edit is a change in the tab's changes tray; `tray_plan` makes the
tray's changes THE plan an interface action makes (`interface_actions.change_plan`): one
compare-and-set intent change, then its deploy, previewed and approved like every plan.
"""

import json
import logging

import yaml
from modules import yaml_load

log = logging.getLogger(__name__)

#: The first section's key: the document's top-level scalars together.
DEVICE = "device"

#: How deep a mapping is flattened into ``a.b.c`` rows before a cell says what it holds.
DEPTH = 3


def _label(key: str) -> str:
    words = str(key).replace("_", " ").strip()
    return words[:1].upper() + words[1:] if words else str(key)


def _cell(value) -> str:
    """A scalar as text; a nested value as what it holds, never a repr."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None or (isinstance(value, (dict, list)) and not value):
        return ""
    if isinstance(value, dict):
        return f"{len(value)} key{'' if len(value) == 1 else 's'}"
    if isinstance(value, list):
        if value and all(not isinstance(v, (dict, list)) for v in value):
            return ", ".join(_cell(v) for v in value)
        return f"{len(value)} item{'' if len(value) == 1 else 's'}"
    return str(value)


#: What the mask writes in place of a secret (`redact.PLACEHOLDER` and the missing secret's):
#: a value holding one is drawn, never a field, so no edit can write the mask back.
_MASKED = ("<redacted", "<missing-secret")

#: A device's name and platform are its identity in Mercury: drawn, never a field (a name
#: changes by retirement and onboarding, a platform by what the device is).
_IDENTITY = (("hostname",), ("platform",))


def _edit(path: list, value):
    """The field *value* at *path* is edited in, or None: ``{"path", "before"}`` as JSON text,
    ``"kind"`` (text, number or bool) and ``"label"``, the path in words."""
    from modules.nsot import bulk_intent as B

    if isinstance(value, bool):
        kind = "bool"
    elif isinstance(value, int):
        kind = "number"
    elif isinstance(value, str) and value and not any(m in value for m in _MASKED):
        kind = "text"
    else:
        return None
    if not path or not all(isinstance(k, str) and k for k in path) or \
            tuple(path) in _IDENTITY or B.unknown_paths([{"path": path}]):
        return None
    return {"path": json.dumps(path), "before": json.dumps(value), "kind": kind,
            "label": " › ".join(path)}


def _flatten(value: dict, at: list, depth: int = 1) -> list:
    rows = []
    for k, v in value.items():
        path = at + [str(k)]
        if isinstance(v, dict) and v and depth < DEPTH:
            rows.extend(_flatten(v, path, depth + 1))
        else:
            rows.append({"path": ".".join(path[1:]),
                         "value": _cell(v), "edit": _edit([p for p in path if p], v)})
    return rows


def _item_key(items: list, item: dict) -> str:
    """The name a path gives *item* of *items* (its ``name``, ``process``, ``id``, ``afi`` or
    ``family``), or "" when none names it alone (`bulk_intent.list_item`)."""
    from modules.nsot import bulk_intent as B

    for k in B.ITEM_KEYS:
        v = item.get(k)
        if v is not None and not isinstance(v, (dict, list, bool)) and \
                B.list_item(items, str(v)) is item:
            return k
    return ""


def _shape(key: str, value) -> dict:
    out = {"key": str(key), "label": _label(key), "kind": "", "columns": [], "entries": [],
           "count": 0, "empty": False}
    if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
        cols = []
        for row in value:
            for k in row:
                if k not in cols:
                    cols.append(k)
        if "name" in cols:
            cols.insert(0, cols.pop(cols.index("name")))
        cells = []
        for row in value:
            ident = _item_key(value, row)
            cells.append([{"text": _cell(row.get(c)), "edit": (
                _edit([str(key), str(row[ident]), str(c)], row.get(c))
                if ident and c != ident and c in row else None)} for c in cols])
        keep = [i for i in range(len(cols)) if any(r[i]["text"] for r in cells)]
        out.update(kind="table", columns=[str(cols[i]) for i in keep], count=len(value),
                   entries=[{"cells": [r[i] for i in keep]} for r in cells])
    elif isinstance(value, list):
        out.update(kind="items", count=len(value), entries=[_cell(v) for v in value],
                   empty=not value)
    elif isinstance(value, dict):
        at = [None] if key == DEVICE else [str(key)]
        out.update(kind="rows", count=len(value), entries=_flatten(value, at), empty=not value)
    else:
        out.update(kind="rows", count=1, entries=[{"path": str(key), "value": _cell(value),
                                                    "edit": _edit([str(key)], value)}])
    return out


def sections(text: str) -> dict:
    """``{"parts": [...], "error": ""}`` for the committed document *text* (masked). Each
    section: ``key``, ``label``, ``kind`` (table, rows or items), ``columns``, ``entries``
    (a table's each ``{"cells": [...]}``), ``count`` and ``empty``. The top-level scalars are
    the first section, ``device``; empty sections come last."""
    try:
        doc = yaml_load.safe_load(text or "")
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" at line {mark.line + 1}" if mark is not None else ""
        return {"parts": [], "error": f"the document does not parse as YAML{where}"}
    if not isinstance(doc, dict):
        return {"parts": [], "error": "the document is not a mapping of sections"}
    scalars = {k: v for k, v in doc.items() if not isinstance(v, (dict, list))}
    out = []
    if scalars:
        first = _shape(DEVICE, scalars)
        first["label"] = "Device"
        out.append(first)
    rest = [_shape(k, v) for k, v in doc.items() if isinstance(v, (dict, list))]
    out.extend([s for s in rest if not s["empty"]] + [s for s in rest if s["empty"]])
    return {"parts": out, "error": ""}


def chosen(found: dict, key: str) -> dict:
    """The section named *key*, else the first; ``{}`` when there is none."""
    secs = found.get("parts") or []
    for s in secs:
        if s["key"] == key:
            return s
    return secs[0] if secs else {}


def _typed(path: list, before, after) -> tuple:
    """``(value, why)``: *after* as typed in a field, in *before*'s kind: true or false for a
    switch, a whole number for a number, the text itself (ends trimmed) otherwise."""
    words = " › ".join(path)
    if isinstance(before, bool):
        if after in (True, False):
            return after, ""
        if str(after) in ("true", "false"):
            return str(after) == "true", ""
        return None, f"{words} takes true or false, not “{after}”"
    if isinstance(before, int):
        try:
            return int(str(after).strip()), ""
        except ValueError:
            return None, f"{words} takes a whole number, and “{after}” is not one"
    if not isinstance(before, str):
        return None, f"{words} is not a plain value a field edits"
    return str(after).strip(), ""


def tray_plan(host: str, raw: str) -> tuple:
    """``(params, why)``: the changes tray's changes (*raw*, the tray's JSON list of ``{path,
    before, after}``, each *before* the value the field was drawn with) as THE plan an
    interface action makes (`interface_actions.change_plan`), each path written as a model
    writes it (`interface_actions.said_path`), so the same change is the same hash; or ``(None,
    why)``. A change whose value is the one drawn is left out. Compare-and-set: the plan's
    preview refuses, naming the path, a *before* intent no longer holds. Reads nothing."""
    from modules import interface_actions as IA
    from modules import plan_engine as E

    try:
        asked = json.loads(raw or "")
    except ValueError:
        return None, "the tray's changes do not parse as JSON"
    if not isinstance(asked, list) or not asked:
        return None, "the tray holds no change"
    if len(asked) > E.MOST_CHANGES:
        return None, (f"the tray holds {len(asked)} changes, past the {E.MOST_CHANGES} one "
                      "plan's intent change holds")
    out = []
    for n, c in enumerate(asked, 1):
        if not isinstance(c, dict) or set(c) != {"path", "before", "after"}:
            return None, f"the tray's change {n} is not exactly a path, a before and an after"
        path = c["path"]
        if not isinstance(path, list) or not path or \
                not all(isinstance(k, str) and k for k in path):
            return None, f"the tray's change {n} has no path of names"
        value, why = _typed(path, c["before"], c["after"])
        if why:
            return None, why
        if json.dumps(value, sort_keys=True) != json.dumps(c["before"], sort_keys=True):
            out.append({"path": IA.said_path(path), "before": c["before"], "after": value})
    if not out:
        return None, "every change in the tray sets the value intent holds already"
    changes, why = E.changes_of(out)
    if changes is None:
        return None, why
    return IA.change_plan(host, out), ""
