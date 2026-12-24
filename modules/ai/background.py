"""Background AI features: off by default per network, turned on by an admin who saw the
estimate, each within its own caps (PHASE8_PLAN 18.3 rules 1 to 5; CLAUDE.md, "AI cost safety";
C1843).

**A background feature** is an AI call no person pressed: a job's, on a finding deterministic
code made (rule 5). `FEATURES` names each one: the task it calls (a `profiles.TASKS` pin), the
finding kinds that may trigger it, its trigger in words, how many calls one finding makes at
most, and where its trigger's frequency is measured. The SDN loop's classify (PHASE8_PLAN 17.1
S7 and S10, ``sdn_classify``) is the first; the gateway refuses a background call naming any
other by name (`triggers.check`).

**The switches** are one installation setting, ``ai_background``, keyed by network (a list's
folder name) INSIDE, so a network never inherits another's switch: ``{network: {feature:
{"on": true, "by", "verified", "at", "estimate", "day_cap_usd", "month_cap_usd", "caps_by",
"caps_at"}}}``. A network or feature absent is off. Every change is recorded in the
installation's settings record (`installation_settings._record`: ``ai_background_on``,
``ai_background_off``, ``ai_background_caps``) with who, when, and for turning on the estimate
shown.

**The gateway asks two questions**, each read from the file at the call, so turning a feature
off stops its next call in every worker at once (a call already past the question finishes and
is recorded, as any call does):

- `admit`: is the trigger's feature on for its network?
- `over_cap`: do the feature's spend today and this month on that network, plus this call's
  worst case, fit its day and month caps? (The installation's day cap is the gateway's own
  question, asked before this one.)

**Turning on** (`turn_on`) is an admin's decision bound to the estimate they saw: `estimate`
returns it with its digest, and `turn_on` recomputes it and refuses, naming both digests, when
it moved. The estimate (rule 2) is calls a day (the feature's trigger frequency, measured by
the feature, times its calls per finding) and dollars a day and a month (calls a day times the
measured cost per call: the mean cost of the task's sent calls on its pinned model in the last
30 cap days; with none measured, the task's per-call cap, its worst case, said as such). An
unmeasured frequency is said as unknown, never guessed.

**An approval lasts `APPROVAL_DAYS` days** (board AI3's decision 5, docs/STANDING_APPROVAL_LOG.md
"Boards AI1 to AI5"): a switch is in force from its ``at`` until ``at`` plus 14 days, and after
that it reads as off everywhere (`entry_of`, `enabled`, so the gateway's `admit` refuses its
next call, naming the approval's end). Turning it on again is a new approval, after a new
estimate. Changing its caps is not one, so it never extends an approval. The end is derived
from ``at``, never stored beside it (one owner).

**Mercury never raises a cap**: only `turn_on` and `set_caps` write one, each a person's
action. The routes that call these are Settings › Installation › AI's
(`routes/settings_v2.py`, board AI3), each gated as ``configure`` and refused to anyone but a
verified person.
"""
import calendar
import hashlib
import json
import logging
import math
import threading
import time

from modules.money import exact_usd as _usd

log = logging.getLogger(__name__)

#: The setting holding every network's switches.
SETTING = "ai_background"
#: The measured cost per call is the mean over this many cap days of sent calls, and a task's
#: typical output the median over the same window (`typical_output`).
COST_WINDOW_DAYS = 30
#: A month in the estimate's words: 30 days.
MONTH_DAYS = 30
#: How long an admin's approval of a background feature lasts (board AI3's decision 5).
APPROVAL_DAYS = 14
#: How many days before an approval ends Mercury asks for it again: a Needs attention row
#: (`attention.ai_spend_source`, kind ``approval``) and Turn on again… on Settings › AI
#: (decision 5, C1953). The row stays once the approval has ended, until an admin turns the
#: feature on again or off.
RENEW_DAYS = 3

