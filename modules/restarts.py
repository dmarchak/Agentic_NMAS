"""Device restarts: noticed, told planned from unplanned, and kept (the operator, 2026-10-02).

Five devices restarted in a day and the tool noticed none of them: r3 crashed during the
nightly backup ("Critical software exception", a crash file saved) and four switches reloaded
for "Unknown reason". The operator found r3's only because a comment line went missing.

**A restart is the device's uptime counter going BACKWARDS** (SNMP `sysUpTime`, already
scraped), found where the counter dropped. Never a boot time computed as now minus uptime:
s3's clock runs at about 0.55 of real time and s4's at 0.75, so a computed boot time drifts
forward all day and would invent a restart every read.

**Planned or not.** A restart is planned when the tool performed it (its reload records one)
or was told about it beforehand (`record_planned()`, which the lab's redeploy and a person on
the host use, `scripts/nmas-planned-restart`). Anything else is unplanned, including a
`reload` a person typed on the device: the device's own reason says so, and the tool was not
told.

**The reason is the device's own**, read once per restart (`show version | include
reason|returned|uptime`, the read-only allowlist's command), with the crash file IOS-XE names
when it saved one. A reason that could not be read is said, never guessed.

**A planned window quiets what it covers, and only while it lasts** (the operator's B3, W2
walk, 2026-10-17: r6's reload raised "r6 is not answering" CRITICAL and four Grafana alerts
inside its own declared window). Declaring one sets a Grafana silence on its devices' alerts
(`put_silence`: the `device` label and the polled `instance` address), as the person who
declared it and with their reason, until the window's end plus `SETTLE_SECONDS`; its id is
kept on the window, and a silence that could not be set is said on the result, never
dropped. While it lasts, Needs attention says the device is restarting as planned instead of
raising a row (`holding`); once it ends with the device still down, the row is raised, naming
the window. A reload that is back ends its window early (`end_window`), which moves the
silence's end to then plus the settle margin.

Stores, all in the data folder, append-only, 0600 (a person's name and reason are in them):
`restarts.jsonl` (every restart seen, planned or not), `planned_restarts.jsonl`, and
`planned_restart_ends.jsonl` (a window ended early, and by what).
"""

import json
import logging
from modules import words as W
import os
import re
import time

from modules.words import lower_start

log = logging.getLogger(__name__)

#: How close a restart must fall to a planned window's edges to count as that window's.
#: A planned reload's own boot takes minutes (a vIOS 2 to 6, measured on the lab's
#: redeploy), so a restart up to this long after the window's end is still the plan's.
PLANNED_SLACK_SECONDS = 900
#: Two drops of one device closer than this are one restart, seen twice (a read window
#: overlaps the last one, and the drop's time is computed from the device's own ticks).
SAME_RESTART_SECONDS = 600
#: How long an unplanned restart stays a Needs attention row, said on the row.
ATTENTION_DAYS = 7
#: How long after a planned window ends its devices' Grafana alerts stay silenced and held:
#: the alerts outlast the device's return. MEASURED on r6's reload (W2, 2026-10-17): verified
#: at about 00:14:26Z, its telemetry no_data alerts (101, 102) still firing at 00:16Z
#: (screenshot 69) and nothing firing at 00:22Z (75), so they cleared within 454 s of the
#: return, an upper bound. 2.5 times it, rounded up to the minute. Tightened once a reload's
#: Grafana alert history gives the clear time itself.
SETTLE_SECONDS = 1140

#: How a window's silence names its person in Mercury's Grafana write record (C1089): the
#: window keeps who declared it, not how they were established, so the record says whose
#: window it is rather than guess a verification.
WINDOW_PERSON = "the planned-restart window's declarer"

_REASON = re.compile(r"^\s*Last reload reason:\s*(.+?)\s*$", re.M | re.I)
_RETURNED = re.compile(r"^\s*System returned to ROM by\s+(.+?)\s*$", re.M | re.I)
_CRASH = re.compile(r"check\s+((?:bootflash|flash|harddisk|crashinfo):\S*crashinfo\S*)", re.I)
_CRASH_ANY = re.compile(r"((?:bootflash|flash|harddisk|crashinfo):\S*crashinfo\S*)", re.I)

#: The command the reason is read with: a `show` with an `include` filter, which the
#: read-only allowlist passes (modules/readonly_commands.py).
REASON_COMMAND = "show version | include reason|returned to|uptime is"


def _data(name: str) -> str:
    from modules.config import DATA_DIR
    return os.path.join(DATA_DIR, name)


#: Each of this module's records, by its file, and its line store on the records database (K31:
#: one file each for the installation; moved by a person on Settings › Installation ›
#: Connections). `_read` and `_append` are the only reads and writes of these files.
LINE_STORES = {"restarts.jsonl": "restarts", "planned_restarts.jsonl": "restart_windows",
               "planned_restart_ends.jsonl": "restart_window_ends"}


def files(name: str) -> dict:
    """``{"": path}`` when record *name* exists, else ``{}``: its files, as the records
    migration counts them."""
    path = _data(name)
    return {"": path} if os.path.exists(path) else {}


def _on_database(name: str) -> bool:
    from modules import records_db

    return records_db.backend(LINE_STORES[name]) == records_db.POSTGRES


def _read(name: str) -> dict:
    """Record *name*'s rows: ``{"state": "ok"|"absent"|"unreadable", "rows"}``, from its file or,
    once moved, the records database (one that does not answer is unreadable, never empty)."""
    if _on_database(name):
        from modules import records_migrate

        try:
            return {"state": "ok",
                    "rows": records_migrate.table_lines("", store=LINE_STORES[name])}
        except Exception as exc:                      # noqa: BLE001 (said, never "none")
            first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            return {"state": "unreadable", "rows": [],
                    "error": f"the records database: {type(exc).__name__}: {first}"}
    return _read_jsonl(_data(name))


