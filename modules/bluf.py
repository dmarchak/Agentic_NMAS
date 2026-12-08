"""The bottom line up front (the operator's R2, 2026-11-14; docs/MERCURY_CHARTER.md, "Two standing
rules"), keyed by PROBLEM (R4, "Incidents are problems, not signals"): every screen, card and
notification about an incident leads with three plain lines, drawn from THIS table and never
written by the AI:

1. **what** happened, in the engineer's words, titled by the problem ("edge1: telemetry streams 101
   and 102 lost"), never by the alert that raised it nor Mercury's codes (CONFIG_I, g4,
   cant_fix, "departs (-2)"); when it began is the ISO instant ``since``, which the page
   localises (never "UTC" words here);
2. the **impact** on the network or on Mercury ("Mercury can't see edge1's interfaces or CPU;
   traffic is unaffected");
3. how to **fix** it: the one next action (``approve``: the AI's or Mercury's proposal with
   Approve, Modify and Deny; ``button``: one operation's own control; ``start``: Start AI
   troubleshooting; ``hand_over``: Hand over to an engineer; ``none``: nothing is left to do).

The incident's **title** is the problem and its impact ("edge1: telemetry streams 101 and 102 lost:
Mercury can't see edge1's interfaces or CPU; traffic is unaffected"); the signals it was classified
from are listed under it as **evidence** (`problem.evidence`).

**One table, keyed by problem condition** (`TABLE`, the conditions of `modules/problem.py`),
each entry's words using only the problem's own fields (`problem.FIELDS`, as ``{device}``,
``{object}`` and the rest; tests/test_bluf.py parses this module for any other). Every signal
kind Mercury raises has its condition (`problem.CONDITION_OF`, over `problem.declared_signals`),
and every condition its what, impact and fix (`missing`; a planted kind is found).

**Severity follows impact** (`severity`): ``critical`` only for a network outage a reach or
datapath check MEASURED (an `OUTAGE_CAPABLE` condition with ``outage_measured`` in the model;
no entry claims an outage it did not measure); ``warning`` for a network degraded or Mercury unable to see or act (``degraded``,
``mercury``); ``info`` for nothing affected (``none``). The AI never sets it.

**A guard or hold working as designed is one plain line, never a failure** (`hold_line`, from
`HOLD_LINES`, one per guard of `heal.policy.GUARDS`), e.g. guard 4: "Self-healing won't write
to edge1 until its saved config matches intent (2 lines differ). This doesn't block the fix
below."

Reads nothing but what it is handed: no store, no device, no model.
"""

import string

from modules import problem as P

#: The next action's kinds, as the section's ``bluf.fix.kind`` says them.
FIX_KINDS = ("approve", "button", "hand_over", "start", "none")
#: The effect an entry's impact has, and the severity each gives (`severity`).
EFFECTS = {"outage": "critical", "degraded": "warning", "mercury": "warning", "none": "info"}


def _e(what: str, impact: str, fix: str, effect: str) -> dict:
    return {"what": what, "impact": impact, "fix": fix, "effect": effect}


