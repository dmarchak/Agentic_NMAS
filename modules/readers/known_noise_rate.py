"""The rate of each classified message, per device and interface, per UTC day (C4570's first
piece; C534's section 4, approved by the operator 2026-10-06).

A classification (`modules.known_noise`) stops a message opening incidents, so a quirk that
starts accelerating would otherwise go unseen. The board's section 4: the classified summary
shows the RATE (today's count against the median of the 7 days before), and a device and
interface well above its median raises ONE Warning row per UTC day ("%LINK-2-INTVULN on edge1
GigabitEthernet0/2: 9 today, 7-day median 0"). "Well above" is more than 3 times the median AND
at least 5 more; on the classification's own day the lines before it was made are not counted,
so classifying never raises its own row.

**Why a reader.** The counts are Loki's, and no page waits on Loki (C3166): this reads each
classified message's lines per UTC day once, keeps the past days, and re-reads only today (and
the day that was today at the previous read, whose end it had not seen: C1816's lesson).

**What is kept, per Loki configuration** (P.8): ``mnemonics``, each classified message's days,
``{mnemonic: {day: {device: {interface: n}}}}`` ("" is a line naming no interface), for today
and the ``DAYS`` days before it; ``before``, on a classification's own day, the lines of its
message counted from 00:00 UTC to the moment it was made, keyed ``<mnemonic>@<at>``. The
classifications are read from every network's records (one Loki can serve several); the
Needs attention source judges each network's own (`judge`).
"""

import logging
import statistics
import time

from modules import reader_job

log = logging.getLogger(__name__)

READER_NAME = "known-noise-rate"
#: The median is of the 7 UTC days before today (the board's section 4).
DAYS = 7
#: More than this many times the median AND at least MORE_BY more (section 4, approved).
TIMES = 3
MORE_BY = 5
#: A filtered count of one message took well under a second on the lab's Loki (a day's whole
#: count by device and mnemonic took 0.45 s, 2026-10-10, `logs_summary`); five minutes is the
#: Logs view's own cadence, and a rate judged per UTC day needs no faster.
INTERVAL_SECONDS = 300
KEEPALIVE_SECONDS = 1800
#: An interface a line names, as `known_noise` reads it (RE2: no lookarounds), the label `ifc`.
IFACE = (r"\b(?P<ifc>(?:[A-Z][A-Za-z-]*Ethernet|Port-channel|Vlan|Loopback|Tunnel|Serial)"
         r"\d+(?:/\d+)*(?:\.\d+)?)\b")


