"""C92: device reachability as a reader job, the sixth instance of
modules/reader_job.py.

**What it replaces.** The online dot was ONE probe, five seconds old at best,
and a single miss drew "offline" (C92, the operator, 2026-09-27). Measured over
106 hours of the host's own transition log: 2,946 offline runs, and 93% of
them ended at the very next probe. Worse, r2's dot went offline right after a
restore changed its core link: noisy in a way indistinguishable from the
failure people fear most, at the moment they most expect it.

**What it keeps, per device:** the last result, WHICH probe answered (ICMP from
the NMAS, or a TCP connection to port 22; on the deployment host ICMP is not
permitted for the service's user, so the honest claim there is the TCP one),
when it was checked, the consecutive-miss count, since when the current state
has held, and the threshold it was judged against. "Answering" means fewer
consecutive misses than the threshold; one miss is "missed a probe", never
"offline".

**One owner for the answer every consumer already reads.** `STATUS` is the
dict the app has always handed to the dot, Refresh Hostnames, Auto-Create,
the topology link reads, the agent's device context and the NetBox sync (as
`device_status_cache`). The reader keeps it current, so each of those now
acts on the thresholded answer without being edited.

**The population is every list's inventory**, not only the active list's: a
device on another list, or a NetBox-sourced list with no CSV, was never
probed and drew as offline (§14).

**Announcing** (rule 9, with the keepalive this reader needed): the value
moves every cycle (a probe time), so it announces when who is answering
CHANGES, and at least once a minute regardless, so a page never mistakes the
reader's silence for nothing having changed.
"""

import ipaddress
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor

from modules import reader_job

log = logging.getLogger(__name__)

INTERVAL_SECONDS = 5
KEEPALIVE_SECONDS = 60

#: address -> answering (bool): the dict every consumer already reads.
STATUS: dict = {}

CLAIM_ICMP = "answered ICMP from Mercury within 2 s"
CLAIM_TCP = "accepted a TCP connection on port 22 within 2 s"
CLAIM_NONE = "answered neither ICMP nor TCP 22 within 2 s each"


def miss_threshold(list_name: str = "", hostname: str = "") -> int:
    """How many consecutive misses before a device is "not answering".

    THE ONE PLACE this is decided, so P.8 (per-list settings) can make it per
    network without the reader changing: the operator's own example of a
    per-network value (another fleet converges and answers differently).

    3, from C92's measurement of the host's transition log (106 h, 2026-09-23
    to 09-27): offline runs fall from 2,946 at one miss to 195 at two and 99
    at three; genuine outages run past 60 s, several devices at once. At a 5 s
    cycle, 3 misses name a real outage within about 15 s.
    """
    return 3


def probe(ip: str, ping=None, connect=None) -> tuple:
    """(answered, claim). The claim says which probe answered: ICMP first, then a TCP
    connection to port 22. *ping* and *connect* are the transports (ping3's `ping` and
    `socket.create_connection` when None, looked up at the call), so a test stands a device's
    answers in for the network."""
    try:
        if ping is None:
            from ping3 import ping
        response = ping(ip, timeout=2, unit="ms")
        if response and response > 0:
            return True, CLAIM_ICMP
    except Exception:                                   # noqa: BLE001
        log.debug("reachability: ICMP to %s not possible or failed", ip, exc_info=True)
    import socket
    connect = connect or socket.create_connection
    try:
        with connect((ip, 22), timeout=2):
            return True, CLAIM_TCP
    except Exception:                                   # noqa: BLE001
        return False, CLAIM_NONE


def population() -> list:
    """[(address, hostname, list)] across every registered list, one entry
    per address (a device on two lists is probed once)."""
    from modules.config import list_data_path
    from modules.device import get_device_lists, load_saved_devices

    out, seen = [], set()
    for entry in get_device_lists():
        path = os.path.join(list_data_path(entry.get("name") or ""), "devices.csv")
        try:
            devices = load_saved_devices(path)
        except Exception as exc:                        # noqa: BLE001
            log.error("reachability: list %s could not be read: %s", entry.get("name"), exc)
            continue
        for d in devices:
            ip = (d.get("ip") or "").strip()
            try:
                addr = ipaddress.ip_address(ip)
            except ValueError:
                continue
            if addr.is_unspecified or addr.is_multicast or ip in seen:
                continue
            seen.add(ip)
            out.append((ip, d.get("hostname") or "", entry.get("name") or ""))
    return out


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


