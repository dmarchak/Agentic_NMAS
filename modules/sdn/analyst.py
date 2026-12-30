"""The SDN analyst (Lab 9 B1, C2903; board I of docs/boards/lab9-sdn.html, SDN › Flows' "Analyse
this network"): live state from a network's switches, collected, kept as a snapshot, analysed
by one AI call, each finding checked against the snapshot, and compared with the issues a
person planted.

**The steps** (`STEPS`, each named on the manual's How it works page):
1. **collect** (`start_collection`, `collect_job`): a READ job, never a page view (CLAUDE.md,
   "Enterprise scale"). `closed_loop.collect_threat_data(network, links=True)` through each
   connection's controller driver (the one controller path, its REST): every switch's flows,
   its port counters twice `COLLECT_INTERVAL` apart, its port descriptions (link up or down
   from the LINK_DOWN state bit, C2602), each connection's discovered links, and the hosts
   it learned (`_read_hosts`, kept for B4's trace tool and never in the facts sent). One
   collection at a time per network, across processes (`RUNNING`, refused by name, never
   queued), bounded (`collection_bound_s`) and announced (``sdn``) when it ends.
2. **snapshot** (`build_snapshot`, `save_snapshot`): the collection in the analyst's shape,
   every fact with its evidence id (`ID_KINDS`), masked (`redact.egress_payload`; nothing secret
   is in a flow table, and it is masked anyway), sealed by its sha256 and kept under its own id
   (``snap-<16 hex>``) in the network's folder, so the same snapshot can be analysed again (B4's
   fixed snapshot: HEAL_TO_INTENT 19.13). A link an earlier snapshot discovered and this one
   does not is kept as "not discovered now", since when: the controller forgets a link whose
   LLDP stopped, and a lost redundant link is what the lab plants.
3. **egress**: the classification marking, then the topology and device state classes
   (`egress_classes.sdn_state_allowed`, C2493): flows and port rates are device state, read
   around the switches and hosts (topology), sent only while both are allowed for the network.
4. **ask** (`analyse`): ONE recorded, capped call through the gateway on the task
   ``sdn_analyse`` (its pin, modules/ai/pins/sdn_analyse.json: Haiku 5.5), a person's press
   only. No loop and no retry: an iteration limit of one call (B4 adds the loop). The prompt is
   the snapshot in its stated line form (`facts`) and nothing else: **no planted issue's name,
   evidence or note ever reaches it**.
5. **check** (`check`): the answer parsed strictly (the schema `NetworkAnalysis`, the gateway's
   validation: a malformed answer is refused, named, and nothing of it is used); then in code,
   every finding's evidence ids held to the snapshot's: an id the snapshot does not hold is
   removed, and a finding left citing nothing is dropped; each drop counted and said. Severity
   is the schema's fixed set; lengths are capped (`MAX_*`), a capped text said with "…".
6. **compare** (`marks`): each planted issue (a person's name for it and the evidence it should
   be found by, ids or ``*`` patterns over ids) is found when a kept finding cites an id it
   matches, else missed; "not in the collection" when none of its patterns matches anything the
   snapshot holds; "planted after this analysis" when it was planted after the analysis was
   made (`planted_after`, C2956), neither found nor missed and outside both counts, one rule
   for the page, both downloads and History › Export. Why is a person's note, editable; a
   planted issue's name and evidence are corrected (`edit_planted`) or it is removed
   (`remove_planted`, kept marked removed) by a person, each change appended to the sheet's
   history with who, when, and what it was and is (C2913). The sheet downloads as Markdown or
   CSV (`sheet_markdown`, `sheet_csv`), for the lab's document and B5's false-positive log.

**Check this answer again** (`recheck`; the Lab 9 sitting, 2026-11-10): no AI call. The
record of AI calls keeps each answer's text; a kept analysis's is read again, parsed by the
schema version it was asked under (`SCHEMA_OF`) and held by today's `check` to the same sealed
snapshot. The result is kept on the analysis's record under ``rechecked``, beside the first
check and never over it, and a planted issue is then marked from it everywhere it is marked
(`as_checked`), each surface saying so.

**Evidence ids** reuse the collection's own where it has one: a flow's
``flow:<connection>:<dpid hex>:t<table>:p<priority>:<match digest>`` (`closed_loop.flow_ref`,
stable from one collection to the next) and a port's ``port:<connection>:<dpid hex>:<port>``
(`closed_loop.port_ref`), and add ``drop:`` (a flow with no actions, the rest of its flow id),
``rate:<connection>:<dpid hex>:<port>`` and ``link:<connection>:<dpid>:<port>-<dpid>:<port>``
(its two ends in order). Addresses never appear in an id, so IPv4 and IPv6 matches are alike.

**The store**, per network (`config.list_data_path`): ``sdn_analyst/snapshots/<id>.json``,
``sdn_analyst/analyses/<id>.json``, ``sdn_analyst/latest.json`` (the newest of each, what the
page reads), ``sdn_analyst/planted.json``, ``sdn_analyst/running.json`` and
``sdn_analyst/collections.json`` (C3001: one row per collection Collect now ran, with who
started it and how they were verified, when it ended, the snapshot it kept and how many
switches and flows that holds, or why it kept nothing; History reads it,
`history_sources.sdn_collections`). A page view reads those small files and the snapshot
folder's listing (`kept`: how many are kept) and nothing else; it writes nothing and asks no
controller. The kept snapshots themselves are listed only when a person opens the card's list
(`kept_page`: one page of `KEPT_PAGE`, each file read once and its seal checked).
"""

import csv
import fnmatch
import hashlib
import io
import json
import logging
import os
import re
import threading
import time
import uuid
from enum import Enum
from typing import Annotated, List

from pydantic import Field

from modules.cut import cut
from modules.ai.schemas import StrictModel, register

log = logging.getLogger(__name__)

FEATURE = "sdn_analyse"
#: The prompt version in use: what a person's press asks (`analyse`). Each version's answer
#: schema is `SCHEMA_OF`; a version it holds that is not this one is a candidate, asked only
#: by the evaluation (`ask_snapshot`'s *prompt*; scripts/nmas-sdn-b4-eval ``--prompt N``)
#: until its measurement adopts it (docs/TESTING.md, "AI prompt versions"). **v2** (the Lab 9
#: sitting, 2026-11-10: v1's answer cited each evidence entry as a whole snapshot line) says
#: an evidence item is one id and nothing else, in the prompt and in the schema's own words;
#: `check` cuts an entry to its id under every version.
PROMPT = ("sdn_analyse", 1)
#: The port counters' spacing for a collection's rates (seconds): the loop's own
#: (`loop.SAMPLE_INTERVAL`), within `closed_loop.MIN_INTERVAL` to `MAX_INTERVAL`.
COLLECT_INTERVAL = 5.0
#: Each switch's flows sent at most: the busiest by packets (every drop flow is sent beside
#: them); the rest counted, the snapshot saying it is a subset. Sized so the lab's five
#: switches stay well under the pin's prompt bound (pins/sdn_analyse.json).
FLOWS_PER_SWITCH = 60
#: The answer's bounds, applied in code (`check`).
MAX_FINDINGS = 20
MAX_FINDING_CHARS = 200
MAX_WHY_CHARS = 800
MAX_EVIDENCE = 12
#: Planted issues' bounds (`add_planted`, `set_why`).
MAX_PLANTED = 50
#: What the planted store keeps besides the sheet (C2958): the newest removed issues and the
#: newest history entries. Past either, the oldest go and the store counts them
#: (``dropped``), which `planted` returns and says in words: a lab's sheet is a few dozen
#: presses, so these are reached only past a lab's use.
MAX_REMOVED_KEPT = 200
MAX_HISTORY = 1000
MAX_NAME_CHARS = 120
MAX_PATTERNS = 10
MAX_PATTERN_CHARS = 200
MAX_NOTE_CHARS = 600
#: A planted issue's mark on an analysis made before it was planted (C2956): neither found
#: nor missed, and outside both counts (`planted_after`).
PLANTED_AFTER = "planted after this analysis"
#: The output a call is estimated at for the page's "about $X": the median of the recorded
#: calls (C2918: 45 sdn_analyse calls on Haiku 5.5, 2026-11-11 to 2026-12-01, the Lab 9
#: network's call records; output tokens 763 to 1925, quartiles 1056 and 1438, median 1244).
#: The per-call cap on the mark is the bound.
OUTPUT_TOKENS_ESTIMATE = 1244
#: The evidence id kinds, each with what its line holds.
ID_KINDS = {"port": "a port as its switch describes it: link and admin state, name, speed",
            "rate": "a port's rates over the interval, its drops, its load against its speed",
            "flow": "a flow that forwards or changes traffic",
            "drop": "a flow with no actions, which drops what it matches",
            "link": "a link between two switch ports, discovered by the controller or not now"}
SEVERITIES = ("info", "low", "medium", "high", "critical")
#: OpenFlow's reserved port for the switch's own stack: its LINK_DOWN is the switch's internal
#: port (Open vSwitch reports it down on a bridge with no address), said as such and never
#: counted among the ports down.
LOCAL = "LOCAL"
DIR = "sdn_analyst"
_ID = re.compile(r"^(snap|an)-[0-9a-f]{16}$")
_PLANTED_ID = re.compile(r"^pl-[0-9a-f]{12}$")
STEPS = (
    ("collect", "a read job (never a page view): every switch's flows, its port counters twice "
                f"{COLLECT_INTERVAL:g} s apart, its port descriptions (link up or down from the "
                "LINK_DOWN state), each connection's discovered links and the hosts it learned, "
                "through the controller's driver; one at a time per network, bounded, announced "
                "when done"),
    ("snapshot", "the collection kept as a snapshot under its own id, every fact with its "
                 "evidence id, masked and sealed by its hash, so it can be analysed again; a "
                 "link an earlier snapshot discovered and this one does not is kept as not "
                 "discovered now"),
    ("egress", "flows and port rates are device state, read around the switches and hosts (the "
               "topology class): sent only while both classes are allowed for the network, and "
               "never for a network carrying a classification marking"),
    ("ask", "one recorded, capped AI call through the gateway, a person's press only, with the "
            "snapshot's facts and nothing else (no planted issue reaches it); no retry"),
    ("check", "the answer parsed strictly; every evidence id held to the snapshot's: an id it "
              "does not hold is removed, a finding left citing nothing is dropped, each "
              "counted; severity from a fixed set; lengths capped"),
    ("compare", "each planted issue found when a kept finding cites evidence it names, else "
                "missed, and neither when it was planted after the analysis; its why a "
                "person's note; its name and evidence corrected, or it removed, by a person, "
                "each change kept with what it was; the sheet downloads as Markdown or CSV"),
)


# ───────────────────────────────────────────────────────────────────────────── the schema