#: THE table, by problem condition (`problem.CONDITIONS`): what (a template of the problem's
#: fields), impact, the next action's kind, and its effect. Plain words only.
TABLE = {
    "telemetry_lost": _e("{device}: {object} lost",
                         "Mercury can't see {device}'s interfaces or CPU; traffic is unaffected",
                         "approve", "mercury"),
    "neighbour_down": _e("{device}: {object} down",
                         "Routes through that neighbour are withdrawn: traffic between them stops "
                         "unless another path carries it", "approve", "degraded"),
    "neighbour_dropped": _e("{device}: {object} went down",
                            "Routes through that neighbour were withdrawn while it was down; "
                            "traffic reroutes where another path exists", "approve", "degraded"),
    "router_id_duplicate": _e("{device}: {object} is used by another router",
                              "OSPF may choose wrong routes or drop neighbours between the two "
                              "routers sharing the ID", "approve", "degraded"),
    "changed_outside_mercury": _e("{device}: {object} was changed outside Mercury",
                                  "{device} no longer matches its intent; traffic is affected "
                                  "only where the change touches it", "approve", "none"),
    "departs_from_golden": _e("{device}: {object} no longer matches its approved copy",
                              "{device} no longer matches its intent; traffic is affected only "
                              "where the difference touches it", "approve", "none"),
    "alert_unclassified": _e("{device}: {object} Mercury has not classified yet",
                             "Mercury cannot say yet what it affects; the AI names the problem",
                             "start", "degraded"),
    "line_missing": _e("{device}: {object} is missing",
                       "What that line sets up is off on {device} until it is put back",
                       "button", "degraded"),
    "line_changed": _e("{device}: {object} differs from its intent",
                       "{device} runs that line's new value, not the one intended", "button",
                       "degraded"),
    "line_added": _e("{device}: {object} was added",
                     "{device} runs a line nobody approved; traffic is affected only where it "
                     "touches it", "button", "degraded"),
    "interface_shut": _e("{device}: {object} is shut down, and its intent says up",
                         "Traffic over that interface stops; it reroutes only where another path "
                         "exists", "button", "degraded"),
    "security_broke_neighbour": _e("{device}: {object} on one side broke a neighbour",
                                   "The neighbour is down until the change is put back",
                                   "button", "degraded"),
    "needs_process_reset": _e("{device}: {object} takes effect only once its process resets",
                              "{device} runs the old behaviour until the process is reset",
                              "approve", "degraded"),
    "qos_changed": _e("{device}: {object} differs from its intent",
                      "Traffic on {device} is prioritised differently from what was intended",
                      "approve", "degraded"),
    "secret_changed": _e("{device}: {object} was changed",
                         "Whoever signs in with it may be refused or let in differently",
                         "approve", "degraded"),
    "acl_changed": _e("{device}: {object} was added or changed",
                      "Traffic the ACL matches is filtered differently from what was intended",
                      "approve", "degraded"),
    "security_changed": _e("{device}: {object} was changed outside intent",
                           "{device}'s protection differs from what was intended", "approve",
                           "degraded"),
    "link_down": _e("{device}: {object} is down while it is meant to be up",
                    "Traffic over that link stops; it reroutes only where another path exists",
                    "hand_over", "degraded"),
    "cause_unknown": _e("{device}: {object} is wrong, and its configuration matches intent",
                        "The cause is outside the configuration, so Mercury cannot say yet what "
                        "it affects", "approve", "degraded"),
    "account_changed": _e("{device}: {object} was changed",
                          "People or Mercury may be refused when they sign in to {device}",
                          "hand_over", "mercury"),
    "management_path_changed": _e("{device}: {object} was changed",
                                  "Mercury may lose its way to {device}; traffic through it is "
                                  "not affected by that alone", "hand_over", "mercury"),
    "multi_device_change": _e("{device}: {object}, {device} among them",
                              "Traffic between those devices may be affected; no single "
                              "device's fix can be checked alone", "hand_over", "degraded"),
    "port_stuck": _e("{device}: {object} stopped passing traffic",
                     "Traffic over that port stops until it is bounced", "button", "degraded"),
    "bgp_session_stuck": _e("{device}: {object} is stuck",
                            "Routes from that neighbour are stale or missing", "button",
                            "degraded"),
    "ospf_neighbour_stuck": _e("{device}: {object} is stuck",
                               "Routes through that neighbour are missing until it is reset",
                               "button", "degraded"),
    "port_flapping": _e("{device}: {object} keeps going up and down",
                        "Traffic over it drops each time it flaps", "approve", "degraded"),
    # G7 (C3712; the operator's walk item 1, 2026-11-15): "<device> Gi1/0 err-disabled by BPDU
    # guard: <host> is offline", the same words on the Incidents list, the page's heading, the BLUF
    # and Needs attention; a warning, since one host down is not a network outage (R2).
    "err_disabled": _e("{device} {object} err-disabled by {cause}: {affected} is offline",
                       "{affected} has no network until the port is recovered; the rest of the "
                       "network is unaffected", "button", "degraded"),
    # The err-disable syslog line before its port's confirming read (`problem.UNCONFIRMED`):
    # said as reported, its fix none until the read confirms it as `err_disabled`.
    "err_disable_reported": _e("{device} reported {object} err-disabled; Mercury reads the "
                               "port to confirm it",
                               "A host on that port may have no network until the port is "
                               "recovered; the rest of the network is unaffected", "none",
                               "degraded"),
}