#: Each background feature: ``{name: {"task", "words", "trigger_words", "findings",
#: "calls_per_finding", "frequency"}}``. *findings* are the finding kinds a trigger may name;
#: *frequency* is ``"module:function"`` (or a callable), answering ``{"per_day": float | None,
#: "basis": str}`` for a network: how often its trigger fired, measured from the feature's own
#: record. The SDN loop's classify (PHASE8_PLAN 17.1 S7, S10) is the first: one call per
#: detection that fired in a pass, its frequency the network's SDN detections in its alert
#: history (`closed_loop.detection_frequency`).
FEATURES: dict = {
    "sdn_classify": {
        "task": "sdn_classify",
        "words": "The SDN loop classifies each detection with AI",
        "trigger_words": "a detection rule fires",
        "findings": ("detection",),
        "calls_per_finding": 1,
        "frequency": "modules.sdn.closed_loop:detection_frequency",
    },
    # Board H, H8 (docs/HEAL_TO_INTENT.md section 12): the AI analysis of what self-healing
    # could not fix, one call per can't-fix incident, its frequency the network's can't-fix
    # incidents a day in the heal's own step log (`heal_analysis.cant_fix_frequency`). Asked
    # through the read loop (19.5, H26): at most two calls a finding
    # (`read_loop.CALLS_PER_FINDING`), so the estimate shown at Turn on counts both passes.
    "heal_analysis": {
        "task": "heal_analysis",
        "words": "Self-healing analyses what it could not fix",
        "trigger_words": "a heal stops at can't fix",
        "findings": ("heal_incident",),
        "calls_per_finding": 2,
        "frequency": "modules.ai.heal_analysis:cant_fix_frequency",
    },
    # The operator's R1 (2026-11-14, docs/MERCURY_CHARTER.md "Two standing rules"): when
    # Mercury's code fix fails, does not verify, or does not exist for an incident's kind, the
    # AI troubleshoots by itself, once per failure (`heal_notice.run_fixit`,
    # `modules/fixit/auto.py`). It calls AI troubleshooting's own task (the investigation a
    # person's press asks for, its reads included: at most two calls a finding,
    # `read_loop.CALLS_PER_FINDING`), on the finding ``fixit_failure`` (the failure's own
    # record: a decision, an act or an approved plan's run). Off by default per network, as
    # every feature here (the operator, 2026-11-14: CLAUDE.md's AI cost safety rules stand);
    # turned on in Settings › AI after its estimate, and a failure recorded before the switch's
    # ``at`` never starts anything by itself: turning it on catches up only on the open
    # incidents the person ticks (the operator, 2026-11-15; `turn_on`'s *catch_up*,
    # `heal_notice.start_catch_up`).
    "fixit_auto": {
        "task": "fixit_troubleshoot",
        "words": "Start AI troubleshooting automatically when Mercury's fix fails",
        "trigger_words": ("Mercury's fix fails, does not verify, or none exists for an "
                          "incident's kind"),
        "findings": ("fixit_failure",),
        # The calls one investigation is expected to make (`fixit_troubleshoot.CALLS_EXPECTED`:
        # iterative since C3797): an estimate input only, never a stop (the operator,
        # 2026-11-16: an investigation stops when a pass adds no new evidence, or at a cap).
        "calls_per_finding": 3,
        "frequency": "modules.fixit.auto:failure_frequency",
    },
}


class Refused(ValueError):
    """Nothing was changed; the message names what was compared and both values."""


def _now() -> float:
    return time.time()


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def switches() -> dict:
    """``{network: {feature: entry}}`` as stored; a value out of shape reads as none."""
    from modules.settings_schema import get_setting

    # The key spelled out (SETTING's value), so the network-settings scan reads it as a
    # literal: a host-wide setting whose map is keyed by network inside.
    raw = get_setting("ai_background", {}) or {}
    if not isinstance(raw, dict):
        return {}
    return {n: {f: e for f, e in fs.items() if isinstance(e, dict)}
            for n, fs in raw.items() if isinstance(fs, dict)}


#: Gate 2 (C3769, the operator's minimal design of 2026-11-15): automatic AI troubleshooting's
#: entry is also the network's AI troubleshooting record (`modules/troubleshoot_control.py`): its own
#: mode (``mode``, Off or Manual; absent, the installation's), its per-incident cap
#: (``incident_cap_usd``; absent, the installation's) and the acknowledgement of its limits and
#: estimate (``limits_ack``), beside the day and month caps it already held. They are kept
#: across a turn-off and a turn-on, with ``on`` False while it is off (`kept_of`); an entry
#: holding none of them is removed at turn-off, as before. No second store.
OWN_FIELDS = ("mode", "incident_cap_usd", "limits_ack")
KEPT = OWN_FIELDS + ("day_cap_usd", "month_cap_usd", "caps_by", "caps_at")


def kept_of(entry) -> dict:
    """The fields of *entry* a turn-off or a turn-on keeps (`KEPT`): none unless it holds one of
    the network's own (`OWN_FIELDS`), so a feature turned on before Gate 2 is removed at
    turn-off as before."""
    if not isinstance(entry, dict) or not any(k in entry for k in OWN_FIELDS):
        return {}
    return {k: entry[k] for k in KEPT if k in entry}


def record_of(network: str, feature: str) -> dict:
    """*feature*'s entry on *network* (its id) as stored, on or off, ``{}`` when there is none:
    the read of the network's own fields (`OWN_FIELDS`) whatever the switch says."""
    got = switches().get(network, {}).get(feature)
    return dict(got) if isinstance(got, dict) else {}