class AnalystSeverity(str, Enum):
    info = "info"
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class Finding(StrictModel):
    severity: AnalystSeverity
    finding: str
    why: str
    evidence: List[str]


@register("sdn_analyse", 1)
class NetworkAnalysis(StrictModel):
    findings: List[Finding]


#: What v2's schema says of one evidence item (sent with the request as the item's
#: description). **No pattern:** the gateway removes ``pattern`` from what the provider is sent
#: (`schemas.ANTHROPIC_UNSUPPORTED`), so one here would constrain nothing the model writes and
#: only refuse, whole, an answer `check` can use (an entry cited as a whole line is cut to its
#: id and kept).
EVIDENCE_ITEM_WORDS = ("One evidence id and nothing else: the first word of a fact's line, up "
                       "to its first space, copied exactly. Never the rest of the line.")
EvidenceId = Annotated[str, Field(description=EVIDENCE_ITEM_WORDS)]


class FindingV2(StrictModel):
    # `Finding`, each evidence item described as an id alone (prompt v2). A comment, not a
    # docstring: a model's docstring is its schema's description, which is sent.
    severity: AnalystSeverity
    finding: str
    why: str
    evidence: List[EvidenceId]


@register("sdn_analyse", 2)
class NetworkAnalysisV2(StrictModel):
    findings: List[FindingV2]


#: Each prompt version's answer schema: v1 was written for `NetworkAnalysis`, so an answer
#: recorded under it is read as it was asked (`recheck`).
SCHEMA_OF = {1: NetworkAnalysis, 2: NetworkAnalysisV2}


def asked_as(version: int = None) -> tuple:
    """``((prompt name, version), its answer schema)`` for *version* of the analyst's prompt
    (None: the one in use, `PROMPT`); ValueError names a version `SCHEMA_OF` does not hold."""
    version = PROMPT[1] if version is None else version
    if version not in SCHEMA_OF:
        raise ValueError(f"sdn_analyse has no prompt version {version!r}; it has "
                         f"{', '.join(f'v{v}' for v in sorted(SCHEMA_OF))}")
    return (PROMPT[0], version), SCHEMA_OF[version]


# ───────────────────────────────────────────────────────────────────────────── the store

def _dir(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), DIR)


def _read_json(path: str):
    """``(value, error)``: absent is ``(None, "")``; unreadable says why."""
    if not os.path.exists(path):
        return None, ""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh), ""
    except (OSError, ValueError) as exc:
        return None, f"{os.path.basename(path)}: {type(exc).__name__}: {exc}"


def _write_json(path: str, value) -> None:
    from modules import filestore

    # its folder made by the write, never a deleted network's (`filestore.make_dirs`, C1092)
    filestore.write_atomic(path, json.dumps(value, sort_keys=True, indent=1, default=str))


def _lock(network: str):
    from modules.filestore import PathLock

    return PathLock(lambda: os.path.join(_dir(network), "store"))


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _digest(value: dict) -> str:
    body = {k: v for k, v in value.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                                     default=str).encode("utf-8")).hexdigest()


# ───────────────────────────────────────────────────────────────────────────── evidence ids

def rate_ref(connection: str, dpid_hex: str, port_no) -> str:
    return f"rate:{connection}:{dpid_hex}:{port_no}"


def drop_ref(flow_id: str) -> str:
    """A drop flow's id: ``drop:`` and the rest of its flow id."""
    return "drop:" + flow_id[len("flow:"):] if flow_id.startswith("flow:") else "drop:" + flow_id


def link_ref(connection: str, a: tuple, b: tuple) -> str:
    """A link's id, its two ends ``(dpid hex, port)`` in order, so both directions are one."""
    one, two = sorted([(str(a[0]), str(a[1])), (str(b[0]), str(b[1]))])
    return f"link:{connection}:{one[0]}:{one[1]}-{two[0]}:{two[1]}"


# ───────────────────────────────────────────────────────────────────────────── the snapshot

def _names(network: str) -> dict:
    """Each switch's own name (its ``dp_desc``) by dpid hex, from the SDN reader's stored value
    (a local read; {} when it has none)."""
    from modules import reader_job

    try:
        got = reader_job.read_cached_for("sdn-controllers", network)
    except Exception as exc:                                    # noqa: BLE001 (said, never raised)
        log.info("sdn analyst: the SDN reader's names could not be read (%s)", type(exc).__name__)
        return {}
    value = (((got.get("doc") or {}).get("last_good") or {}).get("value")) or {}
    return {s.get("dpid_hex"): s.get("name") for c in value.get("controllers") or []
            for s in c.get("switches") or [] if s.get("name")}


def _flow_row(f: dict) -> dict:
    return {k: f.get(k) for k in ("id", "table_id", "priority", "cookie", "match", "actions",
                                  "packet_count", "byte_count", "duration_sec", "idle_timeout",
                                  "hard_timeout")}


def build_snapshot(network: str, collected: dict, *, by: str, previous: dict = None,
                   names: dict = None, netbox: dict = None) -> dict:
    """*collected* (`collect_threat_data(..., links=True)`'s answer) in the analyst's shape:
    ``{"id", "network", "collected_at", "interval_s", "by", "state", "error", "calls",
    "switches", "links", "unread", "subset", "hash"}``. Each switch row holds its ``ports`` (port
    descriptions, ``port:`` ids), ``rates`` (``rate:``), ``flows`` (``flow:``, at most
    `FLOWS_PER_SWITCH`, the busiest by packets) and ``drops`` (``drop:``, every one). *previous*
    is the network's last snapshot: a link it holds that this collection did not discover is kept,
    "not discovered now". *netbox* is NetBox's view of the fabric at the collection
    (`sdn.known.read`'s): where it was read, the snapshot keeps it (``netbox``: the export's
    hash, each switch's name by datapath id, and the interfaces a trace's end can be named by),
    so B4's trace tool resolves a NetBox name from the seal and never from a live read (C2950,
    C3013); a snapshot kept without one has no ``netbox`` key. Masked, then sealed
    (`_digest`)."""
    from modules import redact

    names = names or {}
    switches, links, unread = [], {}, []
    hosts = None
    down = {}
    for c in (collected or {}).get("controllers") or []:
        conn = str(c.get("connection") or "")
        if c.get("state") == "unreadable" and not c.get("switches"):
            unread.append(f"controller {conn}: {c.get('error') or 'not read'}")
        if c.get("links_error"):
            unread.append(f"controller {conn}'s discovered links: {c['links_error']}")
        for sw in c.get("switches") or []:
            dhex = sw.get("dpid_hex")
            flows = [f for f in sw.get("flows") or [] if f.get("actions")]
            drops = [f for f in sw.get("flows") or [] if not f.get("actions")]
            busiest = sorted(flows, key=lambda f: -(f.get("packet_count") or 0))
            sent = busiest[:FLOWS_PER_SWITCH]
            ports = []
            for p in sw.get("port_desc") or []:
                ports.append({"id": f"port:{conn}:{dhex}:{p.get('port_no')}",
                              "port_no": p.get("port_no"), "name": p.get("name") or "",
                              "link_up": bool(p.get("link_up")),
                              "admin_up": bool(p.get("admin_up")),
                              "curr_speed": p.get("curr_speed") or 0})
                down[(conn, dhex, str(p.get("port_no")))] = not p.get("link_up")
            speed = {str(p["port_no"]): p["curr_speed"] for p in ports}
            rates = []
            for r in sw.get("ports") or []:
                row = {k: v for k, v in r.items() if k != "id"}
                row["id"] = rate_ref(conn, dhex, r.get("port_no"))
                kbps = speed.get(str(r.get("port_no"))) or 0
                if kbps and "rx_bytes_per_s" in r:
                    busier = max(r.get("rx_bytes_per_s") or 0, r.get("tx_bytes_per_s") or 0)
                    row["load_pct"] = round(busier * 8 / 1000 / kbps * 100, 1)
                rates.append(row)
            switches.append({
                "connection": conn, "dpid_hex": dhex, "name": names.get(dhex, ""),
                "state": sw.get("state"), "error": sw.get("error") or "",
                "coverage": (sw.get("coverage") or {}).get("granularity", "not read"),
                "flows_total": len(flows), "flows_sent": len(sent),
                "flows": [_flow_row(f) for f in sent],
                "drops": [dict(_flow_row(f), id=drop_ref(f["id"])) for f in drops],
                "ports": ports, "rates": rates,
                "sample_s": (sw.get("sample") or {}).get("elapsed_s")})
            if sw.get("partial"):
                # A table the collection holds only part of (B4's cases: an evidence pack's
                # pieces), said in the facts and walked by the trace as part of a table.
                switches[-1]["partial"] = str(sw["partial"])
            if sw.get("state") != "ok":
                unread.append(f"switch {dhex} on {conn}: {sw.get('error') or 'not read whole'}")
        if "hosts" in c:
            hosts = [] if hosts is None else hosts
            for h in c.get("hosts") or []:
                hosts.append({"connection": conn, "mac": str(h.get("mac") or "").lower(),
                              "ipv4": list(h.get("ipv4") or []),
                              "ipv6": list(h.get("ipv6") or []),
                              "dpid_hex": h.get("dpid_hex"), "port_no": h.get("port_no"),
                              "port_name": h.get("port_name") or ""})
        if c.get("hosts_error"):
            unread.append(f"controller {conn}'s hosts: {c['hosts_error']}")
        for ln in c.get("links") or []:
            a = (ln["src"]["dpid_hex"], ln["src"]["port_no"])
            b = (ln["dst"]["dpid_hex"], ln["dst"]["port_no"])
            lid = link_ref(conn, a, b)
            links[lid] = {"id": lid, "connection": conn, "ends": sorted([list(map(str, a)),
                                                                         list(map(str, b))]),
                          "discovered": True}
    for lid, ln in links.items():
        ends_down = [e for e in ln["ends"] if down.get((ln["connection"], e[0], e[1]))]
        ln.update(state="down" if ends_down else "up",
                  words=(f"discovered by the controller now, and the switch reports "
                         f"{' and '.join(f'{e[0]} port {e[1]}' for e in ends_down)} down"
                         if ends_down else "discovered by the controller now, both ends up"))
    at = (collected or {}).get("collected_at") or ""
    for old in (previous or {}).get("links") or []:
        if old.get("id") in links:
            continue
        since = old.get("since") or (previous or {}).get("collected_at") or ""
        ends_down = [e for e in old.get("ends") or []
                     if down.get((old.get("connection"), e[0], e[1]))]
        links[old["id"]] = dict(
            old, discovered=False, state="not discovered", since=since,
            words=(f"not discovered by the controller now; last discovered {since}"
                   + (f"; the switch reports {' and '.join(f'{e[0]} port {e[1]}' for e in ends_down)} down"
                      if ends_down else "")))
    snap = {"network": network, "collected_at": at,
            "interval_s": (collected or {}).get("interval_s"), "by": by,
            "state": (collected or {}).get("state") or "unreadable",
            "error": (collected or {}).get("error") or "",
            "calls": (collected or {}).get("calls") or 0,
            "switches": switches, "links": sorted(links.values(), key=lambda x: x["id"]),
            "unread": unread,
            "subset": any(s["flows_sent"] < s["flows_total"] for s in switches)}
    if hosts is not None:
        # The hosts the controller learned (B4's trace tool: where a packet starts and ends),
        # kept only when the collection read them; never in the facts B1's call sends.
        snap["hosts"] = sorted(hosts, key=lambda h: (h["connection"], str(h["dpid_hex"]),
                                                     str(h["port_no"]), h["mac"]))
    if (netbox or {}).get("state") == "read":
        # NetBox's names as the export held them at the collection, sealed with the rest: the
        # trace tool's ends by name (never in the facts B1's call sends).
        snap["netbox"] = {
            "sha": netbox.get("sha") or "",
            "names": {f"{int(d):016x}": n for d, n in sorted((netbox.get("names") or {}).items())},
            "rows": sorted((dict(r) for r in netbox.get("rows") or []),
                           key=lambda r: (r["name"], r["interface"])),
            "hosts": netbox.get("hosts"), "devices": netbox.get("devices") or 0}
    # Masked as it is kept; its people left as recorded (the page draws who collected it), and
    # labelled by the gateway's own mask when a call sends it (C3424).
    snap = redact.egress_payload(snap, people=False)
    digest = _digest(snap)
    snap["id"] = "snap-" + digest[:16]
    snap["hash"] = _digest(snap)
    return snap