def _append(name: str, row: dict) -> None:
    """Append *row* to record *name*: its file under its lock, or, once moved, the records
    database. Raises naming why when it could not be kept."""
    from modules.config import open_secure
    from modules.filestore import PathLock

    line = json.dumps(row, sort_keys=True)
    if _on_database(name):
        from modules import records_migrate

        records_migrate.append_lines("", [line], store=LINE_STORES[name])
        return
    path = _data(name)
    with PathLock(path):
        with open_secure(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def planned() -> dict:
    """The planned windows as recorded: ``{"state", "rows"}`` (absent, unreadable or ok), for a
    reader that must tell an unreadable record from none (C1324: the restarts reader read the
    file itself). A window ended early carries its end (`_with_ends`)."""
    got = _read("planned_restarts.jsonl")
    return dict(got, rows=_with_ends(got["rows"])) if got.get("rows") else got


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _epoch(iso: str) -> float:
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# Detection: where the counter dropped
# ---------------------------------------------------------------------------

def drops(values: list) -> list:
    """``[{"at", "last_seen", "seen_at", "uptime_after"}]`` for every point in a
    ``[[ts, ticks], ...]`` series where the counter fell. *last_seen* is the last sample
    before (the device still up), *seen_at* the first after. *at* is when it came back up:
    the first sample after, less the uptime it then read, KEPT INSIDE that gap, because the
    uptime is the device's own ticks and a slow clock understates it (s3 runs at 0.56:
    2026-10-02, "restarts" read off now-minus-uptime on the switches were the redeploy,
    hours earlier, measured)."""
    out = []
    pts = [(float(t), float(v)) for t, v in values if v is not None]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if v1 < v0:
            at = min(max(t1 - v1 / 100.0, t0), t1)
            out.append({"at": at, "last_seen": t0, "seen_at": t1, "uptime_after": v1 / 100.0})
    return out


def reason_from(text: str) -> dict:
    """``{"reason", "crash_file"}`` from a device's `show version` lines. IOS-XE says
    ``Last reload reason: Critical software exception, check bootflash:<file>``; vIOS says
    ``Last reload reason: Unknown reason`` or ``System returned to ROM by <why>``."""
    text = text or ""
    m = _REASON.search(text)
    reason = m.group(1) if m else ""
    if not reason:
        r = _RETURNED.search(text)
        reason = r.group(1) if r else ""
    c = _CRASH.search(text) or _CRASH_ANY.search(text)
    crash = c.group(1).rstrip(",.") if c else ""
    if crash and ", check" in reason:
        reason = reason.split(", check")[0]
    return {"reason": reason.strip(), "crash_file": crash}


def read_reason(dev: dict) -> dict:
    """The device's own reason for its last reload, read once. ``{"reason", "crash_file",
    "error"}``; a read that fails says so and guesses nothing."""
    from modules.connection import with_temp_connection
    from modules.readonly_commands import refusal

    why = refusal(REASON_COMMAND)
    if why:                                    # the allowlist is the authority, even here
        return {"reason": "", "crash_file": "", "error": f"not read: {why}"}
    try:
        # The literal, as REASON_COMMAND says it, so the program's command scans see a read.
        text = with_temp_connection(dev, lambda c: c.send_command(
            "show version | include reason|returned to|uptime is", read_timeout=60))
    except Exception as exc:                   # noqa: BLE001
        return {"reason": "", "crash_file": "", "error": f"{type(exc).__name__}: {exc}"}
    out = reason_from(text if isinstance(text, str) else "")
    out["error"] = "" if (out["reason"] or out["crash_file"]) else \
        "the device's `show version` named no reload reason"
    return out


# ---------------------------------------------------------------------------
# Planned restarts: what the tool did, or was told
# ---------------------------------------------------------------------------

def record_planned(devices, start: float, end: float, by: str, why: str, via: str,
                   list_name: str = "", correction: str = "",
                   new_host_keys: bool = False, unreachable=(), interfaces=(),
                   far_ends=(), restarts: bool = True, near_end: bool = False) -> dict:
    """Record that *devices* (``["*"]`` for every device of *list_name*) will restart between
    *start* and *end* (epoch seconds), on purpose. Refuses a record with no person, no reason
    or an end before its start, because a planned window is what keeps an alert quiet.

    *new_host_keys* says the devices come back with NEW SSH host keys (a rebuild from fresh
    disks, as a lab redeploy is: each device generates its key as it boots).
    Mercury then keeps one new key per device met inside the window instead of refusing it
    (`modules/host_keys.py`, C906); a window says it before the change, or it accepts
    nothing.

    **A window declared AFTER a restart it would cover is refused** (the operator,
    2026-10-02: "don't let a planned-restart window declared after the fact clear an
    unplanned restart"), naming each restart, unless it is marked as a *correction* with
    its own reason: a window that was really planned and only recorded late. A correction
    is kept as one, and History says so.

    *unreachable* names the other devices the operation predicted Mercury loses its path to
    while it runs (the Reload's blast radius), kept on the window as ``expected``: the
    attribution rule (PHASE8_PLAN 20.2, `explained_by`) reads a signal from one of them inside
    the window as the operation's expected effect. Such a device restarts nothing, so it is
    never a device the window names: no restart of it is planned and no new host key of it is
    kept. A window recorded before the field reads as before (expand, then contract).

    *interfaces* names the interfaces an operation takes down on purpose without restarting
    the device (a port bounce, board H's H20: C2704), kept on the window as ``interfaces``: the
    flap record leaves their UPDOWN lines inside it out of guard 13e's count
    (`heal.flaps.flapping`, C2694). A window without it covers the whole device, as before.

    *far_ends* names, as ``(device, interface)`` pairs, the far end of each link the operation
    takes down (the operator, 2026-11-08: "a planned window for any link-affecting operation
    must cover the far end's device and interface too"; C2749), kept on the window as
    ``expected.far_ends``: the far end's drop of the link, its adjacency and its UPDOWN lines
    inside the window are the operation's expected effect (`explained_by`'s ``far_end``,
    `heal.flaps.planned_spans`). Such a device restarts nothing, so it is never a device the
    window names, and *interface* may be ``""`` (a BGP neighbour, no port taken down).

    *restarts* False declares a window whose operation restarts none of *devices*: it only
    takes links down (a deploy's interface sections, C2751), kept as ``"restarts": false``.
    Such a window names its devices only as the links' near ends, so it plans no restart of
    them (a restart inside it is unplanned, `_window_covers`), holds nothing of theirs as
    restarting (`holding`, `explained_by`; the operation's own records explain its own device,
    as a deploy's receipt does), and sets no Grafana silence; what it explains is its
    *far_ends*. A window recorded before the field restarts its devices (expand, then
    contract).

    *near_end*, with *restarts* False, declares that the operation's own records do not
    explain its devices' signals, so the window does, as the near end of each link it takes
    down (C2796): a port bounce or a BGP session clear, whose act keeps no receipt the
    adjacency log or the alerts read, unlike a deploy (its receipt explains its device's
    drops, `attention._explained`). Kept as ``"near_end": true``: `explained_by` explains its
    devices' signals as ``near_end`` (never restarting), and `heal.flaps.planned_spans` leaves
    their named ports' UPDOWN lines out of the flap count. A window without it reads as
    before."""

    devices = [d for d in (devices or []) if d]
    if not devices or not by or not (why or "").strip() or end < start:
        return {"ok": False, "error": "a planned restart names its devices, who planned it, "
                                      "why, and a window whose end is after its start"}
    row = {"devices": devices, "list": list_name, "from": _iso(start), "until": _iso(end),
           "by": by, "why": why.strip(), "via": via, "recorded_at": _iso(time.time())}
    # How *by* was established, decided as a commit's `Actor-Verified:` is, by what the code
    # knows at the moment (C3023: History drew the name alone, so a window nobody verified
    # read like a verified person's). A window recorded before it reads as before.
    from modules import identity
    row["by_verified"] = identity.actor_verification(by)
    if new_host_keys:
        row["new_host_keys"] = True
    others = sorted({d for d in (unreachable or ()) if d and d not in devices})
    if others:
        row["expected"] = {"unreachable": others}
    far = sorted({(str(d), str(i or "")) for d, i in (far_ends or ()) if d and d not in devices})
    if far:
        row.setdefault("expected", {})["far_ends"] = [{"device": d, "interface": i}
                                                      for d, i in far]
    ports = [i for i in (interfaces or ()) if i]
    if ports:
        row["interfaces"] = ports
    if not restarts:
        row["restarts"] = False
        if near_end:
            row["near_end"] = True
    if far and not (correction or "").strip():
        stop = hands_off_far_ends(list_name, far)
        if stop:
            return {"ok": False, "error": stop}
    seen = events()
    if seen["state"] == "unreadable":
        return {"ok": False, "error": "the restart record could not be read, so whether this "
                                      "window covers a restart already seen cannot be told "
                                      f"({seen.get('error')})"}
    covered = [r for r in seen["rows"] if _window_covers(row, r.get("device", ""),
                                                         _epoch(r.get("at", "")),
                                                         r.get("list", ""))]
    if covered and not (correction or "").strip():
        named = "; ".join(f"{r.get('device')} at {r.get('at')}" for r in covered[:10])
        more = f" and {len(covered) - 10} more" if len(covered) > 10 else ""
        return {"ok": False, "covered": covered, "error": (
            f"this window covers {W.counted(len(covered), 'restart')} the tool has already seen ({named}"
            f"{more}): a window declared after the fact does not make them planned. If it was "
            "really planned and only recorded late, mark it as a correction with its reason; "
            "otherwise acknowledge each restart on Needs attention")}
    if correction:
        from modules.nsot.authorisation import MIN_CHARS, MIN_WORDS, reason_problem
        if reason_problem({"line": "", "reason": correction.strip()}):
            return {"ok": False, "error": (f"a correction needs its own reason: at least "
                                           f"{MIN_WORDS} words and {MIN_CHARS} characters "
                                           "saying why the window was recorded late")}
        row["correction"] = correction.strip()
    # The silence, before the row is written, so the row carries its id (B3). A window that
    # has already ended (a correction for the past) silences nothing.
    silence = silence_window(row)
    row["silence"] = silence
    try:
        _append("planned_restarts.jsonl", row)
    except Exception:
        # The window was not recorded, so its silence must not outlive it unrecorded.
        _move_silences(row, time.time(), "the window could not be recorded")
        raise
    return {"ok": True, "record": row, "covered": covered, "silence": silence,
            "silence_words": silence_words(silence)}


# ---------------------------------------------------------------------------
# A window's Grafana silence, and what it holds on Needs attention (B3)
# ---------------------------------------------------------------------------

def _grafana(list_name: str):
    """The Grafana client FOR *list_name* (its own, or the one it inherits): the one place a
    window reaches Grafana, so a test replaces it here."""
    from modules.integrations.grafana import GrafanaIntegration

    return GrafanaIntegration(list_name=list_name) if list_name else GrafanaIntegration()


HANDS_OFF_TAG = "mercury-hands-off"


def hands_off_far_ends(list_name: str, far) -> str:
    """Why a window naming *far* (``(device, interface)`` pairs) as its far ends is refused, or
    ``""``. A device carrying NetBox's tag ``mercury-hands-off`` is never a far end: no
    operation on another device may take its link down or reset its adjacency (the operator,
    2026-11-08, decision 6: "a probe or operation whose window names <the device> as a far end
    is refused"). An operation aimed at the device itself is its person's own choice, and is
    not refused here. Why a tag: which device must not be disturbed is a decision about the
    network that nothing on it can be read to answer. A list whose devices are not NetBox's
    carries no tags, so it refuses nothing; an inventory that cannot be read refuses, since
    unread is not "tags none"."""
    if not list_name:
        return ("this window names far ends but no network, so whether one carries NetBox's "
                f"tag {HANDS_OFF_TAG} cannot be told: nothing was sent")
    from modules.inventory import source_config

    try:
        source = (source_config.load(list_name) or {}).get("source") or "local"
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        return (f"{list_name}'s inventory source could not be read ({exc}), so whether a far "
                f"end carries NetBox's tag {HANDS_OFF_TAG} cannot be told: nothing was sent")
    if source != source_config.SOURCE_NETBOX:
        return ""                                     # a local list's devices carry no tags
    try:
        inventory = _inventory_of(list_name)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        return (f"{list_name}'s inventory could not be read ({exc}), so whether a far end "
                f"carries NetBox's tag {HANDS_OFF_TAG} cannot be told: nothing was sent")
    known = {d.get("hostname"): d for d in inventory or [] if d.get("hostname")}
    unknown = sorted({d for d, _i in far if d not in known})
    if unknown:
        return (f"this window names {', '.join(unknown)} as a far end, and "
                f"{'it is' if len(unknown) == 1 else 'they are'} not in {list_name}'s inventory "
                f"as read now, so whether {'it carries' if len(unknown) == 1 else 'each carries'}"
                f" NetBox's tag {HANDS_OFF_TAG} cannot be told: nothing was sent")
    named = sorted({(d, i) for d, i in far
                    if HANDS_OFF_TAG in (known[d].get("_tags") or ())})
    if not named:
        return ""
    words = ", ".join(f"{d} {i}".strip() for d, i in named)
    return (f"this window names {words} as a far end, and "
            f"{'it carries' if len(named) == 1 else 'each carries'} NetBox's tag "
            f"{HANDS_OFF_TAG} on {list_name}, so no operation on another device may take its "
            "link down or reset its adjacency (the operator, 2026-11-08): nothing was sent")


def _inventory_of(list_name: str) -> list:
    """*list_name*'s devices, read without creating its folder."""
    from modules.config import list_data_path
    from modules.device import load_saved_devices

    return load_saved_devices(os.path.join(list_data_path(list_name), "devices.csv"))


def _targets(p: dict) -> tuple:
    """``(names, addresses)`` the window's silence matches: its devices (every device of its
    network for ``"*"``) and each one's management address, the `instance` an SNMP rule
    carries."""
    devices = list(p.get("devices") or [])
    inventory = _inventory_of(p.get("list", "")) if p.get("list") else []
    if "*" in devices:
        names = sorted(d["hostname"] for d in inventory if d.get("hostname"))
    else:
        names = sorted(set(devices))
    ips = sorted({d["ip"] for d in inventory if d.get("hostname") in names and d.get("ip")})
    return names, ips


def _matchers(names: list, ips: list) -> list:
    """One matcher set per silence: Alertmanager ANDs the matchers in one silence, so the
    `device` label and the `instance` address are two silences, each a regular expression
    over every name (Grafana anchors it)."""
    out = []
    if names:
        out.append([{"name": "device", "isRegex": True,
                     "value": "|".join(re.escape(n) for n in names)}])
    if ips:
        out.append([{"name": "instance", "isRegex": True,
                     "value": "(" + "|".join(re.escape(i) for i in ips) + ")(:[0-9]+)?"}])
    return out


def silence_window(p: dict, now: float = None) -> dict:
    """Set the window's Grafana silences: ``{"state": "set"|"failed"|"not_configured"|
    "not_needed", "silences": [{"id", "matcher", "starts_at", "ends_at"}], "ends_at",
    "error"}``. Never raises: a window is recorded whether or not Grafana took the silence,
    and the result says which."""
    now = time.time() if now is None else now
    start, end = _epoch(p["from"]), _epoch(p["until"]) + SETTLE_SECONDS
    if p.get("restarts") is False and not p.get("near_end"):
        # A window that restarts nothing silences nothing (C2751): its own device's alerts are
        # its operation's to answer (a deploy's verify), and its far ends' are C2752's. A
        # near-end window (a bounce's, a clear's; C2796) keeps the silence it had as a restart
        # window: the link it takes down raises its device's alerts, which the window explains.
        return {"state": "not_restarting", "silences": [], "ends_at": "",
                "error": "the operation restarts no device"}
    if end <= now:
        return {"state": "not_needed", "silences": [], "ends_at": _iso(end),
                "error": "the window and its settle margin have already passed"}
    try:
        client = _grafana(p.get("list", ""))
        if not client.is_configured():
            return {"state": "not_configured", "silences": [], "ends_at": "",
                    "error": "Grafana is not configured for this network"}
        names, ips = _targets(p)
    except Exception as exc:                     # noqa: BLE001 - said on the window
        return {"state": "failed", "silences": [], "ends_at": "",
                "error": f"{type(exc).__name__}: {exc}"}
    sets = _matchers(names, ips)
    if not sets:
        return {"state": "failed", "silences": [], "ends_at": "",
                "error": f"no device of {p.get('list') or 'the network'} to name"}
    starts_at = _iso(min(start, now))
    comment = (f"Mercury planned-restart window ({p.get('via', '')}): {p.get('why', '')}"
               f" (until {p['until']}, plus {SETTLE_SECONDS // 60} min to settle)")
    done, errors = [], []
    for matchers in sets:
        got = client.put_silence(matchers=matchers, starts_at=starts_at, ends_at=_iso(end),
                                 created_by=p.get("by", ""), comment=comment,
                                 via=f"planned-restart window ({p.get('via') or 'declared'})",
                                 verified=WINDOW_PERSON)
        words = f"{matchers[0]['name']}=~{matchers[0]['value']}"
        if got.get("ok"):
            done.append({"id": got["id"], "matcher": words, "starts_at": starts_at,
                         "ends_at": _iso(end)})
        else:
            errors.append(f"{words}: {got.get('error')}")
    if errors:
        log.warning("restarts: a planned window's Grafana silence was not set: %s",
                    "; ".join(errors))
    return {"state": "failed" if errors else "set", "silences": done, "ends_at": _iso(end),
            "error": "; ".join(errors)}


def silence_words(s: dict) -> str:
    """The window's result, said: what Grafana's alerts are doing."""
    s = s or {}
    state = s.get("state")
    if state == "set":
        return (f"Grafana's alerts on its devices are silenced until {s.get('ends_at')} "
                f"(silence {', '.join(x['id'] for x in s.get('silences') or [])})")
    if state == "not_configured":
        return "Grafana is not configured for this network, so no alert of its was silenced"
    if state == "not_needed":
        return "no Grafana silence: the window and its settle margin have already passed"
    if state == "not_restarting":
        return "no Grafana silence: the operation restarts no device"
    set_ = [x["id"] for x in s.get("silences") or []]
    return ("Grafana's alerts are NOT silenced: " + (s.get("error") or "no reason recorded")
            + (f" (silence {', '.join(set_)} was set for the rest)" if set_ else ""))


def window_id(p: dict) -> str:
    """A window's identity: what it declared and when, never its silence."""
    import hashlib

    key = {k: p.get(k) for k in ("devices", "list", "from", "until", "by", "why",
                                 "recorded_at")}
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16]


