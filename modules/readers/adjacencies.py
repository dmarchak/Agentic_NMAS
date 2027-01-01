"""Is every routing adjacency committed intent implies UP, fleet-wide? A reader
job (register C38's second consumer, after the device page's Neighbours tab).

**One implementation, two consumers** (the operator, 2026-09-29): the
expected set and the comparison are `modules/neighbours`, exactly what the tab
draws; this reader runs it over every list's inventory so Needs attention can
say "OSPF between r3 and r4 is down" without a page doing fleet work per
request. It reads PROMETHEUS (four instant queries for the whole fleet) and
committed intent (two git calls per list), never a device.

**The tab draws what it stores** (C3166's slice 3, the operator's plan, 2026-11-12:
"Neighbours: from the adjacencies reader"): each device's whole view (`views`), so
opening the Neighbours tab asks Prometheus nothing (`neighbours.held_view`), and draws
when it was read. A failed read keeps the last good views (rule 3), said on the tab.

**A link is one row, named by its pair** (C38's point: an adjacency names a
PAIR, so one link failure would otherwise fire two rows): both sides'
reports sit on the one row. A peer outside management is its own row, seen
from one side.

**Down during a deploy is normal**, so a failure becomes a row only once it
has held for `PERSIST_READS` consecutive reads (each a minute apart, the
routing jobs' scrape interval since 2026-10-01): a settle window passes, a
broken link stays. Its `since` is the first read that saw it, carried across
reads.
"""

import logging
import os
import time

from modules import reader_job

log = logging.getLogger(__name__)

INTERVAL_SECONDS = 60
#: Two reads a minute apart: longer than a scrape interval, so one stale
#: sample cannot raise a row alone.
PERSIST_READS = 2


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def prometheus_all(list_name: str = "") -> tuple:
    """``(configured, {device: {metric: rows}}, {device: {job: 0|1}})`` for
    the whole fleet. Raises when Prometheus is configured and cannot be read,
    so the failure is a job-health row, never "every adjacency up"."""
    from modules.integrations.prometheus import PrometheusIntegration
    from modules.neighbours import SERIES, query, rows_of

    prom = PrometheusIntegration(list_name=list_name) if list_name else PrometheusIntegration()
    if not prom.is_configured():
        return False, {}, {}
    results, up = {}, {}
    for metric in [m for _j, m in SERIES.values()] + ["up"]:
        r = prom._get("api/v1/query", query=query(metric))
        if not r.get("ok"):
            # Rule 14 (C2587): nothing answered is waited out; an error is Prometheus answering.
            raise reader_job.ask_failed(
                f"Prometheus could not be asked for {metric}: {r.get('error')}", r)
        for row in rows_of(metric, (r["response"].json().get("data") or {}).get("result") or []):
            dev = (row.get("metric") or {}).get("device")
            if not dev:
                continue
            if metric == "up":
                try:
                    up.setdefault(dev, {})[row["metric"]["job"]] = int(float(row["value"][1]))
                except (KeyError, ValueError, IndexError, TypeError):
                    pass
            else:
                results.setdefault(dev, {}).setdefault(metric, []).append(row)
    return True, results, up


def lists() -> list:
    """``[(list name, ListRef, [hostname])]`` for every registered list."""
    from modules.config import list_data_path
    from modules.device import get_device_lists, load_saved_devices
    from modules.nsot import listref

    out = []
    for entry in get_device_lists():
        name = entry.get("name") or ""
        path = os.path.join(list_data_path(name), "devices.csv")
        hosts = [d.get("hostname") for d in load_saved_devices(path) if d.get("hostname")]
        out.append((name, listref.resolve(name), hosts))
    return out


def _key(list_name: str, host: str, row: dict) -> str:
    if row.get("managed") and row.get("peer"):
        a, b = sorted((host, row["peer"]))
        return f"{list_name}|{row['proto']}|{a}|{b}|{row.get('network', '')}"
    return f"{list_name}|{row['proto']}|{host}|{row.get('address', '')}"


#: What the Neighbours tab draws of a device's view (templates/v2/_neighbours.html), and so
#: all a stored view carries (CLAUDE.md: every carried field is drawn): each protocol's words,
#: why, as-of and whether it is measured, and which protocol it is (RIP's and RIPng's words
#: are their State's hover, C3404), its rows; each row's peer, address, router id, via, state,
#: words and times, and a RIP neighbour's aging and its age (C3404); the two counts the tab's
#: head sentence adds up.
VIEW_PROTOCOL_KEYS = ("proto", "words", "why", "as_of", "measured")
VIEW_ROW_KEYS = ("managed", "peer", "address", "rid", "via", "state", "words", "as_of",
                 "at_iso", "aging", "age_words")
#: The counts each stored view carries: what the Neighbours tab draws (those not up) and the
#: device header's Neighbours tile (``up`` beside them, `device_health._neighbours`). Without
#: ``up`` every device's tile read "0 up" beside "every check passes" (the browser walk of
#: 2027-01-01, r2; measured on the host: no stored view held ``up``).
VIEW_COUNTS = ("up", "down", "not_seen")


def _drawn_view(protocols: list, no_intent: bool, err: str) -> dict:
    """A device's view as the tab draws it, from the comparison's *protocols* (RIP's
    included), copied: the comparison itself is read again below for the states and rows."""
    return {"protocols": [dict({k: p[k] for k in VIEW_PROTOCOL_KEYS if k in p},
                               rows=[{k: r[k] for k in VIEW_ROW_KEYS if k in r}
                                     for r in p["rows"]])
                          for p in protocols],
            "no_intent": no_intent, "errors": [err] if err else [],
            "counts": {s: sum(1 for p in protocols for r in p["rows"] if r["state"] == s)
                       for s in VIEW_COUNTS}}


