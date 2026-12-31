"""History › Export (Lab 9 B5; board H of docs/boards/lab9-sdn.html, self-signed 2026-11-10):
the records History already keeps, downloaded for a report as CSV or JSON, masked as History
masks them. Two logs, each for one network or every network, over a range of whole days (in
the viewer's zone, C3485):

**The call and cost log** (`calls`): every AI call the gateway recorded in the range
(modules/ai/calls.py, the ledger ``ai_calls``), one row each: when, the feature, the trigger
(a person's press with who, a background job with its job, an evaluation with its run), the
model, the prompt and its version, the tokens in and out, the cache's write and read, the
dollars, the latency, the verdict and what it means (`OUTCOMES`), and the call's History link.
Then a total per day and per feature. The dollars are the ledger's own ``cost_usd`` per
call, summed by day from the rows read now, never carried forward from an earlier total.

**The false-positive and failure log** (`failures`): where the AI layer was wrong or the
network's automation failed, and what was done about it, one row each with its record's link,
from each source in `FAILURE_SOURCES`:
- each SDN detection a person dismissed, with the reason and who (`loop.responses_record`);
- each AI classification the check refused (the proposed response's refused call);
- each response AUTO decided on and sent nothing for, a protected-flow refusal named as one;
- each press of a person's the protected set refused (C2944; the flow intent's refusal
  records, `flow_intent.record_refusal`): a flow change, a policy, a response or a re-apply
  refused at its preview, its draft or its confirm, with who and how they were verified, what
  was asked and each protected flow class, object or the control channel that refused it,
  with its citation; and, from the ledger, each SDN policy call whose use says the protected
  set refused its answer and that no refusal record names (one made before the records were
  kept). Each protected-flow refusal's row says which it was: AUTO's response, a person's
  flow change (policy, response, re-apply), or an AI call's answer;
- each SDN flow operation whose Verify failed or whose controller refused a request, and what
  its rollback achieved (`flow_intent.operations`);
- each evaluation call that classified a collection no rule fired on as a threat: a false
  positive by `scripts/nmas-sdn-classify-normal`'s own definition (the ledger's rows);
- each planted issue each SDN analysis in the range missed, B1's and the trace tool's
  (`sdn.analyst.sheets`, C2945), one row per issue per analysis;
- from the network's record of SDN evaluation runs (`sdn.evaluations`): each detection a
  false-positive run (B3, `scripts/nmas-sdn-false-positives`, C2946) found on traffic a person
  declared normal, and each B4 evaluation run (`scripts/nmas-sdn-b4-eval`, C2943) that missed
  its case's planted issue, kept a false-positive finding, or answered a benign case as a
  threat, per technique; and each run of each classify_threat case a recording
  (`scripts/nmas-sdn-cases`, C2954) found a miss in, with the case file's expectation and what
  was got;
- each AI answer a person said was wrong (Was this right? No, `ai.feedback`), with its review.
The other evaluation scripts' per-case misses (``nmas-intent-cases``, ``nmas-heal-cases``,
``nmas-nl-cases``, ``nmas-assistant-cases``) are written only to their own report (``--out``),
never to a store Mercury reads, so they are not here; each file says so (`NOT_RECORDED`). The
sdn_classify normal-traffic runs' false positives are complete from the ledger: each call keeps
its collection as its subject and its answer's ``threat_detected``, which is the run's own
definition of one.

**Bounded:** a range is at most `MAX_DAYS` whole days, refused naming its length; a file
lists at most `MAX_ROWS` rows and says how many it left out, its totals still every row's.
**Reads only:** nothing is written, and no device, controller or model is asked anything.
Every text a row carries is masked on the way out (`_masked`, `redact.redact_text`), as
History masks what it draws.
"""

import collections
import csv
import datetime
import io
import json
import logging
from modules import words as W
import time
from urllib.parse import urlencode

log = logging.getLogger(__name__)

#: The longest range a log covers, in whole days (a month: a lab's or a report's period).
MAX_DAYS = 31
#: The default range: the last week, today included.
DEFAULT_DAYS = 7
#: The most rows one file lists; past it the file says how many it left out. Not measured: a
#: month of the lab's calls is about 2000 (the board's 412 a week), so it is five times that.
MAX_ROWS = 10000
#: The Network choice that means every network.
EVERY = "*"

#: What a call's verdict means in the log, in the board's words, one of these per row.
OUTCOMES = {"ok": "ok", "validation": "refused by validation", "cap": "refused at a cap",
            "gate": "refused by a gate", "failed": "failed", "joined": "joined another's call"}
#: The verdicts a gate records before anything is sent (gateway._prepared and the caps).
CAP_VERDICTS = ("over_cap", "feature_cap")
GATE_VERDICTS = ("trigger", "ai_off", "feature_off", "no_key", "workspace_limit",
                 "unknown_task", "typed_undeclared", "unknown_model", "thinking", "temperature",
                 "prompt", "unmasked_secret", "prompt_too_long", "label_key")

#: The failure log's kinds, in the order the page counts them: (key, one, many).
KINDS = (
    ("dismissed", "SDN detection dismissed", "SDN detections dismissed"),
    ("classification_refused", "classification refused by the check",
     "classifications refused by the check"),
    ("verify_failed", "Verify failure", "Verify failures"),
    ("send_failed", "request the controller refused", "requests the controller refused"),
    ("protected_refusal", "protected-flow refusal", "protected-flow refusals"),
    ("auto_failed", "response AUTO could not send", "responses AUTO could not send"),
    ("evaluation_miss", "evaluation false positive", "evaluation false positives"),
    ("normal_false_positive", "detection on normal traffic (a false-positive run)",
     "detections on normal traffic (false-positive runs)"),
    ("planted_missed", "planted issue missed", "planted issues missed"),
    ("eval_missed", "planted issue an analyst evaluation missed",
     "planted issues analyst evaluations missed"),
    ("eval_false_positive", "analyst evaluation false positive",
     "analyst evaluation false positives"),
    ("eval_benign_threat", "benign case an analyst evaluation answered as a threat",
     "benign cases analyst evaluations answered as a threat"),
    ("eval_case_missed", "classification case a recording missed",
     "classification cases recordings missed"),
    ("ai_case_missed", "AI task case a recording missed", "AI task cases recordings missed"),
    ("answer_wrong", "AI answer said wrong", "AI answers said wrong"),
)
KIND_WORDS = {k: one for k, one, _many in KINDS}
#: B4's two techniques, in the failure log's words (modules/sdn/b4_eval.py `TECHNIQUES`).
B4_TECHNIQUES = {"baseline": "without tools", "tools": "with the trace tool"}
#: The protected set's guards end every refusal they word with their citation
#: (`protected.flow_refusal` "(B, C2379)", `control_plane.refusal` "(C2022)"), so an AUTO
#: failure carrying one is a protected-flow refusal.
PROTECTED_MARKS = ("C2379", "C2022")
#: Which write a protected-flow refusal refused, said first in its row's ``got`` (C2944):
#: AUTO's response (the SDN responses store), a person's press (the flow intent's refusal
#: records, by what was refused), and an AI call's answer whose use says the protected set
#: refused it, where no refusal record names the call (the ledger).
REFUSED_AUTO = "AUTO's response"
REFUSED_PERSON = "a person's {what}"
REFUSED_CALL = "an AI call's answer"
#: What every protected-flow refusal's row expected.
REFUSED_EXPECTED = ("no write that meets a protected flow class, a protected object or the "
                    "control channel")
#: The length the features that cut a reason for a call's use cut it to (`policy_intent.draft`
#: until C3014, and the model's own question or reason in `intent_words`, `heal_analysis` and
#: `policy_intent` still), and what the file says of a detail exactly that long.
USE_DETAIL_CUT = 200
USE_DETAIL_CUT_WORDS = (f"[{USE_DETAIL_CUT} characters: as long as the cut made when this "
                        "was recorded, so its end may be missing]")