#: A guard or hold working as designed, as one plain line (`hold_line`), by guard number
#: (`heal.policy.GUARDS`): what self-healing will not do, and whether the fix shown is blocked.
HOLD_LINES = {
    1: "Self-healing is switched off for the whole installation, so it writes to no device.",
    2: "Self-healing on {device}'s network is set to watch only, so it writes nothing by "
       "itself.",
    3: "Self-healing won't write to {device} during the planned work holding it.",
    4: "Self-healing won't write to {device} until its saved config matches intent ({lines} "
       "differ).",
    5: "Self-healing waits after a recent change near {device} before it writes.",
    6: "Self-healing won't write while many devices drift at once.",
    7: "Self-healing won't write to {device} while a person is working on it.",
    8: "Self-healing waits out its grace period before it writes to {device}.",
    9: "Self-healing has fixed {device} as often as it may this hour.",
    10: "Self-healing has fixed its network as often as it may this hour.",
    11: "Self-healing fixed this same difference on {device} twice, so it waits for a person.",
    12: "This fix is larger than self-healing may send by itself.",
    13: "This kind of fix is one a person approves; self-healing proposes it and sends nothing.",
    14: "Self-healing is halted on {device}'s network after a fix that didn't verify.",
}
#: One problem on several devices, held as one batch (board R5's batch card, approved
#: 2026-11-15: "2 hosts offline (host1, host3); the rest of the network is unaffected"): its
#: impact in one line, by condition, from the problems' own fields; ``{n}`` counts them and ``{affected}``
#: lists each one's. A condition not here says its devices' impacts as they are (`batch_impact`).
BATCH_IMPACT = {
    "err_disabled": "{n} hosts offline ({affected}); the rest of the network is unaffected",
}


def batch_impact(problems: list, impacts: list) -> str:
    """The impact of a batch holding *problems* (each a `problem.Problem`'s dict) whose own
    impacts are *impacts*: the condition's `BATCH_IMPACT` when every problem is that condition
    and names who it affects, else the one impact they all share, else each distinct one, in
    order, joined."""
    conds = {(p or {}).get("condition") for p in problems}
    affected = [(p or {}).get("affected") or "" for p in problems]
    if problems and len(conds) == 1 and all(affected):
        line = BATCH_IMPACT.get(next(iter(conds)))
        if line:
            return line.format(n=len(problems), affected=", ".join(affected))
    distinct = list(dict.fromkeys(i for i in impacts if i))
    return "; ".join(distinct)


#: Said after a hold's line when the fix shown is not one the hold stops.
NOT_BLOCKING = "This doesn't block the fix below."
#: Said when the hold is what refused a step of the fix shown at its preflight.
BLOCKING = "This blocks the fix below until it ends."


def declared_kinds() -> dict:
    """What the table must hold: ``{"signals", "conditions"}``, every signal kind Mercury raises
    (`problem.declared_signals`) and every problem condition they classify to."""
    signals = P.declared_signals()
    return {"signals": signals,
            "conditions": tuple(dict.fromkeys(P.CONDITION_OF.get(s, "") for s in signals))}


def placeholders(text: str) -> set:
    """The field names a template of the table names (``{device}`` and the like)."""
    return {name for _lit, name, _spec, _conv in string.Formatter().parse(text) if name}


def missing(table: dict = None) -> list:
    """``[(kind, why)]``: each declared signal with no condition, each condition *table* (THE
    `TABLE` by default) lacks or holds without its what, impact or fix, a fix or effect that is
    not a known one, and a template naming a field outside the problem's (`problem.FIELDS`)."""
    table = TABLE if table is None else table
    got = declared_kinds()
    out = [(s, "no problem condition") for s in got["signals"] if s not in P.CONDITION_OF]
    for cond in got["conditions"]:
        e = table.get(cond)
        if not cond:
            continue
        if not isinstance(e, dict):
            out.append((cond, "no entry"))
            continue
        for part in ("what", "impact", "fix"):
            if not str(e.get(part) or "").strip():
                out.append((cond, f"no {part}"))
        if e.get("fix") not in FIX_KINDS:
            out.append((cond, f"its fix {e.get('fix')!r} is not one of {FIX_KINDS}"))
        if e.get("effect") not in EFFECTS:
            out.append((cond, f"its effect {e.get('effect')!r} is not one of "
                              f"{tuple(EFFECTS)}"))
        for part in ("what", "impact"):
            extra = placeholders(str(e.get(part) or "")) - set(P.FIELDS)
            if extra:
                out.append((cond, f"its {part} names {sorted(extra)}, outside the problem's "
                                  "fields"))
    return out


def entry(condition: str) -> dict:
    """*condition*'s entry, or ``{}``."""
    return dict(TABLE.get(condition) or {})


#: The conditions that CAN be a network outage (traffic stopping somewhere), each critical
#: only once a reach or datapath check MEASURED the outage (*outage_measured*): until then
#: degraded, warning (the operator's R2: "critical only for a network outage"; the review of
#: 2026-11-14: severity is a claim about the world, measured).
OUTAGE_CAPABLE = ("neighbour_down", "interface_shut", "link_down", "port_stuck",
                  "ospf_neighbour_stuck", "security_broke_neighbour")