def read(previous=None, clock=None, source=None, population=None, rip=None) -> dict:
    from modules.neighbours import committed_intents, compare

    if previous is None:
        got = reader_job.read_cached("adjacencies")
        previous = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    # P.8 step 5: every network's Prometheus, once per configuration, merged by device.
    from modules import integration_groups as IG

    configured, results, up = (source or (lambda: IG.merged("prometheus", prometheus_all,
                                                            width=3)))()
    # RIP and RIPng, which Prometheus does not measure, from the RIP reader's stored answer
    # through the Neighbours tab's own code (C735's item 4, the operator's overnight list): read
    # whether or not Prometheus is configured.
    from modules.neighbours import rip_protocols
    rip_lists, rip_error = (rip or _rip_answer)()
    now = (clock or time.time)()
    seen, unmeasured, errors, checked, devices = {}, [], [], 0, 0
    # C1450: each device's state per protocol intent runs on it, ``{"<list>:<host>": {proto:
    # "up"|"down"|"unknown"}}``: up when every row it judged is up, down when any is down or not
    # seen, unknown when it was not measured. A deploy's "declared and not up" clears on it.
    states = {}
    # C3166 (slice 3): each device's whole Neighbours view, ``{"<list>:<host>": {"protocols",
    # "counts", "no_intent", "errors"}}``, exactly what the tab draws, so the tab reads it and
    # asks Prometheus nothing on a page load (`neighbours.held_view`).
    views = {}
    for list_name, ref, hosts in (population or lists)():
        intents, err = committed_intents(ref.repo_dir)
        if err:
            errors.append(f"{list_name}: {err}")
        rip = rip_lists.get(list_name) or {}
        for host in hosts:
            devices += 1
            view = compare(intents, host, results.get(host, {}), up.get(host, {}), now=now) \
                if configured else {"protocols": []}
            view["protocols"] = list(view["protocols"]) + rip_protocols(
                intents, host, rip, rip_error)
            views[f"{list_name}:{host}"] = _drawn_view(view["protocols"],
                                                       no_intent=host not in intents, err=err)
            for p in view["protocols"]:
                kinds = {r["state"] for r in p["rows"]}
                states.setdefault(f"{list_name}:{host}", {})[p.get("proto") or p["words"]] = (
                    "down" if kinds & {"down", "not_seen"} else
                    "up" if p["measured"] and "up" in kinds and "unknown" not in kinds else
                    "unknown")
                if not p["measured"] and any(r["state"] == "unknown" for r in p["rows"]):
                    unmeasured.append({"list": list_name, "device": host, "protocol": p["words"],
                                       "why": p["why"]})
                for r in p["rows"]:
                    if r["state"] in ("up", "down", "not_seen"):
                        checked += 1
                    if r["state"] not in ("down", "not_seen"):
                        continue
                    k = _key(list_name, host, r)
                    e = seen.setdefault(k, {"list": list_name, "protocol": p["words"],
                                            "devices": [], "managed": bool(r.get("managed")),
                                            "network": r.get("network", ""), "sides": [],
                                            "source": p.get("source", "prometheus")})
                    if p.get("source") == "reader":
                        # The RIP reader's read this side was judged on: a read counts once.
                        e["read_at"] = max(e.get("read_at", ""), r.get("at_iso", ""))
                    if host not in e["devices"]:
                        e["devices"].append(host)
                    if r.get("managed") and r.get("peer") and r["peer"] not in e["devices"]:
                        e["devices"].append(r["peer"])
                    e["sides"].append({"device": host, "via": r.get("via", ""),
                                       "address": r.get("address", ""), "state": r["state"],
                                       "words": r.get("words", ""),
                                       # The last good value, never drawn as now (C690).
                                       "as_of": r.get("as_of", "")})
    prev = previous.get("adjacencies") or {}
    for k, e in seen.items():
        before = prev.get(k) or {}
        if e["source"] == "reader":
            # Two RIP READS, not two of this reader's minutes: the RIP reader reads every five
            # minutes, so a minute-apart re-read of the same answer is not a second look.
            fresh = e.get("read_at", "") != before.get("read_at", "")
            e["reads"] = int(before.get("reads") or 0) + (1 if fresh or not before else 0)
        else:
            e["reads"] = int(before.get("reads") or 0) + 1
        e["since"] = before.get("since") or _iso(now)
        e["devices"] = sorted(e["devices"])
    return {"configured": configured, "adjacencies": seen, "unmeasured": unmeasured,
            "errors": errors, "checked": checked, "devices": devices, "states": states,
            "views": views}


def _rip_answer() -> tuple:
    """The RIP reader's answer while current (`topology_graph.rip_answer`)."""
    from modules.readers.topology_graph import rip_answer
    return rip_answer()


READER = reader_job.register(reader_job.Reader(
    name="adjacencies",
    what="whether every routing adjacency committed intent implies is up",
    endpoints=("Prometheus: GET /api/v1/query for ospfNbrState, ospfv3NbrState, "
               "cbgpPeer2State and up{job=~\"ospf|ospfv3|bgp\"} (the whole fleet)",
               "this host: each list's committed host_vars at HEAD",
               "this host: the RIP reader's stored answer (RIP and RIPng, which Prometheus "
               "does not measure)"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the routing jobs' scrape interval (60 s since 2026-10-01): a faster read "
                    "would only re-read the same sample, and a failure is raised after "
                    f"{PERSIST_READS} reads, so a deploy's settle window passes first"),
    dependency=reader_job.PROMETHEUS,
    read=read,
    invalidates=("adjacencies",),
    remedy="Read the error above: it names what Prometheus or the repository answered",
    window="Prometheus's last sample of each device's routing tables",
))
