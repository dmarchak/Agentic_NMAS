"""Link failure on an SDN fabric (Lab 9 B3; board F of docs/boards/lab9-sdn.html): the fifth
detection rule, ``link_down``, and its response, which verifies the reroute. Deterministic: no
AI call is made for a link that went down (it is a fact the switches report, not a judgement).

**The rule** (`rule`, run by `detect.observe` over the loop's collection, which asks for link
status: `closed_loop.collect_threat_data(links=True)`, each switch's port descriptions and each
connection's discovered links; the same read the analyst's collection makes, C2903). A link is
one the topology HELD: listed by the controller's link discovery in this collection or an
earlier one (kept in the detection state, ``links``, per connection; `held`). It is **down**
when, in a collection that read its ends:
- either end's port reports its link down (the state's LINK_DOWN bit, never LIVE, C2602) or is
  administratively down (the config's PORT_DOWN bit), or is no longer listed by its switch, or
  its switch is no longer connected to the controller: confidence high, at once;
- or the controller no longer lists the link while both ports report up, for `GONE_READS`
  collections in a row (one read without it can be link discovery's own timing): confidence
  lower, saying so.
A link one of whose switches' port descriptions could not be read, or a connection whose links
could not be read, is not judged: it keeps firing if it was, and resolves only when a
collection that read it shows it listed and both ports up. A collection that did not ask for
link status (the SDN reader's, an older one) judges no link. One link is one detection, its
ends in one order (`link_key`), whichever end reported it: never one per side.

**What a detection carries** beyond the other rules' fields: ``link`` (its key, both ends with
each one's state in words, and how it went: ``down`` or ``gone``) and ``affected``: the hosts
the controller's topology lists on each end's switch, each by its address (its first IPv4,
else its first global IPv6, `detect.host_address`: IPv4 and IPv6 alike) and MAC.

**The response** (`verify`): the network's forwarding application (Lab 9's fabric_forwarding,
lab/lab9/apps/fabric_forwarding: "rerouting on link down") recomputes every path at once when
a port goes down, overwriting its own flows. So Mercury does not install a second reroute: two
writers of one flow would fight, and the app owns its flows by cookie. Mercury's automated
response is to **verify** that the reroute happened, from the trace over the controller's flow
tables (`modules/sdn/trace.py`, the SDN reader's stored read: no controller call), for every
pair of hosts the fabric lists that is **countable** (at most `MAX_PAIRS` traced, the rest
counted): each must be delivered, on a path that does not leave by either end of the failed
link. A pair is countable only when both its hosts' own edge ports are up and it was delivered
before the failure (C4402: the Lab 9 rehearsal's verify read "not rerouted" for a reroute that
worked, because two hosts Ryu still listed sat behind a port that was down, and no trace
between them could ever deliver; Ryu keeps a host it learned until it restarts, C2026). The
rest are **excluded**, each named with why, never failures:
- a host whose own edge port the loop's latest pass read link down, administratively down or
  no longer listed, or whose switch left the controller (`_port_state`, over the port
  descriptions the loop's pass read and `keep_pass` kept: the SDN reader's stored read carries
  no port state);
- a pair not delivered, or not traced, before the failure, by the card's ``before``: the
  newest read of the flow tables the loop kept (`keep_pass`, every pass, each new read of the
  SDN reader traced once, `KEEP_READS` kept) that still listed the link and is no later than
  the detection (`before_for`, recorded on the card when it opens). A card opened before the
  loop kept reads, or with no such read, cannot count a pair, and says why, final at once.
A host is known by its MAC, its address for words only (`_mac`; the independent review of
e538e0990): Ryu learns an IPv4 by ARP after an IPv6, and keeps a stale entry sharing a live
host's address under another MAC; each pair is traced by its MACs.
The outcome is one of `OUTCOMES`:
- ``rerouted``: every countable pair checked is delivered on another path;
- ``not_rerouted``: a pair delivered before the failure is not delivered now (the trace's words
  name where it ended), both its hosts' ports read up by the loop no more than `PORTS_SLACK_S`
  before the flow tables judged; with the port states unknown or older, a pair that fails is
  ``cannot_tell``, its words saying the ports were not read (a host unplugged while the loop
  was stopped is not a failed reroute). Every answer past the ``before`` names the port
  states' time, or that they are not known;
- ``cannot_tell``: none failed, and the trace cannot follow at least one (a group, NORMAL); or
  no pair is countable (all excluded, or no read from before the failure), the words saying why;
- ``pending``: the stored read is from before the failure, or still lists the link: Mercury
  waits for the next read (every 30 s), never judging the old tables as the new. A person's
  press does not wait (`verify_now`, the operator's report from the Lab 9 hardware, 2026-11-20:
  the card sat on "verifying" until it was pressed again): when the stored read is from before
  the failure, the press has the SDN reader read the flow tables again now (its own run,
  `read_flows_again`, bounded) and judges on that read; a read again that fails or does not
  answer in its bound is said in place ("Couldn't read the flow tables now: <why>"), the answer
  from the older read kept and labelled as older than the failure;
- ``no_pairs``: fewer than two hosts are listed, so there is no path to check.
Every answer says which read it was judged on and its age (``judged_on``): the SDN reader's
stored read, or the flow tables read again on this press, each with its time against the
failure's detection time (`read_words`), so an answer from a read older than the failure never
looks current.
**Nothing is written by the response, so nothing is rolled back:** a verify that fails, or is
not answered within `VERIFY_WINDOW_S`, is the person's (the card says what the trace found),
never retried as a write.

**The modes** (`modes.decide`, the same guard as every response): in AUTO (on, on a network
marked lab), the loop verifies at each pass from the detection until the outcome is final
(``rerouted``; a card with no ``before``, at once; anything else once `VERIFY_WINDOW_S` has
passed, "not rerouted within" only for ``not_rerouted``, else "not verified as rerouted
within"), and records each outcome
as Mercury's; in HITL (the default) the card awaits a person, whose Verify the reroute runs the
same check (`sdn_v2.link_verify`). Either way the card stays until the link is listed and up
again (``restored``, the detection resolving) or a person dismisses it with a reason.

**The store** (``sdn_links.jsonl`` in the network's folder): append-only, owner-only, under a
cross-process lock: ``down`` (the detection, its ``before`` among it from C4402 on, the mode
decided and why), any number of ``verified`` (who, the outcome, its words, the pairs and the
read's time), then one of ``restored`` or ``dismissed`` (who and why). `open_rows` reads the
cards still open. **The kept reads** (``sdn_link_reads.json``, `READS_FILE`, beside it): per
connection, the port states the loop's latest pass read and the last `KEEP_READS` reads of the
SDN reader with the host pairs each delivered; replaced whole under a cross-process lock by the
loop's pass only, and only when a kept read or a port state changed (a pass that read the same
port states sets the file's modification time to its own, `kept_ports`' time for them);
connections the network no longer has dropped. A single-writer cache the next passes rebuild:
an unreadable one is kept aside once, said once, and rebuilt by the pass (`keep_pass`).
"""

import json
import logging
import os
import secrets
import time
from modules import filestore

log = logging.getLogger(__name__)