def _move_silences(p: dict, ends: float, why: str) -> list:
    """Move the end of every silence the window set to *ends*: ``[{"id", "ends_at", "ok",
    "error"}]``. The same start and matchers keep it the same silence in Grafana."""
    out = []
    silences = ((p.get("silence") or {}).get("silences")) or []
    if not silences:
        return out
    try:
        client = _grafana(p.get("list", ""))
    except Exception as exc:                     # noqa: BLE001
        return [{"id": s.get("id"), "ok": False, "error": f"{type(exc).__name__}: {exc}"}
                for s in silences]
    for s in silences:
        name, _sep, value = (s.get("matcher") or "").partition("=~")
        ends_at = _iso(max(ends, _epoch(s.get("starts_at", "")) + 1))
        got = client.put_silence(matchers=[{"name": name, "value": value, "isRegex": True}],
                                 starts_at=s.get("starts_at", ""), ends_at=ends_at,
                                 created_by=p.get("by", ""), silence_id=s.get("id", ""),
                                 via="planned-restart window ended", verified=WINDOW_PERSON,
                                 comment=f"Mercury planned-restart window: {p.get('why', '')}"
                                         f" ({why})")
        out.append({"id": got.get("id") or s.get("id"), "was": s.get("id"),
                    "ends_at": ends_at, "ok": bool(got.get("ok")), "error": got.get("error", "")})
    return out


