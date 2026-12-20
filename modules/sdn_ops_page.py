"""What SDN's operation cards and the Responses tab draw (PHASE8_PLAN 17.1 S8 to S10, S16;
boards SdnResponse, SdnResponses and SdnFlowEdit, signed off 2026-10-27 under the Phase 7
mode). Reads only: the stores the operations keep and the plan or result handed in.

- `preview`, `response_preview`, `reapply_preview` (a lost response put back, C2018): the card
  in place of the control: what it does, exactly these
  requests (method, path, body), what will not happen, the warnings, the checks, Verify's
  limit (S20), the hash it is bound to, and the hidden fields the confirm carries back (the
  ask as JSON, unchanged, and the hash);
- `result`: the outcome first (green only when every gating check passed), Verify's checks,
  the counters, the rollback, the record;
- `responses_view`: the incidents awaiting a person (C1999, `incident_rows`: one response
  each, a compact table by severity then age, filtered by words or a severity, the detail on
  expand; board SdnResponses revised 2026-10-28), the mode, the loop and its log, the
  detection rules' thresholds and the response timeouts.
"""

import json

#: A response's parameters as its card draws them.
PARAMS_DRAWN = ("source", "source_from", "targets", "hard_timeout", "priority", "rate", "unit",
                "burst", "meter_id", "flow", "cookie")
OUTCOME = {"verified": ("Done, verified", "ok"),
           "rolled_back": ("Rolled back: Verify or a request failed", "warn"),
           "rollback_failed": ("Rollback did not complete: look at the switch now", "danger"),
           "refused": ("Nothing was sent", "danger")}


def _requests(steps: list) -> list:
    return [{"line": f"{s['request']['method']} {s['request']['path']}",
             "body": s["request"]["body"], "words": s["words"]} for s in steps or []]


def refusal_said(refusal: dict) -> dict:
    """What a card says of the record a press the protected set refused keeps
    (`flow_ops.keep_refusal`, C2944): ``{"kept", "error", "unverified"}`` (*unverified*: not
    recorded because the press is no verified person's), or ``{}`` for any other refusal.
    The record's id stays in the record: the card links History, which draws it."""
    return ({"kept": bool(refusal.get("kept")), "error": refusal.get("error") or "",
             "unverified": bool(refusal.get("unverified"))} if refusal else {})


def refused(network: str, kind: str, words: str, refusal: dict = None) -> dict:
    """A refusal's card. *refusal* is the record a press the protected set refused keeps
    (`refusal_said`), or nothing: the card says it is recorded, or that it could not be and
    why."""
    return {"network": network, "kind": kind, "state": "refused", "error": words,
            "refusal": refusal_said(refusal)}


def preview(network: str, kind: str, ask: dict, plan: dict, extra: dict = None,
            refusal: dict = None) -> dict:
    """A plan drawn as its preview card (or its refusal, with the record it kept)."""
    if not plan.get("ok"):
        return dict(refused(network, kind, plan.get("error") or "the plan was refused",
                            refusal), **(extra or {}))
    return {"network": network, "kind": kind, "state": "preview",
            "connection": plan["connection"], "dpid_hex": plan["dpid_hex"],
            "words": plan["words"], "requests": _requests(plan["steps"]),
            "will_not": plan["will_not"], "warnings": plan["warnings"],
            "checks": plan["checks"], "hash": plan["hash"], "short": plan["hash"][:12], "needs_typed": plan["needs_typed"],
            "ask": json.dumps(ask, sort_keys=True), "count": len(plan["steps"]),
            **(extra or {})}


def response_preview(network: str, row: dict, got: dict, refusal: dict = None) -> dict:
    """A response's preview: the plan's card with the detection, the action and its risk, and
    who chose the action (the AI call that proposed it, or the catalogue's default), and
    ``inactive_since``: when the loop logged its threat no longer active (`loop.mark`, drawn
    as a warning before Send, which stays the person's choice), "" while it is active.
    *refusal* is the record a preview the protected set refused kept (`refused`)."""
    from modules.sdn import closed_loop

    params = got.get("params") or {}
    extra = {"rid": row.get("id"), "action": got.get("action"), "risk": got.get("risk"),
             "inactive_since": row.get("inactive_since") or "",
             "detection": {"words": (row.get("detection") or {}).get("words", "")},
             "params": {k: params[k] for k in PARAMS_DRAWN if k in params},
             "label": closed_loop.CATALOGUE.get(got.get("action") or "", {}).get("label", ""),
             "classified": closed_loop.classified_words(row.get("classification"),
                                                        got.get("action") or ""),
             # C2010: a host never targeted, sent only with the person's typed reason.
             "never_target": got.get("never_target") or ""}
    if not got.get("ok") or not got.get("plan"):
        return dict(refused(network, "response", got.get("error") or "refused", refusal),
                    **extra)
    return preview(network, "response", got["ask"], got["plan"], extra)


