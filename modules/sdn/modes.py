"""The SDN responses' modes, per network (PHASE8_PLAN 17.1 S9 and 17.4): Phase 9's autonomy in
miniature. Deterministic; no AI.

- **HITL, the default.** A detection's response is previewed and waits for a person's confirm
  by hash, as every operation does.
- **AUTO, off by default.** Turned on for one network by a verified person (no role is an
  admin's yet: C1655) with a recorded reason, an expiry and the risk class it allows (``low``:
  rate-limit and drop; ``medium``: also remove a flow). While it is on, the loop applies only
  catalogue actions within that class; anything else stays HITL. Each autonomous action is
  recorded as autonomous, naming the setting and its reason (`autonomous`). At the expiry the
  mode is HITL again, and the record says so once (``expired``). Turning it off is one action
  and takes effect at once.

- **Dry run (C2012; PHASE8_PLAN 17.7, item 3).** A person confirms each response, as by
  default, and beside each one the loop records what AUTO would have done with it (`would`): the
  action it would have sent, previewed as AUTO's is and never sent, or why it would have left it
  to a person. What the person then did is compared with it, per rule (`agreement`), so AUTO can
  be judged before it acts. It sends nothing, so any network may run one, whatever its stage, and
  it has no expiry. AUTO's own limits (below) are not judged in it.

**AUTO answers only the rules a person approved for it (C2013; PHASE8_PLAN 17.7, item 4).** Each
approval (`declared.approve`) names its rule, the highest risk AUTO may take on it, an owner, a
reason and an end within `declared.MAX_DAYS` days. `turn_on` refuses a network with none; the
window's allowed risk and the rule's both bind (`decide`); an approval that cannot be read is
none.

**Stop self-healing everywhere stops AUTO too (C2016; PHASE8_PLAN 17.7, item 8).** The
installation's one stop switch (`heal.policy.stopped`) suspends AUTO on every network: nothing
runs unattended (`decide`, and asked again at the send, `closed_loop.respond_to_threat`), and
AUTO cannot be turned on until a person resumes; a switch that cannot be read is stopped.
Resuming lifts the suspension of an AUTO not yet at its expiry, as its preview says.

**AUTO turns itself off (C2011; PHASE8_PLAN 17.7, item 2).** Whatever it runs, it stops, and a
person confirms each response again, when: it answered `ACTIONS_AN_HOUR` detections on the
network within an hour and another fires (that one is a person's, nothing sent); a source it
already answered since it was turned on fires again, so its answer did not hold (a person's
too); an action of its own ends otherwise than verified (a Verify that failed, a rollback); or
`REFUSED_AN_HOUR` AI classifications are refused by the check within an hour. `breaker` asks the
first two before AUTO's preview, `refusals` the last, and the loop says the third (`trip`, once,
with its reason). Only a person turns AUTO on again. The numbers are in code, not settings: each
can only end AUTO early. Cost: a person's press to turn AUTO on again after a busy hour.
Prevents: a wrong rule, or an answer that does not work, repeated unattended until the expiry.

**The store** (``sdn_mode.jsonl`` in the network's folder): append-only, one line per change
(``on``, ``dry_run``, ``off``, ``expired``, ``tripped``), owner-only, under a cross-process lock; the mode now is the last
line's, judged against the clock. An unreadable store answers HITL and says so: it never reads
as AUTO.

**The guard (C2009; PHASE8_PLAN 17.7):** each network carries a stage, the network setting
``network_stage`` (``lab``, ``pilot`` or ``production``; empty is not marked), its own and never
inherited from Default (`settings_scope.OWN_ONLY`). Until the AUTO production-readiness gate is
complete, AUTO is turned on only on a network marked lab (`turn_on`), and AUTO recorded on runs
nothing unattended while the network is not marked lab (`decide`, failing closed: a network
marked otherwise since, not marked, or whose stage cannot be read is never read as lab).
`stage` is the one reader; `set_stage` the one writer (a verified person, a reason; recorded
in the network's settings record with the stage before and after).

**AUTO never acts on an inferred source (C2147; the operator's rule, 2026-10-29, PHASE8_PLAN
17.7).** A drop or a rate limit (`SOURCE_ACTIONS`) runs unattended only on a source the flows
themselves name. A detection whose source came from the controller's topology (C2002's
``source_from``, `detect.port_source`), or that names no single source (so any source would be
looked up in the topology or chosen by a person), always goes to a person, whatever the
network's mode or the action's risk (`source_refusal`, asked by `decide`); the apply refuses
an unattended confirm whose ask's source was found or chosen so (`closed_loop.
respond_to_threat`). Cost: one more response awaiting a person when a flood's flows match MAC
addresses only. Prevents: an unattended drop or rate limit of the wrong host, chosen by
inference.
"""

import json
import logging
import os
import time
from modules import filestore

log = logging.getLogger(__name__)