def update_record(network: str, feature: str, updates: dict, *, kind: str, actor: str,
                  verified: str, **extra) -> dict:
    """Merge *updates* into *feature*'s entry on *network* (an admin's decision), under the
    settings lock: read, merge and write in one hold, ``on`` False when there was no entry, so
    nothing here turns a feature on. Recorded as *kind* with *extra* and the fields' values
    before. ``{"ok", "entry", "before", "recorded", ...}``; raises Refused naming why."""
    from modules.config import settings_lock
    from modules.settings_schema import write_settings

    _person(actor)
    _spec(feature)
    slug = _network(network)
    with settings_lock():
        every = switches()
        mine = dict(every.get(slug, {}))
        was = dict(mine.get(feature) or {"on": False})
        entry = dict(was, **updates)
        entry["on"] = was.get("on") is True
        mine[feature] = entry
        every[slug] = mine
        out = write_settings({SETTING: every}, actor="")
    if not out["ok"]:
        raise Refused(out["error"])
    before = {k: was.get(k) for k in updates}
    rec = _record(kind, slug, feature, actor, verified, before=before, **extra)
    return dict(rec, ok=True, entry=entry, before=before)


def approval_ends(entry: dict):
    """When *entry*'s approval ends, as an epoch: its ``at`` plus `APPROVAL_DAYS` days; None
    when ``at`` is not a time Mercury wrote (such an entry is never in force)."""
    try:
        at = calendar.timegm(time.strptime(str(entry.get("at") or ""), "%Y-%m-%dT%H:%M:%SZ"))
    except ValueError:
        return None
    return at + APPROVAL_DAYS * 86400


def in_force(entry) -> bool:
    """Whether *entry* is on and its approval has not ended."""
    if not isinstance(entry, dict) or entry.get("on") is not True:
        return False
    ends = approval_ends(entry)
    return ends is not None and _now() < ends


def entry_of(network: str, feature: str):
    """The switch's entry for *feature* on *network* when it is ON and its approval has not
    ended, else None."""
    got = switches().get(network, {}).get(feature)
    return got if in_force(got) else None


def renewal_due(entry, now=None) -> bool:
    """Whether *entry* is switched on and its approval ends within `RENEW_DAYS` days of *now*
    (an aware datetime, as the spend readers pass it, or an epoch; the clock when None), or has
    ended: the window in which Mercury asks an admin to turn it on again (decision 5, C1953).
    An entry whose ``at`` Mercury did not write has no approval to renew (it was never in
    force) and is not due."""
    if not isinstance(entry, dict) or entry.get("on") is not True:
        return False
    ends = approval_ends(entry)
    return ends is not None and epoch_of(now) >= ends - RENEW_DAYS * 86400


def epoch_of(now=None) -> float:
    """*now* as an epoch: an aware datetime's, an epoch as given, or the clock's when None."""
    if now is None:
        return _now()
    return now.timestamp() if hasattr(now, "timestamp") else float(now)


def approvals_due(now=None) -> list:
    """``[(network, feature, entry, ends)]`` for every switch on whose approval ends within
    `RENEW_DAYS` days, or has ended (`renewal_due`), sorted; *ends* an epoch. Reads the
    switches only, never the record of AI calls."""
    return sorted(((n, f, e, approval_ends(e)) for n, fs in switches().items()
                   for f, e in fs.items() if renewal_due(e, now)),
                  key=lambda t: (t[0], t[1]))


def enabled() -> list:
    """``[(network, feature, entry)]`` for every switch on and in force, sorted."""
    return sorted(((n, f, e) for n, fs in switches().items() for f, e in fs.items()
                   if in_force(e)), key=lambda t: (t[0], t[1]))


def caps_of(entry: dict) -> dict:
    """``{"day": usd, "month": usd}`` of an entry: each a positive number, or None for one out
    of shape (which `over_cap` refuses on, never reads as no cap)."""
    def num(v):
        ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
        return float(v) if ok and v > 0 else None
    return {"day": num(entry.get("day_cap_usd")), "month": num(entry.get("month_cap_usd"))}