def evidence_ids(snap: dict) -> set:
    """Every evidence id the snapshot holds (what a finding may cite)."""
    out = {ln["id"] for ln in snap.get("links") or []}
    for s in snap.get("switches") or []:
        for key in ("ports", "rates", "flows", "drops"):
            out.update(x["id"] for x in s.get(key) or [] if x.get("id"))
    return out


def intact(snap: dict) -> bool:
    return bool(snap) and snap.get("hash") == _digest(snap)


# ───────────────────────────────────────────────────────────────────────────── the facts sent

def _match_words(match: dict) -> str:
    return " ".join(f"{k}={v}" for k, v in sorted((match or {}).items())) or "everything"


def _action_words(actions: list) -> str:
    if not actions:
        return "none (drops what it matches)"
    out = []
    for a in actions:
        rest = {k: v for k, v in a.items() if k != "type"}
        if a.get("type") == "OUTPUT":
            out.append(f"OUTPUT:{a.get('port')}")
        else:
            out.append(a.get("type", "?") + (
                "(" + ",".join(f"{k}={v}" for k, v in sorted(rest.items())) + ")" if rest
                else ""))
    return " ".join(out)


def _flow_words(f: dict) -> str:
    return (f"{f['id']} table {f.get('table_id', 0)}, priority {f.get('priority', 0)}, match "
            f"{_match_words(f.get('match'))}, actions {_action_words(f.get('actions'))}, "
            f"{f.get('packet_count') or 0} packets, {f.get('byte_count') or 0} bytes, age "
            f"{f.get('duration_sec') or 0} s, idle timeout {f.get('idle_timeout') or 0}, hard "
            f"timeout {f.get('hard_timeout') or 0}, cookie {hex(int(f.get('cookie') or 0))}")


def _rate_words(r: dict) -> str:
    if r.get("note"):
        return f"{r['id']} no rate: {r['note']}"
    load = f", at {r['load_pct']}% of its speed" if "load_pct" in r else ""
    return (f"{r['id']} rx {r.get('rx_pps', 0)} pps {r.get('rx_bytes_per_s', 0)} B/s, tx "
            f"{r.get('tx_pps', 0)} pps {r.get('tx_bytes_per_s', 0)} B/s, rx dropped "
            f"+{r.get('rx_dropped_delta', 0)}, tx dropped +{r.get('tx_dropped_delta', 0)}{load}")


def facts(snap: dict) -> str:
    """The snapshot as the model reads it: one fact a line, each line starting with its
    evidence id (lines without one say what the collection is and what it could not read)."""
    lines = [f"network: {snap.get('network')}",
             f"collected: {snap.get('collected_at')}, port rates over about "
             f"{snap.get('interval_s')} s between two counter reads",
             f"switches: {len(snap.get('switches') or [])}; links: "
             f"{len(snap.get('links') or [])}"]
    if snap.get("subset"):
        lines.append(f"each switch's flows are its busiest {FLOWS_PER_SWITCH} by packets, every "
                     "drop flow beside them; the rest are counted, not listed")
    for s in snap.get("switches") or []:
        label = f" ({s['name']})" if s.get("name") else ""
        lines.append(f"switch {s['dpid_hex']}{label} via {s['connection']}: read "
                     f"{s.get('state')}; {s.get('flows_total', 0)} forwarding flows "
                     f"({s.get('flows_sent', 0)} listed), {len(s.get('drops') or [])} drop "
                     f"flows, flow granularity {s.get('coverage')}")
        if s.get("partial"):
            lines.append(f"switch {s['dpid_hex']}: the flows listed are part of its table "
                         f"({s['partial']}); the rest are not known")
        for p in s.get("ports") or []:
            own = " (the switch's own internal port)" if p["port_no"] == LOCAL else ""
            lines.append(f"{p['id']} link {'up' if p['link_up'] else 'DOWN'}, admin "
                         f"{'up' if p['admin_up'] else 'down'}, name {p.get('name') or '-'}"
                         f"{own}, speed {p.get('curr_speed') or 0} kbps")
        if not s.get("ports"):
            lines.append(f"switch {s['dpid_hex']}: no port description read")
        lines += [_rate_words(r) for r in s.get("rates") or []]
        lines += [_flow_words(f) for f in s.get("flows") or []]
        lines += [_flow_words(f) for f in s.get("drops") or []]
    for ln in snap.get("links") or []:
        lines.append(f"{ln['id']} {ln.get('state')}: {ln.get('words')}")
    for words in snap.get("unread") or []:
        lines.append(f"not read: {words}")
    return "\n".join(lines) + "\n"


def estimate(snap: dict) -> dict:
    """``{"tokens", "usd", "model", "model_words"}``: the call's input by the gateway's fallback
    over-estimate (`gateway.tokens_of_chars`) and its cost with `OUTPUT_TOKENS_ESTIMATE` output."""
    from modules.ai import gateway, profiles, prompts

    pin = profiles.task(FEATURE)
    chars = len(facts(snap)) + len(prompts.load(*PROMPT)["text"]) + 1500
    tokens = gateway.tokens_of_chars(chars)
    return {"tokens": tokens, "model": pin["model"],
            "model_words": profiles.profile(pin["model"])["words"],
            "usd": round(profiles.cost_usd(pin["model"], tokens, OUTPUT_TOKENS_ESTIMATE), 4)}


# ───────────────────────────────────────────────────────────────────────────── collect (a job)

def collection_bound_s(network: str) -> float:
    """How long a collection may run: the interval and seven reads in a row at the slowest
    connection's timeout (the switch list and links, then flows, two port reads and the port
    description, then the hosts; each round's switches read at once), plus 30 s for the
    snapshot's write."""
    from modules.sdn import connections

    listed = connections.connections(network)
    slowest = max([float(c.get("timeout") or 10) for c in listed.get("connections") or []]
                  or [10.0])
    return COLLECT_INTERVAL + 7 * slowest + 30


def running(network: str, now: float = None) -> dict:
    """The collection running on *network* (``{"by", "at", "until"}``), or {} (none, or one past
    its bound, which is said as ``stale``)."""
    got, _err = _read_json(os.path.join(_dir(network), "running.json"))
    if not got:
        return {}
    now = time.time() if now is None else now
    if now > float(got.get("until_epoch") or 0):
        return {"stale": True, "by": got.get("by"), "at": got.get("at")}
    return got


def _spawn(fn) -> None:
    threading.Thread(target=fn, daemon=True, name="sdn-analyst-collect").start()


def start_collection(network: str, *, actor: str, spawn=None, now: float = None,
                     **job_kw) -> dict:
    """Start a collection on *network* as *actor*: ``{"ok", "error", "running"}``. Refused, by
    name, when the network has no controller connection or one is already running (never
    queued); otherwise the job (`collect_job`) is started (*spawn*, a thread by default)."""
    from modules.sdn import connections

    listed = connections.connections(network)
    if listed.get("state") != "ok" or not listed.get("connections"):
        return {"ok": False, "error": f"{network} has no SDN controller connection to collect "
                f"from ({listed.get('state')}{': ' + listed['error'] if listed.get('error') else ''})"}
    now = time.time() if now is None else now
    with _lock(network):
        held = running(network, now)
        if held and not held.get("stale"):
            return {"ok": False, "running": held,
                    "error": f"a collection started by {held.get('by')} at {held.get('at')} is "
                             f"running on {network} (until {held.get('until')} at the latest); "
                             "this one is refused, never queued"}
        bound = collection_bound_s(network)
        held = {"by": actor, "at": _iso(now), "until": _iso(now + bound),
                "until_epoch": now + bound, "bound_s": bound}
        _write_json(os.path.join(_dir(network), "running.json"), held)
    (spawn or _spawn)(lambda: collect_job(network, actor=actor, **job_kw))
    return {"ok": True, "error": "", "running": held}


def collect_job(network: str, *, actor: str, interval: float = COLLECT_INTERVAL, driver=None,
                sleep=time.sleep, clock=time.monotonic, now=time.time, announce=True,
                actor_verified: str = "") -> dict:
    """The collection job: collect, build and keep the snapshot, record the collection (who,
    how verified by *actor_verified*, the snapshot and what it holds, or why it kept nothing:
    `_log_collection`, which History reads), clear the running mark and announce ``sdn``,
    whatever happened. ``{"ok", "error", "snapshot"}``."""
    from modules.sdn import closed_loop

    out = {"ok": False, "error": "", "snapshot": None}
    who = {"by": actor, "by_verified": actor_verified}
    try:
        collected = closed_loop.collect_threat_data(network, interval, sleep=sleep, clock=clock,
                                                    now=now, driver=driver, links=True)
        if not (collected.get("summary") or {}).get("switches"):
            out["error"] = (f"the collection read no switch ({collected.get('state')}: "
                            f"{collected.get('error') or collected.get('words') or 'no reason'})")
            _keep_failure(network, out["error"], actor, now())
            _log_collection(network, dict(who, at=_iso(now()), outcome="failed",
                                          error=out["error"]))
            return out
        _read_hosts(network, collected, driver)
        from modules.sdn import known
        snap = build_snapshot(network, collected, by=actor, previous=latest_snapshot(network),
                              names=_names(network), netbox=known.read(network))
        save_snapshot(network, snap)
        _log_collection(network, dict(who, at=_iso(now()), outcome="kept", snapshot=snap["id"],
                                      collected_at=snap["collected_at"], state=snap["state"],
                                      **counts(snap)))
        out.update(ok=True, snapshot=snap)
        return out
    except Exception as exc:                                    # noqa: BLE001 (kept, said)
        log.warning("sdn analyst: the collection on %s failed: %s", network, type(exc).__name__)
        out["error"] = f"the collection failed: {type(exc).__name__}: {exc}"
        _keep_failure(network, out["error"], actor, now())
        _log_collection(network, dict(who, at=_iso(now()), outcome="failed",
                                      error=out["error"]))
        return out
    finally:
        try:
            os.remove(os.path.join(_dir(network), "running.json"))
        except OSError:
            pass
        if announce:
            _announce(network)