#: What no store Mercury reads holds, said in each failure file and on the page.
NOT_RECORDED = ("a case recording's misses (nmas-sdn-cases, nmas-intent-cases, "
                "nmas-heal-cases, nmas-nl-cases and nmas-assistant-cases) are here from the "
                "release that began keeping each script's; one recorded before it is only in its "
                "own --out report, to attach beside this file. B3's false-positive runs and "
                "B4's analyst evaluations are here. A person's flow change or policy that the protected set refused is "
                "here from the release that began keeping a record of each one; a refusal "
                "made before it was kept nowhere, and is here only as its AI call where it "
                "made one")

#: The export's steps, as the manual's How it works page names them.
STEPS = (
    ("range", f"the network (one, or every network) and whole days in the viewer's zone, "
              f"From to To, at most {MAX_DAYS}: a longer range is refused, naming its length; "
              "nothing is read"),
    ("calls", "every AI call the ledger recorded in the range, one row each, with a total per "
              "day and per feature; the dollars the ledger's per call, summed by day "
              "from the rows read now, never carried forward"),
    ("failures", "from each network's own records: SDN detections dismissed, classifications "
                 "the check refused, responses AUTO could not send (a protected-flow refusal "
                 "named), each flow change, policy, response or re-apply of a person's that "
                 "the protected set refused (who, what was asked, each protected flow that "
                 "refused it), flow operations Verify failed and what their rollback "
                 "achieved, the "
                 "planted issues each analysis in the range missed, and its record of SDN "
                 "evaluation runs (each false positive a normal-traffic run found, each analyst "
                 "evaluation run that missed, kept a false positive or answered a benign case "
                 "as a threat, each classification case a recording missed); from the ledger, "
                 "evaluation false positives and policy answers the protected set refused "
                 "before a record of each was kept; and AI answers a person said were wrong, "
                 "with their review"),
    ("mask", "every text a row carries masked on the way out, as History masks what it draws"),
    ("file", f"CSV or JSON, its first lines the log, its range, its network, when it was made "
             f"and by whom; at most {MAX_ROWS} rows, the rest counted; nothing is written"),
)


def _masked(value):
    """*value* masked on the way out (`redact.redact_text`) when it is text; anything else as
    it is. Every string a row carries passes through here."""
    if isinstance(value, str) and value:
        from modules.redact import redact_text

        return redact_text(value)
    return value


def _masked_row(row: dict) -> dict:
    return {k: _masked(v) for k, v in row.items()}


def _now() -> float:
    return time.time()


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _instant(at) -> float:
    """An ISO UTC stamp (or an epoch) as an epoch, or None when it is neither."""
    if isinstance(at, (int, float)):
        return float(at)
    try:
        return datetime.datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


#: The zone a range's days are read in when its caller names none: UTC, as before C3485.
UTC = datetime.timezone.utc


def _day(at, tz=UTC) -> str:
    """*at*'s day in *tz* (a tzinfo; None, the host's own), "" when it is no instant."""
    t = _instant(at)
    return datetime.datetime.fromtimestamp(t, tz).date().isoformat() if t is not None else ""


def zone_words(tz) -> str:
    """The zone a range's days are read in, by name: "UTC", "America/Denver", or the host's own
    (C3485: History › Export reads its days in the viewer's zone)."""
    if tz is UTC:
        return "UTC"
    if tz is not None:
        return str(getattr(tz, "key", "") or tz)
    from modules import time_zones

    return time_zones.host_zone_name()


# ───────────────────────────────────────────────────────────────────────────── the choice

def parse_range(start: str, end: str, now: float = None, zone=UTC) -> dict:
    """The range asked: ``{"ok", "error", "start", "end", "days", "from_s", "to_s", "tz",
    "zone"}``, *start* and *end* whole days (``YYYY-MM-DD``) inclusive in *zone* (a tzinfo,
    UTC by default; None, the host's own), *from_s* and *to_s* the epochs it covers (*to_s*
    exclusive: each day's midnight in that zone, so a day of a clock change is 23 or 25
    hours), *zone* its name. None given: the last `DEFAULT_DAYS`, today included. A day that
    is no date, a From after its To, and a range past `MAX_DAYS` are refused, naming both."""
    today = datetime.datetime.fromtimestamp(_now() if now is None else now, zone).date()
    start, end = (start or "").strip(), (end or "").strip()
    out = {"ok": False, "error": "", "start": start, "end": end, "days": 0,
           "from_s": None, "to_s": None, "tz": zone, "zone": zone_words(zone)}
    try:
        b = datetime.date.fromisoformat(end) if end else today
    except ValueError:
        return dict(out, error=f"To {end[:20]!r} is not a day (YYYY-MM-DD)")
    try:
        a = (datetime.date.fromisoformat(start) if start
             else b - datetime.timedelta(days=DEFAULT_DAYS - 1))
    except ValueError:
        return dict(out, error=f"From {start[:20]!r} is not a day (YYYY-MM-DD)")
    out.update(start=a.isoformat(), end=b.isoformat())
    if a > b:
        return dict(out, error=f"From {a.isoformat()} is after To {b.isoformat()}")
    days = (b - a).days + 1
    if days > MAX_DAYS:
        return dict(out, days=days, error=(
            f"the range {a.isoformat()} to {b.isoformat()} is {days} days, and a log covers at "
            f"most {MAX_DAYS}: choose a shorter range, or download it in parts"))
    # A naive midnight is the host's own (`timestamp` reads it as local time, its clock
    # changes included); an aware one is its zone's.
    first = datetime.datetime.combine(a, datetime.time(0, 0), tzinfo=zone)
    after = datetime.datetime.combine(b + datetime.timedelta(days=1), datetime.time(0, 0),
                                      tzinfo=zone)
    return dict(out, ok=True, days=days, from_s=first.timestamp(), to_s=after.timestamp())


def networks() -> dict:
    """``{"names", "error"}``: every registered network, or why the registry is unreadable."""
    from modules.nsot import listref

    try:
        return {"names": list(listref.names()), "error": ""}
    except Exception as exc:                          # noqa: BLE001 (said)
        return {"names": [], "error": f"the networks could not be read ({type(exc).__name__}: "
                                      f"{exc})"}


def parse_network(text: str, default: str) -> dict:
    """``{"ok", "error", "network", "names"}``: *text* a network's name, `EVERY`, or "" (the
    page's network, *default*). A name no network has is refused, naming it."""
    known = networks()
    name = (text or "").strip() or default
    out = {"ok": False, "error": known["error"], "network": name, "names": known["names"]}
    if known["error"]:
        return out
    if name != EVERY and name not in known["names"]:
        return dict(out, error=f"there is no network named {name[:60]!r}")
    return dict(out, ok=True)


def _in(t, rng) -> bool:
    return t is not None and rng["from_s"] <= t < rng["to_s"]


def _slug(name: str) -> str:
    from modules.config import list_slug

    return list_slug(name) if name else ""


def call_network(row: dict) -> str:
    """The network a call's row names, as its folder name, or "": the row's own ``network``
    when it carries one (the gateway records the network a call names, sent or refused,
    C2942), else a background trigger's; a call that names none is the installation's own."""
    named = row.get("network") or (row.get("trigger") or {}).get("network") or ""
    return _slug(str(named)) if named else ""


def history_call_link(call_id: str) -> str:
    """The call's own row on History (its call filter, all time)."""
    return "/v2/history?" + urlencode({"call": call_id, "since": ""}) if call_id else ""


def _history_day_link(network: str, kind: str, day: str) -> str:
    return "/v2/history?" + urlencode({"list": network, "kind": kind, "on": day, "since": ""})


# ───────────────────────────────────────────────────────────────────────────── the calls

