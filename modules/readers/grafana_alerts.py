"""The Grafana alert reader: the first reader job (modules/reader_job.py).

What it stores is what Grafana SAID, from four endpoints, each named on the
result (rule 4): the rules' configuration (the ruler), their evaluated state
(the rules view), the instances being alerted on (the Alertmanager) and the
silences on them (the Alertmanager's silence list). It
decides nothing about what a person should do; Needs attention does that
from the cache (rule 1). The rules this reader keeps, in addition to the
pattern's, each from a finding on 2026-09-28:

- **Condition, no-data and error are three kinds, never one "firing".** C165
  compared condition-firing against all instances, and two DatasourceNoData
  instances made "0 against 2" read as a disagreement. A rule whose query
  returns nothing is not a rule whose condition holds, and a rule that
  cannot evaluate is neither.

- **But a rule whose no data IS its fault fires on it** (C2174; the operator,
  2026-10-29: heartbeat and telemetry alerts fired as "Alerting (NoData)",
  were read as no data, and got no evidence pack). The property is the rule's
  own, as Grafana states it: its no-data state is ``Alerting``
  (`no_data_is_fault`), the rule's author having told Grafana that a query
  returning nothing is the alert. Both generators set it, with a heartbeat or
  stream query that returns no series when the device falls silent
  (`scripts/nmas-heartbeat-rules`, `scripts/nmas-telemetry-rules`); no
  hand-built rule in the capture does (OK or NoData). Grafana carries it into
  the state it reports: "Alerting (NoData)" is the state it gives, on no
  data, only to such a rule (`alerting_on_no_data`; OK gives "Normal
  (NoData)", NoData gives "NoData"). Such an instance is the reader's
  ``condition`` kind, with its state words kept, and says what is absent
  (``absence``: "no heartbeat received for 750 s from edge1", from the rule's
  own query window). Every other rule's no data stays ``no_data``.

- **A rule in no-data is shown, not only its firing instances.** Two of the
  seven hand-built rules read no-data for days while the network was healthy
  (C166, C168), and nothing outside Grafana saw it. `rules[].health` carries
  `nodata` and `error` for every rule, whether or not any instance fires.

- **Which device: from a LABEL, from the LINE, or from an ADDRESS, and the
  reader says which** (8.6's constraint; the operator's "one definition of
  which device"). A heartbeat rule is generated per device, so its `device`
  label is the generator's claim. The syslog rule extracts the device from
  the message with `ORIGIN_ID_PATTERN`, the one definition, and the reader
  records whether the rule's pattern IS that definition: C166's first fix
  captured the IOS sequence number as the device (labels 1396, 167...).
  An SNMP rule carries the polled `instance` address, which the reader
  stores as an address, never a guessed name; a consumer resolves it
  against the inventory and says when it cannot.

- **An instance is the rule, its label fingerprint and `startsAt`** (8.6), so
  a re-fire after a resolve is a new instance. The reader keeps `active_at`
  (when the condition first held), `starts_at` (when it began alerting) and
  the rule's `for` and `window_seconds`, because the ONSET, not `startsAt`,
  is what groups one outage into one incident (per-device windows fire one
  Loki outage up to 536 s apart).

- **Grafana's own evaluator is watched.** Every rule reading `ok` proves
  nothing if the evaluator stopped: a group whose last evaluation is older
  than three of its intervals at the time of the read is listed in
  `stalled_groups`.

- **Completeness is judged from Grafana's own counts** (rule 5): a group
  whose totals count more rules than it lists, or a rule whose totals count
  more instances than it lists, is a partial answer, and the read is refused.

- **A silenced alert stays a row, and says who silenced it and until when**
  (the operator, 2026-09-30). The Alertmanager's alert list carries only
  the silence's id (`status.silencedBy`), so the reader also reads the
  silence list (`api/v2/silences`) and puts, on each silenced instance, the
  silence's author, end, comment and state. An id the list does not hold
  is kept and said to be unresolved, never dropped. Measured on Grafana
  13.2.0: an Editor can silence in every folder (the role grants
  `alert.silences:create` on `folders:*`), so a silence set in Grafana is
  normal, and the app's job is to show it, never to hide the alert.

History (`api/v1/rules/history`) is NOT read here: it is capped at 100 rows
and a claim about all time needs a window that covers all time (rule 6).
It is 8.6's, read uncapped by splitting the window. What this reader DOES
keep of history (the operator, 2026-10-26): its after-store step records
every transition each read shows into Mercury's alert history
(`modules/alert_history.py`), and the value carries the normal instances
whose state began within the last hour (`recently_normal`), each a resolve
timed by Grafana. Grafana's own past (its alert annotations; this Grafana's
`api/v1/rules/history` answered HTTP 500 on 2026-10-26) is read once by the backfill,
`modules/alert_backfill.py` (History's Read Grafana's past in).

**A change to a rule made in Grafana is recorded** (C1886; the operator, 2026-10-27). The
value keeps each rule's definition as the ruler holds it (`rule_definitions`: its version,
a hash of its definition, who Grafana says saved it and when, and a short digest of its parts),
and the after-store step records each rule added, changed or removed against the last recorded
state (`modules/alert_rule_changes.py`), drawn in History. A ruler that did not hold every rule
the rules view lists is a partial answer for this (`rule_definitions_complete`), and nothing
is recorded from it.

**A lost telemetry stream's past, from Mercury's own records** (the fix-it path's first step:
MERCURY_CHARTER, "The fix-it path"). While a lost-stream alert fires, the value also carries
``streams`` (`lost_streams`, `modules/heal/seen_before.py`): for each such device, whether the
same loss was seen before, how it ended and how long that held, and Mercury's diagnosis of
this loss. It is Mercury's records read beside Grafana's answer, as ``bands`` is Prometheus's:
read in the job so that Needs attention, which builds its rows from this value on every page
request, searches nothing. A store it could not read is said in the value, never raised: the
read of Grafana does not fail for it.
"""