#: The availability ring each device's row carries (the UX fork's step 5d, C4452): the last
#: `RING_HOURS` hours, for Home's 24 h strip. Carried from the previous value as `since` and
#: the last outage are, so no store of its own.
RING_HOURS = 24
RING_KEYS = ("n", "missed", "down")


def _token(n: int, missed: int, down: int) -> str:
    return str(n) if not (missed or down) else f"{n}.{missed}.{down}"


def _ring_counts(prev, hour: int):
    """*prev*'s hours as `RING_HOURS` ``[n, missed, down]``, oldest first, moved on to *hour*
    (older hours shifted out, new ones zero), or None when *prev* is not a ring this can read
    (absent, malformed, or ahead of *hour*)."""
    if not isinstance(prev, dict) or not isinstance(prev.get("cells"), str):
        return None
    try:
        shift = (hour - int(prev.get("hour"))) // 3600
        counts = []
        for tok in prev["cells"].split():
            parts = [int(p) for p in tok.split(".")]
            if len(parts) == 1:
                parts += [0, 0]
            if len(parts) != 3 or min(parts) < 0:
                return None
            counts.append(parts)
    except (TypeError, ValueError):
        return None
    if shift < 0 or len(counts) != RING_HOURS:
        return None
    shift = min(shift, RING_HOURS)
    return counts[shift:] + [[0, 0, 0] for _ in range(shift)]