FILE_NAME = "sdn_mode.jsonl"
MODES = ("hitl", "dry_run", "auto")
#: The words for the default mode, from this one place (C4295, Stage 5 step 6's plain language:
#: "HITL" was drawn on SDN › Responses, Needs attention and the loop's stored words). The mode's
#: key stays "hitl"; AUTO keeps its name (its button and the gate name it).
PERSON_WORDS = "A person confirms each response"
#: One response a person confirms though AUTO is on (its risk, its source, a failure).
THIS_ONE_WORDS = "A person confirms this one"
#: A response kept for a person's confirm, as the loop's record says it.
AWAITING_WORDS = "Awaiting a person's confirm"
#: The mode in a badge or a summary line, by its key.
BADGE = {"hitl": "A person confirms", "dry_run": "Dry run", "auto": "AUTO"}
RISKS = ("low", "medium")
#: The longest AUTO may be on before it must be turned on again (a day): an expiry is
#: required, and one past this is refused.
MAX_AUTO_SECONDS = 24 * 3600
#: When AUTO turns itself off (C2011): one more detection than this many answered within an hour
#: on one network, and this many classifications refused by the check within an hour.
ACTIONS_AN_HOUR = 5
REFUSED_AN_HOUR = 3
HOUR = 3600
#: A network's stage (C2009): the setting, its values, and the one AUTO may be turned on in
#: until the AUTO production-readiness gate (PHASE8_PLAN 17.7) is complete.
STAGE_KEY = "network_stage"
STAGES = ("lab", "pilot", "production")
AUTO_STAGE = "lab"
GATE_WORDS = ("AUTO is turned on only on a network marked lab until Mercury is cleared "
              "for production use")
#: The actions that act on a detection's source (C2147): AUTO runs one only on a source the
#: flows themselves name.
SOURCE_ACTIONS = ("drop_source", "rate_limit_source")
#: What AUTO says when a source was not seen in the flows (C2147).
INFERRED_WORDS = "the source was inferred from the topology: a person confirms it"
NOT_NAMED_WORDS = ("the flows name no single source, and a source they do not name is "
                   "inferred: a person confirms it")
#: The comparison AUTO makes, said beside its refusal.
FLOWS_RULE = "AUTO applies only a source the flows themselves name"


class ModeRefused(ValueError):
    """A mode change refused, in words."""


def _stage_lock():
    from modules import config
    from modules.filestore import PathLock

    return PathLock(lambda: os.path.join(config.DATA_DIR, "network_stage"))


def stage(network: str) -> dict:
    """*network*'s stage: ``{"stage", "words", "state", "error"}``. ``state``: ``ok`` (marked
    lab, pilot or production), ``not_marked`` (none set: the network's own, never Default's),
    or ``unreadable`` (its settings could not be read, or hold a value that is not a stage).
    Only ``stage == "lab"`` lets AUTO run; an unreadable stage is never read as lab."""
    from modules import list_settings as L

    if not network:
        return {"stage": "", "state": "unreadable", "error": "no network was named",
                "words": "no network was named, so no stage could be read"}
    try:
        got, _origin = L.resolve(network, STAGE_KEY)
    except L.ListSettingsUnreadable as exc:
        return {"stage": "", "state": "unreadable", "error": str(exc),
                "words": f"{network}'s stage cannot be read ({exc})"}
    got = "" if got is None else got
    if got == "":
        return {"stage": "", "state": "not_marked", "error": "",
                "words": f"{network} is not marked"}
    if got not in STAGES:
        return {"stage": "", "state": "unreadable",
                "error": f"{STAGE_KEY} holds {got!r}, which is not {', '.join(STAGES)}",
                "words": (f"{network}'s stage cannot be read ({STAGE_KEY} holds {got!r}, "
                          f"which is not {', '.join(STAGES)})")}
    return {"stage": got, "state": "ok", "error": "", "words": f"{network} is marked {got}"}


def _stage_refusal(network: str) -> str:
    """Why AUTO may not be turned on (or run) on *network* now, naming the comparison and
    both operands, or "" when it is marked lab."""
    got = stage(network)
    if got["stage"] == AUTO_STAGE:
        return ""
    tail = ", and a stage that cannot be read is never read as lab" \
        if got["state"] == "unreadable" else ""
    return f"{GATE_WORDS}; {got['words']}{tail}"


def stopped_words() -> str:
    """Why nothing unattended runs on any network now, or "": the installation's one stop
    switch, Stop self-healing everywhere (C2016; `heal.policy.stopped`, the one reader)."""
    from modules.heal import policy

    kill = policy.stopped()
    return kill["words"] if kill["stopped"] else ""


def auto_refusal(network: str) -> str:
    """C2009's guard, for every AUTO in Mercury (SDN responses' here; heal to intent's,
    `modules/heal/policy.py`): why AUTO may not be turned on, or run, on *network* now, naming
    the gate and the network's stage, or "" when it is marked lab."""
    return _stage_refusal(network)


def _stage_words(value: str) -> str:
    return value if value else "not marked"