def end_window(p: dict, at: float, why: str, by: str = "", via: str = "",
               correction: str = "") -> dict:
    """End window *p* early, at *at* (a reload that is back; a person ending an abandoned
    attempt's window, `end_planned`; every device it expected new SSH host keys from having
    answered with one, `host_keys.complete_windows`): recorded in
    `planned_restart_ends.jsonl`, and its silences moved to end `SETTLE_SECONDS` later, since
    the alerts outlast the return. ``{"ok", "ended_at", "silences", "words", "error"}``."""

    moved = _move_silences(p, at + SETTLE_SECONDS, why)
    row = {"window": window_id(p), "ended_at": _iso(at), "why": why, "by": by,
           "silences": moved, "recorded_at": _iso(time.time())}
    if by:
        # How *by* was established, as a commit records it (C3023).
        from modules import identity
        row["by_verified"] = identity.actor_verification(by)
    if via:
        row["via"] = via
    if correction:
        row["correction"] = correction
    try:
        _append("planned_restart_ends.jsonl", row)
    except Exception as exc:                     # noqa: BLE001 - said on the result
        log.error("restarts: the window's end was NOT recorded: %s", exc)
        return {"ok": False, "ended_at": row["ended_at"], "silences": moved,
                "error": f"the end was not recorded: {exc}",
                "words": f"the window's end was NOT recorded ({exc})"}
    moved_said = moved_words(moved)
    words = f"window ended {row['ended_at']} ({why})" + (f"; {moved_said}" if moved_said else "")
    return {"ok": True, "ended_at": row["ended_at"], "silences": moved, "words": words,
            "error": ""}