def admit(trigger: dict) -> str:
    """``""`` when the background *trigger*'s feature is on for its network, else why not (the
    gateway's ``feature_off``). A switch that cannot be read is said, and refused. The
    trigger's network must be a network Mercury holds, named by its one id: a name no network
    answers to, or another spelling of one, is refused naming what it was compared with
    (C1945), before any switch is read."""
    try:
        canonical = _network(trigger.get("network"))
    except Refused as exc:
        return f"{exc}; nothing was sent"
    if canonical != trigger.get("network"):
        return (f"a background trigger names its network by its id: "
                f"{trigger.get('network')!r} is not, the network's id is {canonical!r}; "
                "nothing was sent")
    try:
        entry = entry_of(trigger["network"], trigger["feature"])
    except Exception as exc:                                    # noqa: BLE001 (said, refused)
        return (f"the background switches cannot be read ({type(exc).__name__}: {exc}), so "
                f"whether {trigger.get('feature')} is on is unknown; nothing was sent")
    if entry is None:
        raw = switches().get(trigger["network"], {}).get(trigger["feature"]) or {}
        ends = approval_ends(raw) if raw.get("on") is True else None
        if ends is not None:
            return (f"the background feature {trigger['feature']}'s approval for the network "
                    f"{trigger['network']} ended at {_iso(ends)} (now {_iso(_now())}; an "
                    f"approval lasts {APPROVAL_DAYS} days): an admin turns it on again in "
                    "Settings › AI, after its estimate; nothing was sent")
        return (f"the background feature {trigger['feature']} is off for the network "
                f"{trigger['network']}: an admin turns it on in Settings › AI, after its "
                "estimate; nothing was sent")
    return ""


def over_cap(trigger: dict, worst: float, day: str, reserved: dict = None):
    """None when the feature's spend on its network on the cap's *day* and in its month, plus
    what its calls in flight hold (*reserved*, ``{"usd", "calls"}``, the gateway's
    reservations: C2039), plus this call's *worst* case, fits its day and month caps; else the
    gateway's refusal, ``{"kind", "why", "cap"}``: ``feature_cap`` naming every operand and
    which cap ("day" or "month"), or ``feature_off`` when it was turned off since `admit`. An
    unreadable record, or a cap out of shape, refuses. A reservation counts against both caps
    whatever day it was made on: it lives minutes, and the call it holds lands on the record
    when it ends, which may be the next day."""
    got = remaining(trigger, day, reserved)
    if "kind" in got:
        return got
    for which in ("day", "month"):
        r = got[which]
        if worst > r["remaining"]:
            period = "today" if which == "day" else "this month"
            return {"kind": "feature_cap", "cap": which,
                    "why": (f"{r['name']}'s spend on {r['network']} {period} "
                            f"{_usd(r['spent'])} plus {_usd(r['held'])} reserved by its "
                            f"{r['calls']} call(s) in flight plus this call's {_usd(worst)} is "
                            f"over its {which} cap {_usd(r['cap'])}; it stops until the {which} "
                            "ends or an admin raises the cap; nothing was sent")}
    return None


def remaining(trigger: dict, day: str, reserved: dict = None) -> dict:
    """What the feature's day and month caps on its network leave (the operator, 2026-11-16:
    each call's max_tokens is what the remaining spend can pay for): ``{"day": {...}, "month":
    {...}}``, each ``{"name", "network", "cap", "spent", "held", "calls", "remaining"}``
    (*remaining* = cap − spent − what its calls in flight hold, *reserved*, never under 0); or
    `over_cap`'s refusal ``{"kind", "why", "cap"}`` when the feature is off, a cap is out of
    shape or the record cannot be read. Read inside the reservations' lock by the gateway, so
    two calls never size themselves against the same remaining."""
    from modules.ai import spend

    held = reserved or {"usd": 0.0, "calls": 0}
    name, net = trigger["feature"], trigger["network"]
    entry = entry_of(net, name)
    if entry is None:
        return {"kind": "feature_off", "cap": "",
                "why": admit(trigger) or f"{name} was turned off for {net}; nothing was sent"}
    caps = caps_of(entry)
    for which in ("day", "month"):
        if caps[which] is None:
            return {"kind": "feature_cap", "cap": which,
                    "why": (f"{name} on {net} has no valid {which} cap stored "
                            f"({entry.get(which + '_cap_usd')!r}); nothing was sent")}
    got = spend.feature_spent(net, name, day)
    if got["state"] == "unreadable":
        return {"kind": "feature_cap", "cap": "day",
                "why": (f"the record of AI calls cannot be read, so {name}'s spend on {net} is "
                        f"unknown ({got['error']}); nothing was sent")}
    out = {}
    for which, spent in (("day", got["day_usd"]), ("month", got["month_usd"])):
        out[which] = {"name": name, "network": net, "cap": caps[which], "spent": float(spent),
                      "held": float(held["usd"]), "calls": int(held["calls"]),
                      "remaining": max(0.0, caps[which] - float(spent) - float(held["usd"]))}
    return out


# ── The estimate (rule 2) ─────────────────────────────────────────────────────────────────────

def _frequency(spec: dict, network: str) -> dict:
    fn = spec.get("frequency")
    try:
        if isinstance(fn, str):
            import importlib
            mod, _, attr = fn.partition(":")
            fn = getattr(importlib.import_module(mod), attr)
        got = fn(network) if callable(fn) else None
    except Exception as exc:                                    # noqa: BLE001 (said)
        return {"per_day": None, "basis": f"its frequency could not be measured "
                f"({type(exc).__name__}: {exc})"}
    if not isinstance(got, dict):
        return {"per_day": None, "basis": "the feature measures no frequency"}
    per = got.get("per_day")
    ok = isinstance(per, (int, float)) and not isinstance(per, bool) and math.isfinite(per) \
        and per >= 0
    return {"per_day": float(per) if ok else None, "basis": str(got.get("basis") or "")}