def set_stage(network: str, value: str, *, actor: str, actor_verified: str = "",
              reason: str = "", loaded: str = None) -> dict:
    """Mark *network* as *value* (one of `STAGES`), as *actor*, a verified person, with
    *reason*; recorded in the network's settings record with the stage before and after and
    the reason. *loaded*: the stage as the card that sent it drew it (``""`` for not marked);
    with it, a save is refused when the stored stage moved since (CONCURRENCY_AUDIT R17's
    rule), naming both. Raises `ModeRefused` naming why; ``{"ok", "network", "before",
    "after", "unchanged", "recorded"}``."""
    from modules import list_settings as L

    if not network:
        raise ModeRefused("a stage is set for one network, and none was named")
    if not actor or actor_verified in ("", "none"):
        raise ModeRefused("a network's stage is set by a verified person")
    value = (value or "").strip()
    if value not in STAGES:
        raise ModeRefused(f"a network's stage is {', '.join(STAGES)}, not {value!r}")
    reason = (reason or "").strip()
    if not reason:
        raise ModeRefused("a network's stage is set with a recorded reason, and none was given")
    with _stage_lock():
        try:
            held, _origin = L.resolve(network, STAGE_KEY)
        except L.ListSettingsUnreadable as exc:
            raise ModeRefused(f"{network}'s stage cannot be read ({exc}): nothing was "
                              "saved") from None
        # A value that is not a stage (a hand edit) is recorded as it was, and replaced.
        before = "" if held is None else held
        if loaded is not None and loaded != before:
            raise ModeRefused(f"{network}'s stage moved since the card drew it (drawn: "
                              f"{_stage_words(loaded)}; now: {_stage_words(before)}): nothing "
                              "was saved; look at it again")
        if before == value:
            return {"ok": True, "network": network, "before": before, "after": value,
                    "unchanged": True, "recorded": False}
        got = L.write(network, {STAGE_KEY: value}, actor=actor)
        if not got.get("ok"):
            raise ModeRefused(f"not saved: {got.get('error') or 'the setting was not written'}")
    entry = L._record(network, {"kind": "network_stage", "group": STAGE_KEY,
                                "written": [STAGE_KEY], "before": before, "after": value,
                                "reason": reason, "actor": actor,
                                "actor_verified": actor_verified})
    log.info("sdn: %s marked %s %s (was %s)", actor, network, value, _stage_words(before))
    return {"ok": True, "network": network, "before": before, "after": value,
            "unchanged": False, "recorded": entry.get("recorded", False)}


def _path(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), FILE_NAME)


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _rows(network: str) -> dict:
    path = _path(network)
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        with open(path, encoding="utf-8") as fh:
            return {"state": "ok", "error": "",
                    "rows": [json.loads(line) for line in fh if line.strip()]}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{FILE_NAME}: {exc}"}


def current(network: str, now: float = None) -> dict:
    """The mode on *network* now: ``{"mode", "allowed_risk", "reason", "by", "since", "until",
    "words", "state", "error", "expired", "tripped"}``. AUTO past its expiry is HITL, ``expired``
    naming the setting that lapsed (recorded once by `record_expiry`); ``tripped`` is the row of
    AUTO turning itself off (C2011), until a person turns it on again."""
    now = time.time() if now is None else now
    got = _rows(network)
    hitl = {"mode": "hitl", "allowed_risk": "", "reason": "", "by": "", "since": "",
            "until": "", "state": got["state"], "error": got["error"], "expired": None,
            "tripped": None, "words": PERSON_WORDS, "badge": BADGE["hitl"]}
    if got["state"] == "unreadable":
        hitl["words"] = (f"{PERSON_WORDS}: the mode's record cannot be read ({got['error']}), "
                         "so no response runs unattended")
        return hitl
    last = got["rows"][-1] if got["rows"] else None
    if last and last.get("kind") == "tripped":
        return dict(hitl, tripped=last, words=f"{PERSON_WORDS}: Mercury turned AUTO off at "
                                              f"{last.get('at')}, because {last.get('why')}")
    if last and last.get("kind") == "dry_run":
        return dict(hitl, mode="dry_run", badge=BADGE["dry_run"], by=last.get("by"),
                    since=last.get("at"), reason=last.get("reason"),
                    allowed_risk=last.get("allowed_risk"),
                    words=f"Dry run since {last.get('at')}, by {last.get('by')}: "
                          f"{last.get('reason')}. A person confirms each response, and Mercury "
                          f"records what AUTO would have done (risk {last.get('allowed_risk')} "
                          "and below)")
    if not last or last.get("kind") != "on":
        return hitl
    if now >= float(last.get("until_epoch") or 0):
        return dict(hitl, expired=last,
                    words=f"{PERSON_WORDS}: AUTO by {last.get('by')} expired "
                          f"{last.get('until')}")
    return {"mode": "auto", "allowed_risk": last.get("allowed_risk"), "reason": last.get("reason"),
            "by": last.get("by"), "since": last.get("at"), "until": last.get("until"),
            "state": "ok", "error": "", "expired": None, "tripped": None,
            "words": (f"AUTO until {last.get('until')}, by {last.get('by')}: "
                      f"{last.get('reason')} (risk {last.get('allowed_risk')} and below)"),
            "badge": BADGE["auto"]}