RULE = "link_down"
#: Collections in a row the controller may not list a link whose ports report up before it is
#: called down (board F: "a link gone for 2 reads").
GONE_READS = 2
STORE_FILE = "sdn_links.jsonl"
#: The response's one action: a read, so its risk is the least (AUTO's low class allows it).
ACTION = "verify_reroute"
RISK = "low"
OUTCOMES = ("rerouted", "not_rerouted", "cannot_tell", "pending", "no_pairs")
#: The outcomes after which AUTO stops verifying (the rest wait for the deadline).
FINAL = ("rerouted",)
#: The most host pairs one verify traces (ordered pairs: 4 hosts make 12); the rest counted.
MAX_PAIRS = 12
#: How long AUTO keeps verifying a link's reroute before leaving it to a person: about 2.5
#: times the SDN reader's interval (30 s, `readers/sdn_controllers.INTERVAL_SECONDS`), so its
#: stored read has been taken at least twice after the failure. Not measured on the lab's
#: hardware yet: the five-minute run measures it.
VERIFY_WINDOW_S = 75
#: An end's states that make a link down, each in words.
DOWN_STATES = {"link_down": "reports its link down (LINK_DOWN)",
               "admin_down": "is administratively down (PORT_DOWN)",
               "port_gone": "is no longer listed by its switch",
               "switch_gone": "is on a switch no longer connected to the controller"}
CLOSED = ("restored", "dismissed")
#: How long a press waits for the SDN reader's read again when the reader has no timed run to
#: take 2.5x of (`reader_job.answer_bound`, which answers every other case): the reader's own
#: interval (`readers/sdn_controllers.INTERVAL_SECONDS`), within which its schedule reads anyway.
READ_AGAIN_FALLBACK_S = 30
#: The spacing of the press's checks on its read again (`reader_job.request_in_flight`).
READ_AGAIN_POLL_S = 0.2
#: The reads the loop keeps for a card's ``before`` (`keep_pass`).
READS_FILE = "sdn_link_reads.json"
#: How many of the SDN reader's reads the loop keeps per connection, derived, not measured: a
#: read is kept at most once a pass, and a link is called down at most `GONE_READS` passes after
#: the first pass whose collection missed it; one more for a read that landed between the
#: failure and that first pass's collection, and one for the read from before the failure.
KEEP_READS = GONE_READS + 2
#: Why a card with no ``before`` counts no pair: it was opened by a release before C4402.
NO_BEFORE_WHY = ("this card was opened before Mercury kept which host pairs the fabric "
                 "delivered before a link failure, so no pair can be judged as broken by it; "
                 "the next link failure's card can")
#: How much older than the flow tables judged the hosts' port states may be and still be read
#: as current (C4402's review): one SDN reader interval
#: (`readers/sdn_controllers.INTERVAL_SECONDS`). A running loop reads them every pass (10 s by
#: default, `loop.DEFAULT_INTERVAL`), so they are older than that only when the loop is stopped
#: or runs slower than the reader; then a pair that fails is never called a failure.
PORTS_SLACK_S = 30
#: A pair's state before the failure in an excluded pair's words.
BEFORE_STATE_WORDS = {"not_delivered": "not delivered",
                      "cannot_tell": "the trace could not follow it",
                      "error": "not traced"}


# ───────────────────────────────────────────────────────────────────────────── the rule

def _end(port: dict) -> dict:
    from modules.sdn.drivers.base import dpid_hex, parse_dpid

    dpid = parse_dpid(port.get("dpid"))
    return {"dpid": dpid, "dpid_hex": dpid_hex(dpid), "port_no": port.get("port_no"),
            "name": str(port.get("name") or "")}


def _end_key(end: dict) -> str:
    return f"{end['dpid_hex']}:{end['port_no']}"


def link_key(a: dict, b: dict) -> str:
    """One link's key whichever way it is listed: its two ends in order."""
    return "-".join(sorted((_end_key(a), _end_key(b))))


def discovered(links: list) -> dict:
    """``{key: {"ends": [a, b]}}``: the links a controller lists, each direction one link."""
    out = {}
    for l in links or []:
        try:
            a, b = _end(l["src"]), _end(l["dst"])
        except Exception:                             # noqa: BLE001 (a link not read is no link)
            continue
        key = link_key(a, b)
        if key not in out:
            out[key] = {"ends": sorted([a, b], key=_end_key)}
    return out


def end_words(end: dict, named=None) -> str:
    """One end in words: its switch, then its port and the port's name. A switch *named*
    (``named(end)``, the page's one namer) gives a name is said "name (datapath id)", any other
    by its datapath id alone (C2962)."""
    port = f"port {end['port_no']}" + (f" ({end['name']})" if end.get("name") and
                                        str(end["name"]) != str(end["port_no"]) else "")
    name = (named(end) if named else "") or ""
    return f"{name} ({end['dpid_hex']}) {port}" if name else f"{end['dpid_hex']} {port}"


def link_words(ends: list, named=None) -> str:
    return " to ".join(end_words(e, named) for e in ends)


def link_title(ends: list, named=None) -> str:
    """The link in a card's heading: each end's switch and port number (C3543: with both port
    names it ran to 75 characters; the detection's words, under it, name the ports). A switch
    *named* (``named(end)``) gives a name is said by it (C3010), any other by its datapath id."""
    return " to ".join(f"{(named(e) if named else '') or e['dpid_hex']} port {e['port_no']}"
                       for e in ends)


def _port_state(ctl: dict, end: dict) -> tuple:
    """``(state, words)`` of one end in this collection: ``up``, one of `DOWN_STATES`, or
    ``unread`` (its switch's port descriptions not read, said why)."""
    sw = next((s for s in ctl.get("switches") or [] if s.get("dpid") == end["dpid"]), None)
    if sw is None:
        return "switch_gone", DOWN_STATES["switch_gone"]
    if "port_desc" not in sw:
        return "unread", "its switch's port descriptions were not asked for"
    if sw.get("port_desc_error"):
        return "unread", f"its switch's port descriptions could not be read: " \
                         f"{sw['port_desc_error']}"
    port = next((p for p in sw.get("port_desc") or []
                 if str(p.get("port_no")) == str(end["port_no"])), None)
    if port is None:
        return "port_gone", DOWN_STATES["port_gone"]
    if not port.get("link_up", True):
        return "link_down", DOWN_STATES["link_down"]
    if not port.get("admin_up", True):
        return "admin_down", DOWN_STATES["admin_down"]
    return "up", "reports its link up"


def affected(topo, connection: str, ends: list) -> list:
    """The hosts the controller's topology (*topo*, `topology.stored`'s) lists on each end's
    switch: ``[{"address", "mac", "dpid_hex", "port_no"}]``, by `detect.host_address` (IPv4
    first, else a global IPv6), sorted; a host with no such address is named by its MAC."""
    from modules.sdn import detect
    from modules.sdn.drivers.base import dpid_hex

    dpids = {e["dpid"] for e in ends}
    ctl = next((c for c in (topo or {}).get("controllers") or []
                if c.get("name") == connection), None) or {}
    out = []
    for h in ctl.get("hosts") or []:
        try:
            dpid = int(h.get("dpid"))
        except (TypeError, ValueError):
            continue
        if dpid not in dpids:
            continue
        out.append({"address": detect.host_address(h), "mac": str(h.get("mac") or "").lower(),
                    "dpid_hex": dpid_hex(dpid), "port_no": h.get("port_no")})
    return sorted(out, key=lambda h: (h["dpid_hex"], str(h["port_no"]), h["address"], h["mac"]))