#: `measured_cost`'s answers, held until the record of AI calls changes (C3788), by task, its
#: model, the cap day and the record's `calls.version`.
_measured = {}
_measured_lock = threading.Lock()


def measured_cost(task: str, now=None) -> dict:
    """``{"usd_per_call", "calls", "measured", "basis"}``: the mean cost of *task*'s sent calls
    (a row with tokens: the provider answered and billed) on its pinned model over the last
    `COST_WINDOW_DAYS` cap days, from that window of the record alone; with none, the task's
    per-call cap (its worst case at its bounds), ``measured`` False and said. Held until the
    record changes or the day turns (C3788: computed once per change, never per read); a record
    with no version (the records database) is read every time."""
    from modules.ai import calls, profiles

    pin = profiles.task(task)
    today = calls.today(now)
    ver = calls.version()
    return _held_measure(("cost", task, pin["model"], today, profiles.unmeasured_cost(task)),
                         ver, lambda: _measured_cost(task, pin, today))


def _held_measure(key: tuple, ver, compute) -> dict:
    """*compute*'s answer held under *key* until the record changes (*ver*, `calls.version`)
    or the day turns (C3788); read every time for a record with no version. The version is
    part of the key: a row appended is a new key, computed again."""
    key = (*key, ver)
    if ver is not None:
        with _measured_lock:
            held = _measured.get(key)
        if held is not None:
            return dict(held)
    got = compute()
    if ver is not None:
        with _measured_lock:
            _measured.clear() if len(_measured) > 64 else None
            _measured[key] = dict(got)
    return got


def _window_sent(task: str, pin: dict, today: str) -> tuple:
    """``(sent, got)``: *task*'s sent calls on its pinned model over the last
    `COST_WINDOW_DAYS` cap days (a row with tokens: the provider answered and billed), and the
    record's read (``state``, ``error``)."""
    from modules.ai import calls, spend

    got = calls.rows_since(calls.day_start(spend.day_minus(today, COST_WINDOW_DAYS)))
    sent = [r for r in got.get("rows") or [] if r.get("feature") == task
            and r.get("model") == pin["model"] and r.get("tokens")]
    return sent, got


def _measured_cost(task: str, pin: dict, today: str) -> dict:
    from modules.ai import profiles

    sent, got = _window_sent(task, pin, today)
    if sent:
        usd = sum(float(r.get("cost_usd") or 0) for r in sent) / len(sent)
        return {"usd_per_call": usd, "calls": len(sent), "measured": True,
                "basis": (f"the mean of {len(sent)} sent “{profiles.task_words(task)}” call(s) on {profiles.words_of(pin['model'])} in "
                          f"the last {COST_WINDOW_DAYS} days")}
    stand_in = profiles.unmeasured_cost(task)
    unread = (f" (the record could not be read: {got['error']})"
              if got.get("state") == "unreadable" else "")
    return {"usd_per_call": stand_in, "calls": 0, "measured": False,
            "basis": (f"not measured yet: no “{profiles.task_words(task)}” call on {profiles.words_of(pin['model'])} in the last "
                      f"{COST_WINDOW_DAYS} days{unread}; its pin's {pin['max_prompt_tokens']:,} "
                      f"prompt tokens and {pin['max_tokens']:,} answer tokens stand in for "
                      "the estimate (they bound nothing: the spending limits govern a call)")}


def typical_output(task: str, now=None) -> dict:
    """``{"tokens", "measured", "calls", "basis"}``: *task*'s typical answer, the **median**
    output tokens of its sent calls on its pinned model over the last `COST_WINDOW_DAYS` cap
    days (the operator, 2026-11-16: a start is refused only when the remaining spend cannot
    cover the counted prompt plus this); with none measured, the pin's ``max_tokens`` stands
    in, said "not measured yet". Held as `measured_cost` is (C3788)."""
    from modules.ai import calls, profiles

    pin = profiles.task(task)
    today = calls.today(now)

    def compute():
        sent, got = _window_sent(task, pin, today)
        outs = sorted(int((r.get("tokens") or {}).get("output_tokens") or 0) for r in sent
                      if not r.get("partial"))
        if outs:
            mid = len(outs) // 2
            median = outs[mid] if len(outs) % 2 else (outs[mid - 1] + outs[mid]) // 2
            return {"tokens": max(1, int(median)), "measured": True, "calls": len(outs),
                    "basis": (f"the median output of {len(outs)} sent “{profiles.task_words(task)}” call(s) on "
                              f"{profiles.words_of(pin['model'])} in the last {COST_WINDOW_DAYS} days")}
        unread = (f" (the record could not be read: {got['error']})"
                  if got.get("state") == "unreadable" else "")
        return {"tokens": int(pin["max_tokens"]), "measured": False, "calls": 0,
                "basis": (f"not measured yet: no “{profiles.task_words(task)}” call on {profiles.words_of(pin['model'])} in the last "
                          f"{COST_WINDOW_DAYS} days{unread}; the pin's max_tokens "
                          f"({int(pin['max_tokens']):,}) stands in")}

    return _held_measure(("output", task, pin["model"], today, int(pin["max_tokens"])),
                         calls.version(), compute)