def reapply_preview(network: str, got: dict, refusal: dict = None) -> dict:
    """A lost response's Re-apply… preview (C2018): the plan's card with what it puts back and
    until when (`reapply.preview`'s words), or its refusal (with the record it kept, when the
    protected set refused it)."""
    from modules.sdn import reapply

    extra = {"label": "Re-apply: " + reapply.response_words(got.get("response") or {}),
             "reapply_words": got.get("words", "")}
    if not got.get("ok") or not got.get("plan"):
        return dict(refused(network, "reapply", got.get("error") or "refused", refusal),
                    **extra)
    return preview(network, "reapply", got["ask"], got["plan"], extra)


def _rollback(rb: dict) -> dict:
    return {"ran": bool(rb.get("ran")),
            "steps": [{k: s.get(k, "") for k in ("role", "state", "words", "error")}
                      for s in rb.get("steps") or []],
            "read_back": [{"state": c.get("state"), "words": c.get("words")}
                          for c in rb.get("read_back") or []]}


def result(network: str, kind: str, done: dict) -> dict:
    words, tone = OUTCOME.get(done.get("outcome"), ("Unknown outcome", "danger"))
    sent = []
    for s in done.get("sent") or []:
        answer = s.get("answer") or {}
        sent.append({"line": f"{s['request']['method']} {s['request']['path']}",
                     "answer": (f"HTTP {answer.get('status')}, sent" if answer.get("ok") else
                                f"refused: {answer.get('error')}")})
    return {"network": network, "kind": kind, "state": "result",
            "outcome": done.get("outcome") or "",
            "outcome_words": words, "tone": tone, "error": done.get("error", ""),
            "id": done.get("id", ""),
            "checks": [{"state": c.get("state"), "words": c.get("words")}
                       for c in (done.get("verify") or {}).get("checks") or []],
            "counters": [{"words": c.get("words")} for c in done.get("counters") or []],
            "rollback": _rollback(done.get("rollback") or {}),
            "record": done.get("record") or {}, "sent": sent, "note": done.get("note", ""),
            # A confirm the protected set refused keeps its own record (C2944).
            "refusal": refusal_said(done.get("refusal"))}


def carried_ask(form) -> tuple:
    """``(ask, refusal)``: the preview's ask, carried back by the confirm as JSON."""
    try:
        ask = json.loads(form.get("ask") or "")
    except ValueError:
        return None, "the confirm carried no preview (its ask): nothing was sent; preview again"
    if not isinstance(ask, dict):
        return None, "the confirm's ask is not an operation: nothing was sent"
    return ask, ""


def _catalogue_label(action) -> str:
    """A catalogue action's label (`closed_loop.CATALOGUE`), "" for none or one not listed."""
    from modules.sdn import closed_loop

    return (closed_loop.CATALOGUE.get(action or "") or {}).get("label", "")


def _classification(row: dict):
    """A response's AI classification as the card draws it (board SdnResponses' AI box), or
    None: its threat, severity, type, the devices it names, its recommendation and reasoning,
    the catalogue action it proposed (``none``: a person decides) and its parameters, the
    evidence ids it cites, and the call (its id, model, cost, and whose: the loop's or a
    person's, who and when). A severity an unauthorised flow's effect raised in code
    (`closed_loop.apply_floor`, C2021) carries the model's own rating and the floor's words, so
    the card never shows the code's severity as the model's."""
    c = row.get("classification")
    if not isinstance(c, dict):
        return None
    from modules.ai import profiles
    model = c.get("model") or ""
    words = profiles.MODELS.get(model, {}).get("words", model)
    return {"threat_detected": bool(c.get("threat_detected")),
            "threat_type": (c.get("threat_type") or "").replace("_", " "),
            "severity": c.get("severity") or "",
            "severity_from_model": c.get("severity_from_model") or "",
            "severity_floor": c.get("severity_floor") or "",
            "devices": list(c.get("affected_devices") or []),
            "recommended": c.get("recommended_action") or "", "reasoning": c.get("reasoning") or "",
            "action": c.get("action_id") or "", "params": dict(c.get("params") or {}),
            # C2820's survey, item 15: the action drawn by its catalogue label, its key on hover.
            "action_label": _catalogue_label(c.get("action_id")),
            "refs": list(c.get("evidence_refs") or []), "call_id": c.get("call_id") or "",
            "model": words, "cost_usd": float(c.get("cost_usd") or 0.0),
            # C2305: decided in code, no AI call (`closed_loop.decided_in_code`).
            "by_code": bool(c.get("by_code")),
            "by": ("a person" if c.get("trigger") == "person" else "the loop"),
            "who": row.get("classified_by") or "", "at": row.get("classified_at") or row.get("at")}


#: C1971: the most lines of one run the log panel draws. A 3-minute run at the shortest interval
#: (5 s) writes about 150 lines (two to five a pass); 2,000 holds a run of about 40 minutes at
#: that interval and keeps the page's HTML near 200 kB. A longer run is drawn newest first to
#: this many, the panel saying how many of how many, and Download log gives every line.
LOG_PANEL_LINES = 2000


