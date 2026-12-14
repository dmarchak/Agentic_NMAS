"""Monitoring › Overview's data (the UX fork's step 10, slice 10a; board monitoring-overview,
docs/boards/monitoring-overview.html): small charts on one range, every one drawn from a value
the background already holds, with its age (CLAUDE.md, "No page load or badge poll waits on
Grafana").

**Reused, nothing asked at page load:**

- the metric charts are the fleet-charts reader's held answers
  (`modules/readers/fleet_charts.py`, the Explore builder's Start-from questions), and "Open in
  Explore" is the builder's own address for the same question (`history_promq.qs`);
- availability is the reachability reader's hourly ring (`reachability.hours_at`, `cell`, the
  ring Home's strip draws through `home_strip.device_cells`), as one series: the share of the
  network's probed devices that answered every probe in each hour;
- the gap line counts the devices the job-health reader holds as not monitored
  (`monitoring_coverage.rows`, state ``not_monitored``), and links to Coverage.

**A subset says so:** the ring holds 24 hours, so the 7 d range draws those 24 hours and says
it; the 1 h range draws the current hour.
"""

import logging
import time

log = logging.getLogger(__name__)

#: The Overview's ranges, the fleet-charts reader's (its answers are held per range).
DEFAULT_RANGE = "24h"


def ranges() -> tuple:
    from modules.readers.fleet_charts import RANGES
    return RANGES


def _clock() -> float:
    """Now, for the ring's hours (a test holds it still)."""
    return time.time()


def availability(network: str, rng: str, now: float, reach: dict) -> dict:
    """``{"payload", "words", "subset"}`` from the reachability reader's value
    *reach*: per hour, the percentage of *network*'s devices probed that hour that answered
    every probe (`reachability.cell` "ok"); an hour no device was probed in is a gap, never
    0 % or 100 %. *subset* names what the range asked for and the ring cannot hold."""
    from modules import panels
    from modules.readers.reachability import RING_HOURS, cell, hours_at

    rows = [r for r in (reach.get("devices") or {}).values() if r.get("list") == network]
    # C4503: a probe no device answered is the shared path's, said in the words below, never
    # each device's hour (Home's strip takes it out the same way).
    path = (reach.get("paths") or {}).get(network)
    path_hours = [cell(b) for b in hours_at(path, now)] if path else [""] * RING_HOURS
    hour = int(now // 3600) * 3600
    probed, ok = [0] * RING_HOURS, [0] * RING_HOURS
    for r in rows:
        for i, b in enumerate(hours_at(r.get("hours"), now, path)):
            s = cell(b)
            if s:
                probed[i] += 1
                ok[i] += 1 if s == "ok" else 0
    times = [float(hour - (RING_HOURS - 1 - i) * 3600) for i in range(RING_HOURS)]
    values = [round(100.0 * ok[i] / probed[i], 1) if probed[i] else None
              for i in range(RING_HOURS)]
    subset = ""
    if rng == "1h":
        times, values, path_hours = times[-1:], values[-1:], path_hours[-1:]
        subset = "Held hourly: the 1 h range draws this hour."
    elif rng != "24h":
        subset = "Held hourly for the last 24 h: this range draws those 24 hours."
    seconds = 3600 * len(times)
    payload = {"ok": True, "type": "timeseries", "title": "Availability", "unit": "percent",
               "range": panels.describe(seconds), "step": 3600, "series_total": 1,
               "series_shown": 1, "note": "", "no_value": "No device was probed",
               "mappings": [], "series": [{"label": "Devices answering", "times": times,
                                           "values": values}]}
    if len(times) == 1:
        # One hour is one value: drawn as a figure, as a stat panel is, never a line of one
        # point (whose axis the chart can only guess).
        payload = dict({k: v for k, v in payload.items() if k != "series"}, type="stat",
                       value=values[0], thresholds=[], label="Devices answering this hour")
    held = [(v, t) for v, t in zip(values, times) if v is not None]
    if not held:
        words = "No device was probed in this range."
    else:
        low, at = min(held, key=lambda x: x[0])
        # C3290: the hour's instant, which the page draws in the viewer's zone (`times`).
        words = (f"Devices answering each hour: {held[-1][0]:g}% now · lowest {low:g}% "
                 f"({time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(at))})")
    shared = sum(1 for s in path_hours if s in ("down", "missed"))
    if shared:
        words += (f" · no device answered some probes in {shared} "
                  f"hour{'' if shared == 1 else 's'}: the shared path's, not each device's")
    return {"payload": payload, "words": words, "subset": subset}


def not_monitored(network: str, health: dict) -> list:
    """The devices of *network* the job-health reader's value *health* holds as not
    monitored by an integration the network uses, by name."""
    return sorted({j.get("device") or "" for j in (health.get("jobs") or [])
                   if j.get("state") == "not_monitored" and j.get("list") == network} - {""})


def view(network: str, rng: str = DEFAULT_RANGE, now: float = None) -> dict:
    """Everything the Overview draws for *network* over *rng*, from held values only:
    ``{"range", "network", "ranges", "availability", "charts", "configured", "charts_at",
    "reach_at", "gaps", "gaps_why"}``: each age the value's, each why the gap line's words."""
    from flask import url_for

    from modules import history_promq as HP
    from modules.device_page import _cached
    from modules.readers import fleet_charts

    now = _clock() if now is None else now
    rng = rng if rng in ranges() else DEFAULT_RANGE
    out = {"range": rng, "network": network,
           "ranges": [(k, HP.RANGES[k][0]) for k in ranges()]}

    reach, out["reach_at"], _why = _cached("reachability")
    out["availability"] = availability(network, rng, now, reach) if reach is not None else None

    charts, out["charts_at"], _why = _cached(fleet_charts.NAME, network)
    out["configured"] = bool(charts.get("configured")) if charts is not None else None
    held = ((charts or {}).get("ranges") or {}).get(rng) or {}
    out["charts"] = []
    for chart in fleet_charts.CHARTS:
        key, title = chart[0], chart[1]
        spec, _errors = HP.ask(fleet_charts.question(chart, rng))
        out["charts"].append({
            "key": key, "title": title, "held": held.get(key),
            "explore": url_for("v2.history_ask_metrics") + HP.qs(spec, network)})

    health, _at, out["gaps_why"] = _cached("job-health")
    out["gaps"] = not_monitored(network, health) if health is not None else None
    return out