def outcome(row: dict, uses: list) -> str:
    """The `OUTCOMES` key of a call's *row*, *uses* its use rows oldest first: an answer the
    gateway passed and its feature then refused is refused by validation, as is an answer
    sent and not of its schema; a cap's refusal, a gate's (recorded before anything was sent)
    and anything else that did not answer (the provider's refusal, a model's refusal or cut,
    an exception) are told apart."""
    verdict = row.get("verdict") or ""
    last = (uses[-1].get("use") or "") if uses else ""
    if verdict == "joined":
        return "joined"
    if verdict == "ok":
        return "validation" if last.startswith("refused") else "ok"
    if verdict == "schema" and row.get("tokens"):
        return "validation"
    if verdict in CAP_VERDICTS:
        return "cap"
    if verdict in GATE_VERDICTS or verdict == "schema":
        return "gate"
    return "failed"


def _trigger(row: dict) -> tuple:
    """``(kind, by)``: what started the call and who or what: the person, the job, the run."""
    trig = row.get("trigger") or {}
    kind = trig.get("kind") or ""
    if kind == "person":
        return kind, str(trig.get("by") or row.get("actor") or "")
    if kind == "background":
        return kind, (f"job {trig.get('job') or '?'} ({trig.get('feature') or '?'}, finding "
                      f"{(trig.get('finding') or {}).get('kind') or '?'} "
                      f"{(trig.get('finding') or {}).get('id') or '?'})")
    if kind == "evaluation":
        return kind, f"run {trig.get('run') or '?'}"
    return "", str(row.get("actor") or "")


def _subject(row: dict) -> str:
    from modules.history_sources import subject_words

    return subject_words(row.get("subject"))


def _use_words(use: dict) -> str:
    """What became of a call's answer, from its use row: the feature's word and its detail,
    whole (C3014: the file keeps the whole reason; nothing here shortens it). A detail of
    exactly `USE_DETAIL_CUT` characters is as long as the cut some features made when they
    recorded it, so the file says its end may be missing rather than show a cut reason as a
    whole one."""
    detail = _use_detail(use)
    return (use.get("use") or "") + (f" ({detail})" if detail else "")


def _use_detail(use: dict) -> str:
    """A use row's detail, whole, saying so when it is as long as a recorded cut."""
    detail = use.get("detail") or ""
    return f"{detail} {USE_DETAIL_CUT_WORDS}" if len(detail) == USE_DETAIL_CUT else detail


def _call_row(row: dict, uses: list) -> dict:
    tokens = row.get("tokens") or {}
    kind, by = _trigger(row)
    key = outcome(row, uses)
    then = "; ".join(_use_words(u) for u in uses)
    return _masked_row({
        "at": row.get("at") or "", "day": _day(row.get("at")), "call": row.get("id") or "",
        "feature": row.get("feature") or "", "trigger": kind, "by": by,
        "network": call_network(row), "about": _subject(row), "model": row.get("model") or "",
        "prompt": row.get("prompt") or "",
        "tokens_in": int(tokens.get("input_tokens") or 0),
        "tokens_out": int(tokens.get("output_tokens") or 0),
        "cache_write": int(tokens.get("cache_creation_input_tokens") or 0),
        "cache_read": int(tokens.get("cache_read_input_tokens") or 0),
        "usd": float(row.get("cost_usd") or 0.0),
        "latency_s": row.get("latency_s") if row.get("latency_s") is not None else "",
        "verdict": row.get("verdict") or "", "outcome": OUTCOMES[key],
        "detail": row.get("detail") or "", "then": then,
        "link": history_call_link(row.get("joined") or row.get("id") or "")})


def _sums(rows: list) -> dict:
    out = {"calls": 0, "joined": 0, "usd": 0.0, "tokens_in": 0, "tokens_out": 0}
    out.update({k: 0 for k in OUTCOMES if k != "joined"})
    for r in rows:
        key = next(k for k, w in OUTCOMES.items() if w == r["outcome"])
        if key == "joined":
            out["joined"] += 1
            continue
        out["calls"] += 1
        out[key] += 1
        out["usd"] += r["usd"]
        out["tokens_in"] += r["tokens_in"]
        out["tokens_out"] += r["tokens_out"]
    return out


def _ledger() -> dict:
    """The ledger's calls and their use rows: ``{"state", "error", "rows", "uses"}``."""
    from modules.ai import calls

    got = calls.kept_all()
    if got["state"] == "unreadable":
        return {"state": "unreadable", "error": got.get("error") or "", "rows": [], "uses": {}}
    uses = {}
    for r in got.get("rows") or []:
        if "use_of" in r:
            uses.setdefault(r["use_of"], []).append(r)
    return {"state": got["state"], "error": "", "uses": uses,
            "rows": [r for r in got.get("rows") or [] if "use_of" not in r]}


def calls(network: str, start: str, end: str, now: float = None, ledger: dict = None,
          zone=UTC) -> dict:
    """The call and cost log of *network* (a name, or `EVERY`) from *start* to *end* (whole
    days in *zone*, `parse_range`): ``{"ok", "error", "errors", "range", "network", "rows",
    "cut", "by_day", "by_feature", "summary", "unattributed"}``. *rows* oldest first, at most
    `MAX_ROWS` (*cut* the number left out); *by_day* and *by_feature* each a row per day (in
    *zone*) or feature with its calls, dollars and outcomes, over every row in the range;
    *summary* the same over all of them. One network's log holds the calls whose row names it
    (`call_network`); *unattributed* counts the range's calls that name no network, in Every
    network's log only."""
    rng = parse_range(start, end, now, zone)
    base = {"ok": False, "error": rng["error"], "errors": [], "range": rng, "network": network,
            "rows": [], "cut": 0, "by_day": [], "by_feature": [], "summary": _sums([]),
            "unattributed": 0}
    if not rng["ok"]:
        return base
    got = ledger if ledger is not None else _ledger()
    if got["state"] == "unreadable":
        return dict(base, error=f"the record of AI calls could not be read: {got['error']}")
    want = "" if network == EVERY else _slug(network)
    picked, unattributed = [], 0
    for r in got["rows"]:
        if not _in(_instant(r.get("at")), rng):
            continue
        net = call_network(r)
        if want and net != want:
            unattributed += 0 if net else 1
            continue
        picked.append(r)
    # By time, the ledger's own order kept within a second (a stable sort of its append order).
    picked.sort(key=lambda r: _instant(r.get("at")))
    rows = [dict(_call_row(r, got["uses"].get(r.get("id")) or []), day=_day(r.get("at"), zone))
            for r in picked]

    def totals(key):
        groups = collections.OrderedDict()
        for r in sorted(rows, key=lambda r: r[key]):
            groups.setdefault(r[key], []).append(r)
        return [dict({key: k}, **_sums(v)) for k, v in groups.items()]

    by_day = totals("day")
    summary = _sums(rows)
    # The dollars by day (the range's zone), then the days summed: the ledger's figures,
    # never a running total.
    summary["usd"] = sum(d["usd"] for d in by_day)
    return dict(base, ok=True, rows=rows[:MAX_ROWS], cut=max(0, len(rows) - MAX_ROWS),
                by_day=by_day, by_feature=totals("feature"), summary=summary,
                unattributed=unattributed)


def calls_words(summary: dict) -> str:
    """The board's line: "412 calls · $0.38 · 3 refused by validation · …", its cost as money
    writes an exact amount (C4247: "$0.0120", never "$0.3800")."""
    from modules.money import exact_usd
    usd = summary["usd"]
    parts = [f"{summary['calls']} call{'' if summary['calls'] == 1 else 's'}",
             usd if isinstance(usd, str) else exact_usd(usd)]
    parts += [f"{summary[k]} {OUTCOMES[k]}" for k in ("validation", "cap", "gate", "failed")
              if summary.get(k)]
    if summary.get("joined"):
        parts.append(f"{summary['joined']} {'press' if summary['joined'] == 1 else 'presses'} "
                     "joined another's call")
    return " · ".join(parts)