def _read_hosts(network: str, collected: dict, driver=None) -> None:
    """Each read controller's learned hosts added to *collected* (``hosts``, or
    ``hosts_error`` saying why not): one GET a connection through its driver, at once, for B4's
    trace tool, which walks a packet from one host to another over the kept snapshot."""
    from modules import fanout
    from modules.sdn import connections

    make = driver or connections.driver_for
    entries = [c for c in (collected or {}).get("controllers") or [] if c.get("switches")]

    def one(c):
        got = make(network, c.get("connection"))
        if not got.get("ok"):
            return {"ok": False, "error": got.get("error") or "no driver"}
        return got["driver"].hosts()

    for c, got in zip(entries, fanout.read_each(one, entries, name="sdn-analyst-hosts")):
        if isinstance(got, fanout.Failed) or not (got or {}).get("ok"):
            c["hosts_error"] = (f"the read raised {got}" if isinstance(got, fanout.Failed)
                                else (got or {}).get("error") or "no answer")
            continue
        c["hosts"] = list(got.get("hosts") or [])


def _announce(network: str) -> None:
    from modules import invalidation

    try:
        invalidation.announce(("sdn",), by="sdn-analyst")    # invalidation.ANNOUNCERS
    except Exception as exc:                                    # noqa: BLE001 (counted by its caller)
        log.info("sdn analyst: the announcement could not be sent (%s)", type(exc).__name__)


def counts(snap: dict) -> dict:
    """What a snapshot holds, counted: ``{"switches", "flows", "flows_read"}``. *flows* are
    the flow facts it keeps (each switch's busiest `FLOWS_PER_SWITCH` with actions, and every
    drop); *flows_read* every flow the collection read from the switches' tables."""
    switches = snap.get("switches") or []
    drops = sum(len(s.get("drops") or []) for s in switches)
    return {"switches": len(switches),
            "flows": sum(len(s.get("flows") or []) for s in switches) + drops,
            "flows_read": sum(int(s.get("flows_total") or 0) for s in switches) + drops}


def _log_path(network: str) -> str:
    return os.path.join(_dir(network), "collections.json")


def _log_collection(network: str, row: dict) -> None:
    """Append one collection's record to the network's ``collections.json`` (C3001): when it
    ended, who started it and how they were verified, and either the snapshot it kept with
    what that holds or why it kept nothing. History reads it (`collections`). Under the
    store's lock, replaced atomically; a log that cannot be read is never written over, and
    a record that could not be kept is said on the card (``latest.json``'s ``unrecorded``)."""
    why = ""
    try:
        with _lock(network):
            got, err = _read_json(_log_path(network))
            if err or (got is not None and not isinstance(got, list)):
                why = (f"the record of collections cannot be read ({err or 'not a list'}), so "
                       "it is not written over")
            else:
                try:
                    _write_json(_log_path(network), list(got or []) + [row])
                except OSError as exc:
                    why = ("the record of collections could not be written "
                           f"({type(exc).__name__})")
            latest = _latest(network)
            if why != (latest.get("unrecorded") or ""):
                # Said on the card until a collection is recorded again.
                latest["unrecorded"] = why
                if not why:
                    del latest["unrecorded"]
                _write_json(os.path.join(_dir(network), "latest.json"), latest)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        # Never the collection's failure: its snapshot is kept whatever became of its record.
        why = why or f"{type(exc).__name__}: {exc}"
    if why:
        log.error("sdn analyst: a collection on %s could not be recorded (%s)", network, why)


def collections(network: str) -> dict:
    """*network*'s collections, oldest first: ``{"state": "ok"|"absent"|"unreadable", "rows",
    "error"}``: each one Collect now ran since its record was kept (`_log_collection`); a
    snapshot kept earlier is in the kept list (`kept_page`) and has no row here."""
    got, err = _read_json(_log_path(network))
    if err or (got is not None and not isinstance(got, list)):
        return {"state": "unreadable", "rows": [], "error": err or "collections.json: not a list"}
    if got is None:
        return {"state": "absent", "rows": [], "error": ""}
    return {"state": "ok", "rows": [r for r in got if isinstance(r, dict)], "error": ""}


#: How many kept snapshots the card's list reads, and seals, in one page (`kept_page`): each
#: is a whole file read and hashed, so the page is small and asked only when the list is
#: opened.
KEPT_PAGE = 10


def kept(network: str) -> dict:
    """How many snapshots *network* keeps, by its folder's listing alone (no file is read):
    ``{"count", "error"}``. What the card's summary line draws on every view."""
    folder = os.path.join(_dir(network), "snapshots")
    try:
        names = [e.name for e in os.scandir(folder) if e.name.endswith(".json")]
    except FileNotFoundError:
        return {"count": 0, "error": ""}
    except OSError as exc:
        return {"count": 0, "error": f"{type(exc).__name__}: {exc}"}
    return {"count": len(names), "error": ""}


def kept_page(network: str, start: int = 0) -> dict:
    """One page of *network*'s kept snapshots, newest first by when each file was written
    (the folder's listing; a snapshot's file is written once, when it is kept): ``{"rows",
    "count", "start", "shown", "older", "newer", "error"}``. Each row: its ``id``, when it
    was collected and by whom, what it holds (`counts`) and its ``seal``: ``holds`` (its hash
    is its content's, `intact`), ``broken`` (it changed since it was kept, so Analyse and the
    evaluation refuse it) or ``unreadable`` (with why), and ``usd``, what each of the two
    analyses of it is estimated to cost (C4400), None unless its seal holds. Reads and hashes
    at most `KEPT_PAGE`
    files; *older* and *newer* are the neighbouring pages' starts, or None. A read: nothing
    is written."""
    from modules.ai import sdn_analyst_tools

    folder = os.path.join(_dir(network), "snapshots")
    out = {"rows": [], "count": 0, "start": 0, "shown": 0, "older": None, "newer": None,
           "error": ""}
    try:
        listed = sorted(((e.stat().st_mtime, e.name) for e in os.scandir(folder)
                         if e.name.endswith(".json")), reverse=True)
    except FileNotFoundError:
        return out
    except OSError as exc:
        return dict(out, error=f"the kept snapshots cannot be listed ({type(exc).__name__}: "
                               f"{exc})")
    start = max(0, min(int(start or 0), max(0, len(listed) - 1)))
    start -= start % KEPT_PAGE
    page = listed[start:start + KEPT_PAGE]
    for _written, name in page:
        sid = name[:-len(".json")]
        got, err = _read_json(os.path.join(folder, name))
        row = {"id": sid, "collected_at": "", "by": "", "switches": None, "flows": None,
               "flows_read": None, "seal": "unreadable", "error": err, "usd": None}
        try:
            if isinstance(got, dict):
                row.update(counts(got), collected_at=str(got.get("collected_at") or ""),
                           by=str(got.get("by") or ""),
                           seal="holds" if intact(got) and got.get("id") == sid else "broken")
                if row["seal"] == "holds":
                    row["usd"] = {"ask": estimate(got)["usd"],
                                  "tools": sdn_analyst_tools.estimate(got)["usd"]}
            elif not err:
                row["error"] = f"{name}: not a snapshot"
        except (AttributeError, TypeError, ValueError) as exc:
            # A file that parses and is not a snapshot's shape: said, never the page's failure.
            row.update(seal="unreadable", switches=None, flows=None, flows_read=None, usd=None,
                       error=f"{name}: not a snapshot's shape ({type(exc).__name__})")
        out["rows"].append(row)
    out.update(count=len(listed), start=start, shown=len(page),
               older=start + KEPT_PAGE if start + KEPT_PAGE < len(listed) else None,
               newer=start - KEPT_PAGE if start >= KEPT_PAGE else None)
    return out


def _keep_failure(network: str, error: str, actor: str, at: float) -> None:
    with _lock(network):
        latest = _latest(network)
        latest["collect_failed"] = {"at": _iso(at), "by": actor, "error": error}
        _write_json(os.path.join(_dir(network), "latest.json"), latest)


def _latest(network: str) -> dict:
    got, _err = _read_json(os.path.join(_dir(network), "latest.json"))
    return got if isinstance(got, dict) else {}


def save_snapshot(network: str, snap: dict) -> None:
    """Keep *snap* under its id and make it the network's latest (with its estimate)."""
    with _lock(network):
        _write_json(os.path.join(_dir(network), "snapshots", f"{snap['id']}.json"), snap)
        latest = _latest(network)
        latest.pop("collect_failed", None)
        held = counts(snap)
        latest["snapshot"] = {
            "id": snap["id"], "collected_at": snap["collected_at"], "by": snap["by"],
            "state": snap["state"], "switches": len(snap["switches"]),
            "flows": held["flows"], "flows_read": held["flows_read"],
            "links": len(snap["links"]),
            "links_down": sum(ln.get("state") != "up" for ln in snap["links"]),
            "ports_down": sum(not p["link_up"] for s in snap["switches"] for p in s["ports"]
                              if p["port_no"] != LOCAL),
            "unread": len(snap["unread"]), "estimate": estimate(snap)}
        from modules.ai import sdn_analyst_tools

        latest["snapshot_tools"] = sdn_analyst_tools.summary_of(snap)     # B4's trace tool
        _write_json(os.path.join(_dir(network), "latest.json"), latest)


def snapshot(network: str, snap_id: str) -> dict:
    """``{"ok", "error", "snapshot"}``: a kept snapshot by its id, its seal checked."""
    return snapshot_in(_dir(network), network, snap_id)