def ring(prev, now: float, answered: bool, answering: bool) -> dict:
    """*prev* (a row's ``hours``: ``{"hour": <the current hour's start, epoch>, "cells": "<one
    token an hour, oldest first>"}``) moved on to *now*'s hour with this probe counted in it.
    A token is the hour's probes, ``n``, or ``n.missed.down`` when any went unanswered
    (*missed*) or was made while the device was not answering, past its miss threshold
    (*down*). One string, not a bucket per hour or three lists: the reader writes its value
    every cycle, one line per JSON element, so a bucket per hour added 1.2 KB a device even
    written compactly and three lists 0.7 KB; the string adds 0.13 KB, 0.25 KB with a miss in
    every hour (measured 2026-12-04: at 900 devices the value is 333 KiB as written today,
    about 445 KiB with this ring and nothing missed, 553 KiB with a miss in every hour). A ring
    it cannot read starts again, never raised on."""
    hour = int(now // 3600) * 3600
    counts = _ring_counts(prev, hour) or [[0, 0, 0] for _ in range(RING_HOURS)]
    last = counts[-1]
    last[0] += 1
    last[1] += 0 if answered else 1
    last[2] += 0 if answering else 1
    return {"hour": hour, "cells": " ".join(_token(*c) for c in counts)}


def path_rings(previous: dict, devices: dict, now: float) -> dict:
    """C4503: per network of two devices or more, a ring (`ring`) of this reader's cycles in
    which NO device of it answered (*missed*) or every one was past its miss threshold
    (*down*): a drop every device shares in the same probe is the path from Mercury to them
    (the lab's management path runs through one switch, C93), or every device at once, never
    each device's own (on 2026-12-07 and 08 ten devices drew red for three 6-second drops, all
    ten in the same second). *previous* is the last value's ``paths``. A network of one device
    has no ring: one device cannot tell its own drop from its path's."""
    by_net: dict = {}
    for d in devices.values():
        by_net.setdefault(d.get("list") or "", []).append(d)
    out = {}
    for net, ds in by_net.items():
        if len(ds) < 2:
            continue
        none_answered = all(d.get("last_result") == "missed" for d in ds)
        none_answering = not any(d.get("answering") for d in ds)
        out[net] = ring((previous or {}).get(net), now, not none_answered, not none_answering)
    return out


def own(bucket, path) -> dict:
    """One device's hour *bucket* without the probes its network's *path* bucket counts as no
    device answering (C4503): ``missed`` and ``down`` its own, and ``shared_missed`` and
    ``shared_down`` the shared ones taken out, present only when any were. A shared cycle
    counts in every device's ring the same cycle, so the subtraction is exact for a device
    probed all hour; one added mid-hour is floored at none of its own."""
    b = dict(bucket or {})
    p = path or {}
    sm = min(int(p.get("missed") or 0), int(b.get("missed") or 0))
    sd = min(int(p.get("down") or 0), int(b.get("down") or 0))
    if not int(b.get("n") or 0) or not (sm or sd):
        return b
    return dict(b, missed=int(b["missed"]) - sm, down=int(b.get("down") or 0) - sd,
                shared_missed=sm, shared_down=sd)


def hours_at(hours, now: float, path=None) -> list:
    """*hours* (a row's ring) as `RING_HOURS` buckets ``{"n", "missed", "down"}`` ending at
    *now*'s hour, oldest first: an hour the ring does not reach (the reader stopped, or the
    device is new) is an empty bucket, never carried from another hour. With *path*, the
    device's network's ring (`path_rings`), each bucket is the device's `own`."""
    counts = _ring_counts(hours, int(now // 3600) * 3600)
    if counts is None:
        return [{} for _ in range(RING_HOURS)]
    out = [dict(zip(RING_KEYS, c)) for c in counts]
    if path is None:
        return out
    return [own(b, q) for b, q in zip(out, hours_at(path, now))]


def read(probe_fn=None, targets=None, previous=None, clock=time.time,
         previous_paths=None) -> dict:
    probe_fn = probe_fn or probe
    targets = population() if targets is None else targets
    if previous is None:
        got = reader_job.read_cached("reachability")
        last = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
        previous = last.get("devices") or {}
        previous_paths = last.get("paths") if previous_paths is None else previous_paths
    now = clock()
    results = {}
    if targets:
        with ThreadPoolExecutor(max_workers=min(20, len(targets))) as pool:
            futures = {ip: pool.submit(probe_fn, ip) for ip, _, _ in targets}
            for ip, fut in futures.items():
                try:
                    results[ip] = fut.result()
                except Exception as exc:                # noqa: BLE001
                    results[ip] = (False, f"the probe raised {type(exc).__name__}")
    devices = {}
    for ip, hostname, list_name in targets:
        answered, claim = results.get(ip, (False, CLAIM_NONE))
        prev = previous.get(ip) or {}
        misses = 0 if answered else int(prev.get("consecutive_misses") or 0) + 1
        threshold = miss_threshold(list_name, hostname)
        answering = misses < threshold
        held = prev and prev.get("answering") == answering and prev.get("since")
        # The last OUTAGE this reader SAW, kept while the device keeps
        # answering: a check that failed during a boot says so from it. Only a
        # transition it watched counts, so the first probe after the app
        # starts never reads as a device coming back.
        if prev and prev.get("answering") is False and answering:
            outage = {"down_from": prev.get("since"), "back_at": _iso(now)}
        elif prev and answering and prev.get("answering"):
            outage = {"down_from": prev.get("down_from"), "back_at": prev.get("back_at")}
        else:
            outage = {"down_from": None, "back_at": None}
        devices[ip] = {"address": ip, "hostname": hostname, "list": list_name,
                       "answering": answering, "last_result": "answered" if answered else "missed",
                       "claim": claim, "checked_at": _iso(now), "consecutive_misses": misses,
                       "threshold": threshold, "since": held or _iso(now), **outage,
                       "hours": ring(prev.get("hours"), now, answered, answering)}
        if prev and prev.get("answering") != answering:
            # The transition log C92 was measured from keeps its shape.
            log.info("reachability: %s (%s) answering=%s after %d miss(es)",
                     ip, hostname, answering, misses)
    # Update the shared dict in place, key by key: consumers read it from
    # other threads, and a clear-then-fill would show every device as
    # unknown for a moment.
    for ip, d in devices.items():
        STATUS[ip] = d["answering"]
    for ip in [k for k in STATUS if k not in devices]:
        STATUS.pop(ip, None)
    counts = {"answering": sum(1 for d in devices.values() if d["answering"]),
              "not_answering": sum(1 for d in devices.values() if not d["answering"]),
              "missed_last_probe": sum(1 for d in devices.values()
                                       if d["last_result"] == "missed")}
    # C4503: a new key beside `devices`, so the release before this one reads every device's
    # ring as it did and ignores this one (expand, then contract).
    return {"devices": devices, "counts": counts,
            "paths": path_rings(previous_paths, devices, now)}


#: How long after a device answered again a failed check is still read as the
#: boot's: SSH answers last in a vIOS boot (its emulator types the whole startup
#: config into the console first, which on s3 ran to its 900 s bound, C93).
#: Twice that bound, so a slow boot is still said; a later failure is not.
BOOT_TAIL_SECONDS = 1800


def _epoch(text):
    import calendar
    try:
        return float(calendar.timegm(time.strptime(str(text)[:19], "%Y-%m-%dT%H:%M:%S")))
    except (TypeError, ValueError):
        return None


def outage_words(hostname: str, at: float, value: dict = None, now: float = None) -> str:
    """Words for a check that could not read *hostname* at *at* (epoch), from
    what this reader SAW (the operator, 2026-10-01: drift's and the startup
    check's "could not be checked" during the redeploy, when this reader knew
    the device was not answering). ``""`` when nothing it saw explains it."""
    if value is None:
        got = reader_job.read_cached("reachability")
        value = (((got.get("doc") or {}).get("last_good") or {}).get("value")) or {}
    now = time.time() if now is None else now
    d = next((x for x in (value.get("devices") or {}).values()
              if x.get("hostname") == hostname), None)
    if not d:
        return ""
    # Each time is the instant (C3290): Needs attention draws it in the viewer's zone, with its
    # date when it is not today there.
    if not d.get("answering"):
        since = _epoch(d.get("since"))
        if since is None:
            return ""
        return (f"not answering SSH yet: {hostname} has not answered Mercury since "
                f"{_iso(since)} ({int((now - since) // 60)} min)")
    down, back = _epoch(d.get("down_from")), _epoch(d.get("back_at"))
    if down is None or back is None or not down - 300 <= at <= back + BOOT_TAIL_SECONDS:
        return ""
    return (f"not answering SSH yet: {hostname} did not answer Mercury from {_iso(down)} to "
            f"{_iso(back)} and this ran at {_iso(at)}, while it was still coming up "
            "(SSH answers last in a boot)")


#: How many probes made while a device was not answering turn its hour red ("down") on the
#: strip: a minute of them, at `INTERVAL_SECONDS`. C92's measurement (106 h of the host's
#: transition log): genuine outages run past 60 s, several devices at once. A shorter drop is
#: drawn amber with its length in words (C4503: on 2026-12-07 and 08, ten devices drew red for
#: three 6-second drops, the red of an hour-long outage).
DOWN_CELL_PROBES = 60 // INTERVAL_SECONDS


def cell(bucket) -> str:
    """One hour's cell on Home's strip: ``down`` if the device was not answering for at least
    `DOWN_CELL_PROBES` of its probes, ``missed`` if any probe went unanswered (a shorter drop
    included), ``ok`` if every one answered, ``""`` for an hour with no probe."""
    b = bucket or {}
    if not int(b.get("n") or 0):
        return ""
    if int(b.get("down") or 0) >= DOWN_CELL_PROBES:
        return "down"
    return "missed" if int(b.get("missed") or 0) else "ok"


def changed(previous: dict, value: dict) -> bool:
    """Who is answering changed (the announcement's trigger). Home's strip draws its hour
    cells from the same value; a cell turning amber on a missed probe, or a new hour, is
    redrawn at the next keepalive (within `KEEPALIVE_SECONDS`), an hour-wide cell late by at
    most a minute, rather than an announcement per device per missed probe."""
    before = {ip: d.get("answering") for ip, d in ((previous or {}).get("devices") or {}).items()}
    after = {ip: d.get("answering") for ip, d in ((value or {}).get("devices") or {}).items()}
    return before != after


READER = reader_job.register(reader_job.Reader(
    name="reachability",
    what="whether each device answers Mercury, judged over consecutive probes",
    endpoints=("ICMP, then TCP 22, to each device's management address",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the dot's own 5 s cycle, kept; a state change is judged over "
                    "consecutive probes (the threshold from a 106 h measurement of the "
                    "probes)"),
    read=read,
    invalidates=("reachability",),
    remedy="Read the error above: it names what the probe cycle could not do",
    window="the last probe of each device, with the misses counted since its last answer",
    announce_if=changed,
    announce_at_least_every=KEEPALIVE_SECONDS,
))