import logging
import re
import time

from modules import reader_job
from modules.alert_bands import value_expr

log = logging.getLogger(__name__)

RULER = "api/ruler/grafana/api/v1/rules"
RULES_VIEW = "api/prometheus/grafana/api/v1/rules"
ALERTMANAGER = "api/alertmanager/grafana/api/v2/alerts"
SILENCES = "api/alertmanager/grafana/api/v2/silences"

#: The ONE definition of "which device" in a syslog line: the origin-id after
#: the IOS sequence number (``719: s4: %SYS-5-...``). The stream's host label
#: is the collector, so it can never be the device (C166). A rule extracting
#: the device from a line uses exactly this; P.7's generators import it.
ORIGIN_ID_PATTERN = r"\d+: (?P<device>[A-Za-z][A-Za-z0-9._-]*): "

#: How many of a group's intervals may pass without an evaluation before the
#: evaluator is called stalled. Three, like the reader's own staleness: one
#: late evaluation is not a stop.
STALLED_AFTER_INTERVALS = 3
#: A normal instance whose state began within this long before the read is kept on the value
#: (`recently_normal`): its ``activeAt`` is when it resolved, Grafana's time, which the alert
#: history records (`modules/alert_history.py`). An hour covers a reader that missed reads
#: (a restart, a slow Grafana) without keeping every quiet series on every stored value.
RECENTLY_NORMAL_SECONDS = 3600

_DURATION = re.compile(r"(\d+)(ms|s|m|h|d)")
_UNIT = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}
_REGEXP_ARG = re.compile(r'\|\s*regexp\s+(?:"((?:[^"\\]|\\.)*)"|`([^`]*)`)')


class PartialAnswer(RuntimeError):
    """Grafana's own counts say it listed less than it holds (rule 5)."""


def duration_seconds(text) -> int:
    """``"1m30s"`` -> 90. An empty or ``0s`` duration is 0."""
    if isinstance(text, (int, float)):
        return int(text)
    return int(sum(int(n) * _UNIT[u] for n, u in _DURATION.findall(str(text or ""))))


def _public(labels: dict) -> dict:
    """Grafana's internal labels (``__grafana_receiver__`` and the like) are
    routing, not identity: two views of one instance differ only in them."""
    return {k: v for k, v in (labels or {}).items() if not k.startswith("__")}


