"""What SDN AUTO did by itself, told to its network's team (C1999; PHASE8_PLAN 17.7, item 6).

An answer nobody pressed is one somebody must hear of. Two things are told, each once:

- **AUTO answered a detection**: what was seen, the action sent and how it ended, under the
  Who is told choice a heal nobody pressed has ("every automatic heal");
- **AUTO turned itself off** (C2011): why, under "halted or held".

Both are read from the records the SDN pages draw (`flow_intent.operations`,
`modes.history`), and only the last day of them, so a team named today is not told of last
month. Sent by `escalation.told`, beside an unanswered incident's notice, after the SDN
reader's read. Nothing here turns AUTO on or off or touches a controller.
"""

import re

ANSWERED, TURNED_OFF = "sdn_auto", "sdn_auto_off"
FILES = {ANSWERED: "sdn_auto_told.json", TURNED_OFF: "sdn_auto_off_told.json"}
#: The Who is told choice each is sent under (`heal_notify.CHOICES`).
TOLD_AS = {ANSWERED: "healed", TURNED_OFF: "halted"}
#: How far back a thing done by itself is still news.
DAY = 24 * 3600
ENDED = {"verified": "sent to the switch and read back on it",
         "unverified": "sent to the switch, and not read back on it",
         "rolled_back": "sent, not verified, and taken back off the switch",
         "rollback_failed": "sent, not verified, and could not be taken back: look at it now"}


def answers(network: str, now: float) -> dict:
    """``{operation id: its record}`` for each detection AUTO answered within the day. A record
    that cannot be read raises: never read as nothing done."""
    from modules.attention import _ts
    from modules.sdn import flow_intent

    got = flow_intent.operations(network)
    if got["state"] == "unreadable":
        raise RuntimeError(f"what AUTO did cannot be read ({got['error']})")
    return {str(r["id"]): r for r in got["rows"]
            if r.get("mode") == "auto" and (r.get("response") or {}).get("kind") == "response"
            and r.get("id") and (_ts(r.get("at")) or 0) > now - DAY}


def stops(network: str, now: float) -> dict:
    """``{when: the mode's record}`` for each time AUTO turned itself off within the day."""
    from modules.attention import _ts
    from modules.sdn import modes

    got = modes.history(network)
    if got["state"] == "unreadable":
        raise RuntimeError(f"AUTO's own record cannot be read ({got['error']})")
    return {str(r.get("at")): r for r in got["rows"]
            if r.get("kind") == "tripped" and (_ts(r.get("at")) or 0) > now - DAY}


def answered_event(network: str, r: dict) -> dict:
    """The notice of AUTO's answer *r* (`notify.message.FIELDS` only): the rule, its source and
    the action, never a flow, a datapath or a controller's address."""
    from modules.sdn import closed_loop
    from modules.sdn.escalation import _quoted, seen_words

    said = r.get("response") or {}
    action = said.get("action") or ""
    label = (closed_loop.CATALOGUE.get(action) or {}).get("label") or action.replace("_", " ")
    seen = seen_words(said.get("detection") or {})
    ended = ENDED.get(r.get("outcome"), f"ended {str(r.get('outcome') or 'with no outcome')}")
    return {"incident": re.sub(r"[^A-Za-z0-9._-]", "-", str(r["id"]))[:80], "event": ANSWERED,
            "network": network, "title": f"AUTO answered {seen} on {network}",
            "happened": f"{seen} on {network}. AUTO answered it: {label}",
            "outcome": f"{ended}; nobody pressed it", "detected": "the SDN rules",
            "detected_at": str(r.get("at") or ""),
            "todo": ("Nothing, if the answer is right. If it is wrong, remove its flow on SDN › "
                     "Flows, and turn AUTO off on SDN › Responses"),
            "link": f"/v2/sdn/flows?list={_quoted(network)}"}


def off_event(network: str, r: dict) -> dict:
    """The notice of AUTO turning itself off, in its own recorded words."""
    from modules.sdn.escalation import _quoted

    return {"incident": re.sub(r"[^A-Za-z0-9._-]", "-", f"auto-off-{r.get('at')}")[:80],
            "event": TURNED_OFF, "network": network,
            "title": f"SDN AUTO turned itself off on {network}",
            "happened": f"Mercury turned AUTO off on {network}, because {r.get('why')}",
            "outcome": "a person confirms each response until one turns AUTO on again",
            "detected": "AUTO's own limits", "detected_at": str(r.get("at") or ""),
            "todo": ("Look at what it answered and the incidents now waiting on SDN › Responses, "
                     "then turn AUTO on again there or leave it off"),
            "link": f"/v2/sdn/responses?list={_quoted(network)}#sdn-mode-h"}


def tell(network: str, now: float, *, deliver=None) -> list:
    """Tell *network*'s team of each, once. The keys told."""
    from modules.sdn import escalation

    return [k for kind, live, event in ((ANSWERED, answers, answered_event),
                                        (TURNED_OFF, stops, off_event))
            for k in escalation.told(network, FILES[kind], TOLD_AS[kind], live(network, now),
                                     lambda r, make=event: make(network, r), now,
                                     deliver=deliver)]