def snapshot_in(folder: str, network: str, snap_id: str) -> dict:
    """`snapshot`'s read from *folder*: the network's own analyst folder, or a copy of one (B4's
    ``--snapshots``, read and never written). Its id, its seal and its network checked."""
    if not _ID.match(str(snap_id or "")) or not str(snap_id).startswith("snap-"):
        return {"ok": False, "error": f"{snap_id!r} is not a snapshot id", "snapshot": None}
    got, err = _read_json(os.path.join(folder, "snapshots", f"{snap_id}.json"))
    if err:
        return {"ok": False, "error": f"the snapshot {snap_id} cannot be read ({err})",
                "snapshot": None}
    if got is None:
        return {"ok": False, "error": f"no snapshot {snap_id} is kept for {network}",
                "snapshot": None}
    if not isinstance(got, dict) or not intact(got):
        return {"ok": False, "error": f"the snapshot {snap_id} changed since it was kept (its "
                "hash does not match), so it is not analysed", "snapshot": None}
    if got.get("network") != network or got.get("id") != snap_id:
        return {"ok": False, "error": f"the snapshot kept as {snap_id} is {got.get('id')!r} of "
                f"the network {got.get('network')!r}, not {snap_id} of {network!r}, so it is "
                "not analysed", "snapshot": None}
    return {"ok": True, "error": "", "snapshot": got}


def latest_snapshot(network: str) -> dict:
    """The network's newest kept snapshot, or {}."""
    sid = (_latest(network).get("snapshot") or {}).get("id")
    return (snapshot(network, sid).get("snapshot") or {}) if sid else {}


# ───────────────────────────────────────────────────────────────────────────── ask and check

def _cap(text: str, limit: int) -> tuple:
    text = " ".join(str(text or "").split())
    return cut(text, limit), len(text) > limit


def evidence_id(entry) -> str:
    """The id an evidence *entry* cites: its leading token, up to the first whitespace ("" for
    a blank one). A whole snapshot line, ``<id> <the fact's words>``, cites its id; an id
    alone is itself. Nothing here says the id exists: `check` holds it to the collection."""
    whole = str(entry if entry is not None else "").strip()
    return whole.split(None, 1)[0] if whole else ""


def check(answer: NetworkAnalysis, ids: set) -> dict:
    """The model's *answer* held to the snapshot's evidence *ids*: ``{"findings", "dropped",
    "dropped_words", "removed_ids", "capped"}``. An id the snapshot does not hold is removed
    (counted in *removed_ids*); a finding left citing none is dropped, as is a blank one or one
    past `MAX_FINDINGS` (each counted in *dropped*, said in *dropped_words*); lengths capped.

    **An evidence entry's id is its leading token** (up to the first whitespace): a model that
    cites a whole snapshot line, ``<id> <the fact's words>``, cited that id (the Lab 9 sitting,
    2026-11-10: every entry of an answer was a whole line, and both findings were dropped).
    The id must still be one the collection holds, EXACTLY: a made-up id is removed, and so
    is the leading token of a line when the collection holds no such id. Each entry cut to its
    id is recorded: a finding's ``trimmed`` lists them, *trimmed_ids* counts them."""
    kept, removed, capped, trimmed_n = [], 0, 0, 0
    dropped = {"uncited": 0, "unknown_only": 0, "blank": 0, "over_limit": 0}
    found = list(answer.findings)
    dropped["over_limit"] = max(0, len(found) - MAX_FINDINGS)
    for f in found[:MAX_FINDINGS]:
        cited, trimmed = [], []
        for e in f.evidence:
            whole = str(e).strip()
            e = evidence_id(whole)
            if e and e not in cited:
                cited.append(e)
                if e != whole:
                    trimmed.append(e)
        known = [e for e in cited if e in ids][:MAX_EVIDENCE]
        unknown = [e for e in cited if e not in ids]
        removed += len(unknown)
        trimmed_n += len(trimmed)
        finding, a = _cap(f.finding, MAX_FINDING_CHARS)
        why, b = _cap(f.why, MAX_WHY_CHARS)
        if not finding:
            dropped["blank"] += 1
            continue
        if not known:
            dropped["unknown_only" if unknown else "uncited"] += 1
            continue
        severity = f.severity.value if isinstance(f.severity, Enum) else str(f.severity)
        if severity not in SEVERITIES:
            raise ValueError(f"severity {severity!r} is not one of {SEVERITIES}")
        capped += a + b
        kept.append({"severity": severity, "finding": finding, "why": why,
                     "evidence": known, "removed": unknown, "trimmed": trimmed})
    kept.sort(key=lambda x: -SEVERITIES.index(x["severity"]))
    n = sum(dropped.values())
    said = (("uncited", "cited nothing"),
            ("unknown_only", "cited only ids the collection does not hold"),
            ("blank", "said nothing"), ("over_limit", f"past the first {MAX_FINDINGS}"))
    parts = [f"{dropped[k]} {words}" for k, words in said if dropped[k]]
    return {"findings": kept, "dropped": n, "dropped_by": dropped,
            "dropped_words": "; ".join(parts), "removed_ids": removed, "capped": capped,
            "trimmed_ids": trimmed_n}


def trimmed_words(checked: dict) -> str:
    """How many evidence entries the check cut to their id, in words, or "" for none."""
    n = int((checked or {}).get("trimmed_ids") or 0)
    if not n:
        return ""
    return (f"{n} evidence entr{'y' if n == 1 else 'ies'} cited as a whole line, cut to "
            f"{'its' if n == 1 else 'their'} id")


def _refused(network: str, snap_id: str, actor: str, error: str, detail: str, **extra) -> dict:
    return dict({"ok": False, "error": error, "detail": detail, "network": network,
                 "snapshot_id": snap_id, "actor": actor, "call_id": "", "cost_usd": 0.0,
                 "findings": [], "dropped": 0}, **extra)


def analyse(network: str, snap_id: str, *, actor: str, trigger: dict, send=None,
            today: str = None, now: float = None) -> dict:
    """Analyse the kept snapshot *snap_id* of *network* as *actor* (`STEPS` 3 to 5): ONE call
    through the gateway, its answer checked (`check`), the analysis kept under its own id and
    made the network's latest. ``{"ok", "error", "detail", "id", "snapshot_id", "call_id",
    "cost_usd", "model", "findings", "dropped", "dropped_words", "removed_ids", "at", ...}``.
    Refused before any call: no such snapshot, one changed since kept, the classification
    marking, the topology or device state class off. The gateway's own refusals (its trigger, hosted AI, the
    caps, the prompt's size) and a malformed answer (``schema``) are kept as such."""
    from modules.ai import calls

    now = time.time() if now is None else now
    got = snapshot(network, snap_id)
    if not got["ok"]:
        return _refused(network, snap_id, actor, "snapshot", f"{got['error']}; nothing was sent")
    out = ask_snapshot(network, got["snapshot"], actor=actor, trigger=trigger, send=send,
                       today=today, now=now)
    links = {"page": "/v2/sdn/flows", "anchor": "sdn-analyse"}
    if out["ok"]:
        calls.record_use(out["call_id"], f"shown: {len(out['findings'])} findings, "
                         f"{out['dropped']} dropped by the check", actor=actor,
                         detail="; ".join(w for w in (out["dropped_words"],
                                                      trimmed_words(out)) if w),
                         links=links)
    if out.get("refused_before"):
        out.pop("refused_before")
        return out
    out["id"] = "an-" + hashlib.sha256(f"{snap_id}|{out['call_id']}|{now}|{uuid.uuid4()}"
                                       .encode()).hexdigest()[:16]
    with _lock(network):
        _write_json(os.path.join(_dir(network), "analyses", f"{out['id']}.json"), out)
        latest = _latest(network)
        latest["analysis"] = out["id"]
        _write_json(os.path.join(_dir(network), "latest.json"), latest)
    return out


def ask_snapshot(network: str, snap: dict, *, actor: str, trigger: dict, send=None,
                 today: str = None, now: float = None, prompt: int = None) -> dict:
    """`analyse`'s call and check over *snap* (a sealed snapshot in hand), reading and writing
    no store: the baseline arm of B4's evaluation (scripts/nmas-sdn-b4-eval), which asks about
    a case's snapshot without making it the network's. Refused before any call on the
    classification marking, or the topology or device state class off (``refused_before`` set). *prompt* is a
    version of the analyst's prompt asked in place of the one in use (`asked_as`: a candidate
    measured before it is adopted; the evaluation's ``--prompt``), never a press's."""
    from modules.ai import egress_classes, gateway, profiles

    named, schema = asked_as(prompt)
    now = time.time() if now is None else now
    snap_id = snap.get("id", "")
    marked = egress_classes.classification_marking(network)
    if marked:
        return _refused(network, snap_id, actor, "classified", f"{network} carries the "
                        f"classification marking {marked!r}, which forces AI off; nothing was "
                        "sent", refused_before=True)
    gate = egress_classes.sdn_state_allowed(network)        # C2493: both classes
    if not gate["allowed"]:
        return _refused(network, snap_id, actor, "withheld", "the snapshot's flows and port "
                        "rates are device state, read around its switches and hosts (the "
                        f"topology class), and {gate['why']}; nothing was sent",
                        refused_before=True)
    model = profiles.task(FEATURE)["model"]
    asked = gateway.ask(FEATURE, named, schema, {"snapshot": facts(snap)},
                        actor=actor, trigger=trigger, send=send, today=today, network=network,
                        subject={"kind": "sdn_snapshot", "id": snap_id, "devices": []})
    out = {"ok": False, "error": "", "detail": "", "network": network, "snapshot_id": snap_id,
           "collected_at": snap.get("collected_at"), "actor": actor, "at": _iso(now),
           "call_id": asked.get("call_id", ""), "cost_usd": asked.get("cost_usd", 0.0),
           "model": model, "findings": [], "dropped": 0, "dropped_words": "",
           "removed_ids": 0}
    if not asked["ok"]:
        out.update(error=asked["error"], detail=asked.get("detail", ""))
    else:
        checked = check(asked["output"], evidence_ids(snap))
        out.update(ok=True, **checked)
    return out


def analysis(network: str, an_id: str) -> dict:
    if not _ID.match(str(an_id or "")) or not str(an_id).startswith("an-"):
        return {}
    got, _err = _read_json(os.path.join(_dir(network), "analyses", f"{an_id}.json"))
    return got if isinstance(got, dict) else {}


# ───────────────────────────────────────────────────────────────────────────── check again

#: `check`'s own keys on an analysis record: what a re-check answers, kept under
#: ``rechecked`` beside them and never over them.
CHECK_KEYS = ("findings", "dropped", "dropped_by", "dropped_words", "removed_ids", "capped",
              "trimmed_ids")
#: The tasks whose recorded answer `recheck` reads: B1's and the trace tool's (its name as
#: `sdn_analyst_tools.FEATURE` has it; this module is imported by that one).
RECHECKED_TASKS = (FEATURE, "sdn_analyse_tools")