def _identity(labels: dict) -> tuple:
    return tuple(sorted(_public(labels).items()))


def line_patterns(exprs) -> list:
    """Every ``| regexp`` argument naming a ``device`` group, unescaped as
    LogQL reads a double-quoted string (a backtick string is raw)."""
    found = []
    for expr in exprs:
        for quoted, raw in _REGEXP_ARG.findall(expr or ""):
            pattern = raw if raw else re.sub(r"\\(.)", r"\1", quoted)
            if "(?P<device>" in pattern:
                found.append(pattern)
    return found


#: A metric query's log range: the stream selector and its line stages inside a range
#: aggregation (``count_over_time({job=…} |~ "…" | regexp "…" [5m])``), its range the
#: digits and unit in the last brackets (a pattern's own ``[0-2]`` is no duration).
_LOG_RANGE = re.compile(
    r"_over_time\s*\(\s*(?P<log>\{.*?)\s*\[(?P<range>\d+(?:ms|s|m|h|d))\]\s*\)", re.S)


def line_query(exprs) -> str:
    """The log query a line-reading rule counts (C534): the first expression's log range
    whose stages extract a ``device`` (`line_patterns`), without its range, so Mercury can read
    the very lines that fired the rule; ``""`` when none is found."""
    for expr in exprs or []:
        m = _LOG_RANGE.search(expr or "")
        if m and line_patterns([m.group("log")]):
            return m.group("log").strip()
    return ""


def device_source(rule_labels: dict, exprs) -> dict:
    """How this rule's instances name their device, decided from the rule's
    CONFIGURATION, never from whichever instance happens to be firing."""
    if (rule_labels or {}).get("device"):
        return {"from": "label", "why": "the rule is generated per device and carries a "
                                        "device label"}
    patterns = line_patterns(exprs)
    if patterns:
        same = all(p == ORIGIN_ID_PATTERN for p in patterns)
        return {"from": "line", "matches_definition": same,
                "why": ("the device is extracted from the message by the one origin-id "
                        "pattern" if same else
                        "the device is extracted from the message by a pattern that is NOT "
                        f"the one definition: {patterns[0]!r}")}
    return {"from": "address_or_none",
            "why": "the rule names no device; an instance's `instance` label is the polled "
                   "address, when it has one"}


def _instance_device(labels: dict, source: dict) -> dict:
    labels = _public(labels)
    if source["from"] in ("label", "line") and labels.get("device"):
        return {"device": labels["device"], "device_from": source["from"]}
    if labels.get("instance"):
        return {"address": labels["instance"], "device_from": "address"}
    return {"device_from": "none"}


#: The no-data state (the ruler's ``no_data_state``) by which a rule's author tells Grafana
#: that its query returning nothing IS the alert (C2174): a heartbeat or a stream that stopped.
NO_DATA_FAULT_STATE = "Alerting"
#: What a product-generated rule's absence is of, by the family its generator declares in its
#: ``nmas`` label (scripts/nmas-heartbeat-rules, scripts/nmas-telemetry-rules). WORDS only:
#: whether no data is the fault is the rule's no-data state, never this label.
ABSENT_WORDS = {"heartbeat": "no heartbeat received",
                "telemetry": "no telemetry sample received"}


def no_data_is_fault(no_data_state) -> bool:
    """Whether a rule's no data is its fault: its no-data state, as the ruler holds it, is
    `NO_DATA_FAULT_STATE` (C2174)."""
    return str(no_data_state or "") == NO_DATA_FAULT_STATE


def alerting_on_no_data(state) -> bool:
    """Whether *state* is Grafana's "Alerting (NoData)": the alerting state Grafana gives, on
    no data, only to a rule whose no-data state is Alerting (C2174). Matched whole, spaces and
    case aside, never as a substring: "Alerting (NoData, KeepLast)" is not it."""
    return re.sub(r"\s+", "", str(state or "")).lower() == "alerting(nodata)"