def severity(condition: str, *, outage_measured: bool = False) -> str:
    """``critical`` only for a network outage a reach or datapath check measured (an
    `OUTAGE_CAPABLE` condition with *outage_measured*), ``warning`` for a network degraded or
    Mercury unable to see or act, ``info`` for nothing affected; ``warning`` for a condition
    the table does not hold (never critical on a guess)."""
    if outage_measured is True and condition in OUTAGE_CAPABLE:
        return "critical"
    return EFFECTS.get(entry(condition).get("effect"), "warning")


def _fmt(text: str, problem: P.Problem) -> str:
    fields = problem.as_dict()
    fields["device"] = fields["device"] or "the device"
    return text.format(**fields)


def key_words(device: str, obj: str, condition: str, cause: str = "") -> str:
    """The table's words for a problem known only by its key (`heal.findings.problem_key`:
    device, object, condition, cause), so a finding counting a problem names it as its
    incident's title does ("edge1: its OSPF neighbour edge2 went down", never "its OSPF
    neighbour edge2 neighbour dropped", C4494); ``""`` when the table does not hold *condition*, or its
    words need a field the key does not carry (an err-disabled port's ``affected``)."""
    text = entry(condition).get("what") or ""
    used = {f for _l, f, _s, _c in string.Formatter().parse(text) if f}
    if not text or not obj or used - {"device", "object", "cause", "condition"}:
        return ""
    return _fmt(text, P.Problem(device=device, object=obj, condition=condition,
                                cause=cause or ""))


#: What a verified fix gives back, by condition (board R5's screen 5, approved 2026-11-15:
#: "Fixed at 14:29, verified; <affected> is back online"): the impact's other side, from the problem's
#: own fields. A condition not here says only that it was fixed and verified (`restored`).
RESTORED = {
    "err_disabled": "{affected} is back online",
    "telemetry_lost": "Mercury sees {device}'s interfaces and CPU again",
}


def restored(problem) -> str:
    """What the fix of *problem* (a `problem.Problem`, or its dict) gave back (`RESTORED`), or
    ``""`` when its condition has no words or the problem lacks a field they name."""
    fields = problem.as_dict() if hasattr(problem, "as_dict") else dict(problem or {})
    text = RESTORED.get(fields.get("condition") or "")
    if not text or any(not fields.get(name) for name in placeholders(text)):
        return ""
    return text.format(**fields)


#: The longest title: THE title builder's bound (`said.TITLE_MAX`, docs/UI_RULES.md "A title is
#: a summary of at most 70 characters").
TITLE_ROOM = 70


def what_of(found: dict, room: int = TITLE_ROOM) -> str:
    """THE incident's title, the problem's (R4; C3727: the Incidents list, the page's heading,
    its BLUF's first line and its message's lead all say this one string), at most *room*
    characters. The problem's own words (`TABLE`'s what) when its object is named from the
    evidence ("edge1: telemetry streams 101 and 102 lost", never "edge1: 2 telemetry streams
    lost");
    else the decision's units in plain words, when it has them (`said.title`: "edge-b: static
    route added outside Mercury", which names what its condition's default object does not);
    else the table's words for its condition; else, for a problem the table does not hold, what
    `said.title` makes of its signals. Never the alert that raised it while its problem has
    words of its own. Reads only what it is handed."""
    from modules.heal import said

    record, ent = found.get("incident") or {}, found.get("entry") or {}
    p = P.classify(found)
    e = entry(p.condition)
    device = record.get("device") or ent.get("device") or p.device or "A device"
    trig = [t for t in record.get("triggers") or [] if isinstance(t, dict)]
    decisions = [d for d in found.get("decisions") or [] if isinstance(d, dict)]
    newest = decisions[-1] if decisions else {}
    for d in reversed(decisions):
        if any(isinstance(u, dict) for u in d.get("units") or []):
            newest = d
            break
    units = [u for u in newest.get("units") or [] if isinstance(u, dict)]
    facts = ((newest.get("cause") or ent.get("cause") or {}).get("facts")) or []
    default = P.CONDITIONS.get(p.condition, ("", ""))[0]
    table = _fmt(e["what"], p) if e else ""
    if table and p.object and p.object != default:
        what = table
    elif units:
        what = said.title(device, units, trig, facts, room=room)
    else:
        what = table or said.title(device, [], trig, facts, room=room)
    what = what or f"{device}: an incident whose triggers are not kept"
    return what if len(what) <= room else what[:max(1, room - 1)].rstrip(" ,:;") + "…"