def _append(network: str, row: dict) -> dict:
    from modules.config import open_secure
    from modules.filestore import PathLock

    path = _path(network)
    filestore.make_dirs(os.path.dirname(path))
    with PathLock(path):
        got = _rows(network)
        if got["state"] == "unreadable":
            raise ModeRefused(f"the mode's record cannot be read ({got['error']}), so nothing "
                              "was changed")
        with open_secure(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    return row


def turn_on(network: str, *, actor: str, actor_verified: str, reason: str, until: float,
            allowed_risk: str = "low", now: float = None) -> dict:
    """AUTO on *network* until *until* (epoch), allowing *allowed_risk* and below, as
    *actor* with *reason*. Refuses no network, no verified person, no reason, an expiry not in
    the future or more than `MAX_AUTO_SECONDS` away, an unknown risk, and a network not marked
    lab (C2009: until the AUTO production-readiness gate, PHASE8_PLAN 17.7, is complete)."""
    now = time.time() if now is None else now
    if not network:
        raise ModeRefused("AUTO is turned on for one network, and none was named")
    if not actor or actor_verified in ("", "none"):
        raise ModeRefused("AUTO is turned on by a verified person")
    if not (reason or "").strip():
        raise ModeRefused("AUTO is turned on with a recorded reason, and none was given")
    if allowed_risk not in RISKS:
        raise ModeRefused(f"the allowed risk is {' or '.join(RISKS)}, not {allowed_risk!r}")
    if isinstance(until, bool) or not isinstance(until, (int, float)) or until <= now:
        raise ModeRefused(f"AUTO's expiry is in the future, not {until!r}")
    if until - now > MAX_AUTO_SECONDS:
        raise ModeRefused(f"AUTO may be on for at most {MAX_AUTO_SECONDS // 3600} hours; "
                          f"{_iso(until)} is {round((until - now) / 3600, 1)} hours away")
    refused = _stage_refusal(network)
    if refused:
        raise ModeRefused(refused)
    halted = stopped_words()
    if halted:
        raise ModeRefused(f"{halted}. AUTO is turned on once a person resumes it")
    from modules.sdn import declared
    approved = declared.approvals(network, now)
    if not approved["rows"]:
        raise ModeRefused("AUTO answers only the rules approved for it, and "
                          + (f"the approvals cannot be read ({approved['error']})"
                             if approved["state"] == "unreadable" else "none is approved now")
                          + ": approve a rule first")
    return _append(network, {"kind": "on", "network": network, "by": actor,
                             "actor_verified": actor_verified, "reason": reason.strip(),
                             "allowed_risk": allowed_risk, "at": _iso(now),
                             "until": _iso(until), "until_epoch": float(until)})


def start_dry_run(network: str, *, actor: str, actor_verified: str, reason: str,
                  allowed_risk: str = "low", now: float = None) -> dict:
    """A dry run on *network* as *actor* with *reason*, judged as AUTO allowing *allowed_risk*
    and below would be (C2012). Refused while AUTO is on: that is turned off first."""
    now = time.time() if now is None else now
    if not network:
        raise ModeRefused("a dry run is for one network, and none was named")
    if not actor or actor_verified in ("", "none"):
        raise ModeRefused("a dry run is started by a verified person")
    if not (reason or "").strip():
        raise ModeRefused("a dry run is started with a recorded reason, and none was given")
    if allowed_risk not in RISKS:
        raise ModeRefused(f"the allowed risk is {' or '.join(RISKS)}, not {allowed_risk!r}")
    if current(network, now)["mode"] != "hitl":
        raise ModeRefused(f"{BADGE[current(network, now)['mode']]} is on for {network}: turn it "
                          "off first")
    return _append(network, {"kind": "dry_run", "network": network, "by": actor,
                             "actor_verified": actor_verified, "reason": reason.strip()[:300],
                             "allowed_risk": allowed_risk, "at": _iso(now)})


def turn_off(network: str, *, actor: str, actor_verified: str = "", why: str = "",
             now: float = None) -> dict:
    """AUTO, or a dry run, off on *network*, at once."""
    now = time.time() if now is None else now
    if not actor:
        raise ModeRefused("AUTO is turned off by someone, and no actor was given")
    if current(network, now)["mode"] == "hitl":
        raise ModeRefused(f"AUTO is not on for {network}, nor a dry run")
    return _append(network, {"kind": "off", "network": network, "by": actor,
                             "actor_verified": actor_verified, "at": _iso(now),
                             "why": (why or "").strip()})


def record_expiry(network: str, now: float = None) -> dict:
    """Record, once, that AUTO's expiry passed and the mode is HITL again (the loop calls it
    each pass). ``{"recorded": bool}``."""
    now = time.time() if now is None else now
    mode = current(network, now)
    if not mode["expired"]:
        return {"recorded": False}
    last = mode["expired"]
    _append(network, {"kind": "expired", "network": network, "by": "Mercury",
                      "actor_verified": "system", "at": _iso(now),
                      "why": f"AUTO by {last.get('by')} ({last.get('reason')}) reached its "
                             f"expiry {last.get('until')}; {PERSON_WORDS[0].lower()}"
                             f"{PERSON_WORDS[1:]} again"})
    return {"recorded": True}


def _epoch(iso: str) -> float:
    import calendar

    try:
        return float(calendar.timegm(time.strptime(str(iso or ""), "%Y-%m-%dT%H:%M:%SZ")))
    except ValueError:
        return 0.0


def _times(n: int) -> str:
    return "once" if n == 1 else f"{n} times"


def trip(network: str, why: str, now: float = None) -> dict:
    """AUTO turned off by Mercury itself, because *why* (C2011), at once and once: nothing is
    recorded when AUTO is not on. ``{"tripped": bool, "words"}``."""
    now = time.time() if now is None else now
    if current(network, now)["mode"] != "auto":
        return {"tripped": False, "words": ""}
    row = _append(network, {"kind": "tripped", "network": network, "by": "Mercury",
                            "actor_verified": "system", "at": _iso(now), "why": why})
    return {"tripped": True, "words": f"Mercury turned AUTO off: {row['why']}"}


def breaker(network: str, detection: dict, now: float = None) -> dict:
    """Asked before AUTO answers *detection* (C2011): ``{"trip", "person"}``, *trip* why AUTO is
    turned off now and the detection left to a person, *person* why only this one is (the record
    of what AUTO did cannot be read, so it cannot be counted: never read as none), both ``""``
    when AUTO may go on. What AUTO did is the operations' own record (`flow_intent.operations`),
    since the hour or this turning on began."""
    from modules.sdn import flow_intent

    now = time.time() if now is None else now
    mode = current(network, now)
    got = flow_intent.operations(network)
    if got["state"] == "unreadable":
        return {"trip": "", "person": ("what AUTO already did cannot be read "
                                       f"({got['error']}), so it cannot be counted")}
    mine = [r for r in got["rows"] if r.get("mode") == "auto"
            and (r.get("response") or {}).get("kind") == "response"]
    recent = [r for r in mine if _epoch(r.get("at")) > now - HOUR]
    if len(recent) >= ACTIONS_AN_HOUR:
        return {"person": "", "trip": (
            f"it answered {len(recent)} detections within an hour, and {ACTIONS_AN_HOUR} is the "
            "most it may before a person looks")}
    source = (detection or {}).get("source") or ""
    again = [r for r in mine if source
             and ((r.get("response") or {}).get("detection") or {}).get("source") == source
             and (r.get("autonomous") or {}).get("since") == mode["since"]]
    if again:
        return {"person": "", "trip": (
            f"{source} fired again after AUTO answered it {_times(len(again))} (operation "
            f"{again[-1].get('id')}), so that answer did not hold")}
    return {"trip": "", "person": ""}


def refusals(network: str, now: float = None) -> str:
    """Why AUTO is turned off for the AI classifications the check refused (C2011), or "": as
    many as `REFUSED_AN_HOUR` in the responses' own record, within the hour and since AUTO was
    turned on."""
    from modules.sdn import loop

    now = time.time() if now is None else now
    since = max(now - HOUR, _epoch(current(network, now)["since"]))
    refused = [r for r in loop.responses_record(network)["rows"]
               if r.get("kind") == "proposed" and r.get("refused_call")
               and _epoch(r.get("at")) >= since]
    if len(refused) < REFUSED_AN_HOUR:
        return ""
    return (f"the check refused {len(refused)} AI classifications within an hour, and "
            f"{REFUSED_AN_HOUR} is the most before a person looks")


def declared_source(network: str, detection: dict) -> str:
    """Words saying NetBox declares *detection*'s source on its port, or "" (the Lab 9 Part B
    request D, 2026-11-20: a fabric whose flows match MAC addresses names no source, so a
    flood's source is the host the controller's topology lists on the port, C2002). Declared
    means all of: the topology named exactly one host on the port (``source_from`` state
    ``named``); *network*'s committed NSOT export records exactly one end host interface cabled
    to that switch's port (by its datapath id and OpenFlow port number, `known.rows_of`); that
    interface holds the source's address; NetBox and the topology both know the host's MAC, and
    it is the same; and the topology lists no other MAC on the port (``other_macs``: a device
    with no address, or a second MAC claiming the address, behind the same port). Two records
    made apart agree, so the source is not inferred. Anything else, or an export that cannot be
    read, is "" and fails closed."""
    from modules.sdn import known
    from modules.sdn.drivers.base import SpecError, parse_dpid

    d = detection or {}
    found = d.get("source_from") or {}
    source = str(d.get("source") or "")
    if not source or found.get("state") != "named" or found.get("other_macs"):
        return ""
    try:
        dpid = parse_dpid(d.get("dpid") if d.get("dpid") is not None else d.get("dpid_hex"))
        port = int(found.get("port", d.get("port")))
    except (SpecError, TypeError, ValueError):
        return ""
    view = known.read(network)
    if view.get("state") != "read":
        return ""
    rows = [r for r in view.get("rows") or [] if r.get("kind") == "end host"
            and r.get("dpid") == dpid and r.get("port_no") == port]
    if len(rows) != 1 or source not in (rows[0].get("ipv4") or []) + (rows[0].get("ipv6") or []):
        return ""
    r = rows[0]
    macs = {str(h.get("mac") or "").lower() for h in found.get("hosts") or []
            if h.get("address") == source and h.get("mac")}
    if not r.get("mac") or macs != {r["mac"]}:
        return ""
    return (f"NetBox declares it: {r['name']}'s {r['interface']} ({source}, {r['mac']}) is "
            f"cabled to {r['switch']} {r['switch_interface']} (port {port}), where the controller "
            "lists that host alone")


def source_refusal(detection: dict, action: str, declared: str = "") -> str:
    """Why *action* on *detection* may not run unattended because its source was not seen in
    the flows (C2147), naming what AUTO requires and what this detection has; "" when the
    action acts on no source (`SOURCE_ACTIONS`) or the flows name its source. Flow-named means
    the detection names a source and carries no ``source_from`` (`detect` sets one only where
    the flows name none and the topology was asked): anything else fails closed, but for a
    source NetBox *declared* on its port (`declared_source`'s words), which is not inferred."""
    if action not in SOURCE_ACTIONS:
        return ""
    d = detection or {}
    found = d.get("source_from") or {}
    source = d.get("source")
    if source and not found:
        return ""
    if source and declared:
        return ""
    port = found.get("port", d.get("port"))
    entering = f"the flows entering port {port}" if port is not None else "the flows"
    if source:
        how = found.get("words") or "from the controller's topology"
        return (f"{INFERRED_WORDS} ({FLOWS_RULE}; {entering} name none, and {source} came "
                f"{how})")
    named = [s for s in d.get("sources") or [] if s]
    why = (found.get("words") or (f"{entering} name {len(named)} sources ({', '.join(named)})"
                                  if len(named) > 1 else f"{entering} name none"))
    return f"{NOT_NAMED_WORDS} ({FLOWS_RULE}; {why})"


def decide(network: str, risk: str, now: float = None, *, detection: dict = None,
           action: str = "") -> dict:
    """Whether a response of *risk* may run unattended on *network* now: ``{"auto": bool,
    "words", "autonomous"}``, *autonomous* the record an autonomous action carries (the
    setting, who turned it on, its reason and expiry). AUTO recorded on runs nothing
    unattended while the network is not marked lab (C2009): marked otherwise since it was
    turned on, or a stage that cannot be read, answers HITL naming the stage and the gate.
    *action* on *detection* whose source the flows do not name (`source_refusal`, C2147) is a
    person's, whatever the action's risk, unless NetBox declares that source on its port
    (`declared_source`); the decision's words then say so. A source never targeted on the
    network (C2010, `declared.never_of`) is a person's too, as is a rule no one has approved for
    AUTO, or a risk above its approval's (C2013, `declared.approvals`)."""
    mode = current(network, now)
    if mode["mode"] != "auto":
        return {"auto": False, "words": mode["words"], "autonomous": None}
    refused = _stage_refusal(network)
    if refused:
        return {"auto": False, "autonomous": None,
                "words": f"{PERSON_WORDS}: AUTO is on and suspended, since {refused}"}
    halted = stopped_words()
    if halted:
        return {"auto": False, "autonomous": None,
                "words": f"{PERSON_WORDS}: AUTO is on and suspended, since {halted}"}
    from modules.sdn import closed_loop
    # An action outside the catalogue sends nothing (a link failure's verify of its reroute), so
    # there is nothing to approve.
    return _judged(network, risk, mode, detection, action, now,
                   approval=action in closed_loop.CATALOGUE)


def would(network: str, risk: str, now: float = None, *, detection: dict = None,
          action: str = "") -> dict:
    """What AUTO would do with this response, while *network* runs a dry run (C2012): `decide`'s
    ``auto`` and ``words``, judged on its source, its host and its risk; None outside one. The
    network's stage, the stop switch and the rules' approvals are not asked: they say whether
    AUTO may run here at all, and a dry run is how a rule earns its approval."""
    mode = current(network, now)
    if mode["mode"] != "dry_run":
        return None
    return _judged(network, risk, mode, detection, action, now, approval=False)


#: The effects (`flow_intent.effect`) of an unauthorised flow AUTO may remove by itself (C2021;
#: the operator's Lab 8 decision: only a divert); every other is a person's.
REMOVES_BY_ITSELF = ("diverts",)
#: How each other effect is said; a class without words here is said as it is.
EFFECT_SAID = {"lifts": "it undoes one of Mercury's own flows",
               "shadows": "it overrides one of Mercury's own flows",
               "drops": "it drops the traffic it matches",
               "mirrors": "it delivers the traffic and copies it to another port",
               "copies_to_controller": "it copies its traffic to the controller",
               "forwards": "it forwards as the controller would",
               "unknown": "not known"}


def _judged(network: str, risk: str, mode: dict, detection: dict, action: str, now: float,
            *, approval: bool) -> dict:
    """`decide`'s answer once AUTO may run on *network* as *mode* allows it: whether this
    response, by its source, its host, its risk and (*approval*) its rule's approval, runs
    unattended."""
    declared = (declared_source(network, detection)
                if action in SOURCE_ACTIONS and (detection or {}).get("source_from") else "")
    inferred = source_refusal(detection, action, declared)
    if inferred:
        return {"auto": False, "autonomous": None, "words": f"{THIS_ONE_WORDS}: {inferred}"}
    if action in SOURCE_ACTIONS:
        from modules.sdn import declared as hosts
        never = hosts.never_of(network, (detection or {}).get("source"), now)
        if never["never"]:
            return {"auto": False, "autonomous": None,
                    "words": f"{THIS_ONE_WORDS}: {never['words']}"}
    if (detection or {}).get("rule") == "scan" and (detection or {}).get("basis") == "hosts":
        return {"auto": False, "autonomous": None,
                "words": f"{THIS_ONE_WORDS}: it tried one port on many hosts, which a monitoring "
                         "server does too"}
    allowed = RISKS[: RISKS.index(mode["allowed_risk"]) + 1] if mode["allowed_risk"] in RISKS \
        else ()
    if risk not in allowed:
        return {"auto": False, "autonomous": None,
                "words": f"{THIS_ONE_WORDS}: its risk is {risk}, and AUTO allows "
                         f"{mode['allowed_risk']} and below"}
    if approval:
        from modules.sdn import declared as hosts
        rule = (detection or {}).get("rule")
        no = hosts.not_approved(network, rule, risk, now) or agreement_refusal(network, rule)
        if no:
            return {"auto": False, "autonomous": None, "words": f"{THIS_ONE_WORDS}: {no}"}
    if action == "remove_flow":
        effect = ((detection or {}).get("effect") or {}).get("class") or "unknown"
        if effect not in REMOVES_BY_ITSELF:
            return {"auto": False, "autonomous": None,
                    "words": f"{THIS_ONE_WORDS}: AUTO removes only an unauthorised flow that "
                             f"diverts traffic, and this one's effect is: "
                             f"{EFFECT_SAID.get(effect, effect)}"}
    # The basis AUTO acted on for its source, kept with the action (C4154: the operation's
    # record and History said only who turned AUTO on, so a source NetBox declared (C4133)
    # could not be told from one the flows named).
    basis = (declared if declared else
             "the flows name it" if action in SOURCE_ACTIONS and (detection or {}).get("source")
             else "")
    return {"auto": True, "words": mode["words"] + (f"; its source: {declared}" if declared else ""),
            "autonomous": {"setting": "sdn AUTO", "by": mode["by"], "reason": mode["reason"],
                           "since": mode["since"], "until": mode["until"],
                           "allowed_risk": mode["allowed_risk"],
                           **({"source": basis} if basis else {})}}


def agreement(network: str) -> dict:
    """What people did with each response a dry run judged AUTO would have answered (C2012):
    ``{"state", "error", "rules": {rule: {"would", "same", "other", "dismissed", "waiting"}}}``.
    *same* a person sent the action AUTO would have, *other* another one, *dismissed* sent
    nothing; one the loop itself closed counts as none of them, and *waiting* is still open."""
    from modules.sdn import loop

    got = loop.responses_record(network)
    open_rows, rules = {}, {}
    for r in got["rows"]:
        kind, rid = r.get("kind"), r.get("id")
        said = r.get("dry_run") or {}
        if kind == "proposed" and said.get("auto"):
            rule = rules.setdefault((r.get("detection") or {}).get("rule") or "", dict.fromkeys(
                ("would", "same", "other", "dismissed", "waiting"), 0))
            rule["would"] += 1
            rule["waiting"] += 1
            open_rows[rid] = (rule, said.get("action"))
        elif kind in loop.CLOSED and rid in open_rows:
            rule, action = open_rows.pop(rid)
            rule["waiting"] -= 1
            if kind == "confirmed":
                rule["same" if r.get("action") == action else "other"] += 1
            elif kind == "dismissed":
                rule["dismissed"] += 1
            else:
                rule["would"] -= 1
    return {"state": got["state"], "error": got["error"], "rules": rules}


#: C2014: AUTO answers a rule only once its dry run agreed with the people who answered it at
#: PHASE8_PLAN 15.12's done bar (95%, a version's adoption bar), over at least 20 answered
#: responses, the fewest at which one disagreement still leaves the bar met (19 of 20). Held in
#: code, not a setting: the bar is the operator's, and a lower one per network would be AUTO
#: earned on less than every AI feature's bar.
AGREEMENT_PERCENT = 95
AGREEMENT_CASES = 20


def agreement_refusal(network: str, rule: str, seen: dict = None) -> str:
    """Why *rule*'s dry run on *network* has not yet earned AUTO (C2014), naming both figures
    and both bounds, or "". *seen*: `agreement`'s answer, when the caller holds it. Agreeing
    is a person sending the action the dry run said AUTO would; another action, or none, is
    not; responses no one has answered yet, or the loop closed, are not counted."""
    seen = agreement(network) if seen is None else seen
    if seen["state"] == "unreadable":
        return f"what people did with its dry run cannot be read ({seen['error']})"
    n = seen["rules"].get(rule) or {}
    same = n.get("same", 0)
    answered = same + n.get("other", 0) + n.get("dismissed", 0)
    if answered < AGREEMENT_CASES:
        return (f"its dry run has {answered} response(s) a person answered, and AUTO needs at "
                f"least {AGREEMENT_CASES}, of which {AGREEMENT_PERCENT}% agree")
    if same * 100 < AGREEMENT_PERCENT * answered:
        return (f"people sent what its dry run would have in {same} of {answered} "
                f"({same * 100 // answered}%), and AUTO needs {AGREEMENT_PERCENT}%")
    return ""


#: How far back a rule's record goes: the longest an approval may hold (`declared.MAX_DAYS`), so
#: each approval is made on at least what the one before it did.
RECORD_DAYS = 90
#: The most dismissal reasons said, the commonest first; the rest are counted.
REASONS_SAID = 3


def rule_records(network: str, now: float = None) -> dict:
    """Each rule's last `RECORD_DAYS` days, for the person approving it for AUTO (C2015):
    ``{"state", "error", "rules": {rule: {"proposed", "confirmed", "dismissed", "reasons":
    [[why, count]], "refused", "answered", "failed"}}}``. *proposed* the responses put to a
    person, *confirmed* and *dismissed* what people did with them and *reasons* why dismissed;
    *refused* those whose AI answer the check refused; *answered* the responses AUTO sent;
    *failed* the responses sent, by anyone, that did not verify (rolled back or not). Two
    records read, the responses' and the flow operations'; one unreadable makes the whole
    answer so, never a smaller count."""
    from modules.sdn import flow_intent, loop

    since = (time.time() if now is None else now) - RECORD_DAYS * 86400
    responses, sent = loop.responses_record(network), flow_intent.operations(network)
    bad = next((g for g in (responses, sent) if g["state"] == "unreadable"), None)
    if bad:
        return {"state": "unreadable", "error": bad["error"], "rules": {}}
    rules, of, reasons = {}, {}, {}

    def rule_of(detection):
        return rules.setdefault((detection or {}).get("rule") or "", dict.fromkeys(
            ("proposed", "confirmed", "dismissed", "refused", "answered", "failed"), 0))

    for r in responses["rows"]:
        if _epoch(r.get("at")) < since:
            continue
        kind, rid = r.get("kind"), r.get("id")
        if kind == "proposed":
            mine = of[rid] = rule_of(r.get("detection"))
            mine["proposed"] += 1
            mine["refused"] += bool(r.get("refused_call"))
        elif kind in ("confirmed", "dismissed") and rid in of:
            of[rid][kind] += 1
            if kind == "dismissed":
                said = reasons.setdefault(id(of[rid]), {})
                why = r.get("why") or "no reason recorded"
                said[why] = said.get(why, 0) + 1
    for r in sent["rows"]:
        answer = r.get("response") or {}
        if _epoch(r.get("at")) < since or answer.get("kind") != "response":
            continue
        mine = rule_of(answer.get("detection"))
        mine["answered"] += r.get("mode") == "auto"
        mine["failed"] += r.get("outcome") != "verified"
    for mine in rules.values():
        mine["reasons"] = sorted(([w, n] for w, n in reasons.get(id(mine), {}).items()),
                                 key=lambda x: (-x[1], x[0]))
    return {"state": "ok", "error": "", "rules": rules}


def record_words(record: dict) -> str:
    """One rule's record (`rule_records`) in a sentence, as its row draws it and its approval
    keeps it."""
    if not record:
        return f"nothing in the last {RECORD_DAYS} days"
    parts = [f"{record['proposed']} put to a person ({record['confirmed']} confirmed, "
             f"{record['dismissed']} dismissed)",
             f"{record['answered']} answered by AUTO", f"{record['failed']} not verified",
             f"{record['refused']} AI answers refused by the check"]
    said = record["reasons"]
    if said:
        more = sum(n for _w, n in said[REASONS_SAID:])
        parts.append("dismissed as: " + "; ".join(
            f"{w[:80]} ({n})" for w, n in said[:REASONS_SAID]) + (f"; and {more} more" if more else ""))
    return f"the last {RECORD_DAYS} days: " + ", ".join(parts)


def history(network: str) -> dict:
    """The mode's changes, oldest first: ``{"state", "rows", "error"}``."""
    return _rows(network)