def query_window_seconds(data) -> int:
    """A rule's own window: the longest time range its queries read (each query's
    ``relativeTimeRange.from``; the expressions read none), or 0 when none says."""
    spans = [int(((d or {}).get("relativeTimeRange") or {}).get("from") or 0)
             for d in data or [] if (d or {}).get("datasourceUid") != "__expr__"]
    return max(spans, default=0)


def absence_words(labels: dict, who: str, window) -> str:
    """What a rule whose no data is its fault found absent, in words: "no heartbeat received
    for 750 s from edge1", from the rule's family (`ABSENT_WORDS`, else "no data
    received"), its own window and the device (or address) its instance names (C2174)."""
    labels = labels or {}
    what = ABSENT_WORDS.get(labels.get("nmas"), "no data received")
    if labels.get("subscription"):
        what += f" on subscription {labels['subscription']}"
    span = f" for {int(window)} s" if window else " over the rule's window (not recorded)"
    out = what + span + (f" from {who}" if who else "")
    # The real detection time (C2323): a telemetry rule labelled with it by
    # scripts/nmas-telemetry-rules, from Telegraf's own expiration_interval.
    detect = str(labels.get("detect_seconds") or "")
    if detect.isdigit():
        out += (f"; a stopped stream is seen about {int(detect)} s after it stops, as Telegraf "
                "keeps its last values that long, so it stopped about that long before this "
                "alert began")
    return out


def _kind(state: str, no_data_state=None) -> str:
    """The rules view's instance state, as one of the three kinds (or a state
    that is not a problem). ``Normal (NoData)`` is a rule whose no-data state
    is OK by decision (Interface down: no data is healthy), so it is normal.
    "Alerting (NoData)" is the condition (C2174): the state Grafana gives only a rule whose
    no data is its fault. *no_data_state* is the rule's, from the ruler; given, it must say
    so too (`no_data_is_fault`); None (a history row, a rule the ruler did not list) leaves
    Grafana's state words to say it."""
    s = (state or "").lower()
    if s.startswith("normal"):
        return "normal"
    if s.startswith("pending"):
        return "pending"
    if alerting_on_no_data(state) and (no_data_state is None
                                       or no_data_is_fault(no_data_state)):
        return "condition"
    if "nodata" in s:
        return "no_data"
    if "error" in s:
        return "error"
    if s.startswith("alerting") or s == "firing":
        return "condition"
    return "unknown_state"


def _silence(s: dict) -> dict:
    """One silence as the reader keeps it: who, until when, why, and what it
    matches. The matchers are kept as text so a person can see what else
    the silence covers."""
    matchers = []
    for m in s.get("matchers") or []:
        op = ("=~" if m.get("isRegex") else "=") if m.get("isEqual", True) else \
             ("!~" if m.get("isRegex") else "!=")
        matchers.append(f"{m.get('name')}{op}{m.get('value')}")
    return {"id": s.get("id"), "created_by": s.get("createdBy") or "",
            "comment": s.get("comment") or "", "starts_at": s.get("startsAt"),
            "ends_at": s.get("endsAt"), "state": (s.get("status") or {}).get("state"),
            "matchers": matchers}


def _silences_on(ids, by_id: dict) -> list:
    """The silences an instance names, each resolved from the silence list or
    said to be unresolved (the id is kept, the details are not guessed)."""
    return [by_id.get(i) or {"id": i, "unresolved": True} for i in ids or []]