#: A thinking call's measured bound is this many times its task's largest measured output
#: (CLAUDE.md: a bound is about 2.5x a measured value; the operator, 2026-11-16).
OUTPUT_BOUND_FACTOR = 2.5
#: The stops of an answer that ended complete, the only ones a bound is measured from: the
#: model ended its turn (``end_turn``; a structured answer's natural stop) or met a stop
#: sequence (``stop_sequence``; no task sends one today). Never ``max_tokens`` (a cut answer
#: would ratchet the bound to its own size), and never a partial, aborted, ``job_stopped`` or
#: ``budget_ran_out`` row (the review, 2026-11-16).
COMPLETE_STOPS = ("end_turn", "stop_sequence")
#: Tasks whose pin's max_tokens is a declared FIXED bound, never measured and never retried:
#: a stop at it is their expected result, never "budget ran out" (the operator, 2026-11-16:
#: "Fixed 64, no retry"). Each is a check that needs no answer: the AI card's schema compile
#: check (the provider compiles before it writes, so 64 tokens show it compiled) and Test
#: connection.
FIXED_BOUND_TASKS = ("compile_check", "connection_check")


def output_bound(task: str, now=None) -> dict:
    """``{"tokens", "measured", "fixed", "calls", "largest", "basis"}``: a thinking call's
    measured bound on max_tokens (the operator, 2026-11-16: thinking streams no countable text,
    so the live cap cannot see it): `OUTPUT_BOUND_FACTOR` times the **largest** output of
    *task*'s answers that ended complete (`COMPLETE_STOPS`) on its pinned model over the last
    `COST_WINDOW_DAYS` days, thinking included as billed; with none measured, the pin's old
    ``max_tokens`` stands in, said "not measured yet". A task of `FIXED_BOUND_TASKS` is its
    pin's max_tokens, ``fixed`` (never measured, never retried)."""
    from modules.ai import calls, profiles

    pin = profiles.task(task)
    if task in FIXED_BOUND_TASKS:
        return {"tokens": int(pin["max_tokens"]), "measured": False, "fixed": True, "calls": 0,
                "largest": 0, "basis": (f"a fixed bound of {int(pin['max_tokens']):,} tokens "
                                        "(the operator, 2026-11-16: \"Fixed 64, no retry\")")}
    today = calls.today(now)

    def compute():
        sent, got = _window_sent(task, pin, today)
        outs = [int((r.get("tokens") or {}).get("output_tokens") or 0) for r in sent
                if not r.get("partial") and r.get("stop_reason") in COMPLETE_STOPS]
        if outs and max(outs) > 0:
            top = max(outs)
            return {"tokens": int(math.ceil(top * OUTPUT_BOUND_FACTOR)), "measured": True,
                    "calls": len(outs), "largest": top,
                    "basis": (f"{OUTPUT_BOUND_FACTOR}x the largest output ({top:,} tokens, "
                              f"thinking included) of {len(outs)} sent “{profiles.task_words(task)}” call(s) on "
                              f"{profiles.words_of(pin['model'])} in the last {COST_WINDOW_DAYS} days")}
        unread = (f" (the record could not be read: {got['error']})"
                  if got.get("state") == "unreadable" else "")
        return {"tokens": int(pin["max_tokens"]), "measured": False, "calls": 0, "largest": 0,
                "basis": (f"not measured yet{unread}: the pin's max_tokens "
                          f"({int(pin['max_tokens']):,}) stands in")}

    return _held_measure(("bound", task, pin["model"], today, int(pin["max_tokens"])),
                         calls.version(), compute)


def _digest(est: dict) -> str:
    body = {k: v for k, v in est.items() if k not in ("digest", "as_of")}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