# ───────────────────────────────────────────────────────────────────────────── the failures

def _failure(at, kind, network, what, *, reason="", who="", outcome="", case="", expected="",
             got="", link="", source="") -> dict:
    return _masked_row({"at": at or "", "day": _day(at), "kind": kind,
                        "kind_words": KIND_WORDS[kind], "network": network, "what": what,
                        "reason": reason, "who": who, "outcome": outcome, "case": case,
                        "expected": expected, "got": got, "record": link, "source": source})


def _detection_words(d: dict) -> str:
    d = d or {}
    head = d.get("title") or d.get("rule") or "a detection"
    where = f" on {d['dpid_hex']}" if d.get("dpid_hex") else ""
    return f"{head}{where}: {d.get('words')}" if d.get("words") else f"{head}{where}"


def _from_responses(network: str, rng: dict, ctx: dict) -> dict:
    """The network's pending responses: each dismissal, each classification the check refused,
    each response AUTO decided on and could not send. A dismissal says who and how they were
    verified (C3023, History's one form, `history_sources._who`)."""
    from modules.history_sources import _who
    from modules.sdn import loop

    got = loop.responses_record(network)
    if got["state"] == "unreadable":
        return {"rows": [], "errors": [f"{network}'s SDN responses could not be read: "
                                       f"{got['error']}"]}
    opened, out = {}, []
    link = "/v2/sdn/responses?" + urlencode({"list": network})
    for r in got["rows"]:
        kind, rid = r.get("kind"), r.get("id")
        if kind in ("proposed", "watching"):
            opened[rid] = r
        at = r.get("at")
        if not _in(_instant(at), rng):
            continue
        if kind == "dismissed":
            first = opened.get(rid) or {}
            out.append(_failure(at, "dismissed", network,
                                _detection_words(first.get("detection")),
                                reason=r.get("why") or "",
                                who=_who(r.get("actor") or "", r.get("actor_verified", "")),
                                outcome=f"dismissed ({rid})", link=link,
                                source="sdn_responses"))
        elif kind == "proposed" and r.get("refused_call"):
            out.append(_failure(at, "classification_refused", network,
                                _detection_words(r.get("detection")),
                                reason=r.get("classified") or "", who="the SDN loop",
                                outcome=f"proposed for a person to decide ({rid})",
                                got=f"AI call {r['refused_call']}",
                                link=history_call_link(r["refused_call"]),
                                source="sdn_responses"))
        if kind == "proposed" and r.get("auto_failed"):
            why = str(r["auto_failed"])
            marks = [m for m in PROTECTED_MARKS if m in why]
            out.append(_failure(at, "protected_refusal" if marks else "auto_failed", network,
                                _detection_words(r.get("detection")), reason=why,
                                who="AUTO", outcome=f"nothing sent; a person's ({rid})",
                                expected=REFUSED_EXPECTED if marks else "",
                                got=(f"{REFUSED_AUTO}: refused by the protected set "
                                     f"({', '.join(marks)})" if marks else ""),
                                link=link, source="sdn_responses"))
    return {"rows": out, "errors": []}


def _from_refusals(network: str, rng: dict, ctx: dict) -> dict:
    """Each press of the network's the protected set refused (C2944; the flow intent's
    refusal records, `flow_intent.record_refusal`): a person's flow change, policy, response
    or re-apply refused at its preview, its draft or its confirm, with who and how they were
    verified, what was asked, and each protected flow class, object or the control channel
    that refused it with its citation. Every record's AI call is noted (`ctx`), in the range
    or not, so the ledger's row for the same call is not a second one."""
    from modules.history_sources import _who, sdn_refused_by
    from modules.sdn import flow_intent

    got = flow_intent.refusals(network)
    if got["state"] == "unreadable":
        return {"rows": [], "errors": [f"{network}'s refusals by the protected set could not "
                                       f"be read: {got['error']}"]}
    out = []
    for r in got["rows"]:
        if r.get("call_id"):
            ctx.setdefault("refusal_calls", set()).add(r["call_id"])
        at = r.get("at")
        if not _in(_instant(at), rng):
            continue
        what = flow_intent.REFUSED_WHAT.get(r.get("what"), "flow change")
        kind = REFUSED_PERSON.format(what=what)
        stage = flow_intent.REFUSED_STAGE.get(r.get("stage"), "")
        switch = f" on {r['dpid_hex']}" if r.get("dpid_hex") else ""
        asked = "; ".join(r.get("asked") or [])
        call = r.get("call_id") or ""
        out.append(_failure(
            at, "protected_refusal", network,
            f"{kind[0].upper()}{kind[1:]}{switch}, refused {stage}".rstrip()
            + (f": {asked}" if asked else ""),
            reason=r.get("words") or "",
            who=_who(r.get("actor") or "", r.get("actor_verified") or ""),
            outcome=f"nothing sent; recorded ({r.get('id')})",
            case=(r.get("policy") or {}).get("id") or r.get("id") or "",
            expected=REFUSED_EXPECTED,
            got=f"{kind}: refused by {sdn_refused_by(r) or 'the protected set'}"
                + (f"; drafted by AI call {call}" if call else ""),
            link=(history_call_link(call) if call
                  else _history_day_link(network, "sdn", _day(at, rng.get("tz", UTC)))),
            source="sdn_refusals"))
    return {"rows": out, "errors": []}


def _rollback_words(op: dict) -> str:
    """What an operation's rollback achieved, from its own record."""
    rb = op.get("rollback") or {}
    if not rb.get("ran"):
        return "no rollback: nothing had landed"
    steps = rb.get("steps") or []
    sent = sum(1 for s in steps if s.get("state") == "sent")
    words = f"{sent} of {len(steps)} undo request{'' if len(steps) == 1 else 's'} sent"
    back = rb.get("read_back") or []
    if back:
        passed = sum(1 for c in back if c.get("state") == "pass")
        words += f", {passed} of {len(back)} read back as before"
    bad = [s.get("words") or s.get("role") or "" for s in steps if s.get("state") != "sent"]
    if bad:
        words += "; not undone: " + "; ".join(w for w in bad if w)
    return words + ("" if rb.get("ok") else "; the rollback did not restore the table")


def _from_operations(network: str, rng: dict, ctx: dict) -> dict:
    """The network's SDN flow operations that did not verify: Verify failed, or the controller
    refused a request; each with what its rollback achieved."""
    from modules.sdn import flow_intent

    got = flow_intent.operations(network)
    if got["state"] == "unreadable":
        return {"rows": [], "errors": [f"{network}'s SDN operations could not be read: "
                                       f"{got['error']}"]}
    out = []
    for op in got["rows"]:
        if op.get("outcome") not in ("rolled_back", "rollback_failed"):
            continue
        at = op.get("at")
        if not _in(_instant(at), rng):
            continue
        verify = op.get("verify") or {}
        kind = "verify_failed" if verify.get("ok") is False else "send_failed"
        response = op.get("response") or {}
        who = op.get("actor") or ""
        if op.get("mode") == "auto":
            who = f"{who} (AUTO)"
        out.append(_failure(at, kind, network,
                            f"{'; '.join(op.get('words') or []) or 'a flow operation'} on "
                            f"{op.get('dpid_hex') or '?'}",
                            reason=op.get("error") or "", who=who,
                            outcome=f"{(op.get('outcome') or '').replace('_', ' ')}: "
                                    f"{_rollback_words(op)}",
                            case=op.get("id") or "",
                            got=(response.get("detection") or {}).get("words") or "",
                            link=_history_day_link(network, "sdn", _day(at, rng.get("tz", UTC))),
                            source="sdn_operations"))
    return {"rows": out, "errors": []}