def parse(ruler: dict, view: dict, alerts: list, read_at: float, silences=None,
          prom_uids=None) -> dict:
    """The stored value, from the four answers. Pure, so a test drives it
    with the captured answers and a changed piece. ``silences`` is the
    silence list; ``None`` means it was not read, which leaves every silence
    an instance names unresolved rather than absent. *prom_uids* are the
    Prometheus datasources' uids: a rule whose query A reads one has a
    `value_expr` (C433); None leaves every rule without one."""
    silence_by_id = {s.get("id"): _silence(s) for s in silences or [] if s.get("id")}
    config = {}
    for folder, groups in (ruler or {}).items():
        for grp in groups or []:
            for rule in grp.get("rules") or []:
                ga = rule.get("grafana_alert") or {}
                exprs = [(d.get("model") or {}).get("expr", "") for d in ga.get("data") or []]
                # The value a chronic alert is banded on (C433): query A's PromQL without its
                # threshold, only where query A reads a Prometheus datasource.
                query_a = next((d for d in ga.get("data") or [] if d.get("refId") == "A"), {})
                vexpr = (value_expr((query_a.get("model") or {}).get("expr", ""))
                         if prom_uids and query_a.get("datasourceUid") in prom_uids else "")
                config[ga.get("uid")] = {
                    "value_expr": vexpr,
                    "folder": folder, "group": grp.get("name"),
                    "for_seconds": duration_seconds(rule.get("for")),
                    "labels": rule.get("labels") or {},
                    "no_data_state": ga.get("no_data_state"),
                    "exec_err_state": ga.get("exec_err_state"),
                    "query_window_seconds": query_window_seconds(ga.get("data")),
                    "device_source": device_source(rule.get("labels"), exprs),
                    "line_query": line_query(exprs)}

    data = (view or {}).get("data") or {}
    if data.get("groupNextToken"):
        raise PartialAnswer("the rules view returned a next-page token: it listed one page of "
                            "several")
    rules, instances, stalled, recently_normal = [], [], [], []
    counts = {"rules": 0, "normal": 0, "normal_no_data": 0, "pending": 0,
              "condition": 0, "no_data": 0, "error": 0, "unknown_state": 0}
    for grp in data.get("groups") or []:
        listed = grp.get("rules") or []
        held = sum((grp.get("totals") or {}).values())
        if held and held > len(listed):
            raise PartialAnswer(f"group {grp.get('name')!r} counts {held} rules and lists "
                                f"{len(listed)}")
        interval = int(grp.get("interval") or 0)
        last = reader_job._parse_iso((grp.get("lastEvaluation") or "")[:19] + "Z")
        if interval and (last is None or read_at - last > STALLED_AFTER_INTERVALS * interval):
            stalled.append({"group": grp.get("name"), "folder": grp.get("file"),
                            "interval_seconds": interval,
                            "last_evaluation": grp.get("lastEvaluation")})
        for r in listed:
            counts["rules"] += 1
            uid = r.get("uid")
            cfg = config.get(uid) or {}
            source = cfg.get("device_source") or device_source(r.get("labels"), [r.get("query")])
            listed_alerts = r.get("alerts") or []
            held_alerts = sum((r.get("totals") or {}).values())
            if held_alerts and held_alerts > len(listed_alerts):
                raise PartialAnswer(f"rule {r.get('name')!r} counts {held_alerts} instances and "
                                    f"lists {len(listed_alerts)}")
            rules.append({
                "uid": uid, "title": r.get("name"), "folder": cfg.get("folder"),
                "group": grp.get("name"), "state": r.get("state"),
                "health": r.get("health"), "last_error": r.get("lastError") or "",
                "last_evaluation": r.get("lastEvaluation"),
                "for_seconds": cfg.get("for_seconds", 0),
                # The rule's group's evaluation interval (the rules view's `interval`, seconds;
                # 0 when the view gives none): self-healing's fold window check reads it beside
                # `for_seconds` (`heal.fold_window`).
                "interval_seconds": interval,
                "no_data_state": cfg.get("no_data_state"),
                "exec_err_state": cfg.get("exec_err_state"),
                "query_window_seconds": cfg.get("query_window_seconds", 0),
                "device_source": source, "configured": uid in config,
                # The log query a rule reading lines counts (C534's known noise reads the
                # lines that fired it); "" for any other rule.
                "line_query": cfg.get("line_query", ""),
                "value_expr": cfg.get("value_expr", ""),
                "labels": cfg.get("labels") or r.get("labels") or {}})
            for a in listed_alerts:
                # The rule's own no-data state where the ruler holds the rule (C2174).
                kind = _kind(a.get("state"), cfg.get("no_data_state") if uid in config else None)
                if kind == "normal":
                    counts["normal_no_data" if "nodata" in (a.get("state") or "").lower()
                           else "normal"] += 1
                    began = reader_job._parse_iso((a.get("activeAt") or "")[:19] + "Z")
                    if began is not None and 0 <= read_at - began <= RECENTLY_NORMAL_SECONDS:
                        labels = _public(a.get("labels"))
                        recently_normal.append({
                            "rule_uid": uid, "rule": r.get("name"), "state": a.get("state"),
                            "labels": labels, "active_at": a.get("activeAt"),
                            **_instance_device(labels, source)})
                    continue
                counts[kind] += 1
                labels = _public(a.get("labels"))
                device = _instance_device(labels, source)
                inst = {
                    "rule_uid": uid, "rule": r.get("name"), "kind": kind,
                    "state": a.get("state"), "labels": labels,
                    "active_at": a.get("activeAt"), "value": a.get("value", ""),
                    "for_seconds": cfg.get("for_seconds", 0),
                    "window_seconds": int(labels.get("window_seconds") or 0) or None,
                    "window_basis": labels.get("window_basis"),
                    "fingerprint": None, "starts_at": None, "silenced_by": [],
                    "silences": [], **device}
                if kind == "condition" and alerting_on_no_data(a.get("state")):
                    # Firing on its data's absence (C2174): what is absent, from the rule's
                    # own window, beside the state words Grafana gave.
                    inst["absence"] = absence_words(
                        labels, device.get("device") or device.get("address") or "",
                        cfg.get("query_window_seconds") or inst["window_seconds"])
                instances.append(inst)

    # The Alertmanager's instances carry what the rules view lacks: the label
    # fingerprint and `startsAt` (8.6's instance identity). Joined on the
    # public labels. One the rules view does not list (Grafana's own
    # DatasourceNoData and DatasourceError alerts, named by `rulename`) is
    # kept as its own instance, never dropped.
    by_identity = {}
    for inst in instances:
        by_identity.setdefault(_identity(inst["labels"]), inst)
    by_title = {r["title"]: r for r in rules}
    by_uid = {r["uid"]: r for r in rules}
    unmatched = 0
    for am in alerts or []:
        labels = _public(am.get("labels"))
        status = am.get("status") or {}
        ids = list(status.get("silencedBy") or [])
        extra = {"fingerprint": am.get("fingerprint"), "starts_at": am.get("startsAt"),
                 "silenced_by": ids, "silences": _silences_on(ids, silence_by_id)}
        inst = by_identity.get(_identity(labels))
        if inst is not None:
            inst.update(extra)
            continue
        name = labels.get("alertname", "")
        rule = (by_uid.get((am.get("labels") or {}).get("__alert_rule_uid__"))
                or by_title.get(labels.get("rulename")) or by_title.get(name))
        kind = {"DatasourceNoData": "no_data", "DatasourceError": "error"}.get(name, "condition")
        source = (rule or {}).get("device_source") or {"from": "address_or_none"}
        counts[kind] += 1
        unmatched += 1
        instances.append({
            "rule_uid": (rule or {}).get("uid"), "rule": (rule or {}).get("title") or name,
            "kind": kind, "state": f"alertmanager: {status.get('state', '?')}",
            "labels": labels, "active_at": None, "value": "",
            "for_seconds": (rule or {}).get("for_seconds", 0),
            "window_seconds": int(labels.get("window_seconds") or 0) or None,
            "window_basis": labels.get("window_basis"),
            **extra, **_instance_device(labels, source)})

    counts["silenced"] = sum(1 for i in instances if i.get("silenced_by"))
    # Each rule's definition as the ruler holds it: its version, a hash, who and when (C1886;
    # `modules/alert_rule_changes.py`, which records a change against the last recorded
    # state). Judged complete only when the ruler held every rule the rules view lists.
    from modules import alert_rule_changes as ARC
    definitions = ARC.from_ruler(ruler)
    complete, why = ARC.completeness(definitions, [r["uid"] for r in rules])
    return {"rules": rules, "instances": instances, "counts": counts,
            "rule_definitions": definitions, "rule_definitions_complete": complete,
            "rule_definitions_why": why,
            "stalled_groups": stalled, "alertmanager_only": unmatched,
            "configured_rules": len(config),
            # Every silence in force or waiting to start, whether or not an
            # alert it matches is firing now: an expired one decides nothing.
            "silences": [s for s in silence_by_id.values()
                         if s.get("state") in ("active", "pending")],
            "silences_read": silences is not None,
            # The normal instances whose state began within RECENTLY_NORMAL_SECONDS: each a
            # resolve's time, as Grafana timed it, for the alert history.
            "recently_normal": recently_normal}