def _day(ts: float) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def _epoch(iso: str) -> float:
    import calendar
    try:
        return float(calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return 0.0


def count_query(mnemonic: str, seconds: int, loki=None) -> str:
    """*mnemonic*'s lines in the *seconds* before the query's time, by device and interface.
    The mnemonic is one of `known_noise.MNEMONIC`'s shape (letters, digits, ``_`` and ``-``),
    so it is one token in the query."""
    from modules import device_logs
    from modules.readers.logs_summary import _job
    return (f'sum by (dev, ifc) (count_over_time({{{_job(loki)}}} |= "%{mnemonic}:" | regexp '
            f'`{device_logs.LOGQL_FIELDS}` | mn="%{mnemonic}" | regexp `{IFACE}` '
            f'[{int(seconds)}s]))')


def counts(answer: list) -> dict:
    """``{device: {interface: n}}`` from a count query's result ("" for no interface)."""
    out = {}
    for row in answer or []:
        m = row.get("metric") or {}
        try:
            n = int(float(row["value"][1]))
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        if not m.get("dev") or not n:
            continue
        ifc = m.get("ifc") or ""
        out.setdefault(m["dev"], {})[ifc] = out.get(m["dev"], {}).get(ifc, 0) + n
    return out


def classified() -> dict:
    """Every network's classifications in force, ``{(network, platform, mnemonic): entry}``,
    from the one acknowledgement record. Raises when the record cannot be read (the reader's
    failure, said as its row)."""
    from modules import acknowledgements as A
    from modules import known_noise as KN

    got = A.read()
    if got["state"] == "unreadable":
        raise RuntimeError(f"the acknowledgement record could not be read: "
                           f"{got.get('error') or 'unreadable'}")
    out = {}
    for r in got["rows"] or []:
        row = str(r.get("row") or "")
        if r.get("kind") != KN.KIND or not row.startswith(KN.ROW_PREFIX + ":"):
            continue
        network, platform, mnemonic = row[len(KN.ROW_PREFIX) + 1:].rsplit(":", 2)
        out[(network, platform, mnemonic)] = r
    return out


def read(list_name: str = "", loki=None, clock=time.time, previous=None, held=None) -> dict:
    """One configuration's counts of each classified message, the past days carried forward
    (see the module). *held* is `classified()`'s answer (a test's stand-in)."""
    from modules.readers.logs_summary import _default, _Loki

    loki = loki or _Loki(list_name)
    if not loki.configured():
        return {"configured": False}
    now = clock()
    held = classified() if held is None else held
    if previous is None:
        got = reader_job.read_cached_for(READER_NAME, list_name or _default())
        previous = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    today = _day(now)
    midnight = now - now % 86400
    oldest = _day(midnight - DAYS * 86400)
    partial = previous.get("today")

    def day_counts(mn: str, end: float, seconds: int) -> dict:
        return counts(loki.ask("loki/api/v1/query", query=count_query(mn, seconds, loki),
                               time=str(int(end))))

    mnemonics = {}
    for mn in sorted({k[2] for k in held}):
        kept = {d: v for d, v in ((previous.get("mnemonics") or {}).get(mn) or {}).items()
                if oldest <= d < today and d != partial}
        kept[today] = day_counts(mn, now, max(int(now - midnight), 1))
        for back in range(1, DAYS + 1):
            start = midnight - back * 86400
            if _day(start) not in kept:
                kept[_day(start)] = day_counts(mn, start + 86400, 86400)
        mnemonics[mn] = dict(sorted(kept.items()))
    before = {}
    for (_network, _platform, mn), entry in sorted(held.items()):
        at = entry.get("at") or ""
        key = f"{mn}@{at}"
        if _day(_epoch(at)) != today or key in before:
            continue
        kept = (previous.get("before") or {}).get(key)
        before[key] = kept if kept is not None else (
            day_counts(mn, _epoch(at), max(int(_epoch(at) - midnight), 1)))
    return {"configured": True, "today": today, "mnemonics": mnemonics, "before": before,
            "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            "read_at_ts": now}


def judge(value: dict, records: dict, known: tuple) -> dict:
    """``{"rising": [...], "rates": {(platform, mnemonic): [...]}}`` for one network's
    classifications (*records*: `known_noise.in_force`'s ``records``) from this reader's
    *value*. Each rate is ``{"device", "interface", "today", "median", "rising"}`` for a device
    on the classification's platform (*known*: `platform_facts.facts()`) and an interface its
    lines named today or on any of the 7 days; *rising* when today's count is more than 3
    times the median and at least 5 more, today's count on the classification's own day being
    only the lines after it. Reads nothing."""
    from modules.readers import platform_facts

    today = (value or {}).get("today") or ""
    out = {"rising": [], "rates": {}}
    for (platform, mnemonic), entry in sorted((records or {}).items()):
        days = ((value or {}).get("mnemonics") or {}).get(mnemonic) or {}
        before = ((value or {}).get("before") or {}).get(f"{mnemonic}@{entry.get('at') or ''}")
        rates = []
        devices = sorted({dev for counted in days.values() for dev in counted})
        for dev in devices:
            if platform_facts.measured(dev, known)[0] != platform:
                continue
            ifcs = sorted({i for d in days.values() for i in (d.get(dev) or {})})
            for ifc in ifcs:
                past = [int(((days.get(d) or {}).get(dev) or {}).get(ifc, 0))
                        for d in sorted(days) if d != today][-DAYS:]
                past += [0] * (DAYS - len(past))
                median = statistics.median(past)
                n = int(((days.get(today) or {}).get(dev) or {}).get(ifc, 0))
                n -= int(((before or {}).get(dev) or {}).get(ifc, 0))
                rate = {"device": dev, "interface": ifc, "today": max(n, 0),
                        "median": median, "platform": platform, "mnemonic": mnemonic,
                        "rising": n > TIMES * median and n >= median + MORE_BY,
                        "entry": entry, "after_classified": before is not None}
                rates.append(rate)
                if rate["rising"]:
                    out["rising"].append(rate)
        out["rates"][(platform, mnemonic)] = rates
    return out


def changed(previous, value) -> bool:
    """Announce when a count moved, never for the read's own time."""
    strip = lambda v: {k: x for k, x in (v or {}).items()              # noqa: E731
                       if k not in ("read_at", "read_at_ts")}
    return strip(previous) != strip(value)


READER = reader_job.register(reader_job.Reader(
    name=READER_NAME,
    what=("each message classified as known noise, counted per UTC day by device and interface, "
          "for its rate against the 7-day median"),
    endpoints=("Loki: GET /loki/api/v1/query (each classified message: today, and each of the 7 "
               "days before not yet kept; on a classification's own day, its lines before it was "
               "made, once)",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("a day's whole count by device and mnemonic took 0.45 s on the lab's Loki "
                    "(2026-10-10), one message's filtered count less; five minutes is the Logs "
                    "view's cadence, and the rate is judged per UTC day"),
    read=read,
    # Its own key, never `logs`: the logs-tail announces that every 5 s, and no Needs
    # attention source hears it.
    invalidates=("known_noise_rate",),
    remedy="Read the error above: it names what Loki or the acknowledgement record answered",
    window="each UTC day from 7 days before today to the read",
    per_group=("loki",),
    read_for=lambda list_name: read(list_name=list_name),
    announce_if=changed,
    announce_at_least_every=KEEPALIVE_SECONDS,
    dependency=reader_job.LOKI,
))
