"""Home's 24 h availability strip (the UX fork's step 5d, C4452; board availability-strip,
docs/boards/availability-strip.html): each device of the network a row, each of the last 24
hours a cell, from the ring the reachability reader carries in its own value
(`modules/readers/reachability.ring`), so nothing new is stored and nothing is read for the
request but the value the background holds (`device_page._cached`).

A cell (`reachability.cell`): ``down`` when a probe in that hour was made while the device was
not answering (past its miss threshold), ``missed`` when a probe went unanswered but the device
stayed under its threshold, ``ok`` when every probe answered, ``""`` when no probe ran (the
reader was not running, or the device was not in the inventory yet): never green for an hour
nobody measured.

Built for large fleets (CLAUDE.md): past `STRIP_ROWS` devices, the rows with a red or amber
cell lead, the rest are one line counting them, and Devices lists every one.
"""

import logging

log = logging.getLogger(__name__)

#: How many device rows the strip draws before it counts the rest (the large-fleet rule).
STRIP_ROWS = 12

_RANK = {"down": 0, "missed": 1, "ok": 2, "": 3}


def _cell_words(state: str, bucket: dict) -> str:
    n = int((bucket or {}).get("n") or 0)
    if state == "down":
        return f"not answering for {bucket.get('down')} of {n} probes"
    if state == "missed":
        return f"missed {bucket.get('missed')} of {n} probes, never past its miss threshold"
    if state == "ok":
        return f"answered all {n} probes"
    return "not probed"


def device_cells(hours, now: float) -> tuple:
    """One device's row of the strip from its reachability row's ring (*hours*, the reader's
    ``hours`` value): ``([{"state", "ago", "words"}] * 24, worst)``, the oldest hour first.
    The one home of a device's 24 cells, which Home's strip and a device's own Reachable
    tile both draw."""
    from modules.readers.reachability import RING_HOURS, cell, hours_at

    cells = []
    for i, b in enumerate(hours_at(hours, now)):
        s = cell(b)
        cells.append({"state": s, "ago": RING_HOURS - 1 - i, "words": _cell_words(s, b)})
    worst = min((c["state"] for c in cells), key=lambda s: _RANK[s], default="")
    return cells, worst


def strip(network: str, now: float) -> dict:
    """``{"state", "why", "rows", "more", "more_bad", "total"}``: *state* "ok", or
    "unread" with *why*; *rows* each ``{"host", "address", "cells": [{"state", "words",
    "ago"}], "worst"}``, worst first and then by name, at most `STRIP_ROWS`; *more* the rows
    not drawn, *more_bad* how many of those had a red or amber hour."""
    from modules.device_page import _cached

    reach, _at, why = _cached("reachability")
    if reach is None:
        return {"state": "unread", "why": why, "rows": [], "more": 0, "more_bad": 0,
                "total": 0}
    rows = []
    for r in (reach.get("devices") or {}).values():
        if r.get("list") != network:
            continue
        cells, worst = device_cells(r.get("hours"), now)
        rows.append({"host": r.get("hostname") or r.get("address") or "?",
                     "address": r.get("address") or "", "cells": cells, "worst": worst})
    rows.sort(key=lambda x: (_RANK[x["worst"]], x["host"]))
    shown, rest = rows[:STRIP_ROWS], rows[STRIP_ROWS:]
    return {"state": "ok", "why": "", "rows": shown, "total": len(rows),
            "more": len(rest),
            "more_bad": sum(1 for x in rest if x["worst"] in ("down", "missed"))}