def read(client=None, list_name: str = "") -> dict:
    """Ask Grafana. Raises when it could not ask, naming the endpoint, so the
    reader records a failed attempt and keeps the last good value (rule 3). *list_name*
    reads that network's Grafana and Prometheus (P.8 step 5; empty is Default's, as before)."""
    from modules.integrations.grafana import GrafanaIntegration

    g = client or GrafanaIntegration(list_name=list_name)
    answers = {}
    for path in (RULER, RULES_VIEW, ALERTMANAGER, SILENCES):
        got = g._get(path)
        if not got.get("ok"):
            # Rule 14 (C4718): Grafana answering with an error is Grafana answering.
            raise reader_job.ask_failed(f"{path}: {got.get('error') or 'no answer'}", got)
        try:
            answers[path] = got["response"].json()
        except ValueError as exc:
            raise ValueError(f"{path}: the answer is not JSON ({exc})") from exc
    value = parse(answers[RULER], answers[RULES_VIEW], answers[ALERTMANAGER], time.time(),
                  silences=answers[SILENCES], prom_uids=_prometheus_uids(list_name))
    prom = None
    if list_name:
        from modules.integrations.prometheus import PrometheusIntegration
        prom = PrometheusIntegration(list_name=list_name)
    value["bands"] = band_readings(value, prom=prom)
    value["streams"] = lost_streams(value, list_name)
    line_messages(value)
    return value