def model_of(found: dict, nxt: dict = None) -> dict:
    """The BLUF's model of the incident `incident_page.resolve` *found*: its problem
    (`problem.classify`), its title (``what``, `what_of`), when it began (``since``, an ISO
    instant: its first trigger's, else when it opened, else its step log's first row), the
    evidence (`problem.evidence`), what its record keeps besides (``kept``, `kept_of`) and the
    next action *nxt*."""
    inc, e = found.get("incident") or {}, found.get("entry") or {}
    trig = [t for t in inc.get("triggers") or [] if isinstance(t, dict)]
    since = (trig[0].get("at") if trig else "") or ""
    if not since and trig and isinstance(trig[0].get("epoch"), (int, float)) \
            and trig[0]["epoch"] > 0:
        import time
        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(trig[0]["epoch"])))
    since = since or inc.get("opened_at") or e.get("first_at") or ""
    return {"problem": P.classify(found), "what": what_of(found), "since": str(since or ""),
            "evidence": P.evidence(found), "kept": kept_of(found), "next": nxt}


#: How many members of an incident its evidence names (the rest counted).
MEMBERS_SHOWN = 10


def kept_of(found: dict) -> dict:
    """What the incident's record keeps besides the signals listed as its evidence, said under
    them (C3729: the evidence's one home, under the bottom line): ``{"triggers", "seen",
    "reads", "members", "more_members"}``, the triggers kept and seen, the detect pass's reads
    of the device kept (their state and time, never configuration text), and the devices
    attached to it (``{"device", "why"}``, at most `MEMBERS_SHOWN`)."""
    inc = found.get("incident") or {}
    members = [m for m in inc.get("attached") or [] if isinstance(m, dict)]
    return {"triggers": len(inc.get("triggers") or []),
            "seen": int(inc.get("triggers_seen") or 0),
            "reads": len(inc.get("reads") or []),
            "members": [{"device": m.get("device") or "", "why": m.get("why") or ""}
                        for m in members[:MEMBERS_SHOWN]],
            "more_members": max(0, len(members) - MEMBERS_SHOWN)}


def bluf(model: dict) -> dict:
    """The three lines for an incident *model* (`model_of`): ``{"what", "impact", "fix",
    "severity", "title", "since", "problem", "evidence"}``. Without a next action the fix is the
    table's own kind with no label. A problem the table does not hold says so plainly."""
    p = (model or {}).get("problem")
    if not isinstance(p, P.Problem):
        p = P.Problem(device=str((model or {}).get("device") or ""), object="something",
                      condition=str((model or {}).get("condition") or ""))
    e = entry(p.condition)
    nxt = (model or {}).get("next")
    if not isinstance(nxt, dict) or nxt.get("kind") not in FIX_KINDS:
        nxt = {"kind": e.get("fix") or "hand_over", "label": ""}
    base = {"fix": nxt, "since": str((model or {}).get("since") or ""), "problem": p.as_dict(),
            "evidence": list((model or {}).get("evidence") or []),
            "kept": dict((model or {}).get("kept") or {})}
    # THE title (`what_of`), where the model carries it: the list, the heading and the BLUF
    # say one string (C3727).
    said = str((model or {}).get("what") or "")
    if not e:
        what = said or f"{p.device or 'A device'}: something happened"
        impact = ("Mercury has no plain description of this problem yet, so its impact is not "
                  "known")
        return dict(base, what=what, impact=impact, severity="warning", title=what)
    what, impact = said or _fmt(e["what"], p), _fmt(e["impact"], p)
    return dict(base, what=what, impact=impact, severity=severity(
        p.condition, outage_measured=(model or {}).get("outage_measured") is True),
                title=f"{what}: {impact}")


def hold_line(hit: dict, device: str, *, blocks: bool = False, tail: bool = True) -> str:
    """A guard or hold that applied, working as designed, as one plain line (`HOLD_LINES`):
    *hit* is the guard's own record (``{"guard", "operands"}``, `heal.guards.hit`). Guard 4
    counts the lines that differ from its operands (the departing lines and how many more).
    Unless the hold *blocks* the fix shown, the line ends `NOT_BLOCKING`; without *tail* (a
    place that draws no fix below it: a message, a chip's hover) it says nothing of the fix.
    ``""`` for no hit."""
    if not isinstance(hit, dict) or not hit.get("guard"):
        return ""
    try:
        n = int(hit["guard"])
    except (TypeError, ValueError):
        return ""
    ops = hit.get("operands") or {}
    count = len(ops.get("lines") or []) + int(ops.get("lines_more") or 0)
    lines = f"{count} line{'s' if count != 1 else ''}" if count else "some lines"
    text = HOLD_LINES.get(n) or "Self-healing is holding {device}."
    text = text.format(device=device or "the device", lines=lines)
    return f"{text} {BLOCKING if blocks else NOT_BLOCKING}" if tail else text
