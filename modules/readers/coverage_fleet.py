"""Monitoring › Coverage's grid as a reader job (C3166's slice 3: "local but slow").

`monitoring_coverage.fleet` reads every device's committed saved config, intent and platform
and judges each cell against the network's monitoring profile: about 50 ms a device on the host
(0.54 to 0.79 s for Default's 12, measured 2026-12-17), so a 900-device network's page would
wait about 45 s on every load and every redraw. This reader runs it, with the IP SLA rows
not in intent (`monitoring_coverage.not_covered`), for every network on its interval, and
again at once when a saved config, intent, a template, the inventory or a setting is
committed (modules/reader_wakes.py); Coverage draws the stored grid with its age
(`monitoring_coverage.held`). No page computes it.

**A failed network keeps its last good grid** (reader_job rule 3), its error said beside it;
every network failing is the read failing (the job-health row).

**Display only** (CLAUDE.md, the rule that no page load waits on a source): Apply monitoring
profile's preview and every deploy plan their own devices live; nothing but Coverage's page
reads this value.
"""

import json
import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "coverage-fleet"
#: The grid moves when a saved config, intent, a template, the inventory or a setting is
#: committed, each of which wakes it at once (reader_wakes); whether a configured template
#: reports is judged when the page draws, never held here (`monitoring_coverage.held`). Five
#: minutes, as the read-account coverage reader's, keeps an inventory change made outside
#: Mercury's operations from waiting long; at about 50 ms a device a 900-device network costs
#: about 45 s of one core each cycle, where 60 s would cost three quarters of it.
INTERVAL_SECONDS = 300
#: The keepalive for a grid that does not move (rule 9): three intervals.
KEEPALIVE_SECONDS = 900


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _lists() -> list:
    from modules.device import get_device_lists
    return [e.get("name") or "" for e in get_device_lists() if e.get("name")]


def read(previous=None, clock=None, population=None, grid=None) -> dict:
    """``{"networks": {network id: {"grid": Coverage's grid, "at": iso, "error": str}}}``:
    each network's grid as `monitoring_coverage.fleet` judges it now, with the IP SLA rows
    not in intent, when, and why the newest read failed (its last good grid kept). Raises
    when every network failed, so the failure is the reader's own row. *grid* stands in for
    `monitoring_coverage.grid` (tests)."""
    from modules import monitoring_coverage as MC
    from modules.nsot import listref

    if previous is None:
        got = reader_job.read_cached(NAME)
        previous = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    before = previous.get("networks") or {}
    networks, failed = {}, []
    for name in (population or _lists)():
        # Keyed by the network's one id (C1903), never its display name.
        if not listref.exists(name):
            log.warning("coverage reader: no network answers to %s now: not read", name)
            continue
        now = (clock or time.time)()
        try:
            entry = {"grid": (grid or MC.grid)(listref.resolve(name)), "at": _iso(now),
                     "error": ""}
        except Exception as exc:                  # noqa: BLE001 (kept, said, never raised alone)
            log.warning("coverage reader: %s could not be read: %s", name, exc)
            kept = listref.keyed(before, name) or {}
            entry = {"grid": kept.get("grid"), "at": kept.get("at", ""),
                     "error": str(exc) or type(exc).__name__}
            failed.append(f"{name}: {entry['error']}")
        networks[listref.network_id(name)] = entry
    if networks and len(failed) == len(networks):
        raise RuntimeError("no network's coverage could be read: " + "; ".join(failed))
    return {"networks": networks}


def _moved(previous, value) -> bool:
    """Announce when what the page draws moves: a grid, or a network's error (never only a
    read's time)."""
    def drawn(v):
        # As JSON with sorted keys: the stored previous value was written that way.
        return json.dumps({n: [x.get("grid"), x.get("error", "")]
                           for n, x in ((v or {}).get("networks") or {}).items()},
                          sort_keys=True, default=str)
    return drawn(previous) != drawn(value)


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="Monitoring › Coverage's grid: each device's monitoring templates, configured or "
         "missing (whether their data arrives is judged when the page draws)",
    endpoints=("this host: each network's committed saved configs, intent and monitoring "
               "profile, through the repository",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the grid moves when a saved config, intent, a template, the inventory or "
                    "a setting is committed, which wake it at once (reader_wakes); five "
                    "minutes keeps an inventory change made outside Mercury's operations from "
                    "waiting long, at about 45 s of one core a cycle for 900 devices"),
    read=read,
    invalidates=("coverage",),
    remedy="Read the error above: it names what the repository answered",
    window="each network's committed saved configs and intent at HEAD",
    announce_if=_moved,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