def _from_planted(network: str, rng: dict, ctx: dict) -> dict:
    """Each planted issue each of the network's SDN analyses in the range missed (B1's and the
    trace tool's, `analyst.sheets`, C2945): one row per issue per analysis."""
    from modules.sdn import analyst

    got = analyst.sheets(network, rng["from_s"], rng["to_s"])
    errors = ([f"{network}'s planted-issue sheets could not all be read: {got['error']}"]
              if got["state"] == "unreadable" else [])
    page = "/v2/sdn/flows?" + urlencode({"list": network}) + "#sdn-analyse"
    out = []
    for sheet in got["sheets"]:
        result = sheet["analysis"]
        tools = " (with the trace tool)" if result.get("technique") == "trace_tool" else ""
        # Each analysis's own record: its call on History (what it found, what was shown).
        link = history_call_link(result.get("call_id") or "") or page
        out += [_failure(result.get("at"), "planted_missed", network,
                         f"planted: {r.get('name')}", reason=r.get("why") or "",
                         who=result.get("actor") or "",
                         outcome=f"missed by analysis {result.get('id')}{tools}",
                         case=r.get("name") or "",
                         expected="found by evidence " + " ".join(r.get("evidence") or []),
                         got="missed", link=link, source="sdn_analyst")
                for r in sheet["rows"] if r.get("found") == "missed"]
    return {"rows": out, "errors": errors}


def _b4_case(row: dict) -> str:
    return (f"case {row.get('case')} ({row.get('role')}), "
            f"{B4_TECHNIQUES.get(row.get('technique'), row.get('technique'))}, run {row.get('n')}")


def _b4_rows(network: str, row: dict) -> list:
    """One B4 run's wrongs (`b4_eval.wrong_row`): its miss, each false-positive finding, and a
    benign case answered as a threat, each its own row."""
    who = f"run {row.get('run') or '?'} ({row.get('script')})"
    record = history_call_link((row.get("calls") or [""])[0])
    findings = row.get("findings") or []
    out = []
    if row.get("missed"):
        cited = "; ".join(f"{f.get('severity')}: {f.get('finding')}" for f in findings)
        out.append(_failure(row.get("at"), "eval_missed", network, _b4_case(row),
                            reason=row.get("name") or "", who=who,
                            outcome="counted as a miss in the run's report",
                            case=row.get("case") or "",
                            expected="found by evidence " + " ".join(row.get("issue") or []),
                            got=(f"not answered ({row['error']})" if row.get("error") else
                                 f"{W.counted(len(findings), 'finding')}, none citing it"
                                 + (f": {cited}" if cited else "")),
                            link=record, source="sdn_evaluations"))
    for f in findings:
        if f.get("judged") != "false_positive":
            continue
        out.append(_failure(row.get("at"), "eval_false_positive", network,
                            f"{_b4_case(row)}: {f.get('finding')}", reason=f.get("why") or "",
                            who=who, outcome="counted as a false positive in the run's report",
                            case=row.get("case") or "",
                            expected="a finding citing the planted issue or a fact the code "
                                     "measures as abnormal",
                            got=f"{f.get('severity')}, citing "
                                + " ".join(f.get("evidence") or []),
                            link=record, source="sdn_evaluations"))
    if row.get("threat_answered"):
        over = "; ".join(f"{f.get('severity')}: {f.get('finding')}" for f in findings)
        out.append(_failure(row.get("at"), "eval_benign_threat", network, _b4_case(row),
                            reason=row.get("name") or "", who=who,
                            outcome="counted as a benign run answered as a threat in the "
                                    "run's report (the pass rule's measure)",
                            case=row.get("case") or "",
                            # A case naming flows whose matches are disjoint (the Lab 9
                            # sitting's benign cases): the run set them against each other.
                            expected=("no finding above info citing both flows of a pair "
                                      "whose matches are disjoint: "
                                      + "; ".join(" and ".join(g) for g in row.get("disjoint")
                                                  or [])
                                      if row.get("false_conflicts") else
                                      "no finding of medium or above, past "
                                      + (", ".join(row.get("severities") or []) or "none")),
                            got=over, link=record, source="sdn_evaluations"))
    return out


def _one_of(values) -> str:
    values = [str(v) for v in (values if isinstance(values, (list, tuple)) else [values])]
    return " or ".join(values) if values else "none"


def _case_expectation(expect: dict) -> str:
    """A classify_threat case's expectation (its case file's ``expect``) in words: whether a
    threat is found, its kind, severity and action, the source or flow it acts on, and the
    evidence a citation must come from; ``any_of``'s alternatives each whole, joined by or."""
    expect = expect or {}
    if expect.get("any_of"):
        return " or ".join(f"({_case_expectation(alt)})" for alt in expect["any_of"])
    parts = [f"threat_detected {expect.get('threat_detected')}",
             f"threat_type {_one_of(expect.get('threat_type') or [])}",
             f"severity {_one_of(expect.get('severity') or [])}",
             f"action {_one_of(expect.get('action_id') or [])}"]
    if expect.get("source"):
        parts.append(f"source {expect['source']}")
    if expect.get("flow"):
        parts.append(f"flow {expect['flow']}")
    cites = list(expect.get("cites_any") or [])
    if cites:
        parts.append(f"citing one of the {len(cites)} evidence ids the detection rests on "
                     f"({', '.join(cites[:2])}{', ...' if len(cites) > 2 else ''})")
    return "; ".join(parts)


def _case_got(row: dict) -> str:
    """What a missed case's run got, in words: the outcome, and an answer's threat, kind,
    severity, action, source or flow, its citations and its reasoning."""
    outcome = row.get("outcome") or "?"
    if outcome != "answer":
        detail = row.get("detail") or ""
        return outcome + (f" ({detail})" if detail else "")
    a, params = row.get("answer") or {}, row.get("params") or {}
    parts = [f"threat_detected {a.get('threat_detected')}", f"threat_type {a.get('threat_type')}",
             f"severity {a.get('severity')}", f"action {row.get('action')}"]
    if params.get("source"):
        parts.append(f"source {params['source']}")
    flow = (a.get("parameters") or {}).get("flow")
    if flow:
        parts.append(f"flow {flow}")
    refs = list(a.get("evidence_refs") or [])
    parts.append(f"citing {', '.join(refs[:3])}{', ...' if len(refs) > 3 else ''}"
                 if refs else "citing nothing")
    if a.get("reasoning"):
        parts.append(f"reasoning: {a['reasoning']}")
    return "; ".join(parts)


def _sdn_case_row(network: str, row: dict) -> dict:
    """One run of one classify_threat case a recording missed (`scripts/nmas-sdn-cases`'
    `keep`, C2954): its case, the case file's expectation, what was got, the judge's misses,
    the run's id and who, linking its call where it made one."""
    stem = str(row.get("case_file") or "").rsplit("/", 1)[-1].rsplit(".", 1)[0] or "?"
    batch = f", batch {row['batch_id']}" if row.get("batch_id") else ""
    return _failure(row.get("at"), "eval_case_missed", network,
                    f"case {row.get('case')} ({stem}), run {row.get('n')}",
                    reason="; ".join(row.get("misses") or []),
                    who=f"run {row.get('run_id')} ({row.get('actor')})",
                    outcome=f"counted as a miss in the recording's report ({row.get('prompt')}"
                            f"{batch})",
                    case=row.get("case") or "", expected=_case_expectation(row.get("expect")),
                    got=_case_got(row), link=history_call_link(row.get("call_id") or ""),
                    source="sdn_evaluations")