def log_view(network: str, run: str = "") -> dict:
    """The loop's log panel (C1971): one run whole, newest line first, *run* the job id asked
    for (the newest run when empty). ``{"network", "job", "at", "until", "lines", "count",
    "drawn", "runs", "state", "error"}``: *count* every line of the run, *drawn* those drawn
    (at most `LOG_PANEL_LINES`); *runs* every run in the log, newest first, for the picker."""
    from modules.sdn import loop

    got = loop.run_log(network, run)
    rows = got["rows"]
    lines = [{"at": r.get("at") or "", "step": r.get("step") or "", "words": r.get("words") or ""}
             for r in reversed(rows[-LOG_PANEL_LINES:])]
    return {"network": network, "job": got["job"], "at": got["at"], "until": got["until"],
            "lines": lines, "count": len(rows), "drawn": len(lines), "runs": got["runs"],
            "state": got["state"], "error": got["error"]}


#: Each rule as the rules table names it.
RULE_LABELS = {"scan": "Scan", "flood": "Flood", "unauthorised_flow": "Unauthorised flow",
               "high_rate": "High packet rate", "link_down": "Link down"}
#: Where the network's response policy comes from, in words (`list_settings.resolve`'s origin).
POLICY_ORIGIN = {"set here": "set on this network",
                 "unset everywhere": "the default: every catalogue action that answers the rule",
                 "unset here": "the default: every catalogue action that answers the rule"}


def policy_view(network: str) -> dict:
    """The response policy as the rules table draws it and its form edits it (the Lab 8
    walk's objective 3.1): per rule, the catalogue actions that answer it, those the policy
    allows and its default; *loaded*, the policy as drawn, which Save carries back (or
    ``unreadable``); where it comes from. A policy that cannot be read is drawn as that, its
    reason said, and every rule shown allowing nothing."""
    from modules import list_settings
    from modules.sdn import closed_loop as CL

    pol = CL.policy(network)
    try:
        origin = list_settings.resolve(network, CL.POLICY_KEY)[1]
    except Exception as exc:                          # noqa: BLE001 (said as unread)
        origin = f"not read ({type(exc).__name__})"
    rows = []
    for rule in CL.RULES:
        got = pol["rules"].get(rule) or {}
        rows.append({"rule": rule, "label": RULE_LABELS[rule], "default": got.get("default", ""),
                     "allowed": list(got.get("allowed") or []),
                     "answers": [{"id": a, "label": CL.CATALOGUE[a]["label"],
                                  "risk": CL.CATALOGUE[a]["risk"]} for a in CL.answering(rule)]})
    loaded = (json.dumps({r: pol["rules"][r]["allowed"] for r in CL.RULES}, sort_keys=True)
              if pol["ok"] else "unreadable")
    return {"ok": pol["ok"], "error": pol["error"], "rows": rows, "loaded": loaded,
            "by_rule": {r["rule"]: r for r in rows},
            "origin": POLICY_ORIGIN.get(str(origin), str(origin))}


#: An incident's severity as its table row and the summary name it (`incidents.severity`).
SEVERITY_WORDS = {"critical": "Critical", "high": "High", "unclassified": "Not classified",
                  "medium": "Medium", "low": "Low", "none": "No threat"}
#: Each severity's chip colour.
SEVERITY_TONE = {"critical": "danger", "high": "danger", "unclassified": "warn",
                 "medium": "warn", "low": "muted", "none": "muted"}
#: Incidents drawn before the table says how many more a filter would show; the rest are
#: counted, never drawn as one long list (CLAUDE.md, "Built for large fleets").
INCIDENTS_DRAWN = 50


def _verdict(r: dict, ai: dict) -> str:
    """The AI verdict column: the classification in a few words, or why there is none."""
    if ai:
        return (f"{ai['threat_type'] or 'a threat'}, {ai['severity']}" if ai["threat_detected"]
                else f"no threat, {ai['severity'] or 'none'}")
    words = r.get("classified") or ""
    return "refused" if words.startswith("AI classification refused") else "not classified"


def switch_namer(network: str):
    """``switch(d)``: the name a detection's (or a seen-also entry's) switch *d* on *network*
    is drawn by (`known.name_of`: NetBox's name, else the switch's own description, never
    "None"; "" when neither names it, and always "" with no *network*), NetBox's names read
    once and each switch once for the namer's life. The one namer SDN › Responses' rows and
    the SDN Needs attention rows use (C3010, C2820's survey item 15)."""
    from modules.sdn import known

    nb, named = (known.names_for(network) if network else {}), {}

    def switch(d):
        at = (d.get("connection"), d.get("dpid") if d.get("dpid") is not None
              else d.get("dpid_hex"))
        if network and at not in named:
            named[at] = known.name_of(network, at[0], at[1], names=nb)
        return named.get(at, "")
    return switch


