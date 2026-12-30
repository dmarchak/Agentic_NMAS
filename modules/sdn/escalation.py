"""An SDN incident nobody has answered: when it is escalated, and who is told (C1999, C2128).

**When.** An incident awaiting a person for its network's `sdn_escalate_after_minutes` (15 by
default), counted on Mercury's clock from when its response was proposed. A threshold or a
wait that is not known is never read as not reached. Needs attention's row and the notice are
judged by the one rule here (`judged`).

**Who.** The team the network's Self-healing tab names under Who is told, when it is told about
a fix waiting for a person: an SDN response awaiting a person is one, so it is the same
choice and never a second setting. Each incident is told once, an attack's incidents together
(C2279), by the SDN reader after a read (`tell_soon`), in a thread of its own: a relay that
does not answer must not hold up the next read. `notify.delivery` sends it, keeps its log row
and raises a failure; `notify.once` keeps what was told. A network that names no team tells
nobody, the row says so, and a team named while the incident still waits is told then.

Nothing here answers an incident or touches a controller.
"""

import logging
import os
import re
import threading
import time

log = logging.getLogger(__name__)

#: The setting an unanswered SDN incident escalates after (C1999), and its default.
SETTING, DEFAULT = "sdn_escalate_after_minutes", 15
EVENT = "sdn_unanswered"
#: The Who is told choice it is sent under (`heal_notify.CHOICES`).
TOLD_AS = "proposal"
FILE = "sdn_escalations.json"


def threshold_said(network: str) -> str:
    """The escalation threshold as a person reads it (C2820's survey, item 15): *network*'s
    setting by the name its card gives it (`settings_scope.group_label`), never its key."""
    from modules import settings_scope

    return f"{network}'s escalation time (its setting \"{settings_scope.group_label(SETTING)}\")"


def threshold(network: str) -> tuple:
    """``(minutes, why)``: *network*'s `sdn_escalate_after_minutes`, or ``(None, why)`` when it
    cannot be read or is not a whole number from 1 to 1440 (said, never guessed)."""
    from modules import list_settings

    try:
        got = list_settings.value(network, SETTING, DEFAULT)
    except Exception as exc:                          # noqa: BLE001 (said by the caller)
        return None, f"{threshold_said(network)} could not be read ({type(exc).__name__})"
    if isinstance(got, bool) or not isinstance(got, int) or not 1 <= got <= 1440:
        return None, (f"{threshold_said(network)} is {got!r}, not a whole number of "
                      "minutes from 1 to 1440")
    return got, ""


def judged(r: dict, after, now: float) -> dict:
    """``{"up", "waited"}`` of the awaiting response *r* against *after* minutes: escalated past
    the threshold, or when the threshold or the wait (None) is not known."""
    from modules.attention import _ts

    since = _ts(r.get("at"))
    waited = int(max(0.0, now - since) // 60) if since is not None else None
    return {"up": after is None or waited is None or waited >= after, "waited": waited}


def due(r: dict, after):
    """When the awaiting response *r* reaches *after* minutes unanswered, as an epoch (C2129:
    the moment its row escalates, which nothing announces); None when either is not known."""
    from modules.attention import _ts

    since = _ts(r.get("at"))
    return since + 60 * after if since is not None and after is not None else None


def key_of(r: dict) -> str:
    """What is told once: the attack *r*'s incident is part of, else the incident."""
    return str((((r.get("incident") or {}).get("attack") or {}).get("key")) or r.get("id") or "")


def _path(network: str, name: str = FILE) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), name)


def told_words(network: str, r: dict, told: dict = None) -> str:
    """What the notice of the escalated incident *r* came to, for its row: who was told and
    when, that nothing reached them, or why nobody is."""
    from modules import heal_notify
    from modules.notify import once

    one = (once.read(_path(network)) if told is None else told).get(key_of(r))
    if one:
        who = one.get("team") or "its team"
        if one.get("sent"):
            return f"{who} was told at {one['at']}"
        return (f"{who} could not be told ({one.get('error') or 'no destination took it'}), so "
                "this row is the only notice")
    try:
        who = heal_notify.read(network)
    except Exception as exc:                          # noqa: BLE001 (said on the row)
        who = {"state": "unreadable", "error": f"{network}'s Who is told could not be read "
                                               f"({type(exc).__name__})"}
    if who["state"] != "ok":
        return f"nobody was told: {who['error']}, so this row is the only notice"
    if not (who["team"] and TOLD_AS in who["events"]):
        return (f"nobody was told: {network}'s Who is told, on its Self-healing tab, names no "
                "team for a fix waiting for a person, so this row is the only notice")
    return "its team is told after the next read of the controller"


def seen_words(d: dict) -> str:
    """The detection *d* in a notice: its rule's title, and its source when it has one."""
    return (str(d.get("title") or d.get("rule") or "SDN detection")
            + (f" from {d['source']}" if d.get("source") else ""))