def as_checked(result: dict) -> dict:
    """*result* (a kept analysis) as its latest check left it: with a re-check kept
    (`recheck`), the re-check's findings and counts in place of the first check's; otherwise
    *result* itself. What a planted issue is marked against everywhere it is marked (the
    page's sheet, both downloads, History › Export, the comparison with the trace tool), each
    saying when its marks are a re-check's. The record itself keeps both."""
    again = (result or {}).get("rechecked")
    if not (result and result.get("ok") and isinstance(again, dict)):
        return result
    return dict(result, **{k: again[k] for k in CHECK_KEYS if k in again})


def recheck(network: str, an_id: str, *, actor: str, now: float = None) -> dict:
    """Check the kept analysis *an_id*'s answer again as *actor*, with NO new AI call:
    ``{"ok", "error", "id", "rechecked"}``. The answer is the text the record of AI calls
    keeps for the analysis's call (``response``: the model's answer as received, masked on its
    way to the record like everything kept there), parsed by the schema version it was asked
    under (the call's ``schema``, from the registry: an answer asked under v1 is read as v1),
    then held by today's `check` to the same sealed snapshot's evidence ids, and for the trace
    tool's analysis to the reads its record says ran. Nothing is sent to a model or a switch,
    and the gateway is not asked.

    The result is kept ON the analysis's record under ``rechecked`` (`CHECK_KEYS`, and ``at``
    and ``by``): the first check's findings and counts stay as they were, beside it; a later
    re-check replaces an earlier one. The call's record of use gains a row saying so.

    Refused, naming why, and nothing kept: no such analysis; one the card no longer draws (a
    newer one was kept since); an analysis that made no call; a call the record does not
    hold, or holds for another task or snapshot; a record that keeps no answer (a refusal
    before anything was sent); a schema this release does not hold; an answer that does not
    parse under it; a snapshot that cannot be read or changed since it was kept."""
    from pydantic import ValidationError

    from modules.ai import calls, schemas
    from modules.ai import sdn_analyst_tools  # noqa: F401 (registers the trace tool's schemas)

    now = time.time() if now is None else now

    def refused(why: str) -> dict:
        return {"ok": False, "error": why, "id": an_id, "rechecked": None}

    result = analysis(network, an_id)
    if not result:
        return refused(f"no analysis by that id is kept for {network}")
    latest = _latest(network)
    if an_id not in (latest.get("analysis"), latest.get("analysis_tools")):
        return refused("a newer analysis was kept since this card was drawn, and the card "
                       "now draws that one")
    call_id = result.get("call_id") or ""
    if not call_id:
        return refused("this analysis made no AI call, so no answer is recorded for it")
    found = calls.find(call_id)
    if found["state"] == "unreadable":
        return refused(f"the record of AI calls cannot be read ({found['error']})")
    row = found["row"]
    if not row:
        return refused("the record of AI calls does not hold this analysis's call")
    about = (row.get("subject") or {}).get("id")
    if row.get("feature") not in RECHECKED_TASKS or about != result.get("snapshot_id"):
        return refused(f"the call recorded for this analysis is the task "
                       f"{row.get('feature')!r} about {about!r}, not an analysis of the "
                       f"snapshot {result.get('snapshot_id')!r}")
    text = row.get("response")
    if not isinstance(text, str) or not text.strip():
        return refused("the call's record keeps no answer (its verdict is "
                       f"{row.get('verdict')!r}: {row.get('detail') or 'no detail'})")
    asked = str(row.get("schema") or "")
    name, _sep, version = asked.rpartition(".v")
    model = (schemas.REGISTRY.get((name, int(version)))
             if name in RECHECKED_TASKS and version.isdigit() else None)
    if model is None:
        return refused(f"the answer was asked under the schema {asked!r}, which this release "
                       "does not hold")
    try:
        answer = model.model_validate_json(text)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "the answer"
        return refused(f"the recorded answer is not {asked}: {where}: {first['msg']}")
    if not result.get("ok"):
        # An answer the analysis never checked (the trace tool's loop refused it whole, say):
        # there is no first check to set a second beside.
        return refused("this analysis did not use its answer ("
                       f"{result.get('detail') or result.get('error') or 'no reason kept'}), so "
                       "there is no check of it to make again")
    got = snapshot(network, result.get("snapshot_id") or "")
    if not got["ok"]:
        return refused(f"{got['error']}, so the answer cannot be held to it")
    ran = {r.get("id") for r in result.get("reads") or []
           if r.get("verdict") == "run" and r.get("id")}
    checked = check(answer, evidence_ids(got["snapshot"]) | ran)
    kept = dict({k: checked[k] for k in CHECK_KEYS}, at=_iso(now), by=actor)
    path = os.path.join(_dir(network), "analyses", f"{an_id}.json")
    with _lock(network):
        current, err = _read_json(path)
        if err or not isinstance(current, dict):
            return refused(f"the analysis's record cannot be read ({err or 'not an object'})")
        current["rechecked"] = kept
        _write_json(path, current)
    calls.record_use(call_id, f"checked again: {len(kept['findings'])} findings, "
                     f"{kept['dropped']} dropped by the check", actor=actor,
                     detail="; ".join(w for w in ("no new AI call: the recorded answer read "
                                                  f"as {asked}", kept["dropped_words"],
                                                  trimmed_words(kept)) if w),
                     links={"page": "/v2/sdn/flows", "anchor": "sdn-analyse"})
    return {"ok": True, "error": "", "id": an_id, "rechecked": kept}


# ───────────────────────────────────────────────────────────────────────────── planted issues

class PlantedRefused(ValueError):
    """A planted issue that cannot be kept, in words naming why."""


def _planted_path(network: str) -> str:
    return os.path.join(_dir(network), "planted.json")


def _planted_doc(network: str) -> tuple:
    """The store itself: ``(every issue kept, removed ones too; its history; error)``. A store
    written before C2913 holds no history: its adds and whys are on each issue (``by``, ``at``,
    ``why_by``, ``why_at``), read as before."""
    return _planted_doc_at(_planted_path(network))


def _planted_doc_at(path: str) -> tuple:
    got, err = _read_json(path)
    if err:
        return None, [], err
    if got is None:
        return None, [], ""
    return list(got.get("issues") or []), list(got.get("history") or []), ""


def _dropped_at(path: str) -> dict:
    """How many removed issues and history entries the store at *path* no longer keeps
    (`MAX_REMOVED_KEPT`, `MAX_HISTORY`, C2958): ``{"removed": n, "history": n}``, zeros when it
    is absent, unreadable or written before the bound."""
    got, err = _read_json(path)
    held = (got or {}).get("dropped") if not err and isinstance(got, dict) else None
    held = held if isinstance(held, dict) else {}
    return {k: int(held.get(k) or 0) if str(held.get(k) or 0).isdigit() else 0
            for k in ("removed", "history")}


def dropped_words(dropped: dict) -> str:
    """The store's bound in words when it was reached (C2958), or ""."""
    parts = []
    if dropped.get("removed"):
        n = dropped["removed"]
        parts.append(f"{n} older removed issue{'s' if n != 1 else ''} (past the newest "
                     f"{MAX_REMOVED_KEPT} kept)")
    if dropped.get("history"):
        n = dropped["history"]
        parts.append(f"{n} older history entr{'ies' if n != 1 else 'y'} (past the newest "
                     f"{MAX_HISTORY} kept)")
    return ("No longer kept: " + " and ".join(parts)) if parts else ""


def planted(network: str) -> dict:
    """``{"state": "ok"|"absent"|"unreadable", "issues", "removed", "history", "error"}``:
    *issues* the planted issues on the sheet now, *removed* those a person removed (kept, with
    who and when), *history* every change to the sheet, oldest first (C2913), the newest
    `MAX_REMOVED_KEPT` removed and `MAX_HISTORY` changes kept, *dropped* counting what went
    and *dropped_words* saying it (C2958)."""
    return planted_in(_dir(network))


def planted_in(folder: str) -> dict:
    """`planted`'s read from *folder*'s ``planted.json``: the network's own analyst folder, or a
    copy of one (B4's ``--snapshots``, read and never written)."""
    path = os.path.join(folder, "planted.json")
    every, history, err = _planted_doc_at(path)
    none = {"removed": 0, "history": 0}
    if err:
        return {"state": "unreadable", "issues": [], "removed": [], "history": [], "error": err,
                "dropped": none, "dropped_words": ""}
    if every is None:
        return {"state": "absent", "issues": [], "removed": [], "history": [], "error": "",
                "dropped": none, "dropped_words": ""}
    dropped = _dropped_at(path)
    return {"state": "ok", "issues": [i for i in every if not i.get("removed_at")],
            "removed": [i for i in every if i.get("removed_at")], "history": history,
            "error": "", "dropped": dropped, "dropped_words": dropped_words(dropped)}


def _changed(network: str, every: list, history: list, action: str, issue: dict, actor: str,
             now: float, before, after, actor_verified: str = "none", *,
             reason: str = "") -> None:
    """Keep *every* issue and the history with one entry more, appended, never rewritten: who
    and how they were verified (C3023), when, what, the issue's id and name, its fields
    before and after (None: none), and the person's *reason* when they gave one (C2959)."""
    entry = {"at": _iso(now), "by": actor, "by_verified": actor_verified, "action": action,
             "id": issue.get("id"), "name": issue.get("name"), "before": before, "after": after}
    if reason:
        entry["reason"] = reason
    history = history + [entry]
    removed = [i for i in every if i.get("removed_at")]
    # C2958: the newest removed issues and history entries are kept, the oldest counted.
    gone = {id(i) for i in sorted(removed, key=lambda i: str(i.get("removed_at")))[
        :max(0, len(removed) - MAX_REMOVED_KEPT)]}
    dropped = _dropped_at(_planted_path(network))
    dropped["removed"] += len(gone)
    dropped["history"] += max(0, len(history) - MAX_HISTORY)
    doc = {"issues": [i for i in every if id(i) not in gone], "history": history[-MAX_HISTORY:]}
    if dropped["removed"] or dropped["history"]:
        doc["dropped"] = dropped
    _write_json(_planted_path(network), doc)


def rev(issue: dict) -> str:
    """A planted issue's name and evidence as a short digest: the Edit and Remove forms carry
    the one they drew, so a change made since in another tab is refused, naming both."""
    body = json.dumps([issue.get("name"), issue.get("evidence")], separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]


def _text(value, limit: int, what: str, required: bool = True) -> str:
    text = " ".join(str(value or "").split())
    if required and not text:
        raise PlantedRefused(f"{what} is empty")
    if len(text) > limit:
        raise PlantedRefused(f"{what} is {len(text)} characters, over {limit}")
    if any(not ch.isprintable() for ch in text):
        raise PlantedRefused(f"{what} holds a character that is not printable")
    return text