def _ai_case_row(network: str, row: dict) -> dict:
    """One run of one case of another AI task's recording that missed (`nmas-intent-cases`,
    `nmas-heal-cases`, `nmas-nl-cases`, `nmas-assistant-cases`; C2954): its script, case and
    run, the case file's expectation and what was got, each cut to a line, the judge's misses,
    the run's id and who, linking its call where it made one."""
    from modules.sdn import evaluations

    stem = str(row.get("case_file") or "").rsplit("/", 1)[-1].rsplit(".", 1)[0] or "?"
    batch = f", batch {row['batch_id']}" if row.get("batch_id") else ""
    return _failure(row.get("at"), "ai_case_missed", network,
                    f"{row.get('script')}: case {row.get('case')} ({stem}), "
                    f"run {row.get('n')}",
                    reason="; ".join(row.get("misses") or []),
                    who=f"run {row.get('run_id')} ({row.get('actor')})",
                    outcome=f"counted as a miss in the recording's report ({row.get('prompt')}"
                            f"{batch})",
                    case=row.get("case") or "",
                    expected=evaluations.got_words(row.get("expect")),
                    got=(f"{row['outcome']}: " if row.get("outcome") else "")
                        + str(row.get("got") or ""),
                    link=history_call_link(row.get("call_id") or ""),
                    source="sdn_evaluations")


def _from_evaluation_runs(network: str, rng: dict, ctx: dict) -> dict:
    """The network's record of SDN evaluation runs (modules/sdn/evaluations.py): each false
    positive a normal-traffic run found (B3, C2946), each B4 run that missed, kept a false
    positive or answered a benign case as a threat (C2943), and each run of each
    classify_threat case a recording missed (C2954)."""
    from modules.sdn import evaluations

    got = evaluations.read(network)
    if got["state"] == "unreadable":
        return {"rows": [], "errors": [f"{network}'s record of SDN evaluation runs could not "
                                       f"be read: {got['error']}"]}
    out = []
    for r in got["rows"]:
        if not _in(_instant(r.get("at")), rng):
            continue
        if r.get("script") == evaluations.FALSE_POSITIVES and r.get("kind") == "false_positive":
            d = r.get("detection") or {}
            port = f" port {d['port']}" if d.get("port") not in (None, "") else ""
            out.append(_failure(r.get("at"), "normal_false_positive", network,
                                f"{d.get('rule')} on {d.get('switch')}{port}"
                                + (f" from {d['source']}" if d.get("source") else ""),
                                reason=d.get("words") or "",
                                who=f"run {r.get('run_id')} ({r.get('run')})",
                                outcome=d.get("done") or "",
                                case=f"{r.get('run')} pass {d.get('pass')} at {d.get('at')}",
                                expected="no detection: the traffic was declared normal",
                                got=f"{d.get('rule')}: {d.get('measured')} against "
                                    f"{d.get('threshold')}; evidence {d.get('evidence')}",
                                source="sdn_evaluations"))
        elif r.get("script") == evaluations.B4_EVAL and r.get("kind") == "case_run":
            out += _b4_rows(network, r)
        elif r.get("script") == evaluations.SDN_CASES and r.get("kind") == "case_missed":
            out.append(_sdn_case_row(network, r))
        elif r.get("script") in evaluations.AI_CASES and r.get("kind") == "case_missed":
            out.append(_ai_case_row(network, r))
    return {"rows": out, "errors": []}


def _from_evaluations(network: str, rng: dict, ctx: dict) -> dict:
    """The ledger's evaluation calls that classified a collection no rule fired on as a threat
    (`closed_loop.prepare_collection`'s subject): a false positive, by the evaluation's own
    definition. Ledger-wide: read once, for the first network asked (`ctx`)."""
    if ctx.get("evaluations_read"):
        return {"rows": [], "errors": []}
    ctx["evaluations_read"] = True
    led = ctx["ledger"]
    if led["state"] == "unreadable":
        return {"rows": [], "errors": []}      # said once, by the call log's read
    want = ctx["want"]
    out = []
    for r in led["rows"]:
        if (r.get("subject") or {}).get("kind") != "sdn_collection" or r.get("verdict") != "ok":
            continue
        o = r.get("output") or {}
        if not o.get("threat_detected") or not _in(_instant(r.get("at")), rng):
            continue
        net = call_network(r)
        if want and net != want:
            continue
        _kind, by = _trigger(r)
        out.append(_failure(r.get("at"), "evaluation_miss", net,
                            f"normal traffic collected {(r.get('subject') or {}).get('id') or '?'}",
                            reason=str(o.get("reasoning") or ""), who=by,
                            outcome="a threat found where no rule fired",
                            case=str((r.get("subject") or {}).get("id") or ""),
                            expected="no threat (no rule fired on this collection)",
                            got=f"{o.get('threat_type') or 'a threat'}, severity "
                                f"{o.get('severity') or '?'}",
                            link=history_call_link(r.get("id") or ""), source="ai_calls"))
    return {"rows": out, "errors": []}


def _from_refused_calls(network: str, rng: dict, ctx: dict) -> dict:
    """The ledger's SDN policy calls whose answer the protected set refused, by the call's
    use row ("refused by validation", its detail opening with the check's own words,
    `policy_intent.PROTECTED_LEAD`): the only record of such a refusal made before refusal
    records were kept (C2944). A call a refusal record names is that record's row, never a
    second one (`failures` drops it, once every network's records are read). Ledger-wide:
    read once, for the first network asked (`ctx`)."""
    if ctx.get("refused_calls_read"):
        return {"rows": [], "errors": []}
    ctx["refused_calls_read"] = True
    led = ctx["ledger"]
    if led["state"] == "unreadable":
        return {"rows": [], "errors": []}      # said once, by the call log's read
    from modules.sdn import policy_intent

    want, out = ctx["want"], []
    for r in led["rows"]:
        if r.get("feature") != policy_intent.FEATURE or not _in(_instant(r.get("at")), rng):
            continue
        uses = led["uses"].get(r.get("id")) or []
        last = uses[-1] if uses else {}
        if not str(last.get("use") or "").startswith("refused") \
                or not str(last.get("detail") or "").startswith(policy_intent.PROTECTED_LEAD):
            continue
        net = call_network(r)
        if want and net != want:
            continue
        _kind, by = _trigger(r)
        out.append(_failure(r.get("at"), "protected_refusal", net,
                            f"{REFUSED_CALL[0].upper()}{REFUSED_CALL[1:]}, "
                            f"{last.get('use')}: an SDN policy drafted for "
                            f"{(r.get('subject') or {}).get('id') or net or 'no named network'}",
                            reason=_use_detail(last),
                            who=by,
                            outcome="nothing sent; kept only as the call's use: it was made "
                                    "before a refusal was a record of its own",
                            case=r.get("id") or "", expected=REFUSED_EXPECTED,
                            got=f"{REFUSED_CALL}: refused by the protected set, in the "
                                "words its use recorded",
                            link=history_call_link(r.get("id") or ""), source="ai_calls"))
    return {"rows": out, "errors": []}


def _from_feedback(network: str, rng: dict, ctx: dict) -> dict:
    """Each AI answer a person said was wrong, and what its review did. Installation-wide:
    read once (`ctx`); a call's network from its row in the ledger."""
    if ctx.get("feedback_read"):
        return {"rows": [], "errors": []}
    ctx["feedback_read"] = True
    from modules.ai import feedback

    got = feedback.read()
    if got["state"] == "unreadable":
        return {"rows": [], "errors": [f"the answers said right or wrong could not be read: "
                                       f"{got['error']}"]}
    by_id = {r.get("id"): r for r in ctx["ledger"]["rows"]}
    reviews = {}
    for r in got["rows"]:
        if r.get("kind") == "review" and r.get("of") and r["of"] not in reviews:
            reviews[r["of"]] = r
    want, out = ctx["want"], []
    for v in got["rows"]:
        if v.get("kind") != "verdict" or v.get("verdict") != feedback.NO:
            continue
        if not _in(_instant(v.get("at")), rng):
            continue
        net = call_network(by_id.get(v.get("call_id")) or {})
        if want and net != want:
            continue
        rev = reviews.get(v.get("id"))
        did = (f"{rev.get('outcome')} by {rev.get('actor') or '?'} at {rev.get('at') or '?'}"
               + (f": {rev['reason']}" if rev.get("reason") else "")) if rev else "to review"
        out.append(_failure(v.get("at"), "answer_wrong", net,
                            f"{feedback.FEATURES.get(v.get('task'), v.get('task') or 'a task')}"
                            f": {feedback.KINDS.get(v.get('why'), v.get('why') or '')}",
                            reason=v.get("words") or "", who=v.get("actor") or "",
                            outcome=did, case=v.get("call_id") or "",
                            link=history_call_link(v.get("call_id") or ""),
                            source="ai_feedback"))
    return {"rows": out, "errors": []}