def moved_words(moved: list) -> str:
    """What ending a window did to its silences (`_move_silences`' answer), said: the end
    they moved to, or each one not moved with why; "" when it set none. The end's result and
    History's window row both say it (C1106)."""
    moved = moved or []
    bad = [m for m in moved if not m.get("ok")]
    if bad:
        return ("Grafana's silence was NOT moved: "
                + "; ".join(f"{m.get('was') or m.get('id')}: {m.get('error')}" for m in bad))
    return f"Grafana's silence now ends {moved[0].get('ends_at')}" if moved else ""


def ends() -> dict:
    """``{window id: ended_at epoch}``: every window ended early. An unreadable record ends
    none, so a window is held to its declared end, never cut short by a guess."""
    got = _read("planned_restart_ends.jsonl")
    out = {}
    for r in got["rows"]:
        at = _epoch(r.get("ended_at", ""))
        if r.get("window") and at:
            out[r["window"]] = min(at, out.get(r["window"], at))
    return out


def end_rows() -> dict:
    """``{window id: row}``: the EARLIEST end recorded for each window ended early, with who
    ended it, why and how. An unreadable record ends none (as `ends`)."""
    out = {}
    for r in _read("planned_restart_ends.jsonl")["rows"]:
        at = _epoch(r.get("ended_at", ""))
        if r.get("window") and at and (
                r["window"] not in out or at < _epoch(out[r["window"]]["ended_at"])):
            out[r["window"]] = r
    return out


def find_window(list_name: str, ref: str, planned: list = None) -> dict:
    """The one window of *list_name* that *ref* names: its ``recorded_at`` as the record
    prints it (``2026-10-19T19:16:50Z``, the time `scripts/nmas-planned-restart` says it was
    recorded) or its id (`window_id`). ``{"ok", "window", "error"}``; none or two is refused,
    naming what was looked for and what there is."""
    planned = planned_rows() if planned is None else planned
    ref = (ref or "").strip()
    mine = [p for p in planned if (p.get("list") or "") == (list_name or "")]
    found = [p for p in mine if ref and ref in (p.get("recorded_at"), window_id(p))]
    if len(found) == 1:
        return {"ok": True, "window": found[0], "error": ""}
    named = "; ".join(f"recorded {p.get('recorded_at')} ({p.get('from')} to "
                      f"{p.get('until')}, {', '.join(p.get('devices') or [])})"
                      for p in mine[-5:]) or "none"
    if found:
        return {"ok": False, "window": None, "error": (
            f"{len(found)} windows of {list_name!r} match {ref!r}; name one by its id: "
            + ", ".join(window_id(p) for p in found))}
    return {"ok": False, "window": None, "error": (
        f"no planned window of {list_name!r} was recorded at {ref!r} or has that id; its "
        f"latest: {named}")}


#: Declare a planned restart…'s steps (C1361; `declare`), as its manual page names them.
DECLARE_STEPS = (("far_ends", "Find the far end of each of the device's links, from "
                               "committed intent"),
                 ("check", "Check the window: a person, a reason, no far end tagged "
                           "hands-off, no restart already seen inside it"),
                 ("silence", "Silence Grafana's alerts for the window's devices"),
                 ("record", "Record the window, append-only"))


def declare(list_name: str, devices, start: float, end: float, *, by: str, why: str, via: str,
            correction: str = "", new_host_keys: bool = False) -> dict:
    """A person's planned-restart window over *devices* of *list_name*, from *start* to *end*:
    the far end of each of their links found from committed intent (C2751,
    `neighbours.restart_far_ends`), then `record_planned`. The one path both the API's
    ``POST /restarts/planned`` and the device page's Declare a planned restart… (C1361) take,
    so the two refuse alike. ``record_planned``'s answer with ``far_ends`` (``[(device,
    interface)]``); intent that cannot be read refuses the window, naming why, since its far
    ends cannot be told."""
    from modules.neighbours import restart_far_ends

    far, err = restart_far_ends(list_name, devices)
    if err:
        return {"ok": False, "far_ends": [], "error": (
            f"committed intent of {list_name} could not be read ({err}), so the far ends of "
            f"{', '.join(devices)}'s links cannot be told: no window was recorded")}
    got = record_planned(devices, start, end, by, why, via, list_name=list_name,
                         correction=correction, new_host_keys=new_host_keys, far_ends=far)
    got["far_ends"] = list(far)
    if got["ok"]:
        log.info("planned restart recorded via %s by %s: %s", via, by, got["record"])
    return got


