"""History's newest records (C3166): each network's timeline as History opens it, held so the
page draws at once (CLAUDE.md, "No page load or badge poll waits on Grafana, Loki, NetBox, a
device or a computation").

**History opened as it opens** (`routes.v2._history_filters`' defaults: the last 7 days, every
kind, device and person, the newest page): THE timeline (`history_sources.timeline`, the reader
History and a device's tab share), read here for every network with its devices as the page
reads them, never a second reading of the stores. A page with a filter, a place (Load more, a
day jumped to), one call or one commit still reads the timeline itself: those are the person's
own questions, each a different page of rows.

Measured read-only on the NMAS host (2026-12-21, flask-app's request lines over 24 h): 14 loads
of /v2/history, p50 4.1 s, max 5.6 s; the timeline alone 12.5 s the first time a process read
it (9.9 s of it the record of AI calls, 568 MB) and 1.1 s after.

**When it reads:** every 300 s, and at once when an operation writes a record (reader_wakes,
the keys Activity's bars wake on, which read the same timeline). It announces `history_newest`,
which History's timeline card redraws on, only when the rows it holds move (never a read's
time): a write's own `history` redraws the card from what is held, and this reader's read
after it draws the new rows. A record made outside Mercury (a commit pushed to the repository)
waits at most the interval.

**Display only** (CLAUDE.md, the rule's Display only clause): nothing in the heal pipeline or
a deploy reads this.
"""

import json
import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "history-newest"
#: As Activity's bars (activity-days, 300 s): an operation's record wakes it at once; five
#: minutes bounds how long a record made outside Mercury waits.
INTERVAL_SECONDS = 300
#: The keepalive for rows that do not move (rule 9): three intervals.
KEEPALIVE_SECONDS = 900
#: The page's own default window (`_history_filters`: ``since`` "7").
SINCE = "7"


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def members(ref):
    """The network's devices as History reads them (`routes.v2._history_members`): ``[]`` for
    a network with none, None when its inventory cannot be read."""
    from modules.device import load_saved_devices
    try:
        return sorted(d.get("hostname", "") for d in load_saved_devices(ref.csv_path)
                      if d.get("hostname"))
    except Exception as exc:                          # noqa: BLE001 (the timeline says why)
        log.warning("history-newest reader: %s's inventory could not be read: %s",
                    getattr(ref, "name", ref), exc)
        return None


def newest(ref, devices) -> dict:
    """The timeline History opens on, for *ref* with *devices* (`members`), as JSON holds it."""
    from modules import history_sources as HS
    h = HS.timeline(ref, since_days=SINCE, limit=HS.DEFAULT_LIMIT, members=devices)
    # As stored: a value the store cannot hold (a tuple, a set) is drawn as its JSON form, the
    # same every read, so the held rows equal the rows the page would compute.
    return json.loads(json.dumps(h, default=_as_json))


def _as_json(o):
    return sorted(o) if isinstance(o, (set, frozenset)) else str(o)


def _lists() -> list:
    from modules.device import get_device_lists
    return [e.get("name") or "" for e in get_device_lists() if e.get("name")]


def read(previous=None, clock=None, population=None, timeline=None) -> dict:
    """``{"networks": {network id: {"h", "members", "at", "error"}}}``: each network's newest
    rows (`newest`), its devices, when, and why its newest read failed (its last rows kept,
    said). Raises when every network failed, so the failure is the reader's own row.
    *timeline* stands in for `newest` (tests)."""
    from modules.nsot import listref

    if previous is None:
        got = reader_job.read_cached(NAME)
        previous = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    before = previous.get("networks") or {}
    networks, failed = {}, []
    for name in (population or _lists)():
        # Keyed by the network's one id (C1903), never its display name.
        if not listref.exists(name):
            log.warning("history-newest reader: no network answers to %s now: not read", name)
            continue
        now = (clock or time.time)()
        try:
            ref = listref.resolve(name)
            devices = members(ref)
            networks[listref.network_id(name)] = {
                "h": (timeline or newest)(ref, devices), "members": devices, "at": _iso(now),
                "error": ""}
        except Exception as exc:                      # noqa: BLE001 (kept, said, never alone)
            log.warning("history-newest reader: %s's timeline could not be read: %s", name, exc)
            kept = listref.keyed(before, name) or {}
            networks[listref.network_id(name)] = dict(kept,
                                                      error=f"{type(exc).__name__}: {exc}")
            failed.append(f"{name}: {type(exc).__name__}: {exc}")
    if networks and len(failed) == len(networks):
        raise RuntimeError("no network's timeline could be read: " + "; ".join(failed))
    return {"networks": networks}


def _moved(previous, value) -> bool:
    """Announce when what the card draws moves: a network's rows, their count, the stores it
    could not read, its devices or its error (never only a read's time)."""
    def drawn(v):
        # As JSON with sorted keys: the stored previous value was written that way.
        return json.dumps({n: [x.get("error", ""), x.get("members"), x.get("h")]
                           for n, x in ((v or {}).get("networks") or {}).items()},
                          sort_keys=True, default=str)
    return drawn(previous) != drawn(value)


def held(ref) -> dict:
    """*ref*'s newest rows as this reader last stored them, never read here: ``{"h",
    "members", "at", "why"}``, *h* None when nothing is held for the network yet, *why* saying
    which (not read yet, the store unreadable, its read failed with nothing kept); rows whose
    newest read failed are kept, *why* naming the failure."""
    from modules.nsot import listref

    got = reader_job.read_cached(NAME)
    stored = got.get("doc") or {}
    value = (stored.get("last_good") or {}).get("value") or {}
    attempt = stored.get("last_attempt") or {}
    failed = (f"the history-newest reader's newest read failed: "
              f"{attempt.get('error') or 'no reason given'}" if attempt.get("ok") is False
              else "")
    try:
        net = listref.keyed(value.get("networks") or {}, ref.name) or {}
    except listref.UnknownList as exc:
        return {"h": None, "members": None, "at": "", "why": str(exc)}
    if not isinstance(net.get("h"), dict):
        why = (got.get("why") if got.get("state") == "unreadable" else "") or (
            net.get("error") or failed
            or f"the history-newest reader has not read {ref.name}'s timeline yet")
        return {"h": None, "members": None, "at": "", "why": why}
    return {"h": net["h"], "members": net.get("members"), "at": net.get("at", ""),
            "why": net.get("error") or failed}


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="each network's newest records over the last 7 days, History's timeline as it opens",
    endpoints=("each network's timeline (history_sources.timeline), its Since window 7 days: "
               "the config repository's git log, the deploy receipts, the record of AI calls, "
               "and every other store the timeline reads",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("as Activity's bars, 300 s: an operation's record wakes it at once "
                    "(reader_wakes); five minutes bounds how long a record made outside "
                    "Mercury, a commit pushed to the repository, waits"),
    read=read,
    # The key History's timeline card redraws on for the rows it holds (`_history_timeline`).
    invalidates=("history_newest",),
    remedy="Read the error above: it names the network and the store that could not be read",
    window="the last 7 days of each network's timeline",
    announce_if=_moved,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