def rule(collected: dict, held: dict = None, topo: dict = None) -> dict:
    """The link-down rule over *collected* (`collect_threat_data(links=True)`'s answer), with
    *held* the links the topology held before (the detection state's ``links``: ``{connection:
    {key: {"ends", "first_seen", "last_seen", "gone"}}}``). ``{"detections", "judged", "held",
    "notes"}``: *judged* each link's scope (``link:<connection>:<key>``) this collection judged;
    *held* the state to keep."""
    from modules.sdn import closed_loop, detect

    held = {c: dict(v) for c, v in (held or {}).items()}
    at = collected.get("collected_at") or ""
    out = {"detections": [], "judged": set(), "held": held, "notes": []}
    for ctl in collected.get("controllers") or []:
        conn = ctl.get("connection") or ""
        if "links" not in ctl:
            continue                                  # link status not asked for: not judged
        mine = {k: dict(v) for k, v in (held.get(conn) or {}).items()}
        if ctl.get("links_error"):
            out["notes"].append(f"{conn}'s links could not be read ({ctl['links_error']}), so "
                                "no link was judged")
            held[conn] = mine
            continue
        listed = discovered(ctl.get("links"))
        for key, link in listed.items():
            entry = mine.setdefault(key, {"ends": link["ends"], "first_seen": at,
                                          "last_seen": at, "gone": 0})
            entry["ends"], entry["last_seen"] = link["ends"], at
        for key in sorted(mine):
            entry = mine[key]
            ends = entry["ends"]
            states = [_port_state(ctl, e) for e in ends]
            if any(s == "unread" for s, _w in states):
                continue
            present = key in listed
            entry["gone"] = 0 if present else int(entry.get("gone") or 0) + 1
            out["judged"].add(scope(conn, key))
            down = [(e, s, w) for e, (s, w) in zip(ends, states) if s in DOWN_STATES]
            if not down and (present or entry["gone"] < GONE_READS):
                continue
            how = "down" if down else "gone"
            first = down[0][0] if down else ends[0]
            sw = next((s for s in ctl.get("switches") or [] if s.get("dpid") == first["dpid"]),
                      None) or next((s for s in ctl.get("switches") or []
                                     if s.get("dpid") in {e["dpid"] for e in ends}), None) \
                or {"dpid": first["dpid"], "dpid_hex": first["dpid_hex"]}
            said = "; ".join(f"{end_words(e)} {w}" for e, w in
                             [(e, w) for e, (s, w) in zip(ends, states) if s in DOWN_STATES])
            listed_words = ("the controller still lists the link" if present else
                            f"the controller no longer lists the link ({entry['gone']} "
                            f"read{'s' if entry['gone'] != 1 else ''})")
            words = (f"link {link_words(ends)} ({conn}) is down: "
                     + (f"{said}; {listed_words}" if down else
                        f"{listed_words}, though both its ports report up"))
            evidence = [closed_loop.port_ref(conn, e["dpid"], e["port_no"]) for e, (s, _w)
                        in zip(ends, states) if s not in ("switch_gone",)]
            out["detections"].append(detect._detection(
                RULE, collected, ctl, sw, subject=("link", key), scope=scope(conn, key),
                words=words, port=first["port_no"],
                measurement={"what": "the link's state", "value": how, "unit": "",
                             "gone_reads": entry["gone"]},
                threshold={"what": "collections in a row a link may be unlisted, its ports up, "
                                   "before it is called down", "value": GONE_READS,
                           "unit": "reads"},
                confidence="high" if down else "lower",
                confidence_why=("the switch's own port description (its LINK_DOWN or "
                                "PORT_DOWN bit, or the port or switch gone)" if down else
                                "the controller's link discovery alone: both ports report up, "
                                "so this may be discovery's own timing"),
                evidence=evidence,
                link={"key": key, "how": how, "since": entry.get("down_since") or at,
                      "ends": [dict(e, state=s, words=w) for e, (s, w) in zip(ends, states)]},
                affected=affected(topo, conn, ends)))
            entry["down_since"] = entry.get("down_since") or at
        for key, entry in mine.items():
            if key in listed and all(_port_state(ctl, e)[0] == "up" for e in entry["ends"]):
                entry.pop("down_since", None)
        held[conn] = mine
    return out


def scope(connection: str, key: str) -> str:
    """What the rule judges for one link: its connection and key."""
    return f"link:{connection}:{key}"


# ───────────────────────────────────────────────────────────────────────────── the store

