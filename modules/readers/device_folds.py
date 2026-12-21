"""What a device's Performance tab asks Grafana, for every device, as a reader job (C3166's
slice 3: "device_v2.monitoring: Grafana (variables, folds)").

The Performance tab draws the device dashboard's own panels, less those that do not apply to
the device (`device_page.fold_panels`: a telemetry panel on a device that streams none, a
platform rule checked by asking whether the panel's selectors match a series in the last hour,
a guard whose condition does not hold now), under a warning when the dashboard's device
variable does not list the device (`device_page.device_variable_state`). Those were asked of
Grafana on every load of the tab: 1 to 3 queries a device, 0.08 to 0.22 s warm and 3.25 s for
the first (measured read-only on the NMAS host, 2026-12-17). This reader asks them
(`device_page.fold_parts`, the one code path) for every device of every network, for each
dashboard the tab offers, on its interval and at once when a commit moves a device's saved
config or intent, or the inventory or settings change (reader_wakes); the tab draws what it
holds with when it was read (`device_page.held_checks`).

**A failed device keeps its last good checks** (reader_job rule 3), its error said beside
them; a network whose inventory cannot be read keeps its last good devices with why; every
network failing is the read failing (the job-health row).

**Display only** (CLAUDE.md, the rule that no page load waits on a source, its Display only
clause): nothing in the heal pipeline or a deploy reads this.
"""

import json
import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "device-folds"
#: As the dashboards' own reader (grafana-dashboards, 300 s): a platform rule's check and a
#: guard ask Grafana for the last hour and now, so a panel's fold moves with time as well as
#: with the commits that wake it.
INTERVAL_SECONDS = 300
#: The keepalive for checks that do not move (rule 9): three intervals.
KEEPALIVE_SECONDS = 900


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
    each device's `fold_parts`, when, and why its newest read failed (its last good checks
    kept). Raises when every network failed, so the failure is the reader's own row.
    *devices* and *parts* stand in for the inventory and `fold_parts` (tests)."""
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
            log.warning("device-folds reader: no network answers to %s now: not read", name)
            continue
        kept = listref.keyed(before, name) or {}
        now = (clock or time.time)()
        try:
            ref = listref.resolve(name)
            rows = (devices or _devices)(ref)
        except Exception as exc:                  # noqa: BLE001 (kept, said, never raised alone)
            log.warning("device-folds reader: %s's inventory could not be read: %s", name, exc)
            networks[listref.network_id(name)] = dict(kept, error=str(exc) or type(exc).__name__)
            failed.append(f"{name}: {networks[listref.network_id(name)]['error']}")
            continue
        held = {}
        for dev in rows:
            k = key(dev.get("hostname"))
            if not k:
                continue
            try:
                held[k] = {"parts": (parts or device_page.fold_parts)(ref, dev),
                           "at": _iso((clock or time.time)()), "error": ""}
            except Exception as exc:              # noqa: BLE001 (kept, said, never raised alone)
                log.warning("device-folds reader: %s's checks could not be read: %s",
                            dev.get("hostname"), exc)
                last = (kept.get("devices") or {}).get(k) or {}
                held[k] = {"parts": last.get("parts"), "at": last.get("at", ""),
                           "error": str(exc) or type(exc).__name__}
        networks[listref.network_id(name)] = {"devices": held, "at": _iso(now), "error": ""}
    if networks and len(failed) == len(networks):
        raise RuntimeError("no network's devices could be read: " + "; ".join(failed))
    return {"networks": networks}


def _moved(previous, value) -> bool:
    """Announce when what a tab draws moves: a device's checks or its error, a device added or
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
    what="each device's Performance checks from its network's Grafana: whether the device "
         "dashboard's variable lists it, and the panels that do not apply to it",
    endpoints=("Grafana: the device variable's label values through the data-source proxy, "
               "once a network a minute (`device_page.device_variable_state`)",
               "Grafana: each platform rule's and guard's query for a device, the last hour "
               "and now (`device_page.fold_panels`)"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("as the dashboards' own reader, 300 s: a fold's check asks for the last "
                    "hour and now; commits that move a device's config or intent wake it"),
    read=read,
    # The key the Performance tab already redraws on (`_monitoring.html`): what Grafana's
    # dashboards draw for a device.
    invalidates=("dashboards",),
    remedy="Read the error above: it names the read that failed",
    window="each device's last hour in Grafana now",
    announce_if=_moved,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
