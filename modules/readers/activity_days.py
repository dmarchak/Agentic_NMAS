"""Activity's bars (the UX fork's step 12, slice 12b; board activity-days,
docs/boards/activity-days.html): how many records each network's timeline holds for each hour
of the last 14 days, and how many of them record something gone wrong, held so the page draws
its bars at once (CLAUDE.md, "No page load or badge poll waits on Grafana, Loki, NetBox, a
device or a computation").

**Nothing new is read:** the counts are THE timeline's rows (`history_sources.timeline`, the
reader History and a device's tab share), over its Since window of 14 days, every kind, every
device and person, and a row's failure is `history_sources.failed`, the rule that draws its
badge red. So a bar and the rows under it never disagree.

**Hours, not days:** a day is the viewer's, in their kept zone (C3466), which a background
read cannot know; the page adds the hours into the viewer's days (`days`).

**A cut read says so:** the timeline holds at most `history_sources.MAX_LIMIT` rows a read;
a network with more in 14 days, or a store the timeline could not read back far enough, is
held as ``complete: False`` and its bars say "at least". A store that could not be read is
held as its error, said above the bars, never a shorter bar.
"""

import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "activity-days"
#: The bars' window: the proposal's "Activity · last 14 days".
DAYS = 14
#: Every 5 minutes, and at once when an operation writes a record (reader_wakes): a record made
#: outside Mercury (a commit pushed to the repository) waits at most this long.
INTERVAL_SECONDS = 300


def count(h: dict, now: float) -> dict:
    """``{"hours": {epoch hour: [records, failed]}, "complete", "errors"}`` from one
    timeline read *h*."""
    from modules import history_sources as HS

    hours = {}
    for e in h.get("events") or []:
        t = HS.epoch(e["at"])
        if t > now:
            continue
        key = str(int(t // 3600) * 3600)
        cell = hours.setdefault(key, [0, 0])
        cell[0] += 1
        cell[1] += 1 if HS.failed(e) else 0
    return {"hours": hours,
            "complete": not (h.get("more") or h.get("unreached")),
            "errors": list(h.get("errors") or [])}


def read(lists=None, now: float = None) -> dict:
    """``{"read_at", "days", "lists": {network id: count(...) or {"error"}}}`` for every
    registered network, keyed by `listref.network_id`."""
    from modules import history_sources as HS
    from modules.device import get_device_lists
    from modules.nsot import listref

    now = time.time() if now is None else now
    names = lists if lists is not None else [d["name"] for d in get_device_lists()]
    out = {}
    for name in names:
        try:
            h = HS.timeline(listref.resolve(name), since_days=str(DAYS), limit=HS.MAX_LIMIT)
            held = count(h, now)
        except Exception as exc:                     # noqa: BLE001 - said per network
            log.warning("activity days: %s could not be counted: %s", name, exc)
            held = {"error": f"{type(exc).__name__}: {exc}"}
        try:
            out[listref.network_id(name)] = held
        except listref.UnknownList as exc:           # deleted since it was listed: not kept
            log.warning("activity days: %s is no network now: %s", name, exc)
    return {"read_at": now, "days": DAYS, "lists": out}


def days(value: dict, list_name: str, zone, now: float = None) -> dict:
    """The page's bars for *list_name*: ``{"bars": [{"day", "records", "failed"}], "top",
    "complete", "errors", "error"}``, the last `DAYS` days in *zone* (a `ZoneInfo`, or None
    for the host's own), oldest first, from the held hours. An hour before the first day's
    start is left out."""
    import datetime as dt

    now = time.time() if now is None else now
    from modules.nsot import listref

    try:
        held = listref.keyed((value or {}).get("lists"), list_name)
    except listref.UnknownList:                      # a network no registry entry answers to
        held = None
    if held is None:
        return {"bars": [], "top": 0, "complete": False, "errors": [],
                "error": "this network was not in the last count"}
    if held.get("error"):
        return {"bars": [], "top": 0, "complete": False, "errors": [], "error": held["error"]}
    today = dt.datetime.fromtimestamp(now, zone).date()
    first = today - dt.timedelta(days=DAYS - 1)
    bars = {first + dt.timedelta(days=i): [0, 0] for i in range(DAYS)}
    for key, (n, bad) in (held.get("hours") or {}).items():
        day = dt.datetime.fromtimestamp(int(key), zone).date()
        if day in bars:
            bars[day][0] += n
            bars[day][1] += bad
    rows = [{"day": d.isoformat(), "records": n, "failed": bad}
            for d, (n, bad) in sorted(bars.items())]
    return {"bars": rows, "top": max([r["records"] for r in rows] + [0]),
            "complete": bool(held.get("complete")), "errors": held.get("errors") or [],
            "error": ""}


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="how many records each network's timeline holds for each hour of the last 14 days, "
         "and how many record something gone wrong, for Activity's bars",
    endpoints=("each network's timeline (history_sources.timeline), its Since window 14 days: "
               "the config repository's git log, the deploy receipts, the restarts, and every "
               "other store the timeline reads",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("an operation's record wakes it at once (reader_wakes); five minutes "
                    "bounds how long a record made outside Mercury, a commit pushed to the "
                    "repository, waits for its bar"),
    read=read,
    invalidates=("activity_days",),
    remedy="Read the error above: it names the network and the store that could not be read",
    window="the last 14 days of each network's timeline",
))
