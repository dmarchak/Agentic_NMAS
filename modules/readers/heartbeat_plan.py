"""The heartbeat windows' re-measure (Monitoring › Heartbeat windows) as a reader job (C3166's
slice 3: "Loki and Prometheus per device: a job or arrivals").

`heartbeat_windows.plan` measures every device told to heartbeat from its own arrivals in Loki,
its restarts from Prometheus and its intent, and reads NetBox for the devices that are not told
to: measured on the NMAS host 2026-12-17 at 13.7 s and 13.9 s for Default's 12 devices, the
same plan both times. The page waited that long on every load. This reader measures it on its
interval and at once when intent, the inventory or a setting is committed
(modules/reader_wakes.py); the page draws the held plan with its age
(`heartbeat_windows.held`), and its Write still measures again and refuses a plan that moved
(`heartbeat_windows.apply`), so what is written is what was measured then.

**A refusal is the plan's own answer, said on the page** (no log store, no interval set, no
datasource, Loki not answering for every device): stored with the error, beside the last good
plan when there is one, never a reader failure. Anything else raised is the read failing (the
job-health row), its last good value kept (reader_job rule 3).

**Display only** (CLAUDE.md, the rule that no page load waits on a source, its Display only
clause): the Write and a retirement's drop plan measure live.
"""

import json
import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "heartbeat-plan"
#: A window is measured from days of a device's own arrivals, and a plan measured twice a few
#: seconds apart held the same fingerprint (2026-12-17); a commit of intent, the inventory or
#: a setting wakes it at once. Fifteen minutes keeps an install made on the host (the one step
#: no announcement carries) from drawing the old installed windows for long. Each read compares
#: the installed rules; Loki is asked again only when the measurement's inputs move or it is
#: `heartbeat_windows.HOLD_SECONDS` old (C4725: 24 seven-day queries, about 14 s of Loki's time
#: for 12 devices, were asked at every read).
INTERVAL_SECONDS = 900
#: The keepalive for a plan that does not move (rule 9): two intervals.
KEEPALIVE_SECONDS = 1800


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def read(previous=None, clock=None, plan=None) -> dict:
    """``{"plan": the plan or None, "at": iso of the plan ("" when none), "error": str,
    "no_store": bool, "tried_at": iso, "measured": the measurement held}``: the newest plan,
    or, when the measurement refused, why beside the last good plan (kept, its own time).
    *plan* stands in for `heartbeat_windows.plan` (tests).

    **The measurement is held** (C4725): the previous value's ``measured`` goes to
    `heartbeat_windows.plan` as its *held*, so Loki is asked again only when what the windows
    are measured from moved or `heartbeat_windows.HOLD_SECONDS` passed; the installed rules
    are read every time. A plan drawn from a held measurement is dated by that measurement
    (``at``), never by this read, so the page's "Measured" says how old its windows are. Kept
    in the reader's own store, so a restart does not measure again either."""
    from modules import heartbeat_windows as HW

    if previous is None:
        got = reader_job.read_cached(NAME)
        previous = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    t = (clock or time.time)()
    now = _iso(t)
    held = dict(previous.get("measured") or {})
    try:
        got = plan() if plan else HW.plan(held=held, now=t)
    except HW.Refused as exc:
        log.info("heartbeat-plan reader: the measurement refused: %s", exc)
        return {"plan": previous.get("plan"), "at": previous.get("at", ""),
                "error": str(exc), "no_store": isinstance(exc, HW.NoLogStore), "tried_at": now,
                "measured": previous.get("measured") or {}}
    at = _iso(float(held["at"])) if held.get("reused") and held.get("at") else now
    return {"plan": got, "at": at, "error": "", "no_store": False, "tried_at": now,
            "measured": held}


def _moved(previous, value) -> bool:
    """Announce when what the page draws moves: the plan, or the refusal (never only a read's
    time)."""
    def drawn(v):
        # As JSON with sorted keys: the stored previous value was written that way.
        v = v or {}
        return json.dumps([v.get("plan"), v.get("error", ""), bool(v.get("no_store"))],
                          sort_keys=True, default=str)
    return drawn(previous) != drawn(value)


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="the heartbeat windows' re-measure: each device's installed window beside the one "
         "measured from its own arrivals, for Monitoring › Heartbeat windows",
    endpoints=("Loki: query_range over each device's heartbeat lines, and the syslog job's "
               "labels, through Default's Loki integration",
               "Prometheus: each device's restarts, for the gaps a restart explains",
               "NetBox: GET /api/dcim/devices/, for the devices not told to heartbeat",
               "this host: each network's committed intent, and the rules file Grafana loads"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("a window is measured from days of arrivals and held the same fingerprint "
                    "twice (2026-12-17); commits of intent, the inventory and settings wake it; "
                    "fifteen minutes bounds an install made on the host, the installed rules "
                    "compared at each read, and Loki asked again only when the measurement's "
                    "inputs move or every 4 hours (measured 2026-12-31)"),
    read=read,
    invalidates=("heartbeat_plan",),
    remedy="Read the error above: it names what Loki, Prometheus or NetBox answered",
    window="each device's heartbeat arrivals since its own start, as the rules script reads them",
    announce_if=_moved,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