def estimate(network: str, feature: str, now=None) -> dict:
    """What turning *feature* on for *network* is expected to cost, labelled an estimate:
    ``{"label", "feature", "network", "task", "model", "frequency", "calls_per_finding",
    "calls_per_day", "cost", "usd_per_day", "usd_per_month", "suggested", "as_of",
    "digest"}``. Unknown (None) where the frequency is unmeasured. *suggested* is a day and a
    month cap of twice the estimate, within the installation's day cap, for the screen to offer
    (the person decides). Raises Refused for a feature Mercury does not know."""
    from modules.ai import gateway, profiles

    spec = _spec(feature)
    slug = _network(network)
    pin = profiles.task(spec["task"])
    freq = _frequency(spec, slug)
    per_finding = int(spec.get("calls_per_finding") or 1)
    cost = measured_cost(spec["task"], now)
    per_day = freq["per_day"] * per_finding if freq["per_day"] is not None else None
    usd_day = per_day * cost["usd_per_call"] if per_day is not None else None
    suggested = None
    if usd_day is not None:
        cap = gateway.day_cap()
        day = max(math.ceil(usd_day * 2 * 100) / 100, 0.01)
        day = min(day, cap) if cap is not None else day
        suggested = {"day_cap_usd": day, "month_cap_usd": round(day * MONTH_DAYS, 2)}
    est = {"label": "an estimate, not a measurement of this feature's spend",
           "feature": feature, "network": slug, "task": spec["task"], "model": pin["model"],
           "frequency": freq, "calls_per_finding": per_finding, "calls_per_day": per_day,
           "cost": cost, "usd_per_day": usd_day,
           "usd_per_month": usd_day * MONTH_DAYS if usd_day is not None else None,
           "month_days": MONTH_DAYS, "suggested": suggested,
           "as_of": _iso(_now())}
    est["digest"] = _digest(est)
    return est


# ── The admin's actions ───────────────────────────────────────────────────────────────────────

def _spec(feature: str) -> dict:
    spec = FEATURES.get(feature)
    if spec is None:
        raise Refused(f"{feature!r} is not a background feature Mercury knows; known: "
                      f"{', '.join(sorted(FEATURES)) or 'none'}")
    return spec


def _network(network: str) -> str:
    """*network*'s one canonical id (`listref.network_id`, C1903), the key of its switches;
    raises Refused for a name no network answers to, naming it and the networks there are
    (C1945: `listref.resolve` derives a slug for any name and never raised, so this refusal
    could not fire). Creates nothing."""
    from modules.nsot import listref

    try:
        return listref.network_id(network)
    except Exception as exc:                                    # noqa: BLE001
        raise Refused(f"{network!r} is not a network Mercury holds ({exc})") from None


def _person(actor: str) -> None:
    from modules import identity

    if not isinstance(actor, str) or not actor.strip() or actor == identity.UNVERIFIED:
        raise Refused(f"a background feature is changed by a verified admin; {actor!r} is not "
                      "one; nothing was changed")


def _caps(day_cap_usd, month_cap_usd) -> dict:
    from modules.ai import gateway

    out = caps_of({"day_cap_usd": day_cap_usd, "month_cap_usd": month_cap_usd})
    for which, given in (("day", day_cap_usd), ("month", month_cap_usd)):
        if out[which] is None:
            raise Refused(f"the {which} cap {given!r} is not a positive amount in US dollars; "
                          "nothing was changed")
    overall = gateway.day_cap()
    if overall is not None and out["day"] > overall:
        raise Refused(f"the feature's day cap {_usd(out['day'])} is over the installation's day "
                      f"cap {_usd(overall)}: a feature's caps are within the overall cap; "
                      "nothing was changed")
    return out


def _write(network: str, feature: str, entry) -> None:
    """Replace one switch's entry (None removes it), under the settings lock: a
    read-modify-write of the one setting, so two admins never write over each other."""
    from modules.config import settings_lock
    from modules.settings_schema import write_settings

    with settings_lock():
        every = switches()
        mine = dict(every.get(network, {}))
        if entry is None:
            mine.pop(feature, None)
        else:
            mine[feature] = entry
        if mine:
            every[network] = mine
        else:
            every.pop(network, None)
        out = write_settings({SETTING: every}, actor="")
    if not out["ok"]:
        raise Refused(out["error"])


def _record(kind: str, network: str, feature: str, actor: str, verified: str, **extra) -> dict:
    from modules import installation_settings

    return installation_settings._record({"kind": kind, "card": "ai", "actor": actor,
                                          "actor_verified": verified, "fields": [SETTING],
                                          "network": network, "feature": feature, **extra})


