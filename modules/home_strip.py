"""Home's 24 h availability strip (the UX fork's step 5d, C4452; board availability-strip,
docs/boards/availability-strip.html): each device of the network a row, each of the last 24
hours a cell, from the ring the reachability reader carries in its own value
(`modules/readers/reachability.ring`), so nothing new is stored and nothing is read for the
request but the value the background holds (`device_page._cached`).

A cell (`reachability.cell`): ``down`` when the device was not answering (past its miss
threshold) for about a minute of that hour's probes, ``missed`` when a probe went unanswered
(a shorter drop included, its length in its words, C4503), ``ok`` when every probe answered, ``""`` when no probe ran (the
reader was not running, or the device was not in the inventory yet): never green for an hour
nobody measured.

Built for large fleets (CLAUDE.md): a row is drawn only for a device with a red or amber
cell, at most `STRIP_ROWS` of them, worst first; every other device is counted in one line,
and Devices lists every one (C4456: twelve rows of a quiet lab put Home's inbox below the
first screen).
"""

import logging

log = logging.getLogger(__name__)

#: How many device rows the strip draws before it counts the rest (the large-fleet rule).
STRIP_ROWS = 12

_RANK = {"down": 0, "missed": 1, "ok": 2, "": 3}


def _about(probes: int) -> str:
    """How long *probes* reachability probes cover, at the reader's interval, in words."""
    from modules.readers.reachability import INTERVAL_SECONDS
    seconds = probes * INTERVAL_SECONDS
    return f"about {seconds} s" if seconds < 120 else f"about {round(seconds / 60)} min"


def _cell_words(state: str, bucket: dict) -> str:
    n = int((bucket or {}).get("n") or 0)
    down = int((bucket or {}).get("down") or 0)
    if state == "down":
        return f"not answering for {down} of {n} probes ({_about(down)})"
    if state == "missed" and down:
        # C4503: a drop shorter than a minute is amber, its length said.
        return (f"missed {bucket.get('missed')} of {n} probes; not answering for {down} of "
                f"them ({_about(down)}), then answering again")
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
    "ago"}], "worst"}``, only the devices with a red or amber hour, worst first and then by
    name, at most `STRIP_ROWS`; *more* the devices not drawn, *more_bad* how many of those had
    a red or amber hour (past the cap); *total* every device of the network."""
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
    # C4456: only a device with a missed or down hour is a row; a device every hour of which
    # answered (or went unprobed) is counted in the line under them, so a quiet network's
    # strip is one line and Home's inbox comes up into the first screen.
    bad = [x for x in rows if x["worst"] in ("down", "missed")]
    shown = bad[:STRIP_ROWS]
    return {"state": "ok", "why": "", "rows": shown, "total": len(rows),
            "more": len(rows) - len(shown), "more_bad": len(bad) - len(shown)}