def switch_names():
    """``name(network, switch)`` for rows of several networks (Monitoring › Alerts' cards and
    its History): `switch_namer`'s answer for a ``{"dpid": <hex>, "connection"}``, one namer
    per network for its life, so NetBox's names are read once a network."""
    namers = {}

    def name(network: str, switch: dict) -> str:
        if network not in namers:
            namers[network] = switch_namer(network)
        return namers[network]({"connection": switch.get("connection"),
                                "dpid_hex": switch.get("dpid")})
    return name


def _seen_also(r: dict, switch) -> list:
    """Each switch an incident was seen also on, as its list draws it: the DPID in hex (its
    hover) and the name *switch* gives it (the detection's key and numeric DPID stay in the
    store)."""
    return [dict({k: s.get(k) for k in ("dpid_hex", "port", "connection", "at", "words")},
                 switch=switch(s))
            for s in r.get("seen_also") or []]


def incident_rows(awaiting: dict, network: str = "") -> list:
    """The incidents awaiting a person (C1999; board SdnResponses), as the table draws them:
    each its rule, source, how many switches saw it, the ingress and the switches seen also,
    its age, the AI verdict and the proposed action, by severity then the longest waiting.
    The switch it is proposed at is named (``switch``, `known.name_of`: NetBox's name, else
    its own description, never "None"; "" when neither names it) on *network*, NetBox's names
    read once and each switch once."""
    from modules.sdn import closed_loop, incidents, loop

    switch = switch_namer(network)
    rows = []
    # The watching rows' detections, read once and only where an incident began as one.
    watches = (loop.watch_detections(network)
               if network and any(r.get("began_as") for r in awaiting["rows"]) else {})
    for r in incidents.order(awaiting["rows"]):
        d = r.get("detection") or {}
        inc = r.get("incident") or {}
        entry = closed_loop.CATALOGUE.get(r.get("action") or "", {})
        ai = _classification(r)
        sev = incidents.severity(r)
        also = _seen_also(r, switch)
        rows.append({"id": r.get("id"), "at": r.get("at"), "rule": d.get("rule"),
                     "rule_label": RULE_LABELS.get(d.get("rule"), d.get("rule") or ""),
                     "title": d.get("title") or d.get("rule"), "words": d.get("words"),
                     "source": d.get("source"), "dpid_hex": d.get("dpid_hex"),
                     "switch": switch(d),
                     "confidence": d.get("confidence"), "action": r.get("action"),
                     "label": entry.get("label", r.get("action")),
                     "risk": r.get("risk"), "action_words": entry.get("words", ""),
                     "why": r.get("why", ""),
                     # What AUTO would have done with it, in a dry run (C2012).
                     "dry_run": (r.get("dry_run") or {}).get("words", ""),
                     "classified": r.get("classified") or closed_loop.DEFAULT_WORDS,
                     "refused_call": r.get("refused_call") or "",
                     "inactive_since": r.get("inactive_since") or "",
                     "ai": ai, "params": dict(r.get("params") or {}),
                     # The rate limit's form starts at the answered rule's own default (the
                     # review of 94fa79c8, 3): packets a second for a scan, kbit/s otherwise.
                     "rate_default": closed_loop.rate_limit_default(
                         closed_loop.answered_rule(d)),
                     # A flood of small packets from one source may be a scan (it meets the
                     # flood rule after 30 s at the High packet rate's 100 pps): its tripwire,
                     # or the watch's it began as (`tripwire_of`).
                     "tripwire": tripwire_of(r, watches)[0],
                     # The policy's other actions a person may preview, and those withheld
                     # with why (`closed_loop.response_choices`, kept when it was proposed).
                     "choices": list(r.get("choices") or []),
                     "withheld": list(r.get("withheld") or []),
                     "severity": sev, "severity_words": SEVERITY_WORDS[sev],
                     "severity_tone": SEVERITY_TONE[sev], "verdict": _verdict(r, ai),
                     "switches": 1 + len(also), "seen_also": also,
                     "last_seen": r.get("last_seen") or r.get("at"),
                     "ingress_known": bool(inc.get("ingress_known")),
                     "ingress_words": inc.get("ingress_words") or (
                         "kept before incidents were grouped: proposed at the switch "
                         "that saw it"),
                     "window_words": inc.get("window_words") or "",
                     "began_as": dict(r.get("began_as") or {}),
                     # C2279: one attack on one target, classified once (PHASE8_PLAN 17.10).
                     "attack": dict(inc.get("attack") or {}),
                     "pick": _pick(d, r.get("action"))})
    return rows


def _person_proposal(network: str, d: dict, pol: dict) -> dict:
    """A watching row's "Rate-limit this source…" (C2313's condition): ``{"offered",
    "refusal"}``. Offered on a large-packet stream only; *refusal* why it is drawn disabled
    (`closed_loop.person_proposal_refusal`: no source to act on, or the network's response
    policy, *pol*, forbidding the flood rule's rate limit), "" when it may be pressed."""
    from modules.sdn import closed_loop

    if (d.get("rule"), d.get("basis")) not in closed_loop.PERSON_ANSWERED:
        return {"offered": False, "refusal": "", "rule": ""}
    return {"offered": True, "rule": closed_loop.answered_rule(d),
            "refusal": closed_loop.person_proposal_refusal(network, d, pol=pol)}