def end_planned(list_name: str, ref: str, *, by: str, why: str, via: str,
                at: float = None, correction: str = "") -> dict:
    """End the planned window *ref* of *list_name* (`find_window`) at *at* (default now), as
    *by*, for *why* (the operator, 2026-10-19, C1389: "abandoning an operation ends its
    planned-restart window at once"). An ended window covers nothing after its end: no
    restart (beyond the slack a restart's estimated time needs, `_window_covers`), no new
    SSH host key, and a window expecting new keys is summed up then
    (`host_keys.close_windows`). ``{"ok", "error", "window", "ended"}``.

    Refused, naming both operands: no person or no reason; a window that has already ended
    by *at* (its declared end, or an earlier recorded end); and an end more than a minute in
    the past without a *correction* saying why it is recorded late (as `record_planned`
    refuses a late window: a past end changes what was judged)."""
    now = time.time()
    at = now if at is None else at
    if not by or not (why or "").strip():
        return {"ok": False, "error": "ending a planned window names who ends it and why"}
    got = find_window(list_name, ref)
    if not got["ok"]:
        return {"ok": False, "error": got["error"]}
    p = got["window"]
    end = window_end(p, ends())
    if at >= end:
        return {"ok": False, "window": p, "error": (
            f"the window recorded {p.get('recorded_at')} already ends at {_iso(end)}"
            + (" (ended early)" if p.get("ended_at") else " (its declared end)")
            + f", not after {_iso(at)}: nothing to end")}
    if at < now - 60:
        from modules.nsot.authorisation import MIN_CHARS, MIN_WORDS, reason_problem
        if reason_problem({"line": "", "reason": (correction or "").strip()}):
            return {"ok": False, "window": p, "error": (
                f"an end at {_iso(at)}, before now ({_iso(now)}), changes what was already "
                f"judged: it needs a correction saying why it is recorded late (at least "
                f"{MIN_WORDS} words and {MIN_CHARS} characters)")}
    elif correction:
        correction = ""                     # an end now is not late: nothing to correct
    ended = end_window(p, at, why.strip(), by=by, via=via, correction=correction.strip())
    if not ended["ok"]:
        return {"ok": False, "window": p, "error": ended["error"]}
    return {"ok": True, "error": "", "window": p, "ended": ended}


def window_end(p: dict, ended: dict) -> float:
    """When window *p* ends: its declared end, or earlier when it was ended early."""
    until = _epoch(p.get("until", ""))
    early = (ended or {}).get(window_id(p))
    return min(until, early) if early else until


def _names(p: dict, device: str, list_name: str) -> bool:
    """Whether window *p* names *device* of *list_name* (by name, or ``"*"`` for its list) as a
    device it restarts. A window that restarts nothing (``"restarts": false``, a deploy's
    links, C2751) names none: its devices are only its links' near ends."""
    if p.get("restarts") is False:
        return False
    # C4496: a named device too, only on the window's own network (a same-named device on
    # another network is not the one restarting), as the near and far ends already keep.
    return (device in p.get("devices", []) and _same_network(p, list_name)) or (
        "*" in p.get("devices", []) and (p.get("list") == list_name if p.get("list")
                                         else _legacy_covers(list_name)))


def _same_network(p: dict, list_name: str) -> bool:
    """Whether window *p* is on *list_name*'s network: an ask naming no network matches any
    (a caller with none); a window naming none is Default's (`_legacy_covers`)."""
    if not p.get("list"):
        return _legacy_covers(list_name)
    return not list_name or p.get("list") == list_name


def _legacy_covers(list_name: str) -> bool:
    """Whether a window recorded before windows named their network covers *list_name*: only
    Default, the one network there was then (C973: it covered every network, so it could hide
    another network's unplanned restart); an ask naming no network, as before."""
    from modules import list_settings

    return not list_name or list_settings.is_default(list_name)


def holding(device: str, list_name: str, now: float, *, margin: float = 0,
            planned: list = None, ended: dict = None):
    """The planned window *device* of *list_name* is inside at *now* (its start to its end,
    plus *margin*), newest first, or None. ``{"window", "end", "words"}``: the end is the
    window's own (declared, or ended early)."""
    planned = planned_rows() if planned is None else planned
    ended = ends() if ended is None else ended
    for p in reversed(planned):
        if not _names(p, device, list_name):
            continue
        end = window_end(p, ended)
        if _epoch(p.get("from", "")) - 60 <= now <= end + margin:
            return {"window": p, "end": end,
                    "words": f"{device} is restarting as planned (until {_iso(end)}, by "
                             f"{p.get('by') or 'an unrecorded person'})"}
    return None