def _path(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), STORE_FILE)


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _epoch(text):
    try:
        import calendar

        return float(calendar.timegm(time.strptime(str(text), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def _append(network: str, row: dict) -> dict:
    from modules.config import open_secure
    from modules.filestore import PathLock

    path = _path(network)
    filestore.make_dirs(os.path.dirname(path))
    with PathLock(path):
        with open_secure(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True, default=str) + "\n")
    return row


def _rows(network: str) -> dict:
    path = _path(network)
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        with open(path, encoding="utf-8") as fh:
            return {"state": "ok", "error": "",
                    "rows": [json.loads(line) for line in fh if line.strip()]}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{STORE_FILE}: {exc}"}


def open_rows(network: str) -> dict:
    """The link-failure cards still open, oldest first: ``{"state", "error", "rows"}``, each
    its ``down`` row with ``verify`` (its latest ``verified`` row, or None) and ``verifies``
    (how many)."""
    got = _rows(network)
    cards = {}
    for r in got["rows"]:
        rid = r.get("id")
        if r.get("kind") == "down":
            cards[rid] = dict(r, verify=None, verifies=0)
        elif rid not in cards:
            continue
        elif r.get("kind") == "verified":
            cards[rid] = dict(cards[rid], verify=r, verifies=cards[rid]["verifies"] + 1)
        elif r.get("kind") in CLOSED:
            cards.pop(rid, None)
    return dict(got, rows=list(cards.values()))


def open_down(network: str, d: dict, *, mode: str, why: str, now: float = None) -> dict:
    """A card for link-down detection *d*, in *mode* (``auto`` or ``hitl``, *why* the mode's
    words); one per detection key: a second for a key already open is that one."""
    for r in open_rows(network)["rows"]:
        if (r.get("detection") or {}).get("key") == d.get("key"):
            return r
    now = time.time() if now is None else now
    return _append(network, {"kind": "down", "id": f"link-{secrets.token_hex(5)}",
                             "at": _iso(now), "detection": d, "mode": mode, "why": why,
                             "action": ACTION})


def record_verify(network: str, rid: str, got: dict, *, actor: str, now: float = None) -> dict:
    """Keep verify's answer *got* on card *rid*, as *actor* (a verified person's, or Mercury's
    in AUTO)."""
    now = time.time() if now is None else now
    return _append(network, {"kind": "verified", "id": rid, "at": _iso(now), "actor": actor,
                             **{k: got.get(k) for k in ("outcome", "words", "pairs", "checked",
                                                       "total", "read_at", "final",
                                                       "failure_at", "judged_on", "fresh",
                                                       "read_error", "counted", "excluded",
                                                       "before_at", "ports_at")}})


def close(network: str, rid: str, how: str, *, actor: str, why: str = "",
          now: float = None, actor_verified: str = "none") -> dict:
    """Close card *rid*: ``restored`` (the link is listed and up again: the system's) or
    ``dismissed`` (a person's, with a reason, kept with how they were verified:
    *actor_verified*, `identity.actor_verification`, ``none`` when the caller does not say;
    C3023)."""
    if how not in CLOSED:
        raise ValueError(f"a link-failure card is restored or dismissed, not {how!r}")
    if how == "dismissed" and not (why or "").strip():
        raise ValueError("a dismissal names its reason")
    if not any(r.get("id") == rid for r in open_rows(network)["rows"]):
        raise ValueError(f"no link-failure card {rid!r} is open on {network}")
    now = time.time() if now is None else now
    row = {"kind": how, "id": rid, "at": _iso(now), "actor": actor, "why": (why or "").strip()}
    if how == "dismissed":
        row["actor_verified"] = actor_verified
    return _append(network, row)


# ───────────────────────────────────────────────────────────────────────────── the verify

def _name(h: dict) -> str:
    """A host as the trace is asked for it: its first IPv4, else its first global IPv6, else
    its MAC (`detect.host_address`)."""
    from modules.sdn import detect

    return detect.host_address(h) or str(h.get("mac") or "")


def _host_pairs(ctl: dict) -> tuple:
    """``(hosts, pairs, unaddressed)`` of one controller of `trace.fabric`'s: the hosts it lists
    with an address in name order, every ordered pair of two of them, and how many it lists
    with none (a host with only a link-local address is not a trace's end: counted, never
    traced; Ryu keeps a host it learned once until it restarts, C2026)."""
    from modules.sdn import detect

    listed = list(ctl.get("hosts") or [])
    hosts = sorted((h for h in listed if detect.host_address(h)),
                   key=lambda h: (_name(h), h.get("mac", "")))
    pairs = [(a, b) for a in hosts for b in hosts if a is not b and a.get("mac") != b.get("mac")]
    return hosts, pairs, len(listed) - len(hosts)


def _mac(h: dict) -> str:
    """A host's key (C4402's review): its MAC, lower case. Its address is for words only: Ryu
    learns a host's IPv4 by ARP after its IPv6, and keeps a stale entry with the same address
    as a live one under another MAC until it restarts (C2026)."""
    return str(h.get("mac") or "").lower()


def _trace_pair(fab: dict, network: str, a: dict, b: dict, ends=()) -> dict:
    """One pair traced over *fab* (`trace.over`, the walk `trace.trace` makes over the stored
    read), each host asked by its MAC (unambiguous where a stale entry shares its address; the
    packet's family is IPv4 where both have one, else IPv6, `trace.packet_of`): ``{"source",
    "destination", "state", "words", "dpids", "via"}``, the ends by address, *state* ``crosses``
    when it is delivered by a path leaving by one of *ends* (the failed link's ``(dpid, port)``),
    *via* each ``[dpid, port]`` the delivered path leaves by (kept with a read, so a later
    failure's verify traces first the pairs whose path crossed its link, C4128)."""
    from modules.sdn import trace

    src, dst = _name(a), _name(b)
    t = trace.over(fab, network, _mac(a) or src, _mac(b) or dst)
    crosses, via = False, []
    if t.get("ok") and t.get("state") == "delivered":
        branch = next(x for x in t["branches"] if x["outcome"] == "delivered")
        via = [[h["dpid"], h["out_port"]] for h in branch["hops"]]
        crosses = any((h["dpid"], h["out_port"]) in ends for h in branch["hops"])
    state = "error" if not t.get("ok") else "crosses" if crosses else t.get("state")
    words = t.get("words") if t.get("ok") else f"not traced: {t.get('error')}"
    if crosses:
        words = f"{words}: it still leaves by an end of the failed link"
    return {"source": src, "destination": dst, "state": state, "words": words,
            "dpids": t.get("dpids") or [], "via": via}


def _ports_kept(ctl: dict, at: str) -> dict:
    """One connection's port states as a pass's collection (`collect_threat_data(links=True)`)
    read them, in the shape `_port_state` reads, with the collection's time *at*."""
    out = []
    for s in ctl.get("switches") or []:
        sw = {"dpid": s.get("dpid")}
        if "port_desc" in s:
            sw.update(port_desc_error=s.get("port_desc_error") or "", port_desc=[
                {k: p.get(k) for k in ("port_no", "name", "link_up", "admin_up")}
                for p in s.get("port_desc") or []])
        out.append(sw)
    return {"at": at, "switches": out}


def _host_port(ctl: dict, ports, h: dict) -> tuple:
    """``(state, words)`` of host *h*'s own edge port by *ports* (`_ports_kept`'s), as
    `_port_state` answers (``up``, one of `DOWN_STATES`, ``unread``), its words naming the host
    by address and the time the loop read it; ``unread`` without *ports*."""
    from modules.sdn.drivers.base import dpid_hex

    try:
        dpid = int(h.get("dpid"))
    except (TypeError, ValueError):
        return "unread", f"{_name(h)} is listed on no switch"
    sw = (ctl.get("switches") or {}).get(dpid) or {}
    end = {"dpid": dpid, "dpid_hex": dpid_hex(dpid), "port_no": h.get("port_no"),
           "name": str((sw.get("ports") or {}).get(h.get("port_no")) or "")}
    if not ports:
        return "unread", f"{_name(h)}'s port {end_words(end)} was not read by the loop"
    state, words = _port_state(ports, end)
    return state, (f"{_name(h)}'s port {end_words(end)} {words}, as the loop read it at "
                   f"{ports.get('at') or 'an unknown time'}")


def _down_hosts(ctl: dict, ports: dict) -> dict:
    """``{host MAC: words}``: each host *ctl* (`trace.fabric`'s) lists whose own edge port
    *ports* (`_ports_kept`'s) reads link down, administratively down or gone, or whose switch
    left the controller (`_port_state`, `DOWN_STATES`). Keyed by MAC (`_mac`), never by
    address: a stale entry sharing a live host's address never excludes the live one."""
    out = {}
    if not ports:
        return out
    for h in ctl.get("hosts") or []:
        state, words = _host_port(ctl, ports, h)
        if state in DOWN_STATES:
            out[_mac(h)] = words
    return out


def _reads_path(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), READS_FILE)


def _kept(network: str) -> dict:
    """The kept reads (`READS_FILE`): ``{"state" (ok, absent, unreadable), "error",
    "connections", "confirmed" (the connections whose port states the loop's latest pass read
    as kept), "touched" (that pass's time: the file's modification time, `keep_pass`)}``."""
    path = _reads_path(network)
    out = {"state": "absent", "error": "", "connections": {}, "confirmed": [], "touched": ""}
    if not os.path.exists(path):
        return out
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        return dict(out, state="ok", connections=dict(doc.get("connections") or {}),
                    confirmed=list(doc.get("confirmed") or []),
                    touched=_iso(os.path.getmtime(path)))
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        return dict(out, state="unreadable", error=f"{READS_FILE}: {exc}")


def kept_ports(network: str, connection: str):
    """The port states the loop's latest pass read for *connection* (`_ports_kept`'s shape), or
    None: *at* the latest pass that read them so (the file's modification time while the
    connection is among the passes' ``confirmed``, else when they were written)."""
    got = _kept(network)
    ports = (got["connections"].get(connection) or {}).get("ports")
    if not ports:
        return None
    at = ports.get("at") or ""
    if connection in got["confirmed"] and (_epoch(got["touched"]) or 0) > (_epoch(at) or 0):
        at = got["touched"]
    return dict(ports, at=at)


def _record(fab: dict, ctl: dict, ports, network: str, now: float) -> dict:
    """One read of the SDN reader, kept: its time, the links it listed, the hosts it listed
    with an address (by MAC) and those whose ports were down then (*ports*, with why), and each
    countable pair (both hosts' ports up), at most `MAX_PAIRS` traced, each with its hosts' MACs
    and its state."""
    hosts, pairs, _none = _host_pairs(ctl)
    down = _down_hosts(ctl, ports)
    pairs = [(a, b) for a, b in pairs if _mac(a) not in down and _mac(b) not in down]
    rows = [dict(_trace_pair(fab, network, a, b), source_mac=_mac(a), destination_mac=_mac(b))
            for a, b in pairs[:MAX_PAIRS]]
    return {"read_at": ctl.get("read_at") or "", "kept_at": _iso(now),
            "links": sorted((list(k) for k in ctl.get("links") or {}), key=str),
            "hosts": sorted(_mac(h) for h in hosts), "down": down,
            "pairs": [{k: r[k] for k in ("source", "destination", "source_mac",
                                         "destination_mac", "state", "via")} for r in rows],
            "total": len(pairs), "traced": len(rows)}


def _load_kept(path: str) -> tuple:
    """``(doc, broken)``: the kept reads for the loop's pass to write, or, when the file cannot
    be read or is not their shape, an empty one and why, the file preserved aside once
    (`filestore.read_json_for_write` / `preserve_corrupt`) before the pass rebuilds it."""
    from modules.filestore import StoreUnreadable, preserve_corrupt, read_json_for_write

    try:
        doc = read_json_for_write(path, empty={"connections": {}})
    except StoreUnreadable as exc:
        return {"connections": {}}, str(exc)
    if isinstance(doc, dict) and isinstance(doc.get("connections", {}), dict):
        return doc, ""
    why = f"{READS_FILE} is not the kept reads' shape ({type(doc).__name__})"
    preserve_corrupt(path, why)
    return {"connections": {}}, why


def keep_pass(network: str, collected: dict, *, cached, now: float) -> dict:
    """The loop's pass keeps what a link-failure card is judged against (the module's "the
    kept reads"): each connection's port states from *collected* (the pass's collection, when it
    asked for link status and listed switches; otherwise the last kept stays, with its time),
    and each new read of the SDN reader (*cached*, `reader_job.read_cached_for`'s) traced once,
    the last `KEEP_READS` per connection; a connection the network no longer has is dropped.
    ``{"ok", "why", "kept", "wrote", "rebuilt"}``: *kept* the connections a new read was kept
    for; *wrote* whether the file was replaced; *rebuilt* why an unreadable file was rebuilt.

    Bounded: the fabric is built and traced only when the stored read's time moved (at most
    `MAX_PAIRS` traces per connection per new read), and the file is replaced only when a kept
    read or a port state changed; a pass that read the same port states only sets the file's
    modification time to its collection's (`kept_ports` reads it as their time)."""
    from modules.filestore import PathLock, write_atomic
    from modules.sdn import trace

    path = _reads_path(network)
    out = {"ok": True, "why": "", "kept": [], "wrote": False, "rebuilt": ""}
    good = ((cached or {}).get("doc") or {}).get("last_good") or {}
    value = good.get("value") if isinstance(good.get("value"), dict) else None
    at = (collected or {}).get("collected_at") or _iso(now)
    with PathLock(path):
        doc, broken = _load_kept(path)
        if broken:
            # A single-writer cache: only this pass writes it, and the next passes rebuild what
            # it held (reads every 30 s, port states every pass), so an unreadable one is kept
            # aside once and rebuilt, never refused. CLAUDE.md's "an unreadable store refuses
            # writes" is for stores people's data lives in; refusing here would keep a copy
            # aside at every pass and never rebuild it.
            log.warning("sdn link failure on %s: %s; kept aside and rebuilt from this pass",
                        network, broken)
            out["rebuilt"] = broken
        was = None if broken else json.dumps(doc, sort_keys=True)
        conns = doc.setdefault("connections", {})
        confirmed = []
        for c in (collected or {}).get("controllers") or []:
            if "links" in c and c.get("switches"):
                name = c.get("connection") or ""
                states = _ports_kept(c, at)
                mine = conns.setdefault(name, {})
                if (mine.get("ports") or {}).get("switches") != states["switches"]:
                    mine["ports"] = states                # the states changed: their time too
                confirmed.append(name)
        if collected is not None:
            doc["confirmed"] = sorted(confirmed)
        if value is not None:
            current = {c.get("name") for c in value.get("controllers") or []} | set(confirmed)
            for name in [n for n in conns if n not in current]:
                conns.pop(name)
        if good.get("value_at") and good["value_at"] != doc.get("value_at"):
            doc["value_at"] = good["value_at"]
            fab = trace.fabric(network, cached=cached, now=now)
            for ctl in fab.get("controllers") or [] if fab.get("state") == "read" else []:
                if ctl.get("state") != "read" or not ctl.get("read_at"):
                    continue
                mine = conns.get(ctl["name"]) or {}
                reads = list(mine.get("reads") or [])
                if any(r.get("read_at") == ctl["read_at"] for r in reads):
                    continue
                ports = mine.get("ports")
                if ports and ctl["name"] in confirmed:
                    ports = dict(ports, at=at)            # read so by this pass
                reads.append(_record(fab, ctl, ports, network, now))
                conns[ctl["name"]] = dict(mine, reads=reads[-KEEP_READS:])
                out["kept"].append(ctl["name"])
        if was is None or json.dumps(doc, sort_keys=True) != was:
            write_atomic(path, json.dumps(doc, sort_keys=True))
            out["wrote"] = True
        if confirmed and os.path.exists(path):
            stamp = _epoch(at) or now
            os.utime(path, (stamp, stamp))
    return out


def before_for(network: str, d: dict) -> dict:
    """What link-down detection *d*'s card is judged against (C4402): the newest read the loop
    kept for its connection (`keep_pass`) that still lists the link (either end, as `verify`
    reads a link listed) and is no later than the detection. ``{"state": "recorded", "read_at",
    "pairs", "total", "traced", "hosts", "down"}`` (`_record`'s; *hosts* and *down* from the
    review of e538e0990 on), or ``{"state": "none", "why"}``."""
    conn, at = d.get("connection") or "", d.get("at") or ""
    ends = {(e.get("dpid"), e.get("port_no")) for e in (d.get("link") or {}).get("ends") or []}
    got = _kept(network)
    if got["state"] == "unreadable":
        return {"state": "none", "why": f"the reads the loop kept could not be read "
                                        f"({got['error']})"}
    reads = (got["connections"].get(conn) or {}).get("reads") or []
    detected = _epoch(at)
    fits = [r for r in reads
            if any(tuple(x) in ends for x in r.get("links") or [])
            and _epoch(r.get("read_at")) is not None
            and (detected is None or _epoch(r.get("read_at")) <= detected)]
    if not reads:
        return {"state": "none", "why": (
            f"the loop kept no read of {conn}'s flow tables before the failure was detected at "
            f"{at}: it keeps the SDN reader's reads only while it runs")}
    if not fits:
        return {"state": "none", "why": (
            f"none of the {len(reads)} read(s) of {conn}'s flow tables the loop kept (the "
            f"oldest at {reads[0].get('read_at')}) still listed the link at or before the "
            f"failure detected at {at}")}
    best = max(fits, key=lambda r: _epoch(r.get("read_at")))
    # C4128: the pairs whose path then left by an end of the link, which `verify` traces first
    # (a read kept before C4128 keeps no path: none named, so its pairs keep their order).
    crossed = [[p.get("source_mac") or p.get("source"),
                p.get("destination_mac") or p.get("destination")]
               for p in best.get("pairs") or []
               if any(tuple(x) in ends for x in p.get("via") or [])]
    return {"state": "recorded", "crossed": crossed,
            **{k: [{f: v for f, v in p.items() if f != "via"} for p in best[k]]
               if k == "pairs" else best[k]
               for k in ("read_at", "pairs", "total", "traced", "hosts", "down") if k in best}}


def _excluded_words(excluded: list) -> str:
    """The excluded pairs in words: how many, and each reason with its count (the first three,
    the rest counted)."""
    reasons = {}
    for p in excluded:
        reasons[p["words"]] = reasons.get(p["words"], 0) + 1
    listed = [f"{why} ({n} pair{'s' if n != 1 else ''})" for why, n in list(reasons.items())[:3]]
    rest = len(reasons) - len(listed)
    return (f"{len(excluded)} pair{'s' if len(excluded) != 1 else ''} excluded, not counted: "
            + "; ".join(listed) + (f"; and {rest} more reason{'s' if rest != 1 else ''}"
                                   if rest else ""))


def verify(network: str, d: dict, *, cached=None, now: float = None, ports=None) -> dict:
    """Whether the fabric rerouted around link-down detection *d*: ``{"outcome" (one of
    `OUTCOMES`), "words", "pairs", "checked", "total", "read_at", "counted", "excluded",
    "before_at", "ports_at"}``, each pair ``{"source", "destination", "state", "words",
    "dpids"}``: the traced ones, then the excluded ones (state ``excluded``, *words* why), at
    most `MAX_PAIRS` of each. Only a countable pair is judged (the module's docstring): both its
    hosts' own ports up as the loop's latest pass read them (*ports*, `kept_ports`'s, a test's),
    and delivered before the failure by *d*'s ``before`` (`before_for`). Reads the SDN reader's
    stored value once (*cached*, a test's), through `trace.fabric` and `trace.over`, and the
    kept reads' file; asks no controller and writes nothing."""
    from modules import reader_job
    from modules.readers import sdn_controllers as R
    from modules.sdn import trace

    now = time.time() if now is None else now
    got = cached if cached is not None else reader_job.read_cached_for(R.READER_NAME, network)
    link = d.get("link") or {}
    ends = [(e.get("dpid"), e.get("port_no")) for e in link.get("ends") or []]
    out = {"outcome": "pending", "words": "", "pairs": [], "checked": 0, "total": 0,
           "read_at": "", "final": False, "failure_at": d.get("at") or ""}
    fab = trace.fabric(network, cached=got, now=now)
    ctl = next((c for c in fab.get("controllers") or [] if c.get("name") == d.get("connection")),
               None)
    if fab.get("state") != "read" or ctl is None:
        out["words"] = ("not yet: the controller's stored read cannot be traced "
                        f"({fab.get('why') or 'its connection is not in it'})")
        return out
    out["read_at"] = ctl.get("read_at") or ""
    out["judged_on"] = read_words(out["read_at"], out["failure_at"], now)
    read = _epoch(out["read_at"])
    detected = _epoch(d.get("at"))
    if read is None or (detected is not None and read < detected):
        # `stale`: what a person's press reads again for (`verify_now`); never kept.
        out.update(stale=True, words=(
            f"not yet: the stored read ({out['read_at'] or 'no time'}) is from before "
            f"the failure ({d.get('at')}); the next read is within 30 s"))
        return out
    if any(e in ctl["links"] for e in ends):
        out["words"] = (f"not yet: the stored read ({out['read_at']}) still lists the link "
                        f"{link_words(link.get('ends') or [])}")
        return out
    hosts, pairs, out["unaddressed"] = _host_pairs(ctl)
    out["total"] = len(pairs)
    if not pairs:
        out.update(outcome="no_pairs", words=(
            f"nothing to verify: the controller lists {len(hosts)} host"
            f"{'s' if len(hosts) != 1 else ''} with an address, so no path between two hosts "
            "can be traced"))
        return out
    before = d.get("before")
    if not _recorded(before):
        return _no_before(out, before)
    out["before_at"] = before.get("read_at") or ""
    ports = ports if ports is not None else kept_ports(network, d.get("connection") or "")
    out["ports_at"] = (ports or {}).get("at") or ""
    current, ports_words = _ports_current(ports, out["read_at"], d.get("connection") or "")
    down = _down_hosts(ctl, ports)
    was = {}
    for p in before.get("pairs") or []:
        # By MAC (C4402's review); a pair kept without its MACs, by its addresses.
        was[(p.get("source_mac") or p.get("source"),
             p.get("destination_mac") or p.get("destination"))] = p.get("state")
    counted, excluded = [], []
    for a, b in pairs:
        why = down.get(_mac(a)) or down.get(_mac(b))
        then = was.get((_mac(a), _mac(b)), was.get((_name(a), _name(b))))
        if not why and then == "delivered":
            counted.append((a, b))
            continue
        excluded.append({"source": _name(a), "destination": _name(b), "state": "excluded",
                         "words": why or _not_before_words(before, then, a, b), "dpids": []})
    # C4128: a pair whose path crossed the failed link before it is traced first, so the
    # `MAX_PAIRS` traced are the pairs the failure could break, never the first in name order.
    crossed = {tuple(x) for x in before.get("crossed") or []}
    def _crossed(ab):
        return ((_mac(ab[0]), _mac(ab[1])) in crossed
                or (_name(ab[0]), _name(ab[1])) in crossed)
    counted.sort(key=lambda ab: not _crossed(ab))
    n_crossed = sum(1 for ab in counted if _crossed(ab))
    out["counted"], out["excluded"] = len(counted), len(excluded)
    left = f"; {_excluded_words(excluded)}" if excluded else ""
    if not counted:
        out.update(pairs=excluded[:MAX_PAIRS], outcome="cannot_tell", words=(
            f"cannot tell: no host pair could be counted: {_excluded_words(excluded)}; "
            f"{ports_words}"))
        return out
    failed, unsure = [], []
    for a, b in counted[:MAX_PAIRS]:
        row = _trace_pair(fab, network, a, b, ends)
        row.pop("via", None)
        if row["state"] in ("not_delivered", "crosses"):
            # A failure only where both hosts' ports were read up, and lately (C4402's review:
            # a host unplugged while the loop is stopped is not a failed reroute).
            unknown = ([] if current else [ports_words]) + [
                w for h in (a, b) for s, w in [_host_port(ctl, ports, h)] if s != "up"]
            if unknown:
                row = dict(row, state="cannot_tell", words=(
                    f"{row['words']}; not counted as a failure: {'; '.join(unknown)}"))
        out["pairs"].append(row)
        if row["state"] in ("not_delivered", "crosses"):
            failed.append(row)
        elif row["state"] in ("cannot_tell", "error"):
            unsure.append(row)
    out["checked"] = len(out["pairs"])
    out["pairs"] += excluded[:MAX_PAIRS]
    first = (f", the {min(n_crossed, out['checked'])} whose path crossed the link first"
             if n_crossed else "")
    more = (f" ({out['checked']} of {len(counted)} countable pairs checked{first}, the rest "
            "not traced)" if len(counted) > out["checked"] else "")
    said = f"{more}; {ports_words}{left}"
    if failed:
        f = failed[0]
        out.update(outcome="not_rerouted", words=(
            f"not rerouted: {len(failed)} of {out['checked']} host pairs not delivered; "
            f"{f['source']} to {f['destination']}: {f['words']}{said}"))
    elif unsure:
        u = unsure[0]
        out.update(outcome="cannot_tell", words=(
            f"cannot tell: {len(unsure)} of {out['checked']} host pairs could not be followed; "
            f"{u['source']} to {u['destination']}: {u['words']}{said}"))
    else:
        out.update(outcome="rerouted", final=True, words=(
            f"rerouted: all {out['checked']} host pairs delivered on paths that avoid "
            f"{link_words(link.get('ends') or [])}, from the controller's flow tables read at "
            f"{out['read_at']}, each delivered before the failure as read at "
            f"{out['before_at']}{said}"))
    return out


def _recorded(before) -> bool:
    """Whether a card's ``before`` names a read from before the failure (`before_for`)."""
    return isinstance(before, dict) and before.get("state") == "recorded"


def _no_before(out: dict, before) -> dict:
    """*out* answered for a card that has no read from before the failure (an older release's
    card, or the loop kept none): no pair is known to have been delivered, so none can be judged
    broken, now or later. Final at once (C4402's review): AUTO stops verifying it, and its
    deadline never calls it not rerouted."""
    why = (before.get("why") if isinstance(before, dict) else "") or NO_BEFORE_WHY
    return dict(out, outcome="cannot_tell", final=True,
                words=f"cannot tell: no host pair could be counted: {why}")


def _ports_current(ports, read_at: str, connection: str) -> tuple:
    """``(current, words)``: whether the hosts' port states *ports* (`kept_ports`'s) are recent
    enough to call a pair that fails a failure (taken no more than `PORTS_SLACK_S` before the
    flow tables read at *read_at*), and the answer's words for them, naming their time."""
    at = (ports or {}).get("at") or ""
    if not ports:
        return False, (f"the hosts' port states are not known: the loop has kept none for "
                       f"{connection} (it reads them only while it runs)")
    seen, read = _epoch(at), _epoch(read_at)
    if seen is None or (read is not None and read - seen > PORTS_SLACK_S):
        late = f", {int(read - seen)} s before the flow tables read at {read_at}" \
            if seen is not None and read is not None else ""
        return False, (f"the hosts' port states are old: the loop last read them at "
                       f"{at or 'an unknown time'}{late} (it reads them only while it runs)")
    return True, f"the hosts' ports as the loop read them at {at}"


def _not_before_words(before: dict, then, a: dict, b: dict) -> str:
    """Why pair *a* to *b* does not count by the card's *before* (C4402's review: the true
    reason, never "not traced" for a pair the read could not have traced)."""
    at = before.get("read_at") or ""
    if then:
        return (f"not delivered before the failure: {BEFORE_STATE_WORDS.get(then, then)} over "
                f"the flow tables read at {at}")
    hosts, down = before.get("hosts"), before.get("down") or {}
    for h in (a, b):
        if hosts is not None and _mac(h) not in hosts:
            return (f"not traced before the failure: the controller did not list "
                    f"{_name(h)} ({_mac(h)}) with an address in the read at {at}")
    for h in (a, b):
        if _mac(h) in down:
            return f"not traced before the failure: then {down[_mac(h)]}"
    return (f"not traced before the failure: the read at {at} traced "
            f"{before.get('traced', 0)} of its {before.get('total', 0)} countable pairs")


def read_words(read_at: str, failure_at: str, now: float, fresh: bool = False) -> str:
    """Which read an answer was judged on and its age, against the failure's detection time:
    the flow tables read again on this press (*fresh*), the SDN reader's stored read, or a
    stored read older than the failure, which is not judged."""
    read, failed = _epoch(read_at), _epoch(failure_at)
    if read is None:
        return (f"the SDN reader's stored read has no time ({read_at or 'none'}), so it was not "
                "judged")
    age = f"{max(0, int(now - read))} s old"
    if failed is not None and read < failed and not fresh:
        return (f"the SDN reader's stored read at {read_at} ({age}) is {int(failed - read)} s "
                f"older than the failure detected at {failure_at}, so it was not judged")
    after = (f", {int(read - failed)} s after the failure detected at {failure_at}"
             if failed is not None and read >= failed else "")
    which = ("the flow tables read again on this press" if fresh else
             "the SDN reader's stored read")
    return f"judged on {which} at {read_at} ({age}){after}"


def read_flows_again(network: str, by: str, *, sleep=time.sleep, clock=time.monotonic) -> dict:
    """The SDN reader reads *network*'s controllers again now, for a person's press (*by*):
    its own run of the network's configuration (`reader_job.request_run`, the run Switches'
    Verify now asks for; one at a time per reader, its value stored for every screen), waited
    for until it is stored or its bound passes: 2.5x the reader's slowest recorded run
    (`reader_job.answer_bound`), else `READ_AGAIN_FALLBACK_S`. ``{"ok", "why", "run"}``; *why*
    names the bound and the run waited on when it fires, or the read's own error."""
    from modules import integration_groups as IG
    from modules import reader_job
    from modules.readers import sdn_controllers as R

    reader = R.READER
    try:
        gid = IG.combined_id(tuple(reader.per_group), network)
    except Exception as exc:                          # noqa: BLE001 (said, never a raise)
        return {"ok": False, "run": "", "why": (
            f"{network}'s settings could not be read to find its SDN reader "
            f"({type(exc).__name__}: {exc})")}
    if gid is None:
        return {"ok": False, "run": "", "why": (
            f"{network} declared its SDN controllers not applicable, so nothing reads them")}
    store = IG.store_name(reader.name, gid)
    cfg = next((c for c in reader_job.configuration_readers(reader) if c.name == store), None)
    if cfg is None:
        return {"ok": False, "run": "", "why": f"no SDN reader reads {network} ({store})"}
    b = reader_job.answer_bound(cfg.name)
    bound, basis = ((b["seconds"], b["basis"]) if b.get("seconds") else
                    (READ_AGAIN_FALLBACK_S, f"{b.get('basis')}: the reader's own interval"))
    run = reader_job.request_run(cfg, by, announce=reader_job.announce_via_page)
    deadline = clock() + bound
    while reader_job.request_in_flight(cfg.name) is not None:
        if clock() >= deadline:
            return {"ok": False, "run": run["run"], "why": (
                f"the SDN reader's read of {network}'s controllers (run {run['run']}) did not "
                f"answer within {bound} s ({basis}); it is stored when it lands")}
        sleep(READ_AGAIN_POLL_S)
    att = (reader_job.read_cached(cfg.name).get("doc") or {}).get("last_attempt") or {}
    if (att.get("trigger") or {}).get("run") == run["run"] and not att.get("ok"):
        return {"ok": False, "run": run["run"],
                "why": att.get("error") or "the read failed, its error not recorded"}
    return {"ok": True, "run": run["run"], "why": ""}


def _not_current(network: str, d: dict, again: dict) -> str:
    """Why the read again still cannot be judged: the connection's own error in it (it did not
    answer, or its topology could not be read), else its time against the failure's."""
    from modules import reader_job
    from modules.readers import sdn_controllers as R

    got = reader_job.read_cached_for(R.READER_NAME, network)
    value = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    ctl = next((c for c in value.get("controllers") or []
                if c.get("name") == d.get("connection")), None) or {}
    topo = ctl.get("topology") or {}
    if ctl.get("state") in ("not_answering", "not_built"):
        return f"{d.get('connection')} did not answer: {ctl.get('error') or 'no answer'}"
    if topo and topo.get("state") != "read":
        return (f"{d.get('connection')}'s topology could not be read: "
                f"{topo.get('error') or 'no answer'}")
    return (f"the read again ({again.get('read_at') or 'no time'}) is still from before the "
            f"failure detected at {d.get('at')}")


def verify_now(network: str, d: dict, *, by: str = "", read_again=None,
               clock=time.time) -> dict:
    """A person's Verify the reroute (`sdn_v2.link_verify`): `verify` over the stored read;
    when that read is from before the failure, the flow tables read again now
    (`read_flows_again`, or *read_again*, a test's) and judged on that read, which the answer
    names (``fresh``, ``judged_on``). A read again that fails, or still predates the failure,
    keeps the older read's answer, labelled as older than the failure, with ``read_error``:
    "Couldn't read the flow tables now: <why>"."""
    got = verify(network, d, now=clock())
    if not got.pop("stale", False):
        return got
    if not _recorded(d.get("before")):
        # No read from before the failure: whatever the flow tables say now, nothing can be
        # counted, so nothing is read again for it (C4402's review).
        return _no_before(got, d.get("before"))
    fresh = (read_again or read_flows_again)(network, by)
    if fresh["ok"]:
        now = clock()
        again = verify(network, d, now=now)
        if not again.pop("stale", False):
            return dict(again, fresh=True, judged_on=read_words(
                again.get("read_at"), again.get("failure_at"), now, fresh=True))
        return dict(again, read_error=("Couldn't read the flow tables now: "
                                       + _not_current(network, d, again)))
    return dict(got, read_error=f"Couldn't read the flow tables now: {fresh['why']}")


# ───────────────────────────────────────────────────────────────────────────── the loop's step

def step(network: str, fired: list, resolved: list, *, now: float, line, decide=None,
         cached=None, collected: dict = None) -> dict:
    """The loop's link-failure step for one pass (`loop.run_pass`): first what a card is judged
    against kept (`keep_pass`, over *collected*, the pass's collection, and the SDN reader's
    stored value, *cached*, read once here when not handed in); a card for each link-down
    detection that fired (`open_down`, in the mode `modes.decide` answers for it, its
    ``before`` recorded, `before_for`); each open card whose detection resolved closed as
    ``restored``; each AUTO card verified (`verify`) until its outcome is final or
    `VERIFY_WINDOW_S` has passed, each new outcome recorded as Mercury's. *line* is the pass's
    ``line(step, words)``. ``{"opened", "verified", "restored"}``."""
    from modules import reader_job
    from modules.readers import sdn_controllers as R
    from modules.sdn import modes

    decide = decide or (lambda d: modes.decide(network, RISK, now, detection=d, action=ACTION))
    out = {"opened": [], "verified": [], "restored": []}
    try:
        if cached is None:
            cached = reader_job.read_cached_for(R.READER_NAME, network)
        kept = keep_pass(network, collected, cached=cached, now=now)
        if not kept["ok"]:
            log.warning("sdn link failure on %s: the reads were not kept: %s", network,
                        kept["why"])
    except Exception as exc:                          # noqa: BLE001 (a card says why, never raised)
        log.warning("sdn link failure on %s: the reads were not kept: %s: %s", network,
                    type(exc).__name__, exc)
    for d in fired:
        decision = decide(d)
        mode = "auto" if decision.get("auto") else "hitl"
        row = open_down(network, dict(d, before=before_for(network, d)), mode=mode,
                        why=decision.get("words") or "", now=now)
        out["opened"].append(row["id"])
        line("respond", f"{d.get('words')}; " + (
            f"AUTO: Mercury verifies the reroute ({row['id']}), nothing is sent" if mode == "auto"
            else f"{modes.AWAITING_WORDS} ({row['id']}): {decision.get('words')}"),
            link=row["id"])
    gone = set(resolved)
    for row in open_rows(network)["rows"]:
        key = (row.get("detection") or {}).get("key")
        if key in gone:
            close(network, row["id"], "restored", actor="Mercury", now=now,
                  why="the controller lists the link again and both its ports report up")
            out["restored"].append(row["id"])
            ends = (row["detection"].get("link") or {}).get("ends") or []
            line("respond", f"link {link_words(ends)} restored: its card {row['id']} is closed")
            continue
        if row.get("mode") != "auto" or (row.get("verify") or {}).get("final"):
            continue
        got = verify(network, row["detection"], cached=cached, now=now)
        opened = _epoch(row.get("at")) or now
        if not got.get("final") and now - opened >= VERIFY_WINDOW_S:
            # Only an answer that found the reroute not done says "not rerouted" (C4402's
            # review); any other is "not verified as rerouted".
            how = ("not rerouted" if got["outcome"] == "not_rerouted" else
                   "not verified as rerouted")
            got = dict(got, final=True, words=(
                f"{got['words']}; {how} within {VERIFY_WINDOW_S} s of the failure: a "
                "person decides (nothing was sent, so nothing is rolled back)"))
        last = row.get("verify") or {}
        if (last.get("outcome"), last.get("final")) != (got["outcome"], got["final"]):
            record_verify(network, row["id"], got, actor="Mercury (AUTO)", now=now)
            out["verified"].append({"id": row["id"], "outcome": got["outcome"]})
            line("respond", f"AUTO verify of {row['id']}: {got['words']}", link=row["id"])
    return out


def card(row: dict, switch=None) -> dict:
    """One open card as SDN › Responses draws it (board F's link-failure card). *switch* is
    the page's one namer (`sdn_ops_page.switch_namer`): the heading and each host behind the
    link say their switch by the name it gives, the datapath id kept for the hover (C3010)."""
    d = row.get("detection") or {}
    link = d.get("link") or {}
    ends = link.get("ends") or []

    def named(x):
        return switch({"connection": d.get("connection"), "dpid_hex": x.get("dpid_hex")}) \
            if switch else ""
    v = row.get("verify") or {}
    tone = {"rerouted": "ok", "not_rerouted": "danger", "cannot_tell": "warn",
            "pending": "muted", "no_pairs": "warn"}.get(v.get("outcome"), "danger")
    state = ({"rerouted": "rerouted, verified", "not_rerouted": "not rerouted",
              "cannot_tell": "cannot tell", "pending": "verifying",
              "no_pairs": "nothing to verify"}.get(v.get("outcome"))
             or ("verifying" if row.get("mode") == "auto" else "awaiting a person"))
    if v.get("read_error"):
        # A press whose read again failed answered nothing current: never "verifying".
        state, tone = "couldn't read now", "warn"
    shown = None
    if v:
        shown = {"words": v.get("words"), "actor": v.get("actor"), "at": v.get("at"),
                 "judged_on": v.get("judged_on") or "", "read_error": v.get("read_error") or "",
                 "checked": v.get("checked") or 0, "total": v.get("total") or 0,
                 "pairs": [{k: p.get(k) for k in ("source", "destination", "state", "words")}
                           for p in v.get("pairs") or []]}
    return {"id": row.get("id"), "at": row.get("at"), "mode": row.get("mode"),
            "why": row.get("why"), "title": f"Link down: {link_title(ends, named)}",
            "title_ids": link_title(ends),
            "words": d.get("words"), "confidence": d.get("confidence"),
            "affected": [dict(h, switch=named(h)) for h in d.get("affected") or []],
            "verify": shown,
            "verifies": row.get("verifies", 0), "state": state, "tone": tone}