#: Every source of the failure log: (its name, its reader ``fn(network, range, ctx)``). A
#: network's own store is read per network; the ledger's and the feedback's once, attributed
#: by the call's network.
FAILURE_SOURCES = (
    ("sdn_responses", _from_responses),
    ("sdn_refusals", _from_refusals),
    ("sdn_operations", _from_operations),
    ("sdn_analyst", _from_planted),
    ("sdn_evaluations", _from_evaluation_runs),
    ("ai_calls", _from_evaluations),
    ("ai_calls", _from_refused_calls),
    ("ai_feedback", _from_feedback),
)


def failures(network: str, start: str, end: str, now: float = None,
             ledger: dict = None, zone=UTC) -> dict:
    """The false-positive and failure log of *network* (a name, or `EVERY`) from *start* to
    *end*: ``{"ok", "error", "errors", "range", "network", "rows", "cut", "counts",
    "reasons"}``. *rows* oldest first, at most `MAX_ROWS`; *counts* ``[(kind, words, n)]`` in
    `KINDS`' order over every row; *reasons* the dismissals' reasons, most given first. A
    store that cannot be read is in *errors*, never a shorter log said whole. The days are
    *zone*'s (`parse_range`), each row's own day among them."""
    rng = parse_range(start, end, now, zone)
    base = {"ok": False, "error": rng["error"], "errors": [], "range": rng, "network": network,
            "rows": [], "cut": 0, "counts": [(k, many, 0) for k, _one, many in KINDS],
            "reasons": []}
    if not rng["ok"]:
        return base
    names = [network]
    if network == EVERY:
        known = networks()
        if known["error"]:
            return dict(base, error=known["error"])
        names = known["names"]
    led = ledger if ledger is not None else _ledger()
    ctx = {"ledger": led, "want": "" if network == EVERY else _slug(network)}
    rows, errors = [], []
    if led["state"] == "unreadable":
        errors.append(f"the record of AI calls could not be read: {led['error']}")
    for name in names:
        for source, read in FAILURE_SOURCES:
            try:
                got = read(name, rng, ctx)
            except Exception as exc:                  # noqa: BLE001 (said, never a shorter log)
                log.error("history export: %s on %s raised %s", source, name, exc)
                got = {"rows": [], "errors": [f"{source} on {name} could not be read "
                                              f"({type(exc).__name__}: {exc})"]}
            rows += got["rows"]
            errors += got["errors"]
    # A refused call a refusal record names is that record's row (`_from_refused_calls`).
    named = ctx.get("refusal_calls") or set()
    rows = [r for r in rows if not (r["kind"] == "protected_refusal"
                                    and r["source"] == "ai_calls" and r["case"] in named)]
    # By time; within a second each source's own order (a stable sort). Each row's day is
    # the range's zone's (C3485).
    rows = [dict(r, day=_day(r["at"], zone)) if "day" in r else r for r in rows]
    rows.sort(key=lambda r: _instant(r["at"]) or 0.0)
    n = collections.Counter(r["kind"] for r in rows)
    reasons = collections.Counter(r["reason"] for r in rows if r["kind"] == "dismissed"
                                  and r["reason"])
    return dict(base, ok=True, errors=[_masked(e) for e in errors], rows=rows[:MAX_ROWS],
                cut=max(0, len(rows) - MAX_ROWS),
                counts=[(k, one if n[k] == 1 else many, n[k]) for k, one, many in KINDS],
                reasons=reasons.most_common())


def failures_words(got: dict) -> str:
    """The board's line: "9 SDN detections dismissed (6 "normal traffic") · …", the kinds
    with none left out; "" when there is none."""
    parts = []
    for kind, words, count in got["counts"]:
        if not count:
            continue
        part = f"{count} {words}"
        if kind == "dismissed" and got["reasons"] and got["reasons"][0][1] > 1:
            reason, times = got["reasons"][0]
            part += f" ({times} “{reason[:60]}”)"
        parts.append(part)
    return " · ".join(parts)


# ───────────────────────────────────────────────────────────────────────────── the files

CALL_COLUMNS = ("at", "day", "call", "feature", "trigger", "by", "network", "about", "model",
                "prompt", "tokens_in", "tokens_out", "cache_write", "cache_read", "usd",
                "latency_s", "verdict", "outcome", "detail", "then", "link")
TOTAL_COLUMNS = ("calls", "usd", "ok", "validation", "cap", "gate", "failed", "joined",
                 "tokens_in", "tokens_out")
FAILURE_COLUMNS = ("at", "kind", "kind_words", "network", "what", "reason", "who", "outcome",
                   "case", "expected", "got", "record", "source")
AMOUNTS = ("the ledger's own cost per call in US dollars (the provider bills), summed by "
           "day (the range's zone) from the rows read now; never carried forward from an "
           "earlier total")
TITLES = {"calls": "Mercury: AI calls and cost", "failures": "Mercury: false positives and "
          "failures"}


def _network_words(network: str) -> str:
    return "every network" if network == EVERY else network


#: What every file says of the people in it (board E2a, the operator, 2026-11-11): a file
#: leaves the host, so it names each person as the screens do, and the identity stays in
#: Mercury's own records.
PEOPLE = ("people are named by their display name; the full verified identity of each is in "
          "Mercury's own records, not in this file")


def _people(value):
    """A cell as the file writes it: a text with each person named by display name
    (`display_names.people`); a number or an empty cell as it is."""
    from modules import display_names

    return display_names.people(value) if isinstance(value, str) else value


def _rows(got: dict) -> list:
    """The log's rows as the file writes them: every text cell through `_people`."""
    return [{k: _people(v) for k, v in r.items()} for r in got["rows"]]


def header(kind: str, got: dict, *, by: str, now: float = None) -> list:
    """The first lines every file opens with, ``[(label, value...)]``: the log, its range, its
    network, when it was made and by whom, what its amounts are (the call log), what is not
    recorded (the failure log), and any store it could not read."""
    rng = got["range"]
    lines = [("log", TITLES[kind]),
             ("range", rng["start"], rng["end"],
              f"{rng['days']} whole days in {rng.get('zone', 'UTC')}, inclusive"),
             ("network", _network_words(got["network"])),
             ("made", _iso(_now() if now is None else now), "by", _people(by) or "unknown"),
             ("people", PEOPLE)]
    if kind == "calls":
        lines.append(("amounts", AMOUNTS_WITHHELD if got.get("amounts_withheld") else AMOUNTS))
        lines.append(("in the range", calls_words(got["summary"])))
        if got["unattributed"]:
            lines.append(("not in this network's log", f"{got['unattributed']} calls in the "
                          "range name no network (the installation's own, or recorded before "
                          "2026-11-10): they are in Every network's log"))
    else:
        lines.append(("in the range", failures_words(got) or "nothing"))
        lines.append(("not recorded", NOT_RECORDED))
    for e in got["errors"]:
        lines.append(("could not read", e))
    if got["cut"]:
        lines.append(("rows left out", f"{got['cut']} past the first {MAX_ROWS}; the totals "
                      "count every row in the range"))
    return lines