def explained_by(device: str, list_name: str, now: float, *, margin: float = SETTLE_SECONDS,
                 planned: list = None, ended: dict = None):
    """The attribution rule (PHASE8_PLAN 20.2; the operator's brief of 2026-11-01, item 4):
    the planned window that explains a signal from *device* of *list_name* at *now*, or None.
    A window explains its own devices (they restart), and the devices its operation predicted
    Mercury loses its path to (``expected.unreachable``, `record_planned`), from its start
    until its end plus *margin*, the settle time (`SETTLE_SECONDS`, the device page's hold).
    A window declaring its devices the near end of the links it takes down (`near_end_of`,
    C2796: a port bounce, a session clear) explains their signals too, never as a restart.
    ``{"window", "end", "how", "words"}``: *how* is ``restarting``, ``unreachable``,
    ``near_end`` or ``far_end``; the
    words name the operation, who declared it and when it is expected back. A signal past
    the margin is not explained, so it is raised as before ("overdue")."""
    planned = planned_rows() if planned is None else planned
    ended = ends() if ended is None else ended
    for p in reversed(planned):
        own = _names(p, device, list_name)
        same_list = _same_network(p, list_name)
        expected = device in ((p.get("expected") or {}).get("unreachable") or []) and same_list
        far = next((f for f in far_ends_of(p) if f["device"] == device), None) \
            if same_list else None
        near = near_end_of(p, device, list_name)
        if not (own or expected or far or near):
            continue
        end = window_end(p, ended)
        if not _epoch(p.get("from", "")) - 60 <= now <= end + margin:
            continue
        by = p.get("by") or "an unrecorded person"
        back = _iso(end + margin)
        if own:
            # `holding`'s own words, so a row a window already held reads as it did.
            words = f"{device} is restarting as planned (until {_iso(end)}, by {by})"
            how = "restarting"
        elif expected and p.get("restarts") is False:
            # C2274: a deploy whose program cuts Mercury's path restarts nothing.
            ports = ", ".join(p.get("interfaces") or [])
            words = (f"{device} is out of Mercury's reach as expected while the "
                     f"{p.get('via') or 'planned operation'} of "
                     f"{', '.join(p.get('devices') or ['a device'])} takes "
                     f"{ports or 'its links'} down (by {by}); expected back by {back}")
            how = "unreachable"
        elif expected:
            words = (f"{device} is out of Mercury's reach as expected while "
                     f"{', '.join(p.get('devices') or ['a device'])} restarts as planned (by "
                     f"{by}); expected back by {back}")
            how = "unreachable"
        elif near:
            ports = ", ".join(p.get("interfaces") or [])
            # A window naming no port (a session clear of a peer no interface was read for)
            # says a link or session of the device, never that the device is down.
            words = ((f"{device} {ports} is taken down on purpose" if ports else
                      f"a link or session of {device} is taken down on purpose")
                     + f" ({p.get('via') or 'a planned operation'}, by {by}); expected back "
                     f"by {back}")
            how = "near_end"
        else:
            near = ", ".join(p.get("devices") or ["a device"])
            ports = ", ".join(p.get("interfaces") or [])
            words = (f"{device}{' ' + far['interface'] if far['interface'] else ''} is the far "
                     f"end of {near}{' ' + ports if ports else ''}, taken down on purpose "
                     f"({p.get('via') or 'a planned operation'}, by {by}); expected back by "
                     f"{back}")
            how = "far_end"
        return {"window": p, "end": end, "how": how, "words": words}
    return None


#: The windows a person declared (the operator, 2026-11-17, round 2 of the speed pass): through
#: ``POST /restarts/planned`` (``api``) or the Reload's own window (``reload``). Only these hold
#: a heal (`heal.guards.g3_planned`); a window a deploy, a heal or a probe declared itself
#: (``deploy``, ``heal-bounce``, ``heal-clear``, ...) still explains signals and keeps alerts
#: quiet, and holds no heal.
PERSON_VIAS = ("api", "reload")


def person_declared(p: dict) -> bool:
    """Whether window *p* is one a person declared (`PERSON_VIAS`)."""
    return str((p or {}).get("via") or "") in PERSON_VIAS


def explained_by_person(device: str, list_name: str, now: float, **kw):
    """`explained_by` over the windows a person declared only (`person_declared`): what holds
    a heal (guard 3)."""
    rows = [p for p in planned_rows() if person_declared(p)]
    return explained_by(device, list_name, now, planned=rows, **kw)


def near_end_of(p: dict, device: str, list_name: str) -> bool:
    """Whether window *p* names *device* of *list_name* as the near end of the links it takes
    down on purpose, its own signals the window's to explain (``near_end``, `record_planned`;
    C2796): a window that restarts nothing and declares it. A restart window names its devices
    by `_names` instead; a deploy's leaves them to its receipts."""
    if p.get("restarts") is not False or not p.get("near_end"):
        return False
    # The window's own network only, a named device as much as ``"*"`` (as the far ends'
    # ``same_list`` in `explained_by`): a bounce on one network explains nothing of a
    # same-named device on another.
    if not _same_network(p, list_name):
        return False
    return device in p.get("devices", []) or "*" in p.get("devices", [])


def far_ends_of(p: dict) -> list:
    """Window *p*'s far ends (`record_planned`'s *far_ends*), ``[{"device", "interface"}]``;
    a window recorded before the field has none (expand, then contract)."""
    return [f for f in ((p.get("expected") or {}).get("far_ends") or [])
            if isinstance(f, dict) and f.get("device")]


def ended_while_down(device: str, list_name: str, now: float, since: float, *,
                     planned: list = None, ended: dict = None):
    """The newest window for *device* that ENDED while it was down (after *since*, before
    *now*), or None: the one a not-answering row names."""
    planned = planned_rows() if planned is None else planned
    ended = ends() if ended is None else ended
    for p in reversed(planned):
        if _names(p, device, list_name) and since <= window_end(p, ended) < now:
            return p
    return None


def _read_jsonl(path: str) -> dict:
    if not os.path.exists(path):
        return {"state": "absent", "rows": []}
    rows = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    return {"state": "ok", "rows": rows}


def _window_covers(p: dict, device: str, at: float, list_name: str) -> bool:
    """Whether window *p* covers a restart of *device* at *at*: from its start until its end
    (declared, or EARLIER when it was ended: `ended_at`, C1389) plus the slack. The slack
    stays after an early end because a restart's time is an estimate from the device's own
    ticks, which can put it minutes after the real restart (`drops`)."""
    if not _names(p, device, list_name):
        return False
    end = _epoch(p["until"])
    if p.get("ended_at"):
        end = min(end, _epoch(p["ended_at"]))
    return _epoch(p["from"]) - 60 <= at <= end + PLANNED_SLACK_SECONDS


def planned_for(device: str, at: float, planned: list, list_name: str = "", seen=None):
    """The planned record covering a restart of *device* at *at*, or None. With *seen*
    (when the tool recorded the restart), a window recorded AFTER that counts only when it
    is a correction (`record_planned`): declared after the fact, it never clears one."""
    for p in planned:
        if not _window_covers(p, device, at, list_name):
            continue
        if seen is not None and not p.get("correction") and \
                _epoch(p.get("recorded_at", "")) > seen:
            continue
        return p
    return None


def seen_at(r: dict) -> float:
    """When the tool recorded restart *r*: its `recorded_at`, or, for a row written before
    that field existed, the sample it was found in (the earliest it could have been seen,
    so a window recorded later never passes as earlier)."""
    return _epoch(r.get("recorded_at") or r.get("seen_at") or r.get("at", ""))


# ---------------------------------------------------------------------------
# The record of every restart
# ---------------------------------------------------------------------------