def _tripwire_offer(d: dict) -> dict:
    """A row's "Watch its ports…" (Lab 9 A, the scan tripwire): ``{"offered",
    "refusal"}``. Offered on a High packet rate whose switch's flows name no transport ports
    (the scan rule's fallback, basis ``rate``), and on a flood of small packets (basis
    ``rate``): a scan over 50 packets a second meets the flood rule after its 30 s hold, so
    the watching row it opened has joined the flood by then; *refusal* why it is drawn disabled (no one
    source address to watch). Reads nothing: the subnet NetBox records and the switch's own
    goto are checked when it is pressed (`closed_loop.tripwire_ask`)."""
    import ipaddress

    offered = (("high_rate", "rate"), ("flood", "rate"))
    if (d.get("rule"), d.get("basis")) not in offered or d.get("attack_sources"):
        # Not on one attack of several large-packet sources on a host (`detect._large_packets`,
        # the review of d1cb5b71, 4): its packets are no scan's.
        return {"offered": False, "refusal": ""}
    try:
        ipaddress.ip_address(str(d.get("source") or ""))
    except ValueError:
        return {"offered": True, "refusal": "the row names no one source address to watch"}
    return {"offered": True, "refusal": ""}


def tripwire_of(row: dict, watches: dict) -> tuple:
    """``(offer, detection)``: a row's Watch its ports… (`_tripwire_offer`) and the detection
    its tripwire watches. A row's own detection where it is offered; else, on an incident a
    watching row joined (``began_as``, its id in *watches*, `loop.watch_detections`), the
    watch's own, so the offer a person had on the watch stays on the incident it joined (the
    Lab 9 demo rehearsal, 2026-12-01: it went after the watch's 30 s window). The page and the
    route ask this one function."""
    d = row.get("detection") or {}
    own = _tripwire_offer(d)
    # One attack of several large-packet sources is withheld on purpose (the review of
    # d1cb5b71, 4): no watch it began as brings the offer back.
    if (own["offered"] and not own["refusal"]) or d.get("attack_sources"):
        return own, d
    watch = watches.get((row.get("began_as") or {}).get("watch") or "")
    if watch and _watch_is_the_source(d, watch):
        theirs = _tripwire_offer(watch)
        if theirs["offered"] and not theirs["refusal"]:
            return theirs, watch
    return own, d


def _watch_is_the_source(d: dict, watch: dict) -> bool:
    """Whether the watch an incident began as names the incident's one source, so its
    tripwire watches the host the card shows (the review of the rehearsal's fixes, 1): the
    incident's detection names no source of its own (a transit switch's flood) and at most one
    among its ``sources``, that one the watch's. A flood naming several sources, or a source
    of its own (a MAC), is the person's to pick from, never the watch's by the order it
    joined."""
    from modules.sdn.loop import canon_source

    if d.get("source"):
        return False
    named = [s for s in d.get("sources") or [] if s]
    return len(named) <= 1 and all(canon_source(s) == canon_source(watch.get("source"))
                                   for s in named)


def watch_rows(watching: dict, network: str = "", pol: dict = None) -> list:
    """The High packet rate incidents being watched (board S-HR, C2238; `loop.watching`), as
    the table draws them above the incidents awaiting a person, the oldest first: nothing
    proposed and no AI call, so no severity, verdict or action; why it is not called a scan or
    a flood, and what happens next. A large-packet stream's row carries its person's proposal
    (`_person_proposal`, C2313), judged against *network*'s response policy *pol* (read once,
    for the first such row, when not given)."""
    from modules.sdn import closed_loop

    switch = switch_namer(network)
    rows = []
    for r in watching["rows"]:
        if pol is None and (
                ((r.get("detection") or {}).get("rule"),
                 (r.get("detection") or {}).get("basis")) in closed_loop.PERSON_ANSWERED):
            pol = closed_loop.policy(network)
        d = r.get("detection") or {}
        inc = r.get("incident") or {}
        th, m = d.get("threshold") or {}, d.get("measurement") or {}
        also = _seen_also(r, switch)
        rows.append({"id": r.get("id"), "at": r.get("at"), "rule": d.get("rule"),
                     "rule_label": RULE_LABELS.get(d.get("rule"), d.get("rule") or ""),
                     "title": d.get("title") or d.get("rule"), "words": d.get("words"),
                     "source": d.get("source"), "dpid_hex": d.get("dpid_hex"),
                     "switch": switch(d),
                     "port": d.get("port"), "confidence": d.get("confidence"),
                     "rate": m.get("value"), "threshold": th.get("value"),
                     "coverage_words": d.get("confidence_why") or "",
                     # C2278: a flood candidate with a transfer's shape says that instead.
                     "transfer_words": (d.get("transfer") or {}).get("words") or "",
                     # C2313: one large-packet stream says so, and that it is left to a person.
                     "large_words": (d.get("confidence_why") or "")
                     if d.get("basis") == "large_packets" else "",
                     # C2313's condition: a person may rate-limit a large-packet stream.
                     "propose": _person_proposal(network, d, pol),
                     # Lab 9 A: Mercury's tripwire for the row's source, a person's flow change.
                     "tripwire": _tripwire_offer(d),
                     "switches": 1 + len(also), "seen_also": also,
                     "last_seen": r.get("last_seen") or r.get("at"),
                     "window_words": inc.get("window_words") or ""})
    return rows


