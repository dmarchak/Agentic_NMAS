"""What a device page's Overview draws from the network's repository, for every device, as a
reader job (C3166's slice 3: "device_v2.overview: git log and intent's render").

The Overview tab is every device page's first tab, drawn inline with the page. Its records (the
committed intent, the inherited profile, the saved config, the last measurement and its intent
state) took ten git reads a device, and its Intent row a render of the device's intent and a
comparison with its saved config: 0.7 s a device on the NMAS host (Default's 12 devices, 8.2
to 9.0 s in all, measured read-only 2026-12-17), on every page load and every redraw. This
reader computes them (`device_page.overview_parts`, the one code path) for every device of
every network, on its interval and at once when a commit moves a saved config, intent or the
template library, a drift run lands, or the inventory or settings change (reader_wakes); the
tab draws what it holds with its age (`device_page.held_overview`), and redraws when it
announces.

**A failed device keeps its last good parts** (reader_job rule 3), its error said beside them;
a network whose inventory cannot be read keeps its last good devices with why; every network
failing is the read failing (the job-health row).

**Display only** (CLAUDE.md, the rule that no page load waits on a source, its Display only
clause): a deploy, a restore and self-healing compare intent live (`intent_match`), never
this.
"""

import json
import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "device-overview"
#: Every commit that moves what the Overview draws wakes it at once (reader_wakes); the interval
#: is for what moves with time alone: an intent state judged against `device_list.stale_after`,
#: which is days.
INTERVAL_SECONDS = 600
#: The keepalive for parts that do not move (rule 9): three intervals.
KEEPALIVE_SECONDS = 1800


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def key(host) -> str:
    """A device's key in a network's held devices: its name as the page finds it (matched
    case-insensitively, `device_page.find_device`)."""
    return str(host or "").lower()


def _lists() -> list:
    from modules.device import get_device_lists
    return [e.get("name") or "" for e in get_device_lists() if e.get("name")]


def _devices(ref) -> list:
    from modules.device import load_saved_devices
    return load_saved_devices(ref.csv_path)


def read(previous=None, clock=None, population=None, devices=None, parts=None) -> dict:
    """``{"networks": {network id: {"devices": {key: {"parts", "at", "error"}}, "at", "error"}}}``:
    each device's `overview_parts`, when, and why its newest read failed (its last good parts
    kept). Raises when every network failed, so the failure is the reader's own row.
    *devices* and *parts* stand in for the inventory and `overview_parts` (tests)."""
    from modules import device_page
    from modules.nsot import listref

    if previous is None:
        got = reader_job.read_cached(NAME)
        previous = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    before = previous.get("networks") or {}
    networks, failed = {}, []
    for name in (population or _lists)():
        # Keyed by the network's one id (C1903), never its display name.
        if not listref.exists(name):
            log.warning("device-overview reader: no network answers to %s now: not read", name)
            continue
        kept = listref.keyed(before, name) or {}
        now = (clock or time.time)()
        try:
            ref = listref.resolve(name)
            rows = (devices or _devices)(ref)
        except Exception as exc:                  # noqa: BLE001 (kept, said, never raised alone)
            log.warning("device-overview reader: %s's inventory could not be read: %s", name, exc)
            networks[listref.network_id(name)] = dict(kept, error=str(exc) or type(exc).__name__)
            failed.append(f"{name}: {networks[listref.network_id(name)]['error']}")
            continue
        held = {}
        for dev in rows:
            k = key(dev.get("hostname"))
            if not k:
                continue
            try:
                held[k] = {"parts": (parts or device_page.overview_parts)(ref, dev),
                           "at": _iso((clock or time.time)()), "error": ""}
            except Exception as exc:              # noqa: BLE001 (kept, said, never raised alone)
                log.warning("device-overview reader: %s's overview could not be read: %s",
                            dev.get("hostname"), exc)
                last = (kept.get("devices") or {}).get(k) or {}
                held[k] = {"parts": last.get("parts"), "at": last.get("at", ""),
                           "error": str(exc) or type(exc).__name__}
        networks[listref.network_id(name)] = {"devices": held, "at": _iso(now), "error": ""}
    if networks and len(failed) == len(networks):
        raise RuntimeError("no network's devices could be read: " + "; ".join(failed))
    return {"networks": networks}


def _moved(previous, value) -> bool:
    """Announce when what a tab draws moves: a device's parts or its error, a device added or
    gone, a network's error (never only a read's time)."""
    def drawn(v):
        # As JSON with sorted keys: the stored previous value was written that way.
        return json.dumps({n: [x.get("error", ""),
                               {d: [e.get("parts"), e.get("error", "")]
                                for d, e in (x.get("devices") or {}).items()}]
                           for n, x in ((v or {}).get("networks") or {}).items()},
                          sort_keys=True, default=str)
    return drawn(previous) != drawn(value)


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="each device's Overview from its network's repository: its committed intent, "
         "inherited profile, saved config and last measurement, and its saved config compared "
         "with its intent",
    endpoints=("git: each device's last commits of its intent, saved config and the "
               "monitoring profile, the network's measurements (`device_page.records`)",
               "Mercury's renderer: each device's intent rendered and compared with its saved "
               "config (`intent_match`)"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("every commit that moves what the tab draws wakes it at once; the interval "
                    "covers an intent state's age rule, which moves in days"),
    read=read,
    invalidates=("device_overview",),
    remedy="Read the error above: it names the read that failed",
    window="the repository's committed state now",
    announce_if=_moved,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