def events(device: str = "", list_name: str = "") -> dict:
    """``{"state", "rows"}``: every restart recorded, newest first, filtered by device and
    list. *state* says absent (none recorded yet) or unreadable, never an empty list for
    either."""
    got = _read("restarts.jsonl")
    rows = [r for r in got["rows"]
            if (not device or r.get("device") == device)
            and (not list_name or r.get("list") == list_name)]
    rows.sort(key=lambda r: _epoch(r.get("at", "")), reverse=True)
    return dict(got, rows=rows)


def judged(rows: list, planned: list) -> list:
    """*rows* with each one's planned verdict taken from the planned windows recorded now. A
    window recorded after the restart was seen counts only as a CORRECTION (its reason kept
    on the row); a restart the tool recorded as planned stays planned."""
    out = []
    for r in rows:
        r = dict(r)
        if not r.get("planned"):
            p = planned_for(r.get("device", ""), _epoch(r.get("at", "")), planned,
                            r.get("list", ""), seen=seen_at(r))
            if p:
                r.update(planned=True, planned_by=p.get("by", ""), planned_why=p.get("why", ""),
                         planned_correction=p.get("correction", ""))
        out.append(r)
    return out


def planned_rows() -> list:
    """The planned windows, or [] when none are recorded; an unreadable record raises, because
    reading it as "nothing planned" would raise a row for every planned restart. A window
    ended early carries its end (`_with_ends`)."""
    got = _read("planned_restarts.jsonl")
    if got["state"] == "unreadable":
        raise RuntimeError(f"the planned-restart record could not be read: {got.get('error')}")
    return _with_ends(got["rows"])


def _with_ends(rows: list) -> list:
    """*rows* with each window ended before its declared end carrying ``ended_at``,
    ``ended_by``, ``ended_why`` and ``ended_via`` (the earliest end recorded for it,
    `planned_restart_ends.jsonl`), so every reader of the windows (a restart's verdict, a
    new host key, a window's summary) holds it to the end that happened (C1389: a window
    whose attempt was abandoned stayed open, and took keys, for most of an hour). An
    unreadable end record ends none: a window is then held to its declared end, never cut
    short by a guess."""
    found = end_rows()
    if not found:
        return rows
    out = []
    for p in rows:
        e = found.get(window_id(p))
        if e and _epoch(e.get("ended_at", "")) < _epoch(p.get("until", "")):
            p = dict(p, ended_at=e["ended_at"], ended_by=e.get("by", ""),
                     ended_by_verified=e.get("by_verified", ""),
                     ended_why=e.get("why", ""), ended_via=e.get("via", ""),
                     # Its silences as the end moved them (C1106), each with its new end.
                     ended_silences=e.get("silences") or [])
            if e.get("correction"):
                p["ended_correction"] = e["correction"]
        out.append(p)
    return out


def known(device: str, at: float, rows: list, list_name: str = "") -> bool:
    return any(r.get("device") == device and r.get("list", "") == list_name
               and abs(_epoch(r.get("at", "")) - at) < SAME_RESTART_SECONDS for r in rows)


def append(row: dict) -> None:
    _append("restarts.jsonl", row)


def change_before(r: dict, rows: list) -> dict:
    """The one of *rows* (a device's receipts, `nsot.receipts.read`) whose change was sent to the
    device shortly before the restart *r*, or ``{}`` (C3905: a repair of Mercury's crashed a
    router, the run was recorded only as "unverified", and the restart's row named no change).
    Shortly before: recorded from `PLANNED_SLACK_SECONDS` before the device last answered to the
    same after it was back, since a run whose device restarts under it records itself only
    once its reads give up. The newest recorded by the time it was back, else the first after:
    a repair sent to the device once it was back is never the one named over it. Near in time is not a cause: the row says what was sent and when,
    and the person reads both. PURE."""
    from modules.nsot import receipts

    back = _epoch(r.get("at", ""))
    if not back:
        return {}
    seen = _epoch(r.get("last_seen") or "") or back
    near = sorted((_epoch(x.get("at") or ""), n) for n, x in enumerate(rows or ())
                  if receipts.row_sent(x)
                  and seen - PLANNED_SLACK_SECONDS <= _epoch(x.get("at") or "")
                  <= back + PLANNED_SLACK_SECONDS)
    by_then = [n for at, n in near if at <= back]
    return rows[by_then[-1] if by_then else near[0][1]] if near else {}


def change_words(r: dict, kept: dict = None) -> str:
    """"Mercury sent it 14 lines around then (a command plan, recorded at 2026-11-17T01:31:38Z)"
    for an unplanned restart *r* a change of Mercury's came near (`change_before`), or ``""``.
    A record that cannot be read is said, never read as no change. *kept* holds each network's
    record once read, for a caller saying many restarts. ``""`` for a restart naming no
    network, whose receipts are nobody's to read."""
    from modules.nsot import receipts

    name, kept = r.get("list") or "", {} if kept is None else kept
    if not name:
        return ""
    if name not in kept:
        kept[name] = receipts.read(name, limit=None)
    got = kept[name]
    if got["state"] == "unreadable":
        return ("whether Mercury sent it a change around then could not be read "
                f"({got.get('error') or 'no reason given'})")
    x = change_before(r, [x for x in got["rows"] if x.get("device") == r.get("device")])
    if not x:
        return ""
    n = receipts.config_lines(x)
    return (f"Mercury sent it {n} line{'' if n == 1 else 's'} around then "
            f"({receipts.noun(x)}, recorded at {x['at']})")


def words(r: dict) -> str:
    """"r3 restarted unexpectedly at 2026-10-02T08:34:00Z — reason: critical software exception
    (crash file saved)". Its times are instants (C3290): Needs attention and History's restart
    record draw them through the one clock, in the viewer's zone."""
    when = _iso(_epoch(r.get("at", "")))
    if r.get("last_seen"):
        when += f" (last answered {_iso(_epoch(r['last_seen']))})"
    how = "restarted as planned" if r.get("planned") else "restarted unexpectedly"
    reason = (r.get("reason") or "").strip()
    tail = (f" — reason: {lower_start(reason)}" if reason else
            f" — reason not read ({r.get('reason_error') or 'no answer'})")
    if r.get("crash_file"):
        tail += " (crash file saved)"
    return f"{r.get('device')} {how} at {when}{tail}"