def turn_on(network: str, feature: str, *, day_cap_usd, month_cap_usd, shown: str,
            actor: str, verified: str, now=None, catch_up: dict = None,
            limits=None) -> dict:
    """Turn *feature* on for *network* (an admin's decision): the caps checked, the estimate
    recomputed and compared with the *shown* digest (refused, naming both, when it moved),
    then written with who, when and that estimate, and recorded. *catch_up* (``fixit_auto``'s
    list at Turn on…: ``{"ticked", "unticked", "usd_each", "usd_total"}``, the incident ids the
    person ticked and left unticked and the estimate shown) is recorded with it, the person's
    choice (the operator, 2026-11-15: "records what was chosen"). ``{"ok", "entry",
    "recorded", ...}``; raises Refused naming why, with nothing changed."""
    _person(actor)
    _spec(feature)
    slug = _network(network)
    caps = _caps(day_cap_usd, month_cap_usd)
    est = estimate(slug, feature, now)
    if est["digest"] != shown:
        raise Refused(f"the estimate moved since it was shown (shown {shown[:12] or 'none'}, "
                      f"now {est['digest'][:12]}): look at it again and accept it; nothing "
                      "was changed")
    from modules.config import settings_lock

    at = _iso(_now())
    # Gate 2 (C3769): the network's own AI troubleshooting mode and acknowledged limits ride
    # in the same entry and outlive a turn-on, as they outlive a turn-off (`KEPT`). *limits*
    # (``(digest, digest_of)``: the acknowledged limits' digest the caller read, and how a
    # record's limits are digested) is checked against the record as it is under the
    # settings lock, in the same hold as the write: limits changed between the caller's read
    # and this write refuse, naming both, with nothing changed (Gate 2's review).
    with settings_lock():
        was = switches().get(slug, {}).get(feature)
        if limits is not None:
            want, digest_of = limits
            ack = (was or {}).get("limits_ack") if isinstance(was, dict) else None
            now_digest = digest_of(was or {})
            if not isinstance(ack, dict) or ack.get("limits_digest") != want \
                    or now_digest != want:
                raise Refused(f"the limits changed since they were read (read {want[:12]}, now "
                              f"{str(now_digest)[:12]}, acknowledged "
                              f"{str((ack or {}).get('limits_digest') or 'none')[:12]}): "
                              "nothing was changed")
        entry = {**kept_of(was), "on": True, "by": actor, "verified": verified, "at": at,
                 "estimate": est, "day_cap_usd": caps["day"], "month_cap_usd": caps["month"],
                 "caps_by": actor, "caps_at": at}
        _write(slug, feature, entry)
    rec = _record("ai_background_on", slug, feature, actor, verified, estimate=est,
                  day_cap_usd=caps["day"], month_cap_usd=caps["month"],
                  **({"catch_up": dict(catch_up)} if catch_up is not None else {}))
    log.info("ai background: %s turned %s on for %s", actor, feature, slug)
    return dict(rec, ok=True, entry=entry)


def turn_off(network: str, feature: str, *, actor: str, verified: str) -> dict:
    """Turn *feature* off for *network*: one call, no confirm (turning it off spends nothing);
    its next call is refused in every worker at once, and a call already past the gateway's
    switch finishes and is recorded. Off already: nothing written. A switch whose approval
    ended is removed too, so the screen stops naming it."""
    _person(actor)
    slug = _network(network)
    was = switches().get(slug, {}).get(feature)
    if not isinstance(was, dict) or was.get("on") is not True:
        return {"ok": True, "nothing": True, "recorded": True}
    # Gate 2 (C3769): a network's own mode and acknowledged limits stay, switched off; an
    # entry holding neither is removed, as before.
    kept = kept_of(was)
    _write(slug, feature, dict(kept, on=False) if kept else None)
    rec = _record("ai_background_off", slug, feature, actor, verified, was_on_by=was.get("by"),
                  was_on_at=was.get("at"))
    log.info("ai background: %s turned %s off for %s", actor, feature, slug)
    return dict(rec, ok=True, nothing=False)


def set_caps(network: str, feature: str, *, day_cap_usd, month_cap_usd, actor: str,
             verified: str) -> dict:
    """Change an ON feature's caps (an admin's decision: raising one is how a stopped feature
    runs again before its period ends); the change recorded with both values. Refused for a
    feature that is off (turning it on asks for its caps)."""
    _person(actor)
    slug = _network(network)
    was = entry_of(slug, feature)
    if was is None:
        raise Refused(f"{feature} is off for {slug}: turning it on sets its caps; nothing was "
                      "changed")
    caps = _caps(day_cap_usd, month_cap_usd)
    at = _iso(_now())
    entry = dict(was, day_cap_usd=caps["day"], month_cap_usd=caps["month"], caps_by=actor,
                 caps_at=at)
    _write(slug, feature, entry)
    rec = _record("ai_background_caps", slug, feature, actor, verified,
                  before={"day_cap_usd": was.get("day_cap_usd"),
                          "month_cap_usd": was.get("month_cap_usd")},
                  day_cap_usd=caps["day"], month_cap_usd=caps["month"])
    return dict(rec, ok=True, entry=entry)