def patterns_of(text: str) -> list:
    """A planted issue's evidence, typed one to a line or separated by spaces or commas: each an
    evidence id or a ``*`` pattern over ids, of one of `ID_KINDS`."""
    items = [p for p in re.split(r"[\s,]+", str(text or "")) if p]
    if not items:
        raise PlantedRefused("no evidence is named: give the ids (or * patterns) it should be "
                             "found by, e.g. link:ctl-1:0000000000000003:3-0000000000000004:3")
    if len(items) > MAX_PATTERNS:
        raise PlantedRefused(f"{len(items)} pieces of evidence are named, over {MAX_PATTERNS}")
    for p in items:
        _text(p, MAX_PATTERN_CHARS, "a piece of evidence")
        kind = p.split(":", 1)[0]
        if kind not in ID_KINDS or ":" not in p:
            raise PlantedRefused(f"{p!r} is not an evidence id or pattern: it starts with one "
                                 f"of {', '.join(k + ':' for k in ID_KINDS)}")
    return items


def add_planted(network: str, name: str, evidence: str, *, actor: str, why: str = "",
                now: float = None, actor_verified: str = "none") -> dict:
    """Keep a planted issue on *network*: ``{"ok", "error", "issue"}``, refused naming why.
    Each change to the sheet keeps how its person was verified (*actor_verified*,
    `identity.actor_verification`; ``none`` when the caller does not say, C3023)."""
    now = time.time() if now is None else now
    try:
        issue = {"id": "pl-" + uuid.uuid4().hex[:12],
                 "name": _text(name, MAX_NAME_CHARS, "the planted issue's name"),
                 "evidence": patterns_of(evidence),
                 "why": _text(why, MAX_NOTE_CHARS, "why", required=False),
                 "by": actor, "at": _iso(now)}
    except PlantedRefused as exc:
        return {"ok": False, "error": str(exc), "issue": None}
    with _lock(network):
        every, history, err = _planted_doc(network)
        if err:
            return {"ok": False, "issue": None, "error": f"the planted issues cannot be read "
                    f"({err}), so none is added"}
        every = every or []
        if sum(not i.get("removed_at") for i in every) >= MAX_PLANTED:
            return {"ok": False, "issue": None,
                    "error": f"{network} has {MAX_PLANTED} planted issues, the most kept"}
        _changed(network, every + [issue], history, "add", issue, actor, now, None,
                 {k: issue[k] for k in ("name", "evidence", "why")}, actor_verified)
    return {"ok": True, "error": "", "issue": issue}


def _held(network: str, pid: str, verb: str):
    """``(every, history, the issue, refusal)`` for a change to planted issue *pid*, under the
    caller's lock: refused, naming why, when the store cannot be read, the id is not one, or no
    issue on the sheet has it."""
    if not _PLANTED_ID.match(str(pid or "")):
        return None, None, None, f"{pid!r} is not a planted issue's id"
    every, history, err = _planted_doc(network)
    if err:
        return None, None, None, f"the planted issues cannot be read ({err}), so none is {verb}"
    hit = next((i for i in every or [] if i.get("id") == pid), None)
    if hit is None:
        return None, None, None, f"no planted issue {pid} on {network}"
    if hit.get("removed_at"):
        return None, None, None, (f"the planted issue {hit.get('name')!r} was removed by "
                                  f"{hit.get('removed_by')} at {hit['removed_at']}, so it is "
                                  f"not {verb}")
    return every, history, hit, ""


def _moved(hit: dict, drawn: str) -> str:
    """A refusal when the issue changed since its form drew it (*drawn*, its `rev`; None: not
    carried), naming both."""
    if drawn is None or drawn == rev(hit):
        return ""
    return (f"the planted issue changed since this form drew it (drawn {drawn}, now {rev(hit)}: "
            f"{hit.get('name')!r}, evidence {' '.join(hit.get('evidence') or [])}); draw the "
            "sheet again and change it there")


def set_why(network: str, pid: str, why: str, *, actor: str, now: float = None,
            actor_verified: str = "none") -> dict:
    """A person's note on why a planted issue was found or missed: ``{"ok", "error"}``, kept on
    the issue (``why_by``, ``why_at``) and in the sheet's history with what it was."""
    now = time.time() if now is None else now
    try:
        note = _text(why, MAX_NOTE_CHARS, "why", required=False)
    except PlantedRefused as exc:
        return {"ok": False, "error": str(exc)}
    with _lock(network):
        every, history, hit, refused = _held(network, pid, "changed")
        if refused:
            return {"ok": False, "error": refused}
        before = {"why": hit.get("why", "")}
        hit.update(why=note, why_by=actor, why_at=_iso(now))
        _changed(network, every, history, "why", hit, actor, now, before, {"why": note},
                 actor_verified)
    return {"ok": True, "error": ""}


def edit_planted(network: str, pid: str, name: str, evidence: str, *, actor: str,
                 drawn: str = None, now: float = None, actor_verified: str = "none") -> dict:
    """Correct a planted issue's name and evidence (C2913): ``{"ok", "error", "issue"}``. The
    same checks as `add_planted`; refused when nothing changes or the issue changed since the
    form drew it (*drawn*, its `rev`). Kept with who and when (``edited_by``, ``edited_at``),
    and in the sheet's history with what it was and what it is. The issue keeps its id and
    when it was planted, so every analysis's sheet reads the corrected evidence."""
    now = time.time() if now is None else now
    try:
        new = {"name": _text(name, MAX_NAME_CHARS, "the planted issue's name"),
               "evidence": patterns_of(evidence)}
    except PlantedRefused as exc:
        return {"ok": False, "error": str(exc), "issue": None}
    with _lock(network):
        every, history, hit, refused = _held(network, pid, "changed")
        refused = refused or _moved(hit, drawn)
        if refused:
            return {"ok": False, "error": refused, "issue": None}
        before = {"name": hit.get("name"), "evidence": list(hit.get("evidence") or [])}
        if before == new:
            return {"ok": False, "issue": None, "error": "the name and evidence are the ones "
                    "kept, so nothing is changed"}
        hit.update(new, edited_by=actor, edited_at=_iso(now))
        _changed(network, every, history, "edit", hit, actor, now, before, new, actor_verified)
    return {"ok": True, "error": "", "issue": hit}


def remove_planted(network: str, pid: str, *, actor: str, drawn: str = None,
                   now: float = None, actor_verified: str = "none", reason: str = "") -> dict:
    """Take a planted issue off the sheet (C2913): ``{"ok", "error", "issue"}``. Nothing is
    deleted: the issue stays in the store marked removed (``removed_by``, ``removed_at``) and
    the sheet's history keeps what it was, with the person's *reason* when they gave one
    (C2959); it leaves the page's counts, both downloads' rows and History › Export's failure
    log (`planted` lists it under *removed*). Refused when the issue changed since the form
    drew it (*drawn*, its `rev`)."""
    now = time.time() if now is None else now
    try:
        reason = _text(reason, 300, "the reason", required=False)
    except PlantedRefused as exc:
        return {"ok": False, "error": str(exc), "issue": None}
    with _lock(network):
        every, history, hit, refused = _held(network, pid, "removed")
        refused = refused or _moved(hit, drawn)
        if refused:
            return {"ok": False, "error": refused, "issue": None}
        before = {k: hit.get(k) for k in ("name", "evidence", "why")}
        hit.update(removed_by=actor, removed_at=_iso(now))
        _changed(network, every, history, "remove", hit, actor, now, before, None,
                 actor_verified, reason=reason)
    return {"ok": True, "error": "", "issue": hit}


def _matches(pattern: str, ident: str) -> bool:
    """Whether the evidence id *ident* answers a planted issue's *pattern*: the id itself (or
    its glob), and for a port (``port:<conn>:<dpid>:<n>``) also that port's counters
    (``rate:<conn>:<dpid>:<n>``), the fact a flood or a load is read from (C4151: a flood's
    finding cites the rate; the 19.13 cases already took a port by its rate, `b4_eval.
    case_issues`). The one rule for the page's sheet, the judge and the evaluation."""
    def one(p):
        return fnmatch.fnmatchcase(ident, p) if "*" in p else ident == p

    return one(pattern) or (pattern.startswith("port:") and one("rate:" + pattern[5:]))


def planted_after(issue: dict, result: dict) -> bool:
    """Whether *issue* was planted after the analysis *result* was made, so it was not there to
    be found (C2956): both times read, the issue's later. The one rule for the page's sheet, its
    downloads, the trace tool's comparison and History › Export (`marks`, `sheets`)."""
    made, at = _epoch((result or {}).get("at")), _epoch(issue.get("at"))
    return made is not None and at is not None and at > made


def marks(issues: list, result: dict, ids: set = None) -> list:
    """Each planted issue against an analysis *result* (`analyse`'s): ``found`` when a kept
    finding cites an id one of its patterns matches (``by`` names those findings), else
    ``missed``; `PLANTED_AFTER` when it was planted after the analysis (`planted_after`),
    neither found nor missed; ``in_collection`` False when none of its patterns matches an id
    the snapshot holds (*ids*; None when the snapshot is not read). No result: ``not
    analysed``."""
    out = []
    for issue in issues or []:
        row = dict(issue, found="not analysed", by=[], in_collection=None)
        if result and result.get("ok") and planted_after(issue, result):
            row["found"] = PLANTED_AFTER
        elif result and result.get("ok"):
            by = [f["finding"] for f in result.get("findings") or []
                  if any(_matches(p, e) for p in issue.get("evidence") or []
                         for e in f.get("evidence") or [])]
            row.update(found="found" if by else "missed", by=by)
        if ids is not None:
            row["in_collection"] = any(_matches(p, e) for p in issue.get("evidence") or []
                                       for e in ids)
        out.append(row)
    return out


def _sheet_rows(network: str) -> tuple:
    latest = _latest(network)
    result = analysis(network, latest.get("analysis") or "")
    snap = snapshot(network, result.get("snapshot_id") or "").get("snapshot") if result else None
    rows = marks(planted(network)["issues"], as_checked(result),
                 evidence_ids(snap) if snap else None)
    return result, rows


def again_words(result: dict) -> str:
    """What a download says when its sheet is marked from a re-check (`as_checked`), or ""."""
    again = (result or {}).get("rechecked")
    if not (result and result.get("ok") and isinstance(again, dict)):
        return ""
    return (f"checked again {again.get('at')} by {again.get('by')}, no new AI call: found and "
            f"missed are marked from that check; the first check kept "
            f"{len(result.get('findings') or [])} findings and dropped {result.get('dropped', 0)}")


#: Past this, the latest kept snapshot is old: the card says how old and asks for a collection
#: first (C4135: an analysis of a snapshot 9 days old read as the network's state; the
#: operator's choice, 2026-11-25: "c4135-age: (b), 1 hour").
SNAPSHOT_OLD_AFTER_S = 3600