def line_messages(value: dict, read=None, now: float = None) -> None:
    """Each firing alert of a rule that reads log lines (``line_query``) keeps the messages of
    the lines that fired it, ``line_messages`` (C534's step 1, `known_noise.read_messages`):
    read here, in the job, so the row and the heal step judge known noise from the stored
    value and neither reads Loki. One bounded Loki read per such firing alert per read; none
    while none fires. *read* stands in for `known_noise.read_messages` (tests)."""
    from modules import known_noise
    from modules.readers import platform_facts

    rules = {r.get("uid"): r for r in value.get("rules") or []}
    firing = [i for i in value.get("instances") or [] if i.get("kind") == "condition"
              and i.get("device") and (rules.get(i.get("rule_uid")) or {}).get("line_query")]
    if not firing:
        return
    now = time.time() if now is None else now
    read = read or known_noise.read_messages
    known = platform_facts.facts()
    for inst in firing:
        fired = (reader_job._parse_iso(str(inst.get("active_at") or "")[:19] + "Z")  # noqa: SLF001
                 or now)
        inst["line_messages"] = read(inst["device"], rules[inst["rule_uid"]], fired, now, known)


def store_name(list_name: str = "") -> str:
    """The store this reader keeps *list_name*'s configuration's value in (its own name for
    Default's), as the alert history names each alert's instance (`alert_history.identity`)."""
    from modules import integration_groups as IG

    if not list_name:
        return READER.name
    gid = IG.combined_id(tuple(READER.per_group), list_name)
    return IG.store_name(READER.name, gid) if gid else READER.name


def lost_streams(value: dict, list_name: str = "") -> dict:
    """What Mercury's own records say of each device with a lost-stream alert firing in
    *value*: whether it was seen before, how that ended and how long it held, and Mercury's
    diagnosis of this loss (`modules/heal/seen_before.py`; the fix-it path's first step and
    its second's fallback, no AI). Read here, in the job, so a page never searches a record
    store: Needs attention draws it from the stored value. Nothing is read while no
    lost-stream alert fires; it never raises (a store that cannot be read is said on the
    row)."""
    from modules.heal import seen_before

    return seen_before.context(value, store_name(list_name))