#: The catalogue actions that act on a source address, so the card says where it came from.
SOURCE_ACTIONS = ("drop_source", "rate_limit_source")


def _pick(d: dict, action: str) -> dict:
    """The card's source line and picker (C2002; board SdnResponses revised for C2002): how the
    detection's source was found (``named``), the hosts a person chooses among (``several``,
    each ``{"address", "label"}``), why there is none to choose (``none``, ``no_address``,
    ``link``: no Preview), or that the preview reads the topology again (``unread``, or a
    detection kept before C2002 naming none: ``lookup``). Empty ``state`` for an action that
    acts on no source, or a source the flows named (nothing more to say)."""
    from modules.sdn import closed_loop

    out = {"state": "", "words": "", "hosts": [], "port": d.get("port")}
    if action not in SOURCE_ACTIONS:
        return out
    choice = closed_loop.source_choice(d)
    state = choice["state"]
    if state == "named" and not choice["words"]:
        return out
    if state == "" and d.get("port") is not None:
        state = "lookup"
    out.update(state=state, words=choice["words"], port=choice.get("port", d.get("port")),
               hosts=[{"address": h["address"],
                       "label": f"{h['address']} ({h['mac']})" if h.get("mac") else h["address"]}
                      for h in choice["hosts"]] if state == "several" else [])
    return out


def _matches(row: dict, q: str) -> bool:
    text = " ".join(str(x or "") for x in (
        row["rule_label"], row["title"], row["source"], row["dpid_hex"], row.get("switch"),
        row["label"],
        row["action"], row["verdict"], row["severity_words"],
        *[s.get(k) for s in row["seen_also"] for k in ("dpid_hex", "switch")])).lower()
    return all(word in text for word in q.lower().split())


def _watch_matches(row: dict, q: str) -> bool:
    text = " ".join(str(x or "") for x in (
        row["rule_label"], row["title"], row["source"], row["dpid_hex"], row.get("switch"),
        "watching",
        *[s.get(k) for s in row["seen_also"] for k in ("dpid_hex", "switch")])).lower()
    return all(word in text for word in q.lower().split())