def snapshot_age(snap: dict, now: float) -> dict:
    """``{"old", "words"}`` for *snap* (a snapshot's summary): whether it was collected more
    than `SNAPSHOT_OLD_AFTER_S` before *now*, and its age in words (`endpoints._ago`: "9 days
    ago"). A collection time that cannot be read is old, said so: what cannot be dated is never
    drawn as current."""
    from modules.endpoints import _ago

    stamp = _epoch((snap or {}).get("collected_at"))
    if stamp is None:
        return {"old": True, "words": "at a time that cannot be read"}
    return {"old": now - stamp > SNAPSHOT_OLD_AFTER_S, "words": _ago(now - stamp)}


def _epoch(at) -> float:
    try:
        import calendar

        return float(calendar.timegm(time.strptime(str(at)[:19], "%Y-%m-%dT%H:%M:%S")))
    except (TypeError, ValueError):
        return None


def sheets(network: str, from_s: float = None, to_s: float = None) -> dict:
    """Every kept analysis of *network* (B1's and the trace tool's, ``analyses/``) made from
    *from_s* to *to_s* (epochs, *to_s* exclusive; None is unbounded), each with its
    planted-issue sheet (`marks`, the snapshot not read): ``{"state": "ok"|"absent"|
    "unreadable", "error", "sheets": [{"analysis", "rows"}]}``, oldest first. An issue planted
    after an analysis was made is marked `PLANTED_AFTER` on its sheet, by `marks` as the page
    and the downloads mark it (C2956): it was not there to be found, so it is not a miss. An
    issue a person removed is on no sheet (C2913). A read
    (C2945): History › Export's failure log lists every planted issue each analysis missed. An
    analysis or the planted issues that cannot be read is said in *error*, the rest still
    read, never a shorter list said whole. An analysis checked again (`recheck`) is marked
    from that check (`as_checked`), its record (``rechecked``) saying when and by whom."""
    issues = planted(network)
    errors = [f"the planted issues: {issues['error']}"] if issues["state"] == "unreadable" else []
    folder = os.path.join(_dir(network), "analyses")
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json"))
    except FileNotFoundError:
        names = []
    except OSError as exc:
        names, errors = [], errors + [f"the analyses: {type(exc).__name__}: {exc}"]
    found = []
    for name in names:
        got, err = _read_json(os.path.join(folder, name))
        if err or not isinstance(got, dict):
            errors.append(f"the analysis {err or name + ': not an object'}")
            continue
        at = _epoch(got.get("at"))
        if at is None or (from_s is not None and at < from_s) or (to_s is not None
                                                                   and at >= to_s):
            continue
        found.append({"analysis": got, "rows": marks(issues["issues"], as_checked(got))})
    found.sort(key=lambda s: (_epoch(s["analysis"].get("at")), s["analysis"].get("id") or ""))
    state = "unreadable" if errors else "ok" if names or issues["state"] == "ok" else "absent"
    return {"state": state, "error": "; ".join(errors), "sheets": found}


def sheet_csv(network: str, *, by: str, now: float = None) -> str:
    """The planted-issue sheet as CSV: its first lines name the network, the analysis, its
    snapshot and call, when it was made and by whom; then one row per planted issue."""
    now = time.time() if now is None else now
    result, rows = _sheet_rows(network)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["# network", network])
    w.writerow(["# analysis", result.get("id", "none"), "snapshot", result.get("snapshot_id", ""),
                "call", result.get("call_id", ""), "model", result.get("model", "")])
    w.writerow(["# made", _iso(now), "by", by])
    if again_words(result):
        w.writerow(["# marks", again_words(result)])
    w.writerow(["planted", "found", "evidence", "found by", "in the collection", "why"])
    for r in rows:
        w.writerow([r["name"], r["found"], " ".join(r["evidence"]), " | ".join(r["by"]),
                    {True: "yes", False: "no", None: "not read"}[r["in_collection"]], r["why"]])
    # The sheet's changes, as the Markdown lists them (C2957): a removal or a correction is in
    # either download, never in one of two.
    got = planted(network)
    history = got["history"]
    if history:
        w.writerow([])
        w.writerow(["# changes to the sheet"])
        if got.get("dropped_words"):
            w.writerow(["# " + got["dropped_words"]])
        w.writerow(["when", "who", "what"])
        for c in changes(history):
            w.writerow([c["at"], c["by"], c["words"]])
    return buf.getvalue()


def _md(text) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ")


def sheet_markdown(network: str, *, by: str, now: float = None) -> str:
    """The planted-issue sheet as Markdown, with the same header facts as `sheet_csv`."""
    now = time.time() if now is None else now
    result, rows = _sheet_rows(network)
    checked = as_checked(result)
    lines = [f"# Planted issues on {_md(network)}", "",
             f"- Analysis: {result.get('id', 'none')} (snapshot {result.get('snapshot_id', '-')}, "
             f"collected {result.get('collected_at', '-')}; call {result.get('call_id', '-')}, "
             f"{result.get('model', '-')})",
             f"- Findings kept: {len(checked.get('findings') or [])}; dropped by the check: "
             f"{checked.get('dropped', 0)}"]
    if again_words(result):
        lines.append(f"- Marks: {_md(again_words(result))}")
    lines += [f"- Planted: {tally(rows)['words']}",
              f"- Made {_iso(now)} by {_md(by)}", "",
              "| Planted | Found | Evidence | Found by | In the collection | Why |",
              "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| " + " | ".join(_md(x) for x in (
            r["name"], r["found"], " ".join(r["evidence"]), "; ".join(r["by"]) or "-",
            {True: "yes", False: "no", None: "not read"}[r["in_collection"]],
            r["why"] or "-")) + " |")
    got = planted(network)
    history = got["history"]
    if history:
        lines += ["", "## Changes to the sheet", ""]
        if got.get("dropped_words"):
            lines += [_md(got["dropped_words"]) + ".", ""]
        lines += ["| When | Who | What |", "|---|---|---|"]
        lines += [f"| {_md(c['at'])} | {_md(c['by'])} | {_md(c['words'])} |"
                  for c in changes(history)]
    return "\n".join(lines) + "\n"


def tally(rows: list) -> dict:
    """A sheet's counts (`marks`' rows): found, missed, and planted after the analysis
    (C2956), which is neither; ``words`` the line the page and the Markdown draw."""
    n = {k: sum(r["found"] == v for r in rows)
         for k, v in (("found", "found"), ("missed", "missed"), ("after", PLANTED_AFTER))}
    words = f"{n['found']} found · {n['missed']} missed"
    if n["after"]:
        words += f" · {n['after']} {PLANTED_AFTER}"
    return dict(n, words=words)


def _quoted(value) -> str:
    return "“" + str(value or "") + "”"


def change_words(entry: dict) -> str:
    """One entry of the sheet's history in words, with what it was and what it is (C2913)."""
    before, after = entry.get("before") or {}, entry.get("after") or {}
    name, action = _quoted(entry.get("name")), entry.get("action")
    if action == "add":
        return f"added {name}, evidence {' '.join(after.get('evidence') or [])}"
    if action == "why":
        return f"saved why on {name}: {_quoted(before.get('why'))} → {_quoted(after.get('why'))}"
    if action == "edit":
        parts = []
        if before.get("name") != after.get("name"):
            parts.append(f"name {_quoted(before.get('name'))} → {_quoted(after.get('name'))}")
        if before.get("evidence") != after.get("evidence"):
            parts.append(f"evidence {' '.join(before.get('evidence') or [])} → "
                         f"{' '.join(after.get('evidence') or [])}")
        return f"edited {name}: " + "; ".join(parts)
    if action == "remove":
        why = f", because {_quoted(entry['reason'])}" if entry.get("reason") else ""
        return (f"removed {name}{why} (it was evidence "
                f"{' '.join(before.get('evidence') or [])}; kept in the network's "
                "planted-issue record)")
    return f"{action} {name}"


def changes(history: list) -> list:
    """The sheet's history newest first, each ``{"at", "by", "action", "words"}``: *by* is the
    person with how they were verified when that was not a verified sign-in (C3023, History's
    one form, `history_sources._who`; an entry kept before that was recorded says so)."""
    from modules.history_sources import _who

    return [{"at": e.get("at"), "by": _who(e.get("by") or "", e.get("by_verified", "")),
             "action": e.get("action"), "words": change_words(e)}
            for e in reversed(history or [])]


# ───────────────────────────────────────────────────────────────────────────── the page's view

def view(network: str, now: float = None) -> dict:
    """What board I's region draws, from the network's small files only (no controller call, no
    write): the latest snapshot's summary and estimate, a collection running, the latest
    analysis and the planted issues marked against it. An analysis checked again (`recheck`)
    carries both checks (``result`` and its ``rechecked``); the planted issues are marked from
    the re-check (`as_checked`), which the card says."""
    from modules.ai import profiles
    from modules.ai import sdn_analyst_tools

    latest = _latest(network)
    result = analysis(network, latest.get("analysis") or "")
    snap_sum = latest.get("snapshot") or {}
    issues = planted(network)
    # C2917: the page says a missed issue's evidence is not in the snapshot, as the sheet does,
    # so it reads the analysed snapshot's ids (a kept file) when there is an issue to mark.
    snap = (snapshot(network, result.get("snapshot_id") or "").get("snapshot")
            if result and issues["issues"] else None)
    rows = [dict(r, rev=rev(r)) for r in marks(issues["issues"], as_checked(result),
                                                evidence_ids(snap) if snap else None)]
    tools = sdn_analyst_tools.view_part(network, latest, snap_sum, result)
    tool_rows = marks(issues["issues"], as_checked(tools["result"]))
    counts = tally(rows)
    now = time.time() if now is None else now
    return {"network": network, "snapshot": snap_sum, "running": running(network, now),
            # C4135: the latest snapshot's age, and whether it is old.
            "snapshot_age": (snapshot_age(snap_sum, now) if snap_sum.get("id")
                             else {"old": False, "words": ""}),
            "collect_failed": latest.get("collect_failed") or {},
            # C3001: how many snapshots are kept (the folder's listing, no file read), and a
            # collection History could not be given a record of.
            "kept": kept(network), "unrecorded": latest.get("unrecorded") or "",
            "result": result, "planted": rows, "planted_state": issues["state"],
            "planted_error": issues["error"],
            "found": counts["found"], "missed": counts["missed"], "after": counts["after"],
            "changes": changes(issues["history"]), "removed": len(issues["removed"]),
            "dropped_words": issues.get("dropped_words") or "",
            "model_words": profiles.profile(profiles.task(FEATURE)["model"])["words"],
            "stale": bool(result and snap_sum and result.get("snapshot_id") != snap_sum.get("id")),
            "tools": dict(tools, found=sum(r["found"] == "found" for r in tool_rows),
                          missed=sum(r["found"] == "missed" for r in tool_rows))}