def event(network: str, r: dict, waited) -> dict:
    """The notice of *r*, unanswered for *waited* minutes (`notify.message.FIELDS` only):
    addresses and counts, as its row says them, never a flow or a controller's address."""
    from modules.sdn import closed_loop

    d, attack = r.get("detection") or {}, (r.get("incident") or {}).get("attack") or {}
    if attack.get("target"):
        seen = (f"{seen_words(dict(d, source=''))} on {attack['target']}, from {len(attack.get('sources') or []) or 1} "
                "source(s)")
    else:
        seen = seen_words(d)
    label = (closed_loop.CATALOGUE.get(r.get("action") or "") or {}).get("label") or ""
    mins = "an unknown time" if waited is None else \
        f"{waited} minute{'' if waited == 1 else 's'}"
    return {"incident": re.sub(r"[^A-Za-z0-9._-]", "-", str(r.get("id") or "sdn"))[:80],
            "event": EVENT, "network": network, "title": f"{seen} on {network} is unanswered",
            "happened": f"{seen} on {network}",
            "outcome": (f"unanswered for {mins}; nothing is sent to a switch until a person "
                        "confirms"),
            "detected": "the SDN rules", "detected_at": str(d.get("at") or r.get("at") or ""),
            "todo": (f"Open it on SDN › Responses, then preview \"{label}\" and confirm it, or "
                     "dismiss it with a reason" if label else
                     "Open it on SDN › Responses, then answer it or dismiss it with a reason"),
            "link": (f"/v2/sdn/responses?list={_quoted(network)}&incident={r.get('id')}"
                     f"#sdn-i-{r.get('id')}")}


def _quoted(network: str) -> str:
    from urllib.parse import quote

    return quote(network, safe="")


def told(network: str, name: str, told_as: str, live: dict, make, now: float, *,
         deliver=None) -> list:
    """Tell the team *network*'s Who is told names for *told_as* of each of *live* (``{key:
    thing}``) the record *name* does not hold, as *make(thing)*'s event: the one sender of every
    SDN notice. The keys told. With no team named nothing is recorded, so one named later is
    told."""
    from modules import heal_notify
    from modules.notify import once, teams

    to = heal_notify.teams_for(network, told_as) if live else []
    if live and not to:
        return []
    if deliver is None:
        from modules.notify import delivery
        deliver = delivery.deliver_event
    team = ((teams.read().get("teams") or {}).get(to[0]) or {}).get("name", "") if to else ""

    def send(_key, thing):
        res = deliver(make(thing), to)
        return {"sent": res.get("sent", 0), "team": team, "error": res.get("error", "")}

    return once.tell(_path(network, name), live, send, now)


def tell(network: str, now: float = None, *, deliver=None) -> list:
    """Tell *network*'s team of each escalated incident not told yet, and of what AUTO did by
    itself (`auto_notice`). The keys told. Never raises: one kind that cannot be told stops
    neither the other nor the reader."""
    from modules.sdn import auto_notice

    now = time.time() if now is None else float(now)
    out = []
    for what, ask in (("its unanswered incidents", _unanswered),
                      ("what AUTO did", auto_notice.tell)):
        try:
            out += ask(network, now, deliver=deliver)
        except Exception as exc:                      # noqa: BLE001 (never fails the reader)
            log.error("sdn: %s's team could not be told of %s: %s: %s", network, what,
                      type(exc).__name__, exc)
    return out


def _unanswered(network: str, now: float, *, deliver=None) -> list:
    """Each escalated incident, an attack's together, told."""
    from modules.sdn import loop

    got = loop.awaiting(network)
    if got.get("state") == "unreadable":
        return []                                     # its own row says it (C2961)
    after, _why = threshold(network) if got.get("rows") else (None, "")
    live = {}
    for r in got.get("rows") or []:
        one = judged(r, after, now)
        if one["up"]:
            live.setdefault(key_of(r), (r, one["waited"]))
    return told(network, FILE, TOLD_AS, live, lambda thing: event(network, *thing), now,
                deliver=deliver)


_telling = threading.Lock()


def _tell_all() -> list:
    """Every network's, one pass at a time in this process; announced when one was told, so
    the row says who."""
    from modules.nsot import listref

    if not _telling.acquire(blocking=False):
        return []                                     # a pass is still sending: the next read asks
    try:
        told = [(n, k) for n in listref.names() for k in tell(n)]
    finally:
        _telling.release()
    if told:
        try:
            from modules import invalidation
            invalidation.announce(("sdn",), by="sdn-escalation")
        except Exception as exc:                      # noqa: BLE001 (the record stands)
            log.info("sdn: %d unanswered incident(s) told, not announced: %s", len(told), exc)
    return told


def tell_soon() -> None:
    """`_tell_all` in a thread of its own (the SDN reader's after-store step)."""
    threading.Thread(target=_tell_all, name="sdn-escalation", daemon=True).start()