def _prometheus_uids(list_name: str = "") -> set:
    """The Prometheus datasources' uids, from the dashboards reader's stored list (a READ),
    or None when it holds none: then no rule is banded."""
    got = (reader_job.read_cached_for("grafana-dashboards", list_name) if list_name
           else reader_job.read_cached("grafana-dashboards"))
    sources = ((((got.get("doc") or {}).get("last_good") or {}).get("value") or {})
               .get("datasources") or [])
    uids = {d.get("uid") for d in sources if d.get("type") == "prometheus" and d.get("uid")}
    return uids or None


def band_readings(value: dict, acks=None, prom=None) -> dict:
    """``{series: {"band", "value", "in_band", "why", "at"}}`` for every alerting series a
    person acknowledged WITHIN A BAND (C433): its value now, against the band recorded with
    the acknowledgement. Read here, in the job, so a page never asks Prometheus. An
    acknowledgement record that cannot be read gives no readings, and every row then shows."""
    from modules import acknowledgements as ACK
    from modules.alert_bands import current, series_key

    if acks is None:
        got = ACK.read()
        acks = got["rows"] if got["state"] == "ok" else []
    banded = {}
    for a in acks:
        if a.get("band") is not None and str(a.get("kind")) == "grafana/series":
            banded[str(a.get("event"))] = float(a["band"])
    if not banded:
        return {}
    exprs = {r.get("uid"): r.get("value_expr") or "" for r in value.get("rules") or []}
    out = {}
    for inst in value.get("instances") or []:
        key = series_key(inst.get("rule_uid"), inst.get("labels"))
        if key not in banded or key in out:
            continue
        got, why = current(exprs.get(inst.get("rule_uid"), ""), inst.get("labels") or {}, prom)
        out[key] = {"band": banded[key], "value": got, "why": why,
                    "in_band": got is not None and got <= banded[key],
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    return out


def _after_store() -> bool:
    """After each stored read, before the announcement: every transition the read shows that
    the alert history does not hold, recorded (`modules/alert_history.py`), each change to a
    rule's definition made in Grafana, recorded (C1886; `modules/alert_rule_changes.py`), then
    a pack for each alert newly stored as firing (PHASE8_PLAN 15.9, P1;
    `modules/evidence_pack.py`), so the Alerts tab that redraws on it shows them. True when any
    added something."""
    from modules import alert_history, alert_rule_changes, evidence_pack
    recorded = alert_history.after_alerts_read()
    changed = alert_rule_changes.after_alerts_read()
    return evidence_pack.after_alerts_read() or recorded or changed


READER = reader_job.register(reader_job.Reader(
    name="grafana-alerts",
    what="Grafana's alert rules and instances, and the silences on them, read for Needs "
         "attention and 8.6's triage",
    endpoints=(RULER, RULES_VIEW, ALERTMANAGER, SILENCES,
               "Prometheus: GET /api/v1/query, the rule's own query for each alerting series a "
               "person acknowledged within a band",
               "Mercury's own records (the alert history, the operations' record, the deploy "
               "receipts, the heal step log) and Loki: GET /loki/api/v1/query_range and "
               "/loki/api/v1/query, a device's configuration-change lines during a past "
               "lost-stream incident no Mercury operation ended; only while a lost-stream "
               "alert fires (modules/heal/seen_before.py)"),
    interval_seconds=60,
    interval_basis=("both rule groups evaluate every 60 s (measured 2026-09-28), so a "
                    "faster read sees nothing new"),
    read=read,
    invalidates=("alerts",),
    remedy=("Check Grafana's URL and token in Settings › Default, the Grafana card (or the "
            "network's own); the error names the endpoint that refused"),
    window="the state at the read; history is not read here (8.6 reads it uncapped)",
    after_store=_after_store,
    # P.8 step 5: each network's Grafana (and the Prometheus its bands read), once each.
    per_group=("grafana", "prometheus"),
    read_for=lambda list_name: read(list_name=list_name),
    # Its four asks are Grafana's (rule 14); the bands' Prometheus read is not waited out here.
    dependency=reader_job.GRAFANA,
))