def responses_view(network: str, run: str = "", q: str = "", sev: str = "",
                   incident: str = "") -> dict:
    """SDN › Responses (board SdnResponses). *run*: the loop run whose log the panel draws
    (C1971; the newest when empty). *q* and *sev* filter the incidents (words each row must
    hold; one severity); *incident* names the one drawn open (Needs attention's link)."""
    from modules import sdn_page
    from modules.sdn import capability, detect, flow_ops, incidents, link_failure, loop, modes

    awaiting = loop.awaiting(network)
    every = incident_rows(awaiting, network)
    watching = loop.watching(network)
    watched = watch_rows(watching, network)
    q, sev = (q or "").strip(), sev if sev in incidents.SEVERITY_ORDER else ""
    shown = [r for r in every if (not sev or r["severity"] == sev) and (not q or _matches(r, q))]
    counts = [{"severity": s, "words": SEVERITY_WORDS[s], "tone": SEVERITY_TONE[s],
               "count": sum(1 for r in every if r["severity"] == s)}
              for s in incidents.SEVERITY_ORDER]
    th = detect.thresholds(network)
    limits = flow_ops.settings_of(network)
    return {"network": network, "tab": "responses", "listed": "ok",
            "awaiting": shown[:INCIDENTS_DRAWN],
            "incidents": {"total": len(every), "shown": len(shown),
                          "drawn": min(len(shown), INCIDENTS_DRAWN),
                          "switches": sum(r["switches"] for r in every),
                          "counts": [c for c in counts if c["count"]], "q": q, "sev": sev,
                          "open": (incident or "").strip()},
            # High packet rate, watched (board S-HR): drawn above the incidents, never
            # filtered by a severity (it has none) and searched by the same words.
            "watching": [w for w in watched if not sev and (not q or _watch_matches(w, q))],
            "watching_total": len(watched),
            "awaiting_state": awaiting["state"], "awaiting_error": awaiting["error"],
            # The mode as drawn (C2082): its badge (AUTO, or a person confirms: C4295) and its
            # words, which carry who, why, until when, the allowed risk, an unreadable record
            # and a lapsed AUTO.
            "mode": {k: v for k, v in modes.current(network).items()
                     if k in ("mode", "words", "badge")},
            "loop": loop.status(network),
            # C2009: the network's stage; Turn AUTO on is drawn only on a network marked lab,
            # and AUTO recorded on elsewhere is drawn suspended (`modes.decide` runs nothing).
            "stage": {k: v for k, v in sdn_page.stage_line(network).items() if k != "stages"},
            "log": log_view(network, run),
            "thresholds": th, "limits": limits, "risks": modes.RISKS,
            "max_hours": modes.MAX_AUTO_SECONDS // 3600,
            # C2016: the installation's one stop switch suspends AUTO here too.
            "auto_stopped": modes.stopped_words(),
            "auto_limits": {"actions": modes.ACTIONS_AN_HOUR, "refused": modes.REFUSED_AN_HOUR},
            "verify_limit": flow_ops.VERIFY_LIMIT, "controllers": True,
            "policy": policy_view(network), "declared": declared_view(network),
            "auto_rules": auto_rules_view(network),
            # C1995: what the last read of each switch lets the rules see.
            "collection": collection_view(network),
            # A person's Classify answered in place: its refusal drawn on its card (the route
            # sets it; a read has none).
            "classify": None,
            # Lab 9 B3, board F: the link-failure cards (each its verify), the capability
            # matrix from its store (no controller call), and the loop's Run for bounds.
            "links": link_cards(network), "capabilities": capability.view(network),
            "run_for": {"choices": [int(c // 60) for c in loop.RUN_FOR_CHOICES],
                        "default": int(loop.DEFAULT_RUN_FOR_S // 60),
                        "max": int(loop.MAX_RUN_FOR_S // 60)},
            "gone_reads": link_failure.GONE_READS,
            "links_deadline": link_failure.VERIFY_WINDOW_S}


#: The switches drawn in What each switch shows before the rest are counted (CLAUDE.md's
#: large-fleets rule), and the ports drawn of one switch, its busiest.
COLLECTION_DRAWN, PORTS_DRAWN = 20, 8


def _collected(network: str) -> dict:
    """*network*'s last SDN read as the reader stored it, never a controller call: ``{"state":
    ok | none | unreadable, "error", "read_at", "switches"}``, each switch with its
    ``connection`` and whether that controller answered the last read (``stale`` its last good
    read's time when it did not)."""
    from modules import reader_job
    from modules.readers import sdn_controllers as R

    got = reader_job.read_cached_for(R.READER_NAME, network)
    if got.get("state") == "unreadable":
        return {"state": "unreadable", "error": got.get("why") or "no reason given",
                "read_at": "", "switches": []}
    value = (((got.get("doc") or {}).get("last_good") or {}).get("value")) or {}
    rows = [dict(s, connection=c.get("name") or "",
                 stale=(c.get("last_good_at") or "never")
                 if c.get("state") == "not_answering" else "")
            for c in value.get("controllers") or [] for s in c.get("switches") or []]
    return {"state": "ok" if value else "none", "error": "",
            "read_at": value.get("read_at") or "", "switches": rows}


def _mbps(bytes_per_s):
    return None if bytes_per_s is None else round(bytes_per_s * 8 / 1e6, 2)


def collection_view(network: str) -> dict:
    """SDN › Responses' What each switch shows (C1995): what the last read of each switch's
    flows and port counters lets each rule see. ``{"state", "error", "read_at", "total",
    "blind", "unread", "rows", "more"}``, the switches blind to a scan's ports first, then those
    not read, at most `COLLECTION_DRAWN` drawn and the rest counted."""
    got = _collected(network)
    switch = switch_namer(network)
    rows = []
    for s in got["switches"]:
        cov = s.get("coverage") or {}
        names = {str(p.get("port_no")): p.get("name") or "" for p in s.get("port_desc") or []}
        rates = sorted(s.get("rates") or [], key=lambda p: -max(p.get("rx_pps") or 0,
                                                                p.get("tx_pps") or 0))
        rows.append({
            "dpid_hex": s.get("dpid_hex"), "connection": s["connection"],
            "switch": switch(s) or s.get("name") or "", "stale": s["stale"],
            "error": s.get("error") or ("" if cov else "its flows were not read"),
            "flows": s.get("active_flows"), "drops": s.get("drop_flows"),
            "shows": cov.get("granularity") or "", "words": cov.get("words") or "",
            "blind": bool(cov) and not cov.get("scan_by_ports"),
            "blind_since": s.get("blind_since") or "",
            "ports": [{"port_no": p.get("port_no"), "name": names.get(str(p.get("port_no")), ""),
                       "note": p.get("note") or ("" if p.get("rx_pps") is not None else
                                                 "no time passed between the two reads"),
                       "rx_pps": p.get("rx_pps"), "tx_pps": p.get("tx_pps"),
                       "rx_mbps": _mbps(p.get("rx_bytes_per_s")),
                       "tx_mbps": _mbps(p.get("tx_bytes_per_s"))}
                      for p in rates[:PORTS_DRAWN]],
            "ports_more": max(0, len(rates) - PORTS_DRAWN), "over_s": s.get("rates_s")})
    rows.sort(key=lambda r: (not r["blind"], not r["error"], r["switch"] or r["dpid_hex"]))
    return {"state": got["state"], "error": got["error"], "read_at": got["read_at"],
            "total": len(rows), "blind": sum(r["blind"] for r in rows),
            "unread": sum(1 for r in rows if r["error"]),
            "rows": rows[:COLLECTION_DRAWN], "more": max(0, len(rows) - COLLECTION_DRAWN)}


def collection_json(network: str) -> dict:
    """What each switch shows, whole (Download JSON): every switch's flows, coverage and port
    rates as the last read kept them; the controllers' own addresses are not in it."""
    got = _collected(network)
    keep = ("connection", "dpid", "dpid_hex", "name", "state", "error", "stale", "coverage",
            "blind_since", "active_flows", "drop_flows", "flows", "rates", "rates_s")
    return dict(got, network=network, switches=[{k: s.get(k) for k in keep}
                                                for s in got["switches"]])


def auto_rules_view(network: str) -> dict:
    """SDN › Responses' rules AUTO may answer (C2013), beside what a dry run measured of each
    (C2012) and its record of the last 90 days (C2015): ``{"state", "error", "rows",
    "approved", "max_days"}``, one row per rule."""
    from modules.sdn import closed_loop as CL
    from modules.sdn import declared as D
    from modules.sdn import modes

    got, seen = D.approvals(network), modes.agreement(network)
    records = modes.rule_records(network)
    held = {r["rules"][0]: r for r in got["rows"]}
    rows = []
    for rule in CL.RULES:
        r, n = held.get(rule), seen["rules"].get(rule)
        done = n["same"] + n["other"] + n["dismissed"] if n else 0
        rows.append({"rule": rule, "label": RULE_LABELS[rule], "approval": r and {
            k: r.get(k) for k in ("id", "risk", "owner", "reason", "by", "at", "until",
                                  "record")},
            "record": "" if records["state"] == "unreadable"
            else modes.record_words(records["rules"].get(rule)),
            "judged": done and {"same": n["same"], "of": done,
                                "other": n["other"], "dismissed": n["dismissed"]},
            "waiting": n["waiting"] if n else 0})
    bad = next((x for x in (got, seen, records) if x["state"] == "unreadable"), None)
    return {"state": "unreadable" if bad else "ok", "error": bad["error"] if bad else "",
            "rows": rows, "approved": len(held), "max_days": D.MAX_DAYS}


#: The declarations drawn before the rest are counted.
DECLARED_DRAWN = 50


def declared_view(network: str) -> dict:
    """SDN › Responses' declared hosts (C2010, C2019, C2262): ``{"state", "error", "rows",
    "never", "expected", "derived", "derived_total", "rules", "max_days"}``; each row with how
    many detections it has held off and the last, so one hiding something is seen."""
    from modules.sdn import declared as D

    got, never = D.rows(network), D.never_targets(network)
    held = D.held_counts(network)
    rows = [{"id": r["id"], "kind": r["kind"], "address": r["address"], "reason": r["reason"],
             "by": r["by"], "at": r["at"], "until": r.get("until") or "",
             "owner": r.get("owner") or "",
             "rules": " and ".join(D.RULE_WORDS[x] for x in r.get("rules") or ()),
             "held": (held.get(r["id"]) or {}).get("count", 0),
             "last": (held.get(r["id"]) or {}).get("last", "")} for r in reversed(got["rows"])
            if r["kind"] in D.HOST_KINDS]
    return {"state": "unreadable" if got["state"] == "unreadable" else never["state"],
            "error": got["error"] or never["error"],
            "never": sum(1 for r in rows if r["kind"] == "never"),
            "expected": sum(1 for r in rows if r["kind"] == "expected"),
            "rows": rows[:DECLARED_DRAWN], "more": max(0, len(rows) - DECLARED_DRAWN),
            "derived": never["derived"][:DECLARED_DRAWN], "derived_total": len(never["derived"]),
            "rules": list(D.RULE_WORDS.items()), "max_days": D.MAX_DAYS}


#: The link-failure cards drawn before the rest are counted (CLAUDE.md's large-fleets rule):
#: a fabric losing many links at once is said in a count, never one long list.
LINK_CARDS_DRAWN = 20


def link_cards(network: str) -> dict:
    """SDN › Responses' link-failure cards (board F, `link_failure.card`): ``{"state",
    "error", "total", "rows"}``, the newest first, at most `LINK_CARDS_DRAWN` drawn."""
    from modules.sdn import link_failure

    got = link_failure.open_rows(network)
    newest = list(reversed(got["rows"]))
    switch = switch_namer(network)
    return {"state": got["state"], "error": got["error"], "total": len(newest),
            "rows": [link_failure.card(r, switch) for r in newest[:LINK_CARDS_DRAWN]]}