def _cell(value):
    """A CSV cell: a number as it is; text that a spreadsheet would read as a formula kept as
    text (a leading apostrophe)."""
    if isinstance(value, float):
        return f"{value:.6f}"
    text = str(value if value is not None else "")
    return "'" + text if text[:1] in ("=", "+", "@", "\t", "\r") else text


def to_csv(kind: str, got: dict, *, by: str, now: float = None) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    for line in header(kind, got, by=by, now=now):
        w.writerow(["# " + line[0]] + [_cell(v) for v in line[1:]])
    columns = CALL_COLUMNS if kind == "calls" else FAILURE_COLUMNS
    w.writerow(columns)
    for r in _rows(got):
        w.writerow([_cell(r[c]) for c in columns])
    if kind == "calls":
        for key, words in (("day", f"by day ({got['range'].get('zone', 'UTC')})"),
                           ("feature", "by feature")):
            w.writerow([])
            w.writerow([f"# totals {words}"])
            w.writerow((key,) + TOTAL_COLUMNS)
            for t in got[f"by_{key}"]:
                w.writerow([_cell(t[key])] + [_cell(t[c]) for c in TOTAL_COLUMNS])
            w.writerow(["# all"] + [_cell(got["summary"][c]) for c in TOTAL_COLUMNS])
    return buf.getvalue()


def to_json(kind: str, got: dict, *, by: str, now: float = None) -> str:
    rng = got["range"]
    lines = header(kind, got, by=by, now=now)
    doc = {"log": TITLES[kind], "range": {"from": rng["start"], "to": rng["end"],
                                          "days": rng["days"],
                                          "days_are": f"{rng.get('zone', 'UTC')}, inclusive"},
           "network": _network_words(got["network"]),
           "made_at": lines[3][1], "made_by": lines[3][3], "people": PEOPLE}
    if kind == "calls":
        doc.update(amounts=AMOUNTS_WITHHELD if got.get("amounts_withheld") else AMOUNTS,
                   summary=got["summary"], unattributed=got["unattributed"])
    else:
        doc.update(counts={k: n for k, _w, n in got["counts"]}, not_recorded=NOT_RECORDED)
    doc.update(errors=got["errors"], rows_left_out=got["cut"], max_rows=MAX_ROWS,
               rows=_rows(got))
    if kind == "calls":
        doc.update(by_day=got["by_day"], by_feature=got["by_feature"])
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


#: What the call log's amounts line says when the viewer does not see them (C4605).
AMOUNTS_WITHHELD = ("withheld: this network shows its AI amounts to admins only (its "
                    "Settings card's AI: amounts to admins only), and the file's maker holds "
                    "no admin right; every other column is as the log keeps it")


def amounts_seen(network: str, viewer: str) -> bool:
    """Whether *viewer* sees the AI amounts of *network*'s file (`ai.amounts.seen`, C4605: a
    download is drawn for a person as the screens are); for every network, only when they see
    every network's. Unreadable is unseen, as the screens' hook fails closed."""
    from modules.ai import amounts

    try:
        if network != EVERY:
            return amounts.seen(network, viewer)
        names = networks()
        return not names["error"] and all(amounts.seen(n, viewer) for n in names["names"])
    except Exception:                                 # noqa: BLE001 - said, and fails closed
        log.warning("history export: who sees AI amounts could not be read: withheld",
                    exc_info=True)
        return False


def _withheld(got: dict) -> dict:
    """The call log *got* with every amount replaced by `amounts.HIDDEN`: each row's, each
    day's and feature's total, and the summary's."""
    from modules.ai.amounts import HIDDEN

    def each(rows):
        return [dict(r, usd=HIDDEN) for r in rows]
    return dict(got, rows=each(got["rows"]), by_day=each(got["by_day"]),
                by_feature=each(got["by_feature"]), summary=dict(got["summary"], usd=HIDDEN),
                amounts_withheld=True)


def download(kind: str, fmt: str, network: str, start: str, end: str, *, by: str,
             default: str, now: float = None, zone=UTC, viewer: str = None) -> dict:
    """One file: ``{"ok", "error", "body", "mime", "filename"}``. A kind or format it does not
    make, a network no one has, or a range it refuses is an error naming it; nothing is
    written either way. *viewer* (the identity the file is made for; *by* by default) decides
    whether its AI amounts are in it (`amounts_seen`, C4605): withheld, each is
    `amounts.HIDDEN` and the file says why, as the screens draw them."""
    if kind not in TITLES:
        return {"ok": False, "error": f"no log {kind[:20]!r}: the logs are calls and failures"}
    if fmt not in ("csv", "json"):
        return {"ok": False, "error": f"no file as {fmt[:20]!r}: a log downloads as csv or json"}
    net = parse_network(network, default)
    if not net["ok"]:
        return {"ok": False, "error": net["error"]}
    got = (calls if kind == "calls" else failures)(net["network"], start, end, now=now,
                                                   zone=zone)
    if not got["ok"]:
        return {"ok": False, "error": got["error"]}
    seen = amounts_seen(net["network"], by if viewer is None else viewer)
    if not seen and kind == "calls":
        got = _withheld(got)
    body = (to_csv if fmt == "csv" else to_json)(kind, got, by=by, now=now)
    if not seen:
        # An amount in words (a refusal's "$15.00 cap"), as the screens' hook hides it.
        from modules.ai import amounts
        body = amounts.hide(body)[0]
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_"
                   for ch in _network_words(net["network"]))
    rng = got["range"]
    return {"ok": True, "error": "", "body": body,
            "mime": "text/csv" if fmt == "csv" else "application/json",
            "filename": f"mercury-{'ai-calls' if kind == 'calls' else 'failures'}-{safe}-"
                        f"{rng['start']}-to-{rng['end']}.{fmt}"}


# ───────────────────────────────────────────────────────────────────────────── the page

def view(network: str, start: str, end: str, *, default: str, now: float = None,
         zone=UTC) -> dict:
    """What History › Export draws: ``{"network", "names", "first_day", "last_day", "days",
    "error", "calls", "failures", "fail_counts", "not_recorded", "errors", "empty",
    "max_days", "unattributed"}``.
    *calls* and *failures* the board's two lines; *fail_counts* ``[(words, n)]``, every kind;
    *empty* when the range holds nothing of either. A choice refused is said, and nothing is
    read for it."""
    net = parse_network(network, default)
    rng = parse_range(start, end, now, zone)
    # The range's days by names of their own: a key is judged drawn by its name across
    # History's templates (tests/v2_context.py), and `start` and `end` are the Query pages'.
    # *day_zone* names the zone they are read in (C3485: the viewer's).
    out = {"network": net["network"], "names": net["names"], "first_day": rng["start"],
           "last_day": rng["end"], "days": rng["days"], "error": net["error"] or rng["error"],
           "calls": "", "failures": "", "fail_counts": [], "not_recorded": NOT_RECORDED,
           "errors": [], "empty": False, "max_days": MAX_DAYS, "unattributed": 0,
           "day_zone": rng["zone"]}
    if out["error"]:
        return out
    led = _ledger()
    c = calls(net["network"], rng["start"], rng["end"], now=now, ledger=led, zone=zone)
    f = failures(net["network"], rng["start"], rng["end"], now=now, ledger=led, zone=zone)
    out.update(calls=calls_words(c["summary"]) if c["ok"] else "",
               failures=failures_words(f) if f["ok"] else "",
               fail_counts=[(words, n) for _k, words, n in f["counts"]],
               errors=[e for e in [c["error"], f["error"]] + f["errors"] if e],
               unattributed=c["unattributed"],
               empty=c["ok"] and f["ok"] and not c["summary"]["calls"]
               and not c["summary"]["joined"] and not f["rows"])
    return out
